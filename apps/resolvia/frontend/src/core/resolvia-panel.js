import { openTab, openRoom, watchHaPath, haLink } from "./deeplink.js";
import { paintFieldVals } from "../shared/campovalor.js";
import { aboutPage } from "../shared/about.js";
import { LitElement, html, nothing } from "../../vendor/lit-all.min.js";
import { AcessoMixin } from "../shared/acesso.js";
import { MemoriaIaMixin } from "../shared/memoria-ia.js";
import { BuscaMixin, altoFechado } from "../shared/busca.js";
import { GuardaMixin } from "../shared/guarda.js";
import { DadosAvisoMixin } from "../shared/dados-aviso.js";
import { JanelaMixin } from "./janela.js"; // A janela de cadastro sozinha, no Adicionar do CorrerIA
import { CronoMixin } from "./crono.js";
import { ComoSeFazMixin } from "../shared/como-se-faz.js";
import { FilaMixin } from "./fila.js"; // O que foi anotado ou marcado sem conexão vai quando ela voltar
import { SalvarMixin } from "./salvar.js"; // O adicionar, o salvar, o mover e o apagar, e as janelas que esperam o sim do servidor
import { ensureFonts } from "./fonts.js";
import "../shared/teclas.js"; // O Tab e as setas no computador (o mesmo arquivo em todos os apps)
import "../shared/abanova.js"; // a tela numa aba nova pelo botão do meio (o mesmo arquivo em todos os apps)
import "../shared/appsdosite.js"; // a lista de apps no site do CorrerIA (o mesmo arquivo em todos os apps)
import "../shared/dobrartudo.js"; // Abrir tudo e Fechar tudo (o mesmo arquivo em todos os apps)
import "../shared/abrecaminho.js"; // O Abrir do «Como faço para…?» (o mesmo arquivo em todos os apps)
import "../shared/sempular.js"; // O título do cartão que fecha fica no lugar (o mesmo arquivo no MemorIA e no EconomIA)
import "../shared/semcorte.js"; // O texto dos botões nunca é cortado (o mesmo arquivo em todos os apps)
import { DataMixin } from "../screens/datapanel.js";
import { PointsMixin } from "../screens/points.js";
import { SuggestMixin } from "../screens/suggest.js";
import { RoomsMixin } from "../screens/rooms.js";
import { ChatMixin } from "../screens/chat-panel.js";
import { ExternalMixin } from "../components/external.js";
import { LembrarMixin } from "../components/lembrar.js";
import { PassosMixin } from "../components/passos.js";
import { ConsertosMixin } from "../screens/consertos.js";
import { NoAgoraMixin } from "../screens/no-agora.js";
import { DividirMixin } from "../components/dividir.js";
import { ChegarMixin } from "../components/chegar.js";
import { PhotosMixin } from "../components/photos.js";
import { ChartsMixin } from "../screens/charts.js";
import { CorreriaMixin } from "../screens/correria.js";
import { F, has, hexToRgba, keyOf } from "../helpers/util.js";
import { THEME_KEY, LOCAL_PREFS_KEY, icon, store, LADO_CURTO, INCLUIR_KEY, AGRUPAR_FECHADO_KEY } from "./keys.js";
import { FoldsMixin } from "../components/folds.js";
import { ListsCore } from "./lists.js";
import { NavigationMixin } from "./navigation.js";
import { ReportScreen } from "../screens/report.js";
import { AddScreen } from "../screens/add.js";
import { CameraMixin } from "../components/camera.js";
import { EditItem } from "../screens/edit-item.js";
import { EditList } from "../screens/edit-list.js";
import { ShellMixin } from "../components/shell.js";
import { ListsScreen } from "../screens/lists.js";
import { ListScreen } from "../screens/list.js";
import { SelectionMixin } from "../screens/selection.js";
import { SearchScreen } from "../screens/search.js";
import { SettingsScreen } from "../screens/settings.js";
import { SettingsAi } from "../screens/settings-ai.js";
import { appStyles } from "../styles/index.js";
export { foldKeyOf } from "../shared/folds.js";
export { temHA } from "../shared/basics.js";

