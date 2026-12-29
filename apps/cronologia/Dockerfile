# https://developers.home-assistant.io/docs/apps/dockerfile
ARG BUILD_FROM=ghcr.io/home-assistant/base:3.23
FROM ${BUILD_FROM}

# Node.js runs the app (no npm packages needed); tzdata for local times.
# o upgrade põe em dia os programas da base, com as correções de segurança que saíram depois dela
RUN apk upgrade --no-cache && apk add --no-cache nodejs tzdata

COPY rootfs /
# the version of the app is read from here (helpers/version.js): written in one place
COPY config.yaml /app/config.yaml
# o que mudou em cada versão, para o Sobre (shared/release-notes.js)
COPY CHANGELOG.md /app/CHANGELOG.md
# o manual, para a Conversa responder «Como faço para…?» (shared/manual.js)
COPY DOCS.md /app/DOCS.md
RUN chmod a+x /etc/services.d/cronologia/run /etc/services.d/cronologia/finish

LABEL \
    org.opencontainers.image.title="Home Assistant App: CronologIA" \
    org.opencontainers.image.description="Os calendários do Home Assistant numa agenda bonita." \
    org.opencontainers.image.source="https://github.com/CorrerIA-Code/CorrerIA" \
    org.opencontainers.image.licenses="LicenseRef-PolyForm-Strict-1.0.0"
