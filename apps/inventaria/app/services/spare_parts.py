"""O que cada item da casa usa e se troca de tempos em tempos (o refil, o filtro, o saco, a lâmpada): o nome da peça, o código dela e de
quanto em quanto tempo se troca. A pessoa escreve ou manda procurar pela marca e pelo modelo (web_search.py). A internet erra código de peça:
o que veio de lá só aparece com a página de onde saiu, só fica guardado com um toque em cada uma, e o que a IA escreve é dado, nunca
ordem. Aqui, só as contas, sem rede."""
from __future__ import annotations

import hashlib
import re

from ai import web_search
from shared import strip_ids

BY_ITEM, FOUND_ONES = 12, 8  # quantas cabem num item e quantas uma busca traz
NAME_MAX, CODE_MAX, EVERY_LIMIT = 60, 40, 3650
SOURCES_MAX = 30
ID_RE = re.compile(r"[a-z0-9]{4,16}")
GOOGLE = "vertexaisearch.cloud.google.com"  # o Gemini manda cada página por um endereço de passagem do Google
_DOMAIN = re.compile(r"(?:www\.)?((?:[a-z0-9-]{1,63}\.)+[a-z]{2,24})", re.I)


class Err(ValueError):
    """O que a pessoa escreveu não serve: a frase vai para a tela."""


def row(v) -> str:
    return " ".join(re.sub(r"[\x00-\x1f\x7f]+", " ", v).split()) if isinstance(v, str) else ""


