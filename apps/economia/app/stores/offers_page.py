"""A página de ofertas e a busca do site da loja."""
import html as html_mod
import json
import os
import re
import time
import urllib.request
from datetime import datetime, timedelta, timezone

from ai import search_prompts
from data import files as data_files
from flyers import weekly
from helpers import dates, money, text_economia as text
from integrations import page_browser, web
from matching import match, size, vocabulary
from search import direct as search_direct, results, silent_stores
from services import shopping_list
import settings
import state
from stores import catalog, direct as stores_direct, names, price_test
from shared import robots

# A página de ofertas do site, lida sem IA. Muita farmácia pequena tem uma página com os produtos e os preços no próprio HTML, sem sitemap
# nem busca. O texto é lido por regras: os dados schema.org, os dados da página (JSON) ou os cartões "nome do produto" + "R$ 0,00". Os itens
# da lista são achados pelo nome, como no folheto. Respeita o robots.txt.
PAGINAS_OF = os.path.join(settings.DATA, "paginas_ofertas.json")
PRECO_BR = re.compile(r"R\$\s*(\d{1,3}(?:\.\d{3})+,\d{2}|\d+,\d{2})")
PARCELA = re.compile(r"(?i)(\b\d{1,2}\s*x\b|sem juros|parcela|/\s*m[eê]s)")
RUIDO_BLOCO = re.compile(r"(?i)(comprar|adicionar|carrinho|whatsapp|ver mais|ver todos|saiba mais|entrar|login|cadastr|cookie|aceitar|recusar|"
                         r"configurar|pol[ií]tica|termos|busque|buscar|frete|economize|desconto|cupom|esgotado|indispon[ií]vel|avise-me|"
                         r"copyright|direitos reservados|cnpj|telefone|hor[aá]rio|acima de)")
NOME_JSON = re.compile(r'"(?:name|nome|title|titulo|productName|produto|descricao)"\s*:\s*"((?:[^"\\]|\\.){6,140})"')
PRECO_JSON = re.compile(r'"(price|preco|valor|sellingPrice|salePrice|bestPrice|finalPrice|precoPor|preco_por|precoVenda|preco_venda|'
                        r'special_price|promotional_price|price_promotional)"\s*:\s*"?(\d+(?:[.,]\d{1,2})?)"?', re.I)

PARCELA_JSON = re.compile(r'(?i)"[a-z_]{0,40}(?:installment|parcel|prestac)[a-z_]{0,40}"\s*:\s*([\[{])')  # o quadro das parcelas, com o preço de cada uma
MAX_PARCELAS = 20_000
VEZES = re.compile(r"(?i)(?:^|\s)\d{1,2}\s*x(?:\s*de)?$")  # «10x de», com o valor no pedaço seguinte
DEPOIS_DA_PARCELA = re.compile(r"(?i)^(?:sem juros|com juros|no cart[aã]o|/\s*m[eê]s|por m[eê]s|mensais)\b")


def parece_nome(b):
    if len(b) < 6 or len(b) > 140 or PRECO_BR.search(b) or RUIDO_BLOCO.search(b) or "~" in b:
        return False
    return len(re.findall(r"[A-Za-zÀ-ÿ]{2,}", b)) >= 2 and sum(ch.isdigit() for ch in b) <= len(b) / 3


def sem_parcelas(dados):
    """Os dados da página sem o quadro das parcelas de cada produto: o preço de lá é o de uma parcela."""
    partes, de = [], 0
    for m in PARCELA_JSON.finditer(dados):
        if m.start() < de:
            continue
        aberto, fim = 0, m.end() - 1
        for fim in range(m.end() - 1, min(len(dados), m.end() + MAX_PARCELAS)):
            aberto += (dados[fim] in "[{") - (dados[fim] in "]}")
            if aberto <= 0:
                break
        partes.append(dados[de:m.start()])
        de = fim + 1
    return "".join(partes) + dados[de:]


