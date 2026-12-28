"""Desde quando existe o site da loja."""
import copy
import json
import os
import threading
import time
import urllib.request
from datetime import datetime, timedelta

from data import files as data_files
from helpers import dates, money, text
from integrations import reclame_aqui, web as web_mod
from search import compare, queue, results
from services import price_history
import settings

# ---------- Loja nova demais: desde quando o site de uma loja da internet existe ----------
# O dia em que o endereço foi criado vem do registro público dele (RDAP: o Registro.br no .br, a Verisign no .com e no .net), sem
# chave e sem IA; só o domínio vai para fora. Fica em /data/sites_desde.json: o do antigo vale um ano (a data não muda); o do novo e o
# que o registro não disse, 30 dias. Com menos de 6 meses, a oferta ganha a etiqueta Site novo e o preço fica à parte, fora do menor
# preço: isso é posto na leitura (marca_sites_novos), e o ofertas.json não muda.
RDAP_BR = os.environ.get("OFERTAS_RDAP_BR", "https://rdap.registro.br")  # os dois, só para testes: o registro falso
RDAP_COM = os.environ.get("OFERTAS_RDAP_COM", "https://rdap.verisign.com")
SITES_DESDE = os.path.join(settings.DATA, "sites_desde.json")
SITES_MAX = 500
SITE_NOVO_MESES = 6
SITE_DIAS, SITE_NOVO_DIAS = 365, 30
SITES_LOTE, SITES_LACO, SITES_RESPIRO = 6, 3, 1  # por busca, por minuto no laço, e os segundos entre um e outro
SITES_PAUSA, SITES_ERRO = 6 * 3600, 600  # o registro que recusou (403 ou 429) espera 6 horas; o que não respondeu, 10 minutos
_SITES = {"falta": True, "de_novo": 0.0, "pausa": {}}
_sites_trava = threading.Lock()
# as lojas montadas dentro de uma plataforma: o endereço é dela, e a data também (uma loja de ontem pareceria antiga)
PLATAFORMAS = {"myshopify.com", "lojaintegrada.com.br", "mercadoshops.com.br", "lojavirtualnuvem.com.br", "nuvemshop.com.br", "commercesuite.com.br",
               "tray.com.br", "myvtex.com", "vtexcommercestable.com.br", "wixsite.com", "wordpress.com", "blogspot.com", "blogspot.com.br", "weebly.com",
               "webnode.com", "webnode.com.br", "godaddysites.com", "000webhostapp.com", "herokuapp.com", "azurewebsites.net", "cloudfront.net",
               "facebook.com", "instagram.com", "whatsapp.com"}


SITE_MUDO = "Não consegui saber agora desde quando o site existe. Tente de novo."


class SiteMudo(Exception):
    """O registro do endereço recusou, não respondeu ou está em pausa."""


def site_do_link(link):
    """O domínio da loja de um link; "" quando ele é de um buscador, de um marketplace ou de uma plataforma de lojas."""
    d = reclame_aqui.dominio_de(link)
    return "" if d in reclame_aqui.SITES_DE_OUTROS or d in PLATAFORMAS else d


def site_novo(desde, hoje=None):
    """O site criado nesse dia tem menos de 6 meses?"""
    if not desde:
        return False
    hoje = hoje or dates.hoje_br()
    a, m = divmod(int(hoje[:4]) * 12 + int(hoje[5:7]) - 1 - SITE_NOVO_MESES, 12)
    return desde > f"{a:04d}-{m + 1:02d}-{hoje[8:]}"


def sites_desde():
    d = data_files.ler_json(SITES_DESDE, {})
    return {k: g for k, g in d.items() if isinstance(g, dict)} if isinstance(d, dict) else {}


def _site_vale(g, hoje):
    """O que está guardado ainda vale? O do antigo, um ano; o do novo e o que o registro não disse, 30 dias."""
    if not g:
        return False
    dias = SITE_DIAS if g.get("desde") and not site_novo(g["desde"], hoje) else SITE_NOVO_DIAS
    return str(g.get("em") or "") > (datetime.strptime(hoje, "%Y-%m-%d") - timedelta(days=dias)).strftime("%Y-%m-%d")


