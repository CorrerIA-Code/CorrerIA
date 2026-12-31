"""As peças do app, criadas uma vez só: cada ligação com um app, um site, uma IA. O server.py importa este arquivo primeiro."""
from shared.late_call import after
from shared import misnamed_files
from shared import speech_text
import json
import os

from integrations import cloud_calendars
from integrations import air_quality
from services import year_correria as year
from integrations import apps
from ai import central
from integrations import chrome
from integrations import gov_mailbox
from ai import tools_correria as tools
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
from services import number_options, sold_item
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
YT = youtube.YouTube(os.path.join(settings.DATA_DIR, "youtube.json"), after(store, "write_file"), settings.log, lambda used: tables.searches(used, config.load_config().get("youtube_limite")))
# O Spotify da Tela cheia (o acesso de cada pessoa, no /data, 600, e os pedidos). Nada dele vai para as ferramentas da IA, aqui embaixo
SPOTIFY = spotify_account.SpotifyAccounts(os.path.join(settings.DATA_DIR, "spotify.json"), settings.log)
# O bot da casa no Telegram: o token e a conta de cada pessoa (no /data, 600)
TELEGRAM = telegram_account.TelegramAccount(os.path.join(settings.DATA_DIR, "telegram.json"), lambda: tables.address("telegram"), settings.log)
# A rádio: a lista do Radio Browser, as favoritas e as caixas da casa que tocam um endereço
RADIO = radio.for_house(os.path.join(settings.DATA_DIR, "radio.json"))
SPOTIFY_PLAYER = spotify_player.SpotifyPlayer(SPOTIFY)
SAFE_BROWSING = safe_browsing.Checker(lambda: config.load_config()["safe_browsing_key"], settings.log)  # A lista de sites suspeitos, para o «É golpe?»
# A pesquisa na internet da Conversa pelo Tavily; a conta do mês, no tavily.json
TAVILY = tavily.Tavily(os.path.join(settings.DATA_DIR, "tavily.json"), after(store, "read_json"), after(store, "write_file"), after(config, "load_config"), settings.log)
AIR = air_quality.AirQuality(after(home_assistant, "ha_get"), lambda: config.load_config()["air_on"], settings.log, simulated=settings.DEV and not settings.TOKEN)
# O Chrome virtual (o neko na imagem do amd64), ligado só quando a Tela cheia pede, com a opção ligada
CHROME = chrome.Chrome(settings.DATA_DIR, settings.log, settings.SUPERVISOR, settings.TOKEN or "", is_enabled=lambda: config.load_config()["chrome_on"],
                       minutes=lambda: number_options.chosen("chrome_minutos"))
NB = notebook.Notebook(os.path.join(settings.DATA_DIR, "notebook.json"), settings.SHARE_DIR, settings.log, is_enabled=lambda: config.load_config()["notebook_on"])  # O Gemini Notebook (só mandar)
# A conta do Google (o login, com o ID e a chave secreta do Gemini Notebook, se ele já tem) e as listas em planilhas
GOOGLE = google_account.Account(os.path.join(settings.DATA_DIR, "google.json"), lambda: tuple(str(NB.read().get(k) or "") for k in ("client_id", "client_secret")), settings.log)
SPREADSHEETS_FILE = os.path.join(settings.DATA_DIR, "planilhas.json")
PLAN = google_sheets.Spreadsheets(GOOGLE, os.path.join(settings.DATA_DIR, "planilhas_estado.json"), lambda: store.read_json(SPREADSHEETS_FILE),
                           lambda d: store.write_file(SPREADSHEETS_FILE, json.dumps(d, ensure_ascii=False)), lambda: APPS, settings.log,
                           is_enabled=lambda: config.load_config()["planilhas_on"], summary=lambda now: notebooks.month_summary(now, "O resumo da casa pelo CorrerIA"),
                           timezone=os.environ.get("TZ") or "")
