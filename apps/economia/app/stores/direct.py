"""As lojas em que o próprio site responde com o preço (VTEX)."""
import os
import re
import time
import urllib.request
from datetime import datetime, timedelta, timezone

from ai import search_prompts
from data import files as data_files
from helpers import dates, money, text_economia as text
from integrations import postal_code, web
from matching import size, vocabulary
import settings
from stores import names, region
from shared import robots

# ---------- busca direta nas lojas: o próprio site responde com o preço da loja do CEP ----------
# Giassi e Angeloni usam a VTEX: /api/checkout/pub/regions diz qual loja atende o CEP e a busca do site
# (intelligent-search) devolve produto, preço e estoque dessa loja. Não precisa de login nem de IA.
LOJAS_DIRETAS = {
    "giassi": {"nome": "Giassi", "site": "https://www.giassi.com.br", "categoria": "mercados"},
    "angeloni": {"nome": "Angeloni", "site": "https://super.angeloni.com.br", "categoria": "mercados"},
}
VTEX_TESTE = os.environ.get("OFERTAS_VTEX_TESTE")  # só para testes: um servidor falso no lugar dos sites
_regioes = {}
_vendedores = {}  # Id da região -> os vendedores (sellers) que atendem o CEP, na ordem do site: o primeiro é a loja
VAZIAS_BUSCA = {"de", "da", "do", "das", "dos", "para", "com", "em", "e", "a", "o", "p", "c", "sem", "tipo", "ou"}
UNIDADE_NOME = re.compile(r"(\d+(?:[.,]\d+)?)\s*(ml|l|lt|litros?|kg|g|gr|un|und|unid|unidades?|m|metros?)\b", re.I)


VTEX_ACHADAS = {}  # lojas cadastradas ou achadas pela busca com site VTEX que permite consulta automática
LOJAS_SITE = os.path.join(settings.DATA, "lojas_site.json")
CAMINHOS_VTEX = ("/api/checkout/pub/regions", "/api/io/_v/api/intelligent-search/product_search/")


def todas_diretas():
    out = {k: dict(v, fixa=True) for k, v in LOJAS_DIRETAS.items()}
    for k, v in VTEX_ACHADAS.items():
        out.setdefault(k, v)
    return out


def nome_direta(nome):
    """Nome de uma loja com busca direta escrito do jeito dela (Giassi Supermercados → Giassi)."""
    n = text.norm(nome).replace(" ", "")
    for k, loja in todas_diretas().items():
        if n.startswith(k.replace("-", "")):
            return loja["nome"]
    return nome


def site_direta(chave):
    return VTEX_TESTE.rstrip("/") + "/" + chave if VTEX_TESTE else (todas_diretas().get(chave) or {}).get("site")


def origem_de(u):
    if VTEX_TESTE and u.startswith(VTEX_TESTE):  # nos testes cada loja é uma pasta do servidor falso
        return VTEX_TESTE.rstrip("/") + "/" + u[len(VTEX_TESTE):].strip("/").split("/")[0]
    sp = urllib.parse.urlsplit(u)
    return f"{sp.scheme}://{sp.netloc}".lower()


def testa_site(origem, cep):
    """O site é uma loja VTEX que permite consulta automática? Primeiro lê o robots.txt; só consulta se ele deixar."""
    res = {"vtex": False, "permite": False, "em": dates.agora()}
    try:
        txt = web.pagina_txt(origem + "/robots.txt")
    except urllib.error.HTTPError as e:
        txt = "" if e.code == 404 else None
        if txt is None:
            res["erro"] = (f"recusou o acesso de programas (erro {e.code})" if e.code in (401, 403, 429)
                           else f"respondeu com erro {e.code}")
            res["bloqueio"] = e.code in (401, 403, 429)
    except Exception as e:  # noqa: BLE001
        txt = None
        r = getattr(e, "reason", None) or e
        bruto = f"{type(r).__name__}: {r}"[:140]
        t = bruto.lower()
        res["detalhe"] = bruto
        if "timed out" in t or "timeout" in t:
            res["erro"] = "demorou demais para responder"
        elif any(x in t for x in ("remotedisconnected", "closed connection", "connection reset", "connectionreset",
                                  "connection aborted", "eof occurred", "unexpected_eof", "incompleteread")):
            res["erro"] = "fechou a conexão sem responder ao EconomIA. No navegador ele abre: é a proteção do site contra acesso de programas"
            res["bloqueio"] = True
        elif "ssl" in t or "certificate" in t:
            res["erro"] = "teve erro de conexão segura"
        elif "name or service" in t or "getaddrinfo" in t or "nodename" in t:
            res["erro"] = "não foi encontrado"
        else:
            res["erro"] = "não respondeu"
    if txt is None:
        res["em"] = (datetime.now(timezone.utc) - timedelta(days=6)).isoformat(timespec="seconds")  # sem resposta: tenta amanhã
        res["sem_resposta"] = True
        return res
    regras = robots.parse_rules(txt)
    res["regras"] = regras[:80]
    res["sitemaps"] = [u for u in re.findall(r"(?im)^\s*sitemap:\s*(\S+)", txt) if text.url_ok(u)][:6]
    res["paginas"] = robots.is_allowed(regras, "/")
    res["permite"] = all(robots.is_allowed(regras, c) for c in CAMINHOS_VTEX)
    if res["permite"]:
        try:
            res["vtex"] = isinstance(web.http_json(origem + "/api/checkout/pub/regions?country=BRA&postalCode=" + re.sub(r"\D", "", str(cep or "")), timeout=10), list)
        except Exception:  # noqa: BLE001
            pass
    return res


