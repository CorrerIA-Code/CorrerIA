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
PEAK_MIN = 180  # a hora mais cara dura sempre 3 horas seguidas
MONTHS = 3
ALMOST = 0.02  # até 2% de diferença, dá quase na mesma
DAY_LIST, PRICE_HOURS, RETRY_HOURS = 7, 24, 3
COMPANY_ROWS = 400  # os preços de uma distribuidora, de todas as casas em baixa tensão, nos últimos anos


class Err(Exception):
    pass


class NoPrice(Err):
    pass


class Refused(Err):
    """A ANEEL respondeu que não: o arquivo ou a coluna de antes não existe mais."""


def _plain(v):
    return " ".join(calc._strip_accent(str(v or "")).lower().split())


def _num(v):
    """«1.049,04» e «,00» em número; None no que não é."""
    try:
        return float(str(v).replace(".", "").replace(",", "."))
    except ValueError:
        return None


def ask_for(dataset, action, **k):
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
        raise (Refused if 400 <= e.code < 500 and e.code != 429 else Err)(f"A ANEEL respondeu {e.code}") from e
    except (OSError, ValueError, KeyError, TypeError, http.client.HTTPException) as e:
        raise Err(f"A ANEEL não respondeu: {e}") from e


def find_columns(names, wanted):
    """{o que se lê: o nome da coluna}, pelo sentido; None quando falta uma."""
    plain = {name: re.sub(r"[^a-z0-9]", "", _plain(name)) for name in names}
    found = {key: next((name for name, text in plain.items() if re.fullmatch(pattern, text)), None) for key, pattern in wanted.items()}
    return None if None in found.values() else found


def acronyms(rows, today):
    """As distribuidoras com a tarifa branca valendo hoje, pelo nome."""
    is_valid = {str(x.get("company") or "") for x in rows if str(x.get("end") or "") >= today.isoformat() and _plain(x.get("company")) not in ("", "nao informado")}
    return sorted(is_valid, key=lambda s: calc._strip_accent(peak_hours.name(s)).lower())


def price_values(rows, today):
    """{comum, cara, meio, barata, desde, cnpj, sigla}: os preços de hoje, em reais por kWh, sem os impostos. None se falta algum."""
    out, last = {}, {}
    are_valid = [x for x in rows if str(x.get("start") or "9") <= today.isoformat() <= str(x.get("end") or "") and all(_plain(x.get(k)) == v for k, v in HOME.items())]
    for x in sorted(are_valid, key=lambda x: str(x["start"])):  # duas valendo no mesmo dia: a mais nova
        plan = _plain(x.get("plan"))
        which = "comum" if plan == ONE_PRICE else PERIODS.get(_plain(x.get("period"))) if plan == BY_HOUR.lower() else None
        thread, energy = _num(x.get("wires")), _num(x.get("energy"))
        if which and thread is not None and energy is not None and thread + energy > 0:
            out[which], last = round((thread + energy) / 1000, 6), x
    return {**out, "desde": str(last["start"])[:10], "cnpj": str(last.get("cnpj") or ""), "sigla": str(last.get("company") or "")} if len(out) == 4 else None


def flag(rows, today):
    """{mes, nome, valor}: a deste mês, com os reais a mais por kWh; None se a ANEEL ainda não a pôs nos dados."""
    x = next((x for x in rows if str(x.get("month") or "")[:7] == today.isoformat()[:7]), None)
    v = _num(x.get("extra")) if x else None
    color = str(x.get("flag") or "")[:20].lower().replace(" p1", ", patamar 1").replace(" p2", ", patamar 2") if x else ""
    return {"mes": today.isoformat()[:7], "nome": color, "valor": round(v / 1000, 6)} if v is not None else None


# ---- o consumo por hora

def months_before(today, n=MONTHS):
    """O dia 1 de cada um dos n meses inteiros antes deste, do mais velho ao mais novo."""
    out, d = [], today.replace(day=1)
    for _ in range(n):
        d = (d - timedelta(days=1)).replace(day=1)
        out.insert(0, d)
    return out


def request(sensor, now):
    """O comando das estatísticas do Home Assistant: quanto o medidor andou em cada hora dos meses da conta, em kWh."""
    ini = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    d = months_before(now.date())[0]
    return {"type": "recorder/statistics_during_period", "start_time": ini.replace(year=d.year, month=d.month).isoformat(), "end_time": ini.isoformat(),
            "statistic_ids": [sensor], "period": "hour", "types": ["change"], "units": {"energy": "kWh"}}


