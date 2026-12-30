"""O SerpApi: Amazon, Google Shopping e Mercado Livre."""
import json
import os
import re
import time
import urllib.request

from ai import search_prompts
from data import files as data_files
from helpers import dates, money, text_economia as text
from integrations import aliexpress, keys, shopee, store_rating, web
from matching import item_name, size
from search import direct as search_direct, results, silent_stores
from services import shopping_list
import settings
import state
from stores import names, store_list
from shared import mercado_livre_condition, safe_files

# O SerpApi (Amazon Brasil, Google Shopping Brasil e Mercado Livre): preços pela API, sem IA. A chave fica em /data/segredos.json, com as
# opções amazon, shopping (padrão True) e ml (serpapi_ml_opcao). Os resultados ficam guardados por 12 h, para economizar buscas do plano
# grátis.
SERPAPI_CACHE = os.path.join(settings.DATA, "serpapi_cache.json")
SERPAPI_TTL = 12 * 3600
SERPAPI_MAX_CACHE = 300


SERPAPI_MUDO = "O SerpApi não respondeu. Tente de novo."
ML_NOT_SEPARATED = "O Mercado Livre não separou os produtos novos dos usados: os preços dele ficam de fora hoje."


class ErroSerpApi(Exception):
    pass


def serpapi_conf():
    s = keys.segredos().get("serpapi")
    return s if isinstance(s, dict) else {}


def serpapi_chave():
    return str(serpapi_conf().get("key") or "").strip() or None


def _serpapi_completa(c):
    """A conta do mês com as usadas e o que resta, uma pela outra quando o SerpApi só diz uma. Sem como saber as duas, None:
    a tela conta com elas e diria «restam 0»."""
    if not isinstance(c, dict) or not c.get("mes"):
        return None
    mes, usadas, restam = c["mes"], c.get("usadas"), c.get("restam")
    if usadas is None and restam is None:
        return None
    return {**c, "usadas": max(0, mes - restam) if usadas is None else usadas, "restam": max(0, mes - usadas) if restam is None else restam}


def serpapi_estado():
    s = serpapi_conf()
    tem = bool(str(s.get("key") or "").strip())
    cota = _serpapi_completa((data_files.ler_json(SERPAPI_CACHE, {}) or {}).get("_conta")) if tem else None
    out = {"tem_chave": tem, "amazon": s.get("amazon") is not False, "shopping": s.get("shopping") is not False, "ml": serpapi_ml_opcao(s),
           **keys.recusa_da_chave("serpapi")}
    if cota:
        out["cota"] = cota
    return out


def serpapi_amazon_ligada(cfg):
    """Com a chave do SerpApi, a opção Amazon ligada e a Amazon marcada em Mais › Lojas › Online."""
    return bool(serpapi_chave()) and serpapi_conf().get("amazon") is not False and "amazon" in search_prompts.mkts_marcados(cfg)


def serpapi_shopping_ligado(cfg=None):
    """Com a chave do SerpApi e a opção Google Shopping ligada."""
    return bool(serpapi_chave()) and serpapi_conf().get("shopping") is not False


def serpapi_ml_opcao(s=None):
    """A chave do Mercado Livre no cartão do SerpApi. Quem não mexeu nela começa com ela ligada só com a Amazon e o
    Google Shopping ligados: quem desligou um dos dois está poupando as buscas do plano, e esta gasta mais uma por item."""
    s = serpapi_conf() if s is None else s
    ml = s.get("ml")
    return ml if isinstance(ml, bool) else s.get("amazon") is not False and s.get("shopping") is not False


def serpapi_ml_ligado(cfg):
    """Com a chave do SerpApi, a opção Mercado Livre ligada e o Mercado Livre marcado em Mais › Lojas › Online."""
    return bool(serpapi_chave()) and serpapi_ml_opcao() and "mercadolivre" in search_prompts.mkts_marcados(cfg)


def serpapi_cep(cfg):
    d = re.sub(r"\D", "", str((cfg or {}).get("cep") or ""))
    return f"{d[:5]}-{d[5:]}" if len(d) == 8 else None


