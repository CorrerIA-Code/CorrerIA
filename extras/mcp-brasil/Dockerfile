# MCP Brasil: a imagem do extra. O mcp-brasil e as bibliotecas dele vêm prontos do PyPI, e só entra o arquivo com o resumo que está no requirements.txt.
# A licença e o NOTICE de cada um vêm junto, na pasta .dist-info dele.
FROM python:3.13-alpine@sha256:2dafa4c95926379dcc636436837cce19e084c7c42cf65f141e011529febca06e

# o Diário Oficial precisa do tzdata: sem ele, essa parte não carrega
RUN apk upgrade --no-cache && apk add --no-cache tzdata && adduser -D -H -u 1000 mcp

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    HOME=/tmp

WORKDIR /app
COPY requirements.txt /app/
# --no-deps: o requirements.in diz o que fica de fora e por quê. Nada é montado aqui (--only-binary), e o pip sai no fim
RUN pip install --no-cache-dir --disable-pip-version-check --root-user-action=ignore --no-deps --require-hashes --only-binary :all: -r requirements.txt && pip uninstall -y --root-user-action=ignore pip
COPY card.py catalog.py outbound.py run.py server.py config.yaml /app/

# começa como root só para criar a pasta em share/ (run.py, prepare); o mcp-brasil já carrega como o usuário mcp
CMD ["python3", "/app/run.py"]
