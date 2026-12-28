import { LitElement, html, nothing } from "../../vendor/lit-all.min.js";
import "../shared/teclas.js"; // O Tab e as setas no computador (o mesmo arquivo em todos os apps)
import "../shared/abrecaminho.js"; // O Abrir do «Como faço para…?» (o mesmo arquivo em todos os apps)
import "../shared/abanova.js"; // a tela numa aba nova pelo botão do meio (o mesmo arquivo em todos os apps)
import "../shared/appsdosite.js"; // a lista de apps no site do CorrerIA (o mesmo arquivo em todos os apps)
import "../shared/dobrartudo.js"; // Abrir tudo e Fechar tudo (o mesmo arquivo em todos os apps)
import "../shared/sempular.js"; // O título do cartão que fecha fica no lugar (o mesmo arquivo no ResolvIA e no EconomIA)
import "../shared/semcorte.js"; // O texto dos botões nunca é cortado (o mesmo arquivo em todos os apps)
import { renderMemoriaGraficos } from "../screens/graficos.js";
import { ICONS } from "../helpers/icons.js";
import { AcessoMixin } from "../shared/acesso.js";
import { MemoriaIaMixin } from "../shared/memoria-ia.js";
import { BuscaMixin } from "../shared/busca.js";
import { GuardaMixin } from "../shared/guarda.js";
import { SalvarMixin } from "./salvar.js";
import { FolhasMixin } from "../screens/folhas.js";
import { ComprasMixin } from "../screens/compras.js";
import { CardapioMixin } from "../screens/cardapio.js";
import { GravarMixin } from "../screens/gravar.js";
import { OutroAppMixin } from "../screens/outro-app.js";
import { FotosMixin } from "../components/fotos.js";
import { RECEITA_DA_INTERNET, ReceitaMixin } from "../screens/receita.js"; // O link de uma receita vira folha
import { WifiMixin } from "../screens/wifi.js";
import { DadosAvisoMixin } from "../shared/dados-aviso.js";
import { paintFieldVals } from "../shared/campovalor.js";
import { ensureFonts } from "./fonts.js";
import { ChatMixin } from "../screens/chat-panel.js";
import { ouvirOrdens } from "./janela.js";
import { hexToRgba, local, ymd, enterKey } from "../helpers/util.js";
import { detectDark } from "../api/api.js";
import { THEME_KEY, icon, LADO_CURTO } from "./keys.js";
import { FoldsMixin } from "../components/folds.js";
import { FitText } from "../components/fit-text.js";
import { BlocksCore } from "./blocks.js";
import { NotebookPaper } from "../screens/notebook-paper.js";
import { NavigationMixin } from "./navigation.js";
import { ReportScreen } from "../screens/report.js";
import { DataScreen } from "../screens/data.js";
import { EditBlock } from "../screens/edit-block.js";
import { EditPage } from "../screens/edit-page.js";
import { AddScreen } from "../screens/add.js";
import { CameraMixin } from "../components/camera.js";
import { ShellMixin } from "../components/shell.js";
import { OtherAppsMixin } from "./other-apps.js";
import { InkMixin } from "../components/ink.js";
import { ShelfScreen } from "../screens/shelf.js";
import { SelectionMixin } from "../screens/selection.js";
import { SettingsScreen } from "../screens/settings.js";
import { SettingsAi } from "../screens/settings-ai.js";
import { appStyles } from "../styles/index.js";
export { foldKeyOf } from "../shared/folds.js";
export { temHA } from "../shared/basics.js";

// A caixa de escolher um horário fora de um campo (os Períodos do dia) abre com o relógio; a de dentro de um campo já vem com o ícone dele (sem
// isso, o selectsheet.js punha o de uma lista)
if (window.__selectSheet)
  window.__selectSheet.icon = (sel) =>
    sel.matches(".time-select") ? `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICONS.clock}</svg>` : null;

