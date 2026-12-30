"""As regras dos títulos, as mesmas para a tela e para as ferramentas do CorrerIA: limpar o que chega, achar um título, criar com os
detalhes do TMDB ou do IGDB, mudar a situação, quem, a categoria e o episódio, e o próximo episódio. Só mexem no dicionário dos dados:
nada aqui grava."""
import re
import secrets
import unicodedata
from datetime import date, datetime

from integrations import gamerpower
from integrations import streaming_services as ST
from services import age_rating

# Duas situações; o Vendo e o Abandonado de antes viram Quero ver (a série continua com o episódio em que parou)
STATUSES = {"quero": "Quero ver", "visto": "Visto"}
# Num jogo, as mesmas duas situações com os nomes de jogo
GAME_STATUS = {"quero": "Quero jogar", "visto": "Jogado"}
BOOK_STATUS = {"quero": "Quero ler", "visto": "Lido"}
MAX_CATEGORIES = 40
CAT_RE = re.compile(r"^c[0-9a-f]{6}$")
KINDS = {"filme": "Filme", "serie": "Série", "jogo": "Jogo", "livro": "Livro"}
PLURALS = {"filme": "filmes", "serie": "séries", "jogo": "jogos", "livro": "livros"}
NEW_KINDS = ("livro",)  # um tipo que chegou depois começa desligado (Opções › O que controlar)
SOURCES = {"filme": "tmdb", "serie": "tmdb", "jogo": "igdb", "livro": "ol"}
SOURCE_NAME = {"tmdb": "TMDB", "igdb": "IGDB", "ol": "Open Library", "gb": "Google Books"}
# Cada categoria tem uma cor da paleta da família
COLORS = ["vermelho", "coral", "laranja", "ouro", "verde", "menta", "turquesa", "azul", "indigo", "lilas", "rosa", "grafite"]


def free_color(item_list):
    """A cor de uma categoria nova: a primeira da paleta (sem o Grafite) que nenhuma da lista usa; todas usadas, a seguinte."""
    used = {c.get("cor") for c in item_list}
    return next((c for c in COLORS[:-1] if c not in used), COLORS[len(item_list) % (len(COLORS) - 1)])
IGDB_COVER_RE = re.compile(r"^[a-z0-9]{2,40}$")
GB_RE = re.compile(r"^[A-Za-z0-9_-]{6,20}$")  # O id de um livro no Google Books
BOOK_COVER_RE = re.compile(r"^(?:\d{1,12}|gb-[A-Za-z0-9_-]{6,20}|isbn-\d{13})$")  # a da Open Library, a do Google Books ou a do ISBN
MONTH_RE = re.compile(r"^\d{4}-\d{2}$")
# Os gêneros dos jogos (do IGDB) e dos livros (do Google Books e da Open Library) em português; o mesmo gênero nas duas línguas («Adventure» e
# «Aventura») conta como um
GENRES_PT = {
    "adventure": "Aventura", "action": "Ação", "action & adventure": "Ação e aventura", "racing": "Corrida", "shooter": "Tiro",
    "arcade": "Fliperama", "strategy": "Estratégia", "real time strategy (rts)": "Estratégia", "turn-based strategy (tbs)": "Estratégia",
    "tactical": "Tática", "role-playing (rpg)": "RPG", "role-playing": "RPG", "sport": "Esportes", "sports": "Esportes", "fighting": "Luta",
    "platform": "Plataforma", "puzzle": "Quebra-cabeça", "simulator": "Simulação", "simulation": "Simulação", "indie": "Indie",
    "casual": "Casual", "family": "Família", "music": "Música", "point-and-click": "Apontar e clicar", "hack and slash/beat 'em up": "Pancadaria",
    "quiz/trivia": "Perguntas", "pinball": "Pinball", "visual novel": "Romance visual", "card & board game": "Cartas e tabuleiro",
    "moba": "MOBA", "horror": "Terror", "survival": "Sobrevivência", "open world": "Mundo aberto", "sandbox": "Mundo aberto",
    "fiction": "Ficção", "fiction, general": "Ficção", "general": "Geral", "juvenile fiction": "Infantojuvenil", "juvenile nonfiction": "Infantojuvenil",
    "young adult fiction": "Jovem adulto", "children's fiction": "Infantil", "biography & autobiography": "Biografia", "history": "História",
    "science": "Ciência", "computers": "Computação", "business & economics": "Negócios", "cooking": "Culinária", "religion": "Religião",
    "poetry": "Poesia", "drama": "Drama", "comics & graphic novels": "Quadrinhos", "self-help": "Autoajuda", "psychology": "Psicologia",
    "philosophy": "Filosofia", "art": "Arte", "education": "Educação", "health & fitness": "Saúde", "literary criticism": "Crítica literária",
    "political science": "Política", "social science": "Ciências sociais", "travel": "Viagem", "literary collections": "Coletâneas",
    "true crime": "Crime real", "humor": "Humor", "mystery": "Mistério", "detective and mystery stories": "Mistério", "romance": "Romance",
    "love stories": "Romance", "fantasy": "Fantasia", "science fiction": "Ficção científica", "thriller": "Suspense", "crime": "Crime",
    "war": "Guerra", "family & relationships": "Família", "nature": "Natureza", "sports & recreation": "Esportes", "law": "Direito",
    "medical": "Medicina", "mathematics": "Matemática", "technology & engineering": "Tecnologia", "games & activities": "Jogos",
    "body, mind & spirit": "Espiritualidade", "pets": "Animais", "house & home": "Casa", "crafts & hobbies": "Artesanato",
    "photography": "Fotografia", "architecture": "Arquitetura", "performing arts": "Artes cênicas", "reference": "Referência",
    "short stories": "Contos", "adventure stories": "Aventura", "literature": "Literatura", "sea stories": "Mar", "ocean": "Mar",
}
EXCLUDED_GENRES = {"accessible book", "protected daisy", "in library", "lending library", "large type books", "open library staff picks", "overdrive"}
# Os nomes das plataformas de jogo, um só para cada (PC e Windows, PS5 e PlayStation 5). Os dos streamings vêm da tabela (integrations/streaming_services.py)
PT_PLATFORMS = {
    "pc (microsoft windows)": "PC", "microsoft windows": "PC", "windows": "PC", "pc": "PC", "web browser": "Navegador",
    "playstation 5": "PlayStation 5", "ps5": "PlayStation 5", "playstation 4": "PlayStation 4", "ps4": "PlayStation 4",
    "playstation 3": "PlayStation 3", "ps3": "PlayStation 3", "playstation 2": "PlayStation 2", "ps2": "PlayStation 2",
    "playstation portable": "PSP", "playstation vita": "PS Vita", "xbox series x|s": "Xbox Series", "xbox series x": "Xbox Series",
    "xbox series s": "Xbox Series", "nintendo switch": "Switch", "nintendo switch 2": "Switch 2", "nintendo 3ds": "3DS",
    "nintendo ds": "DS", "macos": "Mac", "google stadia": "Stadia", "meta quest 2": "Meta Quest", "meta quest 3": "Meta Quest",
}
MAX_TITLES = 3000
MAX_NOTE_COUNT = 2000
# A Ordem dos cartões: os ids dos cartões (resumo, o k de cada gráfico e de cada alerta e, no Relatório, o itens_<tipo>)
CARD_RE = re.compile(r"^[a-z][a-z0-9_]{0,39}$")
MAX_CARDS = 60


def card_list(v):
    """Uma lista de cartões guardada: só os ids que valem, sem repetir, até MAX_CARDS."""
    out = []
    for x in v if isinstance(v, list) else []:
        if isinstance(x, str) and CARD_RE.match(x) and x not in out:
            out.append(x)
    return out[:MAX_CARDS]
ID_RE = re.compile(r"^t[0-9a-f]{8}$")
DATA_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
VIDEO_RE = re.compile(r"^[A-Za-z0-9_-]{6,20}$")  # O número de um vídeo do YouTube
PERSON_RE = re.compile(r"^person\.[a-z0-9_]{1,60}$")


class RuleError(ValueError):
    """Um pedido que não vale, com a frase que diz o que vale."""


def new_item_id(used_items=()):
    while True:
        i = "t" + secrets.token_hex(4)
        if i not in used_items:
            return i


def strip_accent(s):
    s = unicodedata.normalize("NFKD", str(s or "").lower())
    return " ".join("".join(c for c in s if not unicodedata.combining(c)).split())


def _txt(v, n):
    return " ".join(str(v or "").split())[:n]


