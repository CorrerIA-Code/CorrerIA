"""A Conversa responde como usar o app com o que o manual dele (o DOCS.md) diz. O manual.js dos apps em Node faz as mesmas contas.

- `como(texto)`: é uma pergunta de como usar? Só nela o manual vai junto: a conversa de todo dia não gasta nada a mais.
- `procurar(texto)`: os trechos do manual que falam disso, pelas palavras, sem IA e sem internet.
- `bloco(texto, ligado)`: o que entra no pedido à IA: os trechos, o que está ligado agora e as regras.
- `resposta(pergunta, ligado)`: a ferramenta como_usar, para o CorrerIA e as outras IAs.
- `numbers`, nos dois: uma função que diz os números de hoje das tabelas. O manual manda olhar em Tabelas, e a IA que responde precisa do número.
- `caminhos(resposta)`: os caminhos da tela que a resposta diz e que estão mesmo no manual: viram o botão Abrir."""
import math
import os
import re
import unicodedata

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # a pasta app
ALL_PLACES = [os.path.join(HERE, "DOCS.md"), os.path.join(HERE, "..", "DOCS.md")]  # na imagem, ao lado do server.py; no repositório, do config.yaml
CHUNK, EXCERPTS, LETTERS, IS_ENABLED = 1100, 7, 6500, 3000
BLANKS = set("a o as os um uma de do da dos das em no na nos nas para pra por com sem e ou que se eu me meu minha meus minhas voce ele ela isso isto esse essa este esta como faco faz fazer "
             "fazem onde fica qual quais quando tem ter tenho dar dou posso pode podem quero queria consigo da ao aos ser sao estar estao app apps modulo modulos aplicativo tela aqui la mais menos muito "
             "so ja nao sim the ver usar uso serve funciona ligar ligo desligar desligado inicio".split())
EQUALS = {"notificacao": "aviso", "notificacoes": "aviso", "notificar": "aviso", "alerta": "aviso", "alertas": "aviso", "telefone": "celular", "smartphone": "celular", "excluir": "apagar",
          "deletar": "apagar", "remover": "apagar", "eliminar": "apagar", "alterar": "mudar", "trocar": "mudar", "modificar": "mudar", "editar": "mudar", "imagem": "foto", "imagens": "foto",
          "escuro": "tema", "claro": "tema", "imprimir": "pdf", "criar": "nova", "adicionar": "nova", "cadastrar": "nova", "por": "nova", "colocar": "nova", "novo": "nova", "incluir": "nova"}
ENDS = ("amentos", "imentos", "amento", "imento", "acoes", "icoes", "acao", "icao", "ando", "endo", "indo", "ados", "adas", "idos", "idas", "ado", "ada", "ido", "ida", "ar", "er", "ir", "ou", "ei", "iu", "am", "a", "o", "e", "i")
BEGINNING = ("Mais", "Configurações", "Integrações", "Opções", "Dados", "Aparência")
PATH = re.compile(r"\*\*((?:" + "|".join(BEGINNING) + r")\s*›[^*\n]{1,160})\*\*")
APPS = ("ResolvIA", "CronologIA", "MemorIA", "GerencIA", "InventarIA", "EconomIA", "OdisseIA", "CorrerIA")
# «como está a casa?» é uma pergunta dos dados; «como faço…», «onde ligo…» e «dá para…» são de como usar
IS_NOT = r"(?!(?:esta|estao|estamos|estou|ta|tao|vai|vao|vou|foi|foram|anda|andam|ficou|ficaram|era|eram|sao|e|assim|sempre|nunca|se)\b)"
HOW = re.compile(r"(?:(?:^|\b(?:e|mas|saber|explica|explique|ensina|ensine|mostra|mostre|diz|diga|sei|tem|de|ver|entendi|lembro)\s)como " + IS_NOT + r"\w+|(?:^|\b(?:e|mas|saber|em|sei)\s)onde (?:e que |eu |a gente |que )?(?:"
                  r"fica|ficam|vejo|ver|acho|encontro|lig\w+|deslig\w+|mud\w+|troc\w+|configur\w+|coloc\w+|ponho|por|cri\w+|apag\w+|escolh\w+|ativ\w+|clico|toco|cadastr\w+|escrev\w+|adicion\w+|import\w+|export\w+)\b|"
                  r"\bda (?:pra|para) \w+|\b(?:tem|existe|teria|ha) (?:jeito|um jeito|uma forma|uma opcao|a opcao|opcao)\b|\b(?:pra|para) que serve|\bo que (?:e|faz|significa) (?:o|a|os|as|esse|essa|este|esta) |\bcade (?:o|a) |"
                  r"\bnao (?:acho|encontro|consigo|sei) |\be possivel |\b(?:este|esse|o) (?:app|modulo) (?:faz|tem|consegue|avisa)|\bpasso a passo|\bmanual\b)")