SITES_REDES = {
    "raia": "https://www.drogaraia.com.br", "drogasil": "https://www.drogasil.com.br", "pague menos": "https://www.paguemenos.com.br",
    "nissei": "https://www.farmaciasnissei.com.br", "panvel": "https://www.panvel.com", "catarinense": "https://www.drogariacatarinense.com.br",
    "sao joao": "https://www.saojoaofarmacias.com.br", "cobasi": "https://www.cobasi.com.br", "petz": "https://www.petz.com.br",
    "bistek": "https://www.bistek.com.br", "fort": "https://www.fortatacadista.com.br", "atacadao": "https://www.atacadao.com.br",
    "giassi": "https://www.giassi.com.br", "angeloni": "https://super.angeloni.com.br",
    "farmasesi": "https://www.farmasesi.com.br", "sesi": "https://www.farmasesi.com.br",
}
# redes de farmácia cujo nome no mapa costuma vir com a filial depois ("FarmaSesi - Centro", "Droga Raia Centro")
SITES_COM_FILIAL = {"raia", "drogasil", "pague menos", "nissei", "panvel", "catarinense", "sao joao", "farmasesi", "sesi"}


def site_da_rede(nome, cidade=""):
    """Site de rede conhecida pelo nome ("Atacadão Exemplópolis" → atacadao.com.br; "Atacadão Dia a Dia" não é a mesma rede)."""
    tira = set(text.norm(cidade or "").split())
    k = " ".join(w for w in names.chave_loja(nome).split() if w not in tira)
    if k in SITES_REDES:
        return SITES_REDES[k]
    return next((SITES_REDES[r] for r in SITES_COM_FILIAL if k.startswith(r + " ")), None)


def candidatos_site(cfg):
    """Sites das lojas cadastradas e das achadas pela última busca: {origem: (nome, categoria)}."""
    out = {}
    for a in ((cfg.get("lojas") or {}).get("adicionar") or []):
        if isinstance(a, dict) and text.url_ok(a.get("site")) and a.get("categoria") in ("mercados", "farmacias", "petshops") and text.texto(a.get("nome"), 60):
            out[origem_de(a["site"])] = (text.texto(a["nome"], 60).split(",")[0].strip(), a["categoria"])
    try:
        cidade = postal_code.cidade_da_casa(cfg)
    except Exception:  # noqa: BLE001
        cidade = ""
    for c in (data_files.ler_json(settings.OFERTAS, {}) or {}).get("categorias") or []:
        if not isinstance(c, dict) or c.get("id") not in ("mercados", "farmacias", "petshops"):
            continue
        nomes = {r.get("id"): r.get("nome") for r in c.get("redes") or [] if isinstance(r, dict)}
        for l in c.get("lojas") or []:
            if not isinstance(l, dict) or not nomes.get(l.get("rede")) or "folheto" in l:
                continue
            site = l.get("site") if text.url_ok(l.get("site")) else site_da_rede(nomes[l["rede"]], cidade)
            if site:
                out.setdefault(origem_de(site), (nomes[l["rede"]], c["id"]))
    of = data_files.ler_json(settings.OFERTAS, {}) or {}
    links = {}
    for i in of.get("lista") or []:
        for rid, u in ((i.get("links") or {}).items() if isinstance(i, dict) else []):
            links.setdefault(rid, u)
    for c in of.get("categorias") or []:
        if not isinstance(c, dict) or c.get("id") != "online":
            continue
        for o in c.get("ofertas") or []:
            if isinstance(o, dict) and o.get("fonte"):
                links.setdefault(o.get("rede"), o["fonte"])
        nomes = {r.get("id"): r.get("nome") for r in c.get("redes") or [] if isinstance(r, dict)}
        for l in c.get("lojas") or []:
            rid = l.get("rede") if isinstance(l, dict) else None
            if l.get("regional") and nomes.get(rid) and text.url_ok(links.get(rid)):
                out.setdefault(origem_de(links[rid]), (nomes[rid], "online"))
    # Os mercados da região que o site diz que entregam no CEP (fora do raio: entram como Online)
    for m in region.regiao_guardada(cfg):
        if (m.get("entrega") or {}).get("atende") and text.url_ok(m.get("site")):
            out.setdefault(origem_de(m["site"]), (m["nome"], "online"))
    fixas = {origem_de(v["site"]) for v in LOJAS_DIRETAS.values()} | {"https://www.kimbino.com.br", "https://seusfolhetos.com.br"}
    return {o: v for o, v in out.items() if o not in fixas}


