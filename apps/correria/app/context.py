"""As peças do app, criadas uma vez só: cada ligação com um app, um site, uma IA. O server.py importa este arquivo primeiro."""
from shared.late_call import depois
from shared import misnamed_files
from shared import speech_text
import json
import os

from integrations import cloud_calendars
from integrations import air_quality
from services import year_correria as ano
from integrations import apps
from ai import central
from integrations import chrome
from integrations import gov_mailbox
from ai import tools_correria as ferramentas
from integrations import google_account
from ai import ai_correria as ia
from services import indicators
from ai import mcp
from integrations import microsoft_account
from ai import model_list
from ai import prices
from integrations import notebook
from integrations import google_sheets
from integrations import watch_app
from integrations import page_reader
from integrations import safe_browsing
from integrations import tavily
from integrations import tracked_parcels
from ai import chat_apps
from services import page_reading
from services import followed_topics
from services import watched_pages
from services import sold_item
from ai import house_voice
from integrations import youtube
from ai import answer, app_tools, home_ai, mcp_server, memory, page_tool, page_watch_tool, providers, radio_tools, round_tools, screen_chat, topic_tools
from data import backup, store, tables
from integrations import alexa_devices, calendars, home_assistant, notebooks, outside_mcp, spotify_account, spotify_player, telegram_account, youtube_player
from services import coding, config, from_phone, government_emails, home_alerts, page_watch, parcel_tracking, parcels, radio, round_steps, scam_check, topic_follow, voice
import settings
from board import screen

# ---------------------------------------------------------------- mensagens

APPS = apps.Apps(settings.SHARE_DIR, settings.log)
# O YouTube da Tela cheia (os Recentes e o pedido da IA)
YT = youtube.YouTube(os.path.join(settings.DATA_DIR, "youtube.json"), depois(store, "gravar_arquivo"), settings.log, lambda used: tables.searches(used, config.ler_config().get("youtube_limite")))
# O Spotify da Tela cheia (o acesso de cada pessoa, no /data, 600, e os pedidos). Nada dele vai para as ferramentas da IA, aqui embaixo
SPOTIFY = spotify_account.SpotifyAccounts(os.path.join(settings.DATA_DIR, "spotify.json"), settings.log)
# O bot da casa no Telegram: o token e a conta de cada pessoa (no /data, 600)
TELEGRAM = telegram_account.TelegramAccount(os.path.join(settings.DATA_DIR, "telegram.json"), lambda: tables.address("telegram"), settings.log)
# A rádio: a lista do Radio Browser, as favoritas e as caixas da casa que tocam um endereço
RADIO = radio.for_house(os.path.join(settings.DATA_DIR, "radio.json"))
SPOTIFY_PLAYER = spotify_player.SpotifyPlayer(SPOTIFY)
SAFE_BROWSING = safe_browsing.Checker(lambda: config.ler_config()["safe_browsing_key"], settings.log)  # A lista de sites suspeitos, para o «É golpe?»
# A pesquisa na internet da Conversa pelo Tavily; a conta do mês, no tavily.json
TAVILY = tavily.Tavily(os.path.join(settings.DATA_DIR, "tavily.json"), depois(store, "ler_json"), depois(store, "gravar_arquivo"), depois(config, "ler_config"), settings.log)
AIR = air_quality.AirQuality(depois(home_assistant, "ha_get"), lambda: config.ler_config()["air_on"], settings.log, simulated=settings.DEV and not settings.TOKEN)
# O Chrome virtual (o neko na imagem do amd64), ligado só quando a Tela cheia pede, com a opção ligada
CHROME = chrome.Chrome(settings.DATA_DIR, settings.log, settings.SUPERVISOR, settings.TOKEN or "", ligado=lambda: config.ler_config()["chrome_on"])
NB = notebook.Notebook(os.path.join(settings.DATA_DIR, "notebook.json"), settings.SHARE_DIR, settings.log, ligado=lambda: config.ler_config()["notebook_on"])  # O Gemini Notebook (só mandar)
# A conta do Google (o login, com o ID e a chave secreta do Gemini Notebook, se ele já tem) e as listas em planilhas
GOOGLE = google_account.Conta(os.path.join(settings.DATA_DIR, "google.json"), lambda: tuple(str(NB.ler().get(k) or "") for k in ("client_id", "client_secret")), settings.log)
PLANILHAS_ARQ = os.path.join(settings.DATA_DIR, "planilhas.json")
PLAN = google_sheets.Planilhas(GOOGLE, os.path.join(settings.DATA_DIR, "planilhas_estado.json"), lambda: store.ler_json(PLANILHAS_ARQ),
                           lambda d: store.gravar_arquivo(PLANILHAS_ARQ, json.dumps(d, ensure_ascii=False)), lambda: APPS, settings.log,
                           ligado=lambda: config.ler_config()["planilhas_on"], resumo=lambda agora: notebooks.resumo_do_mes(agora, "O resumo da casa pelo CorrerIA"),
                           fuso=os.environ.get("TZ") or "")
