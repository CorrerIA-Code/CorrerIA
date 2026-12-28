"""A luz por horário compensa?: os últimos meses do medidor refeitos com os preços oficiais da distribuidora, na tarifa de hoje (um preço só) e na
branca (três preços, conforme a hora). E a bandeira do mês, sem IA.

De onde vem: os dados abertos da ANEEL (dadosabertos.aneel.gov.br), sem chave. O pedido leva só o nome da distribuidora, nada da casa. As horas de
cada uma (HORAS) não estão nos dados abertos: vêm do painel «Postos tarifários das distribuidoras» da ANEEL, e a pessoa pode mudar.

A conta: o preço oficial vem sem os impostos. O preço do kWh que a casa paga (com impostos e bandeira) dividido pelo oficial diz quanto somar, e a
mesma proporção vale para os três da branca. Sábado, domingo e feriado nacional são sempre o mais barato. O A mais (%) da Conta de luz fica fora: a
iluminação pública não muda com a hora.

Só biblioteca padrão. Quem fala com o Home Assistant e guarda a escolha é o server.py."""
import http.client
import json
import os
import threading
import urllib.parse
import urllib.request
from datetime import datetime, timedelta

from services import calc

API = os.environ.get("GERENCIA_ANEEL", "https://dadosabertos.aneel.gov.br/api/3/action/datastore_search")
TARIFAS = "fcf2906c-7c32-4b9b-a637-054e7a5234f4"
BANDEIRAS = "0591b8f6-fe54-437b-b72b-1aa2efd46e42"
# a casa comum (sem a tarifa social) em baixa tensão, no preço que vai para a conta
CASA = {"DscSubGrupo": "B1", "DscClasse": "Residencial", "DscSubClasse": "Residencial", "DscBaseTarifaria": "Tarifa de Aplicação", "DscDetalhe": "Não se aplica"}
POSTOS = {"Ponta": "cara", "Intermediário": "meio", "Fora ponta": "barata"}
PONTA_MIN = 180  # a hora mais cara dura sempre 3 horas seguidas
INI_DE, INI_ATE = 15 * 60, 21 * 60  # de quando a quando ela pode começar
MEIO = 60  # o preço do meio de quem não está na lista: uma hora antes e uma depois
MESES = 3
QUASE = 0.02  # até 2% de diferença, dá quase na mesma
LISTA_DIAS, PRECO_HORAS, TENTAR_HORAS = 7, 24, 3
# os nomes que a conta de luz mostra (nos dados, muitas são siglas); as outras ficam como vêm
NOMES = {
    "CEA": "CEA Equatorial (Amapá)", "CEEE-D": "CEEE Equatorial", "CELESC": "Celesc", "CEMIG-D": "Cemig", "COELBA": "Neoenergia Coelba", "COPEL-DIS": "Copel",
    "COSERN": "Neoenergia Cosern", "CPFL-PAULISTA": "CPFL Paulista", "CPFL-PIRATINING": "CPFL Piratininga", "EAC": "Energisa Acre", "EDP ES": "EDP Espírito Santo",
    "EDP SP": "EDP São Paulo", "ELEKTRO": "Neoenergia Elektro", "ELETROPAULO": "Enel São Paulo", "ELFSM": "Santa Maria (ES)", "EMR": "Energisa Minas Rio",
    "EMS": "Energisa Mato Grosso do Sul", "EMT": "Energisa Mato Grosso", "ENEL CE": "Enel Ceará", "ENEL RJ": "Enel Rio de Janeiro", "EPB": "Energisa Paraíba",
    "EQUATORIAL AL": "Equatorial Alagoas", "EQUATORIAL GO": "Equatorial Goiás", "EQUATORIAL MA": "Equatorial Maranhão", "EQUATORIAL PA": "Equatorial Pará",
    "EQUATORIAL PI": "Equatorial Piauí", "ERO": "Energisa Rondônia", "ESE": "Energisa Sergipe", "ESS": "Energisa Sul-Sudeste", "ETO": "Energisa Tocantins",
    "LIGHT SESA": "Light", "Neoenergia PE": "Neoenergia Pernambuco", "SULGIPE": "Sulgipe"}