def atualiza_diretas(cfg, max_novas=6):
    """Testa o site das lojas (uma vez por semana cada) e liga a busca direta nas que são VTEX e permitem consulta."""
    memo = data_files.ler_json(LOJAS_SITE, {}) or {}
    semana = (datetime.now(timezone.utc) - timedelta(days=7)).isoformat(timespec="seconds")
    novas = 0
    for o, (nome, cat) in candidatos_site(cfg).items():
        m = memo.get(o)
        if m and m.get("em", "") >= semana:
            m.update({"nome": nome, "categoria": cat})
            continue
        if novas >= max_novas:
            continue
        novas += 1
        memo[o] = dict(testa_site(o, cfg.get("cep")), nome=nome, categoria=cat)
        settings.log(f"site de {nome}: " + (f"sem resposta ({memo[o].get('detalhe') or memo[o].get('erro')}), tento de novo amanhã" if memo[o].get("sem_resposta") else "busca direta ligada" if memo[o]["vtex"] else
                                   "não deixa programas usarem a busca do site" + (", mas deixa abrir as páginas de produto" if memo[o].get("paginas") else "")
                                   if not memo[o]["permite"] else "sem busca direta"))
    if novas:
        data_files.gravar_json(LOJAS_SITE, memo)
    VTEX_ACHADAS.clear()
    mkts = search_prompts.mkts_marcados(cfg)
    for o, m in memo.items():
        if m.get("marketplace") and names.mkt_id(m.get("nome") or "") not in mkts:
            continue  # A loja online que o Testar agora achou, só com ela marcada
        if m.get("vtex") and m.get("permite") and m.get("nome"):
            VTEX_ACHADAS[text.slug(m["nome"], 30)] = {"nome": m["nome"], "site": o, "categoria": m.get("categoria") or "mercados"}
    return memo


def regiao_direta(chave, cep):
    """(id da região, nome da loja) que atende o CEP; (None, None) se a loja não entrega nele."""
    cep = re.sub(r"\D", "", str(cep or ""))
    k = (chave, cep)
    if k in _regioes and time.time() - _regioes[k][2] < 6 * 3600:
        return _regioes[k][:2]
    d = web.http_json(site_direta(chave) + "/api/checkout/pub/regions?country=BRA&postalCode=" + cep)
    r = d[0] if isinstance(d, list) and d else {}
    vend = (r.get("sellers") or [{}])[0] if r.get("sellers") else {}
    nome = str(vend.get("name") or "").strip()
    if re.fullmatch(r"[a-z]+\d*", nome):  # "giassi01": código, não nome de loja
        nome = ""
    val = (r.get("id") if vend else None, nome)
    _regioes[k] = (*val, time.time())
    if val[0]:
        _vendedores[val[0]] = [str(v.get("id") or "") for v in r["sellers"] if isinstance(v, dict)]
    return val


def secao_vtex(prod):
    """A seção onde a loja cadastrou o produto, do nível mais fundo: ("acougue/aves/frango", "Frango"), ou ("", "")."""
    cats = [str(c) for c in (prod.get("categories") or []) if str(c).strip("/ ")]
    if not cats:
        return "", ""
    fundo = [x.strip() for x in max(cats, key=lambda c: c.strip("/").count("/")).strip("/").split("/") if x.strip()]
    return "/".join(text.norm(x) for x in fundo), fundo[-1]


def mesma_secao(a, b):
    """Uma seção dentro da outra (Açougue ⊃ Açougue › Aves) conta como a mesma; seções irmãs não."""
    return a == b or a.startswith(b + "/") or b.startswith(a + "/")