def ofertas_json_embutido(html_txt):
    """Produtos nos dados que a página traz em <script> (Next, Nuxt, lojas próprias): nome e preço vizinhos."""
    out = []
    for sc in re.findall(r"(?is)<script\b(?![^>]*ld\+json)[^>]*>(.*?)</script[^>]*>", html_txt):
        if len(sc) < 50 or '"' not in sc:
            continue
        sc = sem_parcelas(sc)
        nomes = []
        for m in NOME_JSON.finditer(sc):
            try:
                n = json.loads('"' + m.group(1) + '"')
            except ValueError:
                n = m.group(1)
            n = text.texto(text.sem_tags(n), 120)
            if n and parece_nome(n):
                nomes.append((m.start(), m.end(), n))
        if not nomes:
            continue
        p1 = PRECO_JSON.search(sc)
        preco_antes = bool(p1 and p1.start() < nomes[0][0])  # {"price": "name": "..."}: o preço vem antes do nome
        for i, (ini, fim, n) in enumerate(nomes):
            if preco_antes:
                janela = sc[max(nomes[i - 1][1] if i else 0, ini - 800):ini]
            else:
                janela = sc[fim:min(nomes[i + 1][0] if i + 1 < len(nomes) else len(sc), fim + 800)]
            precos = []
            for p in PRECO_JSON.finditer(janela):
                bruto = p.group(2)
                v = float(bruto.replace(",", "."))
                if not re.search(r"[.,]", bruto) and p.group(1).lower() in ("sellingprice", "bestprice"):
                    v /= 100  # VTEX: em centavos
                if 0.5 <= v <= 20000:
                    precos.append(round(v, 2))
            if precos:
                lk = LINK_JSON.search(janela)
                link = None
                if lk:
                    link = lk.group(2).replace("\\/", "/")
                    if lk.group(1) == "linkText":
                        link = "/" + link.strip("/") + "/p"  # VTEX
                    elif not link.startswith(("http", "/")):
                        link = None  # um nome solto ("cafe-pilao") só vale no linkText da VTEX
                out.append(dict({"produto": n, "preco": min(precos)}, **({"link": link} if link else {})))
    return out


# O link do produto nos dados da página (o Abrir na loja vai direto nele, não na página de ofertas)
LINK_JSON = re.compile(r'"(url|link|href|productUrl|linkText)"\s*:\s*"((?:https?:|\\?/)[^"\s]{2,300}|[a-z0-9][a-z0-9-]{3,200})"')


def mesmo_produto(a, b):
    """Os dois nomes são do mesmo produto? Um tem todas as palavras do outro."""
    a, b = set(text.norm(a).split()), set(text.norm(b).split())
    menor = min(len(a), len(b))
    return a == b or menor > 1 and len(a & b) == menor


def link_do_produto(link, base):
    """O link do produto, completo, só no mesmo site da página e que não seja a própria página nem o início."""
    if not link or not base:
        return None
    try:
        u = urllib.parse.urljoin(base, link)
        su, sb = urllib.parse.urlsplit(u), urllib.parse.urlsplit(base)
    except ValueError:
        return None
    mesmo = su.netloc.lower().removeprefix("www.") == sb.netloc.lower().removeprefix("www.")
    if su.scheme not in ("http", "https") or not mesmo or su.path.strip("/") in ("", sb.path.strip("/")):
        return None
    return u


def blocos_da_pagina(html_txt):
    t = re.sub(r"(?is)<(script|style|noscript|svg|head|template)\b[^>]*>.*?</\1>", " ", html_txt)
    t = re.sub(r"(?is)<(del|s|strike)\b[^>]*>(.*?)</\1>", lambda m: " ~" + re.sub(r"<[^>]+>", " ", m.group(2)) + "~ ", t)
    partes = [" ".join(html_mod.unescape(x).split()) for x in re.split(r"<[^>]+>", t)]
    s = "\n".join(x for x in partes if x)
    s = re.sub(r"R\$\s*\n\s*", "R$ ", s)  # <span>R$</span><span>159</span><span>,90</span>
    s = re.sub(r"(\d)\s*\n\s*(,\d{2})", r"\1\2", s)
    return s.split("\n")


def ofertas_texto(html_txt):
    """Cartões de produto no texto da página: um nome de produto e, logo depois, o preço (o riscado é o preço "de")."""
    out, nome, precos = [], None, []

    def fecha():
        if nome and precos:
            atuais = [v for v, r in precos if not r] or [v for v, r in precos]
            riscados = [v for v, r in precos if r]
            p = min(atuais)
            normal = max(riscados) if riscados and max(riscados) > p else max(atuais) if max(atuais) > p else None
            out.append({"produto": nome, "preco": p, "preco_normal": normal})
    blocos = blocos_da_pagina(html_txt)
    for i, b in enumerate(blocos):
        m = PRECO_BR.search(b)
        if m:
            if PARCELA.search(b) or RUIDO_BLOCO.search(b) or VEZES.search(" ".join(blocos[max(0, i - 2):i])) or DEPOIS_DA_PARCELA.search(" ".join(blocos[i + 1:i + 2])):
                continue  # "3x de R$ 53,30", também em pedaços; "frete grátis acima de R$ 99,00"
            antes = b[:m.start()].strip(" -–:|~")
            if parece_nome(antes) and not re.match(r"(?i)^(de|por|ou|apenas|a partir)\b", antes):
                fecha()
                nome, precos = antes, []
            if nome:
                riscado = "~" in b or bool(re.match(r"(?i)^\W*de\b", b))
                precos += [(money.numero(x.group(1)), riscado) for x in PRECO_BR.finditer(b) if money.numero(x.group(1))]
            continue
        if parece_nome(b):
            if precos:
                fecha()
                nome, precos = b, []
            elif nome and (b[:1].islower() or re.match(r"(?i)^(c/|com\b|cx|caixa|cont[eé]m|embalagem|\d)", b)) and len(nome) + len(b) < 140:
                nome = nome + " " + b  # "Dipirona 500 mg" + "caixa com 10 comprimidos"
            else:
                nome = b
    fecha()
    return out