/** The icon of each screen (the family: every title with its icon). */
/* As janelas de adicionar e de editar (.sheet.larga, até 1280 px a partir de 1000 px); as confirmações, os menus, o link e a Conversa ficam como
   estão. A da folha (pagemenu: o horário, o Fica no Agora, o bloco e as opções) também */
export const JANELAS_LARGAS = new Set(["new", "block", "category", "bulk", "pagemenu", "compras", "cardapio", "cardapiodia", "fazer", "outro", "wifi"]);
/** The icon of each window, by its title. */
export const sheetIc = (title = "") =>
  /^Novo|^Nova/.test(title) ? "plus" : /^Folha/.test(title) ? "notebook-text" : /^Alterar/.test(title) ? "pencil" : /^Ajustes/.test(title) ? "sliders-horizontal" :
  { "Adicionar link": "link", [RECEITA_DA_INTERNET]: "chef-hat", Categoria: "tag", "Colar mensagem": "clipboard-paste", Falar: "mic", "Lendo…": "scan-text", "Organizando…": "sparkles", "Transcrevendo…": "mic", "Revisar folha": "list-checks", "Versões anteriores": "archive-restore", Backups: "archive" }[title] || "notebook";
const ladoLido = () => {
  try {
    return localStorage.getItem(LADO_CURTO) === "1";
  } catch {
    return false;
  }
};
export const fieldKeyOf = (field) => {
  const l = field && field.querySelector(":scope > .flabel");
  // Um título que muda com a escolha (Cômodo/Cômodos, Equipamento/Equipamentos) guarda pelo data-chave
  if (l && field.dataset && field.dataset.chave) return field.dataset.chave;
  return l ? l.textContent.trim().replace(/\s*\(.*\)$/, "") : "";
};

/** O horário digitado: só os números, com os dois pontos antes dos minutos (0710 → 07:10, 7h10 → 7:10). */
export const typedTime = (v) => {
  const d = String(v || "").replace(/\D/g, "").slice(0, 4);
  return d.length > 2 ? `${d.slice(0, d.length - 2)}:${d.slice(-2)}` : d;
};
// From this width (the app's, without the sidebar of the Home Assistant), two sheets side by side
const WIDE_MIN = 1100;
// With the sidebar (1000 px or more, out of Tela cheia), the open notebook needs this much, so each page keeps its width
const SPREAD_SIDE_MIN = 1200;
// From this width (out of Tela cheia), the sidebar in place of the bar at the bottom (the @media of .side in styles.js)
const SIDE_MIN = 1000;

class MemoriaApp extends FoldsMixin(FitText(BlocksCore(NotebookPaper(NavigationMixin(ReportScreen(DataScreen(EditBlock(EditPage(AddScreen(CameraMixin(ShellMixin(OtherAppsMixin(InkMixin(ShelfScreen(SelectionMixin(SettingsScreen(SettingsAi(ReceitaMixin(GravarMixin(OutroAppMixin(WifiMixin(FotosMixin(CardapioMixin(ComprasMixin(FolhasMixin(SalvarMixin(DadosAvisoMixin(GuardaMixin(BuscaMixin(MemoriaIaMixin(AcessoMixin(ChatMixin(LitElement), "MemorIA")))))))))))))))))))))))))))))))) {
  static properties = {
    _ladoCurto: { state: true }, // A barra lateral recolhida
    janela: { attribute: false }, // {tipo} no modo janela (o main.js lê o ?novo=<tipo>&janela=1), ou null
    _busca: { state: true }, // A busca rápida ({chave: texto})
    _sair: { state: true }, // «Salvar as mudanças?»
    api: { attribute: false },
    env: { attribute: false },
    _data: { state: true },
    _ready: { state: true },
    _bootError: { state: true },
    _online: { state: true },
    _haFora: { state: true },
    _path: { state: true },
    _sel: { state: true },
    _sheet: { state: true },
    _form: { state: true },
    _falta: { state: true }, // O campo obrigatório que o Salvar recusou vazio (a borda vermelha)
    _toast: { state: true },
    _query: { state: true },
    _sideQ: { state: true }, // O Procurar dos blocos da barra lateral
    _theme: { state: true },
    _cam: { state: true },
    _senhaVista: { state: true }, // A folha com a senha do Wi-Fi à mostra
    _foto: { state: true }, // A foto da folha aberta em tela cheia
    _pad: { state: true },
    _wide: { state: true },
    _spreadWide: { state: true },
    _sideWide: { state: true },
    _full: { state: true },
    _turn: { state: true },
    _peek: { state: true },
    _choice: { state: true },
    _now: { state: true },
    _dark: { state: true },
    _editing: { state: true },
    _correria: { state: true },
    _compras: { state: true }, // O EconomIA aceita os itens de uma folha
    _vencendo: { state: true }, // O que vence nos consumíveis do InventarIA (o Cardápio da semana)
    _notebook: { state: true }, // O Gemini Notebook (pelo CorrerIA): conectado e o status de cada bloco
  };

