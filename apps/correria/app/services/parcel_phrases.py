"""As frases dos e-mails de encomenda, da tabela parcel-phrases: as que dizem que o e-mail fala de uma compra da pessoa, as de cada situação e as palavras com que se procuram as lojas
no Gmail. São frases simples, nunca expressões regulares: {n} é um número, e … são até 60 letras da mesma frase. Sem a IA, elas bastam para saber que há uma encomenda e em que pé está."""
import json
import os
import re
import unicodedata

TABLE = "parcel-phrases"
SITUATIONS = ("comprada", "a_caminho", "saiu", "entregue", "retirar", "falhou", "cancelada")
NUMBER, GAP = "{n}", "…"
MAX_PHRASES, MAX_LETTERS, LEAST_LETTERS, LEAST_IN_ONE_WORD = 200, 60, 6, 7
ALLOWED, SEARCH = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*"), re.compile(r"[a-z]{3,20}(?: [a-z]{3,20}){0,2}|a caminho")
# o que qualquer e-mail diz: uma frase que aparece aqui faria a propaganda, a fatura e o boletim virarem encomenda
ANY_MAIL = """Olá, Ana! Só hoje: até 50% de desconto em todo o site, com entrega grátis para a sua casa e frete para todo o Brasil. Aproveite e compre agora. Avalie o seu atendimento.
Sua fatura chegou e vence no dia 10. O pagamento pode ser feito pelo aplicativo. Confira as novidades da semana na nossa loja, em até 10 vezes sem juros. Para deixar de receber os nossos
e-mails, use o link do fim desta mensagem. Em caso de dúvida, fale com a gente pelo telefone ou no site. Este e-mail foi enviado para você porque fez um cadastro. Todos os direitos reservados. Atenciosamente, equipe da loja.
Hello! Don't miss our sale: free delivery on everything in our store. Shop now and save today. You are receiving this email because you signed up. Click here to unsubscribe. All rights reserved."""


def flat(text):
    """Minúsculo, sem acento, com um espaço só e o «nº» como «no». A quebra de linha fica: o fim de uma linha é o fim de uma frase."""
    plain = "".join(c for c in unicodedata.normalize("NFD", str(text or "").lower()) if unicodedata.category(c) != "Mn").replace("º", "o").replace("°", "o")
    return "\n".join(line for line in (" ".join(x.split()) for x in plain.splitlines()) if line)


MARK = r"(?:[#:]\s*)?(?:n(?:o|umero)?\b\.?\s*)?(?:[#:]\s*)?"  # antes do número: nº, no, numero, # ou dois-pontos


def _pattern(phrase):
    pieces = [MARK + r"\d[\w-]*" if w == NUMBER else r"[^.!?\n]{0,60}?" if w == GAP else re.escape(w) for w in flat(phrase).split()]
    return r"(?<![a-z0-9])" + r"\s*".join(pieces) + r"(?![a-z0-9])" if NUMBER in phrase or GAP in phrase else r"(?<![a-z0-9])" + r"\s+".join(pieces) + r"(?![a-z0-9])"


def _compile(phrases):
    return re.compile("|".join(map(_pattern, phrases)))


def _check(phrases, what):
    if not isinstance(phrases, list) or not 1 <= len(phrases) <= MAX_PHRASES:
        raise ValueError(f"as frases de encomenda: {what}")
    for phrase in phrases:
        words = flat(phrase).split() if isinstance(phrase, str) else []
        real = [w for w in words if w not in (NUMBER, GAP)]
        good = 1 <= len(words) and len(str(phrase)) <= MAX_LETTERS and words[0] not in (NUMBER, GAP) and words[-1] != GAP and all(ALLOWED.fullmatch(w) for w in real) and words.count(NUMBER) + words.count(GAP) <= 1
        if not good or sum(map(len, real)) < LEAST_LETTERS and NUMBER not in words or len(words) == 1 and len(words[0]) < LEAST_IN_ONE_WORD or re.search(_pattern(phrase), flat(ANY_MAIL)):
            raise ValueError(f"as frases de encomenda: «{str(phrase)[:MAX_LETTERS]}», em {what}")


def check_table(data):
    """Confere a tabela inteira; levanta ValueError na primeira frase vazia, curta demais, que não é simples ou que pegaria qualquer e-mail."""
    if not isinstance(data, dict) or not isinstance(data.get("situacoes"), dict) or set(data["situacoes"]) != set(SITUATIONS):
        raise ValueError("as frases de encomenda: a forma")
    for what in ("compra", "talvez"):
        _check(data.get(what), what)
    for situation, phrases in data["situacoes"].items():
        _check(phrases, situation)
    before_day = data.get("chegada")
    if not isinstance(before_day, list) or not 1 <= len(before_day) <= 40 or not all(isinstance(p, str) and 5 <= len(flat(p)) <= MAX_LETTERS and all(ALLOWED.fullmatch(w) for w in flat(p).split()) for p in before_day):
        raise ValueError("as frases de encomenda: as da chegada")
    words = data.get("procura")
    if not isinstance(words, list) or not 1 <= len(words) <= 20 or not all(isinstance(w, str) and SEARCH.fullmatch(flat(w)) and w == w.strip() and '"' not in w for w in words):
        raise ValueError("as frases de encomenda: as palavras da procura")


_now = {}


def use_table(data):
    _now.update(purchase=_compile(data["compra"]), maybe=_compile(data["talvez"]), situations={s: _compile(data["situacoes"][s]) for s in SITUATIONS}, arrival=_compile(data["chegada"]), search=list(data["procura"]))


with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tables", f"{TABLE}.json"), encoding="utf-8") as _file:
    use_table(json.load(_file)["data"])


def gmail_query():
    """A procura no Gmail dos e-mails que falam de pedido no assunto."""
    return "subject:(" + " OR ".join(f'"{w}"' if " " in w else w for w in _now["search"]) + ") -in:sent"


def mentions(subject, text):
    """O e-mail fala de uma encomenda, com certeza ou talvez? Com a IA, é ela que confere."""
    mail = flat(f"{subject}\n{text}")
    return any(p.search(mail) for p in (_now["purchase"], _now["maybe"], *_now["situations"].values()))


def situation(subject, text):
    """Em que pé está a compra de quem recebeu o e-mail, sem a IA; "" sem uma frase de compra e uma de situação. O assunto vale mais; no texto, a primeira que aparece, porque o fim
    do e-mail às vezes traz o caminho inteiro («recebido, enviado, entregue»)."""
    if not _now["purchase"].search(flat(f"{subject}\n{text}")):
        return ""
    in_subject = [s for s, p in _now["situations"].items() if p.search(flat(subject))]
    if in_subject:
        return in_subject[-1]  # «Seu pedido enviado foi entregue»: a mais adiantada
    in_text = {m.start(): s for s, p in _now["situations"].items() if (m := p.search(flat(text)))}
    return in_text[min(in_text)] if in_text else ""


def around_arrival(subject, text):
    """Os pedaços do e-mail que dizem o dia em que ela chega: o que vem logo depois de cada frase da chegada."""
    mail = flat(f"{subject}\n{text}")
    return " | ".join(mail[m.start():m.end() + 40] for m in _now["arrival"].finditer(mail))


def order_number(subject, text):
    """O número do pedido, escrito depois de «pedido», «encomenda» ou «order»."""
    m = re.search(rf"\b(?:pedido|encomenda|order)\s*{MARK}([a-z0-9-]*\d[a-z0-9-]{{3,}})", flat(f"{subject}\n{text}"))
    return m[1].strip("-") if m else ""
