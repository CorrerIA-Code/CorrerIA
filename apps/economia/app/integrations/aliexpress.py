"""O AliExpress."""
import hashlib
import json
import re
import time
import urllib.request

from ai import search_prompts
from helpers import money, text
from integrations import keys, serpapi, web
from matching import item_name, size
from search import direct as search_direct, results, silent_stores
from services import shopping_list
import settings
import state

# ---------- AliExpress Afiliados: a API de afiliados devolve produto, preço em reais e link, sem IA ----------
# App Key e App Secret ficam em /data/segredos.json, como os da Shopee; o App Secret só entra na assinatura. A chamada é
# a do SDK oficial (IOP): POST em /sync, os parâmetros do sistema no endereço e os da consulta no corpo, assinados juntos
# (MD5 de secret + cada nome com o valor, em ordem, + secret, em maiúsculas).
ALIEXPRESS_ERROS = {
    "InvalidAppKey": "O AliExpress não reconheceu o App Key. Confira em openservice.aliexpress.com › App Management.",
    "IncompleteSignature": "O AliExpress recusou a assinatura: confira o App Secret.",
    "InvalidSignature": "O AliExpress recusou a assinatura: confira o App Secret.",
    "ApiCallLimit": "O AliExpress pediu para esperar: consultas demais em pouco tempo.",
    "AppCallLimited": "O AliExpress pediu para esperar: consultas demais em pouco tempo.",
    "InsufficientPermission": "O app não tem acesso à API de afiliados. Peça em openservice.aliexpress.com.",
    "InvalidApi": "O app não tem acesso à API de afiliados. Peça em openservice.aliexpress.com.",
}
ALIEXPRESS_PRODUTOS = "aliexpress.affiliate.product.query"


ALIEXPRESS_MUDO = "O AliExpress não respondeu. Tente de novo."
ALIEXPRESS_RECUSA = "O AliExpress recusou a consulta. Veja o motivo no Registro do app."


class ErroAliExpress(Exception):
    pass


def aliexpress_chaves():
    a = keys.segredos().get("aliexpress") or {}
    app, senha = str(a.get("app_key") or "").strip(), str(a.get("secret") or "").strip()
    return (app, senha) if app and senha else None


def aliexpress_pronta():
    return aliexpress_chaves() is not None


def aliexpress_assina(params, senha):
    base = senha + "".join(f"{k}{params[k]}" for k in sorted(params)) + senha
    return hashlib.md5(base.encode("utf-8")).hexdigest().upper()