def ofertas_da_pagina(html_txt, base=None):
    """Produtos e preços que a página mostra, sem IA (com o link de cada um quando a página traz, a partir de base)."""
    certos = [{"produto": p["nome"], "preco": p["preco"], "link": p.get("url")} for p in catalog.produtos_publicados(html_txt)]
    out = list(certos)
    for le in (ofertas_json_embutido, ofertas_texto):  # o jeito de adivinhar, só com pouco publicado, e nunca no lugar do que a página publica
        if len(out) < 3:
            out += [o for o in le(html_txt) if not any(mesmo_produto(o["produto"], c["produto"]) for c in certos)]
    vistos, final = set(), []
    for o in out:
        k = text.norm(o["produto"])
        if k and k not in vistos and o.get("preco") and 0.5 <= o["preco"] <= 20000:
            vistos.add(k)
            item = {"produto": text.texto(o["produto"], 120), "preco": o["preco"], "preco_normal": o.get("preco_normal")}
            lk = link_do_produto(o.get("link"), base)
            if lk:
                item["link"] = lk
            final.append(item)
    return final[:300]


def le_pagina_ofertas(url, regras, forcar=False):
    """(ofertas, links para páginas de ofertas do mesmo site). Guardado por 12 horas. None se o robots.txt não deixa."""
    sp = urllib.parse.urlsplit(url)
    if regras and not robots.is_allowed(regras, (sp.path or "/") + (("?" + sp.query) if sp.query else "")):
        return None
    cache = data_files.ler_json(PAGINAS_OF, {}) or {}
    meio_dia = (datetime.now(timezone.utc) - timedelta(hours=12)).isoformat(timespec="seconds")
    g = cache.get(url)
    if g and g.get("em", "") >= meio_dia and not forcar and not page_browser.is_stale(g):
        return g.get("ofertas") or [], g.get("links") or []
    html_txt, nota = web.pagina_txt(url), {}
    ofs = ofertas_da_pagina(html_txt, url)
    if not ofs:  # os preços podem só aparecer num navegador
        pronta, nota = page_browser.read(url, html_txt)
        if pronta:
            html_txt, ofs = pronta, ofertas_da_pagina(pronta, url)
    datas = [dates.data_iso(m.group(1)) for m in re.finditer(r"(?i)v[aá]lid[oa]s?\b[^0-9<]{0,40}?(\d{1,2}/\d{1,2}/\d{2,4})", text.sem_tags(html_txt))]
    datas = [d for d in datas if d]
    if ofs and datas and max(datas) < dates.hoje_br():
        settings.log(f"ofertas de {url}: a página diz que valem até {max(datas)}, ficam de fora")
        ofs = []
    links = []
    for h in re.findall(r"""(?i)<a\b[^>]*href=["']([^"'#]+)""", html_txt):
        u = urllib.parse.urljoin(url, html_mod.unescape(h))
        su = urllib.parse.urlsplit(u)
        if su.netloc == sp.netloc and re.search(r"(?i)oferta|promo", su.path) and u.rstrip("/") != url.rstrip("/") and u not in links:
            links.append(u)
    velho = (datetime.now(timezone.utc) - timedelta(days=3)).isoformat(timespec="seconds")
    cache = {k: v for k, v in cache.items() if isinstance(v, dict) and v.get("em", "") >= velho}
    if nota is not None:
        cache[url] = {"em": dates.agora(), "ofertas": ofs, "links": links[:3], **nota}
        data_files.gravar_json(PAGINAS_OF, cache)
    return ofs, links[:3]


