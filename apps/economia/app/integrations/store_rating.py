"""A nota da loja no Reclame Aqui."""
import os
import re
import threading
import time
import urllib.request

from data import files as data_files
from helpers import dates, money, text_economia as text
from integrations import serpapi
import settings
from stores import names, store_list

# O Reclame Aqui: a nota de uma loja da internet, pelo SerpApi. Só quando a pessoa toca na loja no Comparar preço (ou o CorrerIA pergunta),
# porque cada consulta conta no limite do plano. Fica guardada por 30 dias, também a que não achou. A empresa é casada pelo endereço do site
# antes do nome; sem certeza, nenhuma: a nota de outra loja engana mais do que ajuda.
RECLAME_AQUI = os.path.join(settings.DATA, "reclame_aqui.json")
RECLAME_TTL = 30 * 86400
RECLAME_MAX = 200
# A reputação vem com o nome que o Reclame Aqui dá; estes, para o código que vier sem o nome
RECLAME_RATINGS = {"ra1000": "RA1000", "great": "Ótima", "good": "Boa", "regular": "Regular", "bad": "Ruim", "not_recommended": "Não recomendada",
                 "suspended": "Suspensa", "under_review": "Em análise", "no_index": "Sem reputação"}
_reclame_lock = threading.Lock()


def domain_of(u):
    """O domínio de um site: «https://www.loja.exemplo.com.br/x» → exemplo.com.br; "" quando não é um endereço."""
    u = str(u or "").strip().lower()
    try:
        p = (urllib.parse.urlsplit(u if "://" in u else "https://" + u).hostname or "").strip(".").split(".")
    except ValueError:  # um endereço quebrado
        return ""
    n = 3 if p[-1] == "br" or (len(p[-1]) == 2 and len(p) > 2 and p[-2] in ("com", "co", "net", "org")) else 2
    return ".".join(p[-n:]) if len(p) >= n and re.fullmatch(r"[a-z]{2,}", p[-1]) else ""


# o link de um preço nem sempre é da loja dele: o Google Shopping, os comparadores e o vendedor dentro de um marketplace
OTHERS_SITES = {"google.com", "google.com.br", "bing.com", "buscape.com.br", "zoom.com.br", "jacotei.com.br", "bondfaro.com.br"}


def e_de_outro(domain):
    return domain in OTHERS_SITES or any(domain == domain_of(u) for u in store_list.MKT_SITES.values())


def _store_domain(name, link=None):
    """O domínio da loja, para não confundir com outra de nome parecido: o do marketplace com esse nome ou o do link, quando é dela."""
    n = "magalu" if text.norm(name) == "magazine luiza" else text.norm(name)
    mk = next((k for k, v in store_list.MARKETPLACES.items() if text.norm(v) == n), None)
    if mk:
        return domain_of(store_list.MKT_SITES[mk])
    d = domain_of(link)
    return d if d and not e_de_outro(d) and names.store_site(name, "https://" + d) else ""


def _right_company(companies, name, site):
    """A empresa da loja entre as achadas: a do mesmo site (com mais de uma, a do mesmo nome, a da loja online ou a com mais
    reclamações) ou a única com o nome igual e sem outro site. None sem certeza."""
    es = [e for e in companies or [] if isinstance(e, dict) and e.get("name") and text.url_ok(e.get("link")) and domain_of(e["link"]) == "reclameaqui.com.br"]
    do_site = [e for e in es if site and domain_of(e.get("website")) == site]
    if do_site:
        return max(do_site, key=lambda e: (text.norm(e["name"]) == text.norm(name), "online" in text.norm(e["name"]), money.integer(e.get("complaints")) or 0))
    equal = [e for e in es if text.norm(e["name"]) == text.norm(name)
              and (not site or not domain_of(e.get("website")) or domain_of(e["website"]).split(".")[0] == site.split(".")[0])]
    return equal[0] if len(equal) == 1 else None


def _rate(v):
    """A nota ou quanto a loja resolve: o 0 vale (a que não resolve nada), e o que não veio é None."""
    return 0 if v == 0 and not isinstance(v, bool) else money.number(v)


def _reputacao(e):
    """O nome da reputação e o código dela, que diz a cor: um selo novo aparece com o nome que veio."""
    code = text.clipped_text(e.get("reputation_status"), 30) or ""
    return {"reputacao": text.clipped_text(e.get("reputation"), 30) or RECLAME_RATINGS.get(code) or code.replace("_", " ").capitalize() or RECLAME_RATINGS["no_index"], "selo": code}


def reclame_aqui(name, link=None, site=None):
    """A nota da loja: {"empresa": {nome, link, site, reputacao, selo, nota, resolve, reclamacoes} ou None, "em"}. site: o que a pessoa disse,
    que vale mesmo sem o nome da loja nele; o do link de um preço, só quando é dela (_store_domain). Erro: SerpApiError."""
    if not serpapi.serpapi_key():
        raise serpapi.SerpApiError("Falta a chave do SerpApi em Mais › Configurações › Integrações › Mais fontes de preço.")
    name = names.store_name(name)[:80]
    spoken = domain_of(site)
    site = _store_domain(name) or ("" if e_de_outro(spoken) else spoken) or _store_domain(name, link)
    key = site or text.norm(name)
    g = (data_files.read_json(RECLAME_AQUI, {}) or {}).get(key)
    if isinstance(g, dict) and time.time() - float(g.get("hora") or 0) < RECLAME_TTL:
        before = g.get("empresa")
        if before and "selo" not in before:  # guardada por uma versão antiga, sem o código
            before["selo"] = next((c for c, n in RECLAME_RATINGS.items() if n == before.get("reputacao")), "")
        return {"empresa": before, "em": g.get("em")}
    e = None
    for q in ([site] if site else []) + [name]:  # pelo site; sem a empresa certa, pelo nome
        e = _right_company(serpapi.serpapi_search({"engine": "reclameaqui", "q": q, "tab": "companies"}).get("companies"), name, site)
        if e:
            break
    info_card = {"hora": int(time.time()), "em": dates.now(), "empresa": e and {
        "nome": text.clipped_text(e["name"], 80), "link": e["link"], "site": domain_of(e.get("website")),
        **_reputacao(e),
        "nota": _rate(e.get("reputation_score")), "resolve": _rate(e.get("solved_rate")), "reclamacoes": money.integer(e.get("complaints"))}}
    with _reclame_lock:
        every_one = data_files.read_json(RECLAME_AQUI, {}) or {}
        every_one[key] = info_card
        data_files.write_json(RECLAME_AQUI, dict(sorted(every_one.items(), key=lambda kv: kv[1].get("hora") or 0)[-RECLAME_MAX:]))
    settings.log(f"Reclame Aqui: {name}: " + (f"{info_card['empresa']['nome']} ({info_card['empresa']['reputacao']})" if e else "sem a empresa certa"))
    return {"empresa": info_card["empresa"], "em": info_card["em"]}
