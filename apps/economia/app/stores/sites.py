"""O site de cada loja, pela IA e pela busca."""
import json
import os
import time
import urllib.request
from datetime import datetime, timedelta, timezone

from ai import requests_economia as requests, usage
from data import files as data_files
from helpers import dates, text_economia as text
from integrations import keys, postal_code, quotas, web
from services import options
import settings
from stores import direct as stores_direct, names, price_test

SITES_IA = os.path.join(settings.DATA, "sites_ia.json")


def instrucoes_sites(lojas, cidade, uf):
    itens = [f"{i}) {l['nome']}" + (f" ({l['endereco']})" if l.get("endereco") else "") for i, l in enumerate(lojas, 1)]
    onde = f"{cidade} ({uf})" if cidade else "a cidade do morador"
    return f"""Use a busca na web agora e ache o site oficial destas lojas de {onde}, no Brasil: {'; '.join(itens)}.
Para cada uma, o endereço do site da própria loja, de preferência a página de ofertas ou a loja online com preços. Não vale Instagram, Facebook, WhatsApp, iFood, Rappi, Google Maps, guias ou listas de empresas, nem marketplace. Se a loja não tiver site, null. Não invente.
Responda somente com um objeto JSON, sem texto antes ou depois: {{"lojas": [{{"n": 1, "site": "https://... ou null"}}]}}"""


BRAVE = os.environ.get("OFERTAS_BRAVE", "https://api.search.brave.com/res/v1/web/search")
# resultados que não são o site da própria loja
NAO_SITE = ("google.", "facebook.", "instagram.", "linkedin.", "youtube.", "tiktok.", "twitter.", "x.com", "wa.me", "whatsapp.",
            "ifood.", "rappi.", "mercadolivre.", "olx.", "shopee.", "amazon.", "magazineluiza.", "americanas.", "aliexpress.",
            "guiamais.", "apontador.", "telelistas.", "cnpj", "econodata.", "casadosdados.", "solutudo.", "cylex", "hotfrog.",
            "tiendeo.", "kimbino.", "seusfolhetos.", "portafolhetos.", "catalogosofertas.", "reclameaqui.", "yelp.", "tripadvisor.",
            "foursquare.", "wikipedia.", "indeed.", "glassdoor.", "infojobs.", "vagas.", "catho.", "jusbrasil.", "gov.br",
            "linktr.ee", "keepo.bio", "listamais.", "encontra", "brasilempresas", "empresasdobrasil", "consultasocio", "waze.")


def brave_chave():
    return str((keys.segredos().get("brave") or {}).get("key") or "").strip() or None


def brave_busca(q, chave, n=10):
    req = urllib.request.Request(BRAVE + "?" + urllib.parse.urlencode({"q": q, "country": "BR", "search_lang": "pt-br", "count": n}),
                                 headers={"Accept": "application/json", "X-Subscription-Token": chave})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            d = json.loads(web._le(r, 3_000_000).decode("utf-8") or "{}")
            lim, rem = quotas.brave_month_quota(r.headers)
        quotas.cota_contar("brave", limite=lim, restam=rem)
    except urllib.error.HTTPError as e:
        if e.code in (401, 403, 422):
            raise settings.ErroBusca(settings.com_motivo("O Brave recusou a chave. Confira em Mais › Configurações › Integrações › Mais fontes de preço.", f"erro {e.code}")) from e
        if e.code == 402:
            raise settings.ErroBusca("O crédito do mês no Brave acabou. Confira em api-dashboard.search.brave.com.") from e
        if e.code == 429:
            raise settings.ErroBusca("O Brave pediu para esperar: acabou o limite de buscas do plano. Tente de novo mais tarde.") from e
        raise settings.ErroBusca(settings.com_motivo("O Brave não respondeu. Tente de novo.", f"erro {e.code}")) from e
    return [x for x in ((d.get("web") or {}).get("results") or []) if isinstance(x, dict) and text.url_ok(x.get("url"))]


def site_pelo_brave(nome, cidade, chave):
    """O site da própria loja nos resultados do Brave: o primeiro que não é rede social, guia, marketplace nem site de
    encartes e que tem no endereço ou no título uma palavra do nome da loja."""
    gen = {"agropecuaria", "agropet", "agro", "veterinaria", "acougue", "padaria", "hortifruti", "comercio", "produtos",
           "drogaria", "farmacia", "supermercado", "mercado", "petshop", "center", "store", "brasil"} | set(text.norm(cidade).split())
    palavras = [w for w in names.chave_loja(nome).split() if len(w) >= 4 and w not in gen]
    if not palavras:
        return None  # nome só com palavras genéricas: o resultado seria um chute
    for x in brave_busca(f"{nome} {cidade}".strip(), chave):
        u = x["url"]
        host = urllib.parse.urlsplit(u).netloc.lower()
        if any(k in host for k in NAO_SITE) or not names.site_loja(u):
            continue
        onde = text.norm(u.replace(".", " ").replace("/", " ").replace("-", " ") + " " + str(x.get("title") or ""))
        if any(w in onde.split() or w in text.norm(host).replace(" ", "") for w in palavras):
            return u
    return None