def fold(s):
    s = unicodedata.normalize("NFD", str(s or "")).lower()
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def root(p):
    """A palavra sem o fim: «avisar», «aviso» e «avisos» são a mesma."""
    p = EQUALS.get(p, p)
    if len(p) > 4 and p.endswith("s") and not p.endswith("ss"):
        p = p[:-1]
    p = EQUALS.get(p, p)
    for f in ENDS:
        if p.endswith(f) and len(p) - len(f) >= 3:
            return p[:-len(f)][:8]
    return p[:8]


def words(s):
    return [root(p) for p in re.findall(r"[a-z0-9]{2,}", fold(s)) if p not in BLANKS]


def how(text):
    return bool(HOW.search(" ".join(re.sub(r"[^a-z0-9]+", " ", fold(text)).split()) + " "))


def _clean(t):
    t = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", re.sub(r"<img [^>]*>(?:&nbsp;|\s)*", "", t))  # sem o ícone da seção
    t = re.sub(r"\s*\((?:desligad[oa]s? de início; |[^()]*; )?(?:a partir da |desde a )?\d+\.\d+\.\d+(?: ou mais nov[oa])?\)", lambda m: " (desligado de início)" if "desligad" in m.group(0) else "", t)
    return re.sub(r"[ \t]+", " ", t.replace("`", "")).strip()


def _parts(t):
    """Um texto comprido em pedaços de até PEDACO letras, no fim de uma linha ou de uma frase."""
    out, current = [], ""
    for f in re.split(r"(?<=[.!?:;»]) (?=[A-ZÀ-Ú*«])|\n", t):
        if current and len(current) + len(f) + 1 > CHUNK:
            out.append(current)
            current = ""
        current = f"{current}\n{f}" if current and re.match(r"\s*([-*]|\d+\.) ", f) else f"{current} {f.strip()}".strip()
    return out + ([current] if current else [])


def _path(c):
    """«Configurações › Opções» e «Mais › Configurações › Opções» são o mesmo: [os nomes, do Mais em diante]."""
    ps = [p.strip(" .:;,") for p in c.split("›")]
    ps = [p for p in ps if p]
    ps = ps[:next((i for i, p in enumerate(ps) if p.startswith("(")), None)]  # «Mais › Listas › (a lista) › Prazos»: até a lista
    if ps[0] in BEGINNING[2:]:
        ps.insert(0, BEGINNING[1])
    return ps if ps[0] == BEGINNING[0] else [BEGINNING[0], *ps]


def separate(text):
    """[{titulo, texto, onde}]: o manual em trechos. onde: na seção que diz logo no começo em que tela ela fica, essa frase."""
    out, title_list, blocks, code = [], [], [], False

    def closes():
        title = " › ".join(t for t in title_list[1:] if t) or (title_list[0] if title_list else "")
        texts = [p for b in blocks for p in _parts(_clean("\n".join(b))) if p.strip()]
        where = next((f.strip() for p in texts[:3] for f in re.split(r"(?<=[.!?]) (?=[A-ZÀ-Ú*«])|\n", p) if PATH.search(f)), "")
        out.extend({"titulo": title, "texto": p, "onde": "" if where in p else where} for p in texts)
        blocks.clear()

    for row in str(text or "").split("\n"):
        row = row.rstrip("\r ")
        if row.lstrip().startswith("```"):
            code = not code
            continue
        if code or row.startswith(("<p ", "<table")):  # as capturas e o índice são para quem lê na tela
            continue
        h = re.match(r"(#{1,4})\s+(.*)", re.sub(r"^<h1[^>]*>(.*)</h1>$", r"# \1", row))  # o título centralizado
        if h:
            closes()
            n = len(h.group(1))
            title_list[n - 1:] = [""] * (n - 1 - len(title_list)) + [_clean(h.group(2))]
        elif not row.strip():
            blocks.append([])
        elif re.match(r"([-*]|\d+\.) ", row) or not blocks:
            blocks.append([row])
        else:
            blocks[-1].append(row)
    closes()
    return out


