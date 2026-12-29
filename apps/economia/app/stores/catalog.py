"""A lista de produtos do site da loja, e o preço na página."""
import gzip
import html as html_mod
import io
import json
import os
import re
import time
import urllib.request
import zlib
from datetime import datetime, timedelta, timezone

from ai import search_prompts
from data import files as data_files
from helpers import dates, money, text_economia as text
from integrations import page_browser, web
from matching import match, size, vocabulary
from search import direct as search_direct, results, silent_stores
from services import shopping_list
import settings
import state
from stores import direct as stores_direct, names, offers_page
import contextlib
from shared import robots

# Para as lojas cujo site não deixa programas usarem a busca (/api/), mas deixa abrir as páginas de produto: a lista de produtos do sitemap
# é baixada uma vez por dia, os itens da lista são achados pelo nome, e o preço é lido na página de cada um (dados schema.org), sem IA. É o
# preço padrão do site.
CATALOGOS = os.path.join(settings.DATA, "catalogos")
MAX_CATALOGOS = 6
PAGINAS_ITEM = 2
LD_JSON = re.compile(r"<script[^>]+application/ld\+json[^>]*>(.*?)</script>", re.S | re.I)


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


def produto_ld(x):
    """Um Product do schema.org: {nome, marca, preco, disponivel} ou None."""
    if not isinstance(x, dict) or "Product" not in str(x.get("@type")):
        return None
    of = x.get("offers") or {}
    ofs = of if isinstance(of, list) else [of]
    if isinstance(of, dict) and isinstance(of.get("offers"), list):
        ofs = of["offers"] or [of]
    precos, disp = [], False
    for o in ofs:
        if not isinstance(o, dict):
            continue
        v = money.numero(o.get("price")) or money.numero(o.get("lowPrice"))
        estoque = "outofstock" not in str(o.get("availability") or "").lower().replace(" ", "")
        if v and estoque:
            precos.append(v)
            disp = True
    if not precos and isinstance(of, dict) and not isinstance(of.get("offers"), list) and money.numero(of.get("lowPrice")) \
            and "outofstock" not in str(of.get("availability") or "").lower():
        precos, disp = [money.numero(of["lowPrice"])], True
    if not precos:
        return None
    marca = x.get("brand")
    marca = marca.get("name") if isinstance(marca, dict) else marca
    r = {"nome": text.texto(x.get("name"), 100), "marca": text.texto(marca, 30), "preco": min(precos), "disponivel": disp}
    url = x.get("url") or next((o.get("url") for o in ofs if isinstance(o, dict) and isinstance(o.get("url"), str)), None)
    if isinstance(url, str) and url:
        r["url"] = url  # O link do produto, para o Abrir na loja
    return r


def meta_tag(html_txt, nome):
    """O content de <meta property|name|itemprop="nome">, em qualquer ordem de atributos."""
    for m in re.finditer(r"<meta\b[^>]*>", html_txt, re.I):
        t = m.group(0)
        if re.search(r"""(?:property|name|itemprop)\s*=\s*["']""" + re.escape(nome) + r"""["']""", t, re.I):
            c = re.search(r"""content\s*=\s*(?:"([^"]*)"|'([^']*)')""", t, re.I)
            if c:
                return html_mod.unescape(c.group(1) if c.group(1) is not None else c.group(2)).strip()
    return None


def parece_produto(u):
    """Nota de quanto o endereço parece página de produto (e não categoria, marca ou página institucional)."""
    caminho, t = urllib.parse.urlsplit(u).path, text.texto_url(u)
    nota = 3 if re.search(r"/p/?$", caminho) else 0
    nota += 2 if re.search(r"(?i)\d+\s*(?:ml|g|kg|mg|mcg|l|un|unid|cps|caps|capsulas|comprimidos|cp)\b", t) else 0
    nota += 1 if len(t.split()) >= 4 else 0
    if re.search(r"(?i)categor|/marca|brand|institucional|blog|como-comprar|politica|contato|sobre|login|carrinho|minha-conta|busca", caminho):
        nota -= 5
    return nota


def preco_da_pagina(html_txt):
    """Nome, preço e se tem estoque, pelos dados schema.org da página do produto (ou pelas meta tags)."""
    for bloco in LD_JSON.findall(html_txt):
        try:
            d = json.loads(html_mod.unescape(bloco.strip()))
        except ValueError:
            continue
        itens = d if isinstance(d, list) else (d.get("@graph") or [d]) if isinstance(d, dict) else []
        for x in itens:
            r = produto_ld(x)
            if r:
                return r
    # meta tags de produto (Magazord e outras): o atributo content pode vir antes ou depois do property
    precos = [money.numero(meta_tag(html_txt, n)) for n in ("product:price:amount", "product:sale_price:amount", "og:price:amount", "og:price")]
    precos = [v for v in precos if v]
    if precos:
        disp = meta_tag(html_txt, "product:availability") or meta_tag(html_txt, "og:availability") or ""
        t = meta_tag(html_txt, "og:title") or (re.search(r"<h1[^>]*>(.*?)</h1>", html_txt, re.S | re.I) or [None, None])[1]
        return {"nome": text.texto(text.sem_tags(t), 100) if t else None, "marca": text.texto(meta_tag(html_txt, "product:brand"), 30),
                "preco": min(precos), "disponivel": not re.search(r"(?i)out ?of ?stock|oos|esgotado|indispon", disp)}
    # sem schema.org (lojas com página montada por JavaScript, como a da Cobasi): o produto de nome parecido com o título
    import difflib
    tit = re.search(r"""<meta[^>]+property=["']og:title["'][^>]*content=["']([^"']+)""", html_txt, re.I) \
        or re.search(r"<h1[^>]*>(.*?)</h1>", html_txt, re.S | re.I) or re.search(r"<title>(.*?)</title>", html_txt, re.S | re.I)
    titulo = text.texto(text.sem_tags(html_mod.unescape(tit.group(1))), 120) if tit else ""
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