def serpapi_pede(url, params):
    req = urllib.request.Request(url + "?" + urllib.parse.urlencode(params),
                                 headers={"Accept": "application/json", "User-Agent": "EconomIA"})
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            d = json.loads(web._le(r, 4_000_000).decode("utf-8") or "{}")
        silent_stores._nova_consulta["rede"] = True
    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            raise ErroSerpApi("O SerpApi recusou a chave. Confira em serpapi.com.") from e
        if e.code == 429:
            raise ErroSerpApi("Acabou o limite de buscas do SerpApi por agora. Tente de novo mais tarde.") from e
        raise ErroSerpApi(settings.com_motivo(SERPAPI_MUDO, f"erro {e.code}")) from e
    except (urllib.error.URLError, OSError, ValueError) as e:
        raise ErroSerpApi(settings.com_motivo(SERPAPI_MUDO, e)) from e
    d = d if isinstance(d, dict) else {}
    erro = str(d.get("error") or "").strip()
    if re.search(r"hasn.t returned any results", erro, re.I):  # Respondeu, e não tem nada: não é a consulta recusada
        return {k: v for k, v in d.items() if k != "error"}
    if erro:
        lo = erro.lower()
        if "invalid api key" in lo or "api key" in lo:
            raise ErroSerpApi("O SerpApi recusou a chave. Confira em serpapi.com.")
        if "run out" in lo or "exceeded" in lo or "limit" in lo:
            raise ErroSerpApi("Acabou o limite de buscas do SerpApi por agora. Tente de novo mais tarde.")
        raise ErroSerpApi(settings.com_motivo("O SerpApi recusou a consulta. Veja o motivo no Registro do EconomIA.", erro))
    return d


def serpapi_conta():
    chave = serpapi_chave()
    if not chave:
        raise ErroSerpApi("Falta a chave do SerpApi em Mais › Configurações › Integrações › Mais fontes de preço.")
    d = serpapi_pede(settings.SERPAPI_CONTA, {"api_key": chave})
    restam = money.inteiro(d.get("total_searches_left"))
    if restam is None:
        restam = money.inteiro(d.get("plan_searches_left"))
    mes = money.inteiro(d.get("searches_per_month"))
    usadas = money.inteiro(d.get("this_month_usage"))
    cota = {"usadas": usadas, "restam": restam, "mes": mes, "renova": dates.data_ok(d.get("plan_renewal_date"))}
    completa = _serpapi_completa(cota)
    if completa:
        cota = completa
        with safe_files.trava(SERPAPI_CACHE):
            data_files.gravar_json(SERPAPI_CACHE, dict(data_files.ler_json(SERPAPI_CACHE, {}) or {}, _conta=cota))
    return cota


def serpapi_busca(params, cache_key=None):
    chave = serpapi_chave()
    if not chave:
        raise ErroSerpApi("Falta a chave do SerpApi em Mais › Configurações › Integrações › Mais fontes de preço.")
    agora_ts = time.time()
    cache = data_files.ler_json(SERPAPI_CACHE, {}) or {}
    if cache_key and isinstance(cache.get(cache_key), dict) and agora_ts - float(cache[cache_key].get("em") or 0) < SERPAPI_TTL:
        return cache[cache_key].get("dados") or {}
    d = serpapi_pede(settings.SERPAPI_API, dict(params, api_key=chave))
    # A nota da loja e o Testar agora perguntam no meio de uma busca: relê, para não apagar o que a outra guardou enquanto esta esperava
    with safe_files.trava(SERPAPI_CACHE):
        _serpapi_guarda(cache_key, d)
    return d