  static styles = appStyles;

  constructor() {
    super();
    this._busca = {};
    this.api = null;
    this.env = null;
    this._data = null;
    this._correria = { ultimo: null }; // Integrações › CorrerIA: the last use ({cliente, em})
    this._ready = false;
    this._bootError = null;
    this._online = true;
    this._haFora = false; // o app sem o Home Assistant: os blocos seguem salvos aqui; a IA, o Falar e as pessoas esperam
    this._path = (history.state && history.state.rvPath) || "";
    this._sheet = null;
    this._form = null;
    this._toast = null;
    this._query = "";
    this._theme = local.get(THEME_KEY, "auto");
    this._cam = null;
    this._pad = null;
    this._turn = null;
    this._peek = null;
    this._choice = null;
    this._now = Date.now();
    this._dark = false;
    this._editing = null; // the sheet being written (the editor shows the real text, links included)
    this._user = { name: "" }; // {name, person}: person, the person of the house using this screen ("": none)
    this._people = []; // De quem é: the people of the house (names, from Home Assistant)
    this._pessoas = []; // As pessoas e os pets da CronologIA com a cor de cada um ([{nome, pet, cor}])
    this._archOpen = false; // Blocos › Arquivados, folded until tapped
    this._ai = { ready: false, images: false, entities: [] };
    this._aiAt = 0;
    this._voice = null; // Falar: the speech-to-text of Home Assistant
    this._backups = null; // {available, folder, backups}
    this._version = "";
    this._slotKey = null;
    this._lastTyped = 0;
    this._cache = { data: null, pages: new Map(), schedule: [] };
    this._onPopState = this._onPopState.bind(this);
    this._onVisible = this._onVisible.bind(this);
    this._onResize = () => (this._fitTitles(), this._fitCapas(), this._fitPad(), this._measureSplit());
    // A letra do app chega depois do primeiro desenho: os nomes medidos com a do aparelho, de novo
    this._onLetras = () => {
      for (const el of this.renderRoot.querySelectorAll("[data-fit]")) delete el.dataset.fit;
      this._fitTitles();
      this._fitCapas();
    };
    // O cursor andou na folha (o aviso chega no documento num navegador e no próprio campo em outro)
    this._onCursor = () => {
      const t = this.renderRoot && this.renderRoot.activeElement;
      if (t && t.matches("textarea.ink.live")) this._codigos(t);
    };
    this._mql = window.matchMedia ? window.matchMedia("(prefers-color-scheme: dark)") : null;
    // A wide screen (a computer): two sheets side by side, like an open notebook
    this._wideMq = window.matchMedia ? window.matchMedia(`(min-width: ${WIDE_MIN}px)`) : null;
    this._wide = !!(this._wideMq && this._wideMq.matches);
    this._spreadMq = window.matchMedia ? window.matchMedia(`(min-width: ${SPREAD_SIDE_MIN}px)`) : null;
    // The width of the sidebar (the same of the CSS of .side): the Mais leaves out what is in it
    this._sideMq = window.matchMedia ? window.matchMedia(`(min-width: ${SIDE_MIN}px)`) : null;
    this._onWide = () => {
      this._wide = !!(this._wideMq && this._wideMq.matches);
      this._spreadWide = !!(this._spreadMq && this._spreadMq.matches);
      this._sideWide = !!(this._sideMq && this._sideMq.matches);
    };
    this._onWide();
    // Tela cheia: Esc leaves it (a window open over it closes first); leaving the fullscreen of the browser too Tela cheia: Esc leaves it; the
    // arrows ← → go through the sheets
    this._onFullKey = (e) => {
      if (!this._full || this._sheet || e.altKey || e.ctrlKey || e.metaKey) return;
      if (e.key === "Escape") return this._setFull(false);
      if ((e.key !== "ArrowRight" && e.key !== "ArrowLeft") || !this._fullOn()) return;
      const t = e.composedPath()[0];
      if (t && /^(INPUT|SELECT)$/.test(t.tagName || "")) return;
      e.preventDefault();
      this._flip(e.key === "ArrowRight" ? 1 : -1);
    };
    /* A tecla «/» leva ao Procurar da tela, como no ResolvIA; sem ele, ao das Folhas. Não vale com uma janela aberta, na Tela cheia nem enquanto se
       escreve. */
    this._onBarra = (e) => {
      if (e.key !== "/" || e.ctrlKey || e.metaKey || e.altKey || e.defaultPrevented || this._sheet || this._fullOn()) return;
      const t = (e.composedPath && e.composedPath()[0]) || e.target;
      if (t && t.closest && t.closest("input, textarea, select, [contenteditable]")) return;
      e.preventDefault();
      if (this._focaBusca()) return;
      this._querBusca = true;
      this._goTab("/buscar");
    };
    this._onFsChange = () => {
      const d = this._fsDoc;
      if (d && d.fullscreenElement) this._fsOn = true;
      else if (this._fsOn) {
        this._fsOn = false;
        this._full = false;
        this._fullAgora();
      }
    };
    this._onScheme = () => this._syncDark();
  }