def _int(v, minimum=0, maximum=10 ** 6, default_value=0):
    try:
        n = int(v)
    except (TypeError, ValueError):
        return default_value
    return max(minimum, min(maximum, n))


def _names(v, n=12):
    return [_txt(x, 60) for x in (v if isinstance(v, list) else []) if _txt(x, 60)][:n]


def genre_name(n):
    """O gênero em português (o que não está no dicionário fica como veio); "" para o que não é gênero (os da Open Library
    como «Accessible book»)."""
    k = " ".join(str(n or "").split())[:60]
    if k.lower() in EXCLUDED_GENRES or ":" in k:
        return ""
    return GENRES_PT.get(k.lower(), k)


def genres_pt(v, n=6):
    return list(dict.fromkeys(g for g in (genre_name(x) for x in (v if isinstance(v, list) else [])) if g))[:n]


def platform_name(n):
    k = " ".join(str(n or "").split())[:60]
    return PT_PLATFORMS.get(k.lower()) or ST.platform_name(k)


def pt_platforms(v, n=12):
    return list(dict.fromkeys(p for p in (platform_name(x) for x in (v if isinstance(v, list) else [])) if p))[:n]


def subscriptions_pt(v):
    """Os serviços por assinatura: o mesmo serviço com outro nome («Apple TV», «Claro video») fica com um só."""
    return list(dict.fromkeys(ST.service_name(n) for n in pt_platforms(v)))


def us_at_home(t, home):
    """Em quais dos streamings da casa dá para ver o título agora, sem alugar nem comprar. O livro e o jogo, em nenhum."""
    return [n for n in where_options(t) if n in home] if t["tipo"] in ("filme", "serie") else []


def age_txt(i):
    return "Livre" if i == "L" else f"{i} anos" if i else ""


def clean_time(v):
    """O tempo de um jogo, em minutos: {h: só a história, n: com extras, c: com tudo}. None: falta perguntar ao IGDB; {}: ele não diz."""
    return {k: n for k in ("h", "n", "c") if (n := _int(v.get(k), 0, 60000))} if isinstance(v, dict) else None


def play_time(t):
    """Os minutos até o fim de um jogo: só a história ou, sem ela, o que houver; 0 sem o tempo."""
    v = t.get("tempo") or {}
    return v.get("h") or v.get("n") or v.get("c") or 0


def hours_txt(m):
    return f"{m} min" if m < 60 else f"{round(m / 60)} hora{'s' if round(m / 60) > 1 else ''}"


def fits_age(t, until):
    """O título serve até essa idade? Sem a idade indicada (e no jogo e no livro, que não têm), não."""
    i = t.get("idade")
    return age_rating.is_age(i) and age_rating.order(i) <= age_rating.order(until)


def where_options(t):
    """Onde a casa pode jogar ou assistir: as plataformas do jogo; os serviços (assinatura e grátis) do filme e da série."""
    if t["tipo"] == "jogo":
        return list(t.get("plataformas") or [])
    o = t.get("onde") or {}
    return list(dict.fromkeys(list(o.get("assinatura") or []) + list(o.get("gratis") or []))) if t["tipo"] != "livro" else []


def where_to_watch(t):
    """Onde a casa joga ou assiste: a escolhida na ficha; sem ela, a única que há; senão, "" (nunca todas onde saiu)."""
    if t.get("plataforma"):
        return t["plataforma"]
    ops = where_options(t)
    return ops[0] if len(ops) == 1 else ""


def _ep(v):
    if not isinstance(v, dict):
        return None
    e = {"data": str(v.get("data") or "")[:10], "temp": _int(v.get("temp"), 0, 999), "ep": _int(v.get("ep"), 0, 9999), "nome": _txt(v.get("nome"), 120)}
    if _int(v.get("min"), 0, 600):  # Quanto dura, em minutos
        e["min"] = _int(v.get("min"), 0, 600)
    return e if e["temp"] >= 1 and e["ep"] >= 1 else None


def clean_title(t):
    """Um título como o app guarda (o que vem de um arquivo importado passa por aqui), ou None."""
    if not isinstance(t, dict) or not ID_RE.match(str(t.get("id") or "")) or t.get("tipo") not in KINDS:
        return None
    name = _txt(t.get("nome"), 160)
    if not name:
        return None
    o = {"id": t["id"], "tipo": t["tipo"], "tmdb": _int(t.get("tmdb"), 0, 10 ** 9) or None if t["tipo"] in ("filme", "serie") else None, "nome": name, "original": _txt(t.get("original"), 160),
         "ano": _int(t.get("ano"), 0, 3000) or None, "capa": str(t.get("capa") or "") if re.match(r"^t[0-9a-f]{8}\.(jpg|png)$", str(t.get("capa") or "")) else "",
         "capa_tmdb": str(t.get("capa_tmdb") or "")[:90], "sinopse": _txt(t.get("sinopse"), 1200), "generos": genres_pt(_names(t.get("generos"), 12)),
         "situacao": "visto" if t.get("situacao") == "visto" else "quero",
         "quem": [p for p in (t.get("quem") if isinstance(t.get("quem"), list) else []) if isinstance(p, str) and PERSON_RE.match(p)][:12],
         "categoria": str(t.get("categoria") or "") if CAT_RE.match(str(t.get("categoria") or "")) else "", "notas": str(t.get("notas") or "")[:MAX_NOTE_COUNT],
         "criado": str(t.get("criado") or "")[:25], "atualizado": str(t.get("atualizado") or "")[:25],
         "visto_em": str(t.get("visto_em") or "") if DATA_RE.match(str(t.get("visto_em") or "")) else None,
         "tmdb_em": str(t.get("tmdb_em") or "")[:25]}
    w = t.get("onde") if isinstance(t.get("onde"), dict) else {}
    o["onde"] = {k: (subscriptions_pt if k == "assinatura" else pt_platforms)(_names(w.get(k))) for k in ("assinatura", "gratis", "alugar", "comprar")}
    if o["tipo"] in ("filme", "serie"):  # None, falta perguntar ao TMDB; "", ele não diz a do Brasil
        o["idade"] = t.get("idade") if t.get("idade") == "" or age_rating.is_age(t.get("idade")) else None
    if o["tipo"] != "livro":  # O número do trailer no YouTube; None, falta perguntar; "", a fonte não tem
        o["trailer"] = t.get("trailer") if t.get("trailer") == "" or VIDEO_RE.match(str(t.get("trailer") or "")) else None
    if o["tipo"] in ("livro", "serie"):  # O dia em que a casa quer terminar
        o["terminar"] = str(t.get("terminar") or "") if o["situacao"] == "quero" and DATA_RE.match(str(t.get("terminar") or "")) and day_of(t["terminar"]) else ""
    o["plataforma"] = platform_name(_txt(t.get("plataforma"), 60)) if o["tipo"] != "livro" else ""  # Onde a casa joga ou assiste
    if o["tipo"] in ("filme", "serie") and ST.service_name(o["plataforma"]) in o["onde"]["assinatura"]:
        o["plataforma"] = ST.service_name(o["plataforma"])
    o["onde"]["link"] = str(w.get("link") or "")[:300] if str(w.get("link") or "").startswith("https://") else ""
    if o["tipo"] == "livro":  # Da Open Library: a obra (ol), a capa, os autores, as páginas e o ISBN
        o["ol"] = _int(t.get("ol"), 0, 10 ** 12) or None
        o["gb"] = str(t.get("gb") or "") if GB_RE.match(str(t.get("gb") or "")) else ""  # Ou do Google Books (ou só o ISBN)
        o["capa_ol"] = str(t.get("capa_ol") or "") if BOOK_COVER_RE.match(str(t.get("capa_ol") or "")) else ""
        o["editora"] = _txt(t.get("editora"), 80)
        o["pagina"] = _int(t.get("pagina"), 0, 20000) if o["situacao"] == "quero" else 0  # Lendo, na página tal
        pm = t.get("paginas_mes") if isinstance(t.get("paginas_mes"), dict) else {}
        o["paginas_mes"] = dict(sorted((k, _int(v, 0, 10 ** 6)) for k, v in pm.items() if MONTH_RE.match(str(k)) and _int(v, 0, 10 ** 6))[-36:])
        o["ol_em"] = str(t.get("ol_em") or "")[:25]
        o["autores"] = _names(t.get("autores"), 4)
        o["paginas"] = _int(t.get("paginas"), 0, 20000) or None
        if t.get("paginas_casa") is True and o["paginas"]:  # O total que a casa pôs (a edição dela)
            o["paginas_casa"] = True
        o["isbn"] = str(t.get("isbn") or "") if re.match(r"^[0-9Xx]{10,13}$", str(t.get("isbn") or "")) else ""
        o["link"] = str(t.get("link") or "")[:300] if str(t.get("link") or "").startswith("https://") else ""
        del o["onde"], o["capa_tmdb"], o["tmdb_em"], o["plataforma"]
    elif o["tipo"] == "jogo":
        o["igdb"] = _int(t.get("igdb"), 0, 10 ** 9) or None
        o["capa_igdb"] = str(t.get("capa_igdb") or "") if IGDB_COVER_RE.match(str(t.get("capa_igdb") or "")) else ""
        o["igdb_em"] = str(t.get("igdb_em") or "")[:25]
        o["data"] = str(t.get("data") or "") if DATA_RE.match(str(t.get("data") or "")) else ""
        o["plataformas"] = pt_platforms(_names(t.get("plataformas")))
        o["tempo"] = clean_time(t.get("tempo"))
        o["link"] = str(t.get("link") or "")[:300] if str(t.get("link") or "").startswith("https://") else ""
        c = t.get("colecao") if isinstance(t.get("colecao"), dict) else {}
        o["colecao"] = {"id": _int(c.get("id"), 1, 10 ** 9), "nome": _txt(c.get("nome"), 160), "capa": str(c.get("capa") or "")[:40]} if _int(c.get("id"), 0, 10 ** 9) else None
        o["jogando"] = t.get("jogando") is True and o["situacao"] == "quero"  # Jogando (um jogo em Quero jogar)
        o["acompanhando"] = t.get("acompanhando") is True and o["situacao"] == "quero" and not o["jogando"]  # Zerado, aguardando atualizações/expansões
        del o["onde"], o["capa_tmdb"], o["tmdb_em"]
    elif o["tipo"] == "filme":
        o["duracao"] = _int(t.get("duracao"), 0, 2000) or None
        o["data"] = str(t.get("data") or "") if DATA_RE.match(str(t.get("data") or "")) else ""
        c = t.get("colecao") if isinstance(t.get("colecao"), dict) else {}
        o["colecao"] = {"id": _int(c.get("id"), 1, 10 ** 9), "nome": _txt(c.get("nome"), 160), "capa": str(c.get("capa") or "")[:90]} if _int(c.get("id"), 0, 10 ** 9) else None
    else:
        temps = []
        for s in t.get("temporadas") if isinstance(t.get("temporadas"), list) else []:
            if isinstance(s, dict) and _int(s.get("n"), 0, 999) >= 1 and _int(s.get("episodios"), 0, 9999) >= 1:
                temps.append({"n": _int(s.get("n"), 1, 999), "episodios": _int(s.get("episodios"), 1, 9999)})
        o["temporadas"] = sorted({s["n"]: s for s in temps}.values(), key=lambda s: s["n"])[:60]
        o["temp"], o["ep"] = _int(t.get("temp"), 0, 999), _int(t.get("ep"), 0, 9999)
        if not o["temp"] or not o["ep"]:
            o["temp"] = o["ep"] = 0
        if isinstance(t.get("cada"), dict):  # O Cada um no seu (só com ele ligado): {pessoa: {temp, ep}}
            o["cada"] = {p: _stop_point(e) for p, e in list(t["cada"].items())[:24] if isinstance(p, str) and PERSON_RE.match(p)}
        o["proximo"], o["ultimo"] = _ep(t.get("proximo")), _ep(t.get("ultimo"))
        o["fim"] = t.get("fim") is True
    return o