def _serpapi_guarda(cache_key, d):
    """A resposta de uma consulta e a conta do mês (chame com a trava do arquivo)."""
    cache = data_files.ler_json(SERPAPI_CACHE, {}) or {}
    conta = cache.get("_conta") if isinstance(cache.get("_conta"), dict) else None
    if conta and conta.get("mes"):
        conta["usadas"] = int(conta.get("usadas") or 0) + 1
        if conta.get("restam") is not None:
            conta["restam"] = max(0, int(conta["restam"]) - 1)
    if cache_key:
        cache[cache_key] = {"em": int(time.time()), "dados": d}
        itens_c = [(k, v) for k, v in cache.items() if k != "_conta"]
        if len(itens_c) > SERPAPI_MAX_CACHE:
            itens_c = sorted(itens_c, key=lambda kv: float((kv[1] or {}).get("em") or 0))[-SERPAPI_MAX_CACHE:]
            cache = dict(itens_c)
            if conta:
                cache["_conta"] = conta
        data_files.gravar_json(SERPAPI_CACHE, cache)
    elif conta:
        data_files.gravar_json(SERPAPI_CACHE, cache)


FRETE_GRATIS = ("frete gratis", "entrega gratis", "envio gratis", "frete gratuito", "entrega gratuita", "envio gratuito", "free delivery", "free shipping")
FRETE_CONDICAO = ("acima de", "a partir de r ", "pedidos de", "compras de", "primeira compra", "primeiro pedido", "devolu", "retir", " on ", " over ")
FRETE_MINIMO = re.compile(r"(acima de|a partir de|over|(?:pedidos|compras) de)\s*r\$\s*[\d.,]+")  # este R$ é o da compra mínima, não o do frete


def _frete_serpapi(entrega, prime=False, tem_prime=False, gratis=FRETE_GRATIS):
    """0 (grátis), o valor do frete ou "carrinho" (só se vê no carrinho). O grátis com condição («em pedidos acima de R$ 79», «na primeira compra») é
    "carrinho": os R$ 79 entravam como se fossem o frete."""
    if prime and tem_prime:
        return 0
    txt = " ".join(str(x) for x in entrega) if isinstance(entrega, list) else str(entrega or "")
    n = text.norm(txt)
    if any(k in n for k in gratis):
        return "carrinho" if any(c in f"{n} " for c in FRETE_CONDICAO) else 0
    m = re.search(r"r\$\s*([\d.,]+)", FRETE_MINIMO.sub(" ", txt.lower()))
    if m and money.numero(m.group(1)):
        return money.numero(m.group(1))
    return "carrinho"


def serpapi_amazon_produtos(termo, cep=None):
    params = {"engine": "amazon", "amazon_domain": "amazon.com.br", "language": "pt_BR", "k": str(termo)[:80]}
    if cep:
        params["delivery_zip"] = cep
    d = serpapi_busca(params, cache_key=f"amazon|{text.norm(termo)}|{cep or ''}")
    return [x for x in (d.get("organic_results") or []) if isinstance(x, dict)]


def _api_parou(e, nomes, i, fonte, serv="serpapi"):
    """O erro na consulta do item i: anota que a fonte não respondeu por ele e diz se a busca para aqui (a chave recusada, o limite acabado,
    sem resposta). Parando, os itens que faltavam também ficam sem resposta, e o preço de antes deles continua."""
    settings.log(f"{serv} {'' if fonte == keys.SERVICOS[serv][2:] else fonte + ' '}'{nomes[i]}': {e}")
    keys.anota_recusa(serv, {"ok": False, "msg": str(e)})
    para = not str(e).startswith(keys.SERVICOS[serv] + " recusou a consulta")
    for n in nomes[i:] if para else nomes[i:i + 1]:
        silent_stores._procurou(n, fonte, "falhou")
    return para


def _api_veio(serv, n):
    """Veio preço: a chave que um teste de antes deu como recusada voltou a valer."""
    if n:
        keys.anota_recusa(serv, {"ok": True})


