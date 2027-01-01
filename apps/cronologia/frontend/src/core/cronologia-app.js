import { historyInMemory } from "../shared/memory-history.js";
import { LitElement, html, nothing } from "../../vendor/lit-all.min.js";
import "../shared/accessibility.js"; // O leitor de tela e a linha que se move pelo teclado (o mesmo arquivo em todos os apps)
import "../shared/keyboard-keys.js"; // O Tab e as setas no computador (o mesmo arquivo em todos os apps)
import "../shared/new-tab.js"; // a tela numa aba nova pelo botão do meio (o mesmo arquivo em todos os apps)
import "../shared/site-apps.js"; // a lista de apps no site do CorrerIA (o mesmo arquivo em todos os apps)
import "../shared/fold-all.js"; // Abrir tudo e Fechar tudo (o mesmo arquivo em todos os apps)
import "../shared/no-clipping.js"; // O texto dos botões nunca é cortado (o mesmo arquivo em todos os apps)
import { TitleDateMixin } from "../screens/calendar/title-date.js";
import { RememberMixin } from "../screens/routines/remind.js";
import { AiMemoryMixin } from "../shared/ai-memory.js";
import { SearchMixin, didNotCome } from "../shared/search.js";
import { StoreMixin } from "../shared/unsaved-changes.js";
import { NoticeDataMixin } from "../shared/data-notice.js";
import { AccessMixin } from "../shared/access.js";
import { ensureFonts } from "./fonts.js";
import { detectDark } from "../api/api.js";
import { EventStore } from "./events.js";
import { ModelsMixin } from "../screens/routines/models.js";
import { ChatMixin } from "../screens/chat-panel.js";
import { RewardsMixin } from "../screens/score/rewards.js";
import { useAllergens } from "../../../rootfs/app/services/allergies.js";
import { assign as setHolidays, useHolidays } from "../../../rootfs/app/shared/holidays.js";
import { useCalendar } from "../../../rootfs/app/services/vaccine-rules.js";
import { TasksMixin } from "../screens/routines/tasks.js";
import { MemoriaMixin, collapseDelayMs } from "../screens/now/memoria-card.js";
import { NowSummaryMixin } from "../screens/now/now-summary.js";
import { AttachmentsMixin } from "../screens/routines/attachments-ui.js";
import { MedInfoMixin } from "../screens/routines/medicine-info-ui.js";
import { NotifyMixin } from "../screens/calendar/notify-before-ui.js"; // O Avisar antes
import { WeatherMixin } from "../screens/calendar/weather-ui.js"; // A chuva nos compromissos e os avisos do INMET
import { FootballMixin } from "../screens/settings/football.js";
import { LeaveMixin } from "../screens/calendar/leave-time-ui.js"; // A hora de sair para o compromisso
import { CleanerMixin } from "../screens/now/cleaner-ui.js"; // O dia da diarista
import { VaccinesMixin } from "../screens/family/vaccines-ui.js"; // Vacinas em dia
import { DocumentsMixin } from "../screens/family/documents-ui.js"; // Os documentos que vencem
import { PrepsMixin } from "../screens/calendar/preparations-ui.js"; // Os preparativos da festa e da viagem
import { CombineMixin } from "../screens/calendar/find-time-ui.js"; // O horário livre para todos e o Mandar
import { CountdownMixin } from "../screens/calendar/countdown-ui.js"; // Os dias que faltam
import { PackingMixin } from "../screens/calendar/travel-medicine-ui.js"; // Os remédios da viagem
import { HowMixin } from "../screens/routines/how-to-ui.js"; // Como se faz, a folha do MemorIA
import { MeasurementsMixin } from "../screens/family/measures-ui.js"; // Peso, pressão e febre
import { CarMixin } from "../screens/family/car-ui.js"; // O carro pelos quilômetros
import { TagMixin } from "../screens/routines/touch-tag-ui.js"; // A Etiqueta de encostar
import { DeviceMixin } from "../screens/routines/device-ui.js"; // O aparelho que marca a rotina
import { SheetMixin } from "../screens/routines/doctor-sheet-ui.js"; // Levar para o médico
import { ChangedMixin } from "../screens/calendar/edit-conflict.js"; // Outra pessoa mudou o compromisso com a janela aberta
import { SensoresMixin } from "../screens/settings/sensors-ui.js"; // O sensor de cada medida e do sono
import { SleepMixin } from "../screens/now/sleep-ui.js"; // A noite
import { StockMixin } from "../screens/routines/stock-ui.js"; // Quanto resta do remédio
import { cleanBlocks, cleanRequest, cleanBoard } from "../screens/now/panel-cards.js";
import { PanelMixin } from "../screens/now/wall-panel.js";
import { DataMixin } from "../screens/settings/data-panel.js";
import { DeletedMixin } from "../screens/settings/deleted.js"; // Dados › Apagados
import { BackupsMixin } from "../screens/settings/old-copies.js"; // Dados, as cópias antigas no Google
import "../shared/open-path.js"; // O Abrir do «Como faço para…?» (o mesmo arquivo em todos os apps)
import { canonPath, openTab, openRoom, watchHaPath, haLink, dialogOf, newFromPath } from "./routes.js";
import { renderCronologiaCharts } from "../screens/reports/charts.js";
import { renderCronologiaReport, reportInitialFilter } from "../screens/reports/charts-report.js";
import { hexToRgba, plural, startOfDay, sameDay } from "../helpers/util.js";
import { icon } from "../helpers/icon.js";
import { enableHolidays, THEME_KEY, MODE_KEY, HOUR_H, EMBED, EMBED_CHAT, SHORT_SIDE, local } from "./keys.js";
import { FoldsMixin } from "../components/folds.js";
import { MosaicMixin } from "../components/mosaic.js";
import { BarcodeMixin } from "./barcode.js";
import { CalendarsCore } from "./calendars.js";
import { NavigationMixin } from "./navigation.js";
import { EmbeddedMixin } from "./embedded.js";
import { AwayMixin } from "../screens/family/away.js";
import { EditEvent } from "../screens/calendar/edit-event.js";
import { EventSheet } from "../screens/calendar/event-sheet.js";
import { ImportScreen } from "../screens/calendar/import.js";
import { CameraMixin } from "../components/camera.js";
import { ShellMixin } from "../components/shell.js";
import { SheetsMixin } from "../components/sheets.js";
import { ExportScreen } from "../screens/calendar/export.js";
import { FullScreen } from "../screens/now/full-screen.js";
import { DayRows } from "../screens/calendar/day-rows.js";
import { NowScreen } from "../screens/now/now.js";
import { CalendarScreen } from "../screens/calendar/calendar.js";
import { CalendarsScreen } from "../screens/settings/calendars.js";
import { SettingsScreen } from "../screens/settings/settings.js";
import { SettingsAi } from "../screens/settings/settings-ai.js";
import { appStyles } from "../styles/index.js";
import { hasHA } from "../shared/basics.js";
import { opening } from "../shared/opening.js";
import { useDayParts } from "../../../rootfs/app/services/kinds.js";
import { useRegions } from "../../../rootfs/app/integrations/inmet.js";
import { useServices } from "../../../rootfs/app/helpers/calendar-services.js";
import { useHouseDial } from "../../../rootfs/app/shared/phone-codes.js";
// The Tela cheia only from this width on (the same as the MemorIA, and where the sheet goes beside the cards)
const FULL_MIN = 1100;
// ?novo=<tipo>&janela=1 ({tipo}), a página só com a janela de cadastro do tipo, dentro de um quadro do CorrerIA: sem a barra de baixo, a lateral e o
// alto, sem entradas no histórico (o Voltar é do CorrerIA) e com os avisos {novo: "pronto" | "salvo" | "fechou", tipo} para a página em volta
const DIALOG = typeof location !== "undefined" ? dialogOf(location.search) : null;
// O histórico da janela na memória (a caixa de seleção e a de horário também não tocam no do navegador)
if (DIALOG && typeof window !== "undefined") historyInMemory(window);

