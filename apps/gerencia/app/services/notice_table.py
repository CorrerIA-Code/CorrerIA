"""A tabela das frases dos bancos (shared/tables/bank-notices.json): o que cada frase pode ter, a conferência dela e os padrões prontos para procurar.

A tabela vem da internet, e um padrão ruim travaria o servidor. Por isso ela só traz palavras, e quem monta a expressão regular é este arquivo: sem
repetição dentro de repetição, com tamanho máximo e com um teste de tempo nos piores textos antes de valer."""
import json
import re
import time

MAX_BYTES, MAX_PHRASES, MAX_PHRASE, MAX_WAYS, MAX_EXAMPLES = 64 * 1024, 200, 90, 12, 60
MAX_SECONDS = 5  # do processador, nos piores textos: o normal é menos de um décimo
MAX_TEXT = 600   # o que se lê de um aviso
MAX_STORE = 120  # a loja mais comprida que se procura; name_of_store corta em 60
WORD = re.compile(r"\*?[a-z0-9]{1,30}\*?")
TOKENS = {"{valor}": "§", "{cartao}": r"[:*x•. ]{0,12}\d{4}", "{numero}": r"\d", "{inicio}": r"^[^a-z0-9§]*", "{fim}": "$"}
MARKS = {":", "-", "–", ",", ";", "."}
SENTENCE_END = r"\s*(?:[,;|(]|\.(?:\s|$)|$|\s-\s|§|·)"
ACCENTS = str.maketrans({"a": "[aáàâã]", "e": "[eéê]", "i": "[ií]", "o": "[oóôõ]", "u": "[uúü]", "c": "[cç]"})
LISTS = ("compra", "feita", "nao_e", "saiu", "saiu_com_dia", "nao_saiu", "nao_e_o_preco", "nao_e_o_gasto", "debito", "credito", "da_conta", "vezes")
APP = re.compile(r"[a-z0-9._]{2,60}")
BANK = re.compile(r"[^\W_][\w .&'-]{1,39}")
WORST = ("em " * 200, "r$ 1,00 " * 75, "§ " * 300, "a" * MAX_TEXT, "final 1234 - " * 46, "no na a para em ate " * 30, "compra aprovada: x " * 32, "- " * 300, "12 x de " * 75)


def _word(text, accents):
    """«aprovad*|pag*» -> (?:aprovad\\w*|pag\\w*), cada opção com as bordas dela."""
    options = []
    for option in text.split("|"):
        letters = option.strip("*")
        if not WORD.fullmatch(option) or ("*" in option and len(letters) < 3):
            raise ValueError(f"avisos: a palavra {option[:30]!r}")
        options.append(("" if option.startswith("*") else r"\b") + (letters.translate(ACCENTS) if accents else letters) + (r"\w*" if option.endswith("*") else r"\b"))
    return options[0] if len(options) == 1 else "(?:" + "|".join(options) + ")"


def phrase_pattern(phrase, accents=False):
    """Uma frase da tabela como expressão regular. accents: para procurar no texto como o banco escreveu."""
    if not isinstance(phrase, str) or not 0 < len(phrase) <= MAX_PHRASE:
        raise ValueError(f"avisos: a frase {str(phrase)[:40]!r}")
    out, glued = "", True
    for part in phrase.split(" "):
        loose = part in TOKENS or part in MARKS
        piece = TOKENS.get(part) or (re.escape(part) if loose else _word(part, accents))
        out += ("" if not out else r"\s*" if loose or glued else "[ -]") + piece
        glued = loose
    return out


def _phrases(values, name, allowed=None):
    if not isinstance(values, list) or not 0 < len(values) <= MAX_PHRASES or (allowed and not all(isinstance(x, str) and allowed.fullmatch(x) for x in values)):
        raise ValueError(f"avisos: a lista {name}")
    return values


def _any_of(values, name, accents=False):
    return "|".join(phrase_pattern(p, accents) for p in _phrases(values, name))