def _stop_point(e):
    """{temp, ep} de uma pessoa; faltando um dos dois, nenhum episódio."""
    e = e if isinstance(e, dict) else {}
    temp, ep = _int(e.get("temp"), 0, 999), _int(e.get("ep"), 0, 9999)
    return {"temp": temp, "ep": ep} if temp and ep else {"temp": 0, "ep": 0}


def _merge_categories(categories, title_list):
    """Uma lista só: as de todos os tipos, na ordem, e as de mesmo nome viram uma (os títulos vão para a que ficou)."""
    merged_list, per_name, swap = [], {}, {}
    for k in KINDS:
        for c in categories.get(k) or []:
            if any(x["id"] == c["id"] for x in merged_list):
                continue
            identical = per_name.get(strip_accent(c["nome"]))
            if identical:
                swap[c["id"]] = identical["id"]
            else:
                merged_list.append(c)
                per_name[strip_accent(c["nome"])] = c
    merged_list = merged_list[:MAX_CATEGORIES]
    for t in title_list:
        if t.get("categoria") in swap:
            t["categoria"] = swap[t["categoria"]]
    for k in KINDS:
        categories[k] = [dict(c) for c in merged_list]


def unique_categories(d, turns_on):
    """Liga (junta as de
    todos os tipos numa lista só) ou desliga (cada tipo fica com a sua cópia, com ids novos, e os títulos seguem a deles)."""
    turns_on = turns_on is True
    if d["ajustes"].get("cat_unicas") is turns_on:
        return
    d["ajustes"]["cat_unicas"] = turns_on
    if turns_on:
        _merge_categories(d["categorias"], d["titulos"])
        return
    used_items = {c["id"] for k in d["categorias"] for c in d["categorias"][k]}
    for k in list(KINDS)[1:]:  # o primeiro tipo fica com os ids; os outros ganham os deles
        swap = {}
        for c in d["categorias"][k]:
            new_item = next(i for i in ("c" + secrets.token_hex(3) for _ in range(99)) if i not in used_items)
            used_items.add(new_item)
            swap[c["id"]], c["id"] = new_item, new_item
        for t in d["titulos"]:
            if t["tipo"] == k and t.get("categoria") in swap:
                t["categoria"] = swap[t["categoria"]]


def _mirror_categories(d, kind):
    """Com as Categorias únicas, o que mudou na lista de um tipo vale em todos."""
    if d["ajustes"].get("cat_unicas") is True:
        for k in KINDS:
            if k != kind:
                d["categorias"][k] = [dict(c) for c in d["categorias"][kind]]


