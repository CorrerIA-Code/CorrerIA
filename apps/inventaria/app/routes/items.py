"""Rotas: o inventário, os itens, os cômodos e as categorias."""
from shared import access_control

from services import charts_inventaria as graficos
from shared import nfce
from integrations import receipt_mail
from ai import requests_inventaria as requests
from data import backup, store, tables
from helpers import text_inventaria as text
from integrations import apps as integrations_apps, cronologia, economia, gerencia, image_search, memoria, notebook, notify, resolvia
from services import (
    access, devices, email_receipt, enabled, manual_recall, news, news_settings, numbers,
    photos, receipts as services_receipts, repair_or_replace, sale, warranty,
)
import settings


def r_acesso(h, query):
    try:
        h.send_json(access.ACESSO.estado(h.headers.get("X-Remote-User-Id")) if h.command == "GET" else access.ACESSO.mudar(h.headers.get("X-Remote-User-Id"), h.read_body()))
    except access_control.ErroAcesso as e:
        raise settings.ApiError(e.status, e.frase) from None


def de_quem_abre(h, app, valor):
    """O caminho para outro app só vai para quem abre esse app."""
    return valor if valor and access_control.abre(access.ACESSO.share, app, h.headers.get("X-Remote-User-Id")) else None


def r_data(h, query):
    store.STORE.reabrir()
    integrations_apps.correria_conferir()
    numbers.indicadores_talvez()
    with store.STORE.lock:
        out = store.STORE.public()
    out.update({"version": settings.VERSION, "user": h.user(), "nao_abriu": store.STORE.ruim, "voltou": store.STORE.voltou,
                "sem_banco": bool(store.BANCO.falhou),  # Os dados não passaram para o banco e seguem nos arquivos de antes
                "settings": {"ai_entity": store.STORE.settings.get("ai_entity") or "", "ai_search": store.STORE.settings.get("ai_search") or "",
                             "ai_chat": store.STORE.settings.get("ai_chat") or "",
                             "voice_stt": store.STORE.settings.get("voice_stt") or "", "ai": requests.ai_enabled(), "zones": enabled.zones_enabled(), "bens": enabled.bens_enabled(), "itens": enabled.itens_enabled(), "consumiveis": enabled.consumiveis_enabled(), "cons_comodo": store.STORE.settings.get("cons_comodo") is True, "ha_sensors": enabled.sensors_enabled(),
                             "news": news_settings.news_enabled(), "news_every": news_settings.news_every(), "news_notify": news_settings.news_notify_target(), "correria": integrations_apps.correria_enabled(),
                             "news_hora": news_settings.news_hora(), "news_aviso": news_settings.news_aviso(), "news_para": news_settings.news_para_salvo(),
                             "news_apps": store.STORE.settings.get("news_apps") is True, "news_pc": store.STORE.settings.get("news_pc") is True,
                             "accent": enabled.app_accent(), "accent_daily": enabled.app_accent_daily(), "deprec": store.STORE.settings.get("deprec") is True,
                             "garantia": warranty.garantia_enabled(), "memoria": store.STORE.settings.get("memoria") is True, "aparelhos": devices.aparelhos_on(), "luz": devices.luz_on(), "pecas": devices.pecas_on(),
                             "garantia_aviso": store.STORE.settings.get("garantia_aviso") is True, "devolver_aviso": store.STORE.settings.get("devolver_aviso") is True, "garantia_hora": warranty.garantia_hora(), "garantia_para": warranty.garantia_para(), "garantia_cartao": store.STORE.settings.get("garantia_cartao") is True, "venda_apps": store.STORE.settings.get("venda_apps") is True, "nota_email": store.STORE.settings.get("nota_email") is True, "nota_separada": gerencia.separada_on(),
                             "anexos": store.STORE.settings.get("anexos") is True,
                             "nfce_ignorar": nfce.regras_ignorar(store.STORE.settings.get("nfce_ignorar")),
                             # Gráficos › Ordem dos cartões (só os que existem; um cartão novo entra no fim, ligado)
                             "graficos_ordem": graficos.cartoes_graficos(store.STORE.settings.get("graficos_ordem")),
                             "graficos_ocultos": graficos.cartoes_graficos(store.STORE.settings.get("graficos_ocultos")),
                             # Agora › Ordem dos cartões
                             "agora_ordem": graficos.ordem_agora(store.STORE.settings.get("agora_ordem")),
                             "agora_ocultos": graficos.cartoes_graficos(store.STORE.settings.get("agora_ocultos"), graficos.AGORA_CARTOES),
                             # Relatório › Ordem dos cartões (o PDF segue a mesma)
                             "relatorio_ordem": graficos.cartoes_graficos(store.STORE.settings.get("relatorio_ordem"), graficos.REL_CARTOES),
                             "relatorio_ocultos": graficos.cartoes_graficos(store.STORE.settings.get("relatorio_ocultos"), graficos.REL_CARTOES),
                             "backup_auto": backup.backup_auto()},
                "prazos": tables.law(),  # Os dias do Devolver, para a tela fazer a mesma conta
                "vida": repair_or_replace.VIDA,  # quantos anos dura cada tipo, antes do que a casa mudou (o anos da categoria)
                "notebook": notebook.nb_info(),  # O Mandar ao Gemini Notebook dos anexos (o CorrerIA conectado) e como foi
                "gerencia_recebe": gerencia.gerencia_recebe() is not None, "motivos": economia.motivos(),  # O porquê do que depende de outro app
                # Os que acabam e já estão na lista de compras, do que o EconomIA disse por último (a tela confere depois)
                **economia.lista_de_todos(),
                # As novidades que ninguém leu e as notas por lançar (os cartões e o número do Agora)
                "novas": news.novas_por_ler(), "notas": services_receipts.notas_por_lancar(),
                "gerencia": {"taxas": gerencia.gerencia_taxas()} if gerencia.gerencia_taxas() else None, "resolvia": resolvia.resolvia_on(), "resolvia_tela": de_quem_abre(h, "resolvia", resolvia.resolvia_tela()), "cronologia_tela": de_quem_abre(h, "cronologia", cronologia.cronologia_tela()), "carros": sorted(cronologia.cronologia_carros()), "cartoes": gerencia.gerencia_cartoes(), "separa": gerencia.gerencia_separa(), "economia": economia.economia_on(), "lista": economia.lista_on(), "atalho": notify.ingress_path(),
                # O MemorIA oferece as anotações (o cartão aparece) e o painel dele (o toque abre o bloco lá)
                "memoria": memoria.memoria_info() is not None, "memoria_painel": de_quem_abre(h, "memoria", memoria.memoria_painel()), "memoria_tela": de_quem_abre(h, "memoria", memoria.memoria_tela()),
                "correria_uso": integrations_apps.correria_uso() if integrations_apps.correria_enabled() else None, "venda": sale.venda_tem(),
                # O CorrerIA procura notas no Gmail; meu: no de quem está na tela
                "nota": {"tem": bool(email_receipt.nota_quem()), "meu": receipt_mail.login(h.headers.get("X-Remote-User-Id")) in email_receipt.nota_quem()},
                "busca": manual_recall.busca_info(),
                "apis": {"vision": bool(image_search.vision_chave()), "serpapi_fotos": image_search.serpapi_fotos_on(), "serpapi_mercado": image_search.serpapi_mercado_on()},
                "features": {"ai": bool(settings.SUPERVISOR_TOKEN) or settings.AI_MOCK, "share": backup.share_available()}})
    h.send_json(out)


