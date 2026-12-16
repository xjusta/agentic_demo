# Why this file exists: Keycloak "builds" itself for the chosen database and features before it
# starts, and writes the result into /opt/keycloak/lib. Doing that once here (`kc.sh build`) lets
# the container start with --optimized on a read-only root filesystem, and start faster.
# This is the image build Keycloak's docs recommend for production.
# quay.io/keycloak/keycloak:26.7.5 (released 2026-09-30); runs as uid 1000, not root
FROM quay.io/keycloak/keycloak@sha256:37dbaf6f0722c9ec246335f36e1ef8b2e6cb960f7c27e0d8c615121a3d475a85
# dev-file: the embedded H2 database, kept in the container. Fine for a demo, not for production
# (use --db=postgres). Health endpoints are a build-time option.
RUN /opt/keycloak/bin/kc.sh build --db=dev-file --health-enabled=true
