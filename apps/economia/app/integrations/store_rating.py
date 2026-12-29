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
RECLAME_NOTAS = {"ra1000": "RA1000", "great": "Ótima", "good": "Boa", "regular": "Regular", "bad": "Ruim", "not_recommended": "Não recomendada",
                 "suspended": "Suspensa", "under_review": "Em análise", "no_index": "Sem reputação"}
_reclame_trava = threading.Lock()


def dominio_de(u):
    """O domínio de um site: «https://www.loja.exemplo.com.br/x» → exemplo.com.br; "" quando não é um endereço."""
    u = str(u or "").strip().lower()
    try:
        p = (urllib.parse.urlsplit(u if "://" in u else "https://" + u).hostname or "").strip(".").split(".")
    except ValueError:  # um endereço quebrado
        return ""
    n = 3 if p[-1] == "br" or (len(p[-1]) == 2 and len(p) > 2 and p[-2] in ("com", "co", "net", "org")) else 2
    return ".".join(p[-n:]) if len(p) >= n and re.fullmatch(r"[a-z]{2,}", p[-1]) else ""


# o link de um preço nem sempre é da loja dele: o Google Shopping, os comparadores e o vendedor dentro de um marketplace
SITES_DE_OUTROS = {"google.com", "google.com.br", "bing.com", "buscape.com.br", "zoom.com.br", "jacotei.com.br", "bondfaro.com.br"}


def e_de_outro(dominio):
    return dominio in SITES_DE_OUTROS or any(dominio == dominio_de(u) for u in store_list.MKT_SITES.values())


def _dominio_da_loja(nome, link=None):
    """O domínio da loja, para não confundir com outra de nome parecido: o do marketplace com esse nome ou o do link, quando é dela."""
    n = "magalu" if text.norm(nome) == "magazine luiza" else text.norm(nome)
    mk = next((k for k, v in store_list.MARKETPLACES.items() if text.norm(v) == n), None)
    if mk:
        return dominio_de(store_list.MKT_SITES[mk])
    d = dominio_de(link)
    return d if d and not e_de_outro(d) and names.site_da_loja(nome, "https://" + d) else ""


def _empresa_certa(empresas, nome, site):
    """A empresa da loja entre as achadas: a do mesmo site (com mais de uma, a do mesmo nome, a da loja online ou a com mais
    reclamações) ou a única com o nome igual e sem outro site. None sem certeza."""
    es = [e for e in empresas or [] if isinstance(e, dict) and e.get("name") and text.url_ok(e.get("link")) and dominio_de(e["link"]) == "reclameaqui.com.br"]
    do_site = [e for e in es if site and dominio_de(e.get("website")) == site]
    if do_site:
        return max(do_site, key=lambda e: (text.norm(e["name"]) == text.norm(nome), "online" in text.norm(e["name"]), money.inteiro(e.get("complaints")) or 0))
    iguais = [e for e in es if text.norm(e["name"]) == text.norm(nome)
              and (not site or not dominio_de(e.get("website")) or dominio_de(e["website"]).split(".")[0] == site.split(".")[0])]
    return iguais[0] if len(iguais) == 1 else None


def _taxa(v):
    """A nota ou quanto a loja resolve: o 0 vale (a que não resolve nada), e o que não veio é None."""
    return 0 if v == 0 and not isinstance(v, bool) else money.numero(v)


def _reputacao(e):
    """O nome da reputação e o código dela, que diz a cor: um selo novo aparece com o nome que veio."""
    codigo = text.texto(e.get("reputation_status"), 30) or ""
    return {"reputacao": text.texto(e.get("reputation"), 30) or RECLAME_NOTAS.get(codigo) or codigo.replace("_", " ").capitalize() or RECLAME_NOTAS["no_index"], "selo": codigo}


def reclame_aqui(nome, link=None, site=None):
    """A nota da loja: {"empresa": {nome, link, site, reputacao, selo, nota, resolve, reclamacoes} ou None, "em"}. site: o que a pessoa disse,
    que vale mesmo sem o nome da loja nele; o do link de um preço, só quando é dela (_dominio_da_loja). Erro: ErroSerpApi."""
    if not serpapi.serpapi_chave():
        raise serpapi.ErroSerpApi("Falta a chave do SerpApi em Mais › Configurações › Integrações › Mais fontes de preço.")
    nome = names.nome_da_loja(nome)[:80]
    dito = dominio_de(site)
    site = _dominio_da_loja(nome) or ("" if e_de_outro(dito) else dito) or _dominio_da_loja(nome, link)
    chave = site or text.norm(nome)
    g = (data_files.ler_json(RECLAME_AQUI, {}) or {}).get(chave)
    if isinstance(g, dict) and time.time() - float(g.get("hora") or 0) < RECLAME_TTL:
        antes = g.get("empresa")
        if antes and "selo" not in antes:  # guardada por uma versão antiga, sem o código
            antes["selo"] = next((c for c, n in RECLAME_NOTAS.items() if n == antes.get("reputacao")), "")
        return {"empresa": antes, "em": g.get("em")}
    e = None
    for q in ([site] if site else []) + [nome]:  # pelo site; sem a empresa certa, pelo nome
        e = _empresa_certa(serpapi.serpapi_busca({"engine": "reclameaqui", "q": q, "tab": "companies"}).get("companies"), nome, site)
        if e:
            break
    ficha = {"hora": int(time.time()), "em": dates.agora(), "empresa": e and {
        "nome": text.texto(e["name"], 80), "link": e["link"], "site": dominio_de(e.get("website")),
        **_reputacao(e),
        "nota": _taxa(e.get("reputation_score")), "resolve": _taxa(e.get("solved_rate")), "reclamacoes": money.inteiro(e.get("complaints"))}}
    with _reclame_trava:
        todas = data_files.ler_json(RECLAME_AQUI, {}) or {}
        todas[chave] = ficha
        data_files.gravar_json(RECLAME_AQUI, dict(sorted(todas.items(), key=lambda kv: kv[1].get("hora") or 0)[-RECLAME_MAX:]))
    settings.log(f"Reclame Aqui: {nome}: " + (f"{ficha['empresa']['nome']} ({ficha['empresa']['reputacao']})" if e else "sem a empresa certa"))
    return {"empresa": ficha["empresa"], "em": ficha["em"]}
