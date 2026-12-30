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

AQUI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # a pasta app
LUGARES = [os.path.join(AQUI, "DOCS.md"), os.path.join(AQUI, "..", "DOCS.md")]  # na imagem, ao lado do server.py; no repositório, do config.yaml
PEDACO, TRECHOS, LETRAS, LIGADO = 1100, 7, 6500, 3000
VAZIAS = set("a o as os um uma de do da dos das em no na nos nas para pra por com sem e ou que se eu me meu minha meus minhas voce ele ela isso isto esse essa este esta como faco faz fazer "
             "fazem onde fica qual quais quando tem ter tenho dar dou posso pode podem quero queria consigo da ao aos ser sao estar estao app apps modulo modulos aplicativo tela aqui la mais menos muito "
             "so ja nao sim the ver usar uso serve funciona ligar ligo desligar desligado inicio".split())
IGUAIS = {"notificacao": "aviso", "notificacoes": "aviso", "notificar": "aviso", "alerta": "aviso", "alertas": "aviso", "telefone": "celular", "smartphone": "celular", "excluir": "apagar",
          "deletar": "apagar", "remover": "apagar", "eliminar": "apagar", "alterar": "mudar", "trocar": "mudar", "modificar": "mudar", "editar": "mudar", "imagem": "foto", "imagens": "foto",
          "escuro": "tema", "claro": "tema", "imprimir": "pdf", "criar": "nova", "adicionar": "nova", "cadastrar": "nova", "por": "nova", "colocar": "nova", "novo": "nova", "incluir": "nova"}
FINS = ("amentos", "imentos", "amento", "imento", "acoes", "icoes", "acao", "icao", "ando", "endo", "indo", "ados", "adas", "idos", "idas", "ado", "ada", "ido", "ida", "ar", "er", "ir", "ou", "ei", "iu", "am", "a", "o", "e", "i")
COMECO = ("Mais", "Configurações", "Integrações", "Opções", "Dados", "Aparência")
CAMINHO = re.compile(r"\*\*((?:" + "|".join(COMECO) + r")\s*›[^*\n]{1,160})\*\*")
APPS = ("ResolvIA", "CronologIA", "MemorIA", "GerencIA", "InventarIA", "EconomIA", "OdisseIA", "CorrerIA")
# «como está a casa?» é uma pergunta dos dados; «como faço…», «onde ligo…» e «dá para…» são de como usar
NAO_E = r"(?!(?:esta|estao|estamos|estou|ta|tao|vai|vao|vou|foi|foram|anda|andam|ficou|ficaram|era|eram|sao|e|assim|sempre|nunca|se)\b)"
COMO = re.compile(r"(?:(?:^|\b(?:e|mas|saber|explica|explique|ensina|ensine|mostra|mostre|diz|diga|sei|tem|de|ver|entendi|lembro)\s)como " + NAO_E + r"\w+|(?:^|\b(?:e|mas|saber|em|sei)\s)onde (?:e que |eu |a gente |que )?(?:"
                  r"fica|ficam|vejo|ver|acho|encontro|lig\w+|deslig\w+|mud\w+|troc\w+|configur\w+|coloc\w+|ponho|por|cri\w+|apag\w+|escolh\w+|ativ\w+|clico|toco|cadastr\w+|escrev\w+|adicion\w+|import\w+|export\w+)\b|"
                  r"\bda (?:pra|para) \w+|\b(?:tem|existe|teria|ha) (?:jeito|um jeito|uma forma|uma opcao|a opcao|opcao)\b|\b(?:pra|para) que serve|\bo que (?:e|faz|significa) (?:o|a|os|as|esse|essa|este|esta) |\bcade (?:o|a) |"
                  r"\bnao (?:acho|encontro|consigo|sei) |\be possivel |\b(?:este|esse|o) (?:app|modulo) (?:faz|tem|consegue|avisa)|\bpasso a passo|\bmanual\b)")

