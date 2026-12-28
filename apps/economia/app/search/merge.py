"""O resultado novo junto com o de antes."""
import copy
import threading

from data import files as data_files
from helpers import dates, text
from matching import vocabulary
from search import focused, results, silent_stores
from services import shopping_list
import settings
import state
from stores import find, region, sites

_mescla_trava = threading.Lock()
_MESCLAS_NA_BUSCA = []  # o que foi juntado de fora (o encarte por foto) enquanto a busca rodava: ela junta no fim


def _precos_de(anterior):
    """{produto: preços, tamanhos, links…} do ofertas.json, do jeito que o juntar_categorias recebe."""
    base = {}
    for i in anterior.get("lista") or []:
        if isinstance(i, dict) and i.get("produto"):
            base[i["produto"]] = {"precos": dict(i.get("precos") or {}), "base": i.get("base"), "vistos": dict(i.get("vistos") or {}),
                                  "tamanhos": list(i.get("tamanhos") or []), "links": dict(i.get("links") or {}),
                                  "similares": list(i.get("similares") or []),
                                  "a_parte": {r: v for r, v in (i.get("a_parte") or {}).items() if v == "tamanho"}}
    return base


def _tira_redes(ent, fora):
    """Tira do item os preços, os tamanhos e os similares das lojas `fora` (os ids)."""
    for k in ("precos", "links", "vistos", "a_parte"):
        ent[k] = {rid: v for rid, v in ent[k].items() if rid not in fora}
    for k in ("tamanhos", "similares"):
        ent[k] = [t for t in ent[k] if not (isinstance(t, dict) and t.get("rede") in fora)]


def _o_que_fica(anterior, antigas, cats, sem_ia, nomes):
    """Do resultado de antes, o que a busca com a IA (que faz a lista toda de novo) não pôde conferir: o preço da loja
    que não respondeu pelo item e os da categoria em que a IA falhou (sem_ia). Devolve (os preços por item, [as categorias só
    com essas lojas, e as ofertas da que não respondeu nada])."""
    nome_de = {r.get("id"): r.get("nome") or "" for c in antigas.values() for r in c.get("redes") or [] if isinstance(r, dict)}
    pre_falhas, base = {c[:4] + "-" for c in sem_ia}, {}
    for prod, ent in _precos_de(anterior).items():
        if prod not in nomes:
            continue
        redes = set(ent["precos"]) | {t.get("rede") for t in ent["tamanhos"] + ent["similares"] if isinstance(t, dict)}
        # E o que veio pelo Google Shopping, quando ele não respondeu pelo item (o limite do SerpApi acabou no meio)
        sem_google = {rid for rid, v in ent["vistos"].items() if (v or {}).get("via") == "api"} if silent_stores._mudo(prod, "Google Shopping") else set()
        _tira_redes(ent, {rid for rid in redes if not silent_stores._mudo(prod, nome_de.get(rid, ""))
                          and not ((str(rid)[:5] in pre_falhas or rid in sem_google) and not silent_stores.CONSULTA.get((text.norm(prod), text.norm(nome_de.get(rid, "")))))})
        if ent["precos"] or ent["tamanhos"]:
            base[prod] = ent
    ficam = {rid for ent in base.values() for rid in list(ent["precos"]) + [t["rede"] for t in ent["tamanhos"] + ent["similares"]]}
    mudas = {text.norm(x) for x in silent_stores.MUDAS}
    ficam |= {rid for rid, nome in nome_de.items() if text.norm(nome) in mudas}
    velhas = []
    for cid, c in antigas.items():
        ids = {r["id"] for r in c.get("redes") or [] if r.get("id") in ficam}
        if cid in cats and cid not in sem_ia and ids:
            velhas.append((dict(c, redes=[r for r in c["redes"] if r["id"] in ids], cupons=[], contas=[],
                                lojas=[dict(l, fontes=l.get("fontes") or []) for l in c.get("lojas") or [] if l.get("rede") in ids],
                                ofertas=[o for o in c.get("ofertas") or [] if text.norm(nome_de.get(o.get("rede"), "")) in mudas]), {}))
    return base, velhas


