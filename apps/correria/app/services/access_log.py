"""O que cada IA conectada leu pelo conector MCP nos últimos 7 dias e de onde o Claude entrou.

- A lista guarda só o nome da ferramenta e quantas vezes, por dia: nunca o que ela devolveu nem o que a IA pediu.
- O Claude de fora entra sempre pelos endereços da Anthropic. Uma conexão dele usada de outro endereço é um acesso copiado: quem
administra recebe um aviso. Todos que usam o Claude saem pelos mesmos endereços, então estar neles não prova quem é: por isso o app avisa
e nunca bloqueia.
- O endereço de quem chamou só vale quando dá para confiar nele; na dúvida, nada é avisado.

Tudo fica em /data/acessos.json, fora do backup."""
import ipaddress
import json
import os
import threading
import time
from datetime import date, datetime, timedelta

from data import tables
from integrations import notebook
from services import known_networks
import settings
from shared import safe_files

HA_APPS = ipaddress.ip_network("172.30.32.0/23")  # a rede dos apps do Home Assistant: é de lá que o Cloudflared chama
DAYS = 7
REPEATS = 7 * 86400  # o mesmo lugar não avisa de novo antes disso
PAUSE = 3600  # entre um aviso e outro da mesma conexão, também de outro lugar
CLOUDFLARE = known_networks.CloudflareList(os.path.join(settings.DATA_DIR, "redes_cloudflare.json"), lambda: tables.address("cloudflare_ips"), lambda: tables.networks(known_networks.CLOUDFLARE), settings.log)


def _ip(t):
    try:
        ip = ipaddress.ip_address(str(t or "").strip().partition("%")[0])
    except ValueError:
        return None
    return getattr(ip, "ipv4_mapped", None) or ip


def _at(ip, networks):
    return any(ip in r for r in networks)


def from_where(pair, header=None, home_ip=lambda: ""):
    """O endereço de quem chamou, ou None quando não dá para saber. par: o outro lado da conexão. cabecalho: o CF-Connecting-IP, só na
    porta do túnel; ele vale quando quem o entrega é o túnel (um app do Home Assistant, ou o próprio computador dele): na rede de casa,
    qualquer um escreveria nele o que quisesse."""
    ip = _ip(pair)
    if header is not None:
        ip = _ip(header) if ip and (ip in HA_APPS or str(ip) == home_ip()) else None
    return None if not ip or _at(ip, known_networks.INSIDE) or _at(ip, CLOUDFLARE.networks()) else ip


def from_claude(ip):
    return _at(ip, known_networks.read(tables.networks(known_networks.CLAUDE), known_networks.CLAUDE))


def place(ip):
    """A rede do endereço: quem está nela com outro número é o mesmo lugar."""
    return str(ipaddress.ip_network(f"{ip}/{24 if ip.version == 4 else 48}", strict=False))