// from config.yaml, put here by the build (frontend/build.mjs); the only place the version is written
// eslint-disable-next-line no-undef
// 2.113.0: as telas que o painel do Home Assistant pode abrir pelo resto do endereço (/app/<slug>/<caminho>)
const HA_TELAS = /^\/(minhas-listas|buscar|mais|listas|graficos|relatorio|consertos|sobre|config(\/(integracoes|dados|aparencia|opcoes))?|lista\/todo\.[^/]+)$/;
export const VERSION = typeof __APP_VERSION__ === "string" ? __APP_VERSION__ : "dev";

/* As janelas de adicionar e de editar (.sheet.larga, até 1280 px a partir de 1000 px); as confirmações, as listas curtas e a Conversa ficam como
   estão */
export const JANELAS_LARGAS = new Set(["item", "customize", "bulk", "lista", "import", "crono"]);
const WHO_KEY = "resolvia-busca-quem";
export const fieldKeyOf = (field) => {
  const l = field && field.querySelector(":scope > .flabel");
  return l ? l.textContent.trim().replace(/\s*\(.*\)$/, "").replace(/s$/, "") : "";
};

/** The icon of a confirmation (its title and its button), by what the button does. */

class ResolviaPanel extends FoldsMixin(ListsCore(NavigationMixin(ReportScreen(AddScreen(CameraMixin(EditItem(EditList(ShellMixin(ListsScreen(ListScreen(SelectionMixin(SearchScreen(SettingsScreen(SettingsAi(FilaMixin(SalvarMixin(ComoSeFazMixin(CronoMixin(JanelaMixin(DadosAvisoMixin(LembrarMixin(ChegarMixin(PassosMixin(ConsertosMixin(DividirMixin(NoAgoraMixin(GuardaMixin(BuscaMixin(MemoriaIaMixin(CorreriaMixin(ChartsMixin(PhotosMixin(ExternalMixin(ChatMixin(RoomsMixin(SuggestMixin(PointsMixin(DataMixin(AcessoMixin(LitElement, "ResolvIA")))))))))))))))))))))))))))))))))))))))) {
  static properties = {
    _ladoCurto: { state: true }, // A barra lateral recolhida
    _photoView: { state: true }, // A photo of a task opened big
    _fotoNao: { state: true }, // Why it did not open
    _busca: { state: true }, // A busca rápida aberta ({chave: texto})
    _sair: { state: true }, // A pergunta «Salvar as mudanças?»
    hass: { attribute: false },
    narrow: { type: Boolean },
    route: { attribute: false },
    panel: { attribute: false },
    _items: { state: true },
    _prefs: { state: true },
    _path: { state: true },
    _alertPeople: { state: true },
    _people: { state: true },
    _sheet: { state: true },
    _form: { state: true },
    _toast: { state: true },
    _query: { state: true },
    _sideQ: { state: true }, // O Procurar das listas da barra lateral
    _falta: { state: true }, // O campo obrigatório que o Salvar recusou vazio (a borda vermelha)
    _searchDone: { state: true },
    _searchRooms: { state: true },
    _searchEquips: { state: true },
    _searchExt: { state: true },
    _theme: { state: true },
    _doneOpen: { state: true },
    // the sections of what is off (Inativas), folded at the end of a list: which ones are open now
    // Selecionar: several items of one list at once {listId, keys: Set}, or null
    _sel: { state: true },
    // Buscar › Selecionar: pending items of any list at once {path, keys: Set of "list|item"}, or null
    _bsel: { state: true },
    _rules: { state: true },
    _cam: { state: true },
    _rooms: { state: true },
    _rulesOk: { state: true },
    _pts: { state: true },
    _ai: { state: true },
    env: { attribute: false },
  };

  static styles = appStyles;

