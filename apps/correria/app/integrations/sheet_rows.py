"""As linhas de cada lista que vira planilha do Google (google_sheets.py), lidas inteiras das ferramentas dos apps.

Cada lista diz o app, a ferramenta e as colunas: a coluna não some nem muda de lugar quando está vazia, para não quebrar uma conta que a
pessoa fez em cima. As ferramentas dizem quantas linhas acharam e quantas mandaram: quando cortam, a leitura vai por pedaços (por mês,
por cômodo, por lista) e confere a soma. Se faltar uma linha que seja, levanta ListError, e a planilha fica como estava.

Telefone, IMEI e número de série não saem de casa: só o número vira •••, e o resto do texto fica."""
import json
import math
import re
from calendar import monthrange
from collections import namedtuple
from datetime import date, timedelta

from data import tables
from integrations.notebook import MONTHS

TEXT, DATA, HOUR, BRL, NUMBER = "texto", "data", "hora", "reais", "numero"
# id: o sheetId da aba no Google, sempre o mesmo (é por ele que ela é achada); sempre: criar a aba mesmo sem linhas
Tab = namedtuple("Aba", "id title columns rows always", defaults=(True,))

MONTH_LIMIT, ITEMS_LIMIT, TASKS_LIMIT, CALENDAR_LIMIT = 1000, 200, 500, 500  # o máximo que cada ferramenta manda por vez
CALENDAR_DAYS = 30
MONTHS_BEFORE = 3  # de janeiro a março, os três últimos meses do ano passado ainda mudam (uma conta paga atrasada)
CELL_SPARE = 1_000  # letras de folga: um emoji conta como mais de uma no Google
OFF_CALENDAR = ("Remédio", "Rotina da casa")  # repetem todo dia, e o remédio é da saúde de cada um
INV_KINDS = {"cdb": "CDB", "lci": "LCI/LCA", "tesouro": "Tesouro", "poupanca": "Poupança", "caixinha": "Caixinha", "fundo": "Fundo", "acoes": "Ações", "fii": "Fundo imobiliário",
             "ouro": "Ouro", "dinheiro": "Dinheiro", "bens": "Bens", "previdencia": "Previdência", "outro": "Outro"}
NOT_UNDERSTOOD = "O módulo respondeu de um jeito que não entendi."


class ListError(ValueError):
    """A lista não deu para ler inteira, com a frase para a pessoa. depois: vale tentar de novo sozinho. passo: o que fazer, que
    aparece na linha da lista ({isto}: a lista, o bloco ou o Resumo do mês)."""

    def __init__(self, text, after=False, step=""):
        super().__init__(text)
        self.after, self.step = after, step


UNMARK = "Para tirar este aviso, desmarque {isto}."
NO_LIST = "Se a lista não existe mais, oculte no ResolvIA, em Mais › Listas."
NO_CALENDAR = "Se o calendário não existe mais, oculte no CronologIA, em Mais › Calendários."
AGAIN = "Toque em Atualizar agora para tentar de novo. Se continuar, desmarque {isto}."
SPLIT = "Divida o bloco em dois no MemorIA ou desmarque {isto}."