  // ------------------------------------------------------------ lifecycle

  connectedCallback() {
    super.connectedCallback();
    this._ladoCurto = ladoLido();
    this.toggleAttribute("lado-curto", this._ladoCurto);
    ensureFonts();
    window.addEventListener("popstate", this._onPopState);
    document.addEventListener("visibilitychange", this._onVisible);
    document.addEventListener("selectionchange", this._onCursor);
    window.addEventListener("resize", this._onResize);
    if (document.fonts && document.fonts.addEventListener) document.fonts.addEventListener("loadingdone", this._onLetras);
    if (this._mql && this._mql.addEventListener) this._mql.addEventListener("change", this._onScheme);
    if (this._wideMq && this._wideMq.addEventListener) this._wideMq.addEventListener("change", this._onWide);
    if (this._spreadMq && this._spreadMq.addEventListener) this._spreadMq.addEventListener("change", this._onWide);
    if (this._sideMq && this._sideMq.addEventListener) this._sideMq.addEventListener("change", this._onWide);
    window.addEventListener("keydown", this._onFullKey);
    window.addEventListener("keydown", this._onBarra);
    this._tickTimer = setInterval(() => this._tick(), 20000);
    // Sistema follows Home Assistant's light/dark mode while the app is open (and the system, and in the
    // preview the viewer's choice on the page)
    this._themeTimer = setInterval(() => this._theme === "auto" && this._syncDark(), 1500);
    if (window.MutationObserver) {
      this._hostTheme = new MutationObserver(() => this._syncDark());
      this._hostTheme.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
    }
    this._syncDark();
    if (this.api && !this._started) this._start();
  }

