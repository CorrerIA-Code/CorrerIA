"""Que função responde a cada endereço."""
import re

from integrations import vehicle_prices
from routes import (
    ai, apps as routes_apps, attachments as routes_attachments, data, family, items, manual as manual_mod, merge as routes_merge,
    options, receipts as routes_receipts, reports, research, sold,
)
from services import devices, market_price, warranty

ROUTES = [(m, re.compile(p), fn) for m, p, fn in [
    ("GET", r"/api/data", items.r_data),
    ("GET", r"/api/acesso", items.r_acesso),
    ("POST", r"/api/acesso", items.r_acesso),
    ("GET", r"/api/aparelhos", devices.r_aparelhos),
    ("GET", r"/api/pilhas", devices.r_pilhas),
    ("GET", r"/api/luz", devices.r_luz),
    ("GET", r"/api/economia/compras", routes_apps.r_economia_compras),
    ("GET", r"/api/economia/na-lista", routes_apps.r_economia_na_lista),
    ("POST", r"/api/economia/compras", routes_apps.r_economia_fazer),
    ("GET", r"/api/memoria/anotacoes", routes_apps.r_memoria_anotacoes),
    ("GET", r"/api/resolvia/listas", routes_apps.r_resolvia_listas),
    ("GET", r"/api/cronologia/carro", routes_apps.r_cronologia_carro),
    ("GET", r"/api/conserto", market_price.r_conserto),
    ("GET", r"/api/resolvia/tarefas", routes_apps.r_resolvia_tarefas),
    ("POST", r"/api/resolvia/tarefa", routes_apps.r_resolvia_nova),
    ("POST", r"/api/resolvia/concluir", routes_apps.r_resolvia_concluir),
    ("GET", r"/api/rev", items.r_rev),
    ("POST", r"/api/dados/entendi", items.r_dados_entendi),  # O aviso «Os dados não abriram»
    ("GET", r"/api/health", items.r_health),
    ("GET", r"/api/novidades", data.r_novidades),
    ("GET", r"/api/integracao/comodos", family.r_integracao_comodos),
    ("GET", r"/api/integracao/itens", family.r_integracao_itens),
    ("GET", r"/api/integracao/consumiveis", family.r_integracao_consumiveis),
    ("POST", r"/api/integracao/consumiveis/comprado", family.r_integracao_comprado),
    ("POST", r"/api/integracao/consumiveis/desfazer", family.r_integracao_desfazer),  # A compra de hoje desfeita no EconomIA
    ("GET", r"/api/integracao/consumiveis/([A-Za-z0-9_-]+)/foto", family.r_integracao_consumivel_foto),  # A foto na Reposição do EconomIA
    ("GET", r"/api/integracao/ean/([0-9]{8,14})", family.r_integracao_ean),  # Consulta EAN (cache local + Open Facts + SI5 Global) para o EconomIA
    ("POST", r"/api/integracao/gostos", family.r_integracao_gostos),  # O Amar e o Odiar do Escolher a marca do EconomIA
    ("GET", r"/api/integracao/ferramentas", family.r_ferramentas_lista),
    ("POST", r"/api/integracao/ferramentas", family.r_ferramentas_usar),
    ("POST", r"/api/items", items.r_item_create),
    ("POST", r"/api/items/batch", items.r_items_batch),
    ("GET", r"/api/nfce/estado", routes_receipts.r_nfce_estado),  # Cupom fiscal (NFC-e / NF-e)
    ("POST", r"/api/nfce/ligar", routes_receipts.r_nfce_ligar),
    ("POST", r"/api/nfce/tela", routes_receipts.r_nfce_tela),
    ("POST", r"/api/nfce/abrir", routes_receipts.r_nfce_abrir),
    ("POST", r"/api/nfce/restaurar", routes_receipts.r_nfce_restaurar),
    ("POST", r"/api/nfce/ler", routes_receipts.r_nfce_ler),
    ("POST", r"/api/nfce/identificar", routes_receipts.r_nfce_identificar),
    ("POST", r"/api/nfce/salvar", routes_receipts.r_nfce_salvar),
    ("POST", r"/api/nfce/lista", routes_receipts.r_nfce_lista),
    ("POST", r"/api/nfce/gasto", routes_receipts.r_nfce_gasto),
    ("POST", r"/api/nfce/gasto/desfazer", routes_receipts.r_nfce_gasto_desfazer),
    ("POST", r"/api/nfce/separar", routes_receipts.r_nfce_separar),
    ("GET", r"/api/nfce/foto", routes_receipts.r_nfce_foto),
    ("POST", r"/api/nfce/dispensar", routes_receipts.r_nfce_dispensar),
    ("POST", r"/api/items/bulk", items.r_items_bulk),
    ("GET", r"/api/items/juntar", routes_merge.r_juntar_antes),
    ("POST", r"/api/items/juntar", routes_merge.r_juntar),
    ("POST", r"/api/items/juntar/desfazer", routes_merge.r_juntar_desfazer),
    ("POST", r"/api/items/([A-Za-z0-9_-]+)/sell", sold.r_item_sell),
    ("POST", r"/api/items/([A-Za-z0-9_-]+)/archive", sold.r_item_archive),  # Arquivar e Substituir
    ("POST", r"/api/items/([A-Za-z0-9_-]+)/gosto", sold.r_item_gosto),  # O Amei e o Odiei
    ("POST", r"/api/odiados", sold.r_odiado_add),  # As marcas e os produtos odiados
    ("DELETE", r"/api/odiados/([A-Za-z0-9_-]+)", sold.r_odiado_del),
    ("POST", r"/api/amados", sold.r_amado_add),  # Os amados de fora do inventário (o Desfazer)
    ("DELETE", r"/api/amados/([A-Za-z0-9_-]+)", sold.r_amado_del),
    ("PUT", r"/api/(amados|odiados)/([A-Za-z0-9_-]+)", sold.r_odiado_edit),  # O lápis dos Gostos
    ("POST", r"/api/items/([A-Za-z0-9_-]+)/substitute", sold.r_item_substitute),
    ("POST", r"/api/sold/([A-Za-z0-9_-]+)/restore", sold.r_sold_restore),
    ("POST", r"/api/sold/([A-Za-z0-9_-]+)/receber", sold.r_sold_receber),
    ("POST", r"/api/items/([A-Za-z0-9_-]+)/nota", routes_attachments.r_nota_procurar),  # A nota no e-mail
    ("POST", r"/api/items/([A-Za-z0-9_-]+)/nota/pegar", routes_attachments.r_nota_pegar),
    ("POST", r"/api/items/([A-Za-z0-9_-]+)/pecas/procurar", manual_mod.r_pecas_procurar),  # O que ele usa
    ("POST", r"/api/items/([A-Za-z0-9_-]+)/pecas", manual_mod.r_pecas_guardar),
    ("DELETE", r"/api/items/([A-Za-z0-9_-]+)/pecas/([a-z0-9]{4,16})", manual_mod.r_pecas_tirar),
    ("GET", r"/api/items/([A-Za-z0-9_-]+)/ficou", sold.r_venda_ver),  # Vendeu? O resto vai junto
    ("POST", r"/api/sold/([A-Za-z0-9_-]+)/parar", sold.r_sold_parar),
    ("DELETE", r"/api/sold/([A-Za-z0-9_-]+)", sold.r_sold_delete),
    ("PUT", r"/api/items/([A-Za-z0-9_-]+)", items.r_item_update),
    ("POST", r"/api/items/([A-Za-z0-9_-]+)/anexos", routes_attachments.r_anexo_novo),
    ("GET", r"/api/items/([A-Za-z0-9_-]+)/anexos/([a-f0-9]{24}\.[a-z]{3,4})", routes_attachments.r_anexo_baixar),
    ("DELETE", r"/api/items/([A-Za-z0-9_-]+)/anexos/([a-f0-9]{24}\.[a-z]{3,4})", routes_attachments.r_anexo_apagar),
    ("GET", r"/api/items/([A-Za-z0-9_-]+)/anexos/([a-f0-9]{24}\.[a-z]{3,4})/menor", routes_attachments.r_nota_menor),
    ("POST", r"/api/items/([A-Za-z0-9_-]+)/anexos/([a-f0-9]{24}\.[a-z]{3,4})/menor", routes_attachments.r_nota_menor_guardar),
    ("POST", r"/api/items/([A-Za-z0-9_-]+)/anexos/([a-f0-9]{24}\.[a-z]{3,4})/ler", routes_attachments.r_anexo_ler),
    ("POST", r"/api/items/([A-Za-z0-9_-]+)/anexos/([a-f0-9]{24}\.[a-z]{3,4})/notebook", routes_attachments.r_anexo_notebook),
    ("GET", r"/api/notebook", routes_attachments.r_notebook),
    ("DELETE", r"/api/items/([A-Za-z0-9_-]+)", items.r_item_delete),
    ("POST", r"/api/cats", items.r_cat_create),
    ("PUT", r"/api/cats/([a-z0-9_-]+)", items.r_cat_update),
    ("DELETE", r"/api/cats/([a-z0-9_-]+)", items.r_cat_delete),
    ("POST", r"/api/rooms", items.r_room_create),
    ("POST", r"/api/rooms/order", items.r_rooms_order),
    ("PUT", r"/api/rooms/([A-Za-z0-9_-]+)", items.r_room_update),
    ("DELETE", r"/api/rooms/([A-Za-z0-9_-]+)", items.r_room_delete),
    ("POST", r"/api/rooms/([A-Za-z0-9_-]+)/photos", items.r_room_photo),
    ("POST", r"/api/rooms/([A-Za-z0-9_-]+)/conferir", items.r_room_conferir),  # IN-R44
    ("POST", r"/api/photos", items.r_photo),
    ("GET", r"/api/integracoes", ai.r_integracoes_get),
    ("PUT", r"/api/integracoes", ai.r_integracoes_put),
    ("POST", r"/api/integracoes/testar", ai.r_integracoes_testar),
    ("GET", r"/api/ai/status", ai.r_ai_status),
    ("POST", r"/api/ai/identify", ai.r_ai_identify),
    ("GET", r"/api/ai/usage", ai.r_ai_usage),
    ("POST", r"/api/ai/text", ai.r_ai_text),
    ("POST", r"/api/ai/consumivel", ai.r_ai_ler_consumivel),
    ("POST", r"/api/ai/item", ai.r_ai_identificar_item),
    ("GET", r"/api/memoria-ia", ai.r_memoria_get),
    ("POST", r"/api/memoria-ia", ai.r_memoria_post),
    ("GET", r"/api/voice/status", ai.r_voice_status),
    ("POST", r"/api/voice", ai.r_voice),
    ("POST", r"/api/web-photos", ai.r_web_start),
    ("GET", r"/api/web-photos/([a-f0-9]{16})", ai.r_web_status),
    ("GET", r"/api/web-photos/([a-f0-9]{16})/(\d)", ai.r_web_image),
    ("DELETE", r"/api/web-photos/([a-f0-9]{16})", ai.r_web_cancel),
    ("POST", r"/api/chat", ai.r_chat),
    ("GET", r"/api/news", research.r_news_overview),
    ("POST", r"/api/news", research.r_news_start),
    ("DELETE", r"/api/news", research.r_news_clear),
    ("POST", r"/api/news/all", research.r_news_all),
    ("POST", r"/api/news/app", research.r_news_app_start),
    ("PUT", r"/api/news/app", research.r_news_app_choice),
    ("PUT", r"/api/news/app/nome", research.r_news_app_rename),
    ("DELETE", r"/api/news/app", research.r_news_app_remove),  # Apagar um app
    ("POST", r"/api/news/visto", research.r_news_seen),  # Abriu as novidades: deixam de ser novas
    ("POST", r"/api/news/apps/ler", research.r_news_apps_ler),
    ("POST", r"/api/news/apps/adicionar", research.r_news_apps_add),
    ("POST", r"/api/news/pc", research.r_news_pc_add),  # Os apps do computador
    ("POST", r"/api/news/pc/ler", research.r_news_pc_ler),
    ("POST", r"/api/news/pc/adicionar", research.r_news_pc_adicionar),
    ("GET", r"/api/news/people", research.r_news_people),
    ("POST", r"/api/news/notify-test", research.r_news_notify_test),
    ("GET", r"/api/fipe", vehicle_prices.r_fipe),  # A Tabela FIPE de um veículo
    ("GET", r"/api/parecer/todos", research.r_par_todos),  # Pesquisas da IA › Consumíveis e Avaliar consumíveis
    ("POST", r"/api/parecer/lote", research.r_par_lote),
    ("GET", r"/api/parecer", research.r_par_get),  # Avaliar com IA (os consumíveis)
    ("POST", r"/api/parecer", research.r_par_start),
    ("GET", r"/api/parecer/([a-f0-9]{16})", research.r_par_status),
    ("DELETE", r"/api/parecer/([a-f0-9]{16})", research.r_news_cancel),
    ("GET", r"/api/mercado/todos", research.r_merc_todos),  # Pesquisas da IA › Preços de mercado
    ("POST", r"/api/mercado/lote", research.r_merc_lote),
    ("GET", r"/api/mercado", research.r_merc_get),
    ("POST", r"/api/mercado", research.r_merc_start),
    ("DELETE", r"/api/mercado", research.r_merc_del),
    ("GET", r"/api/mercado/([a-f0-9]{16})", research.r_merc_status),
    ("DELETE", r"/api/mercado/([a-f0-9]{16})", research.r_news_cancel),
    ("GET", r"/api/manual/todos", manual_mod.r_manual_todos),  # Pesquisas da IA › Recalls e Manuais
    ("POST", r"/api/manual/lote", manual_mod.r_manual_lote),
    ("GET", r"/api/manual/([a-f0-9]{16})", manual_mod.r_manual_status),
    ("DELETE", r"/api/manual/([a-f0-9]{16})", research.r_news_cancel),
    ("DELETE", r"/api/manual", manual_mod.r_manual_del),
    ("GET", r"/api/manual", manual_mod.r_manual_get),  # O Manual e recall
    ("POST", r"/api/manual", manual_mod.r_manual_post),
    ("POST", r"/api/manual/guardar", manual_mod.r_manual_guardar),
    ("GET", r"/api/busca", manual_mod.r_busca_get),
    ("POST", r"/api/recall/notify-test", manual_mod.r_recall_notify_test),  # A chave própria saiu (/api/busca/chave)
    ("POST", r"/api/garantias/notify-test", warranty.r_garantias_notify_test),
    ("GET", r"/api/recursos", research.r_rec_get),
    ("GET", r"/api/recursos/todos", research.r_rec_all_get),  # Novidades › Eletrônicos
    ("POST", r"/api/recursos", research.r_rec_start),
    ("DELETE", r"/api/recursos", research.r_rec_del),  # Apagar os recursos (e o parecer, logo abaixo)
    ("DELETE", r"/api/parecer", research.r_par_del),
    ("GET", r"/api/recursos/([a-f0-9]{16})", research.r_rec_status),
    ("DELETE", r"/api/recursos/([a-f0-9]{16})", research.r_news_cancel),
    ("GET", r"/api/news/([a-f0-9]{16})", research.r_news_status),
    ("DELETE", r"/api/news/([a-f0-9]{16})", research.r_news_cancel),
    ("GET", r"/api/settings", options.r_settings_get),
    ("PUT", r"/api/settings", options.r_settings_put),
    ("GET", r"/api/export\.(csv|json|zip|db)", data.r_export),
    ("GET", r"/api/relatorio\.pdf", reports.r_relatorio_pdf),
    ("GET", r"/api/relatorio/seguro\.pdf", reports.r_relatorio_seguro),
    ("GET", r"/api/relatorio/notas", reports.r_relatorio_notas),
    ("GET", r"/api/backups", data.r_backups),
    ("POST", r"/api/backups", data.r_backup_create),
    ("POST", r"/api/backups/restore", data.r_backup_restore),
    ("POST", r"/api/import", data.r_import),
    ("POST", r"/api/upload", data.r_upload_start),
    ("PUT", r"/api/upload/([a-f0-9]{16})", data.r_upload_chunk),
    ("GET", r"/api/upload/([a-f0-9]{16})", data.r_upload_info),
    ("POST", r"/api/upload/([a-f0-9]{16})/restore", data.r_upload_restore),
    ("DELETE", r"/api/upload/([a-f0-9]{16})", data.r_upload_cancel),
    ("GET", r"/api/history", data.r_history),
    ("GET", r"/api/apagados", data.r_apagados),
    ("POST", r"/api/apagados/volta", data.r_apagados_volta),
    ("POST", r"/api/history/restore", data.r_history_restore),
    ("POST", r"/api/erase", data.r_erase),
    ("GET", r"/api/ean/([0-9]{8,14})", family.r_ean),  # IN-R46: o produto de um código de barras lido na tela
    ("GET", r"/api/etiqueta", reports.r_etiqueta),  # IN-R05
    ("GET", r"/api/etiqueta\.pdf", reports.r_etiqueta_pdf),
]]
# O que só quem administra o Home Assistant faz (Handler.so_quem_administra)
SO_ADM = ((r"/api/(import|upload|upload/[a-f0-9]{16}/restore)", "importar"), (r"/api/(backups|history)/restore", "restaurar"), (r"/api/erase", "zerar"),
          (r"/api/export\.db", "banco"),
          (r"/api/integracoes", "chaves"))  # Só o que grava ou apaga uma chave (mexe_em_chave)