def mesclar_resultado(resultado, cfg, extra=None, mapa=None, completa=False, novas_lojas=False, fora_da_busca=False):
    """Junta [(categoria, parcial)] ao ofertas.json atual, sem apagar o resto. Devolve a lista de preços juntada.
    fora_da_busca: veio de fora da busca (o encarte por foto); com uma busca rodando, ela junta isso de novo no fim."""
    with _mescla_trava:
        if fora_da_busca and state.BUSCA["rodando"]:
            _MESCLAS_NA_BUSCA.extend(copy.deepcopy(resultado))
        anterior = data_files.ler_json(settings.OFERTAS, {}) or {}
        novas = [c for c in (anterior.get("categorias") or []) if isinstance(c, dict)]
        base = _precos_de(anterior)
        # a loja que acabou de ser consultada pelo site manda: o preço antigo dela para o item sai (mesmo se agora não achou nada). Assim um produto
        # casado errado numa busca antiga ("Limpador … e Álcool" no álcool perfumado) não fica para sempre. A que não respondeu pelo item não manda:
        # o preço de antes dela continua
        for cat, _ in resultado:
            buscados, redes_b = set(cat.get("_buscados") or []), set(cat.get("_redes_buscadas") or [])
            if not buscados or not redes_b:
                continue
            # a mesma loja em outra categoria também sai: o Fort que era "mercado que entrega" e agora é loja do bairro
            nome_de = {r["id"][5:]: r["nome"] for r in cat.get("redes") or []}
            redes_b |= {pre + rid[5:] for rid in list(redes_b) for pre in ("merc-", "farm-", "pets-", "onli-") if len(rid) > 5}
            for prod, ent in base.items():
                if text.norm(prod) in buscados:
                    _tira_redes(ent, {rid for rid in redes_b if not silent_stores._mudo(prod, nome_de.get(rid[5:], ""))})
        parciais = [base]
        focused.juntar_focada(novas, parciais, resultado)
        if completa:  # busca feita: nenhuma loja está mais "esperando a próxima busca"
            for c in novas:
                for l in c.get("lojas") or []:
                    l.pop("nova", None)
        if mapa:
            find.aplica_mapa(novas, mapa, cfg, marcar_novas=novas_lojas)
        region.aplica_regiao(novas, cfg)
        sites.marca_fontes(novas)
        lista = results.juntar_categorias(parciais, results.setores_da_lista(cfg))
        relatorio = anterior.get("relatorio") if isinstance(anterior.get("relatorio"), dict) else {}
        relatorio["sem_preco"] = [n for n in shopping_list.nomes_da_lista(cfg) if n not in lista]
        relatorio["sugestoes"] = vocabulary.sugestoes_para(relatorio["sem_preco"])
        # O do SerpApi não ficava guardado, e com a IA desligada as Lojas diziam que a Amazon não tinha de onde tirar o preço
        for k in ("diretas", "shopee", "aliexpress", "folhetos", "google_shopping", "amazon", "mercadolivre"):
            if k in (extra or {}):
                relatorio[k] = extra[k]
            elif completa:  # a busca de tudo refaz o relatório: a fonte desligada sai
                relatorio.pop(k, None)
        costume = results.precos_de_costume()
        itens_of = [results.item_ofertas(p, v, costume) for p, v in lista.items()]
        results.guardar_similares(itens_of)
        data_files.gravar_json(settings.OFERTAS, dict(anterior, versao=2, origem="ia_home_assistant", gerado_em=dates.agora() if completa else anterior.get("gerado_em") or dates.agora(),
                                  atualizado_em=dates.agora(), lista=itens_of,
                                  categorias=novas, relatorio=relatorio))
        return lista