def clear_data(d):
    """O arquivo inteiro como o app guarda: o que não vale sai (um título repetido pelo id também)."""
    d = d if isinstance(d, dict) else {}
    seen_items, title_list = set(), []
    for t in d.get("titulos") if isinstance(d.get("titulos"), list) else []:
        o = clean_title(t)
        if o and o["id"] not in seen_items:
            seen_items.add(o["id"])
            title_list.append(o)
    aj = d.get("ajustes") if isinstance(d.get("ajustes"), dict) else {}
    cats = d.get("categorias") if isinstance(d.get("categorias"), dict) else {}
    categories = {}
    for k in KINDS:
        seen_items, item_list = set(), []
        for c in cats.get(k) if isinstance(cats.get(k), list) else []:
            if isinstance(c, dict) and CAT_RE.match(str(c.get("id") or "")) and _txt(c.get("nome"), 40) and c["id"] not in seen_items:
                seen_items.add(c["id"])
                item_list.append({"id": c["id"], "nome": _txt(c.get("nome"), 40), "cor": c.get("cor") if c.get("cor") in COLORS else free_color(item_list)})
        categories[k] = item_list[:MAX_CATEGORIES]
    # Com as Categorias únicas, uma lista só vale para todos os tipos (a mesma em cada um)
    unique_ones = aj.get("cat_unicas") is True
    if unique_ones:
        _merge_categories(categories, title_list)
    valid = {c["id"] for k in categories for c in categories[k]}
    for t in title_list:
        if t["categoria"] not in valid or t["categoria"] not in {c["id"] for c in categories[t["tipo"]]}:
            t["categoria"] = ""
    kinds = aj.get("tipos") if isinstance(aj.get("tipos"), dict) else {}
    kinds = {k: kinds.get(k) is True if k in NEW_KINDS else kinds.get(k) is not False for k in KINDS}
    if not any(kinds.values()):
        kinds = {k: k not in NEW_KINDS for k in KINDS}
    settings = {"cor": aj.get("cor") if isinstance(aj.get("cor"), str) and re.match(r"^[a-z]{2,12}$", aj["cor"]) else "lilas",
               "cor_dia": aj.get("cor_dia") is not False, "quem": aj.get("quem") is not False, "correria": aj.get("correria") is True,
               "tipos": kinds, "cat_unicas": unique_ones,
               # A IA (Configurações › Integrações › IA): ligada de início; a de cada uso, uma tarefa de IA do Home Assistant ("": a padrão de lá; a
               # de fotos e a de pesquisar vazias são a de conversar)
               "ia": aj.get("ia") is not False,
               **{k: aj[k] if isinstance(aj.get(k), str) and IA_CENTRAL_RE.match(aj[k]) else "" for k in ("ia_conversa", "ia_fotos")},
               # O Claude e o Gemini do CorrerIA para conversar e ler fotos; para pesquisar, não (não buscam na web)
               "ia_pesquisa": aj["ia_pesquisa"] if isinstance(aj.get("ia_pesquisa"), str) and IA_CENTRAL_RE.match(aj["ia_pesquisa"]) else "",
               # A Fala para texto (Integrações › Falar; "": o automático) e os sensores no Home Assistant (desligados de início)
               "fala": aj["fala"] if isinstance(aj.get("fala"), str) and STT_RE.match(aj["fala"]) else "",
               "sensores": aj.get("sensores") is True,
               # Opções › Guardar o que foi concluído (ligado de início; a casa que já usava fica como estava)
               "historico": aj.get("historico") is not False,
               # Opções › Novidades dos jogos (desligadas de início): o Conferir a cada (dias; 0, só pedindo), o Horário, o Avisar no celular, Quem
               # recebe (ninguém de início) e o Só as grandes
               "novidades": aj.get("novidades") is True,
               "nov_cada": aj["nov_cada"] if each_valid(aj.get("nov_cada")) else 7,
               "nov_hora": aj["nov_hora"] if isinstance(aj.get("nov_hora"), str) and NEWS_HOUR_RE.match(aj["nov_hora"]) else "10:00",
               "nov_aviso": aj.get("nov_aviso") is True,
               "nov_para": valid_people(aj.get("nov_para")),
               "nov_grandes": aj.get("nov_grandes") is not False,
               # As bibliotecas das lojas (uma chave por loja), o Menor preço (o Conferir a cada, o Horário, o Avisar no celular e Quem recebe) e o
               # Grátis na Epic (com o aviso), tudo desligado de início
               **{"loja_" + k: aj.get("loja_" + k) is True for k in STORES},
               "precos": aj.get("precos") is True,
               "pre_cada": aj["pre_cada"] if each_valid(aj.get("pre_cada")) else 1,
               "pre_hora": aj["pre_hora"] if isinstance(aj.get("pre_hora"), str) and NEWS_HOUR_RE.match(aj["pre_hora"]) else "10:00",
               "pre_aviso": aj.get("pre_aviso") is True,
               "pre_para": valid_people(aj.get("pre_para")),
               "gratis": aj.get("gratis") is True,
               "gra_aviso": aj.get("gra_aviso") is True,
               "gra_para": valid_people(aj.get("gra_para")), **gamerpower.settings_of(aj),
               # A Ordem dos cartões dos Gráficos (a ordem e os escondidos, para a casa toda; vazias, a de sempre)
               "graficos_ordem": card_list(aj.get("graficos_ordem")), "graficos_ocultos": card_list(aj.get("graficos_ocultos")),
               "agora_ordem": card_list(aj.get("agora_ordem")), "agora_ocultos": card_list(aj.get("agora_ocultos")),
               "relatorio_ordem": card_list(aj.get("relatorio_ordem")), "relatorio_ocultos": card_list(aj.get("relatorio_ocultos")),
               # Dados › Criar backup sozinho (um por semana), ligado de início
               "backup_auto": aj.get("backup_auto") is not False,
               # O aviso do que sai (o Horário e Quem recebe), desligado de início
               "sai_aviso": aj.get("sai_aviso") is True,
               "sai_hora": aj["sai_hora"] if isinstance(aj.get("sai_hora"), str) and NEWS_HOUR_RE.match(aj["sai_hora"]) else "10:00",
               "sai_para": valid_people(aj.get("sai_para")),
               # Os Streamings da casa: o que a pessoa marcou ou desmarcou, a última leitura do GerencIA e o aviso de um título do Quero ver que
               # entra num deles (o Horário e Quem recebe), desligado de início
               "servicos": ST.clear_decisions(aj.get("servicos")), "servicos_gerencia": ST.clean_names(aj.get("servicos_gerencia")),
               "ser_aviso": aj.get("ser_aviso") is True, "ser_saida": aj.get("ser_saida") is True,  # E o do que vai sair
               "ser_hora": aj["ser_hora"] if isinstance(aj.get("ser_hora"), str) and NEWS_HOUR_RE.match(aj["ser_hora"]) else "10:00",
               "ser_para": valid_people(aj.get("ser_para")),
               # A continuação de uma saga, desligada de início, e as que a casa parou de acompanhar
               "sagas": aj.get("sagas") is True, "sagas_fora": clear_excluded_sagas(aj.get("sagas_fora"))}
    return {"versao": 1, "rev": _int(d.get("rev"), 0, 10 ** 12), "titulos": title_list[:MAX_TITLES], "categorias": categories, "ajustes": settings}


def ep_txt(temp, ep):
    return f"T{temp} E{ep}"


def eps_between(seasons, a, b):
    """Quantos episódios de a (temp, ep) até b, pelo tamanho das temporadas (sem ele, os da temporada de b); 0 se b
    não vem depois de a."""
    if tuple(b) <= tuple(a):
        return 0
    if a[0] == b[0]:
        return b[1] - a[1]
    size = {s.get("n"): s.get("episodios") or 0 for s in seasons or [] if isinstance(s, dict)}
    rest = max(0, size.get(a[0], a[1]) - a[1]) if a[0] else 0
    return rest + sum(size.get(k, 0) for k in range(max(a[0] + 1, 1), b[0])) + b[1]


def find(d, ref):
    """Um título pelo id ou pelo nome (sem acento nem maiúsculas: o igual, senão o único que contém o texto)."""
    ref = str(ref or "").strip()
    if not ref:
        raise RuleError("Diga qual título (o id ou o nome).")
    for t in d["titulos"]:
        if t["id"] == ref:
            return t
    target = strip_accent(ref)
    equal = [t for t in d["titulos"] if target in (strip_accent(t["nome"]), strip_accent(t["original"]))]
    if len(equal) == 1:
        return equal[0]
    similars = equal or [t for t in d["titulos"] if target in strip_accent(t["nome"]) or target in strip_accent(t["original"])]
    if len(similars) == 1:
        return similars[0]
    if not similars:
        raise RuleError(f"Nenhum título com «{ref}» na lista da casa.")
    raise RuleError("Mais de um título com «" + ref + "»: " + "; ".join(f"{t['nome']}" + (f" ({t['ano']})" if t["ano"] else "") + f" [{t['id']}]" for t in similars[:8]) + ". Use o id.")


def clear_excluded_sagas(v):
    """As sagas que a casa parou de acompanhar: [{"tipo", "id", "nome"}]."""
    out = {}
    for x in v if isinstance(v, list) else []:
        if isinstance(x, dict) and x.get("tipo") in ("filme", "jogo") and _int(x.get("id"), 0, 10 ** 9):
            out[(x["tipo"], int(x["id"]))] = {"tipo": x["tipo"], "id": int(x["id"]), "nome": _txt(x.get("nome"), 160)}
    return list(out.values())[-200:]


def source(kind):
    """De onde vem o título: o número do IGDB num jogo, o do TMDB num filme ou numa série."""
    return SOURCES.get(kind, "tmdb")


def ref(r):
    """O número da fonte de um título ou de um resultado: o do TMDB, o do IGDB ou, num livro, o da Open Library (um
    número), «gb:<id>» (Google Books) ou «isbn:<ISBN-13>» (o que a BrasilAPI achou pelo ISBN)."""
    if r.get("tipo") != "livro":
        return r.get(source(r.get("tipo")))
    if r.get("ol"):
        return r["ol"]
    if r.get("gb"):
        return "gb:" + str(r["gb"])
    return "isbn:" + str(r["isbn"]) if r.get("isbn") else None


def ref_book(n):
    """Um número de livro que vale (o da Open Library, gb:<id> ou isbn:<ISBN-13>), ou None."""
    if isinstance(n, int) and not isinstance(n, bool):
        return n if n > 0 else None
    k, _, v = str(n or "").partition(":")
    return n if (k == "gb" and GB_RE.match(v)) or (k == "isbn" and re.match(r"^97[89]\d{10}$", v)) else None


def same_book(t, r):
    """O mesmo livro, pelo número de qualquer fonte ou pelo ISBN (o que veio da Open Library e depois pelo código
    de barras é um só)."""
    return any(r.get(k) and t.get(k) == r[k] for k in ("ol", "gb", "isbn"))