# O que não sai de casa. Os grupos de um telefone se separam por um espaço, um ponto ou um traço (também o comprido, que o celular põe
# sozinho), até três deles juntos: «98888 - 7777». O ponto, a vírgula ou a barra da própria frase não seguram: «no 11 98888-7777.»,
# «3333-4444/98888-7777»
_DASH = "[\u2010-\u2013-]"
_SEP = r"(?:[^\S\n]|\.|" + _DASH + ")"
_S0, _S1 = _SEP + "{0,3}", _SEP + "{1,3}"
_INI = r"(?:(?<![\d/])(?<!\d[.,-])|(?<=•/))"  # o meio de um número, de um código ou de um endereço da internet fica
_END = r"(?!\d|[.,-]\d)"
_NINE = "(?:9" + _S0 + ")?"  # o 9 do celular, colado ou separado: «(11) 9 8888-7777»
_YEARS = "(?!9" + _SEP + r"(?:19|20)\d\d" + _SEP + r"(?:19|20)\d\d)"  # «Lote 9 2025-2026» são anos
_PHONE_NUM = r"(?:(?:\+?55" + _S0 + r")?(?:\(0?\d{2}\)|0?\d{2})" + _S0 + ")?" + _NINE + r"\d{4}" + _S0 + r"\d{4}"
NO_NUMBER = "•••"
_NUMBERS = (
    # com o +55; com o DDD entre parênteses; um celular (9 na frente) com o DDD
    re.compile(r"(?<!\d)\+?55" + _S0 + r"\(?0?\d{2}\)?" + _S0 + _NINE + r"\d{4}" + _S0 + r"\d{4}(?!\d)"),
    re.compile(r"\(0?\d{2}\)" + _S0 + _NINE + r"\d{4}" + _S0 + r"\d{4}(?!\d)"),
    re.compile(_INI + r"0?\d{2}" + _S0 + _YEARS + "9" + _S0 + r"\d{4}" + _S0 + r"\d{4}" + _END),
    # um celular sem o DDD, com o 9 colado ou solto. Uma medida como «9 1200 3000» sai junto: na dúvida, some
    re.compile(_INI + r"(?:9\d{4}" + _S1 + "|" + _YEARS + "9" + _S1 + r"\d{4}" + _S0 + r")\d{4}" + _END),
    # um fixo com o traço (2024-2025 são anos, e «4321-5678/2026» é o número de um papel)
    re.compile("(?<!-)" + _INI + r"(?!(?:19|20)\d\d" + _DASH + r"(?:19|20)\d\d)[2-5]\d{3}" + _DASH + r"\d{4}" + _END + r"(?!/(?:19|20)\d\d(?!\d))"),
)
# depois da palavra: o telefone sem DDD e o número de série (que tem ao menos um algarismo)
_PHONE_LABEL = re.compile(r"(\b(?:telefone|tel|fone|celular|cel|whats(?:app)?|zap)\b[^\d\n]{0,12}?)(" + _PHONE_NUM + r")(?!\d)", re.I)
_SERIES_LABEL = re.compile(r"((?:\bimei\b|n[uú]mero de s[eé]rie|\bn[ºo°]?\.? de s[eé]rie|\bserial(?: number)?\b|\b(?:s/n|n/s|sn)\b(?![\s.-]{0,4}\d{5}-\d{3}(?![\w-])))[\s:#ºo°.-]{0,4})((?=[\w/-]*\d)[\w/-]{4,40})", re.I)  # «Rua do Sol, SN - 13000-000»: o CEP fica
# «Série ABC12345», sem o «nº de». A palavra é também a da TV e a da escola: o código tem 7 ou mais letras e algarismos (três ou mais algarismos) ou
# 6 algarismos; um dia (25-12-2026), um mês (10/2026), dois anos, uma hora, um episódio (S01E02, 1x05) e as repetições de um exercício (15-12-10-8)
# ficam
_SERIES_ONLY = re.compile(r"(\bs[eé]rie\b[\s:#.(-]{0,4}(?:n[ºo°.]{0,2}[\s:#-]{1,3}|n[º°]\.?)?)"
                       r"(?!\d{1,2}/\d{1,2}(?!\d)|\d{1,2}(?:[/-]\d{1,2})*(?:[/-](?:19|20)\d\d)?(?![\w/-])|(?:19|20)\d\d[/-]\d{1,4}(?!\d)|\d{1,2}[xh]\d{1,3}(?!\w)|[st]\d{1,2}e\d)"
                       r"(?:(?=[\w/-]*[^\W\d_])(?=(?:[\w/-]*?\d){3})[\w/-]{7,40}|(?=(?:[/-]?\d){6})[\d/-]{6,40})", re.I)
_FIFTEEN = re.compile(r"(?<!\d)\d{2}[\s-]?\d{6}[\s-]?\d{6}[\s-]?\d(?!\d)")


def _imei(s):
    """15 algarismos que fecham a conta do IMEI (Luhn): um código de 15 algarismos qualquer fica."""
    ds = [int(c) for c in s if c.isdigit()]
    return sum(d if i % 2 == 0 else (d * 2 - 9 if d > 4 else d * 2) for i, d in enumerate(ds)) % 10 == 0


