"""O que cada item da casa usa e se troca de tempos em tempos (o refil, o filtro, o saco, a lâmpada): o nome da peça, o código dela e de
quanto em quanto tempo se troca. A pessoa escreve ou manda procurar pela marca e pelo modelo (web_search.py). A internet erra código de peça:
o que veio de lá só aparece com a página de onde saiu, só fica guardado com um toque em cada uma, e o que a IA escreve é dado, nunca
ordem. Aqui, só as contas, sem rede."""
from __future__ import annotations

import hashlib
import re

from ai import web_search
from shared import strip_ids

POR_ITEM, ACHADAS = 12, 8  # quantas cabem num item e quantas uma busca traz
NOME_MAX, CODIGO_MAX, CADA_MAX = 60, 40, 3650
FONTES_MAX = 30
ID_RE = re.compile(r"[a-z0-9]{4,16}")
GOOGLE = "vertexaisearch.cloud.google.com"  # o Gemini manda cada página por um endereço de passagem do Google
_DOMINIO = re.compile(r"(?:www\.)?((?:[a-z0-9-]{1,63}\.)+[a-z]{2,24})", re.I)


class Erro(ValueError):
    """O que a pessoa escreveu não serve: a frase vai para a tela."""


def linha(v) -> str:
    return " ".join(re.sub(r"[\x00-\x1f\x7f]+", " ", v).split()) if isinstance(v, str) else ""