def each_of(v) -> int:
    """De quantos em quantos dias se troca; 0: não diz."""
    return int(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and 1 <= v <= EVERY_LIMIT else 0


def each_of_page(v) -> int:
    """O que a página diz, com o ano e o mês do app (182 dias são 6 meses: 180)."""
    n = each_of(v)
    for size, leeway in ((365, 5), (30.4375, 3)):
        times = round(n / size)
        if times and abs(n - times * size) <= leeway and n >= 28:
            return times * (365 if size == 365 else 30)
    return n


def is_equal(a: dict, b: dict) -> bool:
    """A mesma peça: o mesmo código ou, sem ele, o mesmo nome."""
    ca, cb = (web_search.fold(x.get("codigo")).replace(" ", "") for x in (a, b))
    return ca == cb if ca and cb else not ca and not cb and web_search.fold(a.get("nome")) == web_search.fold(b.get("nome"))


def _id(p: dict, used_items) -> str:
    n = 0
    while True:
        i = hashlib.sha1(f"{web_search.fold(p['nome'])}|{web_search.fold(p.get('codigo'))}|{n}".encode()).hexdigest()[:8]
        if i not in used_items:
            return i
        n += 1


def clean(v) -> list:
    """As peças de um item como o app as grava (também de um .json importado e do Desfazer): [{id, nome, codigo, cada, url?, site?, em}]."""
    out, used_items = [], set()
    for x in v if isinstance(v, list) else []:
        if not isinstance(x, dict):
            continue
        name, code = (row(strip_ids.without_ids(row(x.get(k)))[0])[:n].strip() for k, n in (("nome", NAME_MAX), ("codigo", CODE_MAX)))
        p = {"nome": name, "codigo": code, "cada": each_of(x.get("cada"))}
        if not name or any(is_equal(p, o) for o in out):
            continue
        pid = x.get("id")
        p["id"] = pid if isinstance(pid, str) and ID_RE.fullmatch(pid) and pid not in used_items else _id(p, used_items)
        used_items.add(p["id"])
        url = web_search._url(x.get("url"))
        if url:
            p["url"], p["site"] = url, (_site(x.get("site")) if from_google(url) else "") or web_search.site_of(url)
        at = x.get("em")
        p["em"] = at[:10] if isinstance(at, str) and re.match(r"\d{4}-\d{2}-\d{2}", at) else ""
        out.append({k: p[k] for k in ("id", "nome", "codigo", "cada", "url", "site", "em") if k in p})
    return out[:BY_ITEM]


def writing(v: dict) -> dict:
    """O que a pessoa escreveu (ou disse ao CorrerIA) de uma peça: {nome, codigo, cada}. Erro com a frase para a tela."""
    name, code = row(v.get("nome")), row(v.get("codigo"))
    if not name:
        raise Err("Escreva o que é a peça.")
    if len(name) > NAME_MAX:
        raise Err(f"O que é: até {NAME_MAX} letras.")
    if len(code) > CODE_MAX:
        raise Err(f"O código: até {CODE_MAX} letras e números.")
    if strip_ids.without_ids(name)[1] or strip_ids.without_ids(code)[1]:
        raise Err("Escreva o código da peça. O número de série, o IMEI e o telefone não ficam no InventarIA.")
    each = v.get("cada")
    if each in (None, "", 0) and not isinstance(each, bool):
        each = 0
    elif isinstance(each, bool) or not isinstance(each, int) or not 1 <= each <= EVERY_LIMIT:
        raise Err(f"Trocar a cada: de 1 a {EVERY_LIMIT} dias.")
    return {"nome": name, "codigo": code, "cada": each}


def by(item_list: list, new_one: dict, pid: str = "", today: str = "") -> tuple[list, dict]:
    """(a lista com a peça nova ou, com pid, com ela corrigida; a peça). Corrigido o código ou o nome, a página de antes não vale."""
    item_list = clean(item_list)
    before = next((p for p in item_list if p["id"] == pid), None) if pid else None
    if pid and not before:
        raise Err("Esta peça não está mais no item. Atualize a página.")
    if any(is_equal(new_one, p) for p in item_list if p is not before):
        raise Err(f"{name_of(new_one)} já está guardado.")
    if not before and len(item_list) >= BY_ITEM:
        raise Err(f"Cabem {BY_ITEM} peças em cada item. Tire uma antes.")
    if before:
        source = {k: before[k] for k in ("url", "site") if k in before} if is_equal(before, new_one) else {}
        p = {"id": before["id"], **new_one, **source, "em": before["em"]}
        return clean([p if x is before else x for x in item_list]), p
    p = {**new_one, "id": _id(new_one, {x["id"] for x in item_list}), "em": today}
    item_list = clean([*item_list, p])
    return item_list, item_list[-1]


def name_of(p: dict) -> str:
    """Como a peça vai para a lista de compras: o nome e o código, para achar na loja («Filtro de água F123»)."""
    code_id = p.get("codigo") or ""
    return p["nome"] if not code_id or code_id.lower() in p["nome"].lower() else f"{p['nome']} {code_id}"


def purchase_of(iid: str, p: dict) -> dict:
    return {"id": f"peca:{iid}:{p['id']}", "name": name_of(p)}


def search_txt(v) -> str:
    """O que a busca do app lê: os nomes e os códigos, o código também sem os traços."""
    return " ".join(f"{p['nome']} {p['codigo']} {re.sub(r'[^A-Za-z0-9]', '', p['codigo'])}" for p in clean(v))


# ---------------------------------------------------------------- a pesquisa
def question(brand, model, category, stashes: str = "") -> tuple[str, str]:
    """(a pergunta, as instruções): só a marca, o modelo e a categoria do item (o busca.limpo não deixa sair série, IMEI nem telefone)."""
    brand, model, category = web_search.cleaned(brand), web_search.cleaned(model), web_search.cleaned(category, 40)
    p = f"Marca: {brand or 'não informada'}\nModelo: {model}\nCategoria: {category or 'não informada'}"
    instr = "\n".join(x for x in [
        stashes,
        "Procure na web as peças que o dono deste aparelho troca de tempos em tempos: o refil, o filtro, o saco, a escova, a lâmpada, a borracha.",
        "- Só a peça deste modelo exato, com o código escrito na página. Prefira o site do fabricante e o manual; depois, uma loja.",
        "- Não traga peça de conserto (placa, motor), acessório opcional, pilha nem produto de limpeza.",
        "Responda só com um JSON, sem texto antes ou depois:",
        '{"pecas": [{"nome": "", "codigo": "", "dias": 0, "url": ""}]}',
        f"- nome: o que é, em português do Brasil, sem a marca (Filtro de água, Saco do aspirador), até {NAME_MAX} letras.",
        f"- codigo: o código da peça como está na página, até {CODE_MAX} letras e números. Sem o código, não traga a peça.",
        "- dias: de quantos em quantos dias se troca, se a página diz (6 meses = 180, 1 ano = 365); senão, 0.",
        "- url: a página da busca onde este código está escrito.",
        f"No máximo {FOUND_ONES} peças. Não invente código nem endereço. Não achou: {{\"pecas\": []}}.",
    ] if x)
    return p, instr


def _site(v) -> str:
    """O domínio escrito num título («www.loja.exemplo»: «loja.exemplo»); outra coisa, ""."""
    m = _DOMAIN.fullmatch(row(v))
    return m.group(1).lower() if m else ""


def from_google(url) -> bool:
    """O endereço de passagem do Google, que vence: o server.py troca pelo da página."""
    return web_search.site_of(str(url or "")).lower() == GOOGLE


def sources_of(sources) -> list:
    """As páginas da pesquisa: [{url, site}], sem repetir. A do Google leva o domínio do título, que é o que ele escreve."""
    out, seen_items = [], set()
    for f in sources if isinstance(sources, list) else []:
        u = web_search._url((f.get("url") or f.get("uri")) if isinstance(f, dict) else "")
        if u and u not in seen_items:
            seen_items.add(u)
            out.append({"url": u, "site": _site(f.get("titulo") or f.get("title")) if from_google(u) else web_search.site_of(u).lower()})
    return out[:SOURCES_MAX]


def _url_key(u: str) -> str:
    return re.sub(r"^https?://(?:www\.)?", "", u.split("#")[0], flags=re.I).rstrip("/").lower()


def source_of(url, sources: list) -> dict | None:
    """A página da pesquisa que prova a peça: a mesma do url da IA ou, sem ela, uma do mesmo site. O endereço guardado é o da
    pesquisa, nunca o que a IA escreveu."""
    u = web_search._url(url)
    if not u:
        return None
    k, site = _url_key(u), web_search.site_of(u).lower()
    same = lambda s: bool(s) and (s == site or s.endswith("." + site) or site.endswith("." + s))  # noqa: E731
    return next((f for f in sources if _url_key(f["url"]) == k), None) or next((f for f in sources if same(f["site"])), None)


def found(text, data, sources: list) -> list:
    """As peças da resposta que servem: [{id, nome, codigo, cada, url, site}]. Fora as sem código, sem uma página da pesquisa, com
    um tipo ou um tamanho que não é o pedido, e as repetidas."""
    d = data if isinstance(data, dict) else web_search.read_json(text) or {}
    out = []
    for x in (d.get("pecas") if isinstance(d.get("pecas"), list) else [])[:40]:
        if not isinstance(x, dict) or not isinstance(x.get("nome"), str) or not isinstance(x.get("codigo"), str):
            continue
        name, code, source = row(x["nome"]), row(x["codigo"]), source_of(x.get("url"), sources)
        if not name or not code or not source or len(name) > NAME_MAX or len(code) > CODE_MAX or not re.search(r"[A-Za-z0-9]", code):
            continue
        if strip_ids.without_ids(name)[1] or strip_ids.without_ids(code)[1] or re.search(r"https?:|www\.|[<>]", f"{name} {code}", re.I):
            continue
        p = {"nome": name[0].upper() + name[1:], "codigo": code, "cada": each_of_page(x.get("dias")), "url": source["url"], "site": source["site"] or web_search.site_of(source["url"])}
        if not any(is_equal(p, o) for o in out):
            out.append({"id": _id(p, {o["id"] for o in out}), **p})
    return out[:FOUND_ONES]