def strip_numbers(text):
    """O texto sem telefone, IMEI nem número de série: só o número sai. A metade de um emoji, que o corte de um app deixa no fim de uma
    nota, também: por ela, o Google recusa a planilha inteira."""
    t = str(text or "").encode("utf-8", "ignore").decode("utf-8")
    t = _FIFTEEN.sub(lambda m: NO_NUMBER if _imei(m.group()) else m.group(), t)
    t = _SERIES_ONLY.sub(lambda m: m.group(1) + NO_NUMBER, _SERIES_LABEL.sub(lambda m: m.group(1) + NO_NUMBER, t))
    t = _PHONE_LABEL.sub(lambda m: m.group(1) + NO_NUMBER, t)
    for r in _NUMBERS * 2:  # de novo: o segundo de «3333-4444/98888-7777»
        t = r.sub(NO_NUMBER, t)
    return t


# ---------------------------------------------------------------- os valores
def _txt(v):
    """Um texto de célula: uma linha por linha, sem os números que não saem de casa."""
    t = strip_numbers("\n".join(" ".join(x.split()) for x in str(v if v is not None else "").split("\n")).strip())
    most = tables.service_limit("planilhas", "letras_por_celula") - CELL_SPARE
    return t if len(t) <= most else t[:most] + "…"


def _note(v, cutoff=300):
    """Um texto que o app cortou acaba com «…» (o corte dele conta como o JavaScript: um emoji vale 2)."""
    t = _txt(v)
    return t + "…" if len(str(v or "").encode("utf-16-le", "surrogatepass")) // 2 >= cutoff else t


def _cap(v):
    t = _txt(v)
    return t[:1].upper() + t[1:]


def _num(v):
    """Um número, ou None. O texto que não é um número só («2 pares») fica como texto."""
    if isinstance(v, bool) or v in (None, ""):
        return None
    if isinstance(v, (int, float)):
        return v if math.isfinite(v) else None
    t = str(v).strip().replace(",", ".")
    return (float(t) if "." in t else int(t)) if re.fullmatch(r"-?\d+(?:\.\d+)?", t) else None


def _day(v):
    """AAAA-MM-DD (ou dd/mm/aaaa) numa data; None no resto."""
    s = str(v or "").strip()
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", s)
    m2 = re.fullmatch(r"(\d{2})/(\d{2})/(\d{4})", s)
    try:
        return date(*map(int, m.groups())) if m else date(int(m2.group(3)), int(m2.group(2)), int(m2.group(1))) if m2 else None
    except ValueError:
        return None


def _time(v):
    """HH:MM em minutos do dia; None no resto."""
    m = re.fullmatch(r"([01]?\d|2[0-3]):([0-5]\d)", str(v or "").strip())
    return int(m.group(1)) * 60 + int(m.group(2)) if m else None


def _brl(v):
    """«1.234,56» em 1234.56."""
    return float(v.replace(".", "").replace(",", "."))


def object_(use, name, args):
    """A resposta de uma ferramenta, que tem de ser um objeto; outra coisa é erro de agora."""
    text = use(name, args)  # fora do try: a frase de quando o app não respondeu também é um ValueError
    try:
        v = json.loads(text)
    except ValueError:
        v = None
    if not isinstance(v, dict):
        raise ListError(NOT_UNDERSTOOD, after=True)
    return v


def _json(use, name, args, field):
    """A resposta de uma ferramenta com a lista do campo."""
    v = object_(use, name, args)
    if not isinstance(v.get(field), list):
        raise ListError(NOT_UNDERSTOOD, after=True)
    v[field] = [x for x in v[field] if isinstance(x, dict)]
    return v


def _whole(use, tool, args, key):
    """A lista inteira, uma parte de cada vez (o proximo de cada resposta). O módulo que ainda não diz o proximo manda só o começo, e quem chama divide o pedido."""
    v = part = _json(use, tool, args, key)
    rows, shown = list(v[key]), int(v.get("mostrando") or 0)
    while part.get("proximo") and part[key]:
        part = _json(use, tool, {**args, "a_partir_de": part["proximo"]}, key)
        rows += part[key]
        shown += len(part[key])
    return {**v, key: rows, "mostrando": shown}


def _did_cut(v, did_find="encontrados"):
    return int(v.get(did_find) or 0) > int(v.get("mostrando") or 0)


def _many(the_what):
    return ListError(f"{the_what} passou do que dá para ler de uma vez. A planilha fica como estava.", step=UNMARK)


# ---------------------------------------------------------------- GerencIA
ENTRIES = (("Data", DATA, 95), ("Descrição", TEXT, 260), ("Tipo", TEXT, 120), ("Categoria", TEXT, 150), ("Conta", TEXT, 220), ("Valor", BRL, 115),
               ("Situação", TEXT, 110), ("Data no caixa", DATA, 115), ("Parcela", TEXT, 75), ("Fixo", TEXT, 140), ("Observação", TEXT, 260))
