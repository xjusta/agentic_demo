"""Generate local development secrets into secrets/ (gitignored). Stand-in for a real secret store.

    uv run python scripts/dev_secrets.py            # `make secrets`: create what is missing, renew what expires
    uv run python scripts/dev_secrets.py --status   # `make secrets-status`: expiry of every certificate
    uv run python scripts/dev_secrets.py --rotate   # `make secrets-rotate`: replace everything on purpose

What is made, and who would make it in production:
  ca.crt / ca.key              a local certificate authority      -> your PKI or cert-manager
  <service>.crt / .key         TLS certs signed by that CA        -> your PKI or cert-manager
  qdrant_api_key               Qdrant's API key                   -> a vault / platform secret store
  ollama_api_key               the key ollama-proxy requires      -> a vault / platform secret store
  keycloak_*                   Keycloak's client secrets          -> registered in the IdP, kept in
                               and the bootstrap admin password      a vault (docs/deep-dives/security.md, Keycloak)

Every service reads these as files (the `*_FILE` convention), which is also how Docker secrets,
Kubernetes secrets and vault agents deliver them. So swapping in a real store changes where the
files come from, not the code.

Lifecycle, so a certificate never expires unnoticed:
  * Existing files are kept, so re-running is safe.
  * A certificate (service: 90 days, CA: 365 days) that is missing, expires within 30 days, or was
    not signed by the current CA is re-issued. A new CA re-issues every service certificate.
  * Replacing an existing file means the running services still hold the old one: the script
    leaves secrets/.restart-needed, and `make up` then recreates the containers.
  * `--rotate` replaces every generated file at once (after a leak, or to practise rotation).
"""

import argparse
import datetime as dt
import ipaddress
import os
import secrets as pysecrets
import sys
from pathlib import Path

from cryptography import x509
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID

OUT = Path(os.environ.get("SECRETS_DIR", "secrets"))

# Names each service is reached by: Compose service name (container to container) and the
# loopback names (native `uv run` against the published ports).
SERVICES = {
    "mcp-server": ["mcp-server"],
    "vector-db": ["vector-db"],
    "ollama-proxy": ["ollama-proxy"],
    "keycloak": ["keycloak"],  # Keycloak, the token issuer
}
LOOPBACK = ["localhost", "127.0.0.1"]
RANDOM_SECRETS = [
    "qdrant_api_key",
    "ollama_api_key",
    "keycloak_client_secret",
    "keycloak_test_client_secret",
    "keycloak_admin_password",
]
# Left over from earlier versions of this repo; nothing uses them any more.
OBSOLETE = ["jwt_private.pem", "jwt_public.pem", "mcp_token", "ollama-tls.crt", "ollama-tls.key"]

CA_DAYS = 365
CERT_DAYS = 90
RENEW_BEFORE = dt.timedelta(days=30)  # re-issue a certificate when less than this is left
RESTART_MARKER = ".restart-needed"  # read by `make up`


def write(name: str, data: bytes, mode: int = 0o644) -> None:
    # The folder is owner-only (0700). Files are 0644 because containers run as other uids and
    # read them through bind mounts: fine on a dev machine; a real store sets ownership itself.
    # The one exception is ca.key: no container ever reads it, so it is owner-only (0600).
    path = OUT / name
    path.write_bytes(data)
    path.chmod(mode)


def pem_key(key) -> bytes:
    return key.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
    )


def make_ca():
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "agentic-ai-local dev CA")])
    now = dt.datetime.now(dt.UTC)
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now)
        .not_valid_after(now + dt.timedelta(days=CA_DAYS))
        .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
        .add_extension(
            x509.KeyUsage(
                digital_signature=True,
                key_cert_sign=True,
                crl_sign=True,
                content_commitment=False,
                key_encipherment=False,
                data_encipherment=False,
                key_agreement=False,
                encipher_only=False,
                decipher_only=False,
            ),
            critical=True,
        )
        .add_extension(x509.SubjectKeyIdentifier.from_public_key(key.public_key()), critical=False)
        .sign(key, hashes.SHA256())
    )
    write("ca.key", pem_key(key), mode=0o600)
    write("ca.crt", cert.public_bytes(serialization.Encoding.PEM))
    return key, cert


def make_server_cert(service: str, names: list[str], ca_key, ca_cert) -> None:
    key = ec.generate_private_key(ec.SECP256R1())
    sans = [
        x509.IPAddress(ipaddress.ip_address(n)) if n[0].isdigit() else x509.DNSName(n)
        for n in names + LOOPBACK
    ]
    now = dt.datetime.now(dt.UTC)
    cert = (
        x509.CertificateBuilder()
        .subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, service)]))
        .issuer_name(ca_cert.subject)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now)
        .not_valid_after(now + dt.timedelta(days=CERT_DAYS))
        .add_extension(x509.SubjectAlternativeName(sans), critical=False)
        .add_extension(
            x509.ExtendedKeyUsage([x509.oid.ExtendedKeyUsageOID.SERVER_AUTH]), critical=False
        )
        # Key identifiers: Python 3.13+ verifies with VERIFY_X509_STRICT, which rejects a
        # certificate without an Authority Key Identifier.
        .add_extension(x509.SubjectKeyIdentifier.from_public_key(key.public_key()), critical=False)
        .add_extension(
            x509.AuthorityKeyIdentifier.from_issuer_public_key(ca_key.public_key()), critical=False
        )
        .sign(ca_key, hashes.SHA256())
    )
    write(f"{service}.key", pem_key(key))
    write(f"{service}.crt", cert.public_bytes(serialization.Encoding.PEM))


