"""A seção da loja onde o item fica."""
import re

from helpers import text_economia as text
from matching import barcodes, item_name, vocabulary
from search import results
import settings
from stores import direct as stores_direct


def item_sections(item, store, firm):
    """As seções da loja onde o item fica: as dos produtos casados com certeza agora e as aprendidas antes."""
    secs = {c["secao"] for c in firm if c.get("secao")}
    return secs | set((((barcodes.matched().get(text.norm(item)) or {}).get("secoes") or {}).get(store)) or [])


def related_section(item, sec):
    """A seção fala do item? ("carne moída bovina" e "Açougue › Bovinos": "bovin…"). Compara o começo das palavras,
    porque a seção vem no plural ou no masculino ("Carnes", "Bovinos")."""
    ws = [w for part in sec.split("/") for w in part.split() if len(w) >= 4]
    for a in vocabulary.alternatives(item):
        for w in vocabulary.search_words(a):
            if len(w) >= 4 and any(x.startswith(w[:max(4, len(w) - 2)]) for x in ws):
                return True
    return False


# A seção de bicho só vale para o item de pet shop (a ração «… Arroz Integral» não é «Arroz integral»); a de saúde, numa loja de outra
# categoria, só para o item de farmácia (o «Extrato de Própolis»)
PET_SECTIONS = {"pet", "pets", "petshop", "cachorro", "cachorros", "cao", "caes", "gato", "gatos", "aquario", "aquarismo", "racao",
              "racoes", "roedores", "passaros", "filhotes"}
HEALTH_SECTIONS = {"saude", "saudaveis", "saudavel", "medicamento", "medicamentos", "remedio", "remedios", "suplemento", "suplementos",
                "vitamina", "vitaminas", "farmacia", "manipulados"}


def outside_section(section, cat_item, cat_store):
    """A seção da loja é de bicho ou de saúde e o item não é (cat_item: a categoria do item; sem ela, nada sai)."""
    if not cat_item or not section:
        return False
    ws = set(text.norm(str(section).replace("/", " ")).split())
    return bool((cat_item != "petshops" and ws & PET_SECTIONS) or (cat_item != "farmacias" and cat_store != cat_item and ws & HEALTH_SECTIONS))


def without_outside_section(item, cand, eans, cat_item, cat_store):
    """Os produtos sem os de seção de bicho ou de saúde (outside_section); o do código de barras do item fica."""
    outside = [c for c in cand if c.get("ean") not in eans and outside_section(c.get("secao"), cat_item, cat_store)]
    if outside:
        settings.log(f"seção da loja: fora de '{item}' por ser de bicho ou de saúde: " + "; ".join(f"{c['nome'][:40]} ({c['secao']})" for c in outside[:3]))
    return [c for c in cand if c not in outside]


def item_category(name, departments, did_find, sections=()):
    """A categoria do item: a do setor escolhido na lista; sem ele, a de pet shop ou de farmácia quando metade ou mais dos achados estão
    numa seção de bicho ou de saúde (a ração no corredor de pet do mercado), e então a das lojas que mais o acharam (no empate,
    mercados); None se nenhuma achou. achou: {categoria: lojas}."""
    s = (departments or {}).get(text.norm(name))
    if s:
        return s
    sections = [set(text.norm(str(x).replace("/", " ")).split()) for x in sections or () if x]
    for cat, words in (("petshops", PET_SECTIONS), ("farmacias", HEALTH_SECTIONS)):
        if sections and 2 * sum(1 for ws in sections if ws & words) >= len(sections):
            return cat
    account = {c: len(ks) for c, ks in (did_find or {}).items() if c in results.DEPARTMENTS}
    return max(sorted(account), key=lambda c: (account[c], c == "mercados")) if account else None


def filter_section(item, store, cand, eans, cat_item=None, cat_store=None):
    """Produto de outra seção da loja não é o item, mesmo com nome parecido: "Carne moída" fica em Açougue › Bovinos, e o hambúrguer, em
    Congelados. Sem seção conhecida, não filtra. cat_item e cat_store: a categoria do item e a da loja (outside_section)."""
    if cat_item:
        cand = without_outside_section(item, cand, eans, cat_item, cat_store)
    firm = [c for c in cand if item_name.combines(item, c["nome"])]
    related = {c["secao"] for c in firm if c.get("secao") and related_section(item, c["secao"])}
    if related:  # entre os casados com certeza, fica quem está numa seção que fala do item: a almôndega de "carne moída" em Congelados › Pratos sai
        before = set(item_sections(item, store, [])) | related
        outside = [c for c in firm if c.get("secao") and not any(stores_direct.same_section(c["secao"], s) for s in before) and c.get("ean") not in eans]
        firm = [c for c in firm if c not in outside]
        cand = [c for c in cand if c not in outside]
        if outside:
            settings.log(f"seção da loja: fora de '{item}' por estar em outra seção: " + "; ".join(f"{c['nome'][:40]} ({c['secao']})" for c in outside[:3]))
    secs = item_sections(item, store, firm)
    if not secs:
        return cand, firm
    ok = [c for c in cand if c in firm or c.get("ean") in eans or not c.get("secao") or any(stores_direct.same_section(c["secao"], s) for s in secs)]
    if len(ok) < len(cand):
        settings.log(f"seção da loja: {len(cand) - len(ok)} produto(s) de outra seção fora de '{item}' ({', '.join(sorted({c['secao'] for c in cand if c not in ok})[:3])})")
    return ok, firm


def vtex_similar(key, region, item, cand, n=6):
    """Os parecidos da mesma seção da loja ("sobrecoxa" e "asa" para quem pediu "coxinha da asa"), na mesma medida (quilo ou litro), do mais
    barato
     para o mais caro: a página marca os que saem mais em conta. Só com seção de 2 níveis ou mais: "Açougue" sozinho junta boi,
     porco e frango."""
    account = {}
    for c in cand:
        if c.get("secao") and "/" in c["secao"]:
            account[c["secao"]] = account.get(c["secao"], 0) + 1
    if not account:
        return []
    sec = max(account, key=account.get)
    unit_id = {}
    for c in cand:
        if c.get("tam"):
            unit_id[c["tam"][1]] = unit_id.get(c["tam"][1], 0) + 1
    if not unit_id:
        return []
    unit = max(unit_id, key=unit_id.get)
    label = next((c["secao_nome"] for c in cand if c.get("secao") == sec and c.get("secao_nome")), "")
    facets = "/".join(f"category-{i}/{re.sub(r'[^a-z0-9]+', '-', part).strip('-')}" for i, part in enumerate(sec.split("/"), 1))
    findings = stores_direct.search_vtex(key, "", region, 40, facets=facets)
    if not any(p.get("secao", "").startswith(sec) for p in findings) and label:  # a loja não abriu a seção pelo caminho: busca pelo nome dela
        findings = stores_direct.search_vtex(key, label, region, 40)
    seen_items, out = {c["link"] for c in cand}, {}
    for p in findings:
        if p["link"] in seen_items or not p.get("tam") or p["tam"][1] != unit or not p.get("secao"):
            continue
        if not (p["secao"] == sec or p["secao"].startswith(sec + "/")):
            continue
        out.setdefault(p["link"], p)
    return sorted(out.values(), key=lambda p: p["preco"] / p["tam"][0])[:n]