  constructor() {
    super();
    this._busca = {};
    /** Buscar: the lists folded on this visit (open again each time Buscar is entered) */
    this._searchShut = new Set();
    // Buscar › Incluir: closed or open (kept), and De quem é ("" = everyone's lists)
    this._incluirShut = altoFechado(store.get(INCLUIR_KEY));
    this._agruparShut = altoFechado(store.get(AGRUPAR_FECHADO_KEY));
    // O app abre sempre em quem está usando (null); outra escolha vale até fechar o app
    this._searchWho = null;
    store.set(WHO_KEY, null); // (a escolha guardada antes da 2.72.0 sai do aparelho)
    this._items = new Map();
    this._subs = new Map();
    this._polling = new Set();
    this._recent = new Map();
    this._prefs = { lists: {}, app: {} };
    this._prefsLoaded = false;
    this._prefsRemote = false;
    // ?novo=item&janela=1 (o Adicionar do CorrerIA): só a janela de cadastro, e o histórico na memória da página (antes de qualquer entrada)
    this._janelaLer();
    // a janela de cadastro espera as preferências (as listas ocultas): o fim do _loadPrefs
    this._prefsPronto = new Promise((r) => { this._prefsFim = r; });
    // Coming back from a page of the server (the Relatório), the app loads again: it opens where it was (the place is in the history entry), not at
    // the start
    this._path = (history.state && history.state.rvPath) || "";
    this._sheet = null;
    this._form = null;
    this._toast = null;
    this._query = "";
    this._searchDone = false;
    // Buscar also by the room and by the item of the InventarIA (when they are on)
    this._searchRooms = true;
    this._searchEquips = true;
    // ... and by who does it (Serviço externo: "eletricista")
    this._searchExt = true;
    this._theme = store.get(THEME_KEY, "auto");
    this._doneOpen = {};
    this._lastTodoStates = null;
    this._L = [];
    this._rules = [];
    this._cam = null;
    this._rulesOk = false;
    this._rulesUnsub = null;
    this._dataUnsub = null;
    this._ai = null;
    this._aiAt = 0;
    this.env = null;
    this._onPopState = this._onPopState.bind(this);
    this._onResize = this._checkHeight.bind(this);
    this._mql = window.matchMedia ? window.matchMedia("(prefers-color-scheme: dark)") : null;
    this._onScheme = () => this.requestUpdate();
  }

  // ------------------------------------------------------------ lifecycle

  connectedCallback() {
    super.connectedCallback();
    this._ladoCurto = store.get(LADO_CURTO, false) === true;
    this.toggleAttribute("lado-curto", this._ladoCurto);
    ensureFonts();
    // Cor do dia: past midnight, the color of the new day (and the dates) without a reload
    this._today = new Date().toDateString();
    this._dayTimer = setInterval(() => {
      const d = new Date().toDateString();
      if (d !== this._today) {
        this._today = d;
        this.requestUpdate();
      }
    }, 60000);
    window.addEventListener("popstate", this._onPopState);
    window.addEventListener("resize", this._onResize);
    window.addEventListener("keydown", this._onKey);
    if (this._mql && this._mql.addEventListener) this._mql.addEventListener("change", this._onScheme);
    if (this.hass) this._syncSubscriptions();
  }

  /** "/" opens Buscar with the cursor in the box (like the InventarIA), unless something is being typed. */
  _onKey = (e) => {
    if (e.key !== "/" || e.ctrlKey || e.metaKey || e.altKey || this._sheet) return;
    const t = (e.composedPath && e.composedPath()[0]) || e.target;
    if (t && t.closest && t.closest("input, textarea, select, [contenteditable]")) return;
    e.preventDefault();
    // 2.179.0 (a tecla / nos 8 apps): o Procurar da tela em que a pessoa está; sem ele (e no Agora, que leva até lá), a busca de sempre
    const raiz = this.renderRoot;
    const aqui = raiz && raiz.querySelectorAll ? [...raiz.querySelectorAll(".page .search-box input, .page .busca-rapida input")].find((i) => i.offsetWidth) : null;
    if (aqui) aqui.focus();
    else this._toSearch();
  };

  disconnectedCallback() {
    super.disconnectedCallback();
    if (this._stopHaPath) this._stopHaPath();
    if (this._stopTeclas) this._stopTeclas();
    this._bsel = null; // leaving the app also ends Selecionar
    this._sel = null;
    clearInterval(this._dayTimer);
    window.removeEventListener("popstate", this._onPopState);
    window.removeEventListener("resize", this._onResize);
    window.removeEventListener("keydown", this._onKey);
    if (this._mql && this._mql.removeEventListener) this._mql.removeEventListener("change", this._onScheme);
    for (const [, unsub] of this._subs) this._unsub(unsub);
    this._subs.clear();
    for (const [, t] of this._recent) clearTimeout(t);
    this._recent.clear();
    clearTimeout(this._toastTimer);
    this._stopStream();
    if (this._rulesUnsub) this._rulesUnsub.then((f) => f && f()).catch(() => {});
    this._rulesUnsub = null;
    if (this._dataUnsub) this._dataUnsub.then((f) => f && f()).catch(() => {});
    this._dataUnsub = null;
    clearTimeout(this._dadosTimer);
  }

