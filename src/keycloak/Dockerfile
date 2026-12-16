# Why this file exists: Keycloak "builds" itself for the chosen database and features before it
# starts, and writes the result into /opt/keycloak/lib. Doing that once here (`kc.sh build`) lets
# the container start with --optimized on a read-only root filesystem, and start faster.
# This is the image build Keycloak's docs recommend for production.
# quay.io/keycloak/keycloak:26.8.3; runs as uid 1000, not root
FROM quay.io/keycloak/keycloak@sha256:d4b6ba7b426d96b94d4b47d631d6eaa435c86a4857785491522aec92c51bc222
# dev-file: the embedded H2 database, kept in the container. Fine for a demo, not for production
# (use --db=postgres). Health endpoints are a build-time option.
RUN /opt/keycloak/bin/kc.sh build --db=dev-file --health-enabled=true