def aliexpress_consulta(metodo, consulta):
    chaves = aliexpress_chaves()
    if not chaves:
        raise ErroAliExpress("Falta o App Key e o App Secret do AliExpress em Mais › Configurações › Integrações › Mais fontes de preço.")
    app, senha = chaves
    sis = {"app_key": app, "method": metodo, "format": "json", "v": "2.0", "sign_method": "md5", "timestamp": str(int(time.time() * 1000))}
    consulta = {k: str(v) for k, v in consulta.items() if v not in (None, "")}
    sis["sign"] = aliexpress_assina(dict(sis, **consulta), senha)
    req = urllib.request.Request(settings.ALIEXPRESS_API + "?" + urllib.parse.urlencode(sis), data=urllib.parse.urlencode(consulta).encode("utf-8"),
                                 method="POST", headers={"Content-Type": "application/x-www-form-urlencoded;charset=UTF-8", "User-Agent": "EconomIA"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            d = json.loads(web._le(r, 4_000_000).decode("utf-8") or "{}")
        silent_stores._nova_consulta["rede"] = True
    except urllib.error.HTTPError as e:
        raise ErroAliExpress(settings.com_motivo(ALIEXPRESS_MUDO, f"erro {e.code}")) from e
    except (urllib.error.URLError, OSError, ValueError) as e:
        raise ErroAliExpress(settings.com_motivo(ALIEXPRESS_MUDO, e)) from e
    d = d if isinstance(d, dict) else {}
    erro = d.get("error_response")
    if isinstance(erro, dict):
        cod = str(erro.get("code") or "")
        raise ErroAliExpress(ALIEXPRESS_ERROS.get(cod) or settings.com_motivo(ALIEXPRESS_RECUSA, erro.get("sub_msg") or erro.get("msg") or cod))
    rr = (d.get(metodo.replace(".", "_") + "_response") or {}).get("resp_result")
    if not isinstance(rr, dict):
        return {}
    cod = str(rr.get("resp_code"))
    if cod == "405":  # "o resultado está vazio": nenhum produto
        return {}
    if cod != "200":
        raise ErroAliExpress(settings.com_motivo(ALIEXPRESS_RECUSA, rr.get("resp_msg") or cod))
    return rr.get("result") if isinstance(rr.get("result"), dict) else {}


def aliexpress_produtos(termo, limite=20):
    r = aliexpress_consulta(ALIEXPRESS_PRODUTOS, {"keywords": str(termo)[:80], "page_no": 1, "page_size": int(limite),
                                                  "target_currency": "BRL", "target_language": "PT", "ship_to_country": "BR"})
    ps = r.get("products")
    ps = ps.get("product") if isinstance(ps, dict) else ps
    return [p for p in ps or [] if isinstance(p, dict)]


def aliexpress_preco(p):
    """O preço em reais (o da moeda pedida; outra moeda não vale)."""
    for campo in ("target_sale_price", "sale_price"):
        moeda = str(p.get(campo + "_currency") or "BRL").upper()
        v = money.numero(p.get(campo))
        if v and moeda == "BRL":
            return v
    return None


def aliexpress_nota(p):
    """A avaliação positiva em % ("96.5%"), ou None."""
    m = re.match(r"\s*([\d.,]+)", str(p.get("evaluate_rate") or ""))
    return money.numero(m.group(1)) if m else None


def testar_aliexpress():
    try:
        ps = aliexpress_produtos("garrafa térmica", 5)
    except ErroAliExpress as e:
        return {"ok": False, "msg": str(e)}
    x = next((p for p in ps if aliexpress_preco(p)), None)
    if not x:
        return {"ok": True, "msg": "O AliExpress aceitou o App Key e o App Secret, mas não devolveu produtos no teste."}
    return {"ok": True, "msg": f"Pronto. Exemplo: {str(x.get('product_title') or '')[:60]} por {money.br_preco(aliexpress_preco(x))}."}


def aliexpress_ligado(cfg):
    """Com as chaves e o AliExpress marcado em Mais › Lojas › Online."""
    return aliexpress_pronta() and "aliexpress" in search_prompts.mkts_marcados(cfg)


def busca_aliexpress(cfg, itens=None):
    """Preço de cada item da lista no AliExpress, pela API de afiliados. Devolve [(categoria, parcial)], como a Shopee."""
    nomes = itens or shopping_list.nomes_da_lista(cfg)
    if not nomes or not aliexpress_ligado(cfg):
        return []
    state.BUSCA["etapa"] = "preços no AliExpress"
    lista_bruta, n = [], 0
    for i, nome in enumerate(nomes):
        try:
            ps = aliexpress_produtos(nome)
        except ErroAliExpress as e:
            if serpapi._api_parou(e, nomes, i, "AliExpress", "aliexpress"):
                break
            continue
        cands = []
        for x in ps:
            pn = str(x.get("product_title") or "").strip()
            preco, nota = aliexpress_preco(x), aliexpress_nota(x)
            if not pn or not preco or (nota is not None and nota < 90) or not item_name.combina(nome, pn):
                continue
            cands.append({"nome": pn[:80], "preco": preco, "de": None, "tam": size.tamanho_nome(pn), "link": text.fonte_ok(x.get("product_detail_url"))})
        silent_stores._procurou(nome, "AliExpress", "achou" if cands else "nada")
        if cands:
            n += 1
            ent, _ = search_direct.montar_item(nome, {"AliExpress": cands}, frete="carrinho")
            lista_bruta.append(ent)
    settings.log(f"aliexpress: {n} de {len(nomes)} item(ns) com preço")
    serpapi._api_veio("aliexpress", n)
    if not lista_bruta:
        return []
    cat, parcial = results.normalizar("online", {"lojas": [], "cupons": [], "ofertas": [], "lista": lista_bruta, "_via": "api"},
                              dict(cfg, lista=[{"produto": x} for x in nomes]))
    return [(cat, parcial)]