# Os e-mails do governo do Gmail, com a mesma conta. As escolhas vão no backup; o que chegou, não
EMAILS_FILE = os.path.join(settings.DATA_DIR, "emails_gov.json")
misnamed_files.take_back(EMAILS_FILE, os.path.join(settings.DATA_DIR, "gov_mailbox.json"), log=settings.log)
EMAILS = gov_mailbox.Emails(GOOGLE, os.path.join(settings.DATA_DIR, "emails_gov_estado.json"), lambda: store.read_json(EMAILS_FILE),
                           lambda d: store.write_file(EMAILS_FILE, json.dumps(d, ensure_ascii=False)), after(government_emails, "emails_ai"),
                           after(government_emails, "email_arrived"), settings.log, ai_calendar=after(government_emails, "appointment_ai"), calendar_missing=after(government_emails, "calendar_missing"),
                           delivery_ai=after(parcels, "parcel_ai"), has_ai=after(parcels, "has_ai"))
# As encomendas acompanhadas pelo código, sem a leitura de e-mails. A lista e as escolhas vão no backup; a chave, não
TRACKED_ARQ = os.path.join(settings.DATA_DIR, "rastreio.json")
TRACKED = tracked_parcels.TrackedParcels(os.path.join(settings.DATA_DIR, "rastreio_chave.json"), lambda: store.read_json(TRACKED_ARQ), lambda d: store.write_file(TRACKED_ARQ, d),
                                         lambda d: store._store_account(TRACKED_ARQ, d), settings.log)
# As páginas da internet que o CorrerIA confere sozinho: a lista e as escolhas
PAGES_FILE = os.path.join(settings.DATA_DIR, "paginas.json")
WATCHED = watched_pages.WatchedPages(lambda: store.read_json(PAGES_FILE), lambda d: store.write_file(PAGES_FILE, d), lambda d: store._store_account(PAGES_FILE, d),
                                     after(page_watch, "read_simple"), after(page_watch, "read_in_browser"), after(page_watch, "has_browser"), after(page_watch, "explain"), settings.log)
# Os assuntos que alguém da casa acompanha: a lista, as escolhas e o que já foi contado
TOPICS_FILE = os.path.join(settings.DATA_DIR, "assuntos.json")
TOPICS = followed_topics.FollowedTopics(lambda: store.read_json(TOPICS_FILE), lambda d: store.write_file(TOPICS_FILE, d), lambda d: store._store_account(TOPICS_FILE, d),
                                        after(topic_follow, "research"), settings.log)
# As agendas do Google e do Outlook e as listas do Google Tasks, só no site do CorrerIA com a base nele (site/app/lib/external.js)
CALENDARS_FILE = os.path.join(settings.DATA_DIR, "agendas.json")
MICROSOFT = microsoft_account.Account(os.path.join(settings.DATA_DIR, "microsoft.json"), settings.log)
CALENDARS = cloud_calendars.Calendars({"google": GOOGLE, "outlook": MICROSOFT}, lambda: store.read_json(CALENDARS_FILE), lambda d: store.write_file(CALENDARS_FILE, json.dumps(d, ensure_ascii=False)),
                          after(calendars, "site_calendars"), settings.log)
IND = indicators.Indicators(lambda: APPS, settings.log)  # Os números de todos os apps (a Conversa e os gráficos da casa)
YEAR = year.YearInReview(IND, settings.log)  # O ano da casa, um cartão por app


SPEECH = speech_text.Speech(settings.HA_API, settings.TOKEN, settings.log, simulated=settings.DEV and not settings.TOKEN, hubs={speech_text.GEMINI: voice.direct_speech("gemini"), speech_text.CHATGPT: voice.direct_speech("chatgpt")},
                            states=home_assistant.STATES)


CENTRAL = central.Central(os.path.join(settings.DATA_DIR, "central.json"), settings.SHARE_DIR, settings.log, record=providers.record_direct,
                          pages=page_reading.PageReading(after(config, "load_config"), page_reader.PageReader(settings.log), settings.log))  # E o Leitor de página