def ofertas_do_site(site, info, forcar=False):
    """Ofertas da página do site (a que o morador informou, ou a inicial) e da página de ofertas ligada a ela."""
    regras = info.get("regras") or []
    r = le_pagina_ofertas(site, regras, forcar)
    if r is None:
        return None, []
    ofs, links = r
    lidas = [site]
    if links and len(ofs) < 60:
        r2 = le_pagina_ofertas(links[0], regras, forcar)
        if r2:
            vistos = {text.norm(o["produto"]) for o in ofs}
            ofs = ofs + [o for o in r2[0] if text.norm(o["produto"]) not in vistos]
            lidas.append(links[0])
    return ofs, lidas


BUSCAS_SITE = ["/pesquisa?terms={}", "/busca?q={}", "/search?q={}", "/busca?termo={}", "/pesquisa?q={}", "/busca/{}",
               "/catalogsearch/result/?q={}", "/search?type=product&q={}", "/{}?_q={}&map=ft"]
MAX_SITES_BUSCA = 6
ITENS_BUSCA_SITE = 15


def busca_do_site(origem, info, termo, forcar=False):
    """Usa a busca do próprio site, nos endereços que o robots.txt deixa, e lê os produtos com preço do resultado.
    O endereço que funcionou fica guardado (info["busca"]); sem nenhum, tenta de novo na semana seguinte."""
    regras = info.get("regras") or []
    tpl = info.get("busca")
    semana = (datetime.now(timezone.utc) - timedelta(days=7)).isoformat(timespec="seconds")
    if tpl:
        tentar = [tpl]
    elif info.get("sem_busca", "") >= semana and not forcar:
        return []
    else:
        tentar = BUSCAS_SITE
    q, q2 = urllib.parse.quote(termo), match.termo_nucleo(termo)
    for t in tentar:
        caminho = t.replace("{}", q)
        if not robots.is_allowed(regras, caminho):
            continue
        try:
            html_txt = web.pagina_txt(origem + caminho)
        except Exception as e:  # noqa: BLE001
            # O endereço que funciona não abriu: é o site que não respondeu, não o item que ele não tem (o 404)
            if tpl and not (isinstance(e, urllib.error.HTTPError) and e.code in (404, 410)):
                raise
            continue
        todos = ofertas_da_pagina(html_txt, origem + caminho)
        vocabulary.aprende_nomes([o["produto"] for o in todos])
        ofs = [o for o, ok in zip(todos, match.casa_lista(termo, [o["produto"] for o in todos])) if ok]
        if not ofs and q2 and robots.is_allowed(regras, t.replace("{}", urllib.parse.quote(q2))):  # "álcool perfumado" → "álcool"
            try:
                html2 = web.pagina_txt(origem + t.replace("{}", urllib.parse.quote(q2)))
                todos2 = ofertas_da_pagina(html2, origem + t.replace("{}", urllib.parse.quote(q2)))
                vocabulary.aprende_nomes([o["produto"] for o in todos2])
                ofs = [o for o, ok in zip(todos2, match.casa_lista(termo, [o["produto"] for o in todos2])) if ok]
            except Exception:  # noqa: BLE001
                ofs = []
        if ofs:
            info["busca"] = t
            info.pop("sem_busca", None)
            return ofs
    if not tpl:
        info["sem_busca"] = dates.agora()
    return []


def buscas_dos_sites():
    """{loja: endereço da busca do site, com {} no lugar das palavras}, das lojas em que a busca do site funcionou
    no teste. O Abrir na loja de uma oferta sem o link do produto procura nela, em vez de no Google."""
    memo = data_files.ler_json(stores_direct.LOJAS_SITE, {}) or {}
    return {names.chave_loja(m["nome"]): o + m["busca"] for o, m in memo.items()
            if isinstance(m, dict) and m.get("nome") and isinstance(m.get("busca"), str) and "{}" in m["busca"] and text.url_ok(o)}