def _site_pergunta(d):
    """O dia em que o endereço foi criado, no registro dele; "" quando ele não diz (outro final, endereço que não existe). SiteMudo:
    recusou ou não respondeu."""
    final = d.rsplit(".", 1)[-1]
    if final not in ("br", "com", "net"):
        return ""
    if _SITES["pausa"].get(final, 0) > time.time():
        raise SiteMudo("em pausa")
    url = f"{RDAP_BR}/domain/{d}" if final == "br" else f"{RDAP_COM}/{final}/v1/domain/{d}"
    req = urllib.request.Request(url, headers={"User-Agent": "EconomIA (Home Assistant)", "Accept": "application/rdap+json"})
    try:
        with web_mod._abridor_dados.open(req, timeout=10) as r:
            j = json.loads(web_mod._le(r, 300_000).decode("utf-8"))
    except urllib.error.HTTPError as e:
        e.close()
        if e.code in (400, 404):
            return ""
        if e.code in (403, 429):
            _SITES["pausa"][final] = time.time() + min(max(money.inteiro(e.headers.get("Retry-After")) or 0, SITES_PAUSA), 86400)
        raise SiteMudo(f"erro {e.code}") from e
    except (OSError, ValueError) as e:
        raise SiteMudo(str(e)) from e
    for ev in (j.get("events") if isinstance(j, dict) else None) or []:
        if isinstance(ev, dict) and ev.get("eventAction") == "registration":
            return dates.data_ok(str(ev.get("eventDate") or "")[:10]) or ""
    return ""


def site_desde(d):
    """{"site", "desde": o dia em que foi criado ou None, "novo": menos de 6 meses}, do guardado ou perguntado agora."""
    hoje = dates.hoje_br()
    g = sites_desde().get(d)
    if not _site_vale(g, hoje):
        try:
            g = {"desde": _site_pergunta(d) or None, "em": hoje}
        except SiteMudo:
            if not (g and g.get("desde")):  # o que já se sabia continua valendo
                raise
        else:
            with _sites_trava:
                todos = dict(sites_desde(), **{d: g})
                data_files.gravar_json(SITES_DESDE, dict(sorted(todos.items(), key=lambda kv: str(kv[1].get("em") or ""))[-SITES_MAX:]))
            settings.log(f"site {d}: " + (f"criado em {g['desde']}" if g["desde"] else "o registro não diz desde quando existe"))
    return {"site": d, "desde": g["desde"], "novo": site_novo(g["desde"], hoje)}


def loja_desde(nome, link=None):
    """Desde quando existe o site de um preço: o do link ou, sem ele, o do marketplace com esse nome. Sem saber qual é (o Google
    Shopping, a loja dentro de uma plataforma), {"site": "", "desde": None, "novo": False}."""
    d = site_do_link(link) or (reclame_aqui._dominio_da_loja(nome) if reclame_aqui.dominio_de(link) not in PLATAFORMAS else "")
    return site_desde(d) if d else {"site": "", "desde": None, "novo": False}


def perguntar_sites(sites, maximo):
    """Pergunta por até `maximo` dos sites que faltam, um de cada vez; o registro que não responde fica para depois. Devolve os novos."""
    g, hoje = sites_desde(), dates.hoje_br()
    faltam = [d for d in dict.fromkeys(sites) if d and not _site_vale(g.get(d), hoje)]
    novos, feitos, mudos = [], 0, set()
    for d in faltam:
        final = d.rsplit(".", 1)[-1]
        if feitos >= maximo:
            break
        if final in mudos:
            continue
        if feitos:
            time.sleep(min(SITES_RESPIRO, settings.ESPERA_COTA))  # nos testes, nada
        try:
            novos += [d] if site_desde(d)["novo"] else []
            feitos += 1
        except SiteMudo as e:
            mudos.add(final)
            settings.log(f"sites das lojas: o registro do .{final} não respondeu ({e}); fica para depois")
    _SITES["falta"] = _SITES["falta"] or len(faltam) > feitos
    if mudos:
        _SITES["de_novo"] = time.time() + SITES_ERRO
    return novos


