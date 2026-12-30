"""O extrato que o banco deixa baixar, lido sem IA: o OFX (o antigo, sem fechar as marcas, e o novo, em XML) e o CSV de cada banco.

ler(dados) → {"formato": "ofx" ou "csv", "banco": "", "banco_codigo": "", "cartao": False, "itens": [{"data": "AAAA-MM-DD", "nome",
"valor", "id", "parcela_atual", "parcelas_total"}]}. O valor sai com o sinal da conta: negativo é gasto, positivo é recebimento, também
na fatura do cartão, onde muitos bancos escrevem a compra sem o sinal. O id é o do banco (no OFX, o FITID), e "" se o arquivo repete o
mesmo em dois lançamentos. Um arquivo que não dá para ler: ValueError, com o que fazer.

to_check(lido) devolve as linhas como a leitura por IA devolve, para a mesma tela de conferir. Nada fica guardado aqui."""
import csv
import html
import io
import re
import unicodedata
from collections import Counter
from datetime import date

MAX_BYTES = 3 * 1024 * 1024
MAX_ITEMS = 1000
NOT_FOUND = "Não achei a data e o valor nesse arquivo. No site do banco, baixe o extrato em OFX ou em CSV."

# as linhas que o banco põe no meio e não são lançamentos
RE_BALANCE = re.compile(r"(saldo|s a l d o)(\s+(do dia|dia|anterior|inicial|final|atual|total|parcial|disponivel|bloqueado|em conta|conta|corrente|em|de|c/c|"
                      r"\d[\d/.,-]*))*")
RE_INSTALLMENT = re.compile(r"(?:\bparc(?:ela)?\.?\s*)(\d{1,3})\s*(?:/|de)\s*(\d{1,3})\b", re.I)
RE_CARD = re.compile(r"^(?!.*conta corrente).*(fatura|cartao|card)")
RE_PAID = re.compile(r"(pagamento|pagto|pgto)\b|debito automatico|inclusao de pagamento")
RE_RECEIVED = re.compile(r"pagamento recebido|inclusao de pagamento")  # o banco do cartão recebeu: só existe na fatura
RE_CAME_IN = re.compile(r"recebid|recebimento|credito|salario|rendimento|deposito|estorno|provento|resgate")


def _annoying(t):
    """Minúsculas, sem acento nem sinais: para comparar."""
    t = unicodedata.normalize("NFD", str(t or "").lower())
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9/$.,()-]+", " ", "".join(c for c in t if not unicodedata.combining(c)))).strip()


def _text(data):
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return data.decode("utf-16", "replace")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", "replace")


def _name(t):
    return re.sub(r"\s+", " ", html.unescape(str(t or ""))).strip(" \t;-–")[:80].strip()


def _data(t):
    """AAAA-MM-DD de 20261215…, 2026-12-15, 15/12/2026, 15-12-26 ou 15.12.2026; "" se não é uma data que existe."""
    t = str(t or "").strip()
    m = re.match(r"(\d{4})[-/.]?(\d{2})[-/.]?(\d{2})(?!\d{1}$)", t)
    if m:
        a, me, d = m.groups()
    else:
        m = re.match(r"(\d{1,2})[-/.](\d{1,2})[-/.](\d{4}|\d{2})\b", t)
        if not m:
            return ""
        d, me, a = m.groups()
    a = int(a) + (2000 if len(a) == 2 else 0)
    try:
        return date(a, int(me), int(d)).isoformat() if 1990 <= a <= 2100 else ""
    except ValueError:
        return ""


def _is_number(t):
    return bool(re.fullmatch(r"[-+−(]?\s*(r\$)?\s*[-+−]?\s*\d[\d.,\s]*\)?\s*[-+dc]?", str(t or "").strip().lower()))


def _comma(texts):
    """O arquivo escreve os centavos com vírgula? O último sinal de um valor com centavos decide; sem nenhum, o jeito daqui."""
    v = Counter(m[1] for t in texts if (m := re.search(r"([.,])\d{1,2}\D*$", str(t or "").strip())))
    return v[","] >= v["."]


