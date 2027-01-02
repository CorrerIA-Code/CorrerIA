"""O encarte no site da própria loja."""
import html as html_mod
import re
import urllib.request
from datetime import datetime

from ai import requests_economia as requests, search_prompts, usage
from flyers import aggregators
from helpers import dates
from integrations import page_browser, web
from search import answers, results
from services import options
import settings
from stores import names

# ---------- encarte do site da loja ----------
URL_ATTR_RE = re.compile(r"""(?:src|data-src|data-original|href|content|srcset)\s*=\s*["']([^"']+)["']""", re.I)
IMG_NOISE = ("logo", "icon", "favicon", "sprite", "avatar", "whatsapp", "facebook", "instagram", "pixel", "loading")


def flyer_candidates(page_html, base):
    """Imagens e PDFs da página, na ordem em que aparecem (Wix: pede uma cópia de até 1600 px, com a versão que a própria página usa; sem ela, a foto original)."""
    seen_items, out = set(), []
    wix_version = re.search(r"static\.wixstatic\.com/media/[^/?#\s\"']+/(v\d{1,2})/", page_html)
    for value in URL_ATTR_RE.findall(page_html):
        # srcset: "a.jpg 1x, b.jpg 2x"; a vírgula sem espaço depois fica no endereço (o Wix usa: /v1/fill/w_400,h_600/)
        for part in re.split(r",\s+|(?<=\d[wx]),", value):
            u = part.strip().split(" ")[0].replace("&amp;", "&")
            if not u or u.startswith("data:"):
                continue
            u = urllib.parse.urljoin(base, u)
            if urllib.parse.urlsplit(u).scheme not in ("http", "https"):  # nada de file: e afins
                continue
            low = u.lower()
            wix = re.match(r"(https?://static\.wixstatic\.com/media/[^/?#]+?\.(?:jpe?g|png|webp))", u, re.I)
            if wix:
                key, u = wix.group(1).lower(), wix.group(1) + (f"/{wix_version[1]}/fit/w_1600,h_3200,q_85/encarte.jpg" if wix_version else "")
            elif re.search(r"\.(jpe?g|png|webp|pdf)([?#].*)?$", low):
                key = low.split("?")[0].split("#")[0]
            else:
                continue
            if key in seen_items or any(r in low.rsplit("/", 1)[-1] for r in IMG_NOISE):
                continue
            seen_items.add(key)
            out.append(u)
    return out


def page_text(page_html):
    t = re.sub(r"(?is)<(script|style|noscript|svg)[^>]*>.*?</\1>", " ", page_html)
    t = re.sub(r"(?s)<[^>]+>", " ", t)
    return " ".join(html_mod.unescape(t).split())[:5000]


def flyer_instructions(store, pag_text, n, cfg):
    quotes = chr(34) * 3
    source = f"{n} imagem(ns) ou PDF do encarte de ofertas" if n else "o texto da página de ofertas"
    from_where = f'do site da loja "{store["nome"]}" ({store["site"]})' if store.get("site") else \
        f'da loja "{store["nome"]}": fotos ou prints do encarte, do app ou da gôndola, mandados pelo morador'
    return f"""Você recebe {source} {from_where}. Hoje é {dates.today_br()}.
{('Texto da página: ' + quotes + pag_text[:4000] + quotes) if pag_text else ''}

Extraia as ofertas legíveis: "produto" com marca e tamanho (por exemplo "Café Pilão 500 g"), "preco" (o preço da oferta), "preco_normal" só se o encarte mostrar o preço "de", "unidade" ("kg" quando o preço for por quilo), "condicao" (por exemplo "leve 3 pague 2", "no cartão da loja", "clube"), "tipo" ("clube" quando for preço de clube, senão "promo") e "tamanho". Não invente nada que não esteja legível.
Lista de compras do morador: {'; '.join(search_prompts.items_prompt(cfg)) or 'vazia'}. Para cada item da lista que aparecer no encarte, informe o preço em "lista".
{search_prompts.SIZES_TXT}

Responda somente com um objeto JSON, sem texto antes ou depois:
{{"validade": "AAAA-MM-DD ou null", "ofertas": [{{"produto": "Café Pilão 500 g", "preco": 15.98, "preco_normal": null, "unidade": null, "condicao": null, "tipo": "promo", "tamanho": {{"quantidade": 500, "unidade": "g"}}, "tags": ["alimentos", "cafe"]}}], "lista": [{{"item": 1, "produto": "texto exato do item da lista", "base": {{"quantidade": 1, "unidade": "L", "rotulo": null}}, "precos": [{{"preco": 9.9}}], "tamanhos": []}}]}}
Etiquetas permitidas em "tags": {', '.join(sorted(settings.TAGS))}. Todas as ofertas legíveis, os itens da lista e os interesses primeiro."""


FILES_A_REQUEST = 8  # o mesmo das páginas de um folheto (weekly.PAGES_A_REQUEST)


def _open_site(url):
    """(a página, o tipo) do site de ofertas da loja. A página e o encarte vão para a IA: o robots.txt dele manda."""
    host = names.host_of(url)
    if not aggregators.aggreg_allows(url):
        why = aggregators._robots_agreg["_ultimo"]
        raise answers.DidNotReply(why, host) if answers.is_silence(why) else settings.SearchError(why)
    try:
        return web.download(url, 3 * 1024 * 1024)
    except Exception as e:  # noqa: BLE001
        why = settings.with_reason("não consegui abrir o site", f"{url}: {e}")
        raise answers.DidNotReply(why, host) if answers.fell(e) else settings.SearchError(why) from e