def hour_list(r, sensor):
    """[(quando a hora começou, kWh)] da resposta."""
    out = []
    for x in (r.get(sensor) if isinstance(r, dict) else None) or []:
        n, t = (x.get("change"), x.get("start")) if isinstance(x, dict) else (None, None)
        if all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in (n, t)) and n >= 0:
            out.append((datetime.fromtimestamp(t / 1000), float(n)))
    return out


def parts(t, ini, before=peak_hours.BETWEEN, after=peak_hours.BETWEEN):
    """{cara, meio, barata}: quanto da hora que começa em t cai em cada preço (a hora mais cara pode começar às 18h30)."""
    if not calc.business_day(t.date()):
        return {"cara": 0.0, "meio": 0.0, "barata": 1.0}
    a = t.hour * 60 + t.minute
    inside = lambda x, y: max(0, min(a + 60, y) - max(a, x)) / 60  # noqa: E731
    face = inside(ini, ini + PEAK_MIN)
    sides = inside(ini - before, ini) + inside(ini + PEAK_MIN, ini + PEAK_MIN + after)
    return {"cara": face, "meio": sides, "barata": 1 - face - sides}


def compare(rows, price, p, in_excess, when, today):
    """Os últimos meses inteiros nas duas tarifas. preco: o do kWh que a casa paga; p: os oficiais (precos); a_mais: a bandeira do mês, em reais por
    kWh; quando: (antes, ini, depois), como no peak_hours.hours. {meses, kwh, hoje, hora, cara (% do consumo na hora mais cara)}; None sem um mês com consumo
    em quase todos os dias."""
    before, ini, after = when
    factor = price / (p["comum"] + in_excess)
    pays = {k: factor * (p[k] + in_excess) for k in ("cara", "meio", "barata")}
    by = {f"{d:%Y-%m}": {"dias": set(), "kwh": 0.0, "hora": 0.0, "cara": 0.0} for d in months_before(today)}
    for t, n in rows:
        m = by.get(f"{t:%Y-%m}")
        if m:
            q = parts(t, ini, before, after)
            m["dias"].add(t.day)
            m["kwh"] += n
            m["hora"] += n * sum(q[k] * pays[k] for k in pays)
            m["cara"] += n * q["cara"]
    integers = {k: m for k, m in by.items() if len(m["dias"]) >= 25 and m["kwh"] > 0}
    if not integers:
        return None
    total = lambda k: sum(m[k] for m in integers.values())  # noqa: E731
    return {"meses": len(integers), "kwh": round(total("kwh"), 1), "hoje": round(total("kwh") * price, 2), "hora": round(total("hora"), 2),
            "cara": round(100 * total("cara") / total("kwh"))}


def verdict(c):
    """«sim», «nao» ou «igual» (até 2% de diferença): a luz por horário compensa?"""
    d = c["hora"] - c["hoje"]
    return "igual" if abs(d) <= ALMOST * c["hoje"] else "sim" if d < 0 else "nao"


def clock(minutes_count):
    """1080 em «18h» e 1110 em «18h30»."""
    h, m = divmod(int(minutes_count) % 1440, 60)
    return f"{h}h{m:02d}" if m else f"{h}h"


# ---- guardado

