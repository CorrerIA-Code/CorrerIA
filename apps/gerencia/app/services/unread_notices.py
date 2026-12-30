"""O aviso do banco com valor em R$ que a tabela das frases não entendeu: quando vale perguntar à pessoa, o que sai do texto antes de guardar, a forma que a
casa aprende com a resposta e se aquele gasto já está aqui. Só contas de texto; quem guarda é o data/bank_notices.py."""
import re
from datetime import date

from services import notice_table, purchase_notices
from services.purchase_notices import MONEY, VALUE
from shared.text import fold_keep_spaces

MASK = "••••"
GAP = "…"  # na forma aprendida, o lugar de um nome ou de um número
MAX_KEPT = 300
CARD_END = re.compile(r"\bfinal[:*x•. ]{0,12}\d{4}|[*•x]{2,}[ .]?\d{4}\b")
DAY_OR_HOUR = r"\b\d{1,2}/\d{1,2}(?:/(?:\d{4}|\d{2}))?\b(?![\d/-])|\b\d{1,2}(?::|h)\d{2}(?::\d{2})?h?\b"
PRIVATE = r"[^\s@]+@[^\s@]+|\b\d{3}[ .]\d{3}[ .]\d{3}[ .-]?\d{2}\b|\(\d{2}\)\s?\d[\d -]{6,}\d"  # o e-mail, o CPF e o telefone, também com espaços
KEEP_OR_HIDE = re.compile(rf"(?P<keep>R\$?S?\s*{VALUE}|{DAY_OR_HOUR})|(?P<hide>{PRIVATE})|(?P<word>[\w*•#][\w*•#./-]*)", re.I)
SHAPE_PIECE = re.compile(rf"R\$?S?\s*(?:{VALUE}|•+)|[\w•]+", re.I)
LINKS = {"de", "da", "do", "das", "dos", "e", "as", "a", "o"}  # entre dois nomes ou números, fazem parte deles: «Posto da Ana», «01/02 às 14:20»
LOOSE = {"para", "em", "no", "na", "com"}  # sobram nas pontas do nome da loja
SAME_DAYS = 2  # a fatura e o extrato às vezes trazem o dia seguinte


def _is_known_bank(package, bank, text, rules):
    """O aplicativo é de um banco conhecido? O de mensagens só vale quando o texto diz um banco da casa; outro qualquer, quando traz o final do cartão."""
    return bool(bank) or (not any(x in fold_keep_spaces(package) for x in rules.messaging) and bool(CARD_END.search(text)))


def read(title, text, package="", bank="", rules=None):
    """{loja, valor, total, vezes, cartao} do aviso que parece dinheiro que saiu, ou None: propaganda, dinheiro que entrou, boleto, código, conta que vence."""
    rules = rules or purchase_notices.rules()
    whole = purchase_notices.texto_inteiro(title, text)
    flat = fold_keep_spaces(whole)
    amounts = [m for m in purchase_notices.values(whole, rules) if not rules.not_the_spending.search(fold_keep_spaces(whole[:m.start()]))]
    if not amounts or rules.says("nao_e", flat) or not _is_known_bank(package, bank, flat, rules):
        return None
    marked = re.sub(r"\s+", " ", MONEY.sub(" § ", flat))
    if rules.says("nao_saiu", marked) or not (rules.says("saiu", marked) or (re.search(DAY_OR_HOUR, flat) and rules.says("saiu_com_dia", marked))):
        return None
    got = purchase_notices.ler_compra(whole, rules, amounts)
    return got and dict(got, loja=_store(whole, rules), cartao=not rules.says("debito", flat) and bool(rules.says("credito", flat) or CARD_END.search(flat)))


def _store(whole, rules):
    """A loja, só quando o que se achou tem uma palavra que não é do banco («Limite disponível» não é loja)."""
    clean = re.sub(r"(?<!final )0000", " ", readable(without_numbers("", whole)))  # o número da conta não é loja; o final do cartão ajuda a achar
    for found in purchase_notices.lojas_do_aviso(clean, rules):
        words = found.rpartition(": ")[2].strip("|/ ").split(" ")
        while words and fold_keep_spaces(words[0]) in LINKS | LOOSE:
            words.pop(0)
        while words and fold_keep_spaces(words[-1]) in LINKS | LOOSE:
            words.pop()
        if any(not rules.words.fullmatch(w) for w in _words(" ".join(words))):
            return purchase_notices.name_of_store(" ".join(words))
    return ""


def _hide(found):
    if found["keep"]:
        return found["keep"]
    piece = found["hide"] or found["word"]
    core = piece.rstrip("./-")
    private = found["hide"] or sum(ch.isdigit() for ch in core) >= 3 or re.search(r"[*•#]", core)
    return (MASK if private else core) + piece[len(core):]


def without_numbers(title, text):
    """O texto como fica guardado: sem número de cartão, de conta, CPF, telefone nem e-mail, e sem quanto sobrou de limite ou de saldo."""
    whole = purchase_notices.texto_inteiro(title, text).strip("· ")
    spent = {m.start() for m in purchase_notices.values(whole)}
    whole = MONEY.sub(lambda m: m.group() if m.start() in spent else "R$ " + MASK, whole)
    return re.sub(rf"{MASK}(?:[ -]{MASK})+", MASK, KEEP_OR_HIDE.sub(_hide, whole))[:MAX_KEPT]