def read_flyer(store, cfg):
    """Abre o site de ofertas, baixa o encarte e pede para a IA de fotos ler. Devolve (categoria, lista)."""
    page, kind = _open_site(store["site"])
    data, pag_text, conselho, more, fell = [], "", "", False, False
    if kind == "application/pdf" or page[:4] == b"%PDF":
        data.append((page, "application/pdf"))
    elif kind.startswith("image/"):
        data.append((page, kind))
    else:
        html_txt = page.decode("utf-8", "ignore")
        pag_text, candidates = page_text(html_txt), flyer_candidates(html_txt, store["site"])
        if not candidates and len(pag_text) < 200:  # a página pode só se montar num navegador
            conselho = page_browser.advice() if page_browser.needs_browser(html_txt) else ""
            ready = page_browser.read(store["site"], html_txt)[0]
            pag_text, candidates = (page_text(ready), flyer_candidates(ready, store["site"])) if ready else (pag_text, [])
        most = options.at_most("folheto_paginas", cfg)
        for u in candidates:
            if len(data) >= most:
                more = True
                break
            if not aggregators.aggreg_allows(u):  # a imagem pode estar em outro servidor, com o robots.txt dele
                continue
            try:
                datum, t = web.download(u, 9 * 1024 * 1024 if u.lower().endswith(".pdf") else 4_500_000)
            except Exception as e:  # noqa: BLE001
                fell = fell or answers.fell(e)
                continue
            if t == "application/pdf" or datum[:4] == b"%PDF":
                data.append((datum, "application/pdf"))
            elif t in ("image/jpeg", "image/png", "image/webp") and len(datum) >= 45_000:  # logos e ícones são pequenos
                data.append((datum, t))
    if not data and len(pag_text) < 200:
        if fell:
            raise answers.DidNotReply("o encarte do site não abriu", names.host_of(store["site"]))
        raise settings.SearchError("não achei encarte nem ofertas no site" + (f" (ele só abre num navegador).{conselho}" if conselho else ""))
    replies = []
    for i in range(0, max(1, len(data)), FILES_A_REQUEST):  # um encarte grande vai em partes; se uma falha, as lidas valem
        try:
            some = data[i:i + FILES_A_REQUEST]
            replies.append(requests.call_ai_task(usage.task_ai("encarte"), flyer_instructions(store, pag_text if not i else "", len(some), cfg), usage_info="fotos", files=some, prefix="encarte"))
        except settings.SearchError as e:
            if not i:
                raise answers.DidNotReply(str(e), answers.AI) from e
            settings.log(f"encarte de {store['nome']}: li {i} de {len(data)} arquivo(s): {e}")
            more = True
            break
    r = joined(replies)
    settings.log(f"encarte de {store['nome']}: {len(data)} arquivo(s)")
    val = dates.data_ok(r["validade"])
    if val and val < dates.today_br():
        raise settings.SearchError(f"o encarte do site é antigo: venceu em {datetime.fromisoformat(val).strftime('%d/%m/%Y')}")
    cat, partial = results.normalize(store["categoria"], flyer_raw(store, r), cfg)
    if more:
        for l in cat["lojas"]:
            l["encarte_mais"] = True
    return cat, partial


def joined(replies):
    """As respostas da IA por um encarte lido em partes, como uma só."""
    replies = [r for r in replies if isinstance(r, dict)]
    return {"validade": next((r["validade"] for r in replies if r.get("validade")), None), **{k: [x for r in replies for x in r.get(k) or []] for k in ("ofertas", "lista")}}


def flyer_raw(store, r):
    """A resposta da IA sobre um encarte no formato da busca (lojas, ofertas e preços da lista)."""
    r = r if isinstance(r, dict) else {}
    name, url, val = store["nome"], store.get("site"), dates.data_ok(r.get("validade"))
    chain_brand = lambda x: dict(x, rede=name, fonte=url)  # noqa: E731
    raw = {
        "_via": "encarte", "_ate": val,
        "lojas": [{"rede": name, "endereco": None, "distancia_km": None, "fontes": ["Site", "Encarte"] if url else ["Encarte"]}],
        "cupons": [],
        "ofertas": [dict(o, rede=name, preco_oferta=o.get("preco"), fonte=url, encarte=True, valido_ate=val)
                    for o in r.get("ofertas") or [] if isinstance(o, dict)],
        "lista": [dict(it, precos=[chain_brand(x) for x in it.get("precos") or [] if isinstance(x, dict)],
                       tamanhos=[chain_brand(x) for x in it.get("tamanhos") or [] if isinstance(x, dict)])
                  for it in r.get("lista") or [] if isinstance(it, dict)],
    }
    return raw


def merge_category(dest, cat):
    """Junta o resultado de um encarte à categoria que veio da busca."""
    chain_ids = {r["id"] for r in dest.get("redes") or []}
    dest.setdefault("redes", []).extend(r for r in cat["redes"] if r["id"] not in chain_ids)
    stores = {l["rede"]: l for l in dest.get("lojas") or []}
    for l in cat["lojas"]:
        if l["rede"] in stores:
            target = stores[l["rede"]]
            target["fontes"] = sorted(set(target.get("fontes") or []) | set(l["fontes"]))
            for k in ("folheto", "folheto_ate", "folheto_lidas", "encarte_mais", "instagram", "instagram_ate"):
                if l.get(k):
                    target[k] = l[k]
        else:
            dest.setdefault("lojas", []).append(l)
    ids = {o["id"] for o in dest.get("ofertas") or []}
    dest.setdefault("ofertas", []).extend(o for o in cat["ofertas"] if o["id"] not in ids)