  shouldUpdate(changed) {
    if (changed.size !== 1 || !changed.has("hass")) return true;
    const old = changed.get("hass");
    if (!old || !this.hass) return true;
    // hass changes on every state change in the house; only re-render for ours.
    if (old.themes !== this.hass.themes || old.entities !== this.hass.entities || old.devices !== this.hass.devices || old.user !== this.hass.user || old.connected !== this.hass.connected || old.ha !== this.hass.ha || old.dados !== this.hass.dados) return true;
    const ids = Object.keys(this.hass.states).filter((id) => id.startsWith("todo."));
    const oldIds = Object.keys(old.states).filter((id) => id.startsWith("todo."));
    if (ids.length !== oldIds.length) return true;
    return ids.some((id) => old.states[id] !== this.hass.states[id]);
  }

  willUpdate(changed) {
    if (changed.has("route") && this.route) {
      this._path = this.route.path || "";
    }
    // Leaving the screen (another tab, another list) ends Selecionar: the selection and the mode, in Buscar and in a list
    if (this._bsel && this._bsel.path !== this._path) this._bsel = null;
    if (this._sel && this._sel.path !== this._path) this._sel = null;
    if (changed.has("hass") && this.hass) {
      this._dados = this.hass.dados;
      if (!this._prefsLoaded) {
        this._prefsLoaded = true;
        this._loadPrefs();
        this._loadPoints();
        this._loadRooms();
        this._loadExternal();
        this._loadPassos();
        this._loadDaTarefa();
        this._loadFolhas();
        this._loadChegar();
        this._loadConsertos();
        this._loadPhotos();
      }
      if (!this._filaAberta) {
        this._filaAberta = true;
        this._filaDepois(1500); // O que ficou esperando da outra vez
      }
      if (!this._rulesUnsub && this.isConnected) this._subscribeRules();
      if (!this._dataUnsub && this.isConnected) this._subscribeData();
      if (!this._voiceAsked && this.hass.resolvia && this.hass.resolvia.voiceStatus) {
        this._voiceAsked = true;
        this._loadVoice();
      }
      this._syncSubscriptions();
      const antes = changed.get("hass");
      this._refreshPolled(antes);
      // Home Assistant is back: the AI and the Falar, read while it was away, said «Sem conexão»
      if (antes && antes.ha === false && this.hass.ha) {
        this._refreshAi();
        this._loadVoice(true);
      }
      if (antes && ((antes.ha === false && this.hass.ha) || (antes.connected === false && this.hass.connected))) this._voltou();
    }
    this._dark = this._isDark();
    this._L = this.hass ? this._computeLists() : [];
  }

  _dadosEntendido() {
    return this._data().entendi();
  }