# Os e-mails do governo do Gmail, com a mesma conta. As escolhas vão no backup; o que chegou, não
EMAILS_ARQ = os.path.join(settings.DATA_DIR, "emails_gov.json")
misnamed_files.take_back(EMAILS_ARQ, os.path.join(settings.DATA_DIR, "gov_mailbox.json"), log=settings.log)
EMAILS = gov_mailbox.Emails(GOOGLE, os.path.join(settings.DATA_DIR, "emails_gov_estado.json"), lambda: store.ler_json(EMAILS_ARQ),
                           lambda d: store.gravar_arquivo(EMAILS_ARQ, json.dumps(d, ensure_ascii=False)), depois(government_emails, "ia_dos_emails"),
                           depois(government_emails, "chegou_email"), settings.log, ia_agenda=depois(government_emails, "ia_do_compromisso"), agenda_falta=depois(government_emails, "agenda_falta"),
                           ia_entrega=depois(parcels, "ia_da_encomenda"), has_ai=depois(parcels, "has_ai"))
# As encomendas acompanhadas pelo código, sem a leitura de e-mails. A lista e as escolhas vão no backup; a chave, não
TRACKED_ARQ = os.path.join(settings.DATA_DIR, "rastreio.json")
TRACKED = tracked_parcels.TrackedParcels(os.path.join(settings.DATA_DIR, "rastreio_chave.json"), lambda: store.ler_json(TRACKED_ARQ), lambda d: store.gravar_arquivo(TRACKED_ARQ, d),
                                         lambda d: store._guardar_conta(TRACKED_ARQ, d), settings.log)
# As páginas da internet que o CorrerIA confere sozinho: a lista e as escolhas
PAGES_FILE = os.path.join(settings.DATA_DIR, "paginas.json")
WATCHED = watched_pages.WatchedPages(lambda: store.ler_json(PAGES_FILE), lambda d: store.gravar_arquivo(PAGES_FILE, d), lambda d: store._guardar_conta(PAGES_FILE, d),
                                     depois(page_watch, "read_simple"), depois(page_watch, "read_in_browser"), depois(page_watch, "has_browser"), depois(page_watch, "explain"), settings.log)
# Os assuntos que alguém da casa acompanha: a lista, as escolhas e o que já foi contado
TOPICS_FILE = os.path.join(settings.DATA_DIR, "assuntos.json")
TOPICS = followed_topics.FollowedTopics(lambda: store.ler_json(TOPICS_FILE), lambda d: store.gravar_arquivo(TOPICS_FILE, d), lambda d: store._guardar_conta(TOPICS_FILE, d),
                                        depois(topic_follow, "research"), settings.log)
# As agendas do Google e do Outlook e as listas do Google Tasks, só no site do CorrerIA com a base nele (site/app/lib/external.js)
AGENDAS_ARQ = os.path.join(settings.DATA_DIR, "agendas.json")
MICROSOFT = microsoft_account.Conta(os.path.join(settings.DATA_DIR, "microsoft.json"), settings.log)
AGENDAS = cloud_calendars.Agendas({"google": GOOGLE, "outlook": MICROSOFT}, lambda: store.ler_json(AGENDAS_ARQ), lambda d: store.gravar_arquivo(AGENDAS_ARQ, json.dumps(d, ensure_ascii=False)),
                          depois(calendars, "site_agendas"), settings.log)
IND = indicators.Indicadores(lambda: APPS, settings.log)  # Os números de todos os apps (a Conversa e os gráficos da casa)
ANO = ano.OAno(IND, settings.log)  # O ano da casa, um cartão por app


FALA = speech_text.Fala(settings.HA_API, settings.TOKEN, settings.log, simulada=settings.DEV and not settings.TOKEN, centrais={speech_text.GEMINI: voice.fala_direta("gemini"), speech_text.CHATGPT: voice.fala_direta("chatgpt")})