  disconnectedCallback() {
    super.disconnectedCallback();
    if (this._stopTeclas) this._stopTeclas();
    window.removeEventListener("popstate", this._onPopState);
    document.removeEventListener("visibilitychange", this._onVisible);
    document.removeEventListener("selectionchange", this._onCursor);
    window.removeEventListener("resize", this._onResize);
    if (document.fonts && document.fonts.removeEventListener) document.fonts.removeEventListener("loadingdone", this._onLetras);
    if (this._mql && this._mql.removeEventListener) this._mql.removeEventListener("change", this._onScheme);
    if (this._wideMq && this._wideMq.removeEventListener) this._wideMq.removeEventListener("change", this._onWide);
    if (this._spreadMq && this._spreadMq.removeEventListener) this._spreadMq.removeEventListener("change", this._onWide);
    if (this._sideMq && this._sideMq.removeEventListener) this._sideMq.removeEventListener("change", this._onWide);
    window.removeEventListener("keydown", this._onFullKey);
    window.removeEventListener("keydown", this._onBarra);
    if (this._fsDoc) this._fsDoc.removeEventListener("fullscreenchange", this._onFsChange);
    clearInterval(this._tickTimer);
    clearInterval(this._themeTimer);
    clearInterval(this._kbTimer);
    if (this._hostTheme) this._hostTheme.disconnect();
    if (this._toastTira) this._toastTira();
    clearTimeout(this._turnTimer);
    clearTimeout(this._peopleRetry);
    this._stopStream();
    this._stopVoice();
    this._chatStop();
    for (const id of [...this._saving.keys()]) this._flushSave(id);
  }

  willUpdate(changed) {
    if (changed.has("api") && this.api && !this._started && this.isConnected) this._start();
    if (this._data && this._cache.data !== this._data) this._reindex();
    // A janela fechou com o Salvar dela ainda esperando a conexão: ele não vai depois
    if (["block", "category"].includes(changed.get("_sheet")) && !this._parentSheet && this.api.largaSalvar) this.api.largaSalvar();
  }

  firstUpdated() {
    if (this._stopTeclas) this._stopTeclas();
    this._stopTeclas = window.tecladoComputador({ raiz: () => this.renderRoot, realce: false, janelas: ".sheet, .sair-caixa, .foto-tela", adicionar: ".add-top, .tab.fab" }); // O Tab e as setas no computador
    // o Abrir tudo e o Fechar tudo; Nas janelas também, numa linha logo depois do título
    window.dobrarTudo.observar(this.renderRoot, { janelas: [{ janela: ".sheet", cabeca: ".sheet-head", cabecas: ".field > .flabel[aria-expanded]" }] });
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
    // No modo janela, a página em volta é o CorrerIA (não o painel do Home Assistant): só as ordens dele
    if (this.janela) {
      this.toggleAttribute("janela", true);
      ouvirOrdens(() => this._janelaFechar());
    } else this._olharHaPath();
    const foldOf = (e) => {
      const head = e.target.closest && e.target.closest(".panel.dobra > .mais-head");
      return head && !e.target.closest("button, a, input, select, textarea, label") ? head : null;
    };
    const fieldOf = (e) => (e.target.closest && e.target.closest(".sheet .field.dobravel > .flabel")) || null;
    this.renderRoot.addEventListener("click", (e) => {
      const head = foldOf(e);
      if (head) return this._toggleFold(head);
      const lab = fieldOf(e);
      if (lab) {
        e.preventDefault(); // inside a <label>, the tap would go to its field
        this._toggleField(lab);
      }
    });
    this.renderRoot.addEventListener("keydown", (e) => {
      if (!enterKey(e) && e.key !== " ") return;
      const head = foldOf(e) || fieldOf(e);
      if (!head) return;
      e.preventDefault();
      if (head.classList.contains("flabel")) this._toggleField(head);
      else this._toggleFold(head);
    });
  }