class CronologiaApp extends FoldsMixin(MosaicMixin(BarcodeMixin(CalendarsCore(NavigationMixin(EmbeddedMixin(AwayMixin(EditEvent(EventSheet(ImportScreen(CameraMixin(ShellMixin(SheetsMixin(ExportScreen(FullScreen(DayRows(NowScreen(CalendarScreen(CalendarsScreen(SettingsScreen(SettingsAi(PackingMixin(HowMixin(CarMixin(CountdownMixin(CombineMixin(PrepsMixin(DeviceMixin(DocumentsMixin(MeasurementsMixin(VaccinesMixin(CleanerMixin(LeaveMixin(FootballMixin(WeatherMixin(SheetMixin(TagMixin(NotifyMixin(RememberMixin(TitleDateMixin(StockMixin(SensoresMixin(SleepMixin(ChangedMixin(MedInfoMixin(AttachmentsMixin(NowSummaryMixin(AccessMixin(NoticeDataMixin(StoreMixin(SearchMixin(AiMemoryMixin(PanelMixin(ChatMixin(BackupsMixin(DeletedMixin(DataMixin(MemoriaMixin(TasksMixin(RewardsMixin(ModelsMixin(LitElement))))))))))))), "CronologIA")))))))))))))))))))))))))))))))))))))))))))))))) {
  static properties = {
    _ladoCurto: { state: true }, // A barra lateral recolhida
    _search: { state: true }, // A busca rápida ({chave: texto})
    _leaving: { state: true }, // «Salvar as mudanças?»
    _csel: { state: true },
    _desk: { state: true },
    _wide: { state: true },
    _full: { state: true },
    _conv: { state: true },
    _board: { state: true },
    _blocos: { state: true },
    _request: { state: true },
    _pnBusca: { state: true },
    _pnBuscaAberta: { state: true },
    api: { attribute: false },
    env: { attribute: false },
    _ready: { state: true },
    _bootError: { state: true },
    _online: { state: true },
    _haFora: { state: true },
    _path: { state: true },
    _sheet: { state: true },
    _form: { state: true },
    _missing: { state: true }, // O campo obrigatório que o Salvar recusou vazio (a borda vermelha)
    _toast: { state: true },
    _theme: { state: true },
    _dark: { state: true },
    _now: { state: true },
    _cursor: { state: true },
    _mode: { state: true },
    _query: { state: true },
    _cam: { state: true },
    _revision: { state: true },
    _home: { state: true },
  };