CENTRAL = central.Central(os.path.join(settings.DATA_DIR, "central.json"), settings.SHARE_DIR, settings.log, registrar=providers.registrar_direta,
                          pages=page_reading.PageReading(depois(config, "ler_config"), page_reader.PageReader(settings.log), settings.log))  # E o Leitor de página
VENDA = sold_item.Venda(APPS, settings.log)
CUSTOS = central.Custos(os.path.join(settings.DATA_DIR, "custo_ia.json"), store.ler_json, store._guardar_conta)
PRICES = prices.Prices(os.path.join(settings.DATA_DIR, "precos_ia.json"), settings.log)
MODELOS = model_list.Modelos(os.path.join(settings.DATA_DIR, "modelos.json"), settings.log)  # Os modelos que o Google, a Anthropic e a OpenAI servem


FERR = ferramentas.Ferramentas(lambda: APPS, settings.log, casa=lambda: app_tools.CASA if (settings.TOKEN and config.ler_config()["casa"]) else None, mcps=outside_mcp.MCPS, admin=outside_mcp.pedido_de_admin,
                               youtube=lambda: (YT, config.ler_config()["youtube_chave"], settings.agora_iso()) if youtube_player.youtube_ligado() else None,
                               # O terceiro item diz se a ferramenta aparece agora (a IA e o MCP só veem o que está ligado; as Opções e o Backup
                               # sempre, para a pessoa poder ligar de novo)
                               proprias=[(app_tools.RONDAS_F, lambda args, pessoa: round_tools.texto_rondas(pessoa), depois(config, "rondas_ligadas")),
                                         (app_tools.LEMBRANCAS_F, lambda args, pessoa: memory.texto_lembrancas(args.get("busca")), lambda: config.ler_config()["ia_on"]),
                                         (app_tools.ESQUECER_F, lambda args, pessoa: memory.esquecer_frase(args.get("frase")), lambda: config.ler_config()["ia_on"]),
                                         (app_tools.QUADRO_F, lambda args, pessoa: screen.quadro_texto(), lambda: config.ler_config()["quadros_on"]),
                                         (app_tools.MUDAR_QUADRO_F, lambda args, pessoa: screen.quadro_mudar(args), lambda: config.ler_config()["quadros_on"]),
                                         (app_tools.COMO_USAR_F, lambda args, pessoa: app_tools.como_usar(args.get("pergunta"))),
                                         (app_tools.OPCOES_F, lambda args, pessoa: round_tools.texto_opcoes()), (app_tools.MUDAR_OPCOES_F, lambda args, pessoa: round_tools.mudar_opcoes(args)),
                                         (app_tools.ETAPAS_F, lambda args, pessoa: round_tools.texto_etapas_prontas(args), depois(config, "rondas_ligadas")),
                                         (app_tools.VER_RONDA_F, lambda args, pessoa: round_tools.texto_ver_ronda(args.get("ronda")), depois(config, "rondas_ligadas")),
                                         (app_tools.EDITAR_RONDA_F, lambda args, pessoa: round_tools.editar_ronda(args), depois(config, "rondas_ligadas")),
                                         (app_tools.BACKUP_F, lambda args, pessoa: f"Backup salvo em share/correria/backups/{backup.fazer_backup()}."),
                                         (app_tools.INDICADORES_F, lambda args, pessoa: json.dumps(IND.para_ia(), ensure_ascii=False, separators=(",", ":"))),
                                         (app_tools.COTAS_F, lambda args, pessoa: app_tools.texto_cotas()),
                                         (app_tools.NOTEBOOK_F, lambda args, pessoa: NB.guardar(args.get("titulo"), args.get("texto"), str((pessoa or {}).get("nome") or "")),
                                          lambda: notebooks.notebook_ligado() and NB.enviar_on("guardar")),
                                         (app_tools.PLANILHAS_F, lambda args, pessoa: PLAN.texto(), lambda: config.ler_config()["planilhas_on"]),
                                         (app_tools.ATUALIZAR_PLANILHA_F, lambda args, pessoa: PLAN.atualizar(args.get("lista")),
                                          lambda: config.ler_config()["planilhas_on"] and GOOGLE.conectado()),
                                         (app_tools.EMAILS_F, lambda args, pessoa: government_emails.texto_emails(pessoa), lambda: EMAILS.escolhas()["on"]),
                                         (app_tools.TRATAR_EMAIL_F, depois(government_emails, "tratar_email"), lambda: EMAILS.escolhas()["on"]),
                                         (app_tools.ENCOMENDAS_F, lambda args, pessoa: parcels.texto_encomendas(args), depois(parcels, "has_parcels")),
                                         (app_tools.MUDAR_ENCOMENDA_F, depois(parcels, "tratar_encomenda"), depois(parcels, "has_parcels")),
                                         (app_tools.ACOMPANHAR_ENCOMENDA_F, depois(parcel_tracking, "follow_by_tool"), lambda: TRACKED.is_ready()),
                                         (app_tools.ALEXAS_F, lambda args, pessoa: app_tools.texto_alexas(), lambda: alexa_devices.ALEXA.ligada()),
                                         (app_tools.FALAR_ALEXA_F, lambda args, pessoa: app_tools.ferr_falar_alexa(args), lambda: alexa_devices.ALEXA.ligada()),
                                         (app_tools.ALARME_ALEXA_F, lambda args, pessoa: app_tools.ferr_alarme_alexa(args), lambda: alexa_devices.ALEXA.ligada()),
                                         (app_tools.PROGRAMAR_F, coding.ferr_programar, lambda: coding.PROG.tem() and outside_mcp.pedido_de_admin()),
                                         (app_tools.ANDAMENTO_F, lambda args, pessoa: coding.PROG.para_ia(), lambda: coding.PROG.tem() and outside_mcp.pedido_de_admin()),
                                         (app_tools.E_GOLPE_F, lambda args, pessoa: scam_check.texto_e_golpe(args)),
                                         *[(tool, lambda args, pessoa, do=do: do(args), lambda: config.ler_config()["radio_on"]) for tool, do in radio_tools.TOOLS],
                                         (page_tool.READ_PAGE, lambda args, pessoa: page_tool.read_page(args), lambda: CENTRAL.pages.is_on()),
                                         *page_watch_tool.TOOLS, *topic_tools.TOOLS])  # o APPS de agora (os testes trocam)


