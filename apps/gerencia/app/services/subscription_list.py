"""As assinaturas que o GerencIA conhece, da tabela que fica no GitHub (shared/tables/subscriptions.json): a página oficial de preços de cada uma, o aparelho em que ela
funciona e como o nome aparece num fixo ou na fatura. As duas listas mudam no lugar quando a tabela muda: quem as importou vê a de agora."""
import re

from shared.live_tables import is_page

TVS = ("tv_samsung", "tv_lg", "android_tv", "fire_tv", "roku", "apple_tv")
PHONES = ("android", "ios")
GROUPS = {"tvs": TVS, "celular": PHONES}
DEVICES = {*TVS, *PHONES, "xbox", "playstation", "switch"}
KINDS = {"video": "Vídeo", "musica": "Música", "jogos": "Jogos"}
FIELDS = {"promocoes": ("nome",), "precos": ("nome", "curto")}
IDENTIFIER, WORDS = re.compile(r"[a-z0-9_]{2,30}"), re.compile(r"[a-z0-9]+(?: [a-z0-9]+)*")
MAX_ROWS, MAX_TEXT = 200, 60

PROMOTIONS, PROMOTION = [], {}  # as de vídeo, música e jogos: a lista, na ordem da tela, e pelo id
PRICES, PRICE = [], {}  # as que têm um plano anual para comparar


def _is_text(value, pattern=None):
    return isinstance(value, str) and 1 <= len(value.strip()) == len(value) <= MAX_TEXT and value.isprintable() and (pattern is None or pattern.fullmatch(value) is not None)


def _check(row, kind):
    if not isinstance(row, dict) or not _is_text(row.get("id"), IDENTIFIER) or not all(_is_text(row.get(k)) for k in FIELDS[kind]):
        raise ValueError(f"as assinaturas: {row}"[:120])
    words, exact = row.get("palavras"), row.get("exatas", [])
    if not all(isinstance(x, list) and len(x) <= 20 and all(_is_text(w, WORDS) for w in x) for x in (words, exact)) or not words:
        raise ValueError(f"as assinaturas: as palavras de {row['nome']}")
    if not is_page(row.get("url")):
        raise ValueError(f"as assinaturas: a página de {row['nome']}")
    where = row.get("onde")
    if kind == "promocoes" and (row.get("tipo") not in KINDS or not isinstance(where, list) or not where or not all(isinstance(x, str) and x in GROUPS.keys() | DEVICES for x in where)):
        raise ValueError(f"as assinaturas: onde {row['nome']} funciona")


def check_table(data):
    """Confere a tabela inteira; levanta ValueError no primeiro erro."""
    for kind, fewest in (("promocoes", 5), ("precos", 1)):
        rows = data.get(kind) if isinstance(data, dict) else None
        if not isinstance(rows, list) or not fewest <= len(rows) <= MAX_ROWS:
            raise ValueError("as assinaturas: a forma")
        for row in rows:
            _check(row, kind)
        if len({row["id"] for row in rows}) != len(rows):
            raise ValueError("as assinaturas: uma repetida")


def _ready(row):
    """A linha com o padrão que reconhece o nome (já sem acento e em minúsculas) e os aparelhos um por um."""
    pattern = rf"\b(?:{'|'.join(row['palavras'])})\b" + "".join(rf"|^{word}$" for word in row.get("exatas", ()))
    where = tuple(device for x in row.get("onde", ()) for device in GROUPS.get(x, (x,)))
    return {**{k: v for k, v in row.items() if k not in ("palavras", "exatas")}, "padrao": pattern, **({"onde": where} if where else {})}


def use_table(data):
    for rows, by_id, kind in ((PROMOTIONS, PROMOTION, "promocoes"), (PRICES, PRICE, "precos")):
        rows[:] = map(_ready, data[kind])
        by_id.update({row["id"]: row for row in rows})
        for gone in by_id.keys() - {row["id"] for row in rows}:
            del by_id[gone]
