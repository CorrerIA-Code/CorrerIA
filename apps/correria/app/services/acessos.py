"""O que cada IA conectada leu pelo conector MCP nos últimos 7 dias e de onde o Claude entrou.

- A lista guarda só o nome da ferramenta e quantas vezes, por dia: nunca o que ela devolveu nem o que a IA pediu. O que as IAs mudam já
  fica nas Últimas mudanças.
- O Claude de fora (claude.ai, o do computador e o do celular) entra sempre pelos endereços da Anthropic. Uma conexão dele usada de outro
  endereço é um acesso copiado: quem administra recebe um aviso. Todos que usam o Claude saem pelos mesmos endereços: estar neles não prova
  quem é. Por isso o app avisa e nunca bloqueia.
- O endereço de quem chamou só vale quando dá para confiar nele; na dúvida, nada é avisado.

Tudo fica em /data/acessos.json, fora do backup. Só biblioteca padrão."""
import ipaddress
import json
import threading
import time
from datetime import date, datetime, timedelta

from ai import central as C
from integrations import notebook

_redes = lambda *r: tuple(ipaddress.ip_network(x) for x in r)  # noqa: E731
# De onde o Claude chama um conector: os «Outbound IP addresses» de https://platform.claude.com/docs/en/api/ip-addresses, lidos em
# 26/12/2026. Mudou lá, muda só aqui. O IPv6 é o das entradas da Anthropic: para as saídas, a página só dá o IPv4
FAIXAS_CLAUDE = _redes("160.79.104.0/21", "153.61.208.0/20", "2607:6bc0::/48")
# A Cloudflare (https://www.cloudflare.com/ips): o endereço da casa com a nuvem laranja chega por ela, e qualquer cliente dela também.
# Sem o túnel, não dá para saber quem está por trás
FAIXAS_CLOUDFLARE = _redes("173.245.48.0/20", "103.21.244.0/22", "103.22.200.0/22", "103.31.4.0/22", "141.101.64.0/18", "108.162.192.0/18", "190.93.240.0/20", "188.114.96.0/20",
                           "197.234.240.0/22", "198.41.128.0/17", "162.158.0.0/15", "104.16.0.0/13", "104.24.0.0/14", "172.64.0.0/13", "131.0.72.0/22", "2400:cb00::/32",
                           "2606:4700::/32", "2803:f800::/32", "2405:b500::/32", "2405:8100::/32", "2a06:98c0::/29", "2c0f:f248::/32")
APPS_DO_HA = ipaddress.ip_network("172.30.32.0/23")  # a rede dos apps do Home Assistant: é de lá que o Cloudflared chama
# o que não é um endereço da internet: a rede de casa, a do roteador da operadora (CGNAT), o Pseudo IPv4 da Cloudflare
DE_DENTRO = _redes("0.0.0.0/8", "10.0.0.0/8", "100.64.0.0/10", "127.0.0.0/8", "169.254.0.0/16", "172.16.0.0/12", "192.168.0.0/16", "224.0.0.0/3", "::/127", "fc00::/7", "fe80::/10", "ff00::/8")
DIAS = 7
REPETE = 7 * 86400  # o mesmo lugar não avisa de novo antes disso
PAUSA = 3600  # entre um aviso e outro da mesma conexão, também de outro lugar


def _ip(t):
    try:
        ip = ipaddress.ip_address(str(t or "").strip().partition("%")[0])
    except ValueError:
        return None
    return getattr(ip, "ipv4_mapped", None) or ip


def _em(ip, redes):
    return any(ip in r for r in redes)


def de_onde(par, cabecalho=None, ip_da_casa=lambda: ""):
    """O endereço de quem chamou, ou None quando não dá para saber. par: o outro lado da conexão. cabecalho: o CF-Connecting-IP, só na
    porta do túnel; ele vale quando quem o entrega é o túnel (um app do Home Assistant, ou o próprio computador dele): na rede de casa,
    qualquer um escreveria nele o que quisesse."""
    ip = _ip(par)
    if cabecalho is not None:
        ip = _ip(cabecalho) if ip and (ip in APPS_DO_HA or str(ip) == ip_da_casa()) else None
    return None if not ip or _em(ip, DE_DENTRO) or _em(ip, FAIXAS_CLOUDFLARE) else ip


def do_claude(ip):
    return _em(ip, FAIXAS_CLAUDE)


def lugar(ip):
    """A rede do endereço: quem está nela com outro número é o mesmo lugar."""
    return str(ipaddress.ip_network(f"{ip}/{24 if ip.version == 4 else 48}", strict=False))