def _sites_das_ofertas(of, itens=None):
    """Os sites das lojas da internet com preço guardado: na lista, nas promoções e nos Comparar preço; com `itens`, só os deles."""
    us, web = [], lambda x: isinstance(x, dict) and results.cat_da_rede(x.get("rede")) == "online"
    so = None if itens is None else {text.norm(n) for n in itens}
    for i in (of or {}).get("lista") or []:
        if isinstance(i, dict) and (so is None or text.norm(i.get("produto")) in so):
            us += [u for r, u in (i.get("links") or {}).items() if results.cat_da_rede(r) == "online"]
            us += [t.get("fonte") for k in ("tamanhos", "similares") for t in i.get(k) or [] if web(t)]
    if so is None:
        us += [o.get("fonte") for c in (of or {}).get("categorias") or [] if isinstance(c, dict) for o in c.get("ofertas") or [] if web(o)]
        us += [p.get("fonte") for c in compare.comparacoes().values() if isinstance(c, dict) for p in c.get("precos") or [] if isinstance(p, dict) and p.get("online")]
    return [d for d in map(site_do_link, us) if d]


def conferir_sites(maximo=SITES_LOTE, itens=None):
    """Os sites que faltam das ofertas guardadas, poucos por vez. O preço de um site novo sai do menor preço de hoje no histórico."""
    if itens is None:
        _SITES.update(falta=False, de_novo=0.0)
    novos = perguntar_sites(_sites_das_ofertas(data_files.ler_json(settings.OFERTAS, {}) or {}, itens), maximo)
    if novos:
        price_history.anotar_precos()
    return novos


def sites_na_hora():
    """No laço do servidor: os sites que ficaram para depois, três por minuto, fora de uma busca."""
    return conferir_sites(SITES_LACO) if _SITES["falta"] and time.time() >= _SITES["de_novo"] and not queue._ocupada() else []


def _os_novos():
    """{site: o dia em que foi criado}, só os com menos de 6 meses."""
    hoje = dates.hoje_br()
    return {d: g["desde"] for d, g in sites_desde().items() if site_novo(g.get("desde"), hoje)}


def marca_sites_novos(of):
    """As ofertas com o dia (`site_novo`) nas de um site com menos de 6 meses. Na lista, o preço vai para o `a_parte` («novo») e o dia,
    para o `sites_novos`; os outros são comparados de novo sem ele (perto de um preço falso, o certo parecia um kit)."""
    novos = _os_novos()
    if not novos or not isinstance(of, dict):
        return of
    of, costume = copy.deepcopy(of), None
    dia = lambda r, u: novos.get(site_do_link(u)) if results.cat_da_rede(r) == "online" else None  # noqa: E731

    def marca(xs):
        achou = [x for x in xs or [] if isinstance(x, dict) and dia(x.get("rede"), x.get("fonte"))]
        for x in achou:
            x["site_novo"] = dia(x["rede"], x["fonte"])
        return achou
    for i in of.get("lista") or []:
        if not isinstance(i, dict):
            continue
        precos, links = i.get("precos") or {}, i.get("links") or {}
        meus, tams = {r: dia(r, links.get(r)) for r in precos if dia(r, links.get(r))}, marca(i.get("tamanhos"))
        marca(i.get("similares"))
        if not meus and not tams:
            continue
        costume = results.precos_de_costume() if costume is None else costume
        resto = dict(i, precos={r: v for r, v in precos.items() if r not in meus}, tamanhos=[t for t in i.get("tamanhos") or [] if t not in tams])
        ap = {r: v for r, v in (i.get("a_parte") or {}).items() if r in resto["precos"] and v == "tamanho"}
        ap.update(results.fora_do_comum(resto, ap, costume.get(text.norm(i.get("produto")))))
        i["a_parte"] = dict(ap if len(ap) < len(resto["precos"]) else {}, **dict.fromkeys(meus, "novo"))
        i["sites_novos"] = meus
    for c in of.get("categorias") or []:
        if isinstance(c, dict):
            marca(c.get("ofertas"))
    return of


def site_novo_txt(o):
    """«, site novo (existe desde 14/12/2026): confira bem a loja antes de comprar» de uma oferta; "" nas outras."""
    return f', site novo (existe desde {dates.br_data(o["site_novo"])}): confira bem a loja antes de comprar' if o.get("site_novo") else ""


def sites_novos_txt(i):
    """Os preços de um item em sites novos, que ficam fora do mais barato; "" sem nenhum."""
    ps = [f'{p["loja"]} {money.br_preco(p["preco"])} (o site existe desde {dates.br_data(p["site_novo"])})' for p in i["precos"] if p.get("site_novo")][:3]
    return "fora do mais barato, em site novo: " + ", ".join(ps) if ps else ""