def dobrar(s):
    s = unicodedata.normalize("NFD", str(s or "")).lower()
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def raiz(p):
    """A palavra sem o fim: «avisar», «aviso» e «avisos» são a mesma."""
    p = IGUAIS.get(p, p)
    if len(p) > 4 and p.endswith("s") and not p.endswith("ss"):
        p = p[:-1]
    p = IGUAIS.get(p, p)
    for f in FINS:
        if p.endswith(f) and len(p) - len(f) >= 3:
            return p[:-len(f)][:8]
    return p[:8]


def palavras(s):
    return [raiz(p) for p in re.findall(r"[a-z0-9]{2,}", dobrar(s)) if p not in VAZIAS]


def como(texto):
    return bool(COMO.search(" ".join(re.sub(r"[^a-z0-9]+", " ", dobrar(texto)).split()) + " "))


def _limpa(t):
    t = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", re.sub(r"<img [^>]*>(?:&nbsp;|\s)*", "", t))  # sem o ícone da seção
    t = re.sub(r"\s*\((?:desligad[oa]s? de início; |[^()]*; )?(?:a partir da |desde a )?\d+\.\d+\.\d+(?: ou mais nov[oa])?\)", lambda m: " (desligado de início)" if "desligad" in m.group(0) else "", t)
    return re.sub(r"[ \t]+", " ", t.replace("`", "")).strip()


def _partes(t):
    """Um texto comprido em pedaços de até PEDACO letras, no fim de uma linha ou de uma frase."""
    out, atual = [], ""
    for f in re.split(r"(?<=[.!?:;»]) (?=[A-ZÀ-Ú*«])|\n", t):
        if atual and len(atual) + len(f) + 1 > PEDACO:
            out.append(atual)
            atual = ""
        atual = f"{atual}\n{f}" if atual and re.match(r"\s*([-*]|\d+\.) ", f) else f"{atual} {f.strip()}".strip()
    return out + ([atual] if atual else [])


def _caminho(c):
    """«Configurações › Opções» e «Mais › Configurações › Opções» são o mesmo: [os nomes, do Mais em diante]."""
    ps = [p.strip(" .:;,") for p in c.split("›")]
    ps = [p for p in ps if p]
    ps = ps[:next((i for i, p in enumerate(ps) if p.startswith("(")), None)]  # «Mais › Listas › (a lista) › Prazos»: até a lista
    if ps[0] in COMECO[2:]:
        ps.insert(0, COMECO[1])
    return ps if ps[0] == COMECO[0] else [COMECO[0], *ps]


def separar(texto):
    """[{titulo, texto, onde}]: o manual em trechos. onde: na seção que diz logo no começo em que tela ela fica, essa frase."""
    out, titulos, blocos, codigo = [], [], [], False

    def fecha():
        titulo = " › ".join(t for t in titulos[1:] if t) or (titulos[0] if titulos else "")
        textos = [p for b in blocos for p in _partes(_limpa("\n".join(b))) if p.strip()]
        onde = next((f.strip() for p in textos[:3] for f in re.split(r"(?<=[.!?]) (?=[A-ZÀ-Ú*«])|\n", p) if CAMINHO.search(f)), "")
        out.extend({"titulo": titulo, "texto": p, "onde": "" if onde in p else onde} for p in textos)
        blocos.clear()

    for linha in str(texto or "").split("\n"):
        linha = linha.rstrip("\r ")
        if linha.lstrip().startswith("```"):
            codigo = not codigo
            continue
        if codigo or linha.startswith(("<p ", "<table")):  # as capturas e o índice são para quem lê na tela
            continue
        h = re.match(r"(#{1,4})\s+(.*)", re.sub(r"^<h1[^>]*>(.*)</h1>$", r"# \1", linha))  # o título centralizado
        if h:
            fecha()
            n = len(h.group(1))
            titulos[n - 1:] = [""] * (n - 1 - len(titulos)) + [_limpa(h.group(2))]
        elif not linha.strip():
            blocos.append([])
        elif re.match(r"([-*]|\d+\.) ", linha) or not blocos:
            blocos.append([linha])
        else:
            blocos[-1].append(linha)
    fecha()
    return out