  updated(changed) {
    this.toggleAttribute("dark", this._dark);
    // No modo janela, a janela fechou sem salvar (o X, o Cancelar, o Descartar, a ordem fechar)
    const j = this._janelaEst;
    if (j && j.aberta && !j.fim && !j.trocando && !this._sheet && !this._cam) this._janelaFim({ novo: "fechou", tipo: j.tipo });
    this._repLoad(); // A parte do relatório, na tela do relatório
    this._histLoad(); // O histórico, na tela dos Gráficos
    this._novidadesLoad(); // As novidades da versão, no Sobre
    this._buscaConfig();
    if (this._querBusca && this._view().name === "search") this._querBusca = !this._focaBusca(); // A tecla «/», de outra tela
    this._cfgPares(); // As Configurações em linhas de dois no computador (busca.js)
    // o que se procurou, marcado depois de a tela parar de mudar (busca.js). O de Folhas já vem marcado nas linhas dela e segue só na folha que ela
    // achou (antes, em todas as telas e nos botões do Filtros)
    this._realcarDepois(this._pad && this._pad.page === this._achada ? this._query : "");
    this._folhasVigia();
    this._overSync();
    this.toggleAttribute("full", this._fullOn());
    for (const t of this.renderRoot.querySelectorAll("textarea.ink.live")) this._syncMirror(t), this._codigos(t);
    this._fitPad();
    this._measureSplit();
    this._markTabs();
    this._applyFolds();
    this._applyFieldFolds();
    requestAnimationFrame(() => paintFieldVals(this.renderRoot));
    this._chatAfterRender();
    if (changed.has("_dark")) {
      // the page around the app too (behind the keyboard and the edges of the phone)
      document.documentElement.style.colorScheme = this._dark ? "dark" : "light";
      document.body.style.background = this._dark ? "var(--ha-bg-dark, #111111)" : "var(--ha-bg-light, #fafafa)";
    }
    if (this._turn && changed.has("_turn")) {
      const el = this.renderRoot.querySelector(".turn .face.front .ink");
      if (el) el.scrollTop = this._turn.snap.scroll || 0;
    }
    // A aba Buscar abre sem o foco no campo, para o teclado não subir sozinho
    this._fitTitles();
    this._fitCapas();
    if (this._scrollChip) {
      this._scrollChip = false;
      const chip = this.renderRoot.querySelector(".tchip.on, .tchip.peek");
      if (chip && chip.scrollIntoView) chip.scrollIntoView({ inline: "center", block: "nearest", behavior: "instant" });
    }
  }

  _onVisible() {
    if (document.visibilityState === "visible") {
      this._syncDark();
      this._tick();
    } else {
      for (const [id, s] of this._saving) if (s.timer) this._flushSave(id);
    }
  }

  _syncDark() {
    let dark;
    if (this._theme === "dark") dark = true;
    else if (this._theme === "light") dark = false;
    else dark = detectDark();
    if (dark !== this._dark) this._dark = dark;
  }

  // ------------------------------------------------------------ data

  async _start() {
    this._started = true;
    this.api.onStatus((up) => {
      this._online = up;
      if (!up) this._semServidor();
    });
    if (this.api.onHa) this.api.onHa((up) => this._onHa(up));
    if (this.api.onDados) this.api.onDados((d) => this._dadosMudou(d));
    this.api.onReconnect(() => this._boot(true));
    await this._boot(false);
    this.api.subscribe((ev) => this._onEvent(ev)).catch(() => {});
  }

  /** O app perdeu o Home Assistant (a faixa do alto diz) ou voltou a ter: o que foi lido sem ele, de novo. */
  _onHa(up) {
    this._haFora = !up;
    if (!up || !this._ready) return;
    this._voltou();
    this._loadPeople();
    if (!this._aiOn()) return;
    this._refreshAi();
    this._loadVoice(true);
  }

  /** A conexão voltou: o relatório e o histórico dos Gráficos que não tinham carregado, sozinhos. */
  _voltou() {
    if (this._repErro) this._repDeNovo();
    if (this._histFalhou) {
      this._histAqui = false;
      this.requestUpdate();
    }
  }

  /** A faixa do alto sem conexão ("": com tudo). Sem o MemorIA, o que se escreve fica no aparelho (salvar.js). */
  _semConexao() {
    if (!this._online) return "Sem conexão. O que você escrever fica guardado neste aparelho.";
    return this._haFora ? `Sem conexão com o ${window.appsDoSite.casa().ha ? "Home Assistant" : "site"}. Reconectando…` : "";
  }