def _value(t, comma):
    """56 · -1234.56 · R$ 45,90 · 45,90- · (45,90) · 45,90 D → o número com o sinal; None se não é um valor."""
    t = str(t or "").strip().lower().replace("−", "-")
    if not _is_number(t):
        return None
    negative = "-" in t or t.startswith("(") or t.endswith("d")
    n = re.sub(r"[^\d.,]", "", t)
    n = n.replace(".", "").replace(",", ".") if comma else n.replace(",", "")
    if n.count(".") > 1:  # 1.234.567 num arquivo sem centavos
        n = n.replace(".", "")
    return round(float(n) * (-1 if negative else 1), 2)


# ------------------------------------------------------------------ OFX
def _brand(block, name):
    m = re.search(rf"<{name}>([^<\r\n]*)", block, re.I)
    return m[1].strip() if m else ""


def _ofx(t):
    items = []
    for block in re.split(r"<STMTTRN>", t, flags=re.I)[1:]:
        block = re.split(r"</STMTTRN>|</BANKTRANLIST>", block, flags=re.I)[0]
        n, memo = _name(_brand(block, "NAME")), _name(_brand(block, "MEMO"))
        if _annoying(n) in _annoying(memo):
            n = memo
        elif _annoying(memo) not in _annoying(n):
            n = _name(f"{n} - {memo}")
        items.append({"data": _data(_brand(block, "DTPOSTED")), "valor": _brand(block, "TRNAMT"), "nome": n, "id": _brand(block, "FITID")[:80],
                      "tipo": _brand(block, "TRNTYPE").upper(), "parcela": ""})
    comma = _comma([x["valor"] for x in items])
    for x in items:
        x["valor"] = _value(x["valor"], comma)
    # o banco que manda tudo sem o sinal: quem diz é o tipo
    if items and not any((x["valor"] or 0) < 0 for x in items):
        for x in items:
            if x["valor"] and x["tipo"] in ("DEBIT", "PAYMENT", "CHECK", "FEE", "SRVCHG", "ATM", "POS", "DIRECTDEBIT", "REPEATPMT", "CASH"):
                x["valor"] = -x["valor"]
    code_id = re.sub(r"\D", "", _brand(t, "BANKID")).lstrip("0")  # 341, 0341 ou 001
    return {"formato": "ofx", "banco": _name(_brand(t, "ORG")), "banco_codigo": code_id.zfill(3) if 0 < len(code_id) < 4 else "", "cartao": bool(re.search(r"<CCSTMTRS>", t, re.I)), "itens": items}


# ------------------------------------------------------------------ CSV
# o que cada coluna é, pelo nome (sem acento); a ordem é a da preferência
COLUMNS = {
    "data": r"(data|date|dt)( (do |da |de )?(lancamento|movimento|movimentacao|mov|transacao|compra|operacao|pagamento))?|release date|data( e |/)hora",
    "entrada": r"(valor )?(de )?(credito|entrada|recebimento)s?( ?\(?r\$\)?)?",
    "saida": r"(valor )?(de )?(debito|saida|gasto)s?( ?\(?r\$\)?)?",
    "valor": r"(valor|amount|value|quantia|montante|transaction net amount)( (da |do |de )?(transacao|lancamento|compra|movimento|operacao))?( (em )?\(?(em )?(r\$|brl|reais)\)?)?",
    "nome": r"descricao|description|title|titulo|historico|estabelecimento|lancamentos?|detalhes?|memo|nome|favorecido|origem ?/ ?destino|transaction type|descricao (do |da )?\w+",
    "id": r"identificador|id|fitid|reference id|(id|codigo) (da |do |de )?(transacao|operacao)",
    "parcela": r"parcelas?",
    "sinal": r"d/c|c/d|natureza|tipo|(tipo|natureza) (do |da |de )?(lancamento|transacao|movimento|operacao)|deb(ito)?[ /]cred(ito)?|cred(ito)?[ /]deb(ito)?",
}


def _columns(row):
    """{o que é: o número da coluna} do cabeçalho; a descrição pode estar em mais de uma."""
    out = {"nome": []}
    for i, c in enumerate(row):
        c = _annoying(str(c).replace("_", " ")).strip(" .")
        for the_what, rule_def in COLUMNS.items():
            if not re.fullmatch(rule_def, c):
                continue
            if the_what == "nome":
                out["nome"].append(i)
            else:
                out.setdefault(the_what, i)
            break
    return out if "data" in out and ("valor" in out or "entrada" in out or "saida" in out) else None


