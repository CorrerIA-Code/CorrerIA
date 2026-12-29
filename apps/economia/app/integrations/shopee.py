"""A Shopee."""
import hashlib
import json
import time
import urllib.request

from ai import search_prompts
from helpers import money, text_economia as text
from integrations import keys, serpapi, web
from matching import match, size
from search import direct as search_direct, results, silent_stores
from services import shopping_list
import settings
import state
import contextlib

# ---------- Shopee Afiliados: a Open API devolve produto, preço e link, sem IA ----------
# App ID e senha ficam em /data/segredos.json, que não vai para o painel, para o HA nem para as versões.
SHOPEE_ERROS = {
    10020: "A Shopee recusou o App ID ou a senha. Confira em affiliate.shopee.com.br › Open API.",
    10030: "A Shopee pediu para esperar: consultas demais em pouco tempo.",
    10031: "A Shopee negou o acesso a essa consulta.",
    10032: "A Shopee não reconheceu a conta de afiliado.",
    10033: "A conta de afiliado está congelada na Shopee.",
    10035: "A conta de afiliado não tem acesso à Open API. Peça o acesso em affiliate.shopee.com.br › Open API.",
}


SHOPEE_MUDA = "A Shopee não respondeu. Tente de novo."


class ErroShopee(Exception):
    pass


def shopee_chaves():
    sh = keys.segredos().get("shopee") or {}
    app, senha = str(sh.get("app_id") or "").strip(), str(sh.get("secret") or "").strip()
    return (app, senha) if app and senha else None


def shopee_pronta():
    return shopee_chaves() is not None


def shopee_ligada(cfg):
    """A Shopee pela API só com ela marcada em Mais › Lojas ›
    Online, como o AliExpress (aliexpress_ligado); desmarcada, nenhuma consulta sai, mesmo com as chaves."""
    return shopee_pronta() and "shopee" in search_prompts.mkts_marcados(cfg)


def shopee_consulta(query):
    chaves = shopee_chaves()
    if not chaves:
        raise ErroShopee("Falta o App ID e a senha da Shopee em Mais › Configurações › Integrações › Mais fontes de preço.")
    app, senha = chaves
    corpo = json.dumps({"query": query}, separators=(",", ":"), ensure_ascii=False)
    ts = str(int(time.time()))
    assinatura = hashlib.sha256((app + ts + corpo + senha).encode("utf-8")).hexdigest()
    req = urllib.request.Request(settings.SHOPEE_API, data=corpo.encode("utf-8"), method="POST", headers={
        "Content-Type": "application/json", "User-Agent": "EconomIA",
        "Authorization": f"SHA256 Credential={app}, Timestamp={ts}, Signature={assinatura}"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            d = json.loads(web._le(r, 4_000_000).decode("utf-8") or "{}")
        silent_stores._nova_consulta["rede"] = True
    except urllib.error.HTTPError as e:
        try:
            d = json.loads(web._le(e, 200_000).decode("utf-8") or "{}")
        except (ValueError, OSError):
            raise ErroShopee(settings.com_motivo(SHOPEE_MUDA, f"erro {e.code}")) from e
    except (urllib.error.URLError, OSError, ValueError) as e:
        raise ErroShopee(settings.com_motivo(SHOPEE_MUDA, e)) from e
    erros = d.get("errors") if isinstance(d, dict) else None
    if erros:
        e0 = erros[0] if isinstance(erros[0], dict) else {}
        cod = (e0.get("extensions") or {}).get("code")
        with contextlib.suppress(TypeError, ValueError):
            cod = int(cod)
        raise ErroShopee(SHOPEE_ERROS.get(cod) or settings.com_motivo("A Shopee recusou a consulta. Veja o motivo no Registro do EconomIA.", e0.get("message") or cod))
    return (d.get("data") if isinstance(d, dict) else None) or {}


def shopee_produtos(termo, limite=20):
    q = ("{productOfferV2(keyword: %s, sortType: 1, page: 1, limit: %d) {nodes {itemId productName priceMin priceMax "
         "productLink offerLink shopName shopType ratingStar sales priceDiscountRate} pageInfo {page limit hasNextPage}}}") % (
        json.dumps(str(termo)[:80], ensure_ascii=False), int(limite))
    return ((shopee_consulta(q).get("productOfferV2") or {}).get("nodes")) or []


def testar_shopee():
    try:
        nodes = shopee_produtos("café 500 g", 5)
    except ErroShopee as e:
        return {"ok": False, "msg": str(e)}
    if not nodes:
        return {"ok": True, "msg": "A Shopee aceitou o App ID e a senha, mas não devolveu produtos no teste."}
    x = nodes[0]
    return {"ok": True, "msg": f"Pronta. Exemplo: {str(x.get('productName') or '')[:60]} por {money.br_preco(money.numero(x.get('priceMin')) or 0)}."}


def busca_shopee(cfg, itens=None):
    """Preço de cada item da lista na Shopee, pela Open API do Shopee Afiliados. Devolve [(categoria, parcial)]."""
    nomes = itens or shopping_list.nomes_da_lista(cfg)
    if not nomes or not shopee_ligada(cfg):
        return []
    state.BUSCA["etapa"] = "preços na Shopee"
    lista_bruta, n = [], 0
    for i, nome in enumerate(nomes):
        try:
            nodes = shopee_produtos(nome)
        except ErroShopee as e:
            if serpapi._api_parou(e, nomes, i, "Shopee", "shopee"):
                break
            continue
        cands = []
        bate = match.casa_lista(nome, [str(x.get("productName") or "").strip() for x in nodes], traduzir=False) if nodes else []
        for x, ok in zip(nodes, bate):
            pn = str(x.get("productName") or "").strip()
            preco, nota = money.numero(x.get("priceMin")), money.numero(x.get("ratingStar")) or 0
            if not pn or not preco or (nota and nota < 4.5) or not ok or (match.SIMPLES_ACHADOS.get(text.norm(nome)) and match.qualificado_demais(nome, {"nome": pn})):
                continue
            cands.append({"nome": pn[:80], "preco": preco, "de": None, "tam": size.tamanho_nome(pn),
                          "link": text.fonte_ok(x.get("productLink")) or text.fonte_ok(x.get("offerLink"))})
        silent_stores._procurou(nome, "Shopee", "achou" if cands else "nada")
        if cands:
            n += 1
            ent, _ = search_direct.montar_item(nome, {"Shopee": cands}, frete="carrinho")
            lista_bruta.append(ent)
    settings.log(f"shopee: {n} de {len(nomes)} item(ns) com preço")
    serpapi._api_veio("shopee", n)
    if not lista_bruta:
        return []
    cat, parcial = results.normalizar("online", {"lojas": [], "cupons": [], "ofertas": [], "lista": lista_bruta, "_via": "api"},
                              dict(cfg, lista=[{"produto": x} for x in nomes]))
    return [(cat, parcial)]