class Aneel:
    """O que veio da ANEEL, num arquivo: a lista (uma semana), os preços (um dia) e a bandeira do mês. Sem resposta, vale o de antes."""

    def __init__(self, file, log=print, ask_for=ask_for, now=datetime.now):
        self.file, self.log, self.ask_for, self.now, self.lock = file, log, ask_for, now, threading.Lock()

    def read(self):
        try:
            with open(self.file, encoding="utf-8") as f:
                d = json.load(f)
            return d if isinstance(d, dict) else {}
        except (OSError, ValueError):
            return {}

    def _stale(self, at, hours_):
        try:
            return not timedelta(0) <= self.now() - datetime.fromisoformat(str(at)) < timedelta(hours=hours_)
        except ValueError:
            return True

    def _store(self, **k):
        with self.lock:
            d = {**self.read(), **k}
            try:
                with open(self.file + ".tmp", "w", encoding="utf-8") as f:
                    json.dump(d, f, ensure_ascii=False)
                os.replace(self.file + ".tmp", self.file)
            except OSError as e:
                self.log("Luz por horário: não consegui guardar:", e)

    def _new(self, key, hours_, fetch, **comes_with):
        """O guardado, se é novo; senão, busca. A busca que falha não apaga o que havia: sem nada antes, o erro sobe."""
        d = self.read()
        serve = d.get(key) and all(d.get(k) == v for k, v in comes_with.items())
        if serve and not self._stale(d.get(key + "_em"), hours_):
            return d[key]
        try:
            v = fetch()
            if not v:
                raise NoPrice("a resposta veio sem os dados de hoje")
        except Err as e:
            if serve:
                self.log("Luz por horário:", e)
                return d[key]
            raise
        self._store(**{key: v, key + "_em": self.now().isoformat(timespec="seconds"), **comes_with})
        return v

    def _find_file(self, dataset):
        """{"id", "colunas"}: o arquivo de hoje do conjunto, pela ficha dele. É o que tem todas as colunas que se lê; de dois assim, o que mudou por último."""
        def changed(r):
            return str(r.get("last_modified") or "")
        card = self.ask_for(dataset, "package_show", id=tables.address(dataset).rpartition("/")[2])
        files = [r for r in card.get("resources") or [] if isinstance(r, dict) and r.get("id") and r.get("datastore_active") is True]
        for r in sorted(files, key=changed, reverse=True):
            names = [str(f.get("id")) for f in self.ask_for(dataset, "datastore_search", resource_id=r["id"], limit=0).get("fields") or [] if isinstance(f, dict)]
            columns = find_columns(names, COLUMNS[dataset])
            if columns:
                return {"id": str(r["id"]), "colunas": columns}
        raise Err("os dados abertos não têm mais as colunas de sempre")

    def _file(self, dataset, again=False):
        """O arquivo guardado, por uma semana; again: a ANEEL não o conhece mais."""
        d = self.read()
        files = d["arquivos"] if isinstance(d.get("arquivos"), dict) else {}
        old = files.get(dataset) if isinstance(files.get(dataset), dict) else None
        serves = bool(old and isinstance(old.get("colunas"), dict) and set(old["colunas"]) == set(COLUMNS[dataset]))
        if serves and not again and not self._stale(old.get("em"), DAY_LIST * 24):
            return old
        try:
            new = {**self._find_file(dataset), "em": self.now().isoformat(timespec="seconds")}
        except Err as e:
            if not serves or again:
                raise
            self.log("Dados abertos da ANEEL:", e)
            return old
        self._store(arquivos={**files, dataset: new})
        return new

    def _rows(self, dataset, where=None, fields=(), sort="", **k):
        """As linhas da pergunta, com os nomes de dentro (os do COLUMNS)."""
        def ask(file):
            names = file["colunas"]
            more = {"filters": {names[x]: v for x, v in where.items()}} if where else {}
            more |= {"fields": ",".join(names[x] for x in fields), "distinct": "true"} if fields else {}
            found = self.ask_for(dataset, "datastore_search", resource_id=file["id"], sort=f"{names[sort]} desc", **more, **k).get("records")
            return [{x: r.get(name) for x, name in names.items()} for r in found or [] if isinstance(r, dict)]
        try:
            return ask(self._file(dataset))
        except Refused:
            return ask(self._file(dataset, again=True))

    def item_list(self):
        today = self.now().date()
        return self._new("lista", DAY_LIST * 24, lambda: acronyms(self._rows(RATES, {"subgroup": LOW_VOLTAGE, "plan": BY_HOUR}, ("company", "end"), "end", limit=300), today))

    def price_values(self, acronym):
        """Os preços de hoje. A distribuidora que mudou de nome é achada pelo CNPJ da última vez, e a sigla da resposta é a nova."""
        today, before = self.now().date(), self.read()
        cnpj = (before.get("precos") or {}).get("cnpj") if before.get("de") == acronym else None

        def ask(**who):
            return price_values(self._rows(RATES, {"subgroup": LOW_VOLTAGE, **who}, sort="start", limit=COMPANY_ROWS), today)
        return self._new("precos", PRICE_HOURS, lambda: ask(company=acronym) or (ask(cnpj=cnpj) if cnpj else None), de=acronym)

    def flag(self, fetch=True):
        """A deste mês, ou None. A ANEEL publica no fim do mês de antes ou nos primeiros dias: até lá, tenta de novo a cada 3 horas."""
        d, month = self.read(), self.now().strftime("%Y-%m")
        b = d.get("bandeira") if isinstance(d.get("bandeira"), dict) else {}
        if b.get("mes") == month:
            return b
        if fetch and self._stale(d.get("bandeira_em"), RETRY_HOURS):
            b = None
            try:
                b = flag(self._rows(FLAGS, sort="month", limit=3), self.now().date())
            except Err as e:
                self.log("Bandeira da luz:", e)
            self._store(bandeira=b, bandeira_em=self.now().isoformat(timespec="seconds"))
            return b
        return None