class Manual:
    def __init__(self, nome, lugares=None):
        self.nome, self.lugares, self._t = nome, lugares or LUGARES, None

    def trechos(self):
        if self._t is None:
            self._t = []
            for arq in self.lugares:
                try:
                    with open(arq, encoding="utf-8") as f:
                        ts = separar(f.read())
                except OSError:
                    continue
                for t in ts:
                    t["_p"], t["_h"] = {}, set(palavras(t["titulo"]))
                    fortes = palavras(" ".join(re.findall(r"\*\*([^*]+)\*\*", t["texto"])))
                    for p in palavras(t["texto"]) + fortes:
                        t["_p"][p] = t["_p"].get(p, 0) + 1
                    t["_n"] = sum(t["_p"].values()) or 1
                self._t = ts
                break
        return self._t

    def procurar(self, texto, quantos=TRECHOS, letras=LETRAS):
        """Os trechos que falam do que se perguntou, do mais certo ao menos; [] quando nenhum fala."""
        ts, q = self.trechos(), list(dict.fromkeys(palavras(texto)))
        if not ts or not q:
            return []
        n, media = len(ts), sum(t["_n"] for t in ts) / len(ts)
        peso = {p: math.log(1 + (n - c + 0.5) / (c + 0.5)) for p in q if (c := sum(p in t["_p"] or p in t["_h"] for t in ts))}
        notas = []
        for i, t in enumerate(ts):
            nota = sum(w * (t["_p"].get(p, 0) * 2.2 / (t["_p"].get(p, 0) + 1.2 * (0.3 + 0.7 * t["_n"] / media)) + (1.2 if p in t["_h"] else 0)) for p, w in peso.items())
            juntas = sum(p in t["_p"] or p in t["_h"] for p in peso)
            if nota > 0:
                notas.append((nota * (1 + 0.35 * (juntas - 1)), -i, t))
        notas.sort(key=lambda x: x[:2], reverse=True)
        out, soma = [], 0
        for nota, _, t in notas[:quantos]:
            if out and (nota < notas[0][0] * 0.3 or soma + len(t["texto"]) > letras):
                break
            out.append(t)
            soma += len(t["texto"])
        return out

    def conhecidos(self):
        """Todos os caminhos da tela que o manual escreve em negrito, dos mais compridos aos mais curtos: [[os nomes]]. O que fica em outro app
        («no EconomIA, em **Mais › …**», «ligado lá, em **…**») não entra: daqui não se abre."""
        outros = "|".join(a for a in APPS if a != self.nome)
        de_fora = re.compile(r"(?:\b(?:[Nn]o|[Dd]o)(?: app| módulo)? \**(?:" + outros + r")\b(?!.{0,25}(?:aqui|ligad))[^.!?\n›]{0,25}|\b[Ll]á(?:,? (?:em|ligue|desligue|abra|vá em) | \())$")
        vistos = {}
        for t in self.trechos():
            for c in CAMINHO.finditer(t["texto"]):
                ps = _caminho(c.group(1))
                if not de_fora.search(t["texto"][max(0, c.start() - 80):c.start()]):
                    menor = 3 if ps[1:2] == [COMECO[1]] else 4  # quem escreve até a chave diz também o cartão dela e, nas Configurações, a aba
                    for n in range(len(ps), min(len(ps), menor) - 1, -1):
                        vistos.setdefault(dobrar("›".join(ps[:n])), ps[:n])
        return sorted(vistos.values(), key=lambda ps: (-len(ps), -len("".join(ps))))

    def caminhos(self, resposta, quantos=2):
        """Os caminhos da tela que a resposta diz e que estão no manual, na ordem da resposta: [[os nomes]]."""
        r = " ".join(dobrar(re.sub(r"\s*[›>→]\s*", "›", str(resposta or "").replace("**", ""))).split())
        achou = []
        for ps in self.conhecidos():
            aba = len(ps) > 2 and ps[1] == COMECO[1]
            alvo = dobrar("›".join(ps[1:] if aba else ps))
            onde = r.find(alvo)
            if len(ps) == 3 and aba and r[onde + len(alvo):][:1] == "›":  # vai além da aba, e o manual não conhece: pode ser de outro app
                continue
            if onde >= 0 and not any(a <= onde <= b for a, b, _ in achou):
                achou.append((onde - 5, onde + len("›".join(ps)), ps))
        return [ps for _, _, ps in sorted(achou, key=lambda x: x[0])[:quantos]]

    def texto(self, pergunta):
        """Os trechos, por seção, como a IA lê; "" quando o manual não fala disso."""
        out, titulo = [], None
        for t in self.procurar(pergunta):
            if t["titulo"] != titulo:
                titulo = t["titulo"]
                out.append(f"[{titulo}]" + (f"\n{t['onde']}" if t["onde"] else ""))
            out.append(t["texto"])
        return "\n".join(out)

    @staticmethod
    def _numbers(found, numbers):
        return f"Os números de hoje, das tabelas que o manual cita: {numbers()}" if numbers and "tabela" in dobrar(found) else ""

    def bloco(self, falas, ligado="", numbers=None):
        """O que entra no pedido à IA quando a última fala da pessoa pergunta como usar o app; "" nas outras. falas: as da pessoa, em ordem."""
        falas = [str(f or "") for f in falas]
        if not falas or not como(falas[-1]) or not self.trechos():
            return ""
        curta = len(set(palavras(falas[-1]))) < 2 and len(falas) > 1  # «e onde liga?»: vale também a pergunta de antes
        achou = self.texto(" ".join(falas[-2:]) if curta else falas[-1])
        return "\n".join(x for x in [
            f"A pessoa pode estar perguntando como usar o {self.nome}. Se for isso, responda só com o que o manual do {self.nome} diz, nos trechos abaixo:",
            "- Em até 5 frases curtas: o que tocar, na ordem, com os nomes como estão no manual. Sem listas e sem negrito.",
            "- Diga o caminho da tela por inteiro, escrito igual ao manual (Mais › Configurações › …): dele sai o botão Abrir, embaixo da resposta.",
            "- Se a função está desligada, ou começa desligada, diga primeiro onde ela se liga.",
            f"- Se os trechos não respondem, diga «Não achei isso no manual do {self.nome}.» Não invente botão, tela nem opção.",
            "Se a pergunta é sobre os dados da casa, responda pelos dados, sem o manual.",
            f"Manual do {self.nome}:\n{achou or '(nenhum trecho fala disso)'}",
            self._numbers(achou, numbers),
            f"O que está ligado agora: {ligado[:LIGADO]}" if ligado else "",
        ] if x)

    def descricao(self):
        """O que a ferramenta como_usar diz de si."""
        return (f"Como se faz uma coisa no {self.nome}, pelo manual dele: o que tocar, em que tela fica e onde se liga. Use quando a pessoa pergunta como usar o {self.nome} ou onde fica uma opção "
                "(«como faço para…», «onde ligo…», «dá para…»), não para ver ou mudar dados da casa.")

    def resposta(self, pergunta, ligado="", numbers=None):
        """A ferramenta como_usar: o que o manual diz, as telas de que ele fala e as regras de responder."""
        achou = self.texto(pergunta)
        if not achou:
            return f"O manual do {self.nome} não fala disso. Diga que não achou no manual; não invente botão, tela nem opção."
        telas = "; ".join(" › ".join(ps) for ps in self.caminhos(achou, 8))
        return "\n".join(x for x in [
            f"O que o manual do {self.nome} diz. Responda em até 5 frases curtas, só com isto e com o caminho da tela por inteiro; se estiver desligado, diga primeiro onde se liga:",
            achou, self._numbers(achou, numbers), f"Telas: {telas}" if telas else "", f"O que está ligado agora: {ligado[:LIGADO]}" if ligado else ""] if x)