# (minutos do preço do meio antes, começo da hora mais cara, minutos do preço do meio depois): o painel da ANEEL, lido em
# 26/12/2026. Muda na revisão de cada distribuidora, de anos em anos. Quem não está aqui (a EDP São Paulo, que lá aparece com
# 2 horas) fica para a pessoa dizer.
HORAS = {s: v for v, lista in {
    (60, 1080, 60): "CASTRO-DIS|CEEE-D|CERAL-DIS|CERCOS|CERES|CERILUZ|CERIM|CERIPa|CERMISSÕES|CERNHE|CERPRO|CERRP|CETRIL|CHESP|COCEL|COOPERLUZ|COPEL-DIS|COPREL|"
                    "CPFL-PIRATINING|CPFL Santa Cruz|DCELT|DEMEI|DMED|EDP ES|ELETROCAR|ESE|ETO|HIDROPAN|MUXENERGIA|Neoenergia Brasília|PACTO ENERGIA PR|ELFSM|"
                    "UHENPAL|COOPERNORTE|COOPERSUL",
    (60, 1110, 60): "CEGERO|CEJAMA|CELESC|Ceraçá|CERAL ANITÁPOLIS|CERBRANORTE|CERGAL|CERGAPA|CERGRAL|CERMOFUL|CERPALO|CERSAD DISTRIBUI|CERSUL|CERTREL|CODESAM|"
                    "COOPERA|COOPERALIANÇA|COOPERCOCAL|COOPERMILA|COOPERZEM|COORSEL|EFLJC|EFLUL|EAC|CEPRAG",
    (120, 1080, 60): "CEMIRIM|CERAL ARARUAMA|CERCI|CERFOX|CERTHIL|CPFL-PAULISTA|CRELUZ-D|ENEL RJ|EMS|EMR|ESS|EQUATORIAL GO|EQUATORIAL MA|RGE",
    (60, 1050, 60): "CEDRAP|CEDRI|CERIS|CERMC|CERVAM|ENEL CE|ELETROPAULO|EPB|ELEKTRO|Neoenergia PE|SULGIPE",
    (60, 1200, 60): "Âmbar Amazonas|Âmbar Roraima", (120, 1050, 60): "EMT|EQUATORIAL AL", (120, 1110, 0): "ERO|EQUATORIAL PA", (60, 1140, 60): "CEA",
    (60, 1020, 60): "CEMIG-D", (60, 1110, 30): "CEREJ", (0, 1080, 90): "CERTAJA", (120, 1140, 60): "CERTEL ENERGIA", (60, 1050, 120): "EQUATORIAL PI",
    (0, 1050, 120): "LIGHT SESA", (120, 1080, 0): "COELBA", (120, 1050, 0): "COSERN"}.items() for s in lista.split("|")}


class Erro(Exception):
    pass


class SemPreco(Erro):
    pass


def nome(sigla):
    return NOMES.get(sigla) or " ".join(str(sigla or "").split())


def _num(v):
    """«1.049,04» e «,00» em número; None no que não é."""
    try:
        return float(str(v).replace(".", "").replace(",", "."))
    except ValueError:
        return None