def oferta_da_loja(chave, it, regiao=None):
    """(a oferta com estoque, quem vende). Vale a da própria loja: a que atende o CEP, o vendedor 1 ou um com o nome dela; depois, outra que atende o
    CEP. Sem a loja entre os vendedores, a que o site mostra (sellerDefault) ou a mais barata, dizendo de quem é. (None, ""): a loja não tem."""
    vs = [v for v in it.get("sellers") or [] if isinstance(v, dict)]
    cod, da_regiao = lambda v: str(v.get("sellerId") or ""), _vendedores.get(regiao) or []
    junto = lambda t: text.norm(str(t or "")).replace(" ", "").replace("-", "")  # noqa: E731
    nomes = {n for n in (junto(chave), junto((todas_diretas().get(chave) or {}).get("nome"))) if len(n) > 2}
    dela = [v for v in vs if cod(v) in ["1", *da_regiao[:1]] or any(n in junto(v.get(k)) for n in nomes for k in ("sellerId", "sellerName"))]
    grupos = [[v for v in vs if cod(v) in da_regiao[:1]], dela, [v for v in vs if cod(v) in da_regiao]]
    if not dela:
        grupos += [[v for v in vs if v.get("sellerDefault") is True], vs]
    for g in grupos:
        tem = [v for v in g if money.numero((v.get("commertialOffer") or {}).get("Price")) and (v["commertialOffer"].get("AvailableQuantity") or 0) > 0]
        if tem:
            v = min(tem, key=lambda x: money.numero(x["commertialOffer"].get("Price")))
            quem = "" if v in dela else str(v.get("sellerName") or "").strip()
            return v["commertialOffer"], "" if re.fullmatch(r"[a-z]*\d*", quem) else quem[:24]  # "loja78": código, não nome
    return None, ""


def busca_vtex(chave, termo, regiao, count=12, facetas=None):
    params = {"query": termo, "count": count, "locale": "pt-BR"}
    if regiao:
        params["regionId"] = regiao
    caminho = (facetas.strip("/") + "/") if facetas else ""
    d = web.http_json(site_direta(chave) + "/api/io/_v/api/intelligent-search/product_search/" + caminho + "?" + urllib.parse.urlencode(params)) or {}
    out = []
    for prod in d.get("products") or []:
        nome = str(prod.get("productName") or "").strip()
        if not nome or "+" in nome or text.norm(nome).startswith("kit "):
            continue
        busca_em = " ".join([nome, str(prod.get("brand") or ""), *[str(c) for c in prod.get("categories") or []][:4]])
        vocabulary.aprende_nomes([nome], [prod.get("brand") or ""])
        for it in (prod.get("items") or [])[:1]:
            o, quem = oferta_da_loja(chave, it, regiao)
            if not o:
                continue
            preco, de = money.numero(o.get("Price")), money.numero(o.get("ListPrice"))
            tam = size.tamanho_nome(nome)
            # produto vendido por peso ou volume: a VTEX dá o preço por kg (ou litro) e o unitMultiplier diz quanto vem
            # na embalagem ("Sobrecoxa 2,3 kg": R$ 14,98/kg × 2,3 = R$ 34,45 a bandeja)
            un, mult = str(it.get("measurementUnit") or "").strip().lower(), money.numero(it.get("unitMultiplier")) or 1
            if un in money.UNIDADES and money.UNIDADES[un][0] in ("kg", "L") and mult and abs(mult - 1) > 0.001:
                preco = round(preco * mult, 2)
                de = round(de * mult, 2) if de else de
                tam = money.medida(mult, un) or tam
            elif not tam and un in money.UNIDADES and money.UNIDADES[un][0] in ("kg", "L"):
                tam = money.medida(1, un)
            marca = text.texto(prod.get("brand"), 30) or ""
            curto = (marca + " " + search_prompts.fmt_base({"quantidade": tam[0], "unidade": tam[1]})) if marca and tam else nome[:60]
            if quem:
                curto = f"{curto[:60 - 14 - len(quem)]}, vendido por {quem}"
            sec, sec_nome = secao_vtex(prod)
            img = next((str(x.get("imageUrl") or "") for x in it.get("images") or [] if isinstance(x, dict)), "")
            out.append({"nome": nome, "curto": curto, "busca_em": busca_em, "preco": preco, "de": de if de and de > preco + 0.004 else None, "tam": tam,
                        "ean": str(it.get("ean") or ""), "secao": sec, "secao_nome": sec_nome, "marca": marca,
                        **({"foto": img[:500]} if text.url_ok(img) else {}),
                        "link": str((todas_diretas().get(chave) or {}).get("site") or "") + str(prod.get("link") or "")})
    return out


def lojas_diretas_status(cfg):
    out = []
    memo = atualiza_diretas(cfg, 0)
    for k, loja in todas_diretas().items():
        try:
            reg, nome = regiao_direta(k, cfg.get("cep"))
            out.append({"id": k, "nome": loja["nome"], "atende": bool(reg), "loja": nome, "fixa": bool(loja.get("fixa"))})
        except Exception as e:  # noqa: BLE001
            out.append({"id": k, "nome": loja["nome"], "atende": None, "erro": str(e)[:120]})
    pag = sorted(m["nome"] for m in memo.values() if m.get("nome") and m.get("paginas") and not (m.get("vtex") and m.get("permite")))
    return out + [{"id": text.slug(n, 30), "nome": n, "atende": None, "paginas": True} for n in pag[:8]]
