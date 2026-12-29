"""As mudanças feitas fora da tela, para a página juntar com as dela."""
import json

from assistant import common, run as assistant_run, store_tools
from data import config
from helpers import dates, text_economia as text
from services import shopping_list
import state
from assistant import schema
import contextlib


def _no_diario(mudancas, rev):
    """Anota as mudanças de fora da tela (a lista do HA, o CorrerIA, o InventarIA), para o PUT de uma página com a revisão anterior juntar.
    Ficam as últimas DIARIO_MAX; a revisão que perde uma parte delas não é mais juntada (_sem_juntar)."""
    state.DIARIO.extend(dict(m, rev=rev) for m in mudancas)
    if len(state.DIARIO) > state.DIARIO_MAX:
        state.DIARIO_CORTE["rev"] = max(state.DIARIO_CORTE["rev"], state.DIARIO[-state.DIARIO_MAX - 1]["rev"])
        del state.DIARIO[:-state.DIARIO_MAX]


def _da_pagina(rev, pagina):
    """Guarda que a revisão foi gravada por esta página (o cabeçalho X-Pagina), para o Salvar seguinte dela não dar conflito."""
    if pagina:
        state.REV_PAGINA[rev] = pagina
        for velha in sorted(state.REV_PAGINA)[:-state.DIARIO_MAX]:
            del state.REV_PAGINA[velha]


def _sem_juntar(base, cur, pagina):
    """A página gravou com a revisão base, e a de agora é cur: alguma entre as duas não está inteira no diário nem foi gravada por esta
    mesma página (outro aparelho, a cor, restaurar, Começar do zero, ou o diário que se perdeu ao reiniciar)? Então juntar perderia o que
    ela trouxe: a página recebe o que está gravado, e a pessoa confere."""
    if cur <= base:
        return False
    if cur - base > state.DIARIO_MAX:
        return True
    no_diario = {d["rev"] for d in state.DIARIO if d["rev"] > state.DIARIO_CORTE["rev"]}
    return any(r not in no_diario and not (pagina and state.REV_PAGINA.get(r) == pagina) for r in range(base + 1, cur + 1))


def aplicar_diario(cfg, d):
    if d.get("repor"):  # A compra anotada pelo CorrerIA que também recomeçou a Reposição do item
        aplicar_diario(cfg, {"tipo": "repor", "item": d["repor"]})
    if d["tipo"] == "cfg":  # Uma escolha gravada fora da tela (o Comparar pelo sentido, em Integrações)
        cfg[d["chave"]] = d["valor"]
        return
    if d["tipo"] == "refaz":  # A mesma ferramenta de novo, na configuração da página que gravou com a revisão velha
        with contextlib.suppress(schema.ErroFerramenta):
            assistant_run.FERR_IMPL[d["nome"]](dict(d["args"]), cfg, {})
        return
    if d["tipo"] == "loja":  # Uma loja deixada ou acompanhada de novo pelo CorrerIA
        store_tools._aplicar_loja(cfg, d["rede"], d["ativa"], d.get("manter"), d.get("mkt"))
        return
    if d["tipo"] == "nova_lista":  # Uma lista pronta criada pelo CorrerIA
        if not any(isinstance(x, dict) and (x.get("id") == d["lista_pronta"]["id"] or text.norm(x.get("nome")) == text.norm(d["lista_pronta"]["nome"])) for x in cfg.get("listas") or []):
            if d["lista_pronta"].get("padrao") is True:
                for x in cfg.get("listas") or []:
                    if isinstance(x, dict):
                        x.pop("padrao", None)
            cfg.setdefault("listas", []).append(dict(d["lista_pronta"]))
        config.normalizar_listas_padrao(cfg)
        return
    if d["tipo"] == "cupom":  # Um cupom guardado pelo CorrerIA
        if not any(isinstance(k, dict) and k.get("id") == d["cupom"]["id"] for k in cfg.get("cupons_meus") or []):
            cfg.setdefault("cupons_meus", []).append(dict(d["cupom"]))
        return
    if d["tipo"] == "repor":  # Um item da Reposição posto, mudado ou reposto pelo CorrerIA (o item inteiro, pelo id ou pelo nome)
        novo = d["item"]
        outros = [r for r in cfg.get("reposicao") or [] if not (isinstance(r, dict) and (r.get("id") == novo["id"] or text.norm(r.get("nome")) == text.norm(novo["nome"])))]
        cfg["reposicao"] = [*outros, dict(novo)]
        return
    if d["tipo"] == "nome":  # Renomeado na lista do Home Assistant
        shopping_list.renomear_item(cfg, d["produto"], d["para"])
        return
    if d["tipo"] == "reabriu":  # Reaberto na lista do Home Assistant
        shopping_list.reabre_item(cfg, d["produto"], d.get("data"), d.get("listas"))
        return
    lista = cfg.setdefault("lista", [])
    k = text.norm(d["produto"])
    idx = {text.norm(config.nome_item(i)): i for i in lista if isinstance(i, dict)}
    item = idx.get(k)
    if d["tipo"] == "saiu":  # tirado pelo CorrerIA: sai da lista e fica no histórico
        if item:
            lista.remove(item)
            shopping_list.vai_pro_historico(cfg, item, d.get("data") or dates.hoje_br())
        return
    if not item:
        if isinstance(d.get("item"), dict):  # posto pelo CorrerIA (talvez de volta do histórico)
            item = json.loads(json.dumps(d["item"]))
            cfg["historico"] = [h for h in cfg.get("historico") or [] if not (isinstance(h, dict) and text.norm(h.get("produto")) == k)]
        else:
            item = {"produto": d["produto"], "compras": [], "origem": "ha"}
        lista.append(item)
    if d.get("lista"):  # posto numa lista pronta pelo CorrerIA; O comprado nesta rodada volta a faltar
        if d["lista"] not in item.setdefault("listas", []):
            item["listas"].append(d["lista"])
        for l in cfg.get("listas") or []:
            if isinstance(l, dict) and l.get("id") == d["lista"]:
                shopping_list._volta_a_faltar(l, k)
    if d["tipo"] == "compra" and d.get("data"):
        if d["data"] not in item.setdefault("compras", []):
            item["compras"].append(d["data"])
        if d["data"] == dates.hoje_br() or d.get("marca"):  # Marca, a compra de uma nota fiscal de outro dia
            shopping_list.marca_comprado(cfg, d["produto"])
    if d["tipo"] == "campos":  # A quantidade e o setor mudados pelo CorrerIA
        common._aplicar_campos(item, d["campos"])
