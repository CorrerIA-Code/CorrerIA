// O Voltar dos três apps em Lit: as entradas do histórico das janelas, dos passos e do que abre por cima delas (o microfone, o
// menu do clipe). Cada app põe no core/navigation.js dele as telas e o que o Voltar faz em cada uma.
import { parentHass } from "./connection.js";
import { chatAberto } from "./chat.js";

import { APP } from "../core/app.js";
export const NavigationBase = (Base) =>
  class extends Base {
    /** A janela aberta por outro app não põe entradas no histórico (o CronologIA dentro do CorrerIA). */
    _semEntradas() {
      return false;
    }

    /**
     * The owner: "na primeira vez que eu clico em voltar até funciona, na segunda ele sai". What opens over a window (the
     * microphone, the menu of the clip, the ready questions of the Conversa) takes an entry of the history when it opens, in
     * the tap: an entry put after a Back (with no tap) is skipped by Chrome, and the next Back would leave the app.
     */
    _overWant() {
      return !!(this._sheet && (this._rec || this._chatRec || (this._sheet === "chat" && chatAberto())));
    }

    _overSync() {
      if (this._semEntradas() || !this._sheet || this._cam) return;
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
    _passoEntra(troca = false) {
      if (this._semEntradas() || this._sheet !== APP.janelaIa || this._parentSheet || (history.state && history.state.rvStep)) return;
      // Depois da câmera, a entrada dela vira a do passo (troca), sem voltar e pôr outra: uma entrada posta logo depois de um Voltar, sem um toque
      // novo, o Chrome pula, e o Voltar fechava a janela
      const st = { ...(history.state || {}), rvStep: true, rvOver: false, rvCam: false };
      try {
        if (troca || this._sobra) history.replaceState(st, "");
        else history.pushState(st, "");
        this._passo = true;
      } catch {
        /* ignore */
      }
      this._sobra = false;
    }

    /** Desistiu da escolha da foto depois da câmera (o Escolher foto dela): a entrada que sobrou da câmera sai. */
    _sobraSai() {
      if (!this._sobra) return;
      this._sobra = false;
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
      this._falta = "";
      this._guardaAbriu(); // O que era, para perguntar antes de fechar sem salvar
      // No computador, o foco vai para a janela (o Tab seguinte é o primeiro campo dela), não fica na tela de trás
      if (!wasOpen && matchMedia("(hover: hover) and (pointer: fine)").matches)
        this.updateComplete.then(() => {
          const sh = this.renderRoot && this.renderRoot.querySelector(".sheet");
          if (sh && !sh.contains(this.renderRoot.activeElement)) sh.focus({ preventScroll: true });
        });
      if (!wasOpen && !this._semEntradas()) {
        try {
          history.pushState({ ...(history.state || {}), rvSheet: true }, "");
        } catch {
          /* ignore */
        }
      }
    }

    /** O Colar mensagem, as fotos e o Digitalizar do Novo › Evento abrem por cima dele. */
    _openSubSheet(sheet, form, troca = false) {
      if (!this._sheet) return this._openSheet(sheet, form);
      this._parentSheet = { sheet: this._sheet, form: this._form, guarda: this._guarda };
      this._sheet = sheet;
      this._form = form;
      this._falta = "";
      this._guardaAbriu();
      // troca: a entrada da câmera (que já saiu da tela) vira a desta janela, sem entrada nova
      const st = { ...(history.state || {}), rvSheet: true, rvSub: true, rvOver: false, rvCam: false };
      try {
        // The window of the CorrerIA puts no entries (the X and the Cancelar go back to the one under it)
        if (this._semEntradas()) this.requestUpdate();
        else if (troca || this._sobra) history.replaceState(st, "");
        else history.pushState(st, "");
      } catch {
        /* ignore */
      }
      this._sobra = false;
      return Promise.resolve();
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

    /** The person of the house using this screen ("": a login that is not a person, like a shared tablet: sees all). */
    _me() {
      return (this._user && this._user.person) || "";
    }

    _userName() {
      const p = parentHass();
      const name = (this._user && this._user.name) || (p && p.user && p.user.name) || "";
      return name.trim().split(/\s+/)[0];
    }
  };