def cada_de(v) -> int:
    """De quantos em quantos dias se troca; 0: não diz."""
    return int(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and 1 <= v <= CADA_MAX else 0


def cada_da_pagina(v) -> int:
    """O que a página diz, com o ano e o mês do app (182 dias são 6 meses: 180)."""
    n = cada_de(v)
    for tam, folga in ((365, 5), (30.4375, 3)):
        vezes = round(n / tam)
        if vezes and abs(n - vezes * tam) <= folga and n >= 28:
            return vezes * (365 if tam == 365 else 30)
    return n


def igual(a: dict, b: dict) -> bool:
    """A mesma peça: o mesmo código ou, sem ele, o mesmo nome."""
    ca, cb = (web_search.fold(x.get("codigo")).replace(" ", "") for x in (a, b))
    return ca == cb if ca and cb else not ca and not cb and web_search.fold(a.get("nome")) == web_search.fold(b.get("nome"))


def _id(p: dict, usados) -> str:
    n = 0
    while True:
        i = hashlib.sha1(f"{web_search.fold(p['nome'])}|{web_search.fold(p.get('codigo'))}|{n}".encode()).hexdigest()[:8]
        if i not in usados:
            return i
        n += 1


def clean(v) -> list:
    """As peças de um item como o app as grava (também de um .json importado e do Desfazer): [{id, nome, codigo, cada, url?, site?, em}]."""
    out, usados = [], set()
    for x in v if isinstance(v, list) else []:
        if not isinstance(x, dict):
            continue
        nome, codigo = (linha(strip_ids.sem_ids(linha(x.get(k)))[0])[:n].strip() for k, n in (("nome", NOME_MAX), ("codigo", CODIGO_MAX)))
        p = {"nome": nome, "codigo": codigo, "cada": cada_de(x.get("cada"))}
        if not nome or any(igual(p, o) for o in out):
            continue
        pid = x.get("id")
        p["id"] = pid if isinstance(pid, str) and ID_RE.fullmatch(pid) and pid not in usados else _id(p, usados)
        usados.add(p["id"])
        url = web_search._url(x.get("url"))
        if url:
            p["url"], p["site"] = url, (_site(x.get("site")) if do_google(url) else "") or web_search.site_de(url)
        em = x.get("em")
        p["em"] = em[:10] if isinstance(em, str) and re.match(r"\d{4}-\d{2}-\d{2}", em) else ""
        out.append({k: p[k] for k in ("id", "nome", "codigo", "cada", "url", "site", "em") if k in p})
    return out[:POR_ITEM]


def escrita(v: dict) -> dict:
    """O que a pessoa escreveu (ou disse ao CorrerIA) de uma peça: {nome, codigo, cada}. Erro com a frase para a tela."""
    nome, codigo = linha(v.get("nome")), linha(v.get("codigo"))
    if not nome:
        raise Erro("Escreva o que é a peça.")
    if len(nome) > NOME_MAX:
        raise Erro(f"O que é: até {NOME_MAX} letras.")
    if len(codigo) > CODIGO_MAX:
        raise Erro(f"O código: até {CODIGO_MAX} letras e números.")
    if strip_ids.sem_ids(nome)[1] or strip_ids.sem_ids(codigo)[1]:
        raise Erro("Escreva o código da peça. O número de série, o IMEI e o telefone não ficam no InventarIA.")
    cada = v.get("cada")
    if cada in (None, "", 0) and not isinstance(cada, bool):
        cada = 0
    elif isinstance(cada, bool) or not isinstance(cada, int) or not 1 <= cada <= CADA_MAX:
        raise Erro(f"Trocar a cada: de 1 a {CADA_MAX} dias.")
    return {"nome": nome, "codigo": codigo, "cada": cada}


def por(lista: list, nova: dict, pid: str = "", hoje: str = "") -> tuple[list, dict]:
    """(a lista com a peça nova ou, com pid, com ela corrigida; a peça). Corrigido o código ou o nome, a página de antes não vale."""
    lista = clean(lista)
    antes = next((p for p in lista if p["id"] == pid), None) if pid else None
    if pid and not antes:
        raise Erro("Esta peça não está mais no item. Atualize a página.")
    if any(igual(nova, p) for p in lista if p is not antes):
        raise Erro(f"{nome_de(nova)} já está guardado.")
    if not antes and len(lista) >= POR_ITEM:
        raise Erro(f"Cabem {POR_ITEM} peças em cada item. Tire uma antes.")
    if antes:
        fonte = {k: antes[k] for k in ("url", "site") if k in antes} if igual(antes, nova) else {}
        p = {"id": antes["id"], **nova, **fonte, "em": antes["em"]}
        return clean([p if x is antes else x for x in lista]), p
    p = {**nova, "id": _id(nova, {x["id"] for x in lista}), "em": hoje}
    lista = clean([*lista, p])
    return lista, lista[-1]


def nome_de(p: dict) -> str:
    """Como a peça vai para a lista de compras: o nome e o código, para achar na loja («Filtro de água F123»)."""
    cod = p.get("codigo") or ""
    return p["nome"] if not cod or cod.lower() in p["nome"].lower() else f"{p['nome']} {cod}"


def compra_de(iid: str, p: dict) -> dict:
    return {"id": f"peca:{iid}:{p['id']}", "name": nome_de(p)}


def busca_txt(v) -> str:
    """O que a busca do app lê: os nomes e os códigos, o código também sem os traços."""
    return " ".join(f"{p['nome']} {p['codigo']} {re.sub(r'[^A-Za-z0-9]', '', p['codigo'])}" for p in clean(v))


# ---------------------------------------------------------------- a pesquisa
def pergunta(marca, modelo, categoria, guarda: str = "") -> tuple[str, str]:
    """(a pergunta, as instruções): só a marca, o modelo e a categoria do item (o busca.limpo não deixa sair série, IMEI nem telefone)."""
    marca, modelo, categoria = web_search.limpo(marca), web_search.limpo(modelo), web_search.limpo(categoria, 40)
    p = f"Marca: {marca or 'não informada'}\nModelo: {modelo}\nCategoria: {categoria or 'não informada'}"
    instr = "\n".join(x for x in [
        guarda,
        "Procure na web as peças que o dono deste aparelho troca de tempos em tempos: o refil, o filtro, o saco, a escova, a lâmpada, a borracha.",
        "- Só a peça deste modelo exato, com o código escrito na página. Prefira o site do fabricante e o manual; depois, uma loja.",
        "- Não traga peça de conserto (placa, motor), acessório opcional, pilha nem produto de limpeza.",
        "Responda só com um JSON, sem texto antes ou depois:",
        '{"pecas": [{"nome": "", "codigo": "", "dias": 0, "url": ""}]}',
        f"- nome: o que é, em português do Brasil, sem a marca (Filtro de água, Saco do aspirador), até {NOME_MAX} letras.",
        f"- codigo: o código da peça como está na página, até {CODIGO_MAX} letras e números. Sem o código, não traga a peça.",
        "- dias: de quantos em quantos dias se troca, se a página diz (6 meses = 180, 1 ano = 365); senão, 0.",
        "- url: a página da busca onde este código está escrito.",
        f"No máximo {ACHADAS} peças. Não invente código nem endereço. Não achou: {{\"pecas\": []}}.",
    ] if x)
    return p, instr


def _site(v) -> str:
    """O domínio escrito num título («www.loja.exemplo»: «loja.exemplo»); outra coisa, ""."""
    m = _DOMINIO.fullmatch(linha(v))
    return m.group(1).lower() if m else ""


def do_google(url) -> bool:
    """O endereço de passagem do Google, que vence: o server.py troca pelo da página."""
    return web_search.site_de(str(url or "")).lower() == GOOGLE


def fontes_de(fontes) -> list:
    """As páginas da pesquisa: [{url, site}], sem repetir. A do Google leva o domínio do título, que é o que ele escreve."""
    out, vistos = [], set()
    for f in fontes if isinstance(fontes, list) else []:
        u = web_search._url((f.get("url") or f.get("uri")) if isinstance(f, dict) else "")
        if u and u not in vistos:
            vistos.add(u)
            out.append({"url": u, "site": _site(f.get("titulo") or f.get("title")) if do_google(u) else web_search.site_de(u).lower()})
    return out[:FONTES_MAX]


def _chave_url(u: str) -> str:
    return re.sub(r"^https?://(?:www\.)?", "", u.split("#")[0], flags=re.I).rstrip("/").lower()


def fonte_de(url, fontes: list) -> dict | None:
    """A página da pesquisa que prova a peça: a mesma do url da IA ou, sem ela, uma do mesmo site. O endereço guardado é o da
    pesquisa, nunca o que a IA escreveu."""
    u = web_search._url(url)
    if not u:
        return None
    k, site = _chave_url(u), web_search.site_de(u).lower()
    mesmo = lambda s: bool(s) and (s == site or s.endswith("." + site) or site.endswith("." + s))  # noqa: E731
    return next((f for f in fontes if _chave_url(f["url"]) == k), None) or next((f for f in fontes if mesmo(f["site"])), None)


def achadas(texto, dados, fontes: list) -> list:
    """As peças da resposta que servem: [{id, nome, codigo, cada, url, site}]. Fora as sem código, sem uma página da pesquisa, com
    um tipo ou um tamanho que não é o pedido, e as repetidas."""
    d = dados if isinstance(dados, dict) else web_search.ler_json(texto) or {}
    out = []
    for x in (d.get("pecas") if isinstance(d.get("pecas"), list) else [])[:40]:
        if not isinstance(x, dict) or not isinstance(x.get("nome"), str) or not isinstance(x.get("codigo"), str):
            continue
        nome, codigo, fonte = linha(x["nome"]), linha(x["codigo"]), fonte_de(x.get("url"), fontes)
        if not nome or not codigo or not fonte or len(nome) > NOME_MAX or len(codigo) > CODIGO_MAX or not re.search(r"[A-Za-z0-9]", codigo):
            continue
        if strip_ids.sem_ids(nome)[1] or strip_ids.sem_ids(codigo)[1] or re.search(r"https?:|www\.|[<>]", f"{nome} {codigo}", re.I):
            continue
        p = {"nome": nome[0].upper() + nome[1:], "codigo": codigo, "cada": cada_da_pagina(x.get("dias")), "url": fonte["url"], "site": fonte["site"] or web_search.site_de(fonte["url"])}
        if not any(igual(p, o) for o in out):
            out.append({"id": _id(p, {o["id"] for o in out}), **p})
    return out[:ACHADAS]