  static styles = appStyles;

  constructor() {
    super();
    this._search = {};
    this.api = null;
    this.env = null;
    this._ready = false;
    this._bootError = null;
    this._online = true;
    this._haFora = false; // o app sem o Home Assistant
    // an old address (kept in the history by an earlier version) becomes the new one
    this._path = canonPath((history.state && history.state.rvPath) || "");
    if (history.state && history.state.rvPath != null && history.state.rvPath !== this._path) history.replaceState({ ...history.state, rvPath: this._path }, "");
    // The window of a type inside the CorrerIA ({tipo}); null: the app of always
    this._dialog = DIALOG;
    // a notification of the placar: the app opens on Recompensas (not in the window of the CorrerIA: its address is not read)
    const open = this._dialog ? null : openTab();
    if (open) {
      this._path = open;
      history.replaceState({ ...(history.state || {}), rvDepth: 0, rvPath: open }, "");
      // The room of the link in the search
      const r = openRoom();
      if (r) this._catQ = r;
    }
    this._sheet = null;
    this._form = null;
    this._toast = null;
    this._theme = local.get(THEME_KEY, "auto");
    this._dark = false;
    this._now = Date.now();
    this._cursor = startOfDay(new Date());
    this._mode = local.get(MODE_KEY, "mes");
    this._query = "";
    this._cam = null;
    this._revision = 0;
    this._home = null;
    this._states = {};
    this._entities = {};
    this._devices = {};
    this._prefs = { calendars: {}, app: {} };
    this._medInfo = {};
    this._medBusy = false;
    this._medErr = "";
    this._ai = { ready: false, images: false, entities: [] };
    this._aiAt = 0;
    this._user = { name: "" };
    this._version = "";
    this._showAllDay = false;
    this._scrollWeek = true;
    this._onPopState = this._onPopState.bind(this);
    this._onVisible = this._onVisible.bind(this);
    this._mql = window.matchMedia ? window.matchMedia("(prefers-color-scheme: dark)") : null;
    this._onScheme = () => this._syncDark();
    // computador (1000 px or more, the same as the CSS): Agora in two columns
    this._deskMq = window.matchMedia ? window.matchMedia("(min-width: 1000px)") : null;
    this._desk = !!(this._deskMq && this._deskMq.matches);
    this._onDesk = () => (this._desk = !!this._deskMq.matches);
    // Tela cheia of Agora; leaving the fullscreen of the browser (its own Esc, the Voltar of the phone) leaves it too. Only on a big screen (1100 px
    // or more, like the MemorIA): the button, and a screen that gets narrow leaves it
    this._embed = EMBED;
    this._conv = null; // {aberta, novidade, novas}: the Conversa of the CorrerIA around, for its button
    this._embedChat = EMBED_CHAT;
    this._board = null; // {titulo, linhas: [{nome, valor, destaque}], n, de}: what the CorrerIA shows in the panel now
    // The two blocks of the CorrerIA 1.50.0 ({esquerda, meio}); undefined: nothing came (the panel of always)
    this._blocos = undefined;
    this._placarDito = undefined; // what the CorrerIA was told about the Placar (can it be one of its lists)
    this._request = null; // The quick request of the panel ({texto, enviando, resposta, confirmar, erro})
    this._pedidoFim = 0;
    this._onSlotResize = () => {
      if (this._tellChatSlot) this._tellChatSlot();
      this._mosaicAfter(); // O mosaico do Agora, de novo na largura nova
    };
    this._onParentMsg = (ev) => {
      if (this._dialog) return this._dialogOrder(ev);
      if (!EMBED_CHAT || ev.origin !== location.origin || ev.source !== window.parent) return;
      // The Quadro de sensores of the CorrerIA 1.47.0 ({quadro: {titulo, linhas, n, de}}; null takes the card away)
      if (ev.data && typeof ev.data === "object" && "quadro" in ev.data) this._board = cleanBoard(ev.data.quadro);
      // (not its own {painel: "pronto", blocos: 2}, which comes back when there is no page around)
      if (ev.data && typeof ev.data === "object" && "blocos" in ev.data && !("painel" in ev.data)) this._blocos = cleanBlocks(ev.data.blocos);
      if (ev.data && typeof ev.data === "object" && "pedido" in ev.data && !("painel" in ev.data)) this._setRequest(cleanRequest(ev.data.pedido));
      const c = ev.data && ev.data.conversa;
      if (!c || typeof c !== "object") return;
      // Recolher_ms, the Recolher of its Conversa (the CorrerIA 1.85.0), also the time of the Anotações opened here 1.152.0: adicionar, o Adicionar
      // daqui do alto (o CorrerIA 1.87.0 diz quando há um app da família para criar algo) 1.184.0: fixa, a Conversa fixada lá (o alfinete; o
      // CorrerIA 1.114.0): o Anotações não a fecha, e as duas ficam uma embaixo da outra 1.193.0: o YouTube do CorrerIA 1.120.0 (youtube: ligado lá;
      // youtube_aberto: no lugar da Conversa) 1.252.0: a Visita em casa do CorrerIA 1.181.0 (sem ela, null: sem o botão; true: há visita) 1.221.0:
      // novas, quantas mensagens a pessoa não leu (o CorrerIA 1.158.0; um de antes só manda a novidade). spotify e spotify_aberto, radio e radio_aberto: como os do YouTube. conversar: false
      // com a IA de lá desligada, e aí o Conversar sai do alto; um CorrerIA de antes não manda
      const now = { aberta: !!c.aberta, novidade: !!c.novidade, novas: Math.max(0, Math.trunc(Number(c.novas)) || 0), conversar: c.conversar !== false, pedir: !!c.pedir, recolher_ms: collapseDelayMs(c.recolher_ms), adicionar: !!c.adicionar, fixa: !!c.fixa, youtube: !!c.youtube, youtube_aberto: !!c.youtube_aberto, spotify: !!c.spotify, spotify_aberto: !!c.spotify_aberto, radio: !!c.radio, radio_aberto: !!c.radio_aberto, visita: typeof c.visita === "boolean" ? c.visita : null };
      const before = this._conv;
      if (!before || ["aberta", "novidade", "novas", "conversar", "pedir", "recolher_ms", "adicionar", "fixa", "youtube", "youtube_aberto", "spotify", "spotify_aberto", "radio", "radio_aberto", "visita"].some((k) => before[k] !== now[k])) this._conv = now;
      this._memoConversation(before, now);
    };
    this._full = EMBED;
    this._wideMq = window.matchMedia ? window.matchMedia(`(min-width: ${FULL_MIN}px)`) : null;
    this._wide = !!(this._wideMq && this._wideMq.matches);
    this._onWide = () => {
      this._wide = !!this._wideMq.matches;
      if (!this._wide && this._full && !this._embed) this._setFull(false);
    };
    this._onFsChange = () => {
      const d = this._fsDoc;
      if (d && d.fullscreenElement) this._fsOn = true;
      else if (this._fsOn) {
        this._fsOn = false;
        if (this._full) this._setFull(false);
      }
    };
  }

