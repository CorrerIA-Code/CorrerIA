import { historicoNaMemoria } from "../shared/memory-history.js";
import { LitElement, html, nothing } from "../../vendor/lit-all.min.js";
import "../shared/teclas.js"; // O Tab e as setas no computador (o mesmo arquivo em todos os apps)
import "../shared/abanova.js"; // a tela numa aba nova pelo botão do meio (o mesmo arquivo em todos os apps)
import "../shared/appsdosite.js"; // a lista de apps no site do CorrerIA (o mesmo arquivo em todos os apps)
import "../shared/dobrartudo.js"; // Abrir tudo e Fechar tudo (o mesmo arquivo em todos os apps)
import "../shared/semcorte.js"; // O texto dos botões nunca é cortado (o mesmo arquivo em todos os apps)
import { TituloDataMixin } from "../screens/calendar/titulo-data.js";
import { LembrarMixin } from "../screens/routines/lembrar.js";
import { MemoriaIaMixin } from "../shared/memoria-ia.js";
import { BuscaMixin, naoVeio } from "../shared/busca.js";
import { GuardaMixin } from "../shared/guarda.js";
import { DadosAvisoMixin } from "../shared/dados-aviso.js";
import { AcessoMixin } from "../shared/acesso.js";
import { ensureFonts } from "./fonts.js";
import { detectDark } from "../api/api.js";
import { EventStore } from "./events.js";
import { ModelsMixin } from "../screens/routines/models.js";
import { ChatMixin } from "../screens/chat-panel.js";
import { RewardsMixin } from "../screens/score/rewards.js";
import { definir as definirFeriados } from "../../../rootfs/app/shared/feriados.js";
import { TasksMixin } from "../screens/routines/tasks.js";
import { MemoriaMixin, recolherMs } from "../screens/now/memoria-card.js";
import { AgoraResumoMixin } from "../screens/now/agora-resumo.js";
import { AnexosMixin } from "../screens/routines/anexos-ui.js";
import { MedInfoMixin } from "../screens/routines/medinfo-ui.js";
import { AvisarMixin } from "../screens/calendar/avisar-ui.js"; // O Avisar antes
import { TempoMixin } from "../screens/calendar/tempo-ui.js"; // A chuva nos compromissos e os avisos do INMET
import { SairMixin } from "../screens/calendar/sair-ui.js"; // A hora de sair para o compromisso
import { DiaristaMixin } from "../screens/now/diarista-ui.js"; // O dia da diarista
import { VacinasMixin } from "../screens/family/vacinas-ui.js"; // Vacinas em dia
import { DocumentosMixin } from "../screens/family/documentos-ui.js"; // Os documentos que vencem
import { PreparosMixin } from "../screens/calendar/preparos-ui.js"; // Os preparativos da festa e da viagem
import { CombinarMixin } from "../screens/calendar/combinar-ui.js"; // O horário livre para todos e o Mandar
import { ContagemMixin } from "../screens/calendar/contagem-ui.js"; // Os dias que faltam
import { MalaMixin } from "../screens/calendar/mala-ui.js"; // Os remédios da viagem
import { ComoMixin } from "../screens/routines/como-ui.js"; // Como se faz, a folha do MemorIA
import { MedidasMixin } from "../screens/family/medidas-ui.js"; // Peso, pressão e febre
import { CarroMixin } from "../screens/family/carro-ui.js"; // O carro pelos quilômetros
import { EtiquetaMixin } from "../screens/routines/etiqueta-ui.js"; // A Etiqueta de encostar
import { AparelhoMixin } from "../screens/routines/aparelho-ui.js"; // O aparelho que marca a rotina
import { FolhaMixin } from "../screens/routines/folha-ui.js"; // Levar para o médico
import { MudouMixin } from "../screens/calendar/mudou.js"; // Outra pessoa mudou o compromisso com a janela aberta
import { SonoMixin } from "../screens/now/sono-ui.js"; // A noite (o Google Health do Home Assistant)
import { EstoqueMixin } from "../screens/routines/estoque-ui.js"; // Quanto resta do remédio
import { cleanBlocos, cleanPedido, cleanQuadro } from "../screens/now/panel-cards.js";
import { PainelMixin } from "../screens/now/painel.js";
import { DataMixin } from "../screens/settings/datapanel.js";
import { ApagadosMixin } from "../screens/settings/apagados.js"; // Dados › Apagados
import { CopiasMixin } from "../screens/settings/copias.js"; // Dados, as cópias antigas no Google
import "../shared/abrecaminho.js"; // O Abrir do «Como faço para…?» (o mesmo arquivo em todos os apps)
import { canonPath, openTab, openRoom, watchHaPath, haLink, janelaDe, novoDoCaminho } from "./routes.js";
import { renderCronologiaGraficos } from "../screens/reports/charts.js";
import { renderCronologiaRelatorio, relFiltroInicial } from "../screens/reports/graficos-relatorio.js";
import { hexToRgba, plural, startOfDay, sameDay } from "../helpers/util.js";
import { ligarFeriados, THEME_KEY, MODE_KEY, HOUR_H, EMBED, EMBED_CHAT, icon, LADO_CURTO, HEAD, local } from "./keys.js";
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
import { temHA } from "../shared/basics.js";
export { temHA } from "../shared/basics.js";
// The Tela cheia only from this width on (the same as the MemorIA, and where the sheet goes beside the cards)
const FULL_MIN = 1100;
// ?novo=<tipo>&janela=1 ({tipo}), a página só com a janela de cadastro do tipo, dentro de um quadro do CorrerIA: sem a barra de baixo, a lateral e o
// alto, sem entradas no histórico (o Voltar é do CorrerIA) e com os avisos {novo: "pronto" | "salvo" | "fechou", tipo} para a página em volta
const JANELA = typeof location !== "undefined" ? janelaDe(location.search) : null;
// O histórico da janela na memória (a caixa de seleção e a de horário também não tocam no do navegador)
if (JANELA && typeof window !== "undefined") historicoNaMemoria(window);
/* As janelas de adicionar e de editar (.sheet.larga, até 1280 px a partir de 1000 px); a ficha, as confirmações, as listas curtas e a Conversa ficam
   como estão */