def r_rev(h, query):
    # O que muda sem mudar a rev, para a tela saber: correria_uso (quando o CorrerIA usou as ferramentas por último), novas (as novidades
    # por ler), notas (as por lançar), voltou e nao_abriu (o Entendi de um aparelho tira o aviso dos outros)
    h.send_json({"rev": store.STORE.data.get("rev"), "correria_uso": integrations_apps.correria_uso() if integrations_apps.correria_enabled() else None,
                 "novas": news.novas_por_ler(), "notas": services_receipts.notas_por_lancar(), "voltou": store.STORE.voltou, "nao_abriu": store.STORE.ruim})


def r_dados_entendi(h, query):
    """O Entendi do aviso «Os dados não abriram» do Agora: sai para a casa toda."""
    h.read_body()
    with store.STORE.lock:
        store.STORE.entendi()
    h.send_json({"ok": True})


def r_health(h, query):
    h.send_json({"ok": True, "version": settings.VERSION})


def com_tirei(out: dict, frase: str) -> dict:
    """A resposta com o «Tirei o IMEI do nome.», que a tela mostra num aviso (o API.req da tela)."""
    return dict(out, tirei=frase) if frase else out


def r_item_create(h, query):
    body = h.read_body()
    restore = bool(body.pop("_restore", False))
    tirei = "" if restore else text.tirar_ids([body])
    with store.STORE.lock:  # o rev desta mudança, não o de outra que entrou no meio
        out = {"item": store.STORE.create_items([body], h.user(), restore=restore)[0], "rev": store.STORE.data["rev"]}
    h.send_json(com_tirei(out, tirei), 201)