  // ------------------------------------------------------------ lifecycle

  connectedCallback() {
    super.connectedCallback();
    this._ladoCurto = local.get(SHORT_SIDE, false) === true;
    this.toggleAttribute("lado-curto", this._ladoCurto);
    ensureFonts();
    window.addEventListener("popstate", this._onPopState);
    window.addEventListener("keydown", this._onKey);
    if (EMBED_CHAT) window.addEventListener("keydown", this._onBipNfce, true);
    window.addEventListener("message", this._onParentMsg);
    window.addEventListener("resize", this._onSlotResize);
    // the CorrerIA tells back whether its Conversa is open; This panel has the two blocks, and whether the Placar shows 1.145.0: the nine blocks
    // (the CorrerIA 1.76.0), and which of the fixed ones have something to show (tem)
    if (EMBED_CHAT) this._tellParent("pronto", { blocos: 9, placar: this._scoreboardHere(), tem: this._recurringsHave(), youtube: true, spotify: true, radio: true, fotos: true, legenda: true });
    // /app/<slug>/mais/rotinas (the link of a round of the CorrerIA): the panel of the Home Assistant passes the rest of the address by message,
    // also to a screen that was already open
    if (!EMBED && !this._dialog) {
      this._stopHaPath = watchHaPath((p) => {
        // Também as telas da barra lateral (a aba nova do botão do meio do mouse)
        if (p === "/buscar") return this._fromOutside(() => this._toSearch());
        // /app/<slug>/novo/<tipo> (o CorrerIA sem o tela): a janela do tipo, assim que o app tiver os dados
        const kind = newFromPath(p);
        if (kind) return this._fromOutside(() => this._newRequest(kind));
        const to = haLink(p) || { path: canonPath(p), room: "" };
        if (to.path === this._path) this._opensLink(to); // nada a trocar: a janela aberta fica
        else this._fromOutside(() => this._opensLink(to));
      });
    }
    document.addEventListener("visibilitychange", this._onVisible);
    if (this._mql && this._mql.addEventListener) this._mql.addEventListener("change", this._onScheme);
    if (this._deskMq && this._deskMq.addEventListener) this._deskMq.addEventListener("change", this._onDesk);
    if (this._wideMq && this._wideMq.addEventListener) this._wideMq.addEventListener("change", this._onWide);
    this._tick = setInterval(() => this._passTime(), 30000);
    this._themeTimer = setInterval(() => this._syncDark(), 3000);
    this._syncDark();
    if (this.api && !this._started) this._start();
  }

  /** O link que o painel do Home Assistant passou (haLink). */
  _opensLink(to) {
    if (to.ir) return void window.abreCaminho.ir(to.ir, this._screenMap()); // O Abrir da Conversa do CorrerIA
    if (to.evento) return this._eventAsks(to.evento);
    if (to.room) this._catQ = to.room;
    if (to.path !== this._path) this._go(to.path);
    else this.requestUpdate();
  }