class Acessos:
    def __init__(self, arq, log=print, agora=time.time):
        self.arq, self.log, self.agora = arq, log, agora
        self.trava, self.d, self.sujo = threading.RLock(), None, False

    # ---- o arquivo: {comecou: dia, nomes: {ferramenta: [app, título]}, ias: {conexão: {dias: {dia: {ferramenta: vezes}}, avisos: {lugar: quando}, celulares: []}}}
    def dados(self):
        """Com a trava."""
        if self.d is None:
            d = C._ler_json(self.arq)
            dic = lambda v: v if isinstance(v, dict) else {}  # noqa: E731
            num = lambda v: {k: n for k, n in dic(v).items() if isinstance(n, (int, float)) and not isinstance(n, bool)}  # noqa: E731
            self.d = {"comecou": d["comecou"] if isinstance(d.get("comecou"), str) and _dia(d["comecou"]) else self._hoje().isoformat(),
                      "nomes": {k: v for k, v in dic(d.get("nomes")).items() if isinstance(v, list) and len(v) == 2 and all(isinstance(x, str) for x in v)},
                      "ias": {c: {"dias": {k: num(v) for k, v in dic(i.get("dias")).items() if _dia(k)}, "avisos": num(i.get("avisos")),
                                  "celulares": [x for x in i.get("celulares") or [] if isinstance(x, str)] if isinstance(i.get("celulares"), list) else []}
                              for c, i in dic(d.get("ias")).items() if isinstance(i, dict)}}
        return self.d

    def _hoje(self):
        return datetime.fromtimestamp(self.agora()).date()

    def _ia(self, con):
        return self.dados()["ias"].setdefault(con, {"dias": {}, "avisos": {}, "celulares": []})

    def guardar(self, vivas=None):
        """De minuto em minuto, se algo mudou: fora o que passou de 7 dias e as conexões que não existem mais."""
        with self.trava:
            d, corte = self.dados(), (self._hoje() - timedelta(days=DIAS - 1)).isoformat()
            for c in [c for c in d["ias"] if vivas is not None and c not in vivas]:
                del d["ias"][c]
                self.sujo = True
            if not self.sujo:
                return
            for i in d["ias"].values():
                i["dias"] = {k: v for k, v in i["dias"].items() if k >= corte}
                i["avisos"] = {k: v for k, v in i["avisos"].items() if self.agora() - v < REPETE}
            usadas = {f for i in d["ias"].values() for v in i["dias"].values() for f in v}
            d["nomes"] = {k: v for k, v in d["nomes"].items() if k in usadas}
            try:
                notebook.gravar_so_dono(self.arq, json.dumps(d, ensure_ascii=False))
                self.sujo = False
            except OSError as e:
                self.log("Conector MCP: não consegui guardar o que as IAs leram:", e)

    def esquecer(self):
        """O Começar do zero."""
        with self.trava:
            self.d, self.sujo = {"comecou": self._hoje().isoformat(), "nomes": {}, "ias": {}}, True
            self.guardar()

    # ---- o que leu
    def leu(self, con, f):
        """Mais uma leitura desta conexão: só o nome da ferramenta."""
        with self.trava:
            nome, hoje = f["id"], self._hoje().isoformat()
            self.dados()["nomes"][nome] = [str(f["app"]["nome"]), str(f["titulo"])]
            dia = self._ia(con)["dias"].setdefault(hoje, {})
            dia[nome] = dia.get(nome, 0) + 1
            self.sujo = True

    def publico(self, con, criado=""):
        """{desde: o dia, quando ainda não faz 7 dias; apps: [{nome, itens: [[o título, quantas vezes]]}]}, do mais lido para o menos."""
        with self.trava:
            d, hoje = self.dados(), self._hoje()
            corte, soma = (hoje - timedelta(days=DIAS - 1)).isoformat(), {}
            for dia, v in (d["ias"].get(con) or {"dias": {}})["dias"].items():
                for f, n in v.items() if dia >= corte else ():
                    if f in d["nomes"]:
                        app, titulo = d["nomes"][f]
                        soma.setdefault(app, {}).setdefault(titulo, 0)
                        soma[app][titulo] += n
        desde = max(d["comecou"], str(criado or "")[:10])
        apps = [{"nome": a, "itens": sorted(([t, n] for t, n in x.items()), key=lambda i: (-i[1], i[0]))} for a, x in soma.items()]
        return {"desde": desde if desde > corte else "", "apps": sorted(apps, key=lambda a: (-sum(n for _, n in a["itens"]), a["nome"]))}

    # ---- de onde entrou
    def estranho(self, con, ip):
        """Este acesso pede um aviso? Só o de fora das faixas do Claude, uma vez por lugar e com uma hora entre um e outro. Já conta como
        avisado: dois pedidos juntos não avisam duas vezes (o que não saiu volta pelo nao_foi)."""
        if ip is None or do_claude(ip):
            return False
        with self.trava:
            avisos, agora, onde = self._ia(con)["avisos"], self.agora(), lugar(ip)
            if agora - avisos.get(onde, float("-inf")) < REPETE or any(agora - t < PAUSA for t in avisos.values()):
                return False
            avisos[onde] = agora
            self.sujo = True
            return True

    def nao_foi(self, con, ip):
        """O aviso não chegou a ninguém: daqui a 10 minutos, tenta de novo."""
        with self.trava:
            avisos = self._ia(con)["avisos"]
            avisos.pop(lugar(ip), None)
            avisos["tentou"] = self.agora() - PAUSA + 600

    def avisados(self, con, celulares):
        with self.trava:
            self._ia(con)["celulares"] = list(celulares)
            self.sujo = True

    def tirar(self, con):
        """A conexão acabou. Devolve os celulares que têm um aviso dela."""
        with self.trava:
            i = self.dados()["ias"].pop(con, None)
            self.sujo = self.sujo or i is not None
            return (i or {}).get("celulares") or []


def _dia(t):
    try:
        return bool(date.fromisoformat(t))
    except ValueError:
        return False