def of_source(d, kind, n):
    """O título da lista com este número do TMDB (filme ou série), do IGDB (jogo) ou da fonte do livro (o ref)."""
    if kind == "livro" and n:
        k, _, v = str(n).partition(":")
        r = {"ol": n} if isinstance(n, int) else {k: v}
        return next((t for t in d["titulos"] if t["tipo"] == "livro" and same_book(t, r)), None)
    k = source(kind)
    return next((t for t in d["titulos"] if t["tipo"] == kind and t.get(k) == n), None) if n else None


def already_in_list(d, r):
    """O título da lista que é este resultado da busca (ou estes detalhes), ou None."""
    return find_book(d, r) if r.get("tipo") == "livro" else of_source(d, r.get("tipo"), r.get(source(r.get("tipo"))))


def find_book(d, r):
    """O livro da lista que é o mesmo deste resultado (por qualquer número ou pelo ISBN), ou None."""
    return next((t for t in d["titulos"] if t["tipo"] == "livro" and same_book(t, r)), None)


from_tmdb = of_source


def status_name(kind, s):
    return (GAME_STATUS if kind == "jogo" else BOOK_STATUS if kind == "livro" else STATUSES)[s]


def situation_name(t):
    """A situação de agora com o nome da tela (Vendo, Jogando, Acompanhando, Lendo; senão, a do status_name)."""
    return "Vendo" if in_progress(t) else "Lendo" if is_reading(t) else "Jogando" if playing(t) else "Acompanhando" if followed(t) else status_name(t["tipo"], t["situacao"])


def watched_date(v, today):
    """A data em que viu, jogou ou leu: um dia que existe, até hoje."""
    try:
        ok = isinstance(v, str) and DATA_RE.match(v) and date.fromisoformat(v)
    except ValueError:
        ok = None
    if not ok:
        raise RuleError("A data vai no formato AAAA-MM-DD.")
    if v > today:
        raise RuleError("A data vai até hoje.")
    return v


def apply_details(t, det, now):
    """O que vem do TMDB ou do IGDB por cima do título (o que é da casa, como a situação, quem, a categoria e o
    episódio, fica)."""
    own_items = {"jogo": ("plataformas", "data", "link"), "livro": ("autores", "paginas", "isbn", "link", "editora"), "filme": ("onde", "data")}.get(t["tipo"], ("onde",))
    for k in ("nome", "original", "ano", "sinopse", "generos", *own_items):
        if k == "paginas" and t.get("paginas_casa"):
            continue
        if det.get(k) not in (None, "") or k in ("generos", "onde", "plataformas", "autores", "data"):  # A data que a fonte tirou (adiado) sai daqui
            t[k] = det.get(k) if det.get(k) is not None else t.get(k)
    t["generos"] = genres_pt(t.get("generos"))  # Em português, sem repetir
    if t["tipo"] == "jogo":
        t["plataformas"] = pt_platforms(t.get("plataformas"))
    elif t["tipo"] != "livro" and isinstance(t.get("onde"), dict):
        t["onde"] = dict(t["onde"], **{k: (subscriptions_pt if k == "assinatura" else pt_platforms)(t["onde"].get(k)) for k in ("assinatura", "gratis", "alugar", "comprar")})
    if t["tipo"] != "livro":
        t["trailer"] = det["trailer"] if isinstance(det.get("trailer"), str) else t.get("trailer")
    if t["tipo"] == "livro":
        t["capa_ol"] = det.get("capa") or t.get("capa_ol", "")
        t["ol_em"] = now
        for k in ("ol", "gb"):  # O livro que veio pelo ISBN ganha o número da fonte que o achou
            t[k] = t.get(k) or det.get(k) or t.get(k)
        return t
    if t["tipo"] == "jogo":
        t["capa_igdb"] = det.get("capa") or t.get("capa_igdb", "")
        t["colecao"] = det.get("colecao") if "colecao" in det else t.get("colecao")
        t["tempo"] = clean_time(det["tempo"]) if "tempo" in det else t.get("tempo")
        t["igdb_em"] = now
        return t
    t["capa_tmdb"] = det.get("capa") or t.get("capa_tmdb", "")
    t["idade"] = det["idade"] if det.get("idade") == "" or age_rating.is_age(det.get("idade")) else t.get("idade")
    if t["tipo"] == "filme":
        t["duracao"] = det.get("duracao") or t.get("duracao")
        t["colecao"] = det.get("colecao") if "colecao" in det else t.get("colecao")
    else:
        t["temporadas"] = det.get("temporadas") or t.get("temporadas") or []
        t["proximo"], t["ultimo"], t["fim"] = det.get("proximo"), det.get("ultimo"), det.get("fim") is True
    t["tmdb_em"] = now
    return t


def create(d, det, situation="quero", who=(), now=None):
    """Um título novo com os detalhes do TMDB ou do IGDB. Já na lista (o mesmo número e o mesmo tipo): devolve o que já
    existe e False."""
    now = now or datetime.now().isoformat(timespec="seconds")
    if det.get("tipo") not in KINDS:
        raise RuleError("O tipo precisa ser filme, serie, jogo ou livro.")
    already = find_book(d, det) if det["tipo"] == "livro" else of_source(d, det["tipo"], det.get(source(det["tipo"])))
    if already:
        return already, False
    if len(d["titulos"]) >= MAX_TITLES:
        raise RuleError(f"A lista chegou a {MAX_TITLES} títulos.")
    if situation not in STATUSES:
        raise RuleError("A situação vale quero ou visto.")
    t = {"id": new_item_id({x["id"] for x in d["titulos"]}), "tipo": det["tipo"], "tmdb": det.get("tmdb") if det["tipo"] in ("filme", "serie") else None, "nome": det.get("nome") or "Sem nome",
         "original": det.get("original") or "", "ano": det.get("ano"), "capa": "", "capa_tmdb": "", "sinopse": "", "generos": [],
         "situacao": "quero", "quem": [], "categoria": "", "notas": "", "criado": now, "atualizado": now, "visto_em": None, "tmdb_em": "",
         "onde": {"assinatura": [], "gratis": [], "alugar": [], "comprar": [], "link": ""}, "plataforma": ""}
    if t["tipo"] == "livro":
        t.update(ol=det.get("ol"), gb=det.get("gb") or "", capa_ol="", ol_em="", autores=[], paginas=None, isbn="", link="", editora="", pagina=0, paginas_mes={}, terminar="")
        del t["onde"], t["capa_tmdb"], t["tmdb_em"], t["plataforma"]
    elif t["tipo"] == "jogo":
        t.update(igdb=det.get("igdb"), capa_igdb="", igdb_em="", data="", plataformas=[], link="", colecao=None, jogando=False)
        del t["onde"], t["capa_tmdb"], t["tmdb_em"]
    elif t["tipo"] == "filme":
        t.update(duracao=None, colecao=None, data="")
    else:
        t.update(temporadas=[], temp=0, ep=0, proximo=None, ultimo=None, fim=False, terminar="")
    apply_details(t, det, now)
    do_change(t, {"situacao": situation, "quem": list(who)}, None, now)
    d["titulos"].insert(0, t)
    return t, True


def write_out(d, c, who, now):
    """O título escrito pela casa, sem TMDB, IGDB nem fonte de livros. Com o id, muda um que a casa escreveu. Devolve (título, é novo)."""
    t = next((x for x in d["titulos"] if x["id"] == c.get("id")), None) if c.get("id") else None
    if c.get("id") and not t:
        raise RuleError("Esse título não está mais na lista.")
    if t and ref(t):
        raise RuleError("Os dados desse título vêm de uma busca.")
    kind = t["tipo"] if t else c.get("tipo")
    if not t:
        if not isinstance(kind, str) or kind not in KINDS:
            raise RuleError("Escolha o tipo.")
        check_kind(d, kind)
    item_list = lambda k, n: _names([x.strip() for x in str(c.get(k) or "").split(",")], n)  # noqa: E731
    name, year = _txt(c.get("nome"), 160), _int(c.get("ano"), 0, 3000) or None
    if not name:
        raise RuleError("Escreva o nome.")
    if any(x is not t and x["tipo"] == kind and strip_accent(x["nome"]) == strip_accent(name) and (x.get("ano") or None) == year for x in visible(d)):
        raise RuleError(f"{name} já está na lista.")
    new_item = not t
    if new_item:
        t, _ = create(d, {"tipo": kind, "nome": name}, "quero", who, now)
    t.update(nome=name, ano=year, sinopse=_txt(c.get("sinopse"), 1200), generos=genres_pt(item_list("generos", 12)), atualizado=now)
    if kind == "livro":
        t.update(autores=item_list("autores", 4), paginas=_int(c.get("paginas"), 0, 20000) or None)
    elif kind == "jogo":
        t["plataformas"] = pt_platforms(item_list("plataformas", 12))
    elif kind == "filme":
        t["duracao"] = _int(c.get("duracao"), 0, 2000) or None
    else:
        n, eps = _int(c.get("temporadas"), 0, 60), _int(c.get("episodios"), 0, 9999)
        t["temporadas"] = [{"n": i, "episodios": eps} for i in range(1, n + 1)] if n and eps else []
        if t["temp"] > n or t["ep"] > eps:  # menos temporadas ou episódios do que a casa já viu: a casa marca de novo
            t["temp"] = t["ep"] = 0
        for e in (t.get("cada") or {}).values():
            if e["temp"] > n or e["ep"] > eps:
                e.update(temp=0, ep=0)
        _merge_each(t)
    return t, new_item


