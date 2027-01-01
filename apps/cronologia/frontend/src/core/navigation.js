// As telas, as abas, o Voltar do celular e as janelas que abrem e fecham. Mixed into <cronologia-app>.
import { swipeStart, slideIn } from "../shared/swipe.js";
import { MENU, CONFIG_TABS, viewOf, pathOf, canonPath, underMore } from "./routes.js";
import { otherExits } from "../screens/now/other-number.js";
import { READ_KINDS } from "../screens/calendar/read-items.js";
import { startOfDay } from "../helpers/util.js";
import { NavigationBase } from "../shared/navigation.js";

export const NavigationMixin = (Base) => class extends NavigationBase(Base) {
  /** A janela do CorrerIA não põe entradas no histórico (o X e o Cancelar voltam). */
  _noInputs() {
    return !!this._dialog;
  }

  // ------------------------------------------------------------ navigation (same as the other apps)

  /** The screen of the path (routes.js): Agora, Calendário, Recompensas, or Mais (the menu, its screens and Configurações). */
  _view() {
    return viewOf(this._path);
  }

  /** As telas do Mais e as abas das Configurações pelo nome, para o open-path.js. */
  _screenMap() {
    return {
      telas: [...MENU.map(([, path, name]) => [path, name]), ["/mais/avisos", "Férias"], ["/mais/avisos", "Dias fora"]],
      abas: CONFIG_TABS,
      config: "/config",
      abre: async (screen, tab) => {
        if (this._full && !this._embed) this._setFull(false);
        await this._go(tab ? pathOf({ name: "more", tab: tab, config: true }) : screen);
        await this.updateComplete;
      },
      raiz: () => this.renderRoot,
      fora: ".side, .tabbar, .sheet, .scrim, [role=tab], [role=tablist]",
      cor: "var(--rv-accent)",
    };
  }

  async _go(path, replace = false) {
    path = canonPath(path);
    // Feito em parte: back to Tudo on another screen
    this._part = 1;
    if (this._sheet) this._closeSheet();
    // The window of the CorrerIA has no screens (nor entries in the history)
    if (this._dialog) return void (this._path = path);
    this._searchLeft(); // A busca é da tela de onde se saiu
    otherExits(this); // O número do Outro que acabou de ser escrito grava
    if (this._popping) await this._popping;
    // only waits when the selection has its entry (a promise always waited would make _go never synchronous)
    if (history.state && history.state.rvSel) await this._leaveSel();
    else this._csel = null;
    const st = history.state || {};
    const depth = (st.rvDepth || 0) + (replace ? 0 : 1);
    const state = { rvDepth: depth, rvPath: path };
    // a screen of Mais opened from the menu: "‹ Mais" (and a swipe to the right) go Back to it;
    // switching the tabs of Configurações keeps that
    const cur = this._view();
    if (underMore(viewOf(path)) && (replace ? st.rvUp : cur.name === "more" && cur.tab === "menu")) state.rvUp = true;
    if (replace) history.replaceState(state, "");
    else history.pushState(state, "");
    this._path = path;
    if (path === "/calendario") this._scrollWeek = true;
    if (path === "/graficos") {
      this._loadReportChart("graf");
      this._loadFlights();
    }
    if (path === "/relatorio") this._loadReportChart("rel");
    const main = this.renderRoot && this.renderRoot.querySelector("main");
    if (main) main.scrollTo({ top: 0, behavior: "instant" });
  }

  /** "‹ Mais" on a screen of Mais: Back to the menu when it came from there, or else the menu in its place. */
  async _goMenu() {
    if (this._sheet) await this._closeSheet();
    if (history.state && history.state.rvSel) await this._leaveSel();
    else this._csel = null;
    if (history.state && history.state.rvUp) await this._popEntry("rvUp");
    else await this._go("/mais", true);
    const main = this.renderRoot && this.renderRoot.querySelector("main");
    if (main) main.scrollTo({ top: 0, behavior: "instant" });
  }

  // Arrastar para o lado: Agora ⇄ Calendário ⇄ Recompensas ⇄ Mais (a grade do mês segue trocando o mês);
  // numa tela de Mais (Calendários… Configurações), para a direita volta ao menu
  _onSwipeStart(e) {
    // Tela cheia: no going to the other tabs by swiping (the bar is hidden)
    this._sw = this._sheet || this._cam || this._fullOn() ? null : swipeStart(e, ".month");
  }

  _tabOrder() {
    return [["now", ""], ["calendar", "/calendario"], this._fourthTab(), ["more", "/mais"]];
  }

  _swipeOut(view) {
    return underMore(view) ? (d) => this._goMenu().then(() => slideIn(this, "more", d)) : null;
  }

  async _goTab(path) {
    const v = this._view();
    if (path === "/mais" && (v.name === "more" || underMore(v))) {
      if (underMore(v)) return this._goMenu();
      const main = this.renderRoot.querySelector("main");
      if (main) main.scrollTo({ top: 0 });
      return;
    }
    // leaving a screen opened from the menu of Mais: first Back to the menu, so Back from the new tab goes where Mais did
    if (path !== "" && this._sheet) await this._closeSheet();
    if (path !== "" && history.state && history.state.rvSel) await this._leaveSel();
    else if (path !== "") this._csel = null;
    if (path !== "" && history.state && history.state.rvUp) await this._popEntry("rvUp");
    const view = this._view().name;
    if (path === "") {
      if (view === "now") {
        const main = this.renderRoot.querySelector("main");
        if (main) main.scrollTo({ top: 0 });
        return;
      }
      const depth = (history.state && history.state.rvDepth) || 0;
      if (depth > 0) history.go(-depth);
      else this._go("", true);
      return;
    }
    if (path === "/calendario" && view === "calendar") {
      this._cursor = startOfDay(new Date());
      this._scrollWeek = true;
      return;
    }
    this._go(path, view !== "now");
  }

  _onPopState() {
    // The window of the CorrerIA puts no entries: a Back is the CorrerIA's (it sends {novo: "fechar"})
    if (this._dialog) return;
    this._leftover = false; // A entrada que sobrou da câmera saiu (o Voltar na escolha da foto)
    // o PADROES.md: a gravação e o menu do clipe (ou as perguntas prontas) da Conversa têm a entrada deles (_overSync); o Voltar que a tira só para
    // a gravação ou fecha o menu, e a janela continua aberta
    if (this._overPop) {
      this._overPop = false;
      this._popDone();
      return;
    }
    if (this._importPop() || this._stepLeft() || this._subLeft() || this._overClosed()) return;
    // O Voltar numa janela com mudança
    if (this._sheet && (this._guardaPula || !(history.state && history.state.rvSheet)) && !this._cam && this._storesPop()) {
      this._popDone();
      return;
    }
    if (this._cam && !(history.state && history.state.rvCam)) this._closeCamera(true);
    // the Voltar of the phone leaves the Tela cheia (a window open over it closes first)
    if (this._full && !this._embed && !this._sheet && !(history.state && history.state.rvFull)) this._setFull(false, true);
    // Mais › Rotinas › Selecionar: the Voltar of the phone ends it (a window open over it closes first)
    if (this._csel && !this._sheet && !(history.state && history.state.rvSel)) this._csel = null;
    if (this._sheet && !(history.state && history.state.rvSheet)) {
      this._sheetStops();
      this._sheet = null;
      this._form = null;
    }
    const raw = (history.state && history.state.rvPath) || "";
    const path = canonPath(raw);
    if (path !== raw) history.replaceState({ ...history.state, rvPath: path }, "");
    if (path !== this._path) this._path = path;
    this._popDone();
  }

  /** O que para quando a janela fecha, pelo X ou pelo Voltar do celular. */
  _sheetStops() {
    this._anxSt = null; // Os anexos são lidos de novo na próxima vez que a janela abrir
    this._tagFor(); // O Ler agora aberto
    this._releaseImages();
    this._stopVoice();
    this._chatStop();
  }

  /** here (o _ofThisWindow de quem pediu): a resposta que demorou não fecha a janela que a pessoa abriu depois. */
  _closeSheet(here = null) {
    if (!this._sheet || (here && !here())) return Promise.resolve();
    this._sheetStops();
    if (this._dialog) return this._dialogClose();
    const st = history.state || {};
    const sub = !!(this._parentSheet && st.rvSub);
    const n = 1 + (sub ? 1 : 0) + (st.rvStep || (this._leftover && !sub) ? 1 : 0) + (st.rvOver ? 1 : 0);
    this._leftover = false;
    this._parentSheet = null;
    this._step = false;
    this._sheet = null;
    this._form = null;
    return this._popEntry("rvSheet", n); // the entry of the microphone or the clip too
  }

  /**
   * As fotos e a câmera do Novo › Evento abrem dali; o Trazer eventos só abre por cima dele com a foto escolhida (desistiu: fica o evento, sem a
   * tela do meio).
   */
  _importFromHere(swap = false) {
    if (this._brings()) return this._openImport("pick", { tipo: this._importKind() }, true, swap);
    return this._openImport("pick");
  }

  /** A janela aberta recebe o que a IA lê: a de um Novo ou a das vacinas. */
  _brings() {
    return this._sheet === "vacinas" || (this._sheet === "form" && !!this._form && this._form.mode === "add");
  }

  /** O tipo do Novo aberto (tarefa, remédio, conta, rotina, manutenção), ou null no evento: a IA lê um item dele. */
  _importKind() {
    const f = this._form;
    if (this._sheet === "vacinas") return "caderneta";
    return this._sheet === "form" && f && f.mode === "add" && READ_KINDS[f.kind] ? f.kind : null;
  }

  /**
   * O item que a IA leu preenche o Novo de baixo (só o que veio; o resto fica como estava). fica: a entrada desta janela fica para a que abrir em
   * seguida; não abrindo nenhuma, sai (_leftoverGoes).
   */
  _backToParent(ch = {}, stays = false) {
    const parent = this._parentSheet;
    if (!parent) return;
    const over = !this._dialog && !!(history.state && history.state.rvOver);
    this._importToken = 0;
    this._releaseImages();
    this._stopVoice();
    this._parentSheet = null;
    this._sheet = parent.sheet;
    this._form = { ...parent.form, ...ch };
    this._stores = parent.guarda;
    this._missing = null;
    if (this._dialog) return this.requestUpdate();
    if (stays) {
      this._leftover = true;
      return history.replaceState({ ...(history.state || {}), rvSub: false }, "");
    }
    if (over) this._overPop = true;
    history.go(over ? -2 : -1);
  }

  /** O Voltar com a janela do ResolvIA pronta devolve a entrada dela e pede o fechar a ela (que pode perguntar). */
  _storesPop() {
    const q = this._rvq;
    if (this._sheet === "rvtodo" && q && q.pronto && !q.fim && !this._guardaPula) {
      this._guardaPula = true;
      history.forward();
      this._rvClose();
      setTimeout(() => {
        if (this._guardaPula) {
          this._guardaPula = false;
          this.requestUpdate();
        }
      }, 800);
      return true;
    }
    return super._storesPop();
  }

  _subStops() {
    this._releaseImages();
    super._subStops();
  }

  /** A janela do ResolvIA pergunta por ela. */
  _asksItself() {
    return this._sheet === "rvtodo";
  }

  /** O X, o Cancelar, o toque fora e o Esc: numa janela aberta de dentro de outra, volta para ela; senão, o de sempre. */
  _requestClose(why = {}) {
    if (this._sheet === "rvtodo") return this._rvClose(why); // A janela do ResolvIA fecha por ela
    return this._closesSub() || super._requestClose();
  }

  /**
   * The fourth tab (bottom bar and sidebar): Recompensas, or, with Usar recompensas off (Mais › Configurações ›
   * Recompensas), Rotinas, which then leaves the menu of Mais: [name, path, label, icon].
   */
  _fourthTab() {
    return this._scoreOn() ? ["rewards", "/recompensas", "Recompensas", "trophy"] : ["routines", "/rotinas", "Rotinas", "repeat"];
  }

  /** The screen to show: Recompensas off (an old address, a notification) shows Rotinas, which takes its place. */
  _shownView() {
    const v = this._view();
    return v.name === "rewards" && !this._scoreOn() ? { name: "routines" } : v;
  }
};