  disconnectedCallback() {
    super.disconnectedCallback();
    if (this._stopHaPath) this._stopHaPath();
    if (this._stopTeclas) this._stopTeclas();
    window.removeEventListener("popstate", this._onPopState);
    window.removeEventListener("keydown", this._onKey);
    if (EMBED_CHAT) window.removeEventListener("keydown", this._onBipNfce, true);
    clearTimeout(this._bipTimer);
    window.removeEventListener("message", this._onParentMsg);
    window.removeEventListener("resize", this._onSlotResize);
    document.removeEventListener("visibilitychange", this._onVisible);
    if (this._mql && this._mql.removeEventListener) this._mql.removeEventListener("change", this._onScheme);
    if (this._deskMq && this._deskMq.removeEventListener) this._deskMq.removeEventListener("change", this._onDesk);
    if (this._wideMq && this._wideMq.removeEventListener) this._wideMq.removeEventListener("change", this._onWide);
    if (this._fsDoc) this._fsDoc.removeEventListener("fullscreenchange", this._onFsChange);
    clearInterval(this._tick);
    clearInterval(this._themeTimer);
    this._toastTimer?.();
    clearTimeout(this._memoBack);
    this._stopStream();
    if (this._store) this._store.dispose();
  }

  willUpdate(changed) {
    if (changed.has("api") && this.api && !this._started && this.isConnected) this._start();
  }

  firstUpdated() {
    if (this._stopTeclas) this._stopTeclas();
    this._stopTeclas = window.tecladoComputador({ raiz: () => this.renderRoot, realce: false, janelas: ".sheet, .leave-box", adicionar: ".tab.fab" }); // O Tab e as setas no computador
    // o Abrir tudo e o Fechar tudo; Nas janelas também, numa linha logo depois do título 1.187.1: a ficha do evento tem o .ev-head no lugar do
    // .sheet-head (sem ele, o botão ia para uma linha acima da alça)
    window.dobrarTudo.observar(this.renderRoot, { janelas: [{ janela: ".sheet", cabeca: ".sheet-head, .ev-head", cabecas: ".field.foldable > [aria-expanded]" }] });
    // Por um instante, as Configurações desenham os cartões de todas as abas, e o Abrir tudo e o Fechar tudo tocam em todos
    this.renderRoot.addEventListener("dobrartudo-todas", (e) => {
      this._cfgTodas = !!e.detail.liga;
      this.requestUpdate();
      e.detail.espera = this.updateComplete;
    });
    // Sem o ícone, a linha de baixo, a letra menor
    if (window.semCorte) window.semCorte.observar(this.renderRoot, { botoes: ".seg > button, .btn, .pick, .chip, .model" });
    window.abaNova.ligar(this.renderRoot); // A tela numa aba nova pelo botão do meio do mouse
    window.appsDoSite.ligar(this.renderRoot); // No site, o nome do app no alto abre a lista de apps
    this.renderRoot.addEventListener("change", (e) => this._touches(e), true); // antes de quem salva (_puts)
    const target = (e) => {
      if (!e.target.closest) return null;
      // a control inside the title (the Dia todo of Horário) is the control's; the field around the title (a <label
      // class="field">, the Título) is not a control
      const ctl = e.target.closest("button, a, input, select, textarea, label:not(.flabel):not(.field)");
      const head = e.target.closest(".panel.fold > .fold-head");
      if (head) return ctl ? null : [head, false];
      const lab = e.target.closest(".sheet .field.foldable > .flabel, .sheet .field.foldable > .flabel-row");
      return lab && !(ctl && lab.contains(ctl)) ? [lab, true] : null;
    };
    this.renderRoot.addEventListener("click", (e) => {
      const t = target(e);
      if (!t) return;
      // the title of a <label class="field">: no focus on the box (no keyboard) when folding
      if (t[1]) e.preventDefault();
      this._toggleFold(t[0], t[1]);
    });
    this.renderRoot.addEventListener("keydown", (e) => {
      if (e.key !== "Enter" && e.key !== " ") return;
      const t = target(e);
      if (!t) return;
      e.preventDefault();
      this._toggleFold(t[0], t[1]);
    });
    // Quem rola a tela solta o título preso pelo _toggleFold
    const release = () => {
      if (!this._segura) return;
      this._segura = null;
      this._trimSlack();
    };
    this.renderRoot.addEventListener("wheel", release, { passive: true });
    this.renderRoot.addEventListener("touchmove", release, { passive: true });
    // Tocar em outro lugar (a barra de rolagem, outro botão) também solta; o toque no título prende de novo no click
    this.renderRoot.addEventListener("pointerdown", release, { passive: true });
    // Rolar para cima tira a folga que ficou abaixo da tela (o scroll não sobe até aqui: a captura). Com o título preso, a rolagem que o navegador
    // corta quando a página encurta depois do desenho (o fim da página) também volta
    this.renderRoot.addEventListener(
      "scroll",
      () => {
        this._noSkip();
        this._trimSlack();
      },
      { capture: true, passive: true },
    );
  }