INVESTMENTS = (("Nome", TEXT, 240), ("Banco", TEXT, 150), ("Tipo", TEXT, 110), ("De quem", TEXT, 110), ("Valor hoje", BRL, 120), ("Valor informado", BRL, 130),
                 ("Informado em", DATA, 110), ("Rendimento", TEXT, 150), ("Liquidez", TEXT, 120), ("Vencimento", DATA, 105), ("Código", TEXT, 90),
                 ("Quantidade", NUMBER, 95), ("Cotação", BRL, 110), ("Observação", TEXT, 260))


def year_months(today):
    """Os 12 meses do ano e, até março, os três últimos do ano passado: [(ano, mês)], do mais antigo para o mais novo."""
    before = [(today.year - 1, m) for m in range(13 - MONTHS_BEFORE, 13)] if today.month <= MONTHS_BEFORE else []
    return before + [(today.year, m) for m in range(1, 13)]


def _date_range(use, src, until):
    """Os lançamentos de um período; se vier cortado, metade de cada vez."""
    v = _whole(use, "lancamentos", {"de": src.isoformat(), "ate": until.isoformat(), "limite": MONTH_LIMIT}, "lancamentos")
    if not _did_cut(v):
        return v["lancamentos"]
    if src == until:
        raise _many("O dia " + src.strftime("%d/%m/%Y"))
    middle = src + (until - src) // 2
    return _date_range(use, src, middle) + _date_range(use, middle + timedelta(days=1), until)


def entries(use, today):
    """Uma aba por mês. A de um mês sem nada só existe se for a de hoje, ou se já teve linhas (e aí elas saem)."""
    tabs = []
    for a, m in year_months(today):
        src, until = date(a, m, 1), date(a, m, monthrange(a, m)[1])
        # com folga dos dois lados: o fixo que o dia útil leva para o mês vizinho, o GerencIA só acha no período do mês dele
        ls = [x for x in _date_range(use, src - timedelta(days=10), until + timedelta(days=10)) if src.isoformat() <= str(x.get("data") or "") <= until.isoformat()]
        ls = sorted(ls, key=lambda x: (str(x.get("data") or ""), str(x.get("descricao") or "")))
        tabs.append(Tab(a * 100 + m, f"{MONTHS[m - 1].capitalize()} {a}", ENTRIES, [
            [_day(x.get("data")), _txt(x.get("descricao")), _cap(x.get("tipo")), _txt(x.get("categoria")), _txt(x.get("conta")), _num(x.get("valor")),
             _cap(x.get("situacao")), _day(x.get("data_caixa") or x.get("data")), _txt(x.get("parcela")),
             "Sim" if x.get("fixo") is True else _cap(x.get("fixo")), _txt(x.get("obs") or (f"De {x['de']}" if x.get("de") else ""))] for x in ls],
            (a, m) == (today.year, today.month)))
    return tabs


def investments(use, today):
    v = _json(use, "investimentos", {}, "investimentos")
    return [Tab(1, "Investimentos", INVESTMENTS, [
        [_txt(x.get("nome")), _txt(x.get("banco")), INV_KINDS.get(x.get("tipo"), _cap(x.get("tipo"))), _cap(x.get("de_quem")), _num(x.get("valor_hoje")),
         _num(x.get("valor_informado")), _day(x.get("informado_em")), _txt(x.get("rendimento")), _cap(x.get("liquidez")), _day(x.get("vencimento")), _txt(x.get("codigo")),
         _num(x.get("quantidade")), _num(x.get("cotacao")), _txt(x.get("obs"))] for x in v["investimentos"]])]


# ---------------------------------------------------------------- InventarIA
ITEMS = (("Código", TEXT, 85), ("Item", TEXT, 260), ("Cômodo", TEXT, 150), ("Zona", TEXT, 130), ("Categoria", TEXT, 150), ("Quantidade", NUMBER, 95),
         ("Valor hoje", BRL, 120), ("Valor informado", BRL, 130), ("Garantia até", DATA, 110), ("Emprestado para", TEXT, 140), ("Emprestado desde", DATA, 130),
         ("À venda", TEXT, 80), ("Preço pedido", BRL, 115))