def _busca_serpapi_loja(cfg, nomes, loja, achados):
    """Uma consulta por item numa loja só, a Amazon ou o Mercado Livre. achados(cfg, item): [{"nome", "preco", "de", "link",
    "frete", "nota"}]; ficam os com nome e preço, as palavras do item e a nota de 4 para cima. Devolve [(categoria, parcial)]."""
    lista_bruta, ofertas_brutas, n = [], [], 0
    for i, nome in enumerate(nomes):
        try:
            vieram = list(achados(cfg, nome))
        except ErroSerpApi as e:
            if _api_parou(e, nomes, i, loja):
                break
            continue
        cands = []
        for x in vieram:
            pn, preco, de = str(x["nome"] or "").strip(), x["preco"], x["de"]
            if not pn or not preco or (x["nota"] is not None and x["nota"] < 4.0) or not item_name.combina(nome, pn):
                continue
            cands.append({"nome": pn[:80], "preco": preco, "de": de if de and de > preco else None, "tam": size.tamanho_nome(pn),
                          "link": x["link"], "frete": x["frete"]})
        silent_stores._procurou(nome, loja, "achou" if cands else "nada")
        if cands:
            n += 1
            ent, ofs = search_direct.montar_item(nome, {loja: cands}, frete="carrinho")
            lista_bruta.append(ent)
            ofertas_brutas += ofs
    settings.log(f"serpapi {loja}: {n} de {len(nomes)} item(ns) com preço")
    _api_veio("serpapi", n)
    if not lista_bruta:
        return []
    cat, parcial = results.normalizar("online", {"lojas": [], "cupons": [], "ofertas": ofertas_brutas, "lista": lista_bruta, "_via": "api"},
                              dict(cfg, lista=[{"produto": x} for x in nomes]))
    return [(cat, parcial)]


def _achados_amazon(cfg, nome):
    tem_prime = "prime" in ((cfg.get("online") or {}).get("assinaturas") or [])
    for x in serpapi_amazon_produtos(nome, serpapi_cep(cfg)):
        asin = re.sub(r"[^A-Za-z0-9]", "", str(x.get("asin") or ""))[:16]
        yield {"nome": x.get("title"), "preco": money.numero(x.get("extracted_price")) or money.numero(x.get("price")), "de": money.numero(x.get("extracted_old_price")),
               "nota": money.numero(x.get("rating")), "frete": _frete_serpapi(x.get("delivery"), bool(x.get("prime")), tem_prime),
               "link": text.fonte_ok(x.get("link_clean") or (f"https://www.amazon.com.br/dp/{asin}/" if len(asin) == 10 else x.get("link")))}


def busca_serpapi_amazon(cfg, itens=None):
    """Preço de cada item da lista na Amazon Brasil, pelo SerpApi. Devolve [(categoria, parcial)]."""
    nomes = itens or shopping_list.nomes_da_lista(cfg)
    if not nomes or not serpapi_amazon_ligada(cfg):
        return []
    state.BUSCA["etapa"] = "preços na Amazon"
    return _busca_serpapi_loja(cfg, nomes, "Amazon", _achados_amazon)


def _ml_search(params):
    kept = f"ml|{params['filters']}|{text.norm(params['q'])}" if "filters" in params else None
    return serpapi_busca({"engine": "mercado_libre", **params}, cache_key=kept)


ML_CONDITIONS = mercado_livre_condition.Conditions(os.path.join(settings.DATA, "mercado_livre_condicao.json"), _ml_search)


def serpapi_ml_produtos(termo):
    """Os anúncios do Mercado Livre, só de produto novo (o filtro é o do próprio site)."""
    try:
        d = ML_CONDITIONS.ask(mercado_livre_condition.NEW, str(termo)[:80])
    except mercado_livre_condition.NotSeparated as e:
        raise ErroSerpApi(ML_NOT_SEPARATED) from e
    return [x for x in (d.get("organic_results") or []) if isinstance(x, dict)]


def _link_ml(x):
    """O endereço do anúncio no Mercado Livre, sem o rastro depois do «#»; None na propaganda (o clique passa por outro endereço)
    e no que não leva ao Mercado Livre."""
    u = str(x.get("link") or "").split("#")[0]
    if "/mclics/" in u or re.match(r"https?://click", u):
        return None
    if store_rating.dominio_de(u) == "mercadolivre.com.br":
        return text.fonte_ok(u)
    pid = str(x.get("product_id") or "")
    return f"https://www.mercadolivre.com.br/p/{pid}" if re.fullmatch(r"MLB\d{6,}", pid) else None


