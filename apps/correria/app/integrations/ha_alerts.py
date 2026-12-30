"""A versão da casa tem uma falha grave que já foi corrigida? Uma vez por dia, o app lê as duas listas oficiais: a de alertas
(alerts.home-assistant.io) e os avisos de segurança do home-assistant/core, no GitHub. Sai daqui só o pedido das duas páginas, sem nada
da casa. Sem internet, vale o que já se sabia, e tenta de novo na hora seguinte.

Só conta o que a casa resolve atualizando o Home Assistant:
- da lista de alertas, os do próprio Home Assistant (os outros são de uma integração) com a versão que resolve;
- dos avisos de segurança, os graves e os críticos do Core, com a versão que corrige. As faixas são escritas à mão, cada uma de um jeito;
a que não dá para entender fica de fora, sem alarme falso.

O arquivo, fora do backup, guarda o que veio e a versão já avisada: a mesma correção, nas duas listas, avisa uma vez só. Guarda também desde
quando uma lista não abre, para a tela dizer depois de STALE_DAYS dias."""
import json
import re
import threading
import time
import urllib.request
from datetime import datetime

from ai import central as C
from data import tables
from shared import safe_files

ALL_LISTS = {"alertas": "ha_alerts", "falhas": "ha_advisories"}  # o nome de cada endereço na tabela service-addresses
QUERY = {"falhas": "?state=published&per_page=100"}
FIELDS = {"alertas": {"integrations", "homeassistant"}, "falhas": {"severity", "state", "vulnerabilities"}}  # sem eles, a lista mudou de forma
STALE_DAYS = 3
PHONE_APPS = {"ios", "android"}  # o aplicativo do celular às vezes vem com o nome do Home Assistant
DAY_MON = 24 * 3600
MAX_BYTES = 8_000_000
DAYTIME = range(8, 22)  # as horas em que o aviso sai: a correção é de hoje, e não das 3 da manhã
VERSION = r"(20\d\d)\.(\d{1,2})(?:\.(\d+))?((?:b|rc|\.?dev)\d*)?"
VERSION_RE = re.compile(VERSION)
SECURITY_RE = re.compile(r"secur|vulnerab|GHSA|CVE", re.I)


def address(k):
    return tables.address(ALL_LISTS[k]) + QUERY.get(k, "")


def _letters(name):
    return re.sub(r"[^a-z0-9]", "", str(name or "").lower())


def core_names():
    """Como o Core aparece nas listas, escritas à mão («Home Assistant», «homeassistant», «Home Assistant Core»): o dono e o repositório do endereço das falhas."""
    owner, repository = tables.address(ALL_LISTS["falhas"]).split("/")[4:6]
    return {_letters(owner), _letters(owner + repository)}


def version(text):
    """«2026.12.2» em (2026, 12, 2, 1), para comparar; a de teste (2026.12.2b1) vem antes da final. None no que não é uma versão."""
    m = VERSION_RE.match(str(text or "").strip())
    return (int(m[1]), int(m[2]), int(m[3] or 0), 0 if m[4] else 1) if m else None


def spelled_out(v):
    return f"{v[0]}.{v[1]}.{v[2]}"


def of_alerts(item_list):
    """[{de, corrigido, seguranca}] da lista de alertas."""
    out, names = [], core_names()
    for a in item_list if isinstance(item_list, list) else []:
        ha = a.get("homeassistant") if isinstance(a, dict) else None
        of_ha = any(isinstance(i, dict) and _letters(i.get("package")) in names for i in (a.get("integrations") or [] if isinstance(a, dict) else []))
        end = version(ha.get("resolved_in_version")) if isinstance(ha, dict) else None
        if of_ha and end:
            src = version(ha.get("affected_from_version") or ha.get("min"))
            out.append({"de": spelled_out(src) if src else "", "corrigido": spelled_out(end), "seguranca": bool(SECURITY_RE.search(str(a.get("title") or "")))})
    return out


def band(vulnerable, fixed_versions):
    """(desde qual versão, a que corrige), ou None sem entender. «< 2026.6.0» e «2026.6.0»; «2025.1.0 to 2025.10.1» e «2025.10.2
    and newer»; «2025.1.4<» e «>2026.06» (a seguinte a ela)."""
    end, range_ = re.search(r"([>＞])?(=)?\s*" + VERSION, str(fixed_versions or "")), str(vulnerable or "")
    if not end:
        return None
    v = version(end[0].lstrip(">＞= "))
    if end[1] and not end[2]:
        v = (v[0], v[1], v[2] + 1, 1)
    # o começo: a primeira de duas («X to Y», «>= X, < Y») ou a que vem com o sinal de maior; «< Y» não tem começo
    every_one = [version(m[0]) for m in VERSION_RE.finditer(range_)]
    src = every_one[0] if len(every_one) > 1 or every_one and not re.search(r"[<≤]=?\s*20\d\d", range_) else None
    return src, v


