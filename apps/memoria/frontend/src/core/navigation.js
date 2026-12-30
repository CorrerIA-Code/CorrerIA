// As telas, as abas, o Voltar do celular e as janelas que abrem e fecham. Mixed into <memoria-app>.
import { rejectedField } from "../shared/phone-keyboard.js";
import { swipeStart, swipeEnd, slideIn } from "../shared/swipe.js";
import { chatFresh } from "../shared/chat.js";
import { IN_MORE } from "./keys.js";
import { NavigationBase } from "../shared/navigation.js";

// As linhas do Mais que são também uma linha da barra lateral (_renderSide); com ela à vista, ficam só lá
const IN_SIDEBAR = ["/graficos", "/relatorio"];

export const NavigationMixin = (Base) => class extends NavigationBase(Base) {
  // ------------------------------------------------------------ navigation

  _view() {
    const p = (this._path || "").replace(/\/+$/, "");
    let m;
    if ((m = p.match(/^\/bloco\/([a-z0-9]+)$/i))) return { name: "block", id: m[1] };
    if (p === "/blocos") return { name: "shelf" };
    if (p === "/buscar") return { name: "search" };
    // Mais is a menu (/mais): Categorias (/categorias), Relatório (/relatorio; A screen of the app), Configurações (/config/<aba>) and, last, Sobre
    // (/sobre)
    if (p === "/mais") return { name: "more" };
    if (p === "/graficos") return { name: "graficos" };
    if (p === "/relatorio") return { name: "relatorio" };
    if (p === "/categorias") return { name: "categorias" };
    if (p === "/sobre") return { name: "sobre" };
    if ((m = p.match(/^\/config(?:\/(integracoes|dados|aparencia|opcoes))?$/))) return { name: "config", tab: m[1] || "integracoes" };
    return { name: "now" };
  }

  /** As telas do Mais e as abas das Configurações pelo nome, para o open-path.js. */
  _screenMap() {
    return {
      telas: [...(this._catsOn() ? [["/categorias", "Categorias"]] : []), ["/graficos", "Gráficos"], ["/relatorio", "Relatório"], ["/config", "Configurações"], ["/sobre", "Sobre"]],
      abas: this._configTabs(),
      config: "/config",
      abre: async (screen, tab) => {
        if (this._fullOn()) await this._setFull(false);
        await this._go(tab ? this._configPath(tab) : screen);
        await this.updateComplete;
      },
      raiz: () => this.renderRoot,
      fora: ".side, .tabbar, .sheet, .scrim, [role=tab], [role=tablist]",
      cor: "var(--rv-accent)",
    };
  }

  async _go(path, replace = false, extra = null) {
    if (this._sheet) this._closeSheet();
    this._searchLeft(); // A busca é da tela de onde se saiu
    // Let the sheet's history entry go first, so Back never lands on a stale screen.
    if (this._popping) await this._popping;
    // Saindo do Agora espiando outro horário, a entrada do espiar vira a da tela nova (não sobra no caminho da volta)
    const overPeek = !replace && !!(history.state && history.state.rvPeek && !history.state.rvSheet);
    const depth = ((history.state && history.state.rvDepth) || 0) + (replace || overPeek ? 0 : 1);
    const state = { ...(extra || {}), rvDepth: depth, rvPath: path };
    if (replace || overPeek) history.replaceState(state, "");
    else history.pushState(state, "");
    this._path = path;
    this._enterView();
    const main = this.renderRoot && this.renderRoot.querySelector("main");
    if (main) main.scrollTo({ top: 0, behavior: "instant" });
  }

  // Arrastar para o lado: Agora ⇄ Blocos ⇄ Buscar ⇄ Mais, like the other apps; inside a block, to the right
  // goes back, and on a screen of Mais, to the right goes back to the menu. The notebook keeps its own swipe
  // (it turns the page), and so do the rows that scroll sideways.
  _onSwipeStart(e) {
    this._sw = this._sheet || this._cam || this._turn ? null : swipeStart(e, ".pad");
  }

  _onSwipeEnd(e) {
    const d = swipeEnd(e, this._sw);
    this._sw = null;
    if (!d || this._sheet || this._cam) return;
    const order = [
      ["now", ""],
      ["shelf", "/blocos"],
      ["search", "/buscar"],
      ["more", "/mais"],
    ];
    const name = this._view().name;
    if (name === "block") {
      if (d > 0) return;
      this._haptic("light");
      this._back();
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

  /** O cursor no Procurar da tela, se ela tem um. */
  _focusSearch() {
    const c = [...this.renderRoot.querySelectorAll("main input[type=search]")].find((i) => i.offsetWidth);
    if (c) {
      c.focus();
      c.select();
    }
    return !!c;
  }

  _goTab(path) {
    const view = this._view().name;
    if (IN_MORE.includes(view)) {
      if (path === "/mais") return this._toMenu();
      if (path !== "" && this._fromMenu()) {
        // the menu under this screen goes too: as if the tab were tapped on the menu
        this._afterPop = path;
        history.back();
        return;
      }
    }
    if (path === "") {
      if (view === "now") {
        if (this._peek) this._backToNow();
        const main = this.renderRoot.querySelector("main");
        if (main) main.scrollTo({ top: 0 });
        return;
      }
      // Agora is the first screen: go all the way back to it.
      const depth = (history.state && history.state.rvDepth) || 0;
      if (depth > 0) history.go(-depth);
      else this._go("", true);
      return;
    }
    if (path === "/blocos" && view === "block") {
      this._go(path, true);
      return;
    }
    // Switching between tabs replaces the entry so Back always returns to Agora.
    this._go(path, view !== "now");
  }

  _onPopState() {
    if (this._otherPop()) return; // A janela de outro app fecha por ela
    this._leftover = false; // A entrada que sobrou da câmera saiu (o Voltar na escolha da foto)
    if (this._foto && !(history.state && history.state.rvFoto)) return this._closesPhoto(true); // o Voltar fecha só a foto
    // o PADROES.md: a gravação e o menu do clipe (ou as perguntas prontas) da Conversa têm a entrada deles (_overSync); o Voltar que a tira só para
    // a gravação ou fecha o menu, e a janela continua aberta
    if (this._overPop) {
      this._overPop = false;
      for (const done of [...(this._popWaiters || [])]) done();
      return;
    }
    // Saiu a entrada do passo da Nova folha (o Colar mensagem, o Falar, as fotos): volta para as opções
    if (this._step && !(history.state && history.state.rvStep)) {
      this._step = false;
      if (this._sheet === "new" && history.state && history.state.rvSheet && !this._cam) {
        if (this._leaving) return this._leaveDiscard(); // o Voltar com a pergunta aberta fecha sem salvar, como nas outras janelas
        this._stopVoice();
        this._importToken = 0;
        this._setForm({ step: "pick", error: null, note: null, rec: "off" });
        for (const done of [...(this._popWaiters || [])]) done();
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
      for (const done of [...(this._popWaiters || [])]) done();
      return;
    }
    // O Voltar numa janela com mudança
    if (this._sheet && !this._parentSheet && (this._guardaPula || !(history.state && history.state.rvSheet)) && !this._cam && this._storesPop()) {
      for (const done of [...(this._popWaiters || [])]) done();
      return;
    }
    if (this._cam && !(history.state && history.state.rvCam)) this._closeCamera(true);
    // a window opened from another one (a confirmation): Back returns to that one
    if (this._parentSheet && !(history.state && history.state.rvSub)) {
      const parent = this._parentSheet;
      this._parentSheet = null;
      if (this._sheet && history.state && history.state.rvSheet) {
        this._sheet = parent.sheet;
        this._form = parent.form;
      }
    }
    if (this._sheet && !(history.state && history.state.rvSheet)) {
      this._stopVoice();
      this._chatStop();
      this._sheet = null;
      this._form = null;
    }
    // Agora: espiando outro horário, o Voltar volta para a folha de agora
    if (this._peek && !(history.state && history.state.rvPeek) && !this._sheet) this._peekOff();
    // Blocos › Selecionar: Back leaves it
    if (this._sel && !(history.state && history.state.rvSel) && !this._sheet) this._sel = null;
    const path = (history.state && history.state.rvPath) || "";
    if (path !== this._path) {
      this._path = path;
      const v = this._view();
      // An old history entry can point to a block deleted since then.
      if (v.name === "block" && this._data && !this._block(v.id)) this._go("/blocos", true);
      else this._enterView();
      if (v.name === "search") this._sheetsInPlace();
    }
    for (const done of [...(this._popWaiters || [])]) done();
    // a tab of the bar tapped on a screen of Mais: once back on the menu, the tab in its place
    const to = this._afterPop;
    this._afterPop = null;
    if (to != null) this._go(to, true);
  }

  _closeSheet() {
    if (!this._sheet) return Promise.resolve();
    this._releaseImages();
    this._stopVoice();
    if (this._sheet === "chat") this._chatStop();
    const sub = !!this._parentSheet;
    const step = !!(history.state && history.state.rvStep);
    this._parentSheet = null;
    this._step = false;
    this._sheet = null;
    this._form = null;
    const leftover = this._leftover && !step;
    this._leftover = false;
    return this._popEntry("rvSheet", (sub ? 2 : 1) + (step || leftover ? 1 : 0) + (history.state && history.state.rvOver ? 1 : 0)); // the entry of the microphone or the clip too
  }

  /** A window opened from another one (a confirmation): Back, the X and Cancelar return to that one. */
  _openSubSheet(sheet, form) {
    if (!this._sheet) return this._openSheet(sheet, form);
    this._parentSheet = { sheet: this._sheet, form: this._form };
    this._sheet = sheet;
    this._form = form;
    try {
      history.pushState({ ...(history.state || {}), rvSheet: true, rvSub: true }, "");
    } catch {
      /* ignore */
    }
  }

  /** The X, Cancelar, a tap outside and Esc: back to the window under this one, or closed. */
  _sheetBack() {
    if (this._parentSheet && history.state && history.state.rvSub) history.back();
    else this._requestClose(); // Com mudança, a pergunta
  }

  /** As janelas com Salvar e o que salva cada uma (o StoreMixin pergunta antes de fechar sem salvar). */
  _storeSave(sheet) {
    return { block: "_saveBlockSheet", category: "_saveCategorySheet", bulk: "_applyBulk", pagemenu: "_savePageMenu", new: "_saveNew", wifi: "_saveWifiCfg" }[sheet] || null;
  }

  /** Na Nova folha, a mudança é o texto (o colado, o que a IA leu, o escrito); o bloco e as fotos, não. */
  _hasChanged() {
    return this._sheet === "new" ? !!this._stores && !!this._newText().trim() : super._hasChanged();
  }

  /** O texto da Nova folha no passo em que ela está: o já lido pela IA e corrigido ou, sem ele, o colado. */
  _newText() {
    const { result, text } = this._form || {};
    return result || text || "";
  }

  /** O Salvar da pergunta, ao fechar a Nova folha: a folha, no bloco escolhido. */
  _saveNew() {
    this._importToken = 0; // a leitura que ainda vinha não vale mais
    return this._createFromText(this._newText());
  }

  _openConfirm(form) {
    return this._openSubSheet("confirm", form);
  }

  _setForm(changes) {
    if (this._missing && this._missing in changes) this._missing = ""; // escreveu: sai o vermelho
    this._form = { ...this._form, ...changes };
  }

  /**
   * O Salvar recusou o campo vazio (o data-obrigatorio dele); a borda vermelha (aria-invalid, até a pessoa escrever) e, no computador, o foco nele;
   * no celular, nunca o foco: só a rolagem até ele, quando está fora da tela.
   */
  async _refuse(field) {
    this._missing = field;
    await this.updateComplete;
    rejectedField(this.renderRoot && this.renderRoot.querySelector(`.sheet [data-obrigatorio="${field}"]`));
  }

  _openAiSettings() {
    this._closeSheet();
    this._go("/config", this._view().name !== "now").then(() =>
      this.updateComplete.then(() => {
        const el = this.renderRoot.querySelector("#leitura-ia");
        if (el) el.scrollIntoView({ block: "start", behavior: "smooth" });
      }),
    );
  }

  // ---------- Mais

  /** The tabs of Mais › Configurações, like the other apps: [key, label, icon, how the menu says it]. */
  _configTabs() {
    return [
      ["integracoes", "Integrações", "blocks", "integrações"],
      ["dados", "Dados", "archive", "dados e backup"],
      ["aparencia", "Aparência", "palette", "aparência"],
      ["opcoes", "Opções", "toggle-right", "opções"],
    ];
  }

  /** The sidebar is on screen: the computer (1000 px or more), out of Tela cheia (the same as the CSS of .side). */
  _sideOn() {
    return !!this._sideWide && !this._fullOn();
  }

  /**
   * The rows of the menu Mais, in order: Categorias, Relatório, Configurações and, last, Sobre. With the sidebar on screen, without the ones that
   * are a line of it (IN_SIDEBAR: the Relatório); on the phone, all of them.
   */
  _moreRows() {
    const words = this._configTabs().map((t) => t[3]);
    const cfg = `${words.slice(0, -1).join(", ")} e ${words[words.length - 1]}.`;
    const side = this._sideOn();
    return [
      // without Usar categorias, no Categorias: a linha diz o que é a tela, não os nomes
      ...(this._catsOn() ? [["/categorias", "tag", "Categorias", "Para agrupar os blocos, cada uma com a sua cor."]] : []),
      // Os gráficos que trazem o bom ou o ruim
      ["/graficos", "chart-column", "Gráficos", "Blocos parados, hábito de escrita e listas por marcar."],
      ["/relatorio", "clipboard-list", "Relatório", "Os blocos e as folhas, para imprimir ou salvar em PDF."],
      ["/config", "settings-2", "Configurações", cfg[0].toUpperCase() + cfg.slice(1)],
      ["/sobre", "info", "Sobre", "CorrerIA Code, os módulos e o GitHub."],
    ].filter(([path]) => !(side && IN_SIDEBAR.includes(path)));
  }

  /** A screen of Mais opened from its menu (Back returns to the menu). */
  _fromMenu() {
    return IN_MORE.includes(this._view().name) && !!(history.state && history.state.rvUp);
  }
};