def _achados_ml(cfg, nome):
    for x in serpapi_ml_produtos(nome):
        link = _link_ml(x)
        if not link:
            continue
        p, de = (v if isinstance(v, dict) else {"extracted": v} for v in (x.get("price"), x.get("old_price")))
        yield {"nome": x.get("title"), "preco": money.numero(p.get("extracted")) or money.numero(p.get("raw")), "nota": money.numero(x.get("rating")), "link": link,
               "de": money.numero(de.get("extracted")) or money.numero(de.get("raw")), "frete": _frete_serpapi(x.get("shipping"), gratis=("gratis",))}


def busca_serpapi_ml(cfg, itens=None):
    """O preço de cada item da lista no Mercado Livre, pelo SerpApi, sem o cadastro de desenvolvedor."""
    nomes = itens or shopping_list.nomes_da_lista(cfg)
    if not nomes or not serpapi_ml_ligado(cfg):
        return []
    state.BUSCA["etapa"] = "preços no Mercado Livre"
    return _busca_serpapi_loja(cfg, nomes, "Mercado Livre", _achados_ml)


SERPAPI_LOJAS = {"amazon": ("da Amazon", serpapi_amazon_ligada, _achados_amazon), "mercadolivre": ("do Mercado Livre", serpapi_ml_ligado, _achados_ml)}


def pela_api():
    """Os marketplaces com o preço pela API de afiliados ou pelo SerpApi, pela chave e pela opção guardadas: a tela Lojas diz de onde vem o
    preço também antes da primeira busca e quando a última não achou nada."""
    serp = bool(serpapi_chave())
    return [m for m, on in (("shopee", shopee.shopee_pronta()), ("aliexpress", aliexpress.aliexpress_pronta()), ("amazon", serp and serpapi_conf().get("amazon") is not False),
                            ("mercadolivre", serp and serpapi_ml_opcao())) if on]


def _loja_shopping(nome):
    s = re.sub(r"\.com(\.br)?$", "", str(nome or "").strip(), flags=re.I).strip()
    if not s:
        return ""
    mk = names.mkt_id(s)
    return store_list.MARKETPLACES[mk] if mk else s[:60]


def _fisicas_shopping(cfg, cats, ja):
    """{chave_loja: (cat_id, nome)} das lojas físicas acompanhadas que ainda não vieram direto do site."""
    ja_k = {names.chave_loja(n) for cid, ns in (ja or {}).items() if cid != "online" for n in ns}
    ign = {text.norm(x) for x in ((cfg.get("lojas") or {}).get("ignorar") or [])}
    out = {}
    of = data_files.ler_json(settings.OFERTAS, {}) or {}
    for c in of.get("categorias") or []:
        cid = c.get("id")
        if cid not in cats or cid == "online":
            continue
        for r in c.get("redes") or []:
            nome = str(r.get("nome") or "").strip()
            k = names.chave_loja(nome)
            if k and k not in ja_k and r.get("id") not in ign and text.norm(nome) not in ign:
                out.setdefault(k, (cid, nome))
    for l in (cfg.get("lojas") or {}).get("adicionar") or []:
        cid, nome = l.get("categoria"), str(l.get("nome") or "").strip()
        k = names.chave_loja(nome)
        if cid in cats and cid != "online" and k and k not in ja_k:
            out.setdefault(k, (cid, nome))
    return out


def serpapi_shopping_produtos(termo):
    params = {"engine": "google_shopping", "google_domain": "google.com.br", "gl": "br", "hl": "pt", "q": str(termo)[:80]}
    d = serpapi_busca(params, cache_key=f"shopping|{text.norm(termo)}")
    return [x for x in (d.get("shopping_results") or []) if isinstance(x, dict)]


