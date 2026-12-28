"""A ligação com os outros apps da casa: a chave deste app (em /data) e o arquivo na pasta share que os outros leem, com o endereço na rede
interna e a chave. Eles chamam /api/integracao/* com «Authorization: Bearer <chave>». Quem lê a pasta share já lê os backups que ficam nela:
a chave não abre nada que já não estivesse aberto. Só biblioteca padrão."""
import hmac
import json
import os
import secrets
import socket
from datetime import datetime

from shared import arquivos


def chave_de(arquivo):
    """A chave guardada neste arquivo; sem ela, ou curta demais, uma nova."""
    try:
        with open(arquivo, encoding="utf-8") as f:
            chave = f.read().strip()
    except OSError:
        chave = ""
    if len(chave) < 32:
        chave = secrets.token_urlsafe(32)
        arquivos.gravar(arquivo, chave, 0o600)
    return chave


def endereco(variavel, porta):
    """O endereço deste app na rede interna do Home Assistant: o do nome do contêiner e o do IP, de reserva. variavel: a do ambiente que o
    troca, fora do Home Assistant."""
    url = os.environ.get(variavel)
    if url:
        return url.rstrip("/"), None
    host = socket.gethostname()
    try:
        ip = f"http://{socket.gethostbyname(host)}:{porta}"
    except OSError:
        ip = None
    return f"http://{host}:{porta}", ip


class Conexao:
    """nome separa as ligações de um app, cada uma com a sua chave: integracao (os outros apps) e correria (o CorrerIA). campos: o que vai no arquivo
    além do endereço e da chave (app, nome…); extras são os que mudam."""

    def __init__(self, dados, share, nome, campos, versao, porta, variavel, log):
        self.arq_chave, self.arq_share = os.path.join(dados, f"{nome}.key"), os.path.join(share, f"{nome}.json")
        self.campos, self.versao, self.porta, self.variavel, self.log = campos, versao, porta, variavel, log
        self.ultimo = None  # quem chamou por último: {"app": "CronologIA", "em": "..."}
        self._chave = None

    def extras(self):
        return {}

    def agora(self):
        return datetime.now().isoformat(timespec="seconds")

    def chave(self):
        if not self._chave:
            self._chave = chave_de(self.arq_chave)
        return self._chave

    def endereco(self):
        return endereco(self.variavel, self.porta)

    def publicar(self, ligado=True, extra=None):
        """Grava o arquivo que os outros apps leem ou, desligado, apaga. extra: campos a mais nesta gravação."""
        try:
            if not ligado:
                if os.path.exists(self.arq_share):
                    os.remove(self.arq_share)
                return
            url, ip = self.endereco()
            agora = datetime.now().astimezone() if self.arq_share.endswith("integracao.json") else datetime.now()  # no correria.json, sem o fuso, como no contrato
            corpo = {**self.campos, **self.extras(), **(extra or {}), "versao": self.versao, "url": url, "ip_url": ip, "chave": self.chave(), "gravado_em": agora.isoformat(timespec="seconds")}
            arquivos.gravar(self.arq_share, json.dumps(corpo, ensure_ascii=False, indent=1), 0o600)
        except OSError as e:
            self.log(f"Ligação com os outros apps: não consegui gravar {self.arq_share} ({e})")

    def autorizado(self, headers, marcar=True):
        h = headers.get("Authorization") or ""
        ok = h.startswith("Bearer ") and hmac.compare_digest(h[7:].strip().encode(), self.chave().encode())
        if ok and marcar:
            self.ultimo = {"app": (headers.get("X-App") or "outro app")[:40], "em": self.agora()}
        return ok