def of_failures(item_list):
    """[{de, corrigido, seguranca}] da lista de falhas corrigidas."""
    out, names = [], core_names()
    for a in item_list if isinstance(item_list, list) else []:
        if not isinstance(a, dict) or a.get("severity") not in ("high", "critical") or a.get("withdrawn_at") or a.get("state") != "published":
            continue
        for x in a.get("vulnerabilities") or []:
            p = (x.get("package") if isinstance(x, dict) else None) or {}
            if _letters(p.get("name") or p.get("ecosystem")) not in names or str(p.get("ecosystem") or "").lower() in PHONE_APPS:
                continue
            f = band(x.get("vulnerable_version_range"), x.get("patched_versions"))
            if f:
                out.append({"de": spelled_out(f[0]) if f[0] else "", "corrigido": spelled_out(f[1]), "seguranca": True})
    return out


READ = {"alertas": of_alerts, "falhas": of_failures}


def reaches(of_home, items):
    """O que a casa tem de atualizar: {corrigido (a mais nova das que resolvem), seguranca}, ou None."""
    v = version(of_home)
    grab = [x for x in items if v and (not x["de"] or v >= version(x["de"])) and v < version(x["corrigido"])]
    return {"corrigido": max((x["corrigido"] for x in grab), key=version), "seguranca": any(x["seguranca"] for x in grab)} if grab else None


def sentence(u):
    """O porquê, para o aviso no celular e para quem pergunta à IA."""
    return f"A {u['corrigido']} corrige {'uma falha de segurança' if u['seguranca'] else 'um problema'} grave da versão da casa."


def download(url):
    # nada da casa no pedido: nem a versão dela, nem o nome do app
    req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read(MAX_BYTES))


class Alerts:
    def __init__(self, file, log=print, download=download, clock=time.time, now=datetime.now):
        self.file, self.log, self.download, self.clock, self.now = file, log, download, clock, now
        self.lock, self.silenced = threading.Lock(), set()

    def _read(self):
        """{alertas, falhas: [os itens], alertas_em, falhas_em, avisado}, só com o que vale (o arquivo pode ter estragado)."""
        d = safe_files.read_dict(self.file)
        serve = lambda x: isinstance(x, dict) and version(x.get("corrigido")) and (not x.get("de") or version(x["de"]))  # noqa: E731
        out = {"avisado": d["avisado"] if version(d.get("avisado")) else ""}
        for k in ALL_LISTS:
            at = d.get(f"{k}_em")
            out[k] = [{"de": str(x.get("de") or ""), "corrigido": str(x["corrigido"]), "seguranca": x.get("seguranca") is True} for x in d.get(k) or [] if serve(x)] if isinstance(d.get(k), list) else []
            out[f"{k}_em"] = at if isinstance(at, (int, float)) and not isinstance(at, bool) else 0
            failing = d.get(f"{k}_sem_ler_desde")
            out[f"{k}_sem_ler_desde"] = failing if isinstance(failing, (int, float)) and not isinstance(failing, bool) else 0
        return out

    def _write(self, d):
        try:
            C._write_json(self.file, d)
        except OSError as e:
            self.log("Correção urgente do Home Assistant: não consegui guardar:", e)

    def check(self):
        """Lê de novo as listas com mais de um dia. O que falhou fica como estava, para a próxima hora."""
        with self.lock:
            d, changed = self._read(), False
            for k in ALL_LISTS:
                if 0 <= self.clock() - d[f"{k}_em"] < DAY_MON:
                    continue
                try:
                    item_list = self.download(address(k))
                    if not isinstance(item_list, list) or item_list and not any(isinstance(x, dict) and FIELDS[k] <= x.keys() for x in item_list):
                        raise ValueError("a lista mudou de formato")
                    d.update({k: READ[k](item_list), f"{k}_em": self.clock(), f"{k}_sem_ler_desde": 0})
                    changed = True
                    self.silenced.discard(k)
                except Exception as e:  # noqa: BLE001 (sem internet, o site fora do ar ou com outro formato)
                    if k not in self.silenced:  # uma vez só, até voltar
                        self.log(f"Correção urgente do Home Assistant: não consegui ler a lista de {k}:", str(e) or type(e).__name__)
                    self.silenced.add(k)
                    if not 0 < d[f"{k}_sem_ler_desde"] <= self.clock():
                        d[f"{k}_sem_ler_desde"], changed = self.clock(), True
            if changed:
                self._write(d)

    def stale_since(self):
        """O dia (AAAA-MM-DD) em que uma das listas parou de abrir, quando já faz STALE_DAYS dias; vazio com as duas em dia."""
        d = self._read()
        since = min((d[f"{k}_sem_ler_desde"] for k in ALL_LISTS if d[f"{k}_sem_ler_desde"]), default=0)
        return datetime.fromtimestamp(since).strftime("%Y-%m-%d") if since and self.clock() - since >= STALE_DAYS * DAY_MON else ""

    def to(self, of_home):
        """{corrigido, seguranca} da correção que falta nesta versão, ou None."""
        d = self._read()
        return reaches(of_home, d["alertas"] + d["falhas"])

    def notify(self, u, do_send):
        """Uma vez por correção: a mesma versão (ou uma mais velha) não avisa de novo. mandar diz se algum celular recebeu; se nenhum, fica para a
        próxima hora."""
        with self.lock:
            d = self._read()
            if not u or self.now().hour not in DAYTIME or d["avisado"] and version(u["corrigido"]) <= version(d["avisado"]) or not do_send():
                return False
            self._write({**d, "avisado": u["corrigido"]})
            return True