SALE = sold_item.Sale(APPS, settings.log)
COSTS = central.Costs(os.path.join(settings.DATA_DIR, "custo_ia.json"), store.read_json, store._store_account)
COSTS.options = config.load_config
PRICES = prices.Prices(os.path.join(settings.DATA_DIR, "precos_ia.json"), settings.log)
MODELS = model_list.Models(os.path.join(settings.DATA_DIR, "modelos.json"), settings.log)  # Os modelos que o Google, a Anthropic e a OpenAI servem


TOOL_DEF = tools.Tools(lambda: APPS, settings.log, home=lambda: app_tools.HOME if (settings.TOKEN and config.load_config()["casa"]) else None, mcps=outside_mcp.MCPS, admin=outside_mcp.admin_request,
                               youtube=lambda: (YT, config.load_config()["youtube_chave"], settings.now_iso()) if youtube_player.youtube_enabled() else None,
                               # O terceiro item diz se a ferramenta aparece agora (a IA e o MCP só veem o que está ligado; as Opções e o Backup
                               # sempre, para a pessoa poder ligar de novo)
                               own=[(app_tools.ROUNDS_F, lambda args, person: round_tools.rounds_text(person), after(config, "enabled_rounds")),
                                         (app_tools.MEMORIES_F, lambda args, person: memory.memories_text(args.get("busca")), lambda: config.load_config()["ia_on"]),
                                         (app_tools.FORGET_F, lambda args, person: memory.forget_sentence(args.get("frase")), lambda: config.load_config()["ia_on"]),
                                         (app_tools.BOARD_F, lambda args, person: screen.board_text(), lambda: config.load_config()["quadros_on"]),
                                         (app_tools.CHANGE_BOARD_F, lambda args, person: screen.board_change(args), lambda: config.load_config()["quadros_on"]),
                                         (app_tools.HOW_TO_USE_F, lambda args, person: app_tools.how_to_use(args.get("pergunta"))),
                                         (app_tools.OPTIONS_F, lambda args, person: round_tools.options_text()), (app_tools.CHANGE_OPTIONS_F, lambda args, person: round_tools.change_options(args)),
                                         (app_tools.STAGES_F, lambda args, person: round_tools.ready_steps_text(args), after(config, "enabled_rounds")),
                                         (app_tools.VIEW_ROUND_F, lambda args, person: round_tools.view_round_text(args.get("ronda")), after(config, "enabled_rounds")),
                                         (app_tools.EDIT_ROUND_F, lambda args, person: round_tools.edit_round(args), after(config, "enabled_rounds")),
                                         (app_tools.BACKUP_F, lambda args, person: f"Backup salvo em share/correria/backups/{backup.make_backup()}."),
                                         (app_tools.INDICATORS_F, lambda args, person: json.dumps(IND.for_ai(), ensure_ascii=False, separators=(",", ":"))),
                                         (app_tools.QUOTAS_F, lambda args, person: app_tools.quotas_text()),
                                         (app_tools.NOTEBOOK_F, lambda args, person: NB.stash(args.get("titulo"), args.get("texto"), str((person or {}).get("nome") or "")),
                                          lambda: notebooks.is_notebook_enabled() and NB.send_on("guardar")),
                                         (app_tools.SPREADSHEETS_F, lambda args, person: PLAN.text(), lambda: config.load_config()["planilhas_on"]),
                                         (app_tools.REFRESH_SPREADSHEET_F, lambda args, person: PLAN.refresh(args.get("lista")),
                                          lambda: config.load_config()["planilhas_on"] and GOOGLE.is_connected()),
                                         (app_tools.EMAILS_F, lambda args, person: government_emails.emails_text(person), lambda: EMAILS.choices()["on"]),
                                         (app_tools.HANDLE_EMAIL_F, after(government_emails, "handle_email"), lambda: EMAILS.choices()["on"]),
                                         (app_tools.PARCELS_F, lambda args, person: parcels.parcels_text(args), after(parcels, "has_parcels")),
                                         (app_tools.CHANGE_PARCEL_F, after(parcels, "handle_parcel"), after(parcels, "has_parcels")),
                                         (app_tools.ACOMPANHAR_ENCOMENDA_F, after(parcel_tracking, "follow_by_tool"), lambda: TRACKED.is_ready()),
                                         (app_tools.ALEXAS_F, lambda args, person: app_tools.alexas_text(), lambda: alexa_devices.ALEXA.is_enabled()),
                                         (app_tools.SPEAK_ALEXA_F, lambda args, person: app_tools.tool_speak_alexa(args), lambda: alexa_devices.ALEXA.is_enabled()),
                                         (app_tools.ALEXA_ALARM_F, lambda args, person: app_tools.tool_alexa_alarm(args), lambda: alexa_devices.ALEXA.is_enabled()),
                                         (app_tools.SCHEDULE_F, coding.tool_schedule, lambda: coding.PROG.has() and outside_mcp.admin_request()),
                                         (app_tools.PROGRESS_F, lambda args, person: coding.PROG.for_ai(), lambda: coding.PROG.has() and outside_mcp.admin_request()),
                                         (app_tools.IS_SCAM_F, lambda args, person: scam_check.is_scam_text(args)),
                                         *[(tool, lambda args, person, do=do: do(args), lambda: config.load_config()["radio_on"]) for tool, do in radio_tools.TOOLS],
                                         (page_tool.READ_PAGE, lambda args, person: page_tool.read_page(args), lambda: CENTRAL.pages.is_on()),
                                         *page_watch_tool.TOOLS, *topic_tools.TOOLS])  # o APPS de agora (os testes trocam)