  async _boot(again) {
    try {
      const res = await this.api.bootstrap();
      this._version = res.version || "";
      this._atalho = res.atalho || null;
      this._user = res.user || { name: "" };
      this._people = Array.isArray(res.people) ? res.people : [];
      this._pessoas = Array.isArray(res.pessoas) ? res.pessoas : [];
      // Home Assistant still starting: the people (and who uses this screen) a little later
      if (!this._people.length && !this._peopleRetry) this._peopleRetry = setTimeout(() => this._loadPeople(), 5000);
      this._ai = res.ai || { ready: false, images: false, entities: [] };
      this._aiAt = Date.now();
      this._correria = res.correria || { ultimo: null };
      this._rooms = res.rooms || null; // Os cômodos e os equipamentos do InventarIA
      this._notebook = res.notebook || null;
      this._compras = res.compras === true; // O EconomIA aceita os itens daqui
      this._gravar = res.gravar || null; // O Gravar conversa, as gravações e os apps que recebem o que fazer
      this._recebe(res.data); // com o que falta salvar daqui por cima
      this._escritas = { dia: ymd(new Date()), ids: Array.isArray(res.escritas) ? res.escritas : [] };
      this._ready = true;
      this._bootError = null;
      if (!this._guardadasForam && !this.janela) {
        this._guardadasForam = true;
        this._mandaGuardadas();
      }
      if (this._aiOn() && !this._voiceAsked) {
        this._voiceAsked = true;
        this._loadVoice();
      }
      if (!this._pad || !this._block(this._pad.block)) this._enterView();
      if (this.janela) this._janelaAbrir();
      else if (this._novoDepois) {
        const t = this._novoDepois;
        this._novoDepois = null;
        this._abrirNovo(t);
      } else if (this._folhaDepois) this._daFolha(this._folhaDepois);
      else if (this._blocoDepois) this._doBloco(this._blocoDepois);
      if (again) {
        for (const [id, s] of this._saving) if (s.dirty) this._flushSave(id);
        this._voltou();
      }
      this._tick();
    } catch (err) {
      if (!this._ready) this._bootError = err.code === "disconnected" ? ["wifi-off", `Sem conexão com o ${window.appsDoSite.casa().ha ? "Home Assistant" : "site"}. Reconectando…`] : ["circle-alert", "Não consegui abrir o MemorIA. Tentando de novo…"];
      // sem conexão, a volta dela tenta de novo; outro motivo, daqui a pouco (nada é salvo sem ler os dados de novo)
      if (!again || err.code !== "disconnected") setTimeout(() => this._boot(again), 3000);
    }
  }

  /**
   * O histórico dos Gráficos (data/historico.js: as folhas escritas por dia e pessoa, os blocos usados no Agora e desde quando cada item aberto está
   * aberto), pedido cada vez que a tela abre; até chegar, as contas usam as datas das folhas, e o que está na tela fica à vista (Trocar o filtro não
   * pisca).
   */
  _histLoad() {
    const aqui = this._view().name === "graficos";
    const entrou = aqui && !this._histAqui;
    this._histAqui = aqui;
    if (!entrou || !this.api.historico) return;
    this.api
      .historico()
      .then((h) => {
        this._hist = h;
        this._histFalhou = false;
        this.requestUpdate();
      })
      .catch(() => {
        this._histFalhou = true; // A volta da conexão pede de novo (o _voltou)
      });
  }

  // ------------------------------------------------------------ render