def testar_brave():
    ch = brave_chave()
    if not ch:
        return {"ok": False, "msg": "Falta a chave do Brave."}
    try:
        r = brave_busca("supermercado site oficial", ch, n=3)
    except settings.ErroBusca as e:
        return {"ok": False, "msg": str(e)}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "msg": settings.com_motivo(settings.SEM_TESTAR, f"Brave: {e}")}
    c = quotas.cota_ler("brave")
    return dict({"ok": True, "msg": "Pronta: o EconomIA procura o site das lojas que o mapa não traz." if r else "O Brave aceitou a chave, mas não trouxe resultados."},
                **({"cota": c} if c else {}))


def sites_por_ia(cfg, lojas, forcar=False):
    """{nome normalizado: site} das lojas sem site no mapa. Primeiro a busca do Brave (sem IA, com chave em Integrações);
    o que faltar, pela busca na web da IA, numa pergunta só. Guardado 30 dias (também o "não tem")."""
    cache = data_files.ler_json(SITES_IA, {}) or {}
    mes = (datetime.now(timezone.utc) - timedelta(days=30)).isoformat(timespec="seconds")
    velho = lambda l: forcar or (cache.get(text.norm(l["nome"])) or {}).get("em", "") < mes  # noqa: E731
    mudou = False
    ch = brave_chave()
    if ch:
        cidade, _ = postal_code.cidade_do_cep(cfg.get("cep"), data_files.ler_json(settings.FOLHETOS, {}) or {})
        for l in [l for l in lojas if velho(l)][:15]:
            try:
                u = site_pelo_brave(l["nome"], cidade or "", ch)
            except settings.ErroBusca as e:
                settings.log(f"sites das lojas (Brave): {e}")
                break
            cache[text.norm(l["nome"])] = {"site": u, "em": dates.agora(), "via": "brave"}
            mudou = True
            settings.log(f"site de {l['nome']} pelo Brave: {u or 'não achei'}")
            time.sleep(1.1)  # a chave do plano grátis de antes: uma busca por segundo
    # a IA tenta as que ninguém achou ainda (ou que só o Brave procurou)
    falta = [l for l in lojas if velho(l) or (not (cache.get(text.norm(l["nome"])) or {}).get("site")
                                             and (cache.get(text.norm(l["nome"])) or {}).get("via") != "ia")][:15]
    if falta and options.ia_ligada(cfg):
        cidade, uf = postal_code.cidade_do_cep(cfg.get("cep"), data_files.ler_json(settings.FOLHETOS, {}) or {})
        try:
            r = requests.chamar_ai_task(usage.tarefa_ia("sites"), instrucoes_sites(falta, cidade or "", uf or ""), uso="busca")
        except settings.ErroBusca as e:
            settings.log(f"sites das lojas: {e}")
            r = None
        if isinstance(r, dict):
            resp = {int(x["n"]): x.get("site") for x in r.get("lojas") or [] if isinstance(x, dict) and str(x.get("n", "")).isdigit()}
            for i, l in enumerate(falta, 1):
                u = resp.get(i)
                cache[text.norm(l["nome"])] = {"site": u if text.url_ok(u) and names.site_loja(u) else None, "em": dates.agora(), "via": "ia"}
            mudou = True
            settings.log("sites das lojas pela IA: " + ", ".join(f"{l['nome']} → {cache[text.norm(l['nome'])]['site'] or 'sem site'}" for l in falta))
    if mudou:
        data_files.gravar_json(SITES_IA, cache)
    return {k: v["site"] for k, v in cache.items() if isinstance(v, dict) and v.get("site")}


def sem_site(l, nome, cidade, cfg):
    """A loja não tem site por nenhum caminho (informado, mapa, rede conhecida)?"""
    manual = next((a["site"] for a in ((cfg.get("lojas") or {}).get("adicionar") or [])
                   if isinstance(a, dict) and text.url_ok(a.get("site")) and names.mesma_loja(text.texto(a.get("nome"), 60).split(",")[0], nome)), None)
    return not (manual or names.site_loja(l.get("site")) or stores_direct.site_da_rede(nome, cidade))


def marca_fontes(categorias):
    """Põe em cada loja o resultado do último teste de preço (guardado à parte, sobrevive às buscas)."""
    fontes = data_files.ler_json(price_test.SONDA_FILE, {}) or {}
    for c in categorias:
        if not isinstance(c, dict):
            continue
        nomes = {r.get("id"): r.get("nome") for r in c.get("redes") or [] if isinstance(r, dict)}
        por_cat = fontes.get(c.get("id")) or {}
        if c.get("id") == "online":
            c["fontes_mkt"] = {k[4:]: v for k, v in por_cat.items() if k.startswith("mkt:") and isinstance(v, dict)}
        for l in c.get("lojas") or []:
            st = por_cat.get(text.norm(nomes.get(l.get("rede")) or ""))
            if st and st.get("como") == "instagram_novo" and l.get("instagram"):  # a busca já leu o post
                ate = l.get("instagram_ate")
                st = dict(st, como="instagram", passos=["✓ Encarte do Instagram lido pela IA" + (f", vale até {datetime.fromisoformat(ate).strftime('%d/%m')}." if ate else ".")])
            elif st and st.get("como") == "folheto_novo" and l.get("folheto"):
                ate = l.get("folheto_ate")
                st = dict(st, como="folheto", passos=["✓ Folheto da semana lido pela IA" + (f", vale até {datetime.fromisoformat(ate).strftime('%d/%m')}." if ate else ".")])
            if st:
                l["preco_fonte"] = st
                if st.get("site_url") and not names.site_loja(l.get("site")):  # site achado pela IA: a loja passa a mostrar
                    l["site"] = st["site_url"]