def episodes_up_to(t, temp, ep):
    """Quantos episódios há do começo até temp/ep (inclusive), pelas temporadas que o TMDB conhece."""
    n = 0
    for s in t.get("temporadas") or []:
        if s["n"] < temp:
            n += s["episodios"]
        elif s["n"] == temp:
            n += min(ep, s["episodios"])
    return n


def each_one(t, d=None):
    """As pessoas de Quem de uma série com o «Cada um no seu» ligado, cada uma com o seu episódio em t["cada"];
    sem ele, com uma pessoa só ou (com d) sem o Marcar quem vê, []. temp e ep do título são os de quem está mais à frente."""
    turns_on = t["tipo"] == "serie" and t.get("cada") is not None and len(t["quem"]) > 1
    return list(t["quem"]) if turns_on and (d is None or (d.get("ajustes") or {}).get("quem")) else []


def where_stopped(t, person=None):
    """(temp, ep): o da pessoa, com o «Cada um no seu»; sem ele, ou fora de Quem, o da casa."""
    e = (t["cada"].get(person) or _stop_point(None)) if person in each_one(t) else t
    return e.get("temp", 0), e.get("ep", 0)


def sight(t, person=None):
    """O título como a pessoa o vê: com o episódio em que ela parou."""
    temp, ep = where_stopped(t, person)
    return dict(t, temp=temp, ep=ep)


def _merge_each(t):
    if t.get("cada") is not None and t["quem"]:
        t["temp"], t["ep"] = max((e["temp"], e["ep"]) for e in (t["cada"].get(p) or _stop_point(None) for p in t["quem"]))


def _all_in(t, temp, ep):
    """O episódio da casa: com o «Cada um no seu», o de cada pessoa de Quem também."""
    t["temp"], t["ep"] = temp, ep
    if t.get("cada") is not None:
        t["cada"].update({p: {"temp": temp, "ep": ep} for p in t["quem"]})


def still_missing(t):
    """Quantos episódios já saíram e ainda não foram vistos (None num filme ou sem o último episódio)."""
    if t["tipo"] != "serie" or not t.get("ultimo"):
        return None
    u = t["ultimo"]
    return max(0, episodes_up_to(t, u["temp"], u["ep"]) - (episodes_up_to(t, t["temp"], t["ep"]) if t["temp"] else 0))


def following(t):
    """O episódio depois do último visto: (temp, ep), ou None se não há."""
    temps = t.get("temporadas") or []
    if not temps:
        return None
    if not t["temp"]:
        return (temps[0]["n"], 1)
    for i, s in enumerate(temps):
        if s["n"] == t["temp"]:
            if t["ep"] < s["episodios"]:
                return (s["n"], t["ep"] + 1)
            return (temps[i + 1]["n"], 1) if i + 1 < len(temps) else None
    after = [s for s in temps if s["n"] > t["temp"]]
    return (after[0]["n"], 1) if after else None


def episode_of(t, today):
    """O episódio que vai sair, também o de hoje: no dia, o TMDB já pode contar o de hoje como o último que saiu."""
    u = t.get("ultimo")
    return u if u and u.get("data") == today else t.get("proximo")


def leaves_on(t, today):
    """O dia (de hoje em diante) em que sai algo do título, ou "": o episódio da série; a estreia do filme
    e o lançamento do jogo que a casa quer. A mesma conta do Agora, do sensor, das ferramentas e do aviso."""
    if t["tipo"] == "serie":
        data = (episode_of(t, today) or {}).get("data")
    else:
        data = t.get("data") if t["tipo"] in ("filme", "jogo") and t["situacao"] == "quero" else ""
    return data if data and data >= today else ""


def they_leave(d, today, until=None, kinds=("serie", "filme", "jogo")):
    """O que sai da lista da casa, de hoje até um dia (sem ele, só hoje): [(o dia, o título)], na ordem."""
    return sorted(((x, t) for t in visible(d) if t["tipo"] in kinds for x in [leaves_on(t, today)] if x and x <= (until or today)),
                  key=lambda p: (p[0], kinds.index(p[1]["tipo"]), strip_accent(p[1]["nome"])))


def fits(t, minutes_count):
    """O filme inteiro, ou um episódio da série, cabe nesse tempo? Sem saber quanto dura, o filme não entra
    e o episódio conta como 1 hora. Sem o tempo (0), tudo cabe."""
    if not minutes_count:
        return True
    lasts = (t.get("duracao") or 0) if t["tipo"] == "filme" else (t.get("ultimo") or {}).get("min") or (t.get("proximo") or {}).get("min") or 60
    return 0 < lasts <= minutes_count


def is_released(t, temp, ep, today=None):
    """O episódio já saiu? Pelo último que saiu; sem essa informação, vale. O próximo com a data de hoje (ou anterior) também já saiu: o
    TMDB só é lido de novo em até 20 horas."""
    u, p = t.get("ultimo"), t.get("proximo")
    if p and today and str(p.get("data") or "9")[:10] <= today and (temp, ep) <= (p["temp"], p["ep"]):
        return True
    return not u or (temp, ep) <= (u["temp"], u["ep"])