  updated(changed) {
    this.toggleAttribute("dark", this._dark);
    this._overSync();
    this._buscaConfig();
    this._cfgPares(); // As Configurações em linhas de dois no computador (busca.js)
    this._realcarDepois(this._query); // o termo marcado depois de a tela parar de mudar (busca.js)
    this._markTabs();
    this._applyFolds();
    this._applyFieldFolds();
    // what a closed field shows is read again after the elements inside it draw
    requestAnimationFrame(() => paintFieldVals(this.renderRoot));
    this._chatAfterRender();
    this._repLoad(); // A parte do relatório, na tela do relatório
    this._janelaVer(); // Os avisos da janela de cadastro sozinha (pronto, fechou)
    const view = this._view();
    if (view.name === "graficos" && this.hass) this._histLoad(); // Os gráficos de tendência (charts.js)
    // an address of Mais before 2.37 (/mais/dados): the new one in its place (/config/dados)
    if (view.old != null && changed.has("_path")) {
      this._go(view.old, true, history.state && history.state.rvUp ? { rvUp: true } : null);
      return;
    }
    if (changed.has("_path") && view.name === "config") {
      // the tab bar scrolls sideways on narrow screens: keep the chosen tab in sight
      const bar = this.renderRoot.querySelector(".more-tabs");
      const on = bar && bar.querySelector("button.on");
      if (on) {
        const l = on.offsetLeft;
        const r = l + on.offsetWidth;
        if (l < bar.scrollLeft) bar.scrollLeft = l - 8;
        else if (r > bar.scrollLeft + bar.clientWidth) bar.scrollLeft = r - bar.clientWidth + 8;
      }
      const tab = this._configTab();
      if (tab === "integracoes") {
        this._refreshAi(false);
        this._loadPoints();
        this._loadRooms();
        this._loadExternal();
        this._loadPassos();
        this._loadDaTarefa();
        this._loadFolhas();
        this._loadChegar();
        this._loadConsertos();
        this._loadPhotos();
        this._loadUsage();
        this._loadCorreria();
      }
      if (tab === "dados") this._loadBackups();
    }
    if (changed.has("_path") && view.name === "sobre") this._loadNovidades();
    // Buscar: the lists of the results open again each time Buscar is entered (Incluir is kept, 2.68.0)
    // 2.89.0: the link of a round (_openRoom) keeps only that room open while the Buscar is on the screen
    if (changed.has("_path") && this._view().name !== "search") this._openRoom = "";
    if (changed.has("_path") && this._view().name === "search" && this._searchShut.size) {
      this._searchShut.clear();
      this.requestUpdate();
    }
    // Buscar: the cursor goes to the box on the computer (mouse), and when coming from the box
    // of the home or the "/" key. Not on the phone by itself: that would pop the keyboard over the screen.
    if (this._view().name === "search" && (this._focusSearch || (changed.has("_path") && window.matchMedia && window.matchMedia("(hover: hover) and (pointer: fine)").matches))) {
      this._focusSearchBox();
    }
    // Sugestões: the ages of the items, again after a minute
    if (this._view().name === "home" && Date.now() - (this._suggestAt || 0) > 60000) this._loadSuggest();
  }

