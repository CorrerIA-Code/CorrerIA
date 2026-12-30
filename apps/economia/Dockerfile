# a base diz aqui de onde partir (1.144.0): o Home Assistant aposentou o build.yaml
# https://developers.home-assistant.io/docs/apps/dockerfile
FROM ghcr.io/home-assistant/base:3.24

# o upgrade põe em dia os programas da base, com as correções de segurança que saíram depois dela; o tzdata dá a hora da casa
RUN apk upgrade --no-cache && apk add --no-cache python3 tzdata

# /app é só para ler (apparmor.txt): o Python não grava ali as cópias compiladas dele
ENV PYTHONDONTWRITEBYTECODE=1

COPY app /app
# a versão fica só no config.yaml: o servidor lê daqui
COPY config.yaml /app/config.yaml
# as novidades da versão, no Mais › Sobre (release_notes.py)
COPY CHANGELOG.md /app/CHANGELOG.md
# o manual, para a Conversa responder «Como faço para…?» (manual.py)
COPY DOCS.md /app/DOCS.md
RUN chmod a+x /app/run.sh

CMD [ "/app/run.sh" ]