def _store_patterns(store):
    """Os jeitos de achar a loja: depois do que ela vem, com o que nunca começa e até onde vai."""
    if not isinstance(store, dict) or not isinstance(store.get("jeitos"), list) or not 0 < len(store["jeitos"]) <= MAX_WAYS:
        raise ValueError("avisos: os jeitos da loja")
    never = rf"(?!\d|§|{_any_of(store.get('nao_comeca_com'), 'nao_comeca_com', True)})"
    ends = rf"{SENTENCE_END}|\s+(?:{_any_of(store.get('fim_da_frase'), 'fim_da_frase', True)})"
    out = []
    for way in store["jeitos"]:
        if not isinstance(way, dict):
            raise ValueError("avisos: um jeito da loja")
        # depois do valor ou do final do cartão, a loja pode vir colada; depois de uma palavra, só com espaço
        after = "|".join(phrase_pattern(p, True) + (r"\s*" if "{" in p else r"\s+") for p in _phrases(way.get("depois_de"), "depois_de"))
        until = "|".join(ends if p == "{frase}" else r"\s*" + phrase_pattern(p, True) for p in _phrases(way.get("ate"), "ate"))
        out.append(re.compile(rf"(?:{after}){never}([^\s,.·].{{0,{MAX_STORE}}}?)(?={until})", re.I))
    return tuple(out)


class Rules:
    """A tabela pronta: um padrão por lista, os jeitos da loja, os bancos e as palavras que não são nome de ninguém."""

    def __init__(self, data):
        if not isinstance(data, dict) or len(json.dumps(data, ensure_ascii=False).encode()) > MAX_BYTES:
            raise ValueError("avisos: a tabela")
        self.phrases = {name: re.compile(_any_of(data.get(name), name)) for name in LISTS}
        self.not_the_price = re.compile(rf"(?:{self.phrases['nao_e_o_preco'].pattern})[^.;·]{{0,25}}$")
        self.not_the_spending = re.compile(rf"(?:{self.phrases['nao_e_o_gasto'].pattern}).{{0,60}}$")
        self.stores = _store_patterns(data.get("loja"))
        self.not_a_store = {"", *_phrases(data["loja"].get("nao_e_loja"), "nao_e_loja", WORD)}
        if not all(WORD.fullmatch(word) and "*" not in word for word in data["vezes"]):
            raise ValueError("avisos: a lista vezes")
        self.times_words = "|".join(data["vezes"])
        self.times = re.compile(rf"\b(\d{{1,2}})\s?(?:{self.times_words})\b", re.I)
        self.banks = tuple((self._text(x, "app", APP), self._text(x, "banco", BANK)) for x in _phrases(data.get("bancos"), "bancos"))
        self.messaging = tuple(self._text({"app": x}, "app", APP) for x in _phrases(data.get("mensagens"), "mensagens"))
        self.words = re.compile("(?:" + "|".join(sorted(self._vocabulary(data))) + ")")
        self.examples = _phrases(data.get("exemplos"), "exemplos")
        if len(self.examples) > MAX_EXAMPLES or not all(isinstance(x, dict) and isinstance(x.get("texto"), str) and isinstance(x.get("titulo"), str) for x in self.examples):
            raise ValueError("avisos: os exemplos")

    @staticmethod
    def _text(item, field, allowed):
        value = item.get(field) if isinstance(item, dict) else None
        if not isinstance(value, str) or not allowed.fullmatch(value):
            raise ValueError(f"avisos: {field} {str(value)[:40]!r}")
        return value

    @staticmethod
    def _vocabulary(data):
        """As palavras que podem ficar escritas numa forma aprendida: as da tabela, uma a uma."""
        words = set()
        for phrase in [p for name in LISTS for p in data[name]] + _phrases(data.get("palavras"), "palavras"):
            for option in re.split(r"[ |]", phrase if isinstance(phrase, str) else "?"):
                if option in TOKENS or option in MARKS:
                    continue
                if not WORD.fullmatch(option):
                    raise ValueError(f"avisos: a palavra {option[:30]!r}")
                words.add(option.replace("*", "[a-z]*"))
        return words

    def says(self, name, text):
        return self.phrases[name].search(text)

    def slowest(self):
        """Os segundos de processador gastos com os piores textos."""
        start = time.thread_time()
        for text in WORST:
            for pattern in (*self.phrases.values(), *self.stores, self.times, self.not_the_price, self.not_the_spending):
                pattern.findall(text[:MAX_TEXT])
        return time.thread_time() - start