def busca_serpapi_shopping(cfg, cats, itens=None, ja=None):
    """Preços do Google Shopping Brasil (SerpApi) para os marketplaces ativos e lojas físicas acompanhadas."""
    nomes = itens or shopping_list.nomes_da_lista(cfg)
    if not nomes or not serpapi_shopping_ligado(cfg):
        return []
    mkts = set(search_prompts.mkts_marcados(cfg)) if "online" in cats else set()
    ign = {text.norm(x) for x in ((cfg.get("lojas") or {}).get("ignorar") or [])}
    fisicas = _fisicas_shopping(cfg, cats, ja)
    if not mkts and not fisicas:
        return []  # Nenhuma loja aproveitaria o resultado, e cada item gasta uma busca do plano
    state.BUSCA["etapa"] = "preços no Google Shopping"
    por_cat = {}  # cat_id -> (lista_bruta, ofertas_brutas)
    n = 0
    for i, nome in enumerate(nomes):
        try:
            ps = serpapi_shopping_produtos(nome)
        except ErroSerpApi as e:
            if _api_parou(e, nomes, i, "Google Shopping"):
                break
            continue
        grupos = {}  # cat_id -> {loja: [cands]}
        for x in ps:
            pn = str(x.get("title") or "").strip()
            preco = money.numero(x.get("extracted_price")) or money.numero(x.get("price"))
            nota = money.numero(x.get("rating"))
            loja = _loja_shopping(x.get("source"))
            if not pn or not preco or not loja or (nota is not None and nota < 4.0) or not item_name.combina(nome, pn):
                continue
            if text.norm(loja) in ign:
                continue
            mk = names.mkt_id(loja)
            if mk:
                if mk not in mkts:
                    continue
                cid, alvo = "online", store_list.MARKETPLACES[mk]
            else:
                par = fisicas.get(names.chave_loja(loja))
                if not par:
                    continue
                cid, alvo = par
            de = money.numero(x.get("extracted_old_price"))
            de = de if de and de > preco else None
            link = text.fonte_ok(x.get("product_link") or x.get("link"))
            cand = {"nome": pn[:80], "preco": preco, "de": de, "tam": size.tamanho_nome(pn), "link": link}
            if cid == "online":
                cand["frete"] = _frete_serpapi(x.get("delivery"))
            grupos.setdefault(cid, {}).setdefault(alvo, []).append(cand)
        silent_stores._procurou(nome, "Google Shopping", "achou" if grupos else "nada")
        if grupos:
            n += 1
            for cid, por_rede in grupos.items():
                ent, ofs = search_direct.montar_item(nome, por_rede, frete="carrinho" if cid == "online" else None)
                lb, ob = por_cat.setdefault(cid, ([], []))
                lb.append(ent)
                ob += ofs
    settings.log(f"serpapi shopping: {n} de {len(nomes)} item(ns) com preço")
    _api_veio("serpapi", n)
    out = []
    cfg_l = dict(cfg, lista=[{"produto": x} for x in nomes])
    for cid, (lb, ob) in por_cat.items():
        if lb:
            out.append(results.normalizar(cid, {"lojas": [], "cupons": [], "ofertas": ob, "lista": lb, "_via": "api"}, cfg_l))
    return out


def testar_serpapi():
    try:
        c = serpapi_conta()
    except ErroSerpApi as e:
        return {"ok": False, "msg": str(e)}
    usadas, restam, mes = c.get("usadas"), c.get("restam"), c.get("mes")
    if restam is not None and mes:
        if restam <= 0:
            return {"ok": False, "msg": f"A chave vale, mas acabaram as buscas deste mês ({usadas or mes} de {mes}).", "cota": c}
        return {"ok": True, "msg": f"Pronta: {usadas or 0} de {mes} buscas usadas neste mês ({'resta' if restam == 1 else 'restam'} {restam}).", "cota": c}
    return {"ok": True, "msg": "Pronta: a chave do SerpApi foi aceita."}
