"""A luz por horário compensa? Os últimos meses do medidor refeitos com os preços oficiais da distribuidora, na tarifa convencional (um
preço só) e na branca (três preços, conforme a hora). E a bandeira do mês, sem IA.

De onde vem: os dados abertos da ANEEL, sem chave; o pedido leva só o nome da distribuidora. A ficha de cada conjunto diz qual é o arquivo de hoje, e as
colunas são achadas pelo sentido do nome. As horas de cada uma não estão lá: vêm de uma tabela (peak_hours.py), e a pessoa pode mudar.

A conta: o preço oficial vem sem os impostos. O preço do kWh que a casa paga dividido pelo oficial diz quanto somar, e a mesma proporção
vale para os três da branca. Sábado, domingo e feriado nacional são sempre o mais barato. O A mais (%) da Conta de luz fica fora: a
iluminação pública não muda com a hora."""
import http.client
import json
import os
import re
import threading
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta

from data import tables
from services import calc, peak_hours

TEST_SITE = os.environ.get("GERENCIA_ANEEL")  # só para testes
RATES, FLAGS = "aneel_rates", "aneel_flags"  # os conjuntos, na service-addresses.json: …/dataset/<conjunto>
# {o que se lê: como a coluna se chama, em minúsculas, sem acento nem espaço}. O robot/energy_rates.py confere toda semana com os mesmos nomes
COLUMNS = {
    RATES: {"company": r"(sig|nom|dsc)?(agente|distribuidora)", "cnpj": r".*cnpj.*", "start": r".*inicio.*vigencia.*", "end": r".*fim.*vigencia.*", "base": r".*base.*tarif.*", "subgroup": r".*subgrupo.*",
            "plan": r".*modalidade.*", "kind": r"(dsc|nom)?classe.*", "subkind": r".*subclasse.*", "detail": r".*detalhe.*", "period": r".*posto.*", "wires": r".*tusd.*", "energy": r"(vlr|valor)te"},
    FLAGS: {"month": r".*competencia.*", "flag": r"(nom|dsc|sig).*bandeira.*", "extra": r"(vlr|valor).*adicional.*bandeira.*"}}
# a casa comum (sem a tarifa social) em baixa tensão, no preço que vai para a conta
LOW_VOLTAGE, BY_HOUR, ONE_PRICE = "B1", "Branca", "convencional"
HOME = {"kind": "residencial", "subkind": "residencial", "base": "tarifa de aplicacao", "detail": "nao se aplica"}
PERIODS = {"ponta": "cara", "intermediario": "meio", "fora ponta": "barata"}
PONTA_MIN = 180  # a hora mais cara dura sempre 3 horas seguidas
MESES = 3
QUASE = 0.02  # até 2% de diferença, dá quase na mesma
LISTA_DIAS, PRECO_HORAS, TENTAR_HORAS = 7, 24, 3
COMPANY_ROWS = 400  # os preços de uma distribuidora, de todas as casas em baixa tensão, nos últimos anos


class Erro(Exception):
    pass


class SemPreco(Erro):
    pass


class Refused(Erro):
    """A ANEEL respondeu que não: o arquivo ou a coluna de antes não existe mais."""


def _plain(v):
    return " ".join(calc._sem_acento(str(v or "")).lower().split())


def _num(v):
    """«1.049,04» e «,00» em número; None no que não é."""
    try:
        return float(str(v).replace(".", "").replace(",", "."))
    except ValueError:
        return None