  render() {
    if (!this._ready) {
      return html`<div class="root"><div class="app"><main><div class="boot-msg">${this._bootError ? html`${icon(this._bootError[0])}<span>${this._bootError[1]}</span>` : html`<span class="spin">${icon("loader-circle")}</span><span>Abrindo o caderno…</span>`}</div></main></div></div>`;
    }
    const view = this._view();
    // O bloco aberto não troca mais a cor da tela
    const accent = this._accent();
    const dark = this._dark;
    // --mm-cor-app: a cor do app, também onde uma linha pinta o --rv-accent com a cor do bloco (a caixinha do Selecionar)
    const app = this._accent();
    const style =
      `--rv-accent:${accent.fill};--rv-accent-ink:${dark ? accent.claro || accent.fill : accent.ink};` +
      `--rv-accent-soft:${hexToRgba(accent.fill, dark ? 0.18 : 0.14)};--rv-accent-ink-light:${accent.ink};--mm-cor-app:${app.fill};`;
    // No modo janela, só a janela de cadastro (e o que abre dela: a câmera, a pergunta, o aviso), na página toda
    if (this.janela) {
      return html`<div class="root" style=${style}>
        ${this._renderSheet()} ${this._renderToast()} ${this._renderCamera()} ${this._renderFoto()}
        <input id="mm-photos" class="sr" type="file" accept="image/*,application/pdf" ?multiple=${!this._isHaAndroid()} tabindex="-1" aria-hidden="true" @change=${(e) => this._onFiles(e)} @cancel=${() => this._sobraSai()} />
        <input id="mm-scan" class="sr" type="file" accept="image/*" capture="environment" tabindex="-1" aria-hidden="true" @change=${(e) => this._onFiles(e)} @cancel=${() => this._sobraSai()} />
      </div>`;
    }
    let page;
    if (view.name === "block") page = this._renderBlock(view.id);
    else if (view.name === "shelf") page = this._renderShelf();
    else if (view.name === "search") page = this._renderSearch();
    else if (view.name === "more") page = this._renderMore();
    else if (view.name === "config") page = this._renderConfig();
    else if (view.name === "categorias") page = this._renderCategories();
    else if (view.name === "graficos") page = renderMemoriaGraficos(this, icon);
    else if (view.name === "relatorio") page = this._renderReport();
    else if (view.name === "sobre") page = this._renderAbout();
    else page = this._dadosNaoAbriu() ? html`<section class="page">${this._renderHead("Agora", null)}</section>` : this._renderNow();
    return html`
      <div class="root" style=${style}>
        <div class="app">
          ${!this.env || this.env.topbar
            ? html`<header class="topbar"><div class="title">Memor<b>IA</b></div></header>`
            : nothing}
          ${this._renderFaixaGravar()}
          ${this._semConexao() ? html`<div class="offline" role="status">${icon("wifi-off")}<span>${this._semConexao()}</span></div>` : this._dadosFaixa()}
          ${this._renderSide(view)}
          <main @touchstart=${(e) => this._onSwipeStart(e)} @touchend=${(e) => this._onSwipeEnd(e)}>${page}</main>
          ${/* O Sair da tela cheia à vista, no alto à direita (o da barra de baixo continua, e o Esc) */ ""}
          ${this._fullOn() ? html`<button class="mic-top full-sair" @click=${() => this._setFull(false)} aria-label="Sair da tela cheia" title="Sair da tela cheia (Esc)">${icon("minimize")}<span class="top-lbl">Sair da tela cheia</span></button>` : nothing}
          ${this._editing != null ? this._renderWriteBar() : this._renderNav(view)}
        </div>
        ${this._renderSheet()} ${this._renderToast()} ${this._renderCamera()} ${this._renderFoto()}
        <input id="mm-photos" class="sr" type="file" accept="image/*,application/pdf" ?multiple=${!this._isHaAndroid()} tabindex="-1" aria-hidden="true" @change=${(e) => this._onFiles(e)} @cancel=${() => this._sobraSai()} />
        <input id="mm-scan" class="sr" type="file" accept="image/*" capture="environment" tabindex="-1" aria-hidden="true" @change=${(e) => this._onFiles(e)} @cancel=${() => this._sobraSai()} />
        <input id="mm-import" class="sr" type="file" multiple accept=".zip,.json,.txt,.md,application/zip,application/x-zip-compressed,application/json,text/plain,text/markdown" tabindex="-1" aria-hidden="true" @change=${(e) => this._onImportFile(e)} />
      </div>
    `;
  }
}

if (!customElements.get("memoria-app")) customElements.define("memoria-app", MemoriaApp);

export { MemoriaApp };