export const JANELAS_LARGAS = new Set(["form", "todo", "pessoa", "demerit", "calendar", "catbulk", "extra", "prize", "import", "rvtodo"]);
/** The icon of a window, by its title. */
export const sheetIc = (t = "") =>
  /^Apagar/.test(t) ? "trash" : /^Comprei/.test(t) ? "package" : /^Mudar|^Editar/.test(t) ? "pencil" : /^Adicionar|^Novo|^Nova/.test(t) ? "plus" : /^Prêmio/.test(t) ? "gift" : /^Extrato|^Pontos/.test(t) ? "trophy" :
  /^Versões/.test(t) ? "archive-restore" : /^Backups/.test(t) ? "archive" : /^Trazer|^Revisar/.test(t) ? "list-checks" : /^Quem fez/.test(t) ? "users" : /^Feito em parte/.test(t) ? "circle-pause" : /^Qualquer hora/.test(t) ? "clock" : /^Personalizar/.test(t) ? "sliders-horizontal" :
  /Outlook|^Exportar/.test(t) ? "external-link" : /^Ordem/.test(t) ? "grip-vertical" : /calendário/i.test(t) ? "calendar-days" : /^Manutenção/.test(t) ? "wrench" : /^Lendo/.test(t) ? "scan-text" :
  /^Levar para o médico/.test(t) ? "stethoscope" : /^Falar|disse/.test(t) ? "mic" : /^Colar/.test(t) ? "clipboard-paste" : /^Tarefa/.test(t) ? "list-checks" : /^Conversa/.test(t) ? "message-circle" : "calendar";