  updated(changed) {
    this.toggleAttribute("dark", this._dark);
    if (!this._ready || changed.has("_ready")) opening(!this._ready && !this._haFora && !this._bootError, this._dark); // a logo, até a agenda chegar
    this._mosaicAfter(); // O mosaico do Agora (só no computador) e a seta de cada cartão (_arrows)
    this._searchConfig();
    this._cfgPairs(); // As Configurações em linhas de dois no computador (search.js)
    this._searchRewards();
    this._highlightLater(this._query); // o termo marcado depois de a tela parar de mudar (search.js)
    this._overSync();
    this.toggleAttribute("full", this._fullOn());
    this.toggleAttribute("janela", !!this._dialog);
    this._newStep(); // The window of /novo/<tipo> or of ?novo=<tipo>&janela=1, once the data came
    this._missingOpens(); // O que o Restaurar não trouxe, com outra janela aberta no fim dele
    // Inside the CorrerIA, where its Conversa goes (after the layout of this render)
    if (this._embedChat) requestAnimationFrame(() => this._tellChatSlot());
    // The Placar can be a list of a block of the CorrerIA only when it has something to show (the scoreboard on, and Na tela cheia da Agora): it is
    // told when that changes
    if (this._embedChat && this._started) {
      const has = this._scoreboardHere();
      if (has !== this._placarDito) {
        this._placarDito = has;
        this._tellParent("placar", { tem: has });
      }
      // The sheet of the MemorIA only goes into a block when there is one now
      const recurrings = JSON.stringify(this._recurringsHave());
      if (recurrings !== this._fixosDito) {
        this._fixosDito = recurrings;
        this._tellParent("fixos", { tem: this._recurringsHave() });
      }
    }
    // left Agora (a link in a card): the Tela cheia ends there
    if (this._full && !this._embed && this._ready && this._shownView().name !== "now") this._setFull(false, true);
    this._markTabs();
    this._labelIcons();
    this._applyFolds();
    // the date buttons are their own element and draw after this one: what a closed field shows is read again then
    requestAnimationFrame(() => this._fieldVals());
    this._chatAfterRender();
    // Agora › MemorIA: the trecho of now, once a minute and when the next one starts
    this._memoriaTick();
    this._packingSee(changed);
    this._sheetsSee();
    if (this._focusSearch) {
      const inp = this.renderRoot.querySelector("input[data-q='buscar']");
      if (inp) {
        this._focusSearch = false;
        inp.focus({ preventScroll: true });
        try {
          inp.setSelectionRange(inp.value.length, inp.value.length);
        } catch {
          /* type=search may refuse */
        }
      }
    }
    if (this._scrollWeek) {
      const grid = this.renderRoot.querySelector(".tgrid-scroll");
      if (grid) {
        this._scrollWeek = false;
        const now = new Date();
        const hour = this._view().name === "calendar" && sameDay(this._cursor, now) ? Math.max(0, now.getHours() - 1) : 7;
        grid.scrollTop = hour * HOUR_H;
      }
    }
    // Ao voltar para os Gráficos ou o Relatório, os números de agora: ficavam os da primeira vez que a tela abriu
    if (changed.has("_path")) {
      const kind = { graficos: "graf", relatorio: "rel" }[this._view().name];
      if (kind && this[`_${kind}Data`] && !this[`_${kind}Busy`]) this._loadReportChart(kind, true);
    }
    if (changed.has("_path") && this._view().name === "more") {
      // the tab bar scrolls sideways on narrow screens: keep the open tab in sight
      const bar = this.renderRoot.querySelector(".more-tabs");
      const on = bar && bar.querySelector("button.on");
      if (on) {
        const l = on.offsetLeft;
        const r = l + on.offsetWidth;
        if (l < bar.scrollLeft) bar.scrollLeft = l - 8;
        else if (r > bar.scrollLeft + bar.clientWidth) bar.scrollLeft = r - bar.clientWidth + 8;
      }
      const tab = this._view().tab;
      if (tab === "integracoes") {
        this._refreshAi(false);
        this._loadUsage();
        this._loadFlights();
        this._loadFootball();
        if (this._memoriaOn()) this._loadMemoria(true);
        this._loadSheets(); // Se há um MemorIA que conta as folhas
      }
      if (tab === "avisos") this._loadFlights();
      if (tab === "dados") this._loadBackups();
      if (tab === "sobre") this._loadNews();
    }
    if (changed.has("_ready") && this._ready && !this._voos) this._loadFlights();
  }

  /** A hora de agora. Quando o dia vira, o Calendário que estava em hoje segue para o novo hoje: o app aberto desde ontem adicionava em ontem. */
  _passTime() {
    const before = new Date(this._now);
    this._now = Date.now();
    const today = startOfDay(new Date(this._now));
    if (sameDay(this._cursor, before) && !sameDay(this._cursor, today)) this._cursor = today;
  }

  _onVisible() {
    if (document.visibilityState === "visible") {
      this._passTime();
      this._syncDark();
      this._sheetsSee(true);
    }
  }

  _syncDark() {
    const dark = this._theme === "dark" ? true : this._theme === "light" ? false : detectDark();
    if (dark !== this._dark) this._dark = dark;
  }

  // ------------------------------------------------------------ data