class Manual:
    def __init__(self, name, places=None):
        self.name, self.places, self._t = name, places or ALL_PLACES, None

    def excerpts(self):
        if self._t is None:
            self._t = []
            for file in self.places:
                try:
                    with open(file, encoding="utf-8") as f:
                        ts = separate(f.read())
                except OSError:
                    continue
                for t in ts:
                    t["_p"], t["_h"] = {}, set(words(t["titulo"]))
                    strong = words(" ".join(re.findall(r"\*\*([^*]+)\*\*", t["texto"])))
                    for p in words(t["texto"]) + strong:
                        t["_p"][p] = t["_p"].get(p, 0) + 1
                    t["_n"] = sum(t["_p"].values()) or 1
                self._t = ts
                break
        return self._t

    def search_for(self, text, how_many=EXCERPTS, letters=LETTERS):
        """Os trechos que falam do que se perguntou, do mais certo ao menos; [] quando nenhum fala."""
        ts, q = self.excerpts(), list(dict.fromkeys(words(text)))
        if not ts or not q:
            return []
        n, media = len(ts), sum(t["_n"] for t in ts) / len(ts)
        weight = {p: math.log(1 + (n - c + 0.5) / (c + 0.5)) for p in q if (c := sum(p in t["_p"] or p in t["_h"] for t in ts))}
        notes_list = []
        for i, t in enumerate(ts):
            note = sum(w * (t["_p"].get(p, 0) * 2.2 / (t["_p"].get(p, 0) + 1.2 * (0.3 + 0.7 * t["_n"] / media)) + (1.2 if p in t["_h"] else 0)) for p, w in weight.items())
            merged_list = sum(p in t["_p"] or p in t["_h"] for p in weight)
            if note > 0:
                notes_list.append((note * (1 + 0.35 * (merged_list - 1)), -i, t))
        notes_list.sort(key=lambda x: x[:2], reverse=True)
        out, total = [], 0
        for note, _, t in notes_list[:how_many]:
            if out and (note < notes_list[0][0] * 0.3 or total + len(t["texto"]) > letters):
                break
            out.append(t)
            total += len(t["texto"])
        return out

    def known_items(self):
        """Todos os caminhos da tela que o manual escreve em negrito, dos mais compridos aos mais curtos: [[os nomes]]. O que fica em outro app
        («no EconomIA, em **Mais › …**», «ligado lá, em **…**») não entra: daqui não se abre."""
        other_items = "|".join(a for a in APPS if a != self.name)
        from_outside = re.compile(r"(?:\b(?:[Nn]o|[Dd]o)(?: app| módulo)? \**(?:" + other_items + r")\b(?!.{0,25}(?:aqui|ligad))[^.!?\n›]{0,25}|\b[Ll]á(?:,? (?:em|ligue|desligue|abra|vá em) | \())$")
        seen_items = {}
        for t in self.excerpts():
            for c in PATH.finditer(t["texto"]):
                ps = _path(c.group(1))
                if not from_outside.search(t["texto"][max(0, c.start() - 80):c.start()]):
                    smaller = 3 if ps[1:2] == [BEGINNING[1]] else 4  # quem escreve até a chave diz também o cartão dela e, nas Configurações, a aba
                    for n in range(len(ps), min(len(ps), smaller) - 1, -1):
                        seen_items.setdefault(fold("›".join(ps[:n])), ps[:n])
        return sorted(seen_items.values(), key=lambda ps: (-len(ps), -len("".join(ps))))

    def paths(self, response, how_many=2):
        """Os caminhos da tela que a resposta diz e que estão no manual, na ordem da resposta: [[os nomes]]."""
        r = " ".join(fold(re.sub(r"\s*[›>→]\s*", "›", str(response or "").replace("**", ""))).split())
        did_find = []
        for ps in self.known_items():
            tab = len(ps) > 2 and ps[1] == BEGINNING[1]
            target = fold("›".join(ps[1:] if tab else ps))
            where = r.find(target)
            if len(ps) == 3 and tab and r[where + len(target):][:1] == "›":  # vai além da aba, e o manual não conhece: pode ser de outro app
                continue
            if where >= 0 and not any(a <= where <= b for a, b, _ in did_find):
                did_find.append((where - 5, where + len("›".join(ps)), ps))
        return [ps for _, _, ps in sorted(did_find, key=lambda x: x[0])[:how_many]]

    def text(self, question):
        """Os trechos, por seção, como a IA lê; "" quando o manual não fala disso."""
        out, title = [], None
        for t in self.search_for(question):
            if t["titulo"] != title:
                title = t["titulo"]
                out.append(f"[{title}]" + (f"\n{t['onde']}" if t["onde"] else ""))
            out.append(t["texto"])
        return "\n".join(out)

    @staticmethod
    def _numbers(found, numbers):
        return f"Os números de hoje, das tabelas que o manual cita: {numbers()}" if numbers and "tabela" in fold(found) else ""

    def block(self, speeches, is_enabled="", numbers=None):
        """O que entra no pedido à IA quando a última fala da pessoa pergunta como usar o app; "" nas outras. falas: as da pessoa, em ordem."""
        speeches = [str(f or "") for f in speeches]
        if not speeches or not how(speeches[-1]) or not self.excerpts():
            return ""
        is_short = len(set(words(speeches[-1]))) < 2 and len(speeches) > 1  # «e onde liga?»: vale também a pergunta de antes
        did_find = self.text(" ".join(speeches[-2:]) if is_short else speeches[-1])
        return "\n".join(x for x in [
            f"A pessoa pode estar perguntando como usar o {self.name}. Se for isso, responda só com o que o manual do {self.name} diz, nos trechos abaixo:",
            "- Em até 5 frases curtas: o que tocar, na ordem, com os nomes como estão no manual. Sem listas e sem negrito.",
            "- Diga o caminho da tela por inteiro, escrito igual ao manual (Mais › Configurações › …): dele sai o botão Abrir, embaixo da resposta.",
            "- Se a função está desligada, ou começa desligada, diga primeiro onde ela se liga.",
            f"- Se os trechos não respondem, diga «Não achei isso no manual do {self.name}.» Não invente botão, tela nem opção.",
            "Se a pergunta é sobre os dados da casa, responda pelos dados, sem o manual.",
            f"Manual do {self.name}:\n{did_find or '(nenhum trecho fala disso)'}",
            self._numbers(did_find, numbers),
            f"O que está ligado agora: {is_enabled[:IS_ENABLED]}" if is_enabled else "",
        ] if x)

    def description(self):
        """O que a ferramenta como_usar diz de si."""
        return (f"Como se faz uma coisa no {self.name}, pelo manual dele: o que tocar, em que tela fica e onde se liga. Use quando a pessoa pergunta como usar o {self.name} ou onde fica uma opção "
                "(«como faço para…», «onde ligo…», «dá para…»), não para ver ou mudar dados da casa.")

    def response(self, question, is_enabled="", numbers=None):
        """A ferramenta como_usar: o que o manual diz, as telas de que ele fala e as regras de responder."""
        did_find = self.text(question)
        if not did_find:
            return f"O manual do {self.name} não fala disso. Diga que não achou no manual; não invente botão, tela nem opção."
        screen_list = "; ".join(" › ".join(ps) for ps in self.paths(did_find, 8))
        return "\n".join(x for x in [
            f"O que o manual do {self.name} diz. Responda em até 5 frases curtas, só com isto e com o caminho da tela por inteiro; se estiver desligado, diga primeiro onde se liga:",
            did_find, self._numbers(did_find, numbers), f"Telas: {screen_list}" if screen_list else "", f"O que está ligado agora: {is_enabled[:IS_ENABLED]}" if is_enabled else ""] if x)