def r_items_bulk(h, query):
    body = h.read_body()
    with store.STORE.lock:
        out = {"items": store.STORE.update_items(body.get("items"), h.user()), "rev": store.STORE.data["rev"]}
    h.send_json(out)


def r_items_batch(h, query):
    body = h.read_body()
    bodies = body.get("items") or []
    if not isinstance(bodies, list) or not bodies or len(bodies) > 60:
        raise settings.ApiError(400, "Envie de 1 a 60 itens.")
    rp = body.get("roomPhoto")
    if rp is not None and not isinstance(rp, dict):
        raise settings.ApiError(400, "Foto do cômodo inválida.")
    tirei = text.tirar_ids([b for b in bodies if isinstance(b, dict)])
    with store.STORE.lock:
        out = {"items": store.STORE.create_items(bodies, h.user(), room_photo=rp), "rev": store.STORE.data["rev"], "rooms": list(store.STORE.data["rooms"])}
    h.send_json(com_tirei(out, tirei), 201)


def r_item_update(h, iid, query):
    body = h.read_body()
    with store.STORE.lock:
        tirei = text.tirar_ids([body], antes=store.STORE.item(iid))
        out = {"item": store.STORE.update_item(iid, body, h.user()), "rev": store.STORE.data["rev"]}
    h.send_json(com_tirei(out, tirei))


def r_item_delete(h, iid, query):
    h.read_body()
    with store.STORE.lock:
        out = {"item": store.STORE.delete_item(iid, guardar=(query.get("desfazer") or [""])[0] != "1"), "rev": store.STORE.data["rev"]}
    h.send_json(out)


def r_room_create(h, query):
    body = h.read_body()
    with store.STORE.lock:
        out = {"room": store.STORE.create_room(body), "rooms": list(store.STORE.data["rooms"]), "cats": store.STORE.cats(), "rev": store.STORE.data["rev"]}
    h.send_json(out, 201)


def r_room_update(h, rid, query):
    body = h.read_body()
    with store.STORE.lock:
        out = {"room": store.STORE.update_room(rid, body), "rev": store.STORE.data["rev"]}
    h.send_json(out)


def r_room_delete(h, rid, query):
    h.read_body()
    with store.STORE.lock:
        out = {"room": store.STORE.delete_room(rid), "rooms": list(store.STORE.data["rooms"]), "rev": store.STORE.data["rev"]}
    h.send_json(out)


def r_room_conferir(h, rid, query):
    """Conferir um cômodo: {de_novo, marcas, terminar, resto} (o conferir_room)."""
    body = h.read_body()
    with store.STORE.lock:
        out = {"room": store.STORE.conferir_room(rid, body), "rev": store.STORE.data["rev"]}
    h.send_json(out)


def r_room_photo(h, rid, query):
    body = h.read_body()
    with store.STORE.lock:
        out = {"room": store.STORE.add_room_photo(rid, body), "rev": store.STORE.data["rev"]}
    h.send_json(out)


def r_cat_create(h, query):
    body = h.read_body()
    with store.STORE.lock:
        out = {"cat": store.STORE.create_cat(body), "cats": store.STORE.cats(), "consCats": store.STORE.cons_cats(), "rev": store.STORE.data["rev"]}
    h.send_json(out, 201)


def r_cat_update(h, cid, query):
    body = h.read_body()
    with store.STORE.lock:
        out = {"cat": store.STORE.update_cat(cid, body), "cats": store.STORE.cats(), "consCats": store.STORE.cons_cats(), "rev": store.STORE.data["rev"]}
    h.send_json(out)


def r_cat_delete(h, cid, query):
    with store.STORE.lock:
        out = {"moved": store.STORE.delete_cat(cid), "cats": store.STORE.cats(), "consCats": store.STORE.cons_cats(), "rev": store.STORE.data["rev"]}
    h.send_json(out)


def r_rooms_order(h, query):
    ids = h.read_body().get("ids") or []
    # o que não é uma lista não muda a ordem; dentro dela, só os ids
    with store.STORE.lock:
        out = {"rooms": store.STORE.reorder_rooms([i for i in ids if isinstance(i, str)] if isinstance(ids, list) else []), "rev": store.STORE.data["rev"]}
    h.send_json(out)


def r_photo(h, query):
    h.send_json(photos.save_photo(h.read_body()), 201)