def _all_items(use):
    """Tudo de uma vez ou, se vier cortado, por cômodo (e os Bens) e, no cômodo grande, por categoria."""
    v = _whole(use, "buscar_itens", {"limite": ITEMS_LIMIT}, "itens")
    if not _did_cut(v):
        return v["itens"]
    r = _json(use, "resumo", {}, "comodos")
    places = [(c.get("id"), c.get("nome")) for c in r["comodos"] if c.get("id")]
    if isinstance(r.get("bens"), dict) and r["bens"].get("id"):
        places.append((r["bens"]["id"], "Bens"))
    out = {}
    for lid, name in places:
        p = _json(use, "buscar_itens", {"comodo": lid, "limite": ITEMS_LIMIT}, "itens")
        findings = {x.get("id"): x for x in p["itens"]}
        if _did_cut(p):
            for c in r.get("categorias") if isinstance(r.get("categorias"), list) else []:
                q = _json(use, "buscar_itens", {"comodo": lid, "categoria": c.get("id"), "limite": ITEMS_LIMIT}, "itens")
                findings.update((x.get("id"), x) for x in q["itens"])
        if len(findings) != int(p.get("encontrados") or 0):
            raise _many(f"O cômodo {_txt(name)}")
        out.update(findings)
    return list(out.values())


def items(use, today):
    """Os itens da casa e os Bens; os consumíveis ficam de fora (não têm valor nem garantia)."""
    ls = [x for x in _all_items(use) if x.get("tipo") != "consumível"]
    return [Tab(1, "Itens da casa", ITEMS, [
        [_txt(x.get("codigo")), _txt(x.get("nome")), _txt(x.get("comodo")), _txt(x.get("zona")), _txt(x.get("categoria")),
         1 if x.get("quantidade") in (None, "") else _num(x["quantidade"]) if _num(x["quantidade"]) is not None else _txt(x["quantidade"]),
         _num(x.get("valor")) or None, _num(x.get("valor_gravado") if x.get("valor_gravado") is not None else x.get("valor")) or None, _day(x.get("garantia_ate")),
         _txt(x.get("emprestado_para")), _day(x.get("emprestado_desde")), "Sim" if x.get("a_venda") else "", _num(x.get("preco_pedido"))] for x in ls])]


# ---------------------------------------------------------------- EconomIA
SHOPPING = (("Produto", TEXT, 260), ("Quantidade", NUMBER, 95), ("Listas", TEXT, 150), ("Mais barato em", TEXT, 180), ("Preço", BRL, 105), ("Preço de", DATA, 100),
           ("Tamanho", TEXT, 95), ("Preço por medida", TEXT, 150), ("Outras lojas", TEXT, 260), ("Vezes que comprou", NUMBER, 145), ("Última compra", DATA, 115),
           ("A cada (dias)", NUMBER, 105))
_PURCHASE = re.compile(r"- (?:(\d+(?:[.,]\d+)?) × )?(.+): ((?:em |sem lista\b|mais barato no |sem preço na última busca|fora do mais barato, ).*)")
# o «visto em 21/12» vem quando o preço é de uma busca de antes
_PRICE = re.compile(r"mais barato no (.+?), R\$ ([\d.]+,\d{2})(?:, visto em (?P<dia>\d{2})/(?P<mes>\d{2}))?(?: \((?!R\$ [\d.,]+ por )(?P<outras>.+?)\))?"
                    r"(?:, (?P<tam>[^()]+?))?(?: \((?P<medida>R\$ [\d.,]+ por [^()]+)\))?")
_BOUGHT = re.compile(r"comprado (\d+) vez(?:es)?, a última em (\d{2}/\d{2}/\d{4})(?:, a cada (\d+) dias)?")


def _seen(p, src, today):
    """O dia do preço: o da última busca ou o do «visto em 21/12» (sem o ano: é o de hoje, ou o anterior)."""
    if not p["dia"]:
        return src
    d = _day(f"{p['dia']}/{p['mes']}/{today.year}")
    return d if d and d <= today else _day(f"{p['dia']}/{p['mes']}/{today.year - 1}")


