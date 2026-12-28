"""A seção da loja onde o item fica."""
import re

from helpers import text
from matching import barcodes, item_name, vocabulary
from search import results
import settings
from stores import direct as stores_direct


def secoes_do_item(item, loja, firmes):
    """As seções da loja onde o item fica: as dos produtos casados com certeza agora e as aprendidas antes."""
    secs = {c["secao"] for c in firmes if c.get("secao")}
    return secs | set((((barcodes.casados().get(text.norm(item)) or {}).get("secoes") or {}).get(loja)) or [])


def secao_afim(item, sec):
    """A seção fala do item? ("carne moída bovina" e "Açougue › Bovinos": "bovin…"). Compara o começo das palavras,
    porque a seção vem no plural ou no masculino ("Carnes", "Bovinos")."""
    ws = [w for parte in sec.split("/") for w in parte.split() if len(w) >= 4]
    for a in vocabulary.alternativas(item):
        for w in vocabulary.palavras_busca(a):
            if len(w) >= 4 and any(x.startswith(w[:max(4, len(w) - 2)]) for x in ws):
                return True
    return False


# 1.110.2 (a simulação: a ração «… Arroz Integral» no «Arroz integral», o «Extrato de Própolis» no «Extrato de tomate»): a
# seção de bicho só vale para o item de pet shop; a de saúde, numa loja de outra categoria, só para o item de farmácia
SECOES_PET = {"pet", "pets", "petshop", "cachorro", "cachorros", "cao", "caes", "gato", "gatos", "aquario", "aquarismo", "racao",
              "racoes", "roedores", "passaros", "filhotes"}
SECOES_SAUDE = {"saude", "saudaveis", "saudavel", "medicamento", "medicamentos", "remedio", "remedios", "suplemento", "suplementos",
                "vitamina", "vitaminas", "farmacia", "manipulados"}


def secao_de_fora(secao, cat_item, cat_loja):
    """A seção da loja é de bicho ou de saúde e o item não é (cat_item: a categoria do item; sem ela, nada sai)."""
    if not cat_item or not secao:
        return False
    ws = set(text.norm(str(secao).replace("/", " ")).split())
    return bool((cat_item != "petshops" and ws & SECOES_PET) or (cat_item != "farmacias" and cat_loja != cat_item and ws & SECOES_SAUDE))


def sem_secao_de_fora(item, cand, eans, cat_item, cat_loja):
    """Os produtos sem os de seção de bicho ou de saúde (secao_de_fora); o do código de barras do item fica."""
    fora = [c for c in cand if c.get("ean") not in eans and secao_de_fora(c.get("secao"), cat_item, cat_loja)]
    if fora:
        settings.log(f"seção da loja: fora de '{item}' por ser de bicho ou de saúde: " + "; ".join(f"{c['nome'][:40]} ({c['secao']})" for c in fora[:3]))
    return [c for c in cand if c not in fora]


def categoria_do_item(nome, setores, achou, secoes=()):
    """A categoria do item: a do setor escolhido na lista; sem ele, a de pet shop ou de farmácia quando metade ou
    mais dos achados pelo nome estão numa seção de bicho ou de saúde (a ração no corredor de pet do mercado), e então a das
    lojas que mais o acharam pelo nome (no empate, mercados); None se nenhuma achou. achou: {categoria: lojas}."""
    s = (setores or {}).get(text.norm(nome))
    if s:
        return s
    secoes = [set(text.norm(str(x).replace("/", " ")).split()) for x in secoes or () if x]
    for cat, palavras in (("petshops", SECOES_PET), ("farmacias", SECOES_SAUDE)):
        if secoes and 2 * sum(1 for ws in secoes if ws & palavras) >= len(secoes):
            return cat
    conta = {c: len(ks) for c, ks in (achou or {}).items() if c in results.SETORES}
    return max(sorted(conta), key=lambda c: (conta[c], c == "mercados")) if conta else None