def do_change(t, fields, people_list, now=None, categories=None):
    """Muda a situação, quem, a categoria, o episódio e as notas. pessoas: os ids que valem (None: não confere);
    categorias: as do tipo do título (None: não confere)."""
    now = now or datetime.now().isoformat(timespec="seconds")
    today = now[:10]
    if not isinstance(fields, dict):
        raise RuleError("Mande os campos num objeto.")
    # A ficha manda só quem entrou ou saiu (quem_poe, quem_tira): duas pessoas marcando ao mesmo tempo não se apagam
    if "quem_poe" in fields or "quem_tira" in fields:
        put, strip = (fields.get(k) if isinstance(fields.get(k), list) else [] for k in ("quem_poe", "quem_tira"))
        fields = dict(fields, quem=[p for p in t["quem"] if p not in strip] + [p for p in put if p not in t["quem"]])
    if "quem" in fields:
        q = fields["quem"] if isinstance(fields["quem"], list) else []
        if any(not isinstance(p, str) or not PERSON_RE.match(p) for p in q):
            raise RuleError("Quem: os ids das pessoas (person.…).")
        if people_list is not None:
            outside = [p for p in q if p not in people_list]
            if outside:
                raise RuleError("Pessoa que não está na casa: " + ", ".join(outside) + ".")
        t["quem"] = list(dict.fromkeys(q))[:12]
        if t.get("cada") is not None and t["quem"]:  # Quem sai e volta segue de onde parou
            if any(p in t["cada"] for p in t["quem"]):
                _merge_each(t)
            else:
                _all_in(t, t["temp"], t["ep"])
    if "cada" in fields:  # O Cada um no seu: todos começam onde a casa parou
        if t["tipo"] != "serie":
            raise RuleError("O Cada um no seu é só numa série.")
        if not fields["cada"]:
            t.pop("cada", None)
        elif len(t["quem"]) < 2:
            raise RuleError("Marque em Quem pelo menos duas pessoas.")
        elif t.get("cada") is None:
            t["cada"] = {}
            _all_in(t, t["temp"], t["ep"])
    if "categoria" in fields:
        c = fields["categoria"] or ""
        if c and (not isinstance(c, str) or (categories is not None and c not in {x["id"] for x in categories})):
            raise RuleError("Categoria desconhecida" + (": valem " + ", ".join(x["nome"] for x in categories) if categories else "") + ".")
        t["categoria"] = c
    if "notas" in fields:
        note, was = str(fields["notas"] or ""), fields.get("notas_antes")
        if isinstance(was, str) and was != t["notas"] and note != t["notas"] and t["notas"].strip():
            # Outra pessoa escreveu no meio: ficam os dois textos (o dela em cima), nunca só o último
            note = t["notas"] if note.strip() in t["notas"] else t["notas"].rstrip() + "\n\n" + note.strip()
        if len(note) > MAX_NOTE_COUNT:  # o que passa do limite é recusado, para não sumir calado
            raise RuleError(f"As notas vão até {MAX_NOTE_COUNT} letras, e o texto tem {len(note)}. Encurte um pouco.")
        t["notas"] = note
    if "plataforma" in fields:  # Onde a casa joga ou assiste (uma das do título; vazio tira)
        p = platform_name(fields["plataforma"]) if isinstance(fields["plataforma"], str) else None
        ops = where_options(t)
        if t["tipo"] == "livro" or p is None or (p and p not in ops):
            raise RuleError(("Escolha uma destas: " + ", ".join(ops) if ops else "Esse título não tem onde escolher") + ".")
        t["plataforma"] = p
    if "temp" in fields or "ep" in fields:
        if t["tipo"] != "serie":
            raise RuleError("Episódio só numa série.")
        src = fields.get("pessoa") or None  # De quem é o episódio, com o Cada um no seu
        if src and src not in each_one(t):
            raise RuleError("Essa pessoa não está em Quem, com o Cada um no seu ligado.")
        was = where_stopped(t, src)
        temp, ep = fields.get("temp", was[0]), fields.get("ep", was[1])
        if not isinstance(temp, int) or not isinstance(ep, int) or isinstance(temp, bool) or isinstance(ep, bool):
            raise RuleError("A temporada e o episódio são números.")
        if temp == 0 or ep == 0:
            temp = ep = 0
        else:
            s = next((s for s in t.get("temporadas") or [] if s["n"] == temp), None)
            if t.get("temporadas") and not s:
                raise RuleError(f"Essa série não tem a temporada {temp}.")
            if s and not 1 <= ep <= s["episodios"]:
                raise RuleError(f"A temporada {temp} tem {s['episodios']} episódios.")
        if src:
            t["cada"][src] = {"temp": temp, "ep": ep}
            _merge_each(t)
        else:
            _all_in(t, temp, ep)
    if "paginas" in fields:  # O total da edição da casa (a fonte diz o de outra); o Atualizar não troca mais
        n = fields["paginas"]
        if t["tipo"] != "livro":
            raise RuleError("Página só num livro.")
        if not isinstance(n, int) or isinstance(n, bool) or not 1 <= n <= 20000:
            raise RuleError("O total de páginas é um número.")
        if "pagina" not in fields and (t.get("pagina") or 0) > n:
            raise RuleError(f"A página marcada é a {t['pagina']}: o total não pode ser menor.")
        if n != t.get("paginas"):
            t["paginas"], t["paginas_casa"] = n, True
    if "pagina" in fields:  # Lendo, na página tal (num livro em Quero ler)
        p = fields["pagina"]
        if t["tipo"] != "livro":
            raise RuleError("Página só num livro.")
        if not isinstance(p, int) or isinstance(p, bool) or not 0 <= p <= 20000:
            raise RuleError("A página é um número.")
        if t.get("paginas") and p > t["paginas"]:
            raise RuleError(f"Esse livro tem {t['paginas']} páginas. Se a sua edição tem mais, mude o total.")
        if p and t["situacao"] == "visto" and "situacao" not in fields:
            fields = dict(fields, situacao="quero")  # a página de um Lido: lendo de novo
        read_pages(t, p - (t.get("pagina") or 0), today[:7])
        t["pagina"] = p
    if "terminar" in fields:  # O dia em que a casa quer terminar o livro ou ficar em dia com a série; vazio tira
        end = fields["terminar"] or ""
        if t["tipo"] not in ("livro", "serie"):
            raise RuleError("O dia para terminar é só num livro ou numa série.")
        if end and (not isinstance(end, str) or not DATA_RE.match(end) or not day_of(end)):
            raise RuleError("O dia para terminar é uma data, como 2027-01-31.")
        if end and end < today:
            raise RuleError("Escolha um dia de hoje em diante.")
        if end and t["situacao"] == "visto" and fields.get("situacao") != "quero":
            raise RuleError("Esse já foi concluído.")
        t["terminar"] = end
    if "jogando" in fields:  # Jogando, um jogo em Quero jogar que a casa está jogando (como o Lendo do livro)
        if t["tipo"] != "jogo" or not isinstance(fields["jogando"], bool):
            raise RuleError("Jogando só num jogo: ligado ou desligado.")
        if fields["jogando"] and t["situacao"] == "visto" and "situacao" not in fields:
            fields = dict(fields, situacao="quero")  # jogando de novo um Jogado
        t["jogando"] = fields["jogando"]
        if fields["jogando"]:
            t["acompanhando"] = False
    if "acompanhando" in fields:  # Fase antes de concluir (zerado, de olho em atualizações/expansões)
        if t["tipo"] != "jogo" or not isinstance(fields["acompanhando"], bool):
            raise RuleError("Acompanhando só num jogo: ligado ou desligado.")
        if fields["acompanhando"] and t["situacao"] == "visto" and "situacao" not in fields:
            fields = dict(fields, situacao="quero")
        t["acompanhando"] = fields["acompanhando"]
        if fields["acompanhando"]:
            t["jogando"] = False
    when = watched_date(fields["visto_em"], today) if "visto_em" in fields else None  # A data em que viu
    if "situacao" in fields:
        s = fields["situacao"]
        if not isinstance(s, str) or s not in STATUSES:  # s pode vir uma lista, que não se compara com o in
            raise RuleError("A situação vale quero ou visto.")
        before = t["situacao"]
        t["situacao"] = s
        if s == "visto" and t["tipo"] == "jogo":
            t["jogando"] = False
            t["acompanhando"] = False
        if s == "visto" and before != "visto":
            t["visto_em"] = when or today
            if "terminar" in t:
                t["terminar"] = ""
            if t["tipo"] == "livro":  # o que faltava ler conta no mês; o Lido não tem página
                if t.get("pagina") and t.get("paginas"):
                    read_pages(t, t["paginas"] - t["pagina"], t["visto_em"][:7])
                t["pagina"] = 0
            if t["tipo"] == "serie" and "temp" not in fields and "ep" not in fields:
                u = t.get("ultimo") or ({"temp": t["temporadas"][-1]["n"], "ep": t["temporadas"][-1]["episodios"]} if t.get("temporadas") else None)
                if u:
                    _all_in(t, u["temp"], u["ep"])
        elif s != "visto":
            t["visto_em"] = None
    if when:
        if t["situacao"] != "visto":
            raise RuleError("A data é só do que já foi concluído.")
        t["visto_em"] = when
    t["atualizado"] = now
    return t


def batch(d, items, people_list, now=None):
    """Muda vários títulos de uma vez (o Alterar do Selecionar e o marcar_varios do CorrerIA): [{id, campos}], com as
    mesmas regras do mudar (a categoria é a do tipo de cada título). Tudo ou nada: um que não vale para tudo."""
    if not isinstance(items, list) or not items or len(items) > MAX_TITLES:
        raise RuleError("Mande os títulos e o que mudar.")
    by_id = {t["id"]: t for t in d["titulos"]}
    changed_items = []
    for it in items:
        t = by_id.get(it.get("id")) if isinstance(it, dict) else None
        if not t:
            raise RuleError("Um dos títulos não está mais na lista.")
        fields = it.get("campos") if isinstance(it.get("campos"), dict) else {}
        fields = {k: v for k, v in fields.items() if k in ("categoria", "quem", "situacao", "visto_em")}
        do_change(t, fields, people_list | set(t["quem"]) if people_list is not None else None, now, d["categorias"][t["tipo"]])
        changed_items.append(t)
    return changed_items


def next_ep(t, now=None, person=None):
    """Marca o episódio seguinte como visto (com o «Cada um no seu», o da pessoa). No último que saiu de uma série que acabou, vira
    Visto, quando todos chegaram lá."""
    if t["tipo"] != "serie":
        raise RuleError("Episódio só numa série.")
    s = following(sight(t, person))
    if not s or not is_released(t, *s, (now or datetime.now().isoformat())[:10]):
        raise RuleError("Você já viu todos os episódios que saíram" + (f" (o próximo sai em {br_date(t['proximo']['data'])})." if t.get("proximo") else "."))
    do_change(t, {"temp": s[0], "ep": s[1], "pessoa": person if person in each_one(t) else None}, None, now)
    u = t.get("ultimo")
    if t.get("fim") and all(not following(v) or u and (v["temp"], v["ep"]) >= (u["temp"], u["ep"]) for v in (sight(t, p) for p in each_one(t) or [None])):
        do_change(t, {"situacao": "visto"}, None, now)
    return t