def purchases(use, today):
    """A lista de compras: a ferramenta do EconomIA manda texto, uma linha por item, e a primeira linha diz quantos são."""
    t = str(use("lista", {}) or "").replace("\r", "").strip()
    rows, n, src = [], 0, None
    if not re.match(r"A lista de compras está vazia", t):
        hdr = re.match(r"Lista de compras \((\d+) itens\)\.(?: Preços da última busca, de (\d{2}/\d{2}/\d{4})\.)?", t)
        if not hdr:
            raise ListError(NOT_UNDERSTOOD, after=True)
        n, src = int(hdr.group(1)), _day(hdr.group(2))
        for l in t.split("\n")[1:]:
            m = _PURCHASE.fullmatch(l.strip())
            if not m:
                continue
            parts = m.group(3).split("; ")
            p = next((x for x in map(_PRICE.fullmatch, parts) if x), None)
            c = next((x for x in map(_BOUGHT.fullmatch, parts) if x), None)
            # «Semanal e Mensal», como o EconomIA escreve: uma lista pode se chamar «Churrasco e festa»
            at = parts[0][3:] if parts[0].startswith("em ") else ""
            rows.append([_txt(m.group(2)), _num(m.group(1) or 1), _txt(at), (_txt(p.group(1)) + (" (parecido)" if any(x.startswith("é um parecido") for x in parts) else "")) if p else "", _brl(p.group(2)) if p else None,
                           _seen(p, src, today) if p else None, _txt(p["tam"]) if p else "", _txt(p["medida"]) if p else "", _txt(p["outras"]) if p else "",
                           int(c.group(1)) if c else None, _day(c.group(2)) if c else None, int(c.group(3)) if c and c.group(3) else None])
            if not p and any(x.startswith("mais barato no ") for x in parts):
                raise ListError(NOT_UNDERSTOOD, after=True)
    if len(rows) != n:
        raise ListError(NOT_UNDERSTOOD, after=True)
    return [Tab(1, "Lista de compras", SHOPPING, rows)]


# ---------------------------------------------------------------- ResolvIA
TASKS = (("Tarefa", TEXT, 300), ("Lista", TEXT, 150), ("Prazo", DATA, 95), ("Hora", HOUR, 65), ("Atrasada", TEXT, 80), ("Repete", TEXT, 160), ("Cômodos", TEXT, 160),
           ("Equipamentos", TEXT, 180), ("Pontos", NUMBER, 70), ("Notas", TEXT, 300))


def _of_tasks(use, **a):
    """A resposta do tarefas do ResolvIA; com uma lista que não respondeu, a planilha fica como estava."""
    v = _json(use, "tarefas", {**a, "limite": TASKS_LIMIT}, "tarefas")
    if v.get("listas_sem_resposta"):
        raise _without_list(v["listas_sem_resposta"])
    return v


def _without_list(names):
    name = names[0] if isinstance(names, list) else names
    return ListError(f"O ResolvIA não conseguiu ler a lista {_txt(name)}. A planilha fica como estava.", after=True, step=NO_LIST)


def _without_calendar(name):
    return ListError(f"O calendário {_txt(name)} não respondeu. A planilha fica como estava.", after=True, step=NO_CALENDAR)


def tasks(use, today):
    """As tarefas por fazer das listas à vista; se vier cortado, por lista e, na lista grande, com e sem prazo."""
    r = _json(use, "resumo", {}, "listas")
    if not r["listas"]:  # o Home Assistant abrindo: sem isto, a planilha cheia ficaria vazia
        raise ListError("O ResolvIA ainda não leu as listas. A planilha fica como estava.", after=True)
    outside = [x.get("nome") for x in r["listas"] if x.get("indisponivel") and not x.get("oculta")]
    if outside:
        raise _without_list(outside)
    v = _of_tasks(use)
    ls = v["tarefas"]
    if _did_cut(v, "encontradas"):
        ls = []
        for x in (x for x in r["listas"] if not x.get("oculta")):
            p = _of_tasks(use, lista=x.get("id"))
            if not _did_cut(p, "encontradas"):
                ls += p["tarefas"]
                continue
            for when in ("com_prazo", "sem_prazo"):
                q = _of_tasks(use, lista=x.get("id"), quando=when)
                if _did_cut(q, "encontradas"):
                    raise _many(f"A lista {_txt(x.get('nome'))}")
                ls += q["tarefas"]
        if len(ls) != int(v.get("encontradas") or 0):
            raise ListError("A lista mudou no meio da leitura.", after=True)
    together_list = lambda x, k: _txt(", ".join(str(y) for y in x.get(k) if y)) if isinstance(x.get(k), list) else _txt(x.get(k))  # noqa: E731
    return [Tab(1, "Tarefas", TASKS, [
        [_txt(x.get("texto")), _txt(x.get("lista")), _day(x.get("prazo")), _time(str(x.get("prazo") or "")[11:16]), "Sim" if x.get("atrasada") else "", _cap(x.get("repete")),
         together_list(x, "comodos"), together_list(x, "equipamentos"), _num(x.get("pontos")), _note(x.get("notas"))] for x in ls])]


