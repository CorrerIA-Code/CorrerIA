"""A lista de produtos do site da loja, e o preço na página."""
import gzip
import html as html_mod
import io
import os
import re
import time
import urllib.request
import zlib
from datetime import datetime, timedelta, timezone

from ai import search_prompts
from data import files as data_files
from helpers import dates, text_economia as text
from integrations import page_browser, web
from matching import match, size, vocabulary
from search import direct as search_direct, results, silent_stores
from services import shopping_list
import settings
import state
from stores import direct as stores_direct, names, offers_page
import contextlib
from shared import published_price, robots

# Para as lojas cujo site não deixa programas usarem a busca (/api/), mas deixa abrir as páginas de produto: a lista de produtos do sitemap
# é baixada uma vez por dia, os itens da lista são achados pelo nome, e o preço é lido na página de cada um (dados schema.org), sem IA. É o
# preço padrão do site.
CATALOGOS = os.path.join(settings.DATA, "catalogos")
MAX_CATALOGOS = 6
PAGINAS_ITEM = 2


def arquivo_catalogo(origem):
    return os.path.join(CATALOGOS, text.slug(origem.split("://", 1)[-1], 60) + ".json")


def baixa_catalogo(origem, info):
    """Endereços das páginas de produto que a loja publica no sitemap. Baixa de novo uma vez por dia."""
    arq = arquivo_catalogo(origem)
    c = data_files.ler_json(arq, {}) or {}
    ontem = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat(timespec="seconds")
    if c.get("em", "") >= ontem and "urls" in c:
        return c
    regras = info.get("regras") or []
    fila = list(info.get("sitemaps") or []) or [origem + "/sitemap.xml"]
    urls, vistos, total = [], set(), 0
    while fila and len(vistos) < 40 and total < 80 * 1024 * 1024:
        sm = fila.pop(0)
        if sm in vistos or not robots.is_allowed(regras, urllib.parse.urlsplit(sm).path or "/"):
            continue
        vistos.add(sm)
        try:
            dado, _ = web.baixar(sm, 30 * 1024 * 1024, timeout=45)
        except Exception:  # noqa: BLE001
            continue
        if dado[:2] == b"\x1f\x8b":
            try:
                with gzip.GzipFile(fileobj=io.BytesIO(dado)) as z:  # Com limite; um .gz pequeno pode abrir em vários GB
                    dado = z.read(80 * 1024 * 1024 + 1)
            except (OSError, EOFError, zlib.error):
                continue
            if len(dado) > 80 * 1024 * 1024:
                continue
        total += len(dado)
        txt = dado.decode("utf-8", "ignore")
        locs = [html_mod.unescape(u) for u in re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", txt)]
        if "<sitemapindex" in txt[:3000]:
            prod = [u for u in locs if re.search(r"product|produto", u, re.I)]
            fila += prod or [u for u in locs if not re.search(r"categor|brand|marca|institucional|blog|image", u, re.I)]
        else:
            outros = bool(re.search(r"categor|brand|marca|institucional|blog|image|bulario|receita|loja", sm, re.I))
            urls += [u for u in locs if re.search(r"/p/?$", u) or not outros]
    c = {"em": dates.agora(), "urls": list(dict.fromkeys(urls))[:200_000], "precos": c.get("precos") or {}}
    vocabulary.aprende_nomes(text.texto_url(u) for u in c["urls"][:40_000])  # os nomes do catálogo ensinam como o varejo chama cada coisa
    os.makedirs(CATALOGOS, exist_ok=True)
    data_files.gravar_json(arq, c)
    settings.log(f"lista de produtos de {origem}: {len(c['urls'])} produto(s)")
    return c


def procura_catalogo(urls, nome, n=PAGINAS_ITEM):
    """As páginas de produto cujo endereço tem as palavras do item, das mais justas para as mais longas."""
    cabs = [p[0] for p in (vocabulary.palavras_busca(a) for a in vocabulary.alternativas(nome)) if p]
    tipo = [(u, t) for u in urls for t in [text.texto_url(u)] if any(c[:4] in text.norm(t) for c in cabs)]  # só os do mesmo tipo passam pelo casamento
    achadas = [(len(t), u) for (u, t), ok in zip(tipo, match.casa_lista(nome, [t for _, t in tipo])) if ok]
    return [u for _, u in sorted(achadas)[:n]]


def _shown(p):
    """O Product do shared/published_price.py como o resto do módulo lê: {nome, marca, preco, disponivel, url?}."""
    r = {"nome": text.texto(p.name, 100), "marca": text.texto(p.brand or None, 30), "preco": p.price, "disponivel": p.stock is not False}
    return dict(r, url=p.url) if p.url else r  # o link do produto, para o Abrir na loja


def produto_ld(x):
    """Um Product do schema.org com estoque: {nome, marca, preco, disponivel} ou None."""
    p = published_price.product(x)
    return _shown(p) if p and p.stock is not False else None


def produtos_publicados(html_txt):
    """Os produtos com preço e estoque que a página publica para os buscadores."""
    return [_shown(p) for p in published_price.read(html_txt).products if p.name and p.stock is not False]


def parece_produto(u):
    """Nota de quanto o endereço parece página de produto (e não categoria, marca ou página institucional)."""
    caminho, t = urllib.parse.urlsplit(u).path, text.texto_url(u)
    nota = 3 if re.search(r"/p/?$", caminho) else 0
    nota += 2 if re.search(r"(?i)\d+\s*(?:ml|g|kg|mg|mcg|l|un|unid|cps|caps|capsulas|comprimidos|cp)\b", t) else 0
    nota += 1 if len(t.split()) >= 4 else 0
    if re.search(r"(?i)categor|/marca|brand|institucional|blog|como-comprar|politica|contato|sobre|login|carrinho|minha-conta|busca", caminho):
        nota -= 5
    return nota


def _titulo(html_txt, publicado=""):
    t = publicado or (re.search(r"<h1[^>]*>(.*?)</h1>", html_txt, re.S | re.I) or re.search(r"<title>(.*?)</title>", html_txt, re.S | re.I) or [None, ""])[1]
    return text.texto(text.sem_tags(html_mod.unescape(t)), 120) or ""


def preco_da_pagina(html_txt):
    """Nome, preço e se tem estoque do produto da página: o que ela publica para os buscadores e, sem isso, o de nome parecido com o título."""
    page = published_price.read(html_txt)
    titulo, meta = _titulo(html_txt, page.meta["title"]), page.meta
    if p := published_price.of_page(page.products, titulo):
        return _shown(p)
    if meta["price"]:  # as meta tags de produto (Magazord e outras)
        return {"nome": titulo[:100] or None, "marca": text.texto(meta["brand"] or None, 30), "preco": round(meta["price"], 2), "disponivel": meta["stock"] is not False}
    # sem schema.org (lojas com página montada por JavaScript, como a da Cobasi): o produto de nome parecido com o título
    import difflib
    if not titulo or re.search(r"(?i)esgotado|indispon[ií]vel|avise-me quando chegar", text.sem_tags(html_txt)[:20000]):
        return None
    melhor = None
    for o in offers_page.ofertas_json_embutido(html_txt) + offers_page.ofertas_texto(html_txt):
        nota = difflib.SequenceMatcher(None, text.norm(titulo), text.norm(o["produto"])).ratio()
        if nota >= 0.6 and (not melhor or nota > melhor[0]):
            melhor = (nota, o)
    if melhor:
        return {"nome": titulo, "marca": None, "preco": melhor[1]["preco"], "disponivel": True}
    return None


def preco_produto(origem, cat, u, avisa=False):
    """Preço da página do produto, guardado por um dia. A que não respondeu não fica guardada: None, ou o erro com avisa=True; a que não existe mais
    (404) fica, sem preço."""
    ontem = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat(timespec="seconds")
    g = (cat.get("precos") or {}).get(u)
    if g and g.get("em", "") >= ontem and not page_browser.is_stale(g):
        return g.get("r")
    nota = {}
    try:
        html_txt = web.pagina_txt(u)
        r = preco_da_pagina(html_txt)
        if not r:  # o preço pode só aparecer num navegador
            pronta, nota = page_browser.read(u, html_txt)
            r = preco_da_pagina(pronta) if pronta else None
        if r and not r.get("nome"):
            r["nome"] = text.texto_url(u).strip().capitalize()[:100]
    except Exception as e:  # noqa: BLE001
        settings.log(f"página de produto {u}: {e}")
        if not (isinstance(e, urllib.error.HTTPError) and e.code in (404, 410)):
            if avisa:
                raise
            return None
        r = None
    if nota is not None:
        cat.setdefault("precos", {})[u] = {"em": dates.agora(), "r": r, **nota}
    time.sleep(0.3)  # devagar, para não pesar no site da loja
    return r


def _produto_permitido(m, u):
    """a página de produto do sitemap só com http ou https e com o robots.txt da loja deixando."""
    if not text.url_ok(u):
        return False
    sp = urllib.parse.urlsplit(u)
    return robots.is_allowed(m.get("regras") or [], (sp.path or "/") + (("?" + sp.query) if sp.query else ""))


def busca_catalogos(cfg, itens=None, cats=None):
    """Preço dos itens da lista nas lojas que só deixam abrir as páginas de produto. Devolve [(categoria, parcial)]."""
    nomes = (itens or shopping_list.nomes_da_lista(cfg))[:40]
    memo = data_files.ler_json(stores_direct.LOJAS_SITE, {}) or {}
    perto = search_prompts.lojas_perto_cat(cfg)
    lojas = [(o, m) for o, m in memo.items() if m.get("nome") and m.get("paginas") and not (m.get("vtex") and m.get("permite"))
             and not m.get("marketplace") and not names.e_marketplace(m["nome"])]  # o sitemap de marketplace tem milhões de páginas
    out = []
    for origem, m in lojas[:MAX_CATALOGOS]:
        cat_id = search_prompts.categoria_da_loja(m["nome"], perto)  # fora do raio: mercado que entrega
        if cats and cat_id not in cats:
            continue
        state.BUSCA["etapa"] = "lista de produtos · " + m["nome"]
        try:
            cat = baixa_catalogo(origem, m)
        except Exception as e:  # noqa: BLE001
            settings.log(f"lista de produtos de {m['nome']}: {e}")
            silent_stores._emudeceu(m["nome"], toda=True)
            continue
        if not cat.get("urls"):
            continue
        state.BUSCA["etapa"] = "preços no site · " + m["nome"]
        lista_bruta, n, erros = [], 0, 0
        for nome in nomes:
            cands, mudo = [], erros >= silent_stores.DESISTE
            for u in procura_catalogo(cat["urls"], nome) if not mudo else ():
                if not _produto_permitido(m, u):
                    continue
                antes = (cat.get("precos") or {}).get(u)
                try:
                    r = preco_produto(origem, cat, u, avisa=True)
                except Exception as e:  # noqa: BLE001
                    erros, mudo = erros + silent_stores._peso_erro(e), True
                    break
                if (cat.get("precos") or {}).get(u) is not antes:  # aberta agora, não a guardada
                    erros = 0
                if not r or not r.get("disponivel") or not r.get("preco"):
                    continue
                pn = r.get("nome") or text.texto_url(u)
                tam = size.tamanho_nome(pn) or size.tamanho_nome(text.texto_url(u))
                curto = (r["marca"] + " " + search_prompts.fmt_base({"quantidade": tam[0], "unidade": tam[1]})) if r.get("marca") and tam else pn[:60]
                cands.append({"nome": pn, "curto": curto, "preco": r["preco"], "de": None, "tam": tam, "link": u})
            silent_stores._consultou(nome, m["nome"], not mudo)
            if cands:
                n += 1
                ent, _ = search_direct.montar_item(nome, {m["nome"]: cands}, frete="carrinho" if cat_id == "online" else None)
                lista_bruta.append(ent)
        if erros >= silent_stores.DESISTE:
            silent_stores._emudeceu(m["nome"])
        with contextlib.suppress(OSError):
            data_files.gravar_json(arquivo_catalogo(origem), cat)
        settings.log(f"site de {m['nome']}: {n} de {len(nomes)} item(ns) com preço pelas páginas de produto")
        if lista_bruta:
            lojas_b = [] if cat_id == "online" else [{"rede": m["nome"], "site": origem, "fontes": ["Site"]}]
            out.append(results.normalizar(cat_id, {"lojas": lojas_b, "cupons": [], "ofertas": [], "lista": lista_bruta, "_via": "site"},
                                  dict(cfg, lista=[{"produto": x} for x in nomes])))
    return out