def load_cert(name: str) -> x509.Certificate:
    return x509.load_pem_x509_certificate((OUT / name).read_bytes())


def load_ca():
    key = serialization.load_pem_private_key((OUT / "ca.key").read_bytes(), password=None)
    return key, load_cert("ca.crt")


def days_left(name: str) -> float:
    left = load_cert(name).not_valid_after_utc - dt.datetime.now(dt.UTC)
    return left.total_seconds() / 86400


def needs_renewal(name: str) -> bool:
    return not (OUT / name).exists() or days_left(name) * 86400 < RENEW_BEFORE.total_seconds()


def has_key_ids(name: str, *extensions) -> bool:
    """False for a certificate from an older version of this script, made without the key
    identifiers that strict verification (Python 3.13+) requires: it gets re-issued."""
    cert = load_cert(name)
    for ext in extensions:
        try:
            cert.extensions.get_extension_for_class(ext)
        except x509.ExtensionNotFound:
            return False
    return True


def signed_by(name: str, ca_cert: x509.Certificate) -> bool:
    """True if certificate `name` was issued by this CA (not by an older one that was replaced)."""
    try:
        load_cert(name).verify_directly_issued_by(ca_cert)
        return True
    # Another CA: InvalidSignature (same name, other key) or ValueError (other issuer name).
    # A corrupted file: ValueError. A key type the check doesn't support: TypeError.
    except (InvalidSignature, ValueError, TypeError):
        return False


def make_all(rotate: bool = False) -> None:
    OUT.mkdir(mode=0o700, exist_ok=True)
    created: list[str] = []
    replaced: list[str] = []  # existing files that were overwritten: running services are stale

    def note(label: str, existed: bool) -> None:
        (replaced if existed else created).append(label)

    if rotate:
        for name in [
            "ca.crt",
            "ca.key",
            *RANDOM_SECRETS,
            *[f"{s}.{ext}" for s in SERVICES for ext in ("crt", "key")],
        ]:
            if (OUT / name).exists():
                replaced.append(name)
                (OUT / name).unlink()

    # The CA: reuse it unless it is missing, incomplete or about to expire.
    have_ca = (OUT / "ca.crt").exists() and (OUT / "ca.key").exists()
    ca_outdated = have_ca and not has_key_ids("ca.crt", x509.SubjectKeyIdentifier)
    new_ca = not have_ca or ca_outdated or needs_renewal("ca.crt")
    if new_ca:
        if ca_outdated:
            replaced.append("ca.crt (no key identifier)")
        elif have_ca:
            replaced.append("ca.crt (CA near expiry)")
        elif "ca.crt" not in replaced:
            created.append("ca.crt")
        ca_key, ca_cert = make_ca()
    else:
        ca_key, ca_cert = load_ca()
        (OUT / "ca.key").chmod(0o600)  # older versions made it 0644; no container needs it

    # Service certificates: a new CA re-issues all of them; otherwise only missing, expiring or
    # foreign-signed ones.
    for service, names in SERVICES.items():
        crt, key = f"{service}.crt", f"{service}.key"
        stale = (
            new_ca
            or needs_renewal(crt)
            or not (OUT / key).exists()
            or not signed_by(crt, ca_cert)
            or not has_key_ids(crt, x509.AuthorityKeyIdentifier)
        )
        if stale:
            existed = (OUT / crt).exists()
            make_server_cert(service, names, ca_key, ca_cert)
            if crt not in replaced:
                note(f"{crt} (expiring or new CA)" if existed else crt, existed)

    # Random values. The Keycloak ones are injected into the realm at import (never in git).
    for name in RANDOM_SECRETS:
        if not (OUT / name).exists():
            write(name, pysecrets.token_urlsafe(32).encode())
            if name not in replaced:
                created.append(name)

    if replaced:
        (OUT / RESTART_MARKER).write_text("secrets changed; recreate the containers (make up)\n")
    if created:
        print(f"Created in {OUT}/: {', '.join(created)}")
    if replaced:
        print(f"Replaced in {OUT}/: {', '.join(replaced)}")
        print("Running services still hold the old files: `make up` recreates them.")
    if not created and not replaced:
        print(f"{OUT}/ is complete and nothing expires within {RENEW_BEFORE.days} days.")
    unused = [n for n in OBSOLETE if (OUT / n).exists()]
    if unused:
        print(f"Unused files from earlier versions (safe to delete): {', '.join(unused)}")


def status() -> int:
    """Print every certificate's expiry. Exit 1 if one needs renewal (`make secrets` does it)."""
    due = False
    for name in ["ca.crt", *[f"{s}.crt" for s in SERVICES]]:
        if not (OUT / name).exists():
            print(f"{name:<20} MISSING")
            due = True
            continue
        left = days_left(name)
        flag = "RENEW" if needs_renewal(name) else "ok"
        due |= flag == "RENEW"
        print(
            f"{name:<20} expires {load_cert(name).not_valid_after_utc:%Y-%m-%d}  "
            f"({left:5.0f} days left)  {flag}"
        )
    return 1 if due else 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--status", action="store_true", help="show certificate expiry")
    parser.add_argument("--rotate", action="store_true", help="replace every generated file")
    args = parser.parse_args()
    sys.exit(status()) if args.status else make_all(rotate=args.rotate)
