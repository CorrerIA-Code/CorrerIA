// As telas, as abas, o Voltar do celular e as janelas que abrem e fecham. Mixed into <resolvia-panel>.
import { swipeStart, swipeEnd, slideIn } from "../shared/swipe.js";
import { chatFresh } from "../shared/chat.js";
import { IN_MORE } from "./keys.js";
import { NavigationBase } from "../shared/navigation.js";
import { fold, hasAll } from "../shared/search.js";

export const NavigationMixin = (Base) => class extends NavigationBase(Base) {
  /** No ResolvIA quem tira uma entrada não espera o Voltar chegar. */
  _popEntry(flag) {
    if (history.state && history.state[flag]) history.back();
  }

  _view() {
    const p = (this._path || "").replace(/\/+$/, "");
    let m;
    if ((m = p.match(/^\/lista\/(todo\.[^/]+)$/))) return { name: "list", id: decodeURIComponent(m[1]) };
    // the start is Sugestões, with what is due; the lists have their tab. The addresses of Prazos and Sugestões up to 2.47 (an alert of Prazos opens
    // /prazos) open the start, and updated puts it in their place
    if (p === "/minhas-listas") return { name: "lists" };
    if (p === "/prazos" || p === "/sugestoes") return { name: "home", old: "" };
    if (p === "/buscar") return { name: "search" };
    // Mais is a menu (/mais): Listas (/listas), Gráficos (/graficos), Configurações (/config/<aba>) and Sobre (/sobre); Repetições is in Opções
    if (p === "/mais") return { name: "more" };
    if (p === "/listas") return { name: "listas" };
    if (p === "/graficos") return { name: "graficos" };
    if (p === "/relatorio") return { name: "relatorio" };
    if (p === "/consertos") return { name: "consertos" };
    if (p === "/sobre") return { name: "sobre" };
    if ((m = p.match(/^\/config(?:\/(integracoes|dados|aparencia|opcoes))?$/))) return { name: "config", tab: m[1] || "integracoes" };
    // the addresses of the tabs of Mais up to 2.36 and of Repetições in 2.37: the same screen, and updated puts the new address in their place
    if (p === "/repeticoes") return { name: "config", tab: "opcoes", old: "/config/opcoes" };
    if ((m = p.match(/^\/mais\/(repeticoes|integracoes|ia|dados|aparencia|opcoes)$/))) {
      const tab = m[1] === "ia" ? "integracoes" : m[1] === "repeticoes" ? "opcoes" : m[1];
      return { name: "config", tab, old: this._configPath(tab) };
    }
    return { name: "home" };
  }

  _go(path, replace = false, extra = null) {
    if (this._sheet) this._closeSheet(true);
    this._searchLeft(); // A busca é da tela de onde se saiu
    // leaving a screen while selecting: the new screen takes the place of the entry of the selection
    if (history.state && history.state.rvSel && !this._sheet) {
      this._sel = null;
      this._bsel = null;
      replace = true;
    }
    const depth = ((history.state && history.state.rvDepth) || 0) + (replace ? 0 : 1);
    const state = { ...(extra || {}), rvDepth: depth };
    if (this._inHA()) {
      const url = `/${(this.panel && this.panel.url_path) || "resolvia"}${path}`;
      if (replace) history.replaceState(state, "", url);
      else history.pushState(state, "", url);
      window.dispatchEvent(new CustomEvent("location-changed", { detail: { replace } }));
    } else {
      state.rvPath = path;
      if (replace) history.replaceState(state, "");
      else history.pushState(state, "");
      this._path = path;
    }
    const main = this.renderRoot && this.renderRoot.querySelector("main");
    if (main) main.scrollTo({ top: 0, behavior: "instant" });
  }

  // Arrastar para o lado: Sugestões ⇄ Buscar ⇄ Listas ⇄ Mais (a ordem da barra de baixo); dentro de uma lista, para a direita volta,
  // e numa tela do Mais (Listas, Gráficos, Configurações), para a direita volta ao menu
  _onSwipeStart(e) {
    this._sw = this._sheet || this._cam ? null : swipeStart(e);
  }

  _onSwipeEnd(e) {
    const d = swipeEnd(e, this._sw);
    this._sw = null;
    if (!d || this._sheet) return;
    const order = [
      ["home", ""],
      ["search", "/buscar"],
      ["lists", "/minhas-listas"],
      ["more", "/mais"],
    ];
    const name = this._view().name;
    if (name === "list") {
      if (d > 0) return;
      this._haptic("light");
      this._back();
      slideIn(this, "lists", d);
      return;
    }
    if (IN_MORE.includes(name)) {
      if (d > 0) return;
      this._haptic("light");
      this._toMenu();
      slideIn(this, "more", d);
      return;
    }
    const i = order.findIndex(([n]) => n === name);
    const j = i + d;
    if (i < 0 || j < 0 || j >= order.length) return;
    this._haptic("light");
    this._goTab(order[j][1]);
    slideIn(this, order[j][0], d);
  }

  _goTab(path) {
    const view = this._view().name;
    if (IN_MORE.includes(view)) {
      if (path === "/mais") return this._toMenu();
      if (this._fromMenu()) {
        // the menu under this screen goes too: as if the tab were tapped on the menu
        if (path === "") return history.go(-2);
        this._afterPop = path;
        return history.back();
      }
    }
    if (path === "") {
      if (view === "home") {
        const main = this.renderRoot.querySelector("main");
        if (main) main.scrollTo({ top: 0 });
        return;
      }
      // Sugestões, the start: all the way back (Listas › a list › Buscar: three steps), not just one; the first
      // entry becomes the start if it was another screen (an address opened straight)
      const depth = (history.state && history.state.rvDepth) || 0;
      if (depth > 0) {
        this._afterPop = "";
        history.go(-depth);
      } else this._go("", true);
      return;
    }
    // Switching between tabs replaces the entry so Back always returns home.
    this._go(path, view !== "home" && view !== "list");
  }

  /** Quem procura por «item» acha também os cartões que dizem «tarefa». */
  _searchCards(root, k) {
    let someOne = super._searchCards(root, k);
    const asked = fold(this._search && this._search[k]).replace(/\bite(?:m|ns)\b/g, "tarefa");
    for (const c of root.querySelectorAll(".panel[data-busca-fora]")) {
      if (!hasAll(c.textContent, asked)) continue;
      c.removeAttribute("data-busca-fora");
      someOne = true;
    }
    return someOne;
  }

  /** A busca nas Configurações esconde os cartões que não casam (e diz quando nenhum casou). */
  _searchConfig() {
    const root = this.renderRoot && this.renderRoot.querySelector(".config-page .config-tudo");
    const nothingVal = this.renderRoot && this.renderRoot.querySelector("#config-nada");
    // sem nada escrito não há a caixa dos resultados: a frase do que não achou sai junto
    const someOne = !root || this._searchCards(root, "config");
    if (nothingVal) nothingVal.hidden = someOne || !this._searching("config");
  }

  _onPopState() {
    if (this._photoPop()) return; // A foto grande tem a entrada dela: o Voltar fecha só ela
    this._leftover = false; // A entrada que sobrou da câmera saiu (o Voltar na escolha da foto)
    // o PADROES.md: a gravação e o menu do clipe (ou as perguntas prontas) da Conversa têm a entrada deles (_overSync); o Voltar que a tira só para
    // a gravação ou fecha o menu, e a janela continua aberta
    if (this._overPop) {
      this._overPop = false;
      return;
    }
    // Saiu a entrada do passo do Ler com IA (o Colar mensagem, as fotos): volta para as opções
    if (this._step && !(history.state && history.state.rvStep)) {
      this._step = false;
      if (this._sheet === "import" && history.state && history.state.rvSheet && !this._cam) {
        this._stopVoice();
        this._importToken = 0;
        this._setForm({ step: "pick", error: null, note: null });
        return;
      }
    }
    if (this._sheet && history.state && history.state.rvSheet && !history.state.rvOver && !this._cam && this._overWant()) {
      const speechVoice = !!this._rec;
      if (speechVoice) this._stopVoice();
      if (this._chatRec) this._chatMicCancel();
      chatFresh();
      if (speechVoice && this._form && this._form.step === "voice") this._setForm({ rec: "off" });
      this.requestUpdate();
      return;
    }
    // A janela aberta de dentro de outra (_openSubSheet) volta para ela
    if (this._parentSheet && !(history.state && history.state.rvSub) && !this._cam) {
      const parent = this._parentSheet;
      this._parentSheet = null;
      if (this._sheet && history.state && history.state.rvSheet) {
        this._stopVoice();
        this._sheet = parent.sheet;
        this._form = parent.form;
        this._stores = parent.guarda;
        this._leaving = false;
        return;
      }
    }
    // O Voltar numa janela com mudança
    if (this._sheet && (this._guardaPula || !(history.state && history.state.rvSheet)) && !this._cam && this._storesPop()) return;
    if (this._selPopAfter && !(history.state && history.state.rvSheet)) {
      this._selPopAfter = false;
      if (this._sheet) {
        this._sheet = null;
        this._form = null;
      }
      if (history.state && history.state.rvSel) {
        this._selPop = true;
        history.back();
        return;
      }
    }
    // the entry of the selection went out (Back, or the X): the selection ends, on the same screen
    if (!(history.state && history.state.rvSel) && (this._sel || this._bsel || this._selPop) && !this._sheet) {
      this._sel = null;
      this._bsel = null;
      this._selPop = false;
      return;
    }
    if (this._cam && !(history.state && history.state.rvCam)) this._closeCamera(true);
    if (this._sheet && !(history.state && history.state.rvSheet)) {
      this._stopVoice();
      this._chatStop();
      this._sheet = null;
      this._form = null;
    }
    if (!this._inHA()) this._path = (history.state && history.state.rvPath) || "";
    // a tab of the bar tapped on a screen of Mais: once back on the menu, the tab in its place
    const to = this._afterPop;
    this._afterPop = null;
    if (to != null) this._go(to, true);
  }

  _closeSheet(silent = false) {
    if (!this._sheet) return;
    this._stopVoice();
    this._chatStop();
    const sub = !!this._parentSheet && !!(history.state && history.state.rvSub);
    const step = !!(history.state && history.state.rvStep);
    const leftover = this._leftover && !step && !sub;
    this._leftover = false;
    this._parentSheet = null;
    this._step = false;
    this._sheet = null;
    this._form = null;
    if (history.state && history.state.rvSheet) {
      if (silent) history.replaceState({ ...history.state, rvSheet: false, rvSub: false, rvStep: false, rvOver: false }, "");
      else history.go(-((sub ? 2 : 1) + (step || leftover ? 1 : 0) + (history.state.rvOver ? 1 : 0))); // the entry of the microphone or of the clip goes too
    }
  }

  /** As fotos e a câmera da Nova tarefa: o Ler com IA abre por cima dele (o Voltar volta); fora dele, o de sempre. */
  _importFromHere(swap = false) {
    const f = this._form;
    if (this._sheet === "item" && f && f.mode === "add") return this._openImport(f.target, "pick", true, swap);
    return this._openImport(null, "pick");
  }

  /** O X, o Cancelar, o toque fora e o Esc: numa janela aberta de dentro de outra, volta para ela; senão, o de sempre. */
  _requestClose() {
    if (this._sheet === "crono") return this._chronoClose(); // A janela da CronologIA fecha por ela
    if (this._parentSheet && history.state && history.state.rvSub && !this._hasChanged()) {
      const parent = this._parentSheet;
      const over = !!history.state.rvOver;
      this._stopVoice();
      this._chatStop();
      this._parentSheet = null;
      this._sheet = parent.sheet;
      this._form = parent.form;
      this._stores = parent.guarda;
      if (over) this._overPop = true; // o popstate do go(-2) não fecha mais nada
      history.go(over ? -2 : -1);
      return;
    }
    return super._requestClose();
  }

  _goAiSettings() {
    this._closeSheet(true);
    this._go("/config");
    this.updateComplete.then(() => {
      const el = this.renderRoot.querySelector("#leitura-ia");
      if (el) el.scrollIntoView({ block: "start", behavior: "smooth" });
    });
  }

  _toggleMenu() {
    this.dispatchEvent(new CustomEvent("hass-toggle-menu", { bubbles: true, composed: true }));
  }

  // ---------- Mais: a menu; Listas, Gráficos and Configurações are screens of their own (Repetição is in Opções)

  /** The tabs of Mais › Configurações, like the CronologIA: [key, label, icon, how the menu says it]. */
  _configTabs() {
    return [
      ...(this.hass.resolvia ? [["integracoes", "Integrações", "blocks", "integrações"]] : []),
      ...(this._data() ? [["dados", "Dados", "archive", "dados e backup"]] : []),
      ["aparencia", "Aparência", "palette", "aparência"],
      ["opcoes", "Opções", "toggle-right", "opções"],
    ];
  }

  /** As telas do Mais e as abas das Configurações pelo nome, para o open-path.js. */
  _screenMap() {
    return {
      telas: this._moreRows().map(([path, , name]) => [path, name]),
      abas: this._configTabs(),
      config: "/config",
      abre: async (screen, tab) => {
        this._go(tab ? this._configPath(tab) : screen);
        await this.updateComplete;
      },
      raiz: () => this.renderRoot,
      fora: ".side, .tabbar, .sheet, .scrim, [role=tab], [role=tablist]",
      cor: "var(--rv-accent)",
    };
  }

  /** The rows of the menu Mais, in order: Listas, Gráficos, Configurações and, last, Sobre. */
  _moreRows() {
    const words = this._configTabs().map((t) => t[3]);
    const cfg = `${words.slice(0, -1).join(", ")} e ${words[words.length - 1]}.`;
    return [
      ["/listas", "list-checks", "Listas", "Nome, cor, ícone e quais aparecem."],
      ["/graficos", "chart-column", "Gráficos", this._chartsLine()],
      ["/relatorio", "clipboard-list", "Relatório", "O que falta fazer, para imprimir ou salvar em PDF."],
      ...(this._repairsOn() ? [["/consertos", "wrench", "Consertos", "Quem consertou, quanto cobrou e até quando vai a garantia."]] : []),
      ["/config", "settings-2", "Configurações", cfg[0].toUpperCase() + cfg.slice(1)],
      ["/sobre", "info", "Sobre", "CorrerIA Code, os módulos e o GitHub."],
    ];
  }

  /** A screen of Mais opened from its menu (Back returns to the menu). */
  _fromMenu() {
    return IN_MORE.includes(this._view().name) && !!(history.state && history.state.rvUp);
  }
};
