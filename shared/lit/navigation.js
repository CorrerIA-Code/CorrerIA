// O Voltar dos três apps em Lit: as entradas do histórico das janelas, dos passos e do que abre por cima delas (o microfone, o
// menu do clipe), e o arrastar para o lado entre as abas. Cada app põe no core/navigation.js dele as telas, as abas e o que o Voltar faz em cada uma.
import { parentHass } from "./connection.js";
import { chatFresh, chatOpen } from "./chat.js";
import { slideIn, swipeEnd } from "./swipe.js";

import { APP } from "../core/app.js";
export const NavigationBase = (Base) =>
  class extends Base {
    /** A janela aberta por outro app não põe entradas no histórico (o CronologIA dentro do CorrerIA). */
    _noInputs() {
      return false;
    }

    /**
     * What opens over a window (the
     * microphone, the menu of the clip, the ready questions of the Conversa) takes an entry of the history when it opens, in
     * the tap: an entry put after a Back (with no tap) is skipped by Chrome, and the next Back would leave the app.
     */
    _overWant() {
      return !!(this._sheet && (this._rec || this._chatRec || (this._sheet === "chat" && chatOpen())));
    }

    _overSync() {
      if (this._noInputs() || !this._sheet || this._cam) return;
      const has = !!(history.state && history.state.rvOver);
      const want = this._overWant();
      if (want && !has) {
        try {
          history.pushState({ ...(history.state || {}), rvOver: true }, "");
        } catch {
          /* ignore */
        }
      } else if (!want && has && !this._overPop) {
        this._overPop = true;
        history.back();
      }
    }

    /**
     * No Ler com IA, o Colar mensagem e as fotos ganham uma entrada no histórico (rvStep); o Voltar e a seta voltam para as opções. Aberto do Novo
     * item, não: ali o Voltar volta para ele.
     */
    _stepEnter(swap = false) {
      if (this._noInputs() || this._sheet !== APP.janelaIa || this._parentSheet || (history.state && history.state.rvStep)) return;
      // Depois da câmera, a entrada dela vira a do passo (troca), sem voltar e pôr outra: uma entrada posta logo depois de um Voltar, sem um toque
      // novo, o Chrome pula, e o Voltar fechava a janela
      const st = { ...(history.state || {}), rvStep: true, rvOver: false, rvCam: false };
      try {
        if (swap || this._leftover) history.replaceState(st, "");
        else history.pushState(st, "");
        this._step = true;
      } catch {
        /* ignore */
      }
      this._leftover = false;
    }

    /** Desistiu da escolha da foto depois da câmera (o Escolher foto dela): a entrada que sobrou da câmera sai. */
    _leftoverGoes() {
      if (!this._leftover) return;
      this._leftover = false;
      if (history.state && history.state.rvSheet && !history.state.rvStep && !history.state.rvSub) history.back();
    }

    _popEntry(flag, n = 1) {
      if (!(history.state && history.state[flag])) return Promise.resolve();
      const p = new Promise((resolve) => {
        const done = () => {
          clearTimeout(timer);
          this._popWaiters = (this._popWaiters || []).filter((f) => f !== done);
          if (this._popping === p) this._popping = null;
          resolve();
        };
        const timer = setTimeout(done, 600);
        this._popWaiters = [...(this._popWaiters || []), done];
      });
      this._popping = p;
      history.go(-n);
      return p;
    }

    async _openSheet(sheet, form = null) {
      const wasOpen = !!this._sheet;
      if (!wasOpen && this._popping) await this._popping;
      this._sheet = sheet;
      this._form = form;
      this._missing = "";
      this._storeOpened(); // O que era, para perguntar antes de fechar sem salvar
      // No computador, o foco vai para a janela (o Tab seguinte é o primeiro campo dela), não fica na tela de trás
      if (!wasOpen && matchMedia("(hover: hover) and (pointer: fine)").matches)
        this.updateComplete.then(() => {
          const sh = this.renderRoot && this.renderRoot.querySelector(".sheet");
          if (sh && !sh.contains(this.renderRoot.activeElement)) sh.focus({ preventScroll: true });
        });
      if (!wasOpen && !this._noInputs()) {
        try {
          history.pushState({ ...(history.state || {}), rvSheet: true }, "");
        } catch {
          /* ignore */
        }
      }
    }

    /** O Colar mensagem, as fotos e o Digitalizar do Novo › Evento abrem por cima dele. */
    _openSubSheet(sheet, form, swap = false) {
      if (!this._sheet) return this._openSheet(sheet, form);
      this._parentSheet = { sheet: this._sheet, form: this._form, guarda: this._stores };
      this._sheet = sheet;
      this._form = form;
      this._missing = "";
      this._storeOpened();
      // troca: a entrada da câmera (que já saiu da tela) vira a desta janela, sem entrada nova
      const st = { ...(history.state || {}), rvSheet: true, rvSub: true, rvOver: false, rvCam: false };
      try {
        // The window of the CorrerIA puts no entries (the X and the Cancelar go back to the one under it)
        if (this._noInputs()) this.requestUpdate();
        else if (swap || this._leftover) history.replaceState(st, "");
        else history.pushState(st, "");
      } catch {
        /* ignore */
      }
      this._leftover = false;
      return Promise.resolve();
    }

    /** Quem tirou uma entrada do histórico e espera o Voltar chegar (_popEntry) segue. */
    _popDone() {
      for (const done of [...(this._popWaiters || [])]) done();
    }

    /** O Voltar tirou só a entrada da gravação, do menu do clipe ou das perguntas prontas: ela para ou fecha, e a janela continua aberta. */
    _overClosed() {
      const at = history.state || {};
      if (!this._sheet || !at.rvSheet || at.rvOver || this._cam || !this._overWant()) return false;
      const speechVoice = !!this._rec;
      if (speechVoice) this._stopVoice();
      if (this._chatRec) this._chatMicCancel();
      chatFresh();
      if (speechVoice && this._form && this._form.step === "voice") this._setForm({ rec: "off" });
      this.requestUpdate();
      this._popDone();
      return true;
    }

    /** O Voltar tirou a entrada do passo do Ler com IA (o Colar mensagem, as fotos): a janela volta para as opções. */
    _stepLeft() {
      if (!this._step || (history.state && history.state.rvStep)) return false;
      this._step = false;
      if (this._sheet !== APP.janelaIa || !(history.state && history.state.rvSheet) || this._cam) return false;
      this._stopVoice();
      this._importToken = 0;
      this._setForm({ step: "pick", error: null, note: null });
      this._popDone();
      return true;
    }

    /** O que para quando uma janela aberta de dentro de outra fecha. */
    _subStops() {
      this._stopVoice();
    }

    /** A janela de baixo (_openSubSheet) volta como estava, com o que já foi escrito nela. */
    _showParent() {
      const parent = this._parentSheet;
      this._parentSheet = null;
      this._sheet = parent.sheet;
      this._form = parent.form;
      this._stores = parent.guarda;
      this._leaving = false; // a pergunta era da que saiu
    }

    /** O Voltar tirou a janela aberta de dentro de outra: com mudança, a pergunta é sobre ela; sem, a de baixo volta. Devolve se o Voltar acaba aqui. */
    _subLeft() {
      const at = history.state || {};
      if (!this._parentSheet || at.rvSub || this._cam) return false;
      if (!this._sheet) {
        this._parentSheet = null;
        return false;
      }
      if (this._storesPop()) {
        this._popDone();
        return true;
      }
      this._subStops();
      this._showParent();
      if (!at.rvSheet) return false; // as duas saíram de uma vez: a de baixo responde por ela
      this._popDone();
      return true;
    }

    /** O X, o Cancelar, o toque fora e o Esc numa janela aberta de dentro de outra, sem mudança: a de baixo volta. Devolve se voltou. */
    _closesSub() {
      const at = history.state || {};
      const alone = this._noInputs(); // sem entradas para voltar
      if (!this._parentSheet || !(alone || at.rvSub) || this._hasChanged()) return false;
      this._subStops();
      this._chatStop();
      this._showParent();
      if (alone) {
        this.requestUpdate();
        return true;
      }
      if (at.rvOver) this._overPop = true; // o popstate do go(-2) não fecha mais nada
      history.go(at.rvOver ? -2 : -1);
      return true;
    }

    /** The screen to show: the one of the address, unless the app puts another in its place. */
    _shownView() {
      return this._view();
    }

    /**
     * Arrastar para o lado: a aba ao lado, na ordem da barra de baixo (_tabOrder: [[tela, endereço]]). Numa tela que está dentro de outra, só para a
     * direita, que volta: _swipeOut diz como, ou null numa aba.
     */
    _onSwipeEnd(e) {
      const d = swipeEnd(e, this._sw);
      this._sw = null;
      if (!d || this._sheet || this._cam) return;
      const goesOut = this._swipeOut(this._view());
      if (goesOut) {
        if (d > 0) return;
        this._haptic("light");
        goesOut(d);
        return;
      }
      const tabs = this._tabOrder();
      const i = tabs.findIndex(([name]) => name === this._shownView().name);
      const to = tabs[i + d];
      if (i < 0 || !to) return;
      this._haptic("light");
      this._goTab(to[1]);
      slideIn(this, to[0], d);
    }

    /** Da janela do Ler com IA para a escolha da IA, nas Configurações: a aba em que se estava dá o lugar. */
    _goAiSettings() {
      this._closeSheet();
      this._go("/config", this._view().name !== "now").then(() => this.updateComplete.then(() => this._showAiSettings()));
    }

    _showAiSettings() {
      const el = this.renderRoot.querySelector("#leitura-ia");
      if (el) el.scrollIntoView({ block: "start", behavior: "smooth" });
    }

    /** ‹ Mais, Mais in the bar and the swipe to the right on a screen of Mais: back to the menu. */
    _toMenu() {
      if (this._fromMenu()) history.back();
      else this._go("/mais", true);
    }

    /** A row of the menu Mais: its screen goes over the menu, so Back returns to it. */
    _openFromMenu(path) {
      this._haptic("light");
      this._go(path, false, { rvUp: true });
    }

    _back() {
      if (history.state && history.state.rvDepth > 0) history.back();
      else this._go("", true);
    }

    /** The address of a tab of Configurações (Integrações, the first one, is /config). */
    _configPath(tab) {
      return tab === "integracoes" ? "/config" : `/config/${tab}`;
    }

    /** The tab of Configurações on screen (the first one when the address asks for one that is not there). */
    _configTab() {
      const tabs = this._configTabs();
      const want = this._view().tab;
      return tabs.some((t) => t[0] === want) ? want : tabs[0][0];
    }

    _userName() {
      const p = parentHass();
      const name = (this._user && this._user.name) || (p && p.user && p.user.name) || "";
      return name.trim().split(/\s+/)[0];
    }
  };