def pedir(recurso, **k):
    """As linhas de uma pergunta aos dados abertos."""
    q = urllib.parse.urlencode({"resource_id": recurso, **{x: json.dumps(v) if isinstance(v, dict) else v for x, v in k.items()}})
    req = urllib.request.Request(f"{API}?{q}", headers={"Accept": "application/json", "User-Agent": "GerencIA (Home Assistant)"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return [x for x in json.loads(r.read(2_000_000))["result"]["records"] if isinstance(x, dict)]
    except (OSError, ValueError, KeyError, TypeError, http.client.HTTPException) as e:
        raise Erro(f"A ANEEL não respondeu: {e}") from e


def siglas(linhas, hoje):
    """As distribuidoras com a tarifa branca valendo hoje, pelo nome."""
    vale = {str(x.get("SigAgente") or "") for x in linhas if str(x.get("DatFimVigencia") or "") >= hoje.isoformat()} - {"", "Não Informado"}
    return sorted(vale, key=lambda s: calc._sem_acento(nome(s)).lower())


def precos(linhas, hoje):
    """{comum, cara, meio, barata, desde}: os preços de hoje, em reais por kWh, sem os impostos. None se falta algum."""
    out, desde = {}, ""
    valem = [x for x in linhas if str(x.get("DatInicioVigencia") or "9") <= hoje.isoformat() <= str(x.get("DatFimVigencia") or "")]
    for x in sorted(valem, key=lambda x: str(x["DatInicioVigencia"])):  # duas valendo no mesmo dia: a mais nova
        qual = "comum" if x.get("DscModalidadeTarifaria") == "Convencional" else POSTOS.get(x.get("NomPostoTarifario")) if x.get("DscModalidadeTarifaria") == "Branca" else None
        fio, energia = _num(x.get("VlrTUSD")), _num(x.get("VlrTE"))
        if qual and fio is not None and energia is not None and fio + energia > 0:
            out[qual], desde = round((fio + energia) / 1000, 6), str(x["DatInicioVigencia"])[:10]
    return {**out, "desde": desde} if len(out) == 4 else None


def bandeira(linhas, hoje):
    """{mes, nome, valor}: a deste mês, com os reais a mais por kWh; None se a ANEEL ainda não a pôs nos dados."""
    x = next((x for x in linhas if str(x.get("DatCompetencia") or "")[:7] == hoje.isoformat()[:7]), None)
    v = _num(x.get("VlrAdicionalBandeira")) if x else None
    cor = str(x.get("NomBandeiraAcionada") or "")[:20].lower().replace(" p1", ", patamar 1").replace(" p2", ", patamar 2") if x else ""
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


def partes(t, ini, antes=MEIO, depois=MEIO):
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
    kWh; quando: (antes, ini, depois), como no HORAS. {meses, kwh, hoje, hora, cara (% do consumo na hora mais cara)}; None sem um mês com consumo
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

    def lista(self):
        hoje = self.agora().date()
        return self._novo("lista", LISTA_DIAS * 24, lambda: siglas(self.pedir(
            TARIFAS, filters={**CASA, "DscModalidadeTarifaria": "Branca", "NomPostoTarifario": "Ponta"}, fields="SigAgente,DatFimVigencia", distinct="true",
            sort="DatFimVigencia desc", limit=300), hoje))

    def precos(self, sigla):
        hoje = self.agora().date()
        return self._novo("precos", PRECO_HORAS, lambda: precos(self.pedir(TARIFAS, filters={**CASA, "SigAgente": sigla}, sort="DatInicioVigencia desc", limit=40), hoje), de=sigla)

    def bandeira(self, buscar=True):
        """A deste mês, ou None. A ANEEL publica no fim do mês de antes ou nos primeiros dias: até lá, tenta de novo a cada 3 horas."""
        d, mes = self.ler(), self.agora().strftime("%Y-%m")
        b = d.get("bandeira") if isinstance(d.get("bandeira"), dict) else {}
        if b.get("mes") == mes:
            return b
        if buscar and self._velho(d.get("bandeira_em"), TENTAR_HORAS):
            b = None
            try:
                b = bandeira(self.pedir(BANDEIRAS, sort="DatCompetencia desc", limit=3), self.agora().date())
            except Erro as e:
                self.log("Bandeira da luz:", e)
            self._guardar(bandeira=b, bandeira_em=self.agora().isoformat(timespec="seconds"))
            return b
        return None