def _without_header(rows):
    """O arquivo que só traz os lançamentos: a coluna das datas, a do valor (a primeira de números) e a do texto mais longo."""
    good = [x for x in rows if any(_data(c) for c in x)]
    if not good or len(good) < 0.8 * len(rows):
        return None
    width = Counter(map(len, good)).most_common(1)[0][0]
    good = [x for x in good if len(x) == width]
    dates = [i for i in range(width) if all(_data(x[i]) for x in good)]
    nums = [i for i in range(width) if i not in dates and all(_is_number(x[i]) for x in good)]
    with_cents = [i for i in nums if any(re.search(r"[.,]\d\d\D*$", x[i]) for x in good)] or nums
    texts = [i for i in range(width) if i not in dates and i not in nums]
    if not dates or not with_cents or not texts:
        return None
    return {"data": dates[0], "valor": with_cents[0], "nome": [max(texts, key=lambda i: sum(len(x[i]) for x in good))]}


def _rows(t):
    """As linhas do CSV, com o separador que dá mais colunas, sempre o mesmo número delas."""
    best = (0, [])
    for sep in (";", ",", "\t", "|"):
        try:
            ls = [x for x in csv.reader(io.StringIO(t, newline=""), delimiter=sep) if any(c.strip() for c in x)]
        except csv.Error:
            continue
        cols = Counter(len(x) for x in ls if len(x) > 1)
        how_many_of = max((n * q for n, q in cols.items()), default=0)
        # com o cabeçalho achado, vale mais do que qualquer conta (a vírgula dos centavos também separa)
        note = (1 if any(_columns(x) for x in ls[:40]) else 0, how_many_of)
        if ls and note > (best[0] or (0, 0)):
            best = (note, ls)
    return best[1]


def _signal(t):
    """-1 (saiu), 1 (entrou) ou 0 (não diz), da coluna do tipo."""
    t = _annoying(t)
    if re.fullmatch(r"d|deb|debito|saida|despesa|pagamento|pix enviado|transferencia enviada", t):
        return -1
    return 1 if re.fullmatch(r"c|cred|credito|entrada|receita|recebimento|pix recebido|transferencia recebida", t) else 0


def _purchase_without_signal(items, card):
    """A fatura em que a compra vem sem o sinal e o pagamento, com o de menos: na conta, é o contrário."""
    less = [_annoying(x["nome"]) for x in items if x["valor"] < 0]
    more = [_annoying(x["nome"]) for x in items if x["valor"] > 0]
    if not less:
        return card or not all(RE_CAME_IN.search(n) for n in more)
    return any(map(RE_RECEIVED.match, less)) or card and (len(less) < len(more) or all(map(RE_PAID.match, less)))


def _csv(t):
    rows = _rows(t)
    col, body = None, []
    for i, x in enumerate(rows[:40]):
        col = _columns(x)
        if col:
            body = rows[i + 1:]
            top_edge = _annoying(" ".join(x) + " " + " ".join(" ".join(y) for y in rows[:i]))
            break
    if not col:
        col, body, top_edge = _without_header(rows), rows, ""
    if not col:
        raise ValueError(NOT_FOUND)

    def cel(x, the_what):
        return x[col[the_what]].strip() if the_what in col and col[the_what] < len(x) else ""
    comma = _comma([cel(x, k) for x in body for k in ("valor", "entrada", "saida")])
    items, with_signal = [], False
    for x in body:
        name = _name(" - ".join(dict.fromkeys(_name(x[i]) for i in col["nome"] if i < len(x) and x[i].strip())))
        day = _data(cel(x, "data"))
        if not day:
            # a linha de baixo, só com o resto do nome (o banco quebra o nome comprido em duas)
            if items and name and not any(_is_number(c) for c in x) and not cel(x, "data") and not RE_BALANCE.fullmatch(_annoying(name)):
                items[-1]["nome"] = _name(items[-1]["nome"] + " " + name)
            continue
        v = _value(cel(x, "valor"), comma)
        if v is None:
            entered, has_left = _value(cel(x, "entrada"), comma) or 0, _value(cel(x, "saida"), comma) or 0
            v, with_signal = round(abs(entered) - abs(has_left), 2), with_signal or "entrada" in col or "saida" in col
        elif "sinal" in col and _signal(cel(x, "sinal")):
            v, with_signal = abs(v) * _signal(cel(x, "sinal")), True
        items.append({"data": day, "valor": v, "nome": name, "id": cel(x, "id")[:80], "parcela": cel(x, "parcela")})
    total = [x for x in items if x["valor"] and not RE_BALANCE.fullmatch(_annoying(x["nome"]))]
    card = bool(RE_CARD.search(top_edge)) or "parcela" in col or {"title", "amount"} <= set(top_edge.split())
    if total and not with_signal and _purchase_without_signal(total, card):
        card = card or any(x["valor"] < 0 for x in total)
        for x in items:
            x["valor"] = -(x["valor"] or 0)
    return {"formato": "csv", "banco": "", "banco_codigo": "", "cartao": card, "itens": items}


