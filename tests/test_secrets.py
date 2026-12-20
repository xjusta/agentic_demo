"""The secret generator's lifecycle (scripts/dev_secrets.py): create, keep, renew, rotate.

Runs in a temp folder against the real script, so it touches nothing in secrets/. Needs no services.
"""

import importlib.util
import stat
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "dev_secrets.py"


@pytest.fixture
def ds(tmp_path, monkeypatch):
    """The script as a module, pointed at an empty temp folder."""
    spec = importlib.util.spec_from_file_location("dev_secrets_under_test", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "OUT", tmp_path / "secrets")
    return module


def snapshot(ds) -> dict[str, bytes]:
    return {p.name: p.read_bytes() for p in ds.OUT.iterdir()}


def test_first_run_creates_everything_with_the_right_permissions(ds):
    ds.make_all()
    names = set(snapshot(ds))
    assert {
        "ca.crt",
        "ca.key",
        "qdrant_api_key",
        "keycloak_client_secret",
        "keycloak_admin_password",
    } <= names
    assert {f"{s}.{e}" for s in ds.SERVICES for e in ("crt", "key")} <= names
    assert not (ds.OUT / ds.RESTART_MARKER).exists()  # nothing was running with old files
    mode = lambda n: stat.S_IMODE((ds.OUT / n).stat().st_mode)  # noqa: E731
    assert mode("ca.key") == 0o600  # no container reads it: owner only
    assert mode("mcp-server.key") == 0o644  # containers on other uids read this one
    assert stat.S_IMODE(ds.OUT.stat().st_mode) == 0o700


def test_second_run_changes_nothing(ds):
    ds.make_all()
    before = snapshot(ds)
    ds.make_all()
    assert snapshot(ds) == before
    assert not (ds.OUT / ds.RESTART_MARKER).exists()


def test_a_loose_ca_key_is_tightened_on_the_next_run(ds):
    ds.make_all()
    (ds.OUT / "ca.key").chmod(0o644)
    ds.make_all()
    assert stat.S_IMODE((ds.OUT / "ca.key").stat().st_mode) == 0o600


def test_certificate_close_to_expiry_is_renewed_with_the_same_ca(ds, monkeypatch):
    monkeypatch.setattr(ds, "CERT_DAYS", 10)  # issued with 10 days left: inside the 30-day window
    ds.make_all()
    before = snapshot(ds)
    monkeypatch.setattr(ds, "CERT_DAYS", 90)
    ds.make_all()
    after = snapshot(ds)
    assert after["ca.crt"] == before["ca.crt"]  # the CA is untouched
    assert after["mcp-server.crt"] != before["mcp-server.crt"]
    assert after["qdrant_api_key"] == before["qdrant_api_key"]  # random secrets are kept
    assert ds.days_left("mcp-server.crt") > 80
    assert ds.signed_by("mcp-server.crt", ds.load_cert("ca.crt"))
    assert (ds.OUT / ds.RESTART_MARKER).exists()  # running services still hold the old cert


def test_ca_close_to_expiry_is_replaced_and_every_certificate_reissued(ds, monkeypatch):
    monkeypatch.setattr(ds, "CA_DAYS", 10)
    ds.make_all()
    old_ca = ds.load_cert("ca.crt")
    monkeypatch.setattr(ds, "CA_DAYS", 365)
    ds.make_all()
    new_ca = ds.load_cert("ca.crt")
    assert new_ca.fingerprint(ds.hashes.SHA256()) != old_ca.fingerprint(ds.hashes.SHA256())
    for service in ds.SERVICES:
        assert ds.signed_by(f"{service}.crt", new_ca)
    assert (ds.OUT / ds.RESTART_MARKER).exists()


def test_certificates_from_a_lost_ca_are_reissued(ds):
    ds.make_all()
    (ds.OUT / "ca.crt").unlink()
    (ds.OUT / "ca.key").unlink()
    ds.make_all()  # new CA, so the old service certs no longer verify
    for service in ds.SERVICES:
        assert ds.signed_by(f"{service}.crt", ds.load_cert("ca.crt"))


def test_rotate_replaces_every_generated_file(ds):
    ds.make_all()
    before = snapshot(ds)
    ds.make_all(rotate=True)
    after = snapshot(ds)
    for name in before:
        assert after[name] != before[name], f"{name} was not rotated"
    assert (ds.OUT / ds.RESTART_MARKER).exists()


def test_status_flags_a_certificate_that_needs_renewal(ds, monkeypatch, capsys):
    ds.make_all()
    assert ds.status() == 0
    monkeypatch.setattr(ds, "RENEW_BEFORE", ds.dt.timedelta(days=400))  # everything is "due"
    assert ds.status() == 1
    assert "RENEW" in capsys.readouterr().out


def test_certificates_pass_strict_tls_verification(ds):
    """Python 3.13+ verifies with VERIFY_X509_STRICT, which needs the key identifiers."""
    import ssl
    from cryptography import x509

    ds.make_all()
    ctx = ssl.create_default_context(cafile=ds.OUT / "ca.crt")
    assert ctx.verify_flags & ssl.VERIFY_X509_STRICT
    ca = ds.load_cert("ca.crt")
    for service in ds.SERVICES:
        cert = ds.load_cert(f"{service}.crt")
        aki = cert.extensions.get_extension_for_class(x509.AuthorityKeyIdentifier).value
        ski = ca.extensions.get_extension_for_class(x509.SubjectKeyIdentifier).value
        assert aki.key_identifier == ski.digest


def test_certificates_without_key_identifiers_are_reissued(ds):
    """Secrets made by an older version of the script (no key identifiers) get replaced."""
    from cryptography import x509

    real_add = x509.CertificateBuilder.add_extension

    def without_key_ids(self, ext, critical):
        if isinstance(ext, (x509.SubjectKeyIdentifier, x509.AuthorityKeyIdentifier)):
            return self
        return real_add(self, ext, critical)

    # A separate MonkeyPatch: undoing the fixture's one would also point OUT back at secrets/.
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(x509.CertificateBuilder, "add_extension", without_key_ids)
        ds.make_all()
    before = snapshot(ds)
    ds.make_all()
    after = snapshot(ds)
    assert after["ca.crt"] != before["ca.crt"]
    assert all(after[f"{s}.crt"] != before[f"{s}.crt"] for s in ds.SERVICES)
    assert (ds.OUT / ds.RESTART_MARKER).exists()