  firstUpdated() {
    this._checkHeight();
    if (this._stopTeclas) this._stopTeclas();
    this._stopTeclas = window.tecladoComputador({ raiz: () => this.renderRoot, realce: false, janelas: ".sheet, .sair-caixa, .photo-view", adicionar: ".tab.fab" });
    // O Abrir tudo e o Fechar tudo; Nas janelas também, numa linha logo depois do título
    window.dobrarTudo.observar(this.renderRoot, { janelas: [{ janela: ".sheet", cabeca: ".sheet-head", cabecas: ".field > .flabel[aria-expanded], .det-linha" }] });
    // Por um instante, as Configurações desenham os cartões de todas as abas, e o Abrir tudo e o Fechar tudo tocam em todos
    this.renderRoot.addEventListener("dobrartudo-todas", (e) => {
      this._cfgTodas = !!e.detail.liga;
      this.requestUpdate();
      e.detail.espera = this.updateComplete;
    });
    // Sem o ícone, a linha de baixo, a letra menor
    if (window.semCorte) window.semCorte.observar(this.renderRoot, { botoes: ".seg > button, .btn, .pick, .chip" });
    window.abaNova.ligar(this.renderRoot); // A tela numa aba nova pelo botão do meio do mouse
    window.appsDoSite.ligar(this.renderRoot); // No site, o nome do app no alto abre a lista de apps
    const foldOf = (e) => {
      const head = e.target.closest && e.target.closest(".panel.dobra > .mais-head");
      return head && !e.target.closest("button, a, input, select, textarea, label") ? head : null;
    };
    const fieldOf = (e) => (e.target.closest && e.target.closest(".sheet .field.dobravel > .flabel")) || null;
    this.renderRoot.addEventListener("click", (e) => {
      const head = foldOf(e);
      if (head) this._toggleFold(head);
      const lab = fieldOf(e);
      if (lab) this._toggleField(lab);
    });
    this.renderRoot.addEventListener("keydown", (e) => {
      if (e.key !== "Enter" && e.key !== " ") return;
      const head = foldOf(e);
      const lab = !head && fieldOf(e);
      if (!head && !lab) return;
      e.preventDefault();
      if (head) this._toggleFold(head);
      else this._toggleField(lab);
    });
    // A janela de cadastro sozinha (o Adicionar do CorrerIA): nada de abas nem de links do Home Assistant
    if (this._janela) {
      this._janelaComeca();
      return;
    }
    // the alert of Prazos (Avisar o que vence hoje) opens the app on Sugestões
    const tab = openTab();
    // Listas over the start (Voltar goes to it); the alert of Prazos opens the start itself
    if (tab && !this._inHA()) this._go(tab, tab === "/prazos");
    // ?aba=buscar&comodo=Cozinha (a round of the CorrerIA): the Buscar by room, with only that room open
    this._openRoom = openRoom();
    if (this._openRoom) this._searchGroup = "comodo";
    // 2.86.1 (the owner: "não trouxe filtrado"): the same by the rest of the address (/app/<slug>/buscar/comodo/<name>), which
    // the panel of the Home Assistant passes by message, also to a screen that was already open
    if (!this._inHA()) {
      this._stopHaPath = watchHaPath((p) => {
        // Também as telas da barra lateral (a aba nova do botão do meio do mouse); O /relatorio é uma delas
        const to = haLink(p) || (p === "/agora" ? { path: "", room: "" } : HA_TELAS.test(p) ? { path: p, room: "" } : null);
        if (!to) return;
        // /novo/item (o CorrerIA sem a tela do app): o app normal, com a janela de cadastro aberta
        if (to.novo) return void this._novoPeloCaminho(to.novo);
        if (to.tarefa) return void this._tarefaPeloCaminho(to.tarefa);
        if (to.ir) return void window.abreCaminho.ir(to.ir, this._mapaTelas()); // O Abrir da Conversa do CorrerIA
        if (to.room) {
          this._openRoom = to.room;
          this._searchGroup = "comodo";
        }
        if (to.room ? this._view().name !== "search" || this._path !== to.path : this._path !== to.path) this._go(to.path);
        else this.requestUpdate();
      });
    }
  }

  _checkHeight() {
    // If the panel's container doesn't give us a height, size to the viewport.
    if (this.hasAttribute("vh")) return;
    const h = this.getBoundingClientRect().height;
    if (h > window.innerHeight + 4 || h < 100) this.setAttribute("vh", "");
  }

  _isDark() {
    if (this._theme === "dark") return true;
    if (this._theme === "light") return false;
    if (this.hass && this.hass.themes && typeof this.hass.themes.darkMode === "boolean") return this.hass.themes.darkMode;
    return !!(this._mql && this._mql.matches);
  }

  // ------------------------------------------------------------ prefs

  async _loadPrefs() {
    try {
      const res = await this.hass.callWS({ type: "resolvia/prefs/get" });
      this._prefs = { lists: res.lists || {}, app: res.app || {} };
      this._prefsRemote = true;
    } catch {
      // Integration's websocket not available (e.g. preview): keep it local.
      this._prefs = store.get(LOCAL_PREFS_KEY, { lists: {}, app: {} });
      this._prefsRemote = false;
    }
    this._prefsFim();
  }

  /** A janela de cadastro (o Adicionar do CorrerIA e o /novo/item) abre com as listas e as preferências já lidas. */
  async _novoPronto() {
    await this._prefsPronto;
    // Com o item do InventarIA no endereço, espera os itens chegarem (até 4 s), para ele já vir escolhido
    for (let i = 0; i < 40 && this._janela && this._janela.equip && this._rooms === undefined && this.hass && this.hass.resolvia; i++) await new Promise((r) => setTimeout(r, 100));
    // Um item cadastrado agora lá não está na última leitura: lê de novo, para ele vir escolhido
    const inv = this._rooms;
    if (this._janela && this._janela.equip && inv && (inv.equips_on || inv.bens_on) && !this._equipOf(this._janela.equip)) await Promise.race([this._loadRooms("resolvia/rooms/refresh"), new Promise((r) => setTimeout(r, 4000))]);
    // A tarefa a editar, com os itens da lista dela já lidos (até 4 s)
    for (let i = 0; i < 40 && this._janela && this._janela.editar && this.hass && !(this._list(this._janela.lista) || {}).items; i++) await new Promise((r) => setTimeout(r, 100));
    await this.updateComplete;
  }