AGENT = ia.Agent(TOOL_DEF, home_ai.call_ai, settings.log, simulated=settings.DEV and not settings.TOKEN, do_research=home_ai.research_internet, read=home_ai.read_ai_file, memories=lambda: [x["texto"] for x in memory.memories()])


WATCH = watch_app.Watch(TOOL_DEF, lambda: APPS, after(home_assistant, "ha_people"), after(screen_chat, "talk_once"),
                          lambda: config.load_config()["ia_on"], app_tools.YES_RE.match, after(answer, "error_for_humans"))  # o aplicativo do relógio (apk/relogio)
LOCAL_TOOLS = tools.LocalOnly(TOOL_DEF)  # As IAs conectadas e a voz não usam os MCPs de fora
MCP = mcp.Server(LOCAL_TOOLS, settings.VERSION, mcp_server.mcp_instructions, on_write=mcp_server.register_mcp, memories=lambda: [x["texto"] for x in memory.memories()],
                   awaits_yes=mcp_server.wait_yes_mcp, approvals=mcp_server.APPROVALS, on_read=lambda who, f: mcp_server.ACCESSES.has_read(who["id"], f),
                   screen_list=chat_apps.Screens(LOCAL_TOOLS, lambda: config.load_config()["mcp_telas"], mcp.change, on_read=lambda who, f: mcp_server.ACCESSES.has_read(who["id"], f)))


VOICE_TOOL = house_voice.Tools(LOCAL_TOOLS, mcp_server.voice_config, note_down=mcp_server.register_mcp, has_read=mcp_server.read_by_voice)
VOICE_MCP = mcp.Server(VOICE_TOOL, settings.VERSION, mcp_server.mcp_instructions, on_write=mcp_server.register_mcp, on_read=mcp_server.read_by_voice)
VOICE_PT = house_voice.Connection(os.path.join(settings.DATA_DIR, "voz.json"), settings.SUPERVISOR, settings.TOKEN or "", settings.PORT, settings.log)


home_alerts.BUTTONS.make["acesso"] = mcp_server.answer_access


home_alerts.BUTTONS.make["agenda"] = government_emails.answer_calendar


round_steps.build_rounds()


home_alerts.BUTTONS.make[topic_follow.BUTTON] = topic_follow.answer_button
home_alerts.BUTTONS.make["celular"] = from_phone.answer_from_phone
home_alerts.BUTTONS.make["celular-desfazer"] = from_phone.undo_from_phone