def busca_sites(cfg, itens=None, cats=None):
    """Itens da lista pela busca do próprio site das lojas onde ela funcionou no teste. Devolve [(categoria, parcial)]."""
    nomes = (itens or shopping_list.nomes_da_lista(cfg))[:ITENS_BUSCA_SITE]
    memo = data_files.ler_json(stores_direct.LOJAS_SITE, {}) or {}
    perto, mkts = search_prompts.lojas_perto_cat(cfg), search_prompts.mkts_marcados(cfg)
    out = []
    # A loja online que o Testar agora achou com busca no site, só com ela marcada
    for origem, m in [(o, m) for o, m in memo.items() if m.get("busca") and m.get("nome") and not (m.get("marketplace") and names.mkt_id(m["nome"]) not in mkts)][:MAX_SITES_BUSCA]:
        cat_id = "online" if m.get("marketplace") else search_prompts.categoria_da_loja(m["nome"], perto)  # fora do raio: loja que entrega
        if cats and cat_id not in cats:
            continue
        state.BUSCA["etapa"] = "busca do site · " + m["nome"]
        lista_bruta, erros, respondeu = [], 0, False
        for nome in nomes:
            if erros >= silent_stores.DESISTE:
                silent_stores._consultou(nome, m["nome"], False)
                continue
            try:
                ofs = [dict(o, _q=a) for a in vocabulary.alternativas(nome) for o in busca_do_site(origem, m, a)]  # "asa ou sobrecoxa": cada lado
                if not ofs and vocabulary.corrige_texto(nome):  # digitado errado: tenta como deve ser
                    ofs = [dict(o, _q=vocabulary.corrige_texto(nome)) for o in busca_do_site(origem, m, vocabulary.corrige_texto(nome))]
            except Exception as e:  # noqa: BLE001
                settings.log(f"busca do site de {m['nome']}: {e}")
                silent_stores._consultou(nome, m["nome"], False)
                erros += silent_stores._peso_erro(e)
                continue
            silent_stores._consultou(nome, m["nome"], True)
            erros, respondeu = 0, True
            time.sleep(0.4)  # devagar, para não pesar no site da loja
            cands = [{"nome": o["produto"], "preco": o["preco"], "de": o.get("preco_normal"), "tam": size.tamanho_nome(o["produto"]),
                      "link": o.get("link") or origem + (m.get("busca") or "").replace("{}", urllib.parse.quote(o["_q"]))} for o in ofs[:8]]
            if cands:
                ent, _ = search_direct.montar_item(nome, {m["nome"]: cands}, frete="carrinho" if cat_id == "online" else None)
                lista_bruta.append(ent)
        if nomes and (erros >= silent_stores.DESISTE or not respondeu):
            silent_stores._emudeceu(m["nome"])
        settings.log(f"busca do site de {m['nome']}: {len(lista_bruta)} de {len(nomes)} item(ns) com preço")
        if lista_bruta:
            lojas_b = [] if cat_id == "online" else [{"rede": m["nome"], "site": origem, "fontes": ["Site"]}]
            out.append(results.normalizar(cat_id, {"lojas": lojas_b, "cupons": [], "ofertas": [], "lista": lista_bruta, "_via": "site"},
                                  dict(cfg, lista=[{"produto": x} for x in nomes])))
    return out


def busca_paginas_ofertas(cfg, cats, ja, itens=None):
    """Lojas cuja página do site mostra os preços (achadas no teste do Encontrar lojas): itens da lista e ofertas, sem IA."""
    fontes = data_files.ler_json(price_test.SONDA_FILE, {}) or {}
    memo = data_files.ler_json(stores_direct.LOJAS_SITE, {}) or {}
    nomes = (itens or shopping_list.nomes_da_lista(cfg))[:40]
    pular = {text.norm(n) for v in ja.values() for n in v}
    out, n = [], 0
    for cat_id, por in fontes.items():
        if cats and cat_id not in cats:
            continue
        for k, st in (por or {}).items():
            if not isinstance(st, dict) or st.get("como") != "ofertas_site" or not text.url_ok(st.get("url")) or k in pular or n >= 8:
                continue
            n += 1
            nome, url = st.get("nome") or k, st["url"]
            state.BUSCA["etapa"] = "ofertas do site · " + nome
            try:
                ofs, _ = ofertas_do_site(url, memo.get(stores_direct.origem_de(url)) or {})
            except Exception as e:  # noqa: BLE001
                settings.log(f"ofertas do site de {nome}: {e}")
                silent_stores._emudeceu(nome, toda=True)
                continue
            if not ofs:
                continue
            lista = weekly.precos_por_oferta(ofs, nomes, set())
            marca = lambda x: dict(x, rede=nome, fonte=x.get("fonte") or url)  # noqa: E731
            bruto = {"_via": "site", "cupons": [],
                     "lojas": [{"rede": nome, "endereco": None, "distancia_km": None, "fontes": ["Site"]}],
                     "ofertas": [dict(o, rede=nome, preco_oferta=o["preco"], fonte=o.get("link") or url, encarte=True) for o in ofs[:20]],
                     "lista": [dict(it, precos=[marca(x) for x in it["precos"]], tamanhos=[marca(x) for x in it["tamanhos"]]) for it in lista]}
            out.append(results.normalizar(cat_id, bruto, dict(cfg, lista=[{"produto": x} for x in nomes])))
            settings.log(f"ofertas do site de {nome}: {len(ofs)} produto(s) na página, {len(lista)} item(ns) da lista")
    return out