  /** /tarefa/<lista>:<uid ou nome> (o id das ferramentas; o Procurar do CorrerIA), como o toque na tarefa. */
  async _tarefaPeloCaminho(id) {
    const [, lista, chave] = /^(todo\.[a-z0-9_]+):([^]+)$/.exec(id) || [];
    const lida = () => this._L.length && (!lista || !this._list(lista) || this._list(lista).items);
    await this._novoPronto();
    for (let i = 0; i < 80 && !lida(); i++) await new Promise((r) => setTimeout(r, 100)); // as listas chegam depois da tela
    const l = lista && this._list(lista);
    const items = (l && l.items) || [];
    const item = items.find((x) => keyOf(x) === chave) || items.find((x) => x.summary === chave);
    if (item) return this._abreTarefa(l, item);
    this._showToast(lida() ? "Esta tarefa não existe mais." : "Não consegui abrir a tarefa. Tente de novo.");
  }

  /** O + desta tela: o Item, na lista da tela (numa lista, ela; fora, a última usada). A Lista (a Nova lista). */
  _novoAbre(tipo) {
    if (tipo === "lista") return this._openNovaLista();
    // A janela da tarefa, pelo uid ou pelo nome; sem ela (já resolvida, apagada), a janela vazia diz o porquê
    if (this._janela && this._janela.editar) {
      const l = this._list(this._janela.lista);
      const it = this._tarefaDaJanela(l, this._janela.editar);
      if (it && has(l.features, F.UPDATE)) this._openEdit(l, it);
      return;
    }
    const v = this._view();
    // A Nova tarefa da ficha de um item do InventarIA vem com o item já escolhido (o Onde, Casa ou Bens, e o cômodo saem dele)
    const eq = this._janela && this._janela.equip;
    const extra = eq && this._equipsOn() && this._equipOf(eq) ? { equips: [eq] } : {};
    // O nome, o dia e a hora que vieram no endereço (o O que fazer do MemorIA); o prazo, só na lista que guarda
    const { nome, data, hora } = this._janela || {};
    const lista = v.name === "list" ? v.id : null;
    const guarda = data ? this._guardaPrazo({ target: this._listaPraNovo(lista) }) : {};
    if (nome) extra.summary = nome;
    if (guarda.dia) Object.assign(extra, { date: data, time: (guarda.hora && hora) || null });
    this._openAdd(lista, extra);
  }

  /** A tarefa aberta da lista pelo uid ou, sem ele, pelo nome (a primeira: as de mesmo nome são uma só aqui). */
  _tarefaDaJanela(l, chave) {
    const abertas = ((l && l.items) || []).filter((i) => i.status !== "completed");
    return abertas.find((i) => i.uid === chave) || abertas.find((i) => i.summary === chave) || null;
  }

  // ------------------------------------------------------------ navigation

  _inHA() {
    return !!this.route;
  }

  get _folhasTipo() {
    return this.hass.resolvia ? "resolvia/folhas/get" : ""; // O como-se-faz.js
  }

  _abreNoHA(path) {
    this._openInHA(path);
  }

  /** Mais › Configurações › Integrações › MemorIA. */
  _renderFolhasPanel() {
    if (!this.hass.resolvia) return nothing;
    return html`<div class="panel" id="memoria-app">
      ${this._secHead("notebook-pen", "MemorIA", "Para ligar uma tarefa às anotações da casa.")}
      ${this._renderFolhasSwitch("Escolha, na tarefa, a folha que explica o passo a passo. Um toque abre a folha na hora de fazer.")}
    </div>`;
  }

  _openInHA(path) {
    this._closeSheet(true);
    if (this.env && this.env.openInHA) return this.env.openInHA(path);
    history.pushState(null, "", path);
    window.dispatchEvent(new CustomEvent("location-changed", { detail: { replace: false } }));
  }

  // ------------------------------------------------------------ feedback

  _haptic(type) {
    if (this.env && this.env.haptic) return this.env.haptic(type);
    window.dispatchEvent(new CustomEvent("haptic", { detail: type }));
  }