AGENTE = ia.Agente(FERR, home_ai.chamar_ia, settings.log, simulada=settings.DEV and not settings.TOKEN, pesquisar=home_ai.pesquisar_internet, ler=home_ai.ler_arquivo_ia, lembrancas=lambda: [x["texto"] for x in memory.lembrancas()])


RELOGIO = watch_app.Relogio(FERR, lambda: APPS, depois(home_assistant, "pessoas_ha"), depois(screen_chat, "conversar_uma_vez"),
                          lambda: config.ler_config()["ia_on"], app_tools.SIM_RE.match, depois(answer, "erro_para_gente"))  # o aplicativo do relógio (apk/relogio)
FERR_DAQUI = ferramentas.SoDaqui(FERR)  # As IAs conectadas e a voz não usam os MCPs de fora
MCP = mcp.Servidor(FERR_DAQUI, settings.VERSAO, mcp_server.instrucoes_mcp, ao_gravar=mcp_server.registrar_mcp, lembrancas=lambda: [x["texto"] for x in memory.lembrancas()],
                   espera_sim=mcp_server.espera_sim_mcp, aprovacoes=mcp_server.APROVACOES, ao_ler=lambda quem, f: mcp_server.ACESSOS.leu(quem["id"], f),
                   telas=chat_apps.Telas(FERR_DAQUI, lambda: config.ler_config()["mcp_telas"], mcp.muda, ao_ler=lambda quem, f: mcp_server.ACESSOS.leu(quem["id"], f)))


VOZ_FERR = house_voice.Ferramentas(FERR_DAQUI, mcp_server.config_voz, anotar=mcp_server.registrar_mcp, leu=mcp_server.leu_voz)
VOZ_MCP = mcp.Servidor(VOZ_FERR, settings.VERSAO, mcp_server.instrucoes_mcp, ao_gravar=mcp_server.registrar_mcp, ao_ler=mcp_server.leu_voz)
VOZ = house_voice.Ligacao(os.path.join(settings.DATA_DIR, "voz.json"), settings.SUPERVISOR, settings.TOKEN or "", settings.PORTA, settings.log)


home_alerts.BOTOES.fazer["acesso"] = mcp_server.responder_acesso


home_alerts.BOTOES.fazer["agenda"] = government_emails.responder_agenda


round_steps.montar_rondas()


home_alerts.BOTOES.fazer[topic_follow.BUTTON] = topic_follow.answer_button
home_alerts.BOTOES.fazer["celular"] = from_phone.responder_do_celular
home_alerts.BOTOES.fazer["celular-desfazer"] = from_phone.desfazer_do_celular