class AccessLog:
    def __init__(self, file, log=print, now=time.time):
        self.file, self.log, self.now = file, log, now
        self.lock, self.d, self.dirty = threading.RLock(), None, False

    # ---- o arquivo: {comecou: dia, nomes: {ferramenta: [app, título]}, ias: {conexão: {dias: {dia: {ferramenta: vezes}}, avisos: {lugar: quando}, celulares: []}}}
    def data(self):
        """Com a trava."""
        if self.d is None:
            d = safe_files.read_dict(self.file)
            dic = lambda v: v if isinstance(v, dict) else {}  # noqa: E731
            num = lambda v: {k: n for k, n in dic(v).items() if isinstance(n, (int, float)) and not isinstance(n, bool)}  # noqa: E731
            self.d = {"comecou": d["comecou"] if isinstance(d.get("comecou"), str) and _day(d["comecou"]) else self._today().isoformat(),
                      "nomes": {k: v for k, v in dic(d.get("nomes")).items() if isinstance(v, list) and len(v) == 2 and all(isinstance(x, str) for x in v)},
                      "ias": {c: {"dias": {k: num(v) for k, v in dic(i.get("dias")).items() if _day(k)}, "avisos": num(i.get("avisos")),
                                  "celulares": [x for x in i.get("celulares") or [] if isinstance(x, str)] if isinstance(i.get("celulares"), list) else []}
                              for c, i in dic(d.get("ias")).items() if isinstance(i, dict)}}
        return self.d

    def _today(self):
        return datetime.fromtimestamp(self.now()).date()

    def _ia(self, con):
        return self.data()["ias"].setdefault(con, {"dias": {}, "avisos": {}, "celulares": []})

    def stash(self, alive=None):
        """De minuto em minuto, se algo mudou: fora o que passou de 7 dias e as conexões que não existem mais."""
        with self.lock:
            d, cutoff = self.data(), (self._today() - timedelta(days=DAYS - 1)).isoformat()
            for c in [c for c in d["ias"] if alive is not None and c not in alive]:
                del d["ias"][c]
                self.dirty = True
            if not self.dirty:
                return
            for i in d["ias"].values():
                i["dias"] = {k: v for k, v in i["dias"].items() if k >= cutoff}
                i["avisos"] = {k: v for k, v in i["avisos"].items() if self.now() - v < REPEATS}
            used = {f for i in d["ias"].values() for v in i["dias"].values() for f in v}
            d["nomes"] = {k: v for k, v in d["nomes"].items() if k in used}
            try:
                notebook.write_owner_only(self.file, json.dumps(d, ensure_ascii=False))
                self.dirty = False
            except OSError as e:
                self.log("Conector MCP: não consegui guardar o que as IAs leram:", e)

    def forget(self):
        """O Começar do zero."""
        with self.lock:
            self.d, self.dirty = {"comecou": self._today().isoformat(), "nomes": {}, "ias": {}}, True
            self.stash()

    # ---- o que leu
    def has_read(self, con, f):
        """Mais uma leitura desta conexão: só o nome da ferramenta."""
        with self.lock:
            name, today = f["id"], self._today().isoformat()
            self.data()["nomes"][name] = [str(f["app"]["nome"]), str(f["titulo"])]
            day = self._ia(con)["dias"].setdefault(today, {})
            day[name] = day.get(name, 0) + 1
            self.dirty = True

    def public_item(self, con, created=""):
        """{desde: o dia, quando ainda não faz 7 dias; apps: [{nome, itens: [[o título, quantas vezes]]}]}, do mais lido para o menos."""
        with self.lock:
            d, today = self.data(), self._today()
            cutoff, total = (today - timedelta(days=DAYS - 1)).isoformat(), {}
            for day, v in (d["ias"].get(con) or {"dias": {}})["dias"].items():
                for f, n in v.items() if day >= cutoff else ():
                    if f in d["nomes"]:
                        app, title = d["nomes"][f]
                        total.setdefault(app, {}).setdefault(title, 0)
                        total[app][title] += n
        since = max(d["comecou"], str(created or "")[:10])
        apps = [{"nome": a, "itens": sorted(([t, n] for t, n in x.items()), key=lambda i: (-i[1], i[0]))} for a, x in total.items()]
        return {"desde": since if since > cutoff else "", "apps": sorted(apps, key=lambda a: (-sum(n for _, n in a["itens"]), a["nome"]))}

    # ---- de onde entrou
    def strange(self, con, ip):
        """Este acesso pede um aviso? Só o de fora das faixas do Claude, uma vez por lugar e com uma hora entre um e outro. Já conta como
        avisado: dois pedidos juntos não avisam duas vezes (o que não saiu volta pelo did_not_go)."""
        if ip is None or from_claude(ip):
            return False
        with self.lock:
            notices, now, where = self._ia(con)["avisos"], self.now(), place(ip)
            if now - notices.get(where, float("-inf")) < REPEATS or any(now - t < PAUSE for t in notices.values()):
                return False
            notices[where] = now
            self.dirty = True
            return True

    def did_not_go(self, con, ip):
        """O aviso não chegou a ninguém: daqui a 10 minutos, tenta de novo."""
        with self.lock:
            notices = self._ia(con)["avisos"]
            notices.pop(place(ip), None)
            notices["tentou"] = self.now() - PAUSE + 600

    def notified_items(self, con, phones):
        with self.lock:
            self._ia(con)["celulares"] = list(phones)
            self.dirty = True

    def remove(self, con):
        """A conexão acabou. Devolve os celulares que têm um aviso dela."""
        with self.lock:
            i = self.data()["ias"].pop(con, None)
            self.dirty = self.dirty or i is not None
            return (i or {}).get("celulares") or []


def _day(t):
    try:
        return bool(date.fromisoformat(t))
    except ValueError:
        return False