  // ------------------------------------------------------------ render

  render() {
    if (!this.hass) return nothing;
    const dark = this._dark;
    const accent = this._accent();
    const view = this._view();
    // Sempre a cor do app, também dentro de uma lista; a da lista fica no ícone do título, na linha do progresso e nas etiquetas (o _renderList)
    const style =
      `--rv-accent:${accent.fill};--rv-accent-ink:${dark ? accent.claro || accent.fill : accent.ink};` +
      `--rv-accent-soft:${hexToRgba(accent.fill, dark ? 0.18 : 0.14)};--rv-accent-ink-light:${accent.ink};`;
    // Uma conta só para as duas barras; Com os dados que não abriram, o Agora não mostra nada para contar
    const atencao = this._janela || this._dadosNaoAbriu() ? 0 : this._agoraAtencao();
    const extras = html`${this._renderSheet()} ${this._renderToast()} ${this._renderCamera()} ${this._renderPhotoView()}
        ${this._canImport()
          ? html`<input id="rv-photos" class="sr" type="file" accept="image/*,application/pdf" ?multiple=${!this._isHaAndroid()} tabindex="-1" aria-hidden="true" @change=${(e) => this._onFiles(e)} @cancel=${() => this._sobraSai()} />
              <input id="rv-scan" class="sr" type="file" accept="image/*" capture="environment" tabindex="-1" aria-hidden="true" @change=${(e) => this._onFiles(e)} @cancel=${() => this._sobraSai()} />`
          : nothing}`;
    // 2.126.0 (o Adicionar do CorrerIA): a página é só a janela, sem a barra de baixo, a lateral, o alto e a tela atrás
    if (this._janela) return html`<div class="root janela" style=${style}>${this._renderJanelaVazia()} ${extras}</div>`;
    let page;
    if (view.name === "list") page = this._renderList(view.id);
    else if (view.name === "lists") page = this._renderLists();
    else if (view.name === "search") page = this._renderSearch();
    else if (view.name === "more") page = this._renderMore();
    else if (view.name === "listas") page = this._renderMoreScreen("Listas", this._listsStatus(), this._renderListsTab());
    // Os Gráficos têm os mesmos números do Relatório: sem os dados, o cartão que diz o que houve
    else if (view.name === "graficos") page = this._dadosNaoAbriu() ? html`<section class="page">${this._renderPageHead("Gráficos", null, "lateral")}${this._dadosCard()}</section>` : this._renderCharts();
    else if (view.name === "relatorio") page = this._renderReport();
    else if (view.name === "consertos") page = this._renderMoreScreen("Consertos", this._consertosStatus(), this._renderConsertos());
    else if (view.name === "sobre") page = this._renderMoreScreen("Sobre", null, aboutPage({ app: "ResolvIA", version: VERSION, novidades: this._novidades }));
    else if (view.name === "config") page = this._renderConfig();
    else page = this._dadosNaoAbriu() ? html`<section class="page">${this._renderPageHead("Agora", null)}</section>` : this._renderSuggest();

    return html`
      <div class="root" style=${style}>
        <div class="app">
          ${!this.env || this.env.topbar
            ? html`<header class="topbar">
                <button class="icon-btn" @click=${this._toggleMenu} aria-label="Menu">${icon("menu")}</button>
                <div class="title">${(this.panel && this.panel.title) || "ResolvIA"}</div>
              </header>`
            : nothing}
          ${this.hass.connected === false || this.hass.ha === false
            ? html`<div class="offline" role="status">${icon("wifi-off")}<span>Sem conexão com o ${window.appsDoSite.casa().ha ? "Home Assistant" : "site"}. Reconectando…</span></div>`
            : this._dadosFaixa()}
          ${this._renderSide(view, atencao)}
          <main @touchstart=${(e) => this._onSwipeStart(e)} @touchend=${(e) => this._onSwipeEnd(e)}>${page}</main>
          ${this._renderNav(view, atencao)}
        </div>
        ${extras}
      </div>
    `;
  }
}

if (!customElements.get("resolvia-panel")) customElements.define("resolvia-panel", ResolviaPanel);

export { ResolviaPanel };