export const foldKeyOf = (card) => {
  if (!card) return "";
  const head = card.firstElementChild && card.firstElementChild.matches(HEAD) ? card.firstElementChild : null;
  const t = head && (head.querySelector("h2, .overline") || head);
  return card.id || (card.dataset && card.dataset.card) || (t ? t.textContent.trim() : "");
};
export const fieldKeyOf = (field) => {
  const l = field && field.querySelector(":scope > .flabel, :scope > .flabel-row > .flabel");
  return l ? l.textContent.trim().replace(/\s*[(·].*$/, "").replace(/s$/, "") : "";
};

class CronologiaApp extends FoldsMixin(MosaicMixin(BarcodeMixin(CalendarsCore(NavigationMixin(EmbeddedMixin(AwayMixin(EditEvent(EventSheet(ImportScreen(CameraMixin(ShellMixin(SheetsMixin(ExportScreen(FullScreen(DayRows(NowScreen(CalendarScreen(CalendarsScreen(SettingsScreen(SettingsAi(MalaMixin(ComoMixin(CarroMixin(ContagemMixin(CombinarMixin(PreparosMixin(AparelhoMixin(DocumentosMixin(MedidasMixin(VacinasMixin(DiaristaMixin(SairMixin(TempoMixin(FolhaMixin(EtiquetaMixin(AvisarMixin(LembrarMixin(TituloDataMixin(EstoqueMixin(SonoMixin(MudouMixin(MedInfoMixin(AnexosMixin(AgoraResumoMixin(AcessoMixin(DadosAvisoMixin(GuardaMixin(BuscaMixin(MemoriaIaMixin(PainelMixin(ChatMixin(CopiasMixin(ApagadosMixin(DataMixin(MemoriaMixin(TasksMixin(RewardsMixin(ModelsMixin(LitElement))))))))))))), "CronologIA")))))))))))))))))))))))))))))))))))))))))))))) {
  static properties = {
    _ladoCurto: { state: true }, // A barra lateral recolhida
    _busca: { state: true }, // A busca rápida ({chave: texto})
    _sair: { state: true }, // «Salvar as mudanças?»
    _csel: { state: true },
    _desk: { state: true },
    _wide: { state: true },
    _full: { state: true },
    _conv: { state: true },
    _quadro: { state: true },
    _blocos: { state: true },
    _pedido: { state: true },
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
    _falta: { state: true }, // O campo obrigatório que o Salvar recusou vazio (a borda vermelha)
    _toast: { state: true },
    _theme: { state: true },
    _dark: { state: true },
    _now: { state: true },
    _cursor: { state: true },
    _mode: { state: true },
    _query: { state: true },
    _cam: { state: true },
    _ver: { state: true },
    _home: { state: true },
  };

  static styles = appStyles;

  constructor() {
    super();
    this._busca = {};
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
    this._janela = JANELA;
    // a notification of the placar: the app opens on Recompensas (not in the window of the CorrerIA: its address is not read)
    const open = this._janela ? null : openTab();
    if (open) {
      this._path = open;
      history.replaceState({ ...(history.state || {}), rvDepth: 0, rvPath: open }, "");
      // 1.109.1 (the owner: "não abre filtrando na aba de rotinas somente daquele cômodo"): the room of the link in the search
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
    this._ver = 0;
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
    this._quadro = null; // {titulo, linhas: [{nome, valor, destaque}], n, de}: what the CorrerIA shows in the panel now
    // The two blocks of the CorrerIA 1.50.0 ({esquerda, meio}); undefined: nothing came (the panel of always)
    this._blocos = undefined;
    this._placarDito = undefined; // what the CorrerIA was told about the Placar (can it be one of its lists)
    this._pedido = null; // The quick request of the panel ({texto, enviando, resposta, confirmar, erro})
    this._pedidoFim = 0;
    this._onSlotResize = () => {
      if (this._tellChatSlot) this._tellChatSlot();
      this._mosaicoDepois(); // O mosaico do Agora, de novo na largura nova
    };
    this._onParentMsg = (ev) => {
      if (this._janela) return this._janelaOrdem(ev);
      if (!EMBED_CHAT || ev.origin !== location.origin || ev.source !== window.parent) return;
      // The Quadro de sensores of the CorrerIA 1.47.0 ({quadro: {titulo, linhas, n, de}}; null takes the card away)
      if (ev.data && typeof ev.data === "object" && "quadro" in ev.data) this._quadro = cleanQuadro(ev.data.quadro);
      // (not its own {painel: "pronto", blocos: 2}, which comes back when there is no page around)
      if (ev.data && typeof ev.data === "object" && "blocos" in ev.data && !("painel" in ev.data)) this._blocos = cleanBlocos(ev.data.blocos);
      if (ev.data && typeof ev.data === "object" && "pedido" in ev.data && !("painel" in ev.data)) this._setPedido(cleanPedido(ev.data.pedido));
      const c = ev.data && ev.data.conversa;
      if (!c || typeof c !== "object") return;
      // Recolher_ms, the Recolher of its Conversa (the CorrerIA 1.85.0), also the time of the Anotações opened here 1.152.0: adicionar, o Adicionar
      // daqui do alto (o CorrerIA 1.87.0 diz quando há um app da família para criar algo) 1.184.0: fixa, a Conversa fixada lá (o alfinete; o
      // CorrerIA 1.114.0): o Anotações não a fecha, e as duas ficam uma embaixo da outra 1.193.0: o YouTube do CorrerIA 1.120.0 (youtube: ligado lá;
      // youtube_aberto: no lugar da Conversa) 1.252.0: a Visita em casa do CorrerIA 1.181.0 (sem ela, null: sem o botão; true: há visita) 1.221.0:
      // novas, quantas mensagens a pessoa não leu (o CorrerIA 1.158.0; um de antes só manda a novidade)
      const now = { aberta: !!c.aberta, novidade: !!c.novidade, novas: Math.max(0, Math.trunc(Number(c.novas)) || 0), pedir: !!c.pedir, recolher_ms: recolherMs(c.recolher_ms), adicionar: !!c.adicionar, fixa: !!c.fixa, youtube: !!c.youtube, youtube_aberto: !!c.youtube_aberto, visita: typeof c.visita === "boolean" ? c.visita : null };
      const antes = this._conv;
      if (!antes || ["aberta", "novidade", "novas", "pedir", "recolher_ms", "adicionar", "fixa", "youtube", "youtube_aberto", "visita"].some((k) => antes[k] !== now[k])) this._conv = now;
      this._memoConversa(antes, now);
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
    this._ladoCurto = local.get(LADO_CURTO, false) === true;
    this.toggleAttribute("lado-curto", this._ladoCurto);
    ensureFonts();
    window.addEventListener("popstate", this._onPopState);
    window.addEventListener("keydown", this._onKey);
    if (EMBED_CHAT) window.addEventListener("keydown", this._onBipNfce, true);
    window.addEventListener("message", this._onParentMsg);
    window.addEventListener("resize", this._onSlotResize);
    // the CorrerIA tells back whether its Conversa is open; This panel has the two blocks, and whether the Placar shows 1.145.0: the nine blocks
    // (the CorrerIA 1.76.0), and which of the fixed ones have something to show (tem)
    if (EMBED_CHAT) this._tellParent("pronto", { blocos: 9, placar: this._placarAqui(), tem: this._fixosTem(), youtube: true, fotos: true });
    // /app/<slug>/mais/rotinas (the link of a round of the CorrerIA): the panel of the Home Assistant passes the rest of the address by message,
    // also to a screen that was already open
    if (!EMBED && !this._janela) {
      this._stopHaPath = watchHaPath((p) => {
        // Também as telas da barra lateral (a aba nova do botão do meio do mouse)
        if (p === "/buscar") return this._toSearch();
        // /app/<slug>/novo/<tipo> (o CorrerIA sem o tela): a janela do tipo, assim que o app tiver os dados
        const tipo = novoDoCaminho(p);
        if (tipo) return this._novoPede(tipo);
        const to = haLink(p) || { path: canonPath(p), room: "" };
        if (to.ir) return void window.abreCaminho.ir(to.ir, this._mapaTelas()); // O Abrir da Conversa do CorrerIA
        if (to.evento) return this._eventoPede(to.evento);
        if (to.room) this._catQ = to.room;
        if (to.path !== this._path) this._go(to.path);
        else this.requestUpdate();
      });
    }
    document.addEventListener("visibilitychange", this._onVisible);
    if (this._mql && this._mql.addEventListener) this._mql.addEventListener("change", this._onScheme);
    if (this._deskMq && this._deskMq.addEventListener) this._deskMq.addEventListener("change", this._onDesk);
    if (this._wideMq && this._wideMq.addEventListener) this._wideMq.addEventListener("change", this._onWide);
    this._tick = setInterval(() => (this._now = Date.now()), 30000);
    this._themeTimer = setInterval(() => this._syncDark(), 3000);
    this._syncDark();
    if (this.api && !this._started) this._start();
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
    this._stopTeclas = window.tecladoComputador({ raiz: () => this.renderRoot, realce: false, janelas: ".sheet, .sair-caixa", adicionar: ".tab.fab" }); // O Tab e as setas no computador
    // o Abrir tudo e o Fechar tudo; Nas janelas também, numa linha logo depois do título 1.187.1: a ficha do evento tem o .ev-head no lugar do
    // .sheet-head (sem ele, o botão ia para uma linha acima da alça)
    window.dobrarTudo.observar(this.renderRoot, { janelas: [{ janela: ".sheet", cabeca: ".sheet-head, .ev-head", cabecas: ".field.dobravel > [aria-expanded]" }] });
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
    const target = (e) => {
      if (!e.target.closest) return null;
      // a control inside the title (the Dia todo of Horário) is the control's; the field around the title (a <label
      // class="field">, the Título) is not a control
      const ctl = e.target.closest("button, a, input, select, textarea, label:not(.flabel):not(.field)");
      const head = e.target.closest(".panel.dobra > .fold-head");
      if (head) return ctl ? null : [head, false];
      const lab = e.target.closest(".sheet .field.dobravel > .flabel, .sheet .field.dobravel > .flabel-row");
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
    const solta = () => {
      if (!this._segura) return;
      this._segura = null;
      this._aparaFolga();
    };
    this.renderRoot.addEventListener("wheel", solta, { passive: true });
    this.renderRoot.addEventListener("touchmove", solta, { passive: true });
    // Tocar em outro lugar (a barra de rolagem, outro botão) também solta; o toque no título prende de novo no click
    this.renderRoot.addEventListener("pointerdown", solta, { passive: true });
    // Rolar para cima tira a folga que ficou abaixo da tela (o scroll não sobe até aqui: a captura). Com o título preso, a rolagem que o navegador
    // corta quando a página encurta depois do desenho (o fim da página) também volta
    this.renderRoot.addEventListener(
      "scroll",
      () => {
        this._semPular();
        this._aparaFolga();
      },
      { capture: true, passive: true },
    );
  }

  updated(changed) {
    this.toggleAttribute("dark", this._dark);
    this._mosaicoDepois(); // O mosaico do Agora (só no computador) e a seta de cada cartão (_setas)
    this._buscaConfig();
    this._cfgPares(); // As Configurações em linhas de dois no computador (busca.js)
    this._buscaRecompensas();
    this._realcarDepois(this._query); // o termo marcado depois de a tela parar de mudar (busca.js)
    this._overSync();
    this.toggleAttribute("full", this._fullOn());
    this.toggleAttribute("janela", !!this._janela);
    this._novoPasso(); // The window of /novo/<tipo> or of ?novo=<tipo>&janela=1, once the data came
    this._faltouAbre(); // O que o Restaurar não trouxe, com outra janela aberta no fim dele
    // Inside the CorrerIA, where its Conversa goes (after the layout of this render)
    if (this._embedChat) requestAnimationFrame(() => this._tellChatSlot());
    // The Placar can be a list of a block of the CorrerIA only when it has something to show (the scoreboard on, and Na tela cheia da Agora): it is
    // told when that changes
    if (this._embedChat && this._started) {
      const tem = this._placarAqui();
      if (tem !== this._placarDito) {
        this._placarDito = tem;
        this._tellParent("placar", { tem });
      }
      // The sheet of the MemorIA only goes into a block when there is one now
      const fixos = JSON.stringify(this._fixosTem());
      if (fixos !== this._fixosDito) {
        this._fixosDito = fixos;
        this._tellParent("fixos", { tem: this._fixosTem() });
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
    this._malaVe(changed);
    this._folhasVe();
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
        this._loadVoos();
        if (this._memoriaOn()) this._loadMemoria(true);
        this._loadFolhas(); // Se há um MemorIA que conta as folhas
        // O servidor lê o registro de novo: o Google Health que acabou de entrar no Home Assistant aparece aqui
        if (this.api.registry) this.api.registry().catch(() => {});
      }
      if (tab === "avisos") this._loadVoos();
      if (tab === "dados") this._loadBackups();
      if (tab === "sobre") this._loadNovidades();
    }
    if (changed.has("_ready") && this._ready && !this._voos) this._loadVoos();
  }

  _onVisible() {
    if (document.visibilityState === "visible") {
      this._now = Date.now();
      this._syncDark();
      this._folhasVe(true);
    }
  }

  _syncDark() {
    const dark = this._theme === "dark" ? true : this._theme === "light" ? false : detectDark();
    if (dark !== this._dark) this._dark = dark;
  }

  // ------------------------------------------------------------ data

  async _start() {
    this._started = true;
    this._store = new EventStore(this.api, () => this._ver++);
    this.api.onStatus((up) => (this._online = up));
    if (this.api.onHa) this.api.onHa((up) => this._onHa(up));
    if (this.api.onDados) this.api.onDados((d) => this._dadosMudou(d));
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
            this._showToast(`${t.person ? `${t.person}: o` : "O"} botão ${t.action === "tomei" ? "Tomei" : "Adiar"} chegou ao app`);
          }
          this._testSeen = t && t.at;
          definirFeriados(ix && ix.feriados); // Os da BrasilAPI (o ano que falta, a conta)
          this._home = ix;
        })
        .catch(() => {});
  }

  /** O app perdeu o Home Assistant (a faixa do alto diz) ou voltou a ter: o que foi lido sem ele, de novo. */
  _onHa(up) {
    this._haFora = !up;
    if (!up || !this._ready) return;
    this._voltou();
    this._refreshAi();
    this._loadVoice(true);
    this._store.reloadAll();
  }

  /** A conexão voltou: os Gráficos e o Relatório que não tinham carregado, sozinhos. */
  _voltou() {
    if (this._grafErr) this._loadGrafRel("graf", true);
    if (this._relErr) this._loadGrafRel("rel", true);
  }

  /** Com quem a tela está sem conexão ("": com ninguém). */
  _semConexao() {
    return !this._online ? "o CronologIA" : this._haFora ? (temHA() ? "o Home Assistant" : "o site") : "";
  }

  async _boot(again) {
    try {
      const res = await this.api.bootstrap();
      this._version = res.version || "";
      this._atalho = res.atalho || null;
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
        this._voltou();
      }
    } catch (err) {
      if (!this._ready) this._bootError = err.message || String(err);
      if (!again) setTimeout(() => this._boot(false), 3000);
    }
  }

  // ------------------------------------------------------------ render

  render() {
    this._donosMemo = null;
    ligarFeriados(this._app("feriados", true) !== false);
    if (!this._ready) {
      return html`<div class="root"><div class="app"><main><div class="boot-msg">${this._haFora ? html`${icon("wifi-off")}<span>Sem conexão com o ${window.appsDoSite.casa().ha ? "Home Assistant" : "site"}. Reconectando…</span>` : this._bootError ? html`${icon("circle-alert")}<span>Não consegui abrir o CronologIA: ${this._bootError}. Tentando de novo…</span>` : html`<span class="spin">${icon("loader-circle")}</span><span>Abrindo a agenda…</span>`}</div></main></div></div>`;
    }
    const view = this._shownView();
    const accent = this._accent();
    const dark = this._dark;
    const style = `--rv-accent:${accent.fill};--rv-accent-ink:${dark ? accent.claro || accent.fill : accent.ink};--rv-accent-soft:${hexToRgba(accent.fill, dark ? 0.18 : 0.14)};--rv-accent-faint:${hexToRgba(accent.fill, dark ? 0.08 : 0.07)};--rv-accent-ink-light:${accent.ink};`;
    // Inside the CorrerIA (?novo=<tipo>&janela=1), the page is the window: nothing of the app around it
    if (this._janela) return html`<div class="root" style=${style}><div class="app"></div>${this._renderSheet()} ${this._renderToast()} ${this._renderCamera()} ${this._renderFileInputs()}</div>`;
    let page;
    if (view.name === "calendar") page = this._renderCalendar();
    // Sem os dados guardados, os números não são verdade: os Gráficos e o Relatório dizem o porquê (e não pedem nada)
    else if ((view.name === "graficos" || view.name === "relatorio") && this._dadosNaoAbriu()) {
      page = html`<section class="page">${this._renderHead(view.name === "graficos" ? "Gráficos" : "Relatório", null, this._dadosCard(), !this._desk)}</section>`;
    } else if (view.name === "graficos") {
      if (!this._grafData && !this._grafBusy && !this._grafErr) this._loadGrafRel("graf");
      page = renderCronologiaGraficos(this, icon);
    } else if (view.name === "relatorio") {
      if (!this._relData && !this._relBusy && !this._relErr) this._loadGrafRel("rel");
      page = renderCronologiaRelatorio(this, icon);
    } else if (view.name === "more") page = this._renderMore();
    else if (view.name === "rewards") page = this._renderRewards();
    else if (view.name === "routines") page = this._renderRoutinesTab();
    else page = this._dadosNaoAbriu() ? html`<section class="page">${this._renderHead("Agora", null)}</section>` : this._renderNow();
    if (view.name !== "now") this._medsHold = this._choresHold = false;
    return html`
      <div class="root" style=${style}>
        <div class="app">
          ${!this.env || this.env.topbar ? html`<header class="topbar"><div class="title">Cronolog<b>IA</b></div></header>` : nothing}
          ${this._semConexao() ? html`<div class="offline" role="status">${icon("wifi-off")}<span>Sem conexão com ${this._semConexao()}. Reconectando…</span></div>` : this._dadosFaixa()}
          ${this._renderSide(view)}
          <main @touchstart=${(e) => this._onSwipeStart(e)} @touchend=${(e) => this._onSwipeEnd(e)}>${page}</main>
          ${this._renderNav(view)}
        </div>
        ${this._renderSheet()} ${this._renderToast()} ${this._renderCamera()} ${this._renderFileInputs()}
      </div>
    `;
  }

  /** Mais › Pontos e deméritos. */
  _naDemeritos(view) {
    return view.name === "more" && view.tab === "recompensas";
  }

  /** Mais › Pessoas e férias (o /mais/ferias também abre ali). */
  _naPessoas(view) {
    return view.name === "more" && view.tab === "avisos";
  }

  /** Mais › Rotinas, ou a 4ª aba Rotinas (sem as recompensas). */
  _naRotinas(view) {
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
    const f = this._relFiltro || relFiltroInicial();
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

  async _loadGrafRel(kind, force = false) {
    if (!this.api || !this.api.reportData) return;
    const isGraf = kind === "graf";
    const q = new URLSearchParams();
    if (isGraf) {
      q.set("periodo", this._grafPeriodo || "30d");
      if (this._grafPeriodo === "outro") {
        q.set("inicio", this._grafInicio);
        q.set("fim", this._grafFim);
      }
      if (this._grafCal) q.set("cal", this._grafCal);
    }
    const qs = isGraf ? q.toString() : this._relQuery();
    const keyProp = isGraf ? "_grafKey" : "_relKey";
    const busyProp = isGraf ? "_grafBusy" : "_relBusy";
    const dataProp = isGraf ? "_grafData" : "_relData";
    const errProp = isGraf ? "_grafErr" : "_relErr";
    if (!force && this[keyProp] === qs && (this[busyProp] || (this[dataProp] && !this[errProp]))) return;
    this[keyProp] = qs;
    this[busyProp] = true;
    this[errProp] = "";
    this.requestUpdate();
    try {
      const res = await this.api.reportData(qs);
      if (this[keyProp] !== qs) return;
      this[dataProp] = res;
    } catch (e) {
      if (this[keyProp] !== qs) return;
      this[errProp] = naoVeio(e, "CronologIA"); // Com o Tentar de novo (antes, «Failed to fetch», e mais nada)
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
