"""As tabelas que mudam por decisão de fora (lei, lista do governo, imposto): a original fica no GitHub (CorrerIA-Code/.github, pasta tables), e cada casa baixa uma
cópia por dia para /data/tabelas. Vale a mais nova entre a baixada e a que veio com o módulo; sem internet, ou com uma tabela que não confere, fica a
que estava.

Cada tabela: {"name", "updated": "AAAA-MM-DD", "source", "data"}. Quem usa dá o que confere o data (levanta ValueError)."""
import contextlib
import json
import os
import re
import threading
import time
import urllib.parse
import urllib.request
from datetime import date, timedelta

from shared import internet

BASE = os.environ.get("TABELAS_URL") or "https://raw.githubusercontent.com/CorrerIA-Code/.github/main/tables"
MAX_BYTES = 2 * 1024 * 1024
EVERY, RETRY = 23 * 3600, 6 * 3600  # quem corrige a tabela não espera uma semana para as casas receberem
DAY = re.compile(r"\d{4}-\d{2}-\d{2}")


def _check(table, name, valid, today):
    """A tabela inteira conferida, ou ValueError. today vazio: sem conferir se a data já chegou (a que veio com o módulo vale sempre, mesmo com o relógio da máquina atrasado)."""
    if not isinstance(table, dict) or table.get("name") != name:
        raise ValueError("não é esta tabela")
    updated = table.get("updated")
    if not isinstance(updated, str) or not DAY.fullmatch(updated) or today and date.fromisoformat(updated) > today + timedelta(days=2):
        raise ValueError("a data não vale")
    valid(table.get("data"))
    return table


def bundled(name):
    """O data da tabela que veio com o módulo: a que vale até o LiveTables achar uma mais nova."""
    with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tables", f"{name}.json"), encoding="utf-8") as f:
        return json.load(f)["data"]


def is_day(value):
    """AAAA-MM-DD de um dia que existe."""
    try:
        return isinstance(value, str) and date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


def check_addresses(data, domains):
    """Os endereços que o módulo usa ({nome: domínio}): cada um tem de ser https e do domínio de sempre, para nenhuma tabela levar a chave da pessoa a outro site."""
    for name, domain in domains.items():
        parts = urllib.parse.urlsplit(str(data.get(name) if isinstance(data, dict) else ""))
        if parts.scheme != "https" or parts.username or parts.query or parts.fragment or not re.fullmatch(rf"(?:[a-z0-9-]+\.)*{re.escape(domain)}", parts.netloc) or parts.path.endswith("/"):
            raise ValueError(f"o endereço {name}")


def is_page(value, domain="", schemes=("https",)):
    """Um endereço inteiro de uma página da internet, só com o que uma tabela pode dizer: sem usuário, sem porta e sem número no lugar do nome. domain: o domínio de quem é."""
    if not isinstance(value, str) or not value.isascii() or not value.isprintable() or " " in value or len(value) > 300:
        return False
    parts = urllib.parse.urlsplit(value)
    return parts.scheme in schemes and re.fullmatch(r"(?:[a-z0-9-]+\.)+[a-z]{2,}", parts.netloc) is not None and (not domain or f".{parts.netloc}".endswith(f".{domain}"))


class LiveTables:
    """valid: {nome: o que confere o data}. bundled: a pasta que vem com o módulo; saved: a das baixadas."""

    def __init__(self, valid, bundled, saved, log=lambda *a: None, changed=lambda name: None, base=BASE, clock=time.time, every=EVERY):
        self.valid, self.bundled, self.saved, self.log, self.changed, self.base, self.clock, self.every = valid, bundled, saved, log, changed, base, clock, every
        self._lock, self._tables, self._tried = threading.Lock(), {}, {}

    def _today(self):
        return date.fromtimestamp(self.clock())

    def _read(self, folder, name):
        with open(os.path.join(folder, f"{name}.json"), encoding="utf-8") as f:
            return _check(json.load(f), name, self.valid[name], None if folder == self.bundled else self._today())

    def table(self, name):
        """A tabela que vale agora."""
        with self._lock:
            if name not in self._tables:
                best = self._read(self.bundled, name)
                with contextlib.suppress(OSError, ValueError):
                    saved = self._read(self.saved, name)
                    best = saved if saved["updated"] >= best["updated"] else best
                self._tables[name] = best
            return self._tables[name]

    def data(self, name):
        return self.table(name)["data"]

    def updated(self, name):
        """O dia em que a tabela foi conferida."""
        return self.table(name)["updated"]

    def list(self, titles):
        """Para a tela: [{nome, conferida, fonte}], com o nome que a pessoa lê, só das que estão em titles."""
        return [{"nome": title, "conferida": self.updated(n), "fonte": self.table(n)["source"]} for n, title in titles.items()]

    def _download(self, name):
        req = urllib.request.Request(f"{self.base}/{name}.json", headers={"User-Agent": "CorrerIA", "Accept": "application/json"})
        with internet.open_(req, timeout=20) as r:
            raw = r.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise ValueError("a tabela veio grande demais")
        return raw, _check(json.loads(raw), name, self.valid[name], self._today())

    def _save(self, name, raw):
        os.makedirs(self.saved, exist_ok=True)
        path = os.path.join(self.saved, f"{name}.json")
        with open(path + ".tmp", "wb") as f:
            f.write(raw)
        os.replace(path + ".tmp", path)

    def _due(self, name):
        """Uma vez por dia, ou a cada every segundos; falhou, de novo em 6 horas. O dia da última vez é o do arquivo, para um reinício não perguntar tudo de novo."""
        tried, ok = self._tried.get(name, (0, False))
        if not tried:
            with contextlib.suppress(OSError):
                tried, ok = os.path.getmtime(os.path.join(self.saved, f"{name}.json")), True
        return self.clock() - tried >= (self.every if ok else RETRY)

    def did_not_come(self, name):
        """A última tentativa de baixar esta tabela falhou: vale a que já estava aqui."""
        return self._tried.get(name, (0, True))[1] is False

    def refresh(self, force=False):
        """Baixa as que estão na hora (force: todas); devolve {"changed", "failed"}: os nomes das que mudaram e das que não vieram."""
        out = {"changed": [], "failed": []}
        for name in self.valid:
            if not force and not self._due(name):
                continue
            self._tried[name] = (self.clock(), False)
            try:
                raw, new = self._download(name)
                before = self.table(name)
                self._save(name, raw)
            except (OSError, ValueError) as e:
                out["failed"].append(name)
                self.log(f"Tabela {name}: fica a de {self.updated(name)} ({type(e).__name__})")
                continue
            self._tried[name] = (self.clock(), True)
            if new["updated"] > before["updated"] or new["updated"] == before["updated"] and new != before:  # corrigida duas vezes no mesmo dia
                with self._lock:
                    self._tables[name] = new
                self.log(f"Tabela {name}: nova, de {new['updated']}")
                self.changed(name)
                out["changed"].append(name)
        return out