# ------------------------------------------------------------------ os dois
def read(data):
    """Lê o arquivo; ValueError diz o que fazer quando não dá."""
    data = bytes(data or b"")
    if len(data) > MAX_BYTES:
        raise ValueError("O arquivo é grande demais. Baixe um período menor.")
    if data[:4] == b"PK\x03\x04" or data[:4] == b"\xd0\xcf\x11\xe0":
        raise ValueError("Esse arquivo é uma planilha do Excel. No site do banco, escolha OFX ou CSV.")
    if data[:5] == b"%PDF-":
        raise ValueError("Esse arquivo é um PDF. No site do banco, escolha OFX ou CSV.")
    t = _text(data)
    if not t.strip("\ufeff\x00 \r\n\t"):
        raise ValueError("O arquivo está vazio.")
    if re.search(r"<OFX>", t, re.I):
        read_data = _ofx(t)
    elif "\x00" in t or re.match(r"\s*<(!doctype|html|table|\?xml)", t, re.I):
        raise ValueError(NOT_FOUND)
    else:
        read_data = _csv(t)
    items = [x for x in read_data["itens"] if x["data"] and x["valor"] and not RE_BALANCE.fullmatch(_annoying(x["nome"]))]
    if not items:
        raise ValueError("Não há nenhum lançamento nesse arquivo.")
    if len(items) > MAX_ITEMS:
        raise ValueError(f"O arquivo tem mais de {MAX_ITEMS} lançamentos. Baixe um período menor.")
    times = Counter(x["id"] for x in items)
    out = []
    for x in items:
        m = RE_INSTALLMENT.search(x["nome"]) or re.fullmatch(r"\D{0,12}(\d{1,3})\s*(?:/|de)\s*(\d{1,3})\s*", x["parcela"], re.I)
        pa, pt = (int(m[1]), int(m[2])) if m else (0, 0)
        right = 0 < pa <= pt and 1 < pt <= 120
        name = _name(re.sub(r"\s*[-–(]?\s*" + RE_INSTALLMENT.pattern + r"\)?", "", x["nome"], flags=re.I)) if right else x["nome"]
        out.append({"data": x["data"], "nome": name or x["nome"], "valor": x["valor"], "id": x["id"] if times[x["id"]] == 1 else "",
                    "parcela_atual": pa if right else 0, "parcelas_total": pt if right else 0})
    return dict(read_data, itens=out)


def to_check(read_data, today=None):
    """As linhas do jeito que a leitura por IA devolve (ai_clean_cash), com o `id_banco` a mais. O que o banco já mostra e ainda vai
    cair (a data depois de hoje) fica pendente."""
    exit_, today = [], (today or date.today()).isoformat()
    for x in read_data["itens"]:
        kind = "receita" if x["valor"] > 0 else "despesa"
        it = {"tipo": kind, "descricao": x["nome"] or ("Recebimento" if kind == "receita" else "Gasto"), "valor": abs(x["valor"]), "data": x["data"],
              "categoria": "", "parcela_atual": x["parcela_atual"], "parcelas_total": x["parcelas_total"], "cartao": read_data["cartao"], "banco": read_data["banco"],
              "situacao": "pendente" if x["data"] > today else "feito", "confianca": "alta", "id_banco": x["id"]}
        if read_data["cartao"] and kind == "receita" and RE_PAID.match(_annoying(x["nome"])):
            it["pagamento_fatura"] = True  # o pagamento da própria fatura: a tela deixa desmarcado, no fim
        exit_.append(it)
    return exit_