def pedir(dataset, action, **k):
    """O result de uma pergunta aos dados abertos (package_show ou datastore_search)."""
    base = TEST_SITE or tables.address(dataset).rpartition("/dataset/")[0]
    q = urllib.parse.urlencode({x: json.dumps(v) if isinstance(v, dict) else v for x, v in k.items()})
    req = urllib.request.Request(f"{base}/api/3/action/{action}?{q}", headers={"Accept": "application/json", "User-Agent": "GerencIA (Home Assistant)"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            result = json.loads(r.read(2_000_000))["result"]
        if not isinstance(result, dict):
            raise ValueError("a resposta veio de outro jeito")
        return result
    except urllib.error.HTTPError as e:
        raise (Refused if 400 <= e.code < 500 and e.code != 429 else Erro)(f"A ANEEL respondeu {e.code}") from e
    except (OSError, ValueError, KeyError, TypeError, http.client.HTTPException) as e:
        raise Erro(f"A ANEEL não respondeu: {e}") from e


def find_columns(names, wanted):
    """{o que se lê: o nome da coluna}, pelo sentido; None quando falta uma."""
    plain = {name: re.sub(r"[^a-z0-9]", "", _plain(name)) for name in names}
    found = {key: next((name for name, text in plain.items() if re.fullmatch(pattern, text)), None) for key, pattern in wanted.items()}
    return None if None in found.values() else found


def siglas(linhas, hoje):
    """As distribuidoras com a tarifa branca valendo hoje, pelo nome."""
    vale = {str(x.get("company") or "") for x in linhas if str(x.get("end") or "") >= hoje.isoformat() and _plain(x.get("company")) not in ("", "nao informado")}
    return sorted(vale, key=lambda s: calc._sem_acento(peak_hours.name(s)).lower())


def precos(linhas, hoje):
    """{comum, cara, meio, barata, desde, cnpj, sigla}: os preços de hoje, em reais por kWh, sem os impostos. None se falta algum."""
    out, last = {}, {}
    valem = [x for x in linhas if str(x.get("start") or "9") <= hoje.isoformat() <= str(x.get("end") or "") and all(_plain(x.get(k)) == v for k, v in HOME.items())]
    for x in sorted(valem, key=lambda x: str(x["start"])):  # duas valendo no mesmo dia: a mais nova
        plan = _plain(x.get("plan"))
        qual = "comum" if plan == ONE_PRICE else PERIODS.get(_plain(x.get("period"))) if plan == BY_HOUR.lower() else None
        fio, energia = _num(x.get("wires")), _num(x.get("energy"))
        if qual and fio is not None and energia is not None and fio + energia > 0:
            out[qual], last = round((fio + energia) / 1000, 6), x
    return {**out, "desde": str(last["start"])[:10], "cnpj": str(last.get("cnpj") or ""), "sigla": str(last.get("company") or "")} if len(out) == 4 else None


def bandeira(linhas, hoje):
    """{mes, nome, valor}: a deste mês, com os reais a mais por kWh; None se a ANEEL ainda não a pôs nos dados."""
    x = next((x for x in linhas if str(x.get("month") or "")[:7] == hoje.isoformat()[:7]), None)
    v = _num(x.get("extra")) if x else None
    cor = str(x.get("flag") or "")[:20].lower().replace(" p1", ", patamar 1").replace(" p2", ", patamar 2") if x else ""
    return {"mes": hoje.isoformat()[:7], "nome": cor, "valor": round(v / 1000, 6)} if v is not None else None


# ---- o consumo por hora

def meses_antes(hoje, n=MESES):
    """O dia 1 de cada um dos n meses inteiros antes deste, do mais velho ao mais novo."""
    out, d = [], hoje.replace(day=1)
    for _ in range(n):
        d = (d - timedelta(days=1)).replace(day=1)
        out.insert(0, d)
    return out


def pedido(sensor, agora):
    """O comando das estatísticas do Home Assistant: quanto o medidor andou em cada hora dos meses da conta, em kWh."""
    ini = agora.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    d = meses_antes(agora.date())[0]
    return {"type": "recorder/statistics_during_period", "start_time": ini.replace(year=d.year, month=d.month).isoformat(), "end_time": ini.isoformat(),
            "statistic_ids": [sensor], "period": "hour", "types": ["change"], "units": {"energy": "kWh"}}


def horas(r, sensor):
    """[(quando a hora começou, kWh)] da resposta."""
    out = []
    for x in (r.get(sensor) if isinstance(r, dict) else None) or []:
        n, t = (x.get("change"), x.get("start")) if isinstance(x, dict) else (None, None)
        if all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in (n, t)) and n >= 0:
            out.append((datetime.fromtimestamp(t / 1000), float(n)))
    return out


def partes(t, ini, antes=peak_hours.BETWEEN, depois=peak_hours.BETWEEN):
    """{cara, meio, barata}: quanto da hora que começa em t cai em cada preço (a hora mais cara pode começar às 18h30)."""
    if not calc.dia_util(t.date()):
        return {"cara": 0.0, "meio": 0.0, "barata": 1.0}
    a = t.hour * 60 + t.minute
    dentro = lambda x, y: max(0, min(a + 60, y) - max(a, x)) / 60  # noqa: E731
    cara = dentro(ini, ini + PONTA_MIN)
    lados = dentro(ini - antes, ini) + dentro(ini + PONTA_MIN, ini + PONTA_MIN + depois)
    return {"cara": cara, "meio": lados, "barata": 1 - cara - lados}


def comparar(linhas, preco, p, a_mais, quando, hoje):
    """Os últimos meses inteiros nas duas tarifas. preco: o do kWh que a casa paga; p: os oficiais (precos); a_mais: a bandeira do mês, em reais por
    kWh; quando: (antes, ini, depois), como no peak_hours.hours. {meses, kwh, hoje, hora, cara (% do consumo na hora mais cara)}; None sem um mês com consumo
    em quase todos os dias."""
    antes, ini, depois = quando
    fator = preco / (p["comum"] + a_mais)
    paga = {k: fator * (p[k] + a_mais) for k in ("cara", "meio", "barata")}
    por = {f"{d:%Y-%m}": {"dias": set(), "kwh": 0.0, "hora": 0.0, "cara": 0.0} for d in meses_antes(hoje)}
    for t, n in linhas:
        m = por.get(f"{t:%Y-%m}")
        if m:
            q = partes(t, ini, antes, depois)
            m["dias"].add(t.day)
            m["kwh"] += n
            m["hora"] += n * sum(q[k] * paga[k] for k in paga)
            m["cara"] += n * q["cara"]
    inteiros = {k: m for k, m in por.items() if len(m["dias"]) >= 25 and m["kwh"] > 0}
    if not inteiros:
        return None
    soma = lambda k: sum(m[k] for m in inteiros.values())  # noqa: E731
    return {"meses": len(inteiros), "kwh": round(soma("kwh"), 1), "hoje": round(soma("kwh") * preco, 2), "hora": round(soma("hora"), 2),
            "cara": round(100 * soma("cara") / soma("kwh"))}


def veredito(c):
    """«sim», «nao» ou «igual» (até 2% de diferença): a luz por horário compensa?"""
    d = c["hora"] - c["hoje"]
    return "igual" if abs(d) <= QUASE * c["hoje"] else "sim" if d < 0 else "nao"


def relogio(minutos):
    """1080 em «18h» e 1110 em «18h30»."""
    h, m = divmod(int(minutos) % 1440, 60)
    return f"{h}h{m:02d}" if m else f"{h}h"


# ---- guardado

class Aneel:
    """O que veio da ANEEL, num arquivo: a lista (uma semana), os preços (um dia) e a bandeira do mês. Sem resposta, vale o de antes."""

    def __init__(self, arq, log=print, pedir=pedir, agora=datetime.now):
        self.arq, self.log, self.pedir, self.agora, self.trava = arq, log, pedir, agora, threading.Lock()

    def ler(self):
        try:
            with open(self.arq, encoding="utf-8") as f:
                d = json.load(f)
            return d if isinstance(d, dict) else {}
        except (OSError, ValueError):
            return {}

    def _velho(self, em, horas_):
        try:
            return not timedelta(0) <= self.agora() - datetime.fromisoformat(str(em)) < timedelta(hours=horas_)
        except ValueError:
            return True

    def _guardar(self, **k):
        with self.trava:
            d = {**self.ler(), **k}
            try:
                with open(self.arq + ".tmp", "w", encoding="utf-8") as f:
                    json.dump(d, f, ensure_ascii=False)
                os.replace(self.arq + ".tmp", self.arq)
            except OSError as e:
                self.log("Luz por horário: não consegui guardar:", e)

    def _novo(self, chave, horas_, buscar, **vem_com):
        """O guardado, se é novo; senão, busca. A busca que falha não apaga o que havia: sem nada antes, o erro sobe."""
        d = self.ler()
        serve = d.get(chave) and all(d.get(k) == v for k, v in vem_com.items())
        if serve and not self._velho(d.get(chave + "_em"), horas_):
            return d[chave]
        try:
            v = buscar()
            if not v:
                raise SemPreco("a resposta veio sem os dados de hoje")
        except Erro as e:
            if serve:
                self.log("Luz por horário:", e)
                return d[chave]
            raise
        self._guardar(**{chave: v, chave + "_em": self.agora().isoformat(timespec="seconds"), **vem_com})
        return v

    def _find_file(self, dataset):
        """{"id", "colunas"}: o arquivo de hoje do conjunto, pela ficha dele. É o que tem todas as colunas que se lê; de dois assim, o que mudou por último."""
        def changed(r):
            return str(r.get("last_modified") or "")
        card = self.pedir(dataset, "package_show", id=tables.address(dataset).rpartition("/")[2])
        files = [r for r in card.get("resources") or [] if isinstance(r, dict) and r.get("id") and r.get("datastore_active") is True]
        for r in sorted(files, key=changed, reverse=True):
            names = [str(f.get("id")) for f in self.pedir(dataset, "datastore_search", resource_id=r["id"], limit=0).get("fields") or [] if isinstance(f, dict)]
            columns = find_columns(names, COLUMNS[dataset])
            if columns:
                return {"id": str(r["id"]), "colunas": columns}
        raise Erro("os dados abertos não têm mais as colunas de sempre")

    def _file(self, dataset, again=False):
        """O arquivo guardado, por uma semana; again: a ANEEL não o conhece mais."""
        d = self.ler()
        files = d["arquivos"] if isinstance(d.get("arquivos"), dict) else {}
        old = files.get(dataset) if isinstance(files.get(dataset), dict) else None
        serves = bool(old and isinstance(old.get("colunas"), dict) and set(old["colunas"]) == set(COLUMNS[dataset]))
        if serves and not again and not self._velho(old.get("em"), LISTA_DIAS * 24):
            return old
        try:
            new = {**self._find_file(dataset), "em": self.agora().isoformat(timespec="seconds")}
        except Erro as e:
            if not serves or again:
                raise
            self.log("Dados abertos da ANEEL:", e)
            return old
        self._guardar(arquivos={**files, dataset: new})
        return new

    def _rows(self, dataset, where=None, fields=(), sort="", **k):
        """As linhas da pergunta, com os nomes de dentro (os do COLUMNS)."""
        def ask(file):
            names = file["colunas"]
            more = {"filters": {names[x]: v for x, v in where.items()}} if where else {}
            more |= {"fields": ",".join(names[x] for x in fields), "distinct": "true"} if fields else {}
            found = self.pedir(dataset, "datastore_search", resource_id=file["id"], sort=f"{names[sort]} desc", **more, **k).get("records")
            return [{x: r.get(name) for x, name in names.items()} for r in found or [] if isinstance(r, dict)]
        try:
            return ask(self._file(dataset))
        except Refused:
            return ask(self._file(dataset, again=True))

    def lista(self):
        hoje = self.agora().date()
        return self._novo("lista", LISTA_DIAS * 24, lambda: siglas(self._rows(RATES, {"subgroup": LOW_VOLTAGE, "plan": BY_HOUR}, ("company", "end"), "end", limit=300), hoje))

    def precos(self, sigla):
        """Os preços de hoje. A distribuidora que mudou de nome é achada pelo CNPJ da última vez, e a sigla da resposta é a nova."""
        hoje, before = self.agora().date(), self.ler()
        cnpj = (before.get("precos") or {}).get("cnpj") if before.get("de") == sigla else None

        def ask(**who):
            return precos(self._rows(RATES, {"subgroup": LOW_VOLTAGE, **who}, sort="start", limit=COMPANY_ROWS), hoje)
        return self._novo("precos", PRECO_HORAS, lambda: ask(company=sigla) or (ask(cnpj=cnpj) if cnpj else None), de=sigla)

    def bandeira(self, buscar=True):
        """A deste mês, ou None. A ANEEL publica no fim do mês de antes ou nos primeiros dias: até lá, tenta de novo a cada 3 horas."""
        d, mes = self.ler(), self.agora().strftime("%Y-%m")
        b = d.get("bandeira") if isinstance(d.get("bandeira"), dict) else {}
        if b.get("mes") == mes:
            return b
        if buscar and self._velho(d.get("bandeira_em"), TENTAR_HORAS):
            b = None
            try:
                b = bandeira(self._rows(FLAGS, sort="month", limit=3), self.agora().date())
            except Erro as e:
                self.log("Bandeira da luz:", e)
            self._guardar(bandeira=b, bandeira_em=self.agora().isoformat(timespec="seconds"))
            return b
        return None
