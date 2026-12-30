"""Uma busca inteira, do começo ao fim."""
import time

from ai import requests_economia as requests, search_prompts, usage
from data import config, files as data_files
from flyers import store_site, weekly
from helpers import dates, text_economia as text
from matching import vocabulary
from search import focused, merge, queue, results, silent_stores, without_ai
from services import options, price_drop, shopping_list
import settings
import state
from stores import find, map as map_mod, names, region, site_age, sites as sites_mod
import contextlib


def buscar():
    cfg = config.config_cru()
    cats = [c for c in (cfg.get("categorias") or list(settings.CATEGORIAS)) if c in settings.CATEGORIAS]
    minha = state.BUSCA.get("vez")  # A vez desta busca (a que passou do tempo não solta a da seguinte)
    state.BUSCA.update({"rodando": True, "erro": None, "avisos": [], "atual": 0, "total": len(cats), "etapa": None, "chamadas_ia": None})
    certa = False
    try:
        if not cfg.get("cep"):
            raise settings.ErroBusca("Salve o CEP em Configurações › Casa antes de buscar.")
        if search_prompts.sem_onde_buscar(cfg):
            raise settings.ErroBusca(search_prompts.SEM_LOJA_ONLINE)
        with merge._mescla_trava:  # daqui em diante, o encarte por foto juntado fica anotado para o fim da busca
            merge._MESCLAS_NA_BUSCA.clear()
            anterior = data_files.ler_json(settings.OFERTAS, {}) or {}
        antigas = {c.get("id"): c for c in (anterior.get("categorias") or []) if isinstance(c, dict)}
        novas, parciais, falhas = [], [], []
        relatorio = {"categorias": {}, "sem_preco": [], "falhas": []}
        usage._uso_local.chamadas = 0
        silent_stores.zera_consulta()
        tinha = any(isinstance(i, dict) and i.get("precos") for i in anterior.get("lista") or [])
        ia = options.ia_ligada(cfg)
        # primeiro o que não gasta IA: site das lojas, Shopee e folhetos guardados
        state.BUSCA.update({"etapa": "mercados da região", "total": 0})
        try:
            region.mercados_da_regiao(cfg)
        except Exception as e:  # noqa: BLE001
            settings.log(f"mercados da região: {e}")
        state.BUSCA.update({"etapa": "lojas no mapa", "total": 0})  # antes dos sites: na primeira busca, é o mapa que diz de quais lojas
        try:
            mapa = map_mod.lojas_do_mapa(cfg, cats)
        except Exception as e:  # noqa: BLE001
            mapa = {}
            settings.log(f"mapa: {e}")
        map_notice = map_mod.silent_notice(cfg, cats, mapa)
        state.BUSCA.update({"etapa": "sites das lojas", "total": 0})
        scripts, rel_s, ja = without_ai.busca_scripts(cfg, cats, ler_folhetos=ia)
        relatorio.update(rel_s)
        if not ia:  # sem IA: junta o que veio dos sites e o mapa ao resultado anterior
            if silent_stores._ninguem_respondeu(scripts):  # Nada a trocar, e a data da última busca continua a de antes
                raise settings.ErroBusca("As lojas não responderam. Os preços de antes continuam." if tinha else queue.NAO_RESPONDERAM)
            merge.mesclar_resultado(scripts, cfg, relatorio, mapa, completa=True)
            state.BUSCA["chamadas_ia"] = 0
            state.BUSCA["avisos"] = silent_stores._aviso_mudas(tinha) + map_notice
            if not scripts:
                state.BUSCA["avisos"] = ["Com a IA desligada, nenhum site trouxe preço agora" + ("; as lojas foram atualizadas pelo mapa." if mapa and not map_notice else "."), *map_notice]
            settings.log("busca sem IA: " + (", ".join(rel_s) or "nenhum site trouxe preço") + (", mapa atualizado" if mapa and not map_notice else ""))
            certa = True
            return
        cfg_ia = dict(cfg, _ja_tenho=ja, _mapa=mapa)
        state.BUSCA["total"] = len(cats)
        teste_web = []  # O teste rápido da busca na web, uma vez só, quando a IA diz que não buscou
        for i, cat_id in enumerate(cats, 1):
            state.BUSCA.update({"atual": i, "etapa": settings.CATEGORIAS[cat_id]["nome"].lower()})
            if cat_id == "online" and not search_prompts.online_pela_ia(cfg):
                continue  # nenhuma loja marcada, ou só as que já vieram pela API
            settings.log(f"buscando {cat_id}")
            try:
                try:
                    cat, parcial = results.normalizar(cat_id, requests.chamar_ai_task(usage.tarefa_ia("busca"), search_prompts.instrucoes_para(cat_id, cfg_ia)), cfg)
                except settings.ErroCota:
                    state.BUSCA["etapa"] = settings.CATEGORIAS[cat_id]["nome"].lower() + " (a IA pediu uma pausa, tentando de novo em 1 minuto)"
                    settings.log("cota da IA: esperando 60 s")
                    time.sleep(settings.ESPERA_COTA)
                    state.BUSCA["etapa"] = settings.CATEGORIAS[cat_id]["nome"].lower()
                    cat, parcial = results.normalizar(cat_id, requests.chamar_ai_task(usage.tarefa_ia("busca"), search_prompts.instrucoes_para(cat_id, cfg_ia)), cfg)
            except settings.ErroBusca as e:
                if isinstance(e, settings.ErroCota):
                    raise
                erro, de_novo = str(e), None
                if "não usou a busca na web" in erro:
                    # a IA disse que não tem busca: o teste rápido confirma. Com a busca funcionando, pergunta de novo uma
                    # vez; sem resposta outra vez, fica o resultado anterior desta categoria. Sem a busca, para com o aviso
                    if not teste_web:
                        teste_web.append(requests.testar_ia("busca").get("ok") is True)
                    if not teste_web[0]:
                        raise
                    settings.log(f"{cat_id}: a IA respondeu que não buscou, mas o teste da busca na web passou; pergunto de novo")
                    try:
                        de_novo = results.normalizar(cat_id, requests.chamar_ai_task(usage.tarefa_ia("busca"), search_prompts.instrucoes_para(cat_id, cfg_ia)), cfg)
                    except settings.ErroCota:
                        raise
                    except settings.ErroBusca:
                        erro = "a IA não trouxe nada da busca na web desta vez"
                elif any(t in erro for t in ("Falta uma IA", "não tem acesso", "não tem permissão", "assistente de conversa")):
                    raise
                if de_novo is None:
                    falhas.append(f"{settings.CATEGORIAS[cat_id]['nome']}: {erro}")
                    relatorio["categorias"][cat_id] = {"ok": False, "erro": erro[:200]}
                    if cat_id in antigas:
                        novas.append(antigas[cat_id])
                    continue
                cat, parcial = de_novo
            novas.append(cat)
            parciais.append(parcial)
            relatorio["categorias"][cat_id] = {"ok": True, "ofertas": len(cat["ofertas"]), "lojas": len(cat["lojas"]),
                                               "precos": sum(len(v["precos"]) for v in parcial.values())}
        falhou_tudo = not novas or len(falhas) == len(cats)
        # O que não deu para conferir agora (a loja que não respondeu, a categoria em que a IA falhou) continua como estava
        sem_ia = [c for c, r in relatorio["categorias"].items() if not r["ok"]]
        fica, velhas = merge._o_que_fica(anterior, antigas, cats, sem_ia, set(shopping_list.nomes_da_lista(cfg)))
        parciais.insert(0, fica)
        if scripts:  # por último: o preço do site da loja vale mais que o que a busca na web achou
            falhou_tudo = falhou_tudo and silent_stores._ninguem_respondeu(scripts)
            focused.juntar_focada(novas, parciais, scripts)
        focused.juntar_focada(novas, parciais, velhas)
        if mapa:
            find.aplica_mapa(novas, mapa, cfg)
        # lojas que a busca acabou de achar (ainda não estavam no resultado anterior): o folheto delas também
        ja_vistas = {text.norm(x["loja"]) for x in relatorio.get("folhetos") or []}
        novas_lojas = [l for l in weekly.lojas_folheto(cfg, cats, novas, ja) if text.norm(l["nome"]) not in ja_vistas]
        if novas_lojas:
            try:
                fo2, st2 = weekly.busca_folhetos(cfg, novas_lojas)
            except Exception as e:  # noqa: BLE001
                fo2, st2 = [], {}
                settings.log(f"folhetos: {e}")
            if fo2:
                focused.juntar_focada(novas, parciais, fo2)
                falhou_tudo = False
            weekly.juntar_folheto_status(relatorio, st2)
        folheto = {text.norm(x["loja"]) for x in relatorio.get("folhetos") or [] if x.get("ofertas")} | {text.norm(n) for v in ja.values() for n in v}
        ignorar_ids = set((cfg.get("lojas") or {}).get("ignorar") or [])
        sites = [a for a in ((cfg.get("lojas") or {}).get("adicionar") or [])
                 if isinstance(a, dict) and text.url_ok(a.get("site")) and a.get("categoria") in cats and text.texto(a.get("nome"), 60)
                 and text.norm(text.texto(a["nome"], 60).split(",")[0]) not in folheto and not names.loja_ignorada(a["nome"], a["categoria"], ignorar_ids)]
        state.BUSCA["total"] = len(cats) + len(sites)
        for j, loja in enumerate(sites, 1):
            loja = {"nome": text.texto(loja["nome"], 60).split(",")[0].strip(), "site": loja["site"], "categoria": loja["categoria"]}
            state.BUSCA.update({"atual": len(cats) + j, "etapa": "encarte de " + loja["nome"]})
            try:
                cat_e, parcial_e = store_site.ler_encarte(loja, cfg)
            except settings.ErroBusca as e:
                falhas.append(f"Encarte de {loja['nome']}: {e}")
                continue
            alvo = next((c for c in novas if c.get("id") == cat_e["id"]), None)
            if alvo is None:
                novas.append(cat_e)
            else:
                store_site.juntar_categoria(alvo, cat_e)
            parciais.append(parcial_e)
            falhou_tudo = False
        # lojas do raio que a busca achou com site, mas sem nenhum preço: tenta ler o encarte do site
        com_preco = {r for parcial in parciais for ent in parcial.values() for r in list(ent["precos"]) + [t["rede"] for t in ent["tamanhos"]]}
        manuais = {text.norm(l["nome"]) for l in sites} | folheto
        ignorar = set((cfg.get("lojas") or {}).get("ignorar") or [])
        try:
            raio = float(cfg.get("raio_km") or 2)
        except (TypeError, ValueError):
            raio = 2.0
        auto = []
        for c in novas:
            if c.get("id") not in cats or c.get("id") == "online":
                continue
            nomes = {r["id"]: r["nome"] for r in c.get("redes") or []}
            ofertou = {o["rede"] for o in c.get("ofertas") or []}
            for l in c.get("lojas") or []:
                rid = l.get("rede")
                d = l.get("distancia_km")
                if (text.url_ok(l.get("site")) and rid not in ofertou and rid not in com_preco and rid not in ignorar
                        and (d is None or d <= raio) and text.norm(nomes.get(rid, "")) not in manuais):
                    auto.append((c, l, nomes.get(rid, rid)))
        for c, l, nome in auto[:settings.AUTO_ENCARTES if options.opcao("encartes_auto", cfg) else 0]:
            state.BUSCA.update({"etapa": "encarte de " + nome})
            try:
                cat_e, parcial_e = store_site.ler_encarte({"nome": nome, "site": l["site"], "categoria": c["id"]}, cfg)
            except settings.ErroBusca as e:
                l["site_sem_encarte"] = True
                settings.log(f"encarte automático de {nome}: {e}")
                continue
            if not cat_e["ofertas"] and not parcial_e:
                l["site_sem_encarte"] = True
                continue
            store_site.juntar_categoria(c, cat_e)
            parciais.append(parcial_e)
            l["encarte_auto"] = True
            l["fontes"] = sorted(set(l.get("fontes") or []) | {"Encarte"})
        lista = results.juntar_categorias(parciais, results.setores_da_lista(cfg))
        if falhou_tudo:
            if silent_stores.MUDAS and falhas:
                raise settings.ErroBusca("As lojas e a IA não responderam. " + ("Os preços de antes continuam." if tinha else "Tente de novo."))
            raise settings.ErroBusca(falhas[0] if falhas else "A busca não trouxe resultados.")
        # itens que ninguém achou: uma pergunta só sobre eles
        faltam = [n for n in shopping_list.nomes_da_lista(cfg) if n not in lista]
        if faltam and options.opcao("itens_sem_preco", cfg):
            state.BUSCA.update({"etapa": f"{len(faltam)} item(ns) sem preço"})
            try:
                focused.juntar_focada(novas, parciais, focused.busca_focada(cfg, faltam, cats))
                lista = results.juntar_categorias(parciais, results.setores_da_lista(cfg))
            except settings.ErroBusca as e:
                settings.log(f"busca dos itens sem preço: {e}")
        with merge._mescla_trava:
            # o encarte por foto lido enquanto a busca rodava (já gravado pelo mesclar_resultado) entra também: senão, o resultado dela
            # apagaria o dele
            if merge._MESCLAS_NA_BUSCA:
                focused.juntar_focada(novas, parciais, merge._MESCLAS_NA_BUSCA)
                merge._MESCLAS_NA_BUSCA.clear()
                lista = results.juntar_categorias(parciais, results.setores_da_lista(cfg))
            relatorio["sem_preco"] = [n for n in shopping_list.nomes_da_lista(cfg) if n not in lista]
            relatorio["sugestoes"] = vocabulary.sugestoes_para(relatorio["sem_preco"])
            relatorio["falhas"] = falhas
            relatorio["chamadas_ia"] = usage._uso_local.chamadas
            state.BUSCA["chamadas_ia"] = usage._uso_local.chamadas
            sites_mod.marca_fontes(novas)
            costume = results.precos_de_costume()
            itens_of = [results.item_ofertas(p, v, costume) for p, v in lista.items()]
            results.guardar_similares(itens_of)
            data_files.gravar_json(settings.OFERTAS, {
                "versao": 2, "gerado_em": dates.agora(), "origem": "ia_home_assistant",
                "lista": itens_of,
                "categorias": novas,
                "relatorio": relatorio,
            })
        state.BUSCA["avisos"] = (["Algumas buscas falharam e mantive o resultado anterior: " + " | ".join(falhas)] if falhas else []) + silent_stores._aviso_mudas(tinha) + map_notice
        settings.log(f"busca concluída com {usage._uso_local.chamadas} chamada(s) de IA" + (f"; sem preço: {', '.join(relatorio['sem_preco'])}" if relatorio["sem_preco"] else ""))
        certa = True
    except settings.ErroBusca as e:
        state.BUSCA["erro"] = str(e)
        settings.log(f"busca falhou: {e}")
    except Exception as e:  # noqa: BLE001
        state.BUSCA["erro"] = settings.com_motivo(settings.BUSCA_FALHOU, e)
    finally:
        with merge._mescla_trava:
            merge._MESCLAS_NA_BUSCA.clear()
        with contextlib.suppress(OSError):
            vocabulary.grava_vocab()
        if certa:
            _sites_da_busca()
        queue._solta(minha)
        if certa:
            try:
                price_drop.avisar_o_que_baixou()
            except Exception as e:  # noqa: BLE001  (o aviso nunca atrapalha a busca)
                settings.log(f"Aviso do que baixou de preço: {e}")


def _sites_da_busca(itens=None):
    """No fim da busca, antes de a página ler o resultado e do aviso do que baixou: desde quando existe o site de cada loja
    da internet que apareceu (com `itens`, só os deles)."""
    try:
        site_age.conferir_sites(itens=itens)
    except Exception as e:  # noqa: BLE001  (nunca atrapalha a busca)
        settings.log(f"sites das lojas: {e}")