  async _start() {
    this._started = true;
    this._store = new EventStore(this.api, () => this._revision++);
    this.api.onStatus((up) => (this._online = up));
    if (this.api.onHa) this.api.onHa((up) => this._onHa(up));
    if (this.api.onDados) this.api.onDados((d) => this._dataChanged(d));
    this.api.onReconnect(() => this._boot(true));
    await this._boot(false);
    this.api.subscribeCalendars((ev) => this._onCalendar(ev)).catch(() => {});
    this.api.subscribePrefs((prefs) => this._setPrefs(prefs)).catch(() => {});
    if (this.api.subscribeHome)
      this.api
        .subscribeHome((ix) => {
          // A button tapped on the test alert (Mais › Avisos): say so here too.
          const t = ix && ix.test;
          if (t && this._home && t.at !== this._testSeen && Date.now() - t.at < 120000) {
            this._haptic("success");
            this._showToast(`${t.person ? `${t.person}: o` : "O"} botão ${t.action === "tomei" ? "Tomei" : "Adiar"} chegou ao CronologIA`);
          }
          this._testSeen = t && t.at;
          useHolidays(ix && ix.holidayRules);
          useAllergens(ix && ix.allergens);
          setHolidays(ix && ix.feriados); // Os da BrasilAPI (o ano que falta, a conta)
          if (ix) useHouseDial(ix.dial);
          if (ix && ix.names) useRegions(ix.names.regions), useServices(ix.names.services);
          if (ix && ix.vaccineCalendar) useCalendar(ix.vaccineCalendar); // O que o servidor usa: ele pode ter baixado um mais novo
          this._home = ix;
        })
        .catch(() => {});
  }

  /** O app perdeu o Home Assistant (a faixa do alto diz) ou voltou a ter: o que foi lido sem ele, de novo. */
  _onHa(up) {
    this._haFora = !up;
    if (!up || !this._ready) return;
    this._cameBack();
    this._refreshAi();
    this._loadVoice(true);
    this._store.reloadAll();
  }

  /** A conexão voltou: os Gráficos e o Relatório que não tinham carregado, sozinhos. */
  _cameBack() {
    if (this._grafErr) this._loadReportChart("graf", true);
    if (this._relErr) this._loadReportChart("rel", true);
  }

  /** Com quem a tela está sem conexão ("": com ninguém). */
  _noConnection() {
    return !this._online ? "o CronologIA" : this._haFora ? (hasHA() ? "o Home Assistant" : "o site") : "";
  }

  async _boot(again) {
    try {
      const res = await this.api.bootstrap();
      this._version = res.version || "";
      this._shortcut = res.atalho || null;
      this._user = res.user || { name: "" };
      this._ai = res.ai || this._ai;
      this._aiAt = Date.now();
      this._loadVoice();
      this._states = res.states || {};
      this._entities = res.entities || {};
      this._devices = res.devices || {};
      this._prefs = res.prefs || { calendars: {}, app: {} };
      this._medInfo = res.med_info || {};
      this._ready = true;
      this._bootError = null;
      this._syncStore();
      if (again) {
        this._store.reloadAll();
        this._cameBack();
      }
    } catch (err) {
      if (!this._ready) this._bootError = err.message || String(err);
      if (!again) setTimeout(() => this._boot(false), 3000);
    }
  }

  // ------------------------------------------------------------ render

  render() {
    this._donosMemo = null;
    enableHolidays(this._app("feriados", true) !== false);
    useDayParts(this._app("partes_do_dia", null));
    if (!this._ready) {
      return html`<div class="root"><div class="app"><main><div class="boot-msg">${this._haFora ? html`${icon("wifi-off")}<span>Sem conexão com o ${window.appsDoSite.casa().ha ? "Home Assistant" : "site"}. Reconectando…</span>` : this._bootError ? html`${icon("circle-alert")}<span>Não consegui abrir o CronologIA: ${this._bootError}. Tentando de novo…</span>` : nothing}</div></main></div></div>`;
    }
    const view = this._shownView();
    const accent = this._accent();
    const dark = this._dark;
    const style = `--rv-accent:${accent.fill};--rv-accent-ink:${dark ? accent.claro || accent.fill : accent.ink};--rv-accent-soft:${hexToRgba(accent.fill, dark ? 0.18 : 0.14)};--rv-accent-faint:${hexToRgba(accent.fill, dark ? 0.08 : 0.07)};--rv-accent-ink-light:${accent.ink};`;
    // Inside the CorrerIA (?novo=<tipo>&janela=1), the page is the window: nothing of the app around it
    if (this._dialog) return html`<div class="root" style=${style}><div class="app"></div>${this._renderSheet()} ${this._renderToast()} ${this._renderCamera()} ${this._renderFileInputs()}</div>`;
    let page;
    if (view.name === "calendar") page = this._renderCalendar();
    // Sem os dados guardados, os números não são verdade: os Gráficos e o Relatório dizem o porquê (e não pedem nada)
    else if ((view.name === "graficos" || view.name === "relatorio") && this._dataFailedToOpen()) {
      page = html`<section class="page">${this._renderHead(view.name === "graficos" ? "Gráficos" : "Relatório", null, this._cardData(), !this._desk)}</section>`;
    } else if (view.name === "graficos") {
      if (this._reportMissing("graf")) this._loadReportChart("graf", true);
      page = renderCronologiaCharts(this, icon);
    } else if (view.name === "relatorio") {
      if (this._reportMissing("rel")) this._loadReportChart("rel", true);
      page = renderCronologiaReport(this, icon);
    } else if (view.name === "more") page = this._renderMore();
    else if (view.name === "rewards") page = this._renderRewards();
    else if (view.name === "routines") page = this._renderRoutinesTab();
    else page = this._dataFailedToOpen() ? html`<section class="page">${this._renderHead("Agora", null)}</section>` : this._renderNow();
    if (view.name !== "now") this._medsHold = this._choresHold = false;
    return html`
      <div class="root" style=${style}>
        <div class="app">
          ${!this.env || this.env.topbar ? html`<header class="topbar"><div class="title">Cronolog<b>IA</b></div></header>` : nothing}
          ${this._noConnection() ? html`<div class="offline" role="status">${icon("wifi-off")}<span>Sem conexão com ${this._noConnection()}. Reconectando…</span></div>` : this._dataRange()}
          ${this._renderSide(view)}
          <main @touchstart=${(e) => this._onSwipeStart(e)} @touchend=${(e) => this._onSwipeEnd(e)}>${page}</main>
          ${this._renderNav(view)}
        </div>
        ${this._renderSheet()} ${this._renderToast()} ${this._renderCamera()} ${this._renderFileInputs()}
      </div>
    `;
  }