# ---------------------------------------------------------------- CronologIA
CALENDAR = (("Data", DATA, 95), ("Início", HOUR, 65), ("Fim", HOUR, 65), ("Compromisso", TEXT, 280), ("Até o dia", DATA, 95), ("De quem", TEXT, 110), ("Calendário", TEXT, 140),
          ("Local", TEXT, 200), ("Valor", BRL, 110), ("Repete", TEXT, 160), ("Notas", TEXT, 300))


def _events(use, src, until):
    v = _whole(use, "agenda", {"de": src.isoformat(), "ate": until.isoformat(), "limite": CALENDAR_LIMIT}, "eventos")
    outside = v.get("calendarios_sem_resposta")
    if outside:
        name = outside[0] if isinstance(outside, list) else outside
        raise _without_calendar(name.get("nome") if isinstance(name, dict) else name)
    if not _did_cut(v):
        return v["eventos"]
    if src == until:
        raise _many("O dia " + src.strftime("%d/%m/%Y"))
    middle = src + (until - src) // 2
    return _events(use, src, middle) + _events(use, middle + timedelta(days=1), until)


def calendar(use, today):
    """Os compromissos, as contas e a manutenção dos próximos 30 dias, sem as rotinas e os remédios. A ferramenta deixa de lado o calendário
    que o Home Assistant diz que está fora do ar: com um assim, ou antes de lerem o primeiro, a planilha fica como estava."""
    text = use("calendarios", {})  # fora do try: a frase de quando o app não respondeu também é um ValueError
    try:
        cals = [c for c in json.loads(text)["calendarios"] if isinstance(c, dict)]
    except (ValueError, TypeError, KeyError):  # sem nenhum, vem um texto
        cals = []
    if not cals:
        raise ListError("O CronologIA ainda não leu os calendários. A planilha fica como estava.", after=True)
    is_muted = next((c for c in cals if c.get("fora_do_ar") and not c.get("oculto")), None)
    if is_muted:
        raise _without_calendar(is_muted.get("nome"))
    ls = {(x.get("id"), x.get("data"), x.get("inicio")): x for x in _events(use, today, today + timedelta(days=CALENDAR_DAYS)) if x.get("modelo") not in OFF_CALENDAR}
    ls = sorted(ls.values(), key=lambda x: (str(x.get("data") or ""), str(x.get("inicio") or ""), str(x.get("titulo") or "")))
    return [Tab(1, "Próximos 30 dias", CALENDAR, [
        [_day(x.get("data")), _time(x.get("inicio")), _time(x.get("fim")), _txt(x.get("titulo")), _day(x.get("ate") or x.get("termina")), _cap(x.get("quem") or x.get("de")),
         _txt(x.get("calendario")), _note(x.get("local"), 200), _num(x.get("valor")), _cap(x.get("repete")), _note(x.get("notas"))] for x in ls])]


# ---------------------------------------------------------------- o registro
ItemList = namedtuple("Lista", "id app tools name file read")
ALL_LISTS = (  # na ordem da tela; arquivo: o nome da planilha no Drive (só quando ela é criada: a pessoa pode mudar)
    ItemList("lancamentos", "gerencia", ("lancamentos",), "Lançamentos", "Casa — Lançamentos", entries),
    ItemList("investimentos", "gerencia", ("investimentos",), "Investimentos", "Casa — Investimentos", investments),
    ItemList("itens", "inventario", ("buscar_itens", "resumo"), "Itens da casa", "Casa — Itens", items),
    ItemList("compras", "economia", ("lista",), "Lista de compras", "Casa — Lista de compras", purchases),
    ItemList("tarefas", "resolvia", ("tarefas", "resumo"), "Tarefas", "Casa — Tarefas", tasks),
    ItemList("agenda", "cronologia", ("agenda", "calendarios"), "Agenda", "Casa — Agenda", calendar),
)
BY_ID = {x.id: x for x in ALL_LISTS}