def day_of(iso):
    """A data de um texto AAAA-MM-DD, ou None."""
    try:
        return date.fromisoformat(str(iso or "")[:10])
    except ValueError:
        return None


def br_date(iso):
    try:
        d = date.fromisoformat(str(iso)[:10])
    except ValueError:
        return str(iso or "")
    return d.strftime("%d/%m/%Y")


IA_CENTRAL_RE = re.compile(r"^(?:ai_task\.[a-z0-9_]{1,80}|correria\.(?:claude|gemini|chatgpt))?$")  # Conversar e ler fotos; E pesquisar
STT_RE = re.compile(r"^(?:stt\.[a-z0-9_]{1,80}|correria\.(?:gemini|chatgpt))?$")
EVERY_LIMIT = 365  # O Conferir a cada (das Novidades dos jogos e do Menor preço), em dias
NEWS_HOUR_RE = re.compile(r"^(?:[01]\d|2[0-3]):(?:00|30)$")
PERSON_RE = re.compile(r"^person\.[a-z0-9_]{1,80}$")


def each_valid(v):
    """0 (só quando pedir) ou qualquer número de dias, de 1 a 365."""
    return isinstance(v, int) and not isinstance(v, bool) and 0 <= v <= EVERY_LIMIT


def enabled_kinds(d):
    """Os tipos que a casa controla (Opções › O que controlar): os outros somem da tela e do CorrerIA, sem apagar nada."""
    return [k for k in KINDS if d["ajustes"]["tipos"].get(k)]


def store_completed(d):
    """Opções › Guardar o que foi concluído."""
    return d["ajustes"].get("historico") is not False


STORES = ("steam", "epic", "gog", "xbox", "amazon", "ea", "ubisoft", "battlenet", "psn")  # as lojas das bibliotecas de jogos, na ordem da tela (cada uma com a chave loja_<id>)


def is_store_enabled(d, store):
    """A loja vale com a chave dela (Integrações, desligada de início) e os jogos ligados."""
    return d["ajustes"].get("loja_" + store) is True and "jogo" in enabled_kinds(d)


def enabled_stores(d):
    return [k for k in STORES if is_store_enabled(d, k)]


def prices_enabled(d):
    """O Menor preço (Integrações › Preços dos jogos), com os jogos ligados."""
    return d["ajustes"].get("precos") is True and "jogo" in enabled_kinds(d)


def free_enabled(d):
    """O Grátis na Epic (Integrações), com os jogos ligados."""
    return d["ajustes"].get("gratis") is True and "jogo" in enabled_kinds(d)


def is_news_enabled(d):
    """As Novidades dos jogos valem com a chave delas, o Usar IA e os jogos ligados."""
    a = d["ajustes"]
    return a.get("novidades") is True and a.get("ia") is not False and "jogo" in enabled_kinds(d)


def valid_people(v):
    """Uma lista de pessoas do Home Assistant (person.*), sem repetir."""
    return list(dict.fromkeys(p for p in v if isinstance(p, str) and PERSON_RE.match(p)))[:20] if isinstance(v, list) else []


def visible(d):
    """Os títulos à vista na tela, nos Gráficos, no Relatório, na IA e no CorrerIA: os dos tipos ligados e, com o Guardar o
    que foi concluído desligado, só os que não foram concluídos (os de antes ficam guardados, escondidos, e voltam ao ligar)."""
    lig, stashes = enabled_kinds(d), store_completed(d)
    return [t for t in d["titulos"] if t["tipo"] in lig and (stashes or t["situacao"] != "visto")]


def check_kind(d, kind):
    if kind in KINDS and kind not in enabled_kinds(d):
        raise RuleError(f"{PLURALS[kind].capitalize()} estão desligados em Opções › O que controlar.")


def read_pages(t, n, month):
    """As páginas lidas no mês (o gráfico Páginas lidas): o quanto a página andou; voltar a página desconta."""
    if n:
        pm = dict(t.get("paginas_mes") or {})
        pm[month] = max(0, pm.get(month, 0) + n)
        t["paginas_mes"] = dict(sorted((k, v) for k, v in pm.items() if v)[-36:])


def is_reading(t):
    """Um livro em Quero ler com a página posta: o que a casa está lendo."""
    return t["tipo"] == "livro" and t["situacao"] == "quero" and bool(t.get("pagina"))


def page_txt(t):
    """«página 120 de 320» (sem o total, se o livro não diz)."""
    return f"página {t.get('pagina') or 0}" + (f" de {t['paginas']}" if t.get("paginas") else "")


def playing(t):
    """Um jogo em Quero jogar marcado como Jogando (o Continuar jogando do Agora)."""
    return t["tipo"] == "jogo" and t["situacao"] == "quero" and t.get("jogando") is True


def followed(t):
    """Jogo zerado em que a casa segue de olho em novas atualizações e expansões antes de concluir."""
    return t["tipo"] == "jogo" and t["situacao"] == "quero" and t.get("acompanhando") is True


def in_progress(t):
    """Uma série em Quero ver com algum episódio visto: a que a casa está vendo."""
    return t["tipo"] == "serie" and t["situacao"] == "quero" and bool(t.get("temp"))


def category_name(d, t):
    return next((c["nome"] for c in d.get("categorias", {}).get(t["tipo"], []) if c["id"] == t.get("categoria")), "")


def find_category(d, kind, name):
    """O id da categoria do tipo pelo nome (sem acento nem maiúsculas); "" tira."""
    if not str(name or "").strip():
        return ""
    target = strip_accent(name)
    c = next((c for c in d["categorias"][kind] if strip_accent(c["nome"]) == target), None)
    if not c:
        are_valid = ", ".join(x["nome"] for x in d["categorias"][kind])
        src = "da casa" if d.get("ajustes", {}).get("cat_unicas") is True else f"de {PLURALS[kind]}"
        raise RuleError(f"«{name}» não é uma categoria {src}." + (f" Valem: {are_valid}." if are_valid else " Crie em Mais › Categorias."))
    return c["id"]


def change_categories(d, body):
    """Mais › Categorias: {acao: nova, tipo, nome, cor?} | {acao: editar (ou renomear), id, nome?, cor?} | {acao: apagar,
    id}. Apagar tira a categoria dos títulos."""
    action = body.get("acao")
    name = _txt(body.get("nome"), 40)
    color = body.get("cor")
    if color is not None and color not in COLORS:
        raise RuleError("Cor desconhecida.")
    if action == "nova":
        kind = body.get("tipo")
        if d["ajustes"].get("cat_unicas") is True and kind not in KINDS:
            kind = next(iter(KINDS))  # uma lista só: o tipo não importa
        if kind not in KINDS:
            raise RuleError("O tipo vale filme, serie ou jogo.")
        if not name:
            raise RuleError("Escreva o nome da categoria.")
        item_list = d["categorias"][kind]
        if any(strip_accent(c["nome"]) == strip_accent(name) for c in item_list):
            raise RuleError("Essa categoria já existe.")
        if len(item_list) >= MAX_CATEGORIES:
            raise RuleError(f"Até {MAX_CATEGORIES} categorias por tipo.")
        used_items = {c["id"] for k in d["categorias"] for c in d["categorias"][k]}
        c = {"id": next(i for i in ("c" + secrets.token_hex(3) for _ in range(99)) if i not in used_items), "nome": name, "cor": color or free_color(item_list)}
        item_list.append(c)
        _mirror_categories(d, kind)
        return c
    kind, c = next(((k, c) for k in d["categorias"] for c in d["categorias"][k] if c["id"] == body.get("id")), (None, None))
    if not c:
        raise RuleError("Essa categoria não existe mais.")
    if action in ("renomear", "editar"):
        if "nome" in body or action == "renomear":
            if not name:
                raise RuleError("Escreva o nome da categoria.")
            if any(strip_accent(x["nome"]) == strip_accent(name) and x is not c for x in d["categorias"][kind]):
                raise RuleError("Essa categoria já existe.")
            c["nome"] = name
        if color:
            c["cor"] = color
        _mirror_categories(d, kind)
        return c
    if action == "apagar":
        d["categorias"][kind] = [x for x in d["categorias"][kind] if x is not c]
        for t in d["titulos"]:
            if t.get("categoria") == c["id"]:
                t["categoria"] = ""
        _mirror_categories(d, kind)
        return c
    raise RuleError("Ação desconhecida.")
