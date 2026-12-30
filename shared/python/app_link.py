"""A ligação com os outros apps da casa: a chave deste app (em /data) e o arquivo na pasta share que os outros leem, com o endereço na rede
interna e a chave. Eles chamam /api/integracao/* com «Authorization: Bearer <chave>». Quem lê a pasta share já lê os backups que ficam
nela: a chave não abre nada que já não estivesse aberto."""
import hmac
import json
import os
import secrets
import socket
from datetime import datetime

from shared import safe_files


def key_of(file):
    """A chave guardada neste arquivo; sem ela, ou curta demais, uma nova."""
    try:
        with open(file, encoding="utf-8") as f:
            key = f.read().strip()
    except OSError:
        key = ""
    if len(key) < 32:
        key = secrets.token_urlsafe(32)
        safe_files.write(file, key, 0o600)
    return key


def read_link(path, route=None):
    """O arquivo em que outro app diz como se fala com ele, ou None: sem ele, sem a chave ou sem endereço. route: o campo com o caminho que ele tem de oferecer."""
    info = safe_files.read_dict(path)
    ok = info.get("chave") and (info.get("url") or info.get("ip_url")) and (not route or str(info.get(route) or "").startswith("/api/"))
    return info if ok else None


def own_address(variable, port):
    """O endereço deste app na rede interna do Home Assistant: o do nome do contêiner e o do IP, de reserva. variavel: a do ambiente que o
    troca, fora do Home Assistant."""
    url = os.environ.get(variable)
    if url:
        return url.rstrip("/"), None
    host = socket.gethostname()
    try:
        ip = f"http://{socket.gethostbyname(host)}:{port}"
    except OSError:
        ip = None
    return f"http://{host}:{port}", ip


class Connection:
    """nome separa as ligações de um app, cada uma com a sua chave: integracao (os outros apps) e correria (o CorrerIA). campos: o que vai no arquivo
    além do endereço e da chave (app, nome…); extras são os que mudam."""

    def __init__(self, data, share, name, fields, version, port, variable, log):
        self.key_file, self.share_file = os.path.join(data, f"{name}.key"), os.path.join(share, f"{name}.json")
        self.fields, self.version, self.port, self.variable, self.log = fields, version, port, variable, log
        self.last = None  # quem chamou por último: {"app": "CronologIA", "em": "..."}
        self._key = None

    def extras(self):
        return {}

    def now(self):
        return datetime.now().isoformat(timespec="seconds")

    def key(self):
        if not self._key:
            self._key = key_of(self.key_file)
        return self._key

    def own_address(self):
        return own_address(self.variable, self.port)

    def publish(self, is_enabled=True, extra=None):
        """Grava o arquivo que os outros apps leem ou, desligado, apaga. extra: campos a mais nesta gravação."""
        try:
            if not is_enabled:
                if os.path.exists(self.share_file):
                    os.remove(self.share_file)
                return
            url, ip = self.own_address()
            now = datetime.now().astimezone() if self.share_file.endswith("integracao.json") else datetime.now()  # no correria.json, sem o fuso, como no contrato
            body = {**self.fields, **self.extras(), **(extra or {}), "versao": self.version, "url": url, "ip_url": ip, "chave": self.key(), "gravado_em": now.isoformat(timespec="seconds")}
            safe_files.write(self.share_file, json.dumps(body, ensure_ascii=False, indent=1), 0o600)
        except OSError as e:
            self.log(f"Ligação com os outros módulos: não consegui gravar {self.share_file} ({e})")

    def authorized(self, headers, mark=True):
        h = headers.get("Authorization") or ""
        ok = h.startswith("Bearer ") and hmac.compare_digest(h[7:].strip().encode(), self.key().encode())
        if ok and mark:
            self.last = {"app": (headers.get("X-App") or "outro módulo")[:40], "em": self.now()}
        return ok