  /** Mais › Pontos e deméritos. */
  _inDemerits(view) {
    return view.name === "more" && view.tab === "recompensas";
  }

  /** Mais › Pessoas e férias (o /mais/ferias também abre ali). */
  _inPeople(view) {
    return view.name === "more" && view.tab === "avisos";
  }

  /** Mais › Rotinas, ou a 4ª aba Rotinas (sem as recompensas). */
  _inRoutines(view) {
    return view.name === "routines" || (view.name === "more" && view.tab === "rotinas");
  }

  /** Rotinas as a tab of the bottom bar (Recompensas off): the same screen as Mais › Rotinas. */
  _renderRoutinesTab() {
    const n = this._catalogCount();
    return html`<section class="page more-page routines-tab">
      ${this._renderHead("Rotinas", { text: n ? plural(n, "cadastro", "cadastros") : "Nada cadastrado" })}
      ${this._renderCatalog()}
    </section>`;
  }

  /** Done (or paid) as the lists show it: maintenance has no done state (it moves to its next date). */
  _rowDone(e) {
    if (e.todo) return !!e.todo.done;
    if (e.gerencia) return !!this._checkOf(e);
    if (!e.kind) return !!this._checkOf(e); // any event can be marked Feito
    return !!(e.kind && e.kind.kind !== "manutencao" && this._checkOf(e));
  }

  _relQuery() {
    const f = this._relFiltro || reportInitialFilter();
    const q = new URLSearchParams();
    q.set("periodo", f.periodo || "mes");
    if (f.periodo === "outro") {
      if (f.inicio) q.set("inicio", f.inicio);
      if (f.fim) q.set("fim", f.fim);
    }
    const acc = this._accent ? this._accent() : null;
    if (acc && acc.fill) q.set("cor", acc.fill);
    return q.toString();
  }

  /** Os Gráficos (graf) ou o Relatório (rel) sem os dados, ou com os de um dia que já virou. */
  _reportMissing(kind) {
    if (this[`_${kind}Busy`] || this[`_${kind}Err`]) return false;
    const at = this[`_${kind}At`];
    return !this[`_${kind}Data`] || (!!at && !sameDay(new Date(at), new Date()));
  }

  async _loadReportChart(kind, force = false) {
    if (!this.api || !this.api.reportData) return;
    const isChart = kind === "graf";
    const q = new URLSearchParams();
    if (isChart) {
      q.set("periodo", this._grafPeriodo || "30d");
      if (this._grafPeriodo === "outro") {
        q.set("inicio", this._grafInicio);
        q.set("fim", this._grafFim);
      }
      if (this._grafCal) q.set("cal", this._grafCal);
    }
    const qs = isChart ? q.toString() : this._relQuery();
    const keyProp = isChart ? "_grafKey" : "_relKey";
    const busyProp = isChart ? "_grafBusy" : "_relBusy";
    const dataProp = isChart ? "_grafData" : "_relData";
    const errProp = isChart ? "_grafErr" : "_relErr";
    if (!force && this[keyProp] === qs && (this[busyProp] || (this[dataProp] && !this[errProp]))) return;
    this[keyProp] = qs;
    this[busyProp] = true;
    this[errProp] = "";
    this.requestUpdate();
    try {
      const res = await this.api.reportData(qs);
      if (this[keyProp] !== qs) return;
      this[dataProp] = res;
      this[isChart ? "_grafAt" : "_relAt"] = Date.now();
    } catch (e) {
      if (this[keyProp] !== qs) return;
      this[errProp] = didNotCome(e, "CronologIA"); // Com o Tentar de novo (antes, «Failed to fetch», e mais nada)
    } finally {
      if (this[keyProp] === qs) {
        this[busyProp] = false;
        this.requestUpdate();
      }
    }
  }
}

if (!customElements.get("cronologia-app")) customElements.define("cronologia-app", CronologiaApp);

export { CronologiaApp };