def readable(kept):
    """O texto guardado, pronto para ser lido de novo: o final do cartão volta a parecer um número."""
    return kept.replace("R$ " + MASK, "").replace(MASK, "0000")


def _words(text):
    return re.findall(r"[a-z0-9]+", fold_keep_spaces(text))


def shape(kept, names=()):
    """A forma do aviso: as palavras dele, sem valor, número, loja nem nome. names: a loja e as pessoas da casa.

    Fica escrita a palavra que está na tabela ou que o banco pôs em minúsculas num texto em que os nomes têm maiúscula; o resto vira reticências."""
    rules = purchase_notices.rules()
    text = re.sub(rf"\b(?:em\s+)?\d{{1,2}}\s?(?:{rules.times_words})\b(?:\s+de\b)?", " ", kept, flags=re.I)
    pieces = SHAPE_PIECE.findall(text)
    has_capitals = any(p[0].isupper() for p in pieces[1:] if not MONEY.match(p))
    flats, out = [fold_keep_spaces(p) for p in pieces], []
    for piece, flat in zip(pieces, flats):
        if re.match(r"r\$?s?\s*[\d•]", flat):
            out.append("R$")
        else:
            out.append(flat if flat.isalpha() and (rules.words.fullmatch(flat) or (has_capitals and piece.islower())) else GAP)
    names_at = {k for k, flat in enumerate(flats) if out[k] == GAP and flat.isalpha()}
    for k, piece in enumerate(pieces):  # «LOJA LUME»: a palavra da tabela em maiúsculas, colada num nome, é do nome
        if out[k] not in (GAP, "R$") and not piece.islower() and {k - 1, k + 1} & names_at:
            out[k] = GAP
    for name in names:
        words = _words(name)
        for k in range(len(flats) - len(words) + 1) if words else ():
            if flats[k:k + len(words)] == words:
                out[k:k + len(words)] = [GAP] * len(words)
        out = [GAP if w in words and len(w) > 3 and not rules.words.fullmatch(w) else w for w in out]
    return " ".join(_joined(out))


def _joined(pieces):
    """Os vazios seguidos viram um só, com o «de», o «da» e o «às» do meio."""
    out = []
    for piece in pieces:
        if piece == GAP:
            k = len(out)
            while k and out[k - 1] in LINKS:
                k -= 1
            if k and out[k - 1] == GAP:
                del out[k:]
                continue
        out.append(piece)
    return out


def can_teach(form):
    """A forma diz alguma coisa? «R$ … em …» serviria para qualquer aviso, e não se aprende."""
    return bool(purchase_notices.rules().says("saiu", form)) or sum(len(w) > 3 for w in form.split(" ")) >= 2


def _same_value(notice, entry):
    value = float(entry.get("valor") or 0)
    times = str(entry.get("parcela") or "").partition("/")[2] or str(entry.get("parcelas_total") or "")
    if notice["vezes"] and times == str(notice["vezes"]):
        return abs(value - notice["valor"]) < 0.105  # a última parcela leva os centavos que sobram
    return abs(value - notice["total"]) < 0.01


def is_same_purchase(notice, entry, entry_bank=""):
    """O gasto do aviso já está neste lançamento (ou nesta linha que espera a conferência)? O valor e, até 2 dias, uma palavra do nome que está no aviso;
    no mesmo dia e no mesmo banco, basta o valor: à mão a pessoa escreve «Almoço», não o nome da loja."""
    if entry.get("tipo", "despesa") != "despesa" or not _same_value(notice, entry):
        return False
    try:
        days = abs((date.fromisoformat(str(entry.get("data"))[:10]) - date.fromisoformat(notice["quando"][:10])).days)
    except ValueError:
        return False
    name = {w for w in _words(entry.get("descricao")) if len(w) > 2 and not purchase_notices.rules().words.fullmatch(w)}
    if days <= SAME_DAYS and name & set(_words(notice["texto"])):
        return True
    return days == 0 and (not entry_bank or not notice["banco"] or bool(set(_words(entry_bank)) & set(_words(notice["banco"])) - {"banco"}))


def not_here_yet(notices, entries):
    """Os avisos que ainda não viraram lançamento. entries: [(lançamento, banco)]; cada um responde por um aviso só (dois cafés iguais são dois)."""
    left, out = list(entries), []
    for notice in notices:
        same = next((k for k, (entry, bank) in enumerate(left) if is_same_purchase(notice, entry, bank)), None)
        if same is None:
            out.append(notice)
        else:
            left.pop(same)
    return out


def check_table(data):
    """Confere a tabela das frases inteira; levanta ValueError no primeiro erro. Além do formato e do tempo, ela tem de ler certo os exemplos que traz."""
    rules = notice_table.Rules(data)
    if rules.slowest() > notice_table.MAX_SECONDS:
        raise ValueError("avisos: a tabela é lenta demais")
    for x in rules.examples:
        got = purchase_notices.read(x["titulo"], x["texto"], rules)
        found = [got["loja"], got["valor"]] if got else bool(read(x["titulo"], x["texto"], bank=rules.banks[0][1], rules=rules))
        if found != ([x["loja"], x.get("valor")] if "loja" in x else x.get("decide")):
            raise ValueError(f"avisos: o exemplo {x['texto'][:60]!r}")