def filtra_secao(item, loja, cand, eans, cat_item=None, cat_loja=None):
    """Produto de outra seção da loja não é o item, mesmo com nome parecido: "Carne moída" fica em Açougue › Bovinos e
    o hambúrguer em Congelados. É o mesmo sinal que o app da loja usa. Sem seção conhecida, não filtra. cat_item e cat_loja:
    a categoria do item e a da loja (secao_de_fora)."""
    if cat_item:
        cand = sem_secao_de_fora(item, cand, eans, cat_item, cat_loja)
    firmes = [c for c in cand if item_name.combina(item, c["nome"])]
    afins = {c["secao"] for c in firmes if c.get("secao") and secao_afim(item, c["secao"])}
    if afins:  # entre os casados com certeza, fica quem está numa seção que fala do item: a almôndega de "carne moída" em Congelados › Pratos sai
        antes = set(secoes_do_item(item, loja, [])) | afins
        fora = [c for c in firmes if c.get("secao") and not any(stores_direct.mesma_secao(c["secao"], s) for s in antes) and c.get("ean") not in eans]
        firmes = [c for c in firmes if c not in fora]
        cand = [c for c in cand if c not in fora]
        if fora:
            settings.log(f"seção da loja: fora de '{item}' por estar em outra seção: " + "; ".join(f"{c['nome'][:40]} ({c['secao']})" for c in fora[:3]))
    secs = secoes_do_item(item, loja, firmes)
    if not secs:
        return cand, firmes
    ok = [c for c in cand if c in firmes or c.get("ean") in eans or not c.get("secao") or any(stores_direct.mesma_secao(c["secao"], s) for s in secs)]
    if len(ok) < len(cand):
        settings.log(f"seção da loja: {len(cand) - len(ok)} produto(s) de outra seção fora de '{item}' ({', '.join(sorted({c['secao'] for c in cand if c not in ok})[:3])})")
    return ok, firmes


def similares_vtex(chave, regiao, item, cand, n=6):
    """Os parecidos da mesma seção da loja ("sobrecoxa" e "asa" para quem pediu "coxinha da asa"), na mesma medida (quilo ou litro), do mais barato
    para o mais caro: a página marca os que saem mais em conta (antes, só esses). Só com seção de 2 níveis ou mais: "Açougue" sozinho junta boi,
    porco e frango."""
    conta = {}
    for c in cand:
        if c.get("secao") and "/" in c["secao"]:
            conta[c["secao"]] = conta.get(c["secao"], 0) + 1
    if not conta:
        return []
    sec = max(conta, key=conta.get)
    unid = {}
    for c in cand:
        if c.get("tam"):
            unid[c["tam"][1]] = unid.get(c["tam"][1], 0) + 1
    if not unid:
        return []
    un = max(unid, key=unid.get)
    rotulo = next((c["secao_nome"] for c in cand if c.get("secao") == sec and c.get("secao_nome")), "")
    facetas = "/".join(f"category-{i}/{re.sub(r'[^a-z0-9]+', '-', parte).strip('-')}" for i, parte in enumerate(sec.split("/"), 1))
    achados = stores_direct.busca_vtex(chave, "", regiao, 40, facetas=facetas)
    if not any(p.get("secao", "").startswith(sec) for p in achados) and rotulo:  # a loja não abriu a seção pelo caminho: busca pelo nome dela
        achados = stores_direct.busca_vtex(chave, rotulo, regiao, 40)
    vistos, out = {c["link"] for c in cand}, {}
    for p in achados:
        if p["link"] in vistos or not p.get("tam") or p["tam"][1] != un or not p.get("secao"):
            continue
        if not (p["secao"] == sec or p["secao"].startswith(sec + "/")):
            continue
        out.setdefault(p["link"], p)
    return sorted(out.values(), key=lambda p: p["preco"] / p["tam"][0])[:n]
