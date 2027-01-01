// A janela do CronologIA aberta por outro app da família (o Novo compromisso, a ficha de um evento) e o recado de volta. Mixed into <cronologia-app>.
import { eventFromId } from "./events.js";
import { NEW_ONES } from "../../../rootfs/app/services/kinds.js";
import { fromYmd } from "../helpers/util.js";
import { EMBED_CHAT } from "./keys.js";

// the types of the + of this app (the novos of the correria.json)
const NEW_KINDS = new Set(NEW_ONES.map((n) => n.tipo));

export const EmbeddedMixin = (Base) => class extends Base {
  /** To the CorrerIA around (?painel=1&conversa=1): "conversa" (open or close its Conversa) or "sair". */
  _tellParent(action, extra = {}) {
    try {
      window.parent.postMessage({ painel: action, ...extra }, location.origin);
    } catch {
      /* nothing around */
    }
  }

  /** Ctrl+Espaço opens the Conversa, and closes it when open (inside the CorrerIA, its Conversa). */
  _toggleChatKey() {
    if (EMBED_CHAT) return this._tellParent("conversa"), true;
    if (this._sheet === "chat") return this._closeSheet(), true;
    if (this._sheet || !this._aiOn() || !(this._ai && this._ai.ready)) return false;
    this._openChat();
    return true;
  }

  // ------------------------------------------------------------ «Adicionar pelo CorrerIA»

  /** The window of a type of the novos (services/kinds.js), the same as the + of the app, with what Agora would start with.
   *  false: a type this app doesn't have (or the Tarefa without a list that takes new tasks). */
  _newOpen(kind, { nome: name = "", data = "", hora: time = "" } = {}) {
    // O nome, o dia e a hora que vieram no endereço (o O que fazer do MemorIA)
    const date = data ? fromYmd(data) : null;
    const ini = name ? { title: name } : {};
    if (kind === "evento") {
      const h = time ? { start: time, end: time < "23" ? `${String(+time.slice(0, 2) + 1).padStart(2, "0")}${time.slice(2)}` : "23:59" } : data ? { allDay: true } : {};
      this._openForm({ date, ini: { ...ini, ...h } });
    } else if (kind === "tarefa") {
      if (!this._todoLists().length) return false;
      this._openTodoForm({ date, ini: { ...ini, ...(time ? { timed: true, time: time } : {}) } });
    } else if (kind === "fora") this._openOutside();
    else if (kind === "pessoa") this._openPerson();
    else if (kind === "demerito") {
      if (!this._scoreOn()) return false;
      this._openDemeritForm();
    } else if (NEW_KINDS.has(kind)) this._openKindForm({ kind: kind, date, ini: { ...ini, ...(time && kind === "remedio" ? { times: [time] } : {}) } });
    else return false;
    return true;
  }

  /**
   * ?editar=<calendário>|<uid>&janela=1 (do ResolvIA e do InventarIA, numa tarefa que veio daqui): a janela Editar do cadastro (o mesmo lápis de
   * Mais › Rotinas). false: não está mais no índice, ou o calendário não deixa.
   */
  _editOpens({ cal, uid }) {
    const c = cal && uid ? (this._ix().catalog || []).find((x) => x.cal === cal && x.uid === uid) : null;
    if (!c || !this._canEdit(c.cal)) return false;
    this._openForm({ ev: this._eventOfItem(c) });
    return true;
  }

  /** /app/<slug>/novo/<tipo> (the CorrerIA without the tela): the app of always, with the window of the type open (and
   *  its entry in the history) as soon as the data came. */
  _newRequest(kind) {
    this._novoQuer = kind;
    this.requestUpdate();
  }

  /** /evento/<id das ferramentas> (o Procurar do CorrerIA): a ficha dele, assim que o app tiver os dados. */
  _eventAsks(id) {
    this._eventoQuer = id;
    this.requestUpdate();
  }

  async _eventOpens(id) {
    try {
      const e = this._cal(id.split("|")[0]) && (await eventFromId(this.api, id));
      if (!e) return void this._showToast("Este compromisso não existe mais.");
      // a rotina por fazer que ficou no calendário no dia em que foi feita: no dia em que vence, como no Agora
      const onNow = (this._ix().routines || []).find((r) => r.key === e.key);
      if (onNow) this._openIndexItem(onNow);
      else this._openEvent(e);
    } catch {
      this._showToast("Não consegui abrir o compromisso. Tente de novo.");
    }
  }

  /** The data the windows need: the calendars and the people (the start) and the index of Agora (the lists of tasks). */
  _newData() {
    return this._ready && !!(this._home || !(this.api && this.api.subscribeHome));
  }

  /** At each render: opens the window asked by the path (/novo/<tipo>) or, inside the CorrerIA, the one of the address. */
  _newStep() {
    if (this._novoQuer && this._newData()) {
      const kind = this._novoQuer;
      this._novoQuer = "";
      this._newOpen(kind);
    }
    if (this._eventoQuer && this._newData()) {
      const id = this._eventoQuer;
      this._eventoQuer = "";
      this._eventOpens(id);
    }
    const j = this._dialog;
    if (!j || this._janelaFase) return;
    if (j.tipo === "editar") {
      if (!this._newData()) return;
      this._janelaFase = "aberta";
      if (!this._editOpens(j)) return this._dialogEnd("fechou", { erro: "evento" });
      return void this.updateComplete.then(() => this._janelaFase === "aberta" && this._tellDialog("pronto"));
    }
    if (!NEW_KINDS.has(j.tipo)) return this._dialogEnd("fechou", { erro: "tipo" });
    if (!this._newData()) return;
    this._janelaFase = "aberta";
    if (!this._newOpen(j.tipo, j)) return this._dialogEnd("fechou", { erro: "tipo" });
    this.updateComplete.then(() => this._janelaFase === "aberta" && this._tellDialog("pronto"));
  }

  /** To the CorrerIA around (only window.parent, with the origin of this app): {novo: acao, tipo, ...extra}. */
  _tellDialog(action, extra = {}) {
    if (window.parent === window) return;
    try {
      window.parent.postMessage({ novo: action, tipo: this._dialog.tipo, ...extra }, location.origin);
    } catch {
      /* nothing around */
    }
  }

  /** O Adicionar e abrir outro na janela do CorrerIA: {novo: "adicionado", nome}, sem fechar. */
  _dialogAdded(name) {
    if (!this._dialog) return;
    const n = String(name || "").trim().slice(0, 80);
    this._tellDialog("adicionado", n ? { nome: n } : {});
  }

  /** The window is over: «salvo» (with the name of what was made) or «fechou», told once. */
  _dialogEnd(action, extra = {}) {
    if (this._janelaFase === "fim") return;
    this._janelaFase = "fim";
    this._tellDialog(action, extra);
  }

  /** _closeSheet inside the CorrerIA: no entries to take out; saved (the _done, or a form closed while saving: the task
   *  and the bill of the GerencIA close so after saving) or not. The page stays empty: the CorrerIA closes its frame. */
  _dialogClose() {
    const f = this._form || {};
    const wasSaved = !!(this._janelaSalvo || f.saving === true);
    const name = String(f.title || "").trim().slice(0, 80);
    this._janelaSalvo = false;
    this._parentSheet = null;
    this._step = false;
    this._leftover = false;
    this._leaving = false;
    this._sheet = null;
    this._form = null;
    this._dialogEnd(wasSaved ? "salvo" : "fechou", wasSaved && name ? { nome: name } : {});
    return Promise.resolve();
  }

  /** The order of the CorrerIA ({novo: "fechar"}: its Voltar, its Esc, a tap outside), only from window.parent and the
   *  same origin: the same as the X (with the question when something changed; with the question open, closes without
   *  saving, like the Voltar); the camera open, it closes first. Before the window opened, it closes at once. link: a
   *  link there waits for this window, which closes whole, or says that the person stays ({novo: "continua"}). fora: it
   *  was the tap outside or the Esc there, and with the question open the person goes on editing. */
  _dialogOrder(ev) {
    if (window.parent === window || ev.source !== window.parent || ev.origin !== location.origin) return;
    if (!ev.data || typeof ev.data !== "object" || ev.data.novo !== "fechar") return;
    if (this._janelaFase !== "aberta" || !this._sheet) return this._dialogEnd("fechou");
    const link = ev.data.link === true;
    if (this._cam) return this._closeCamera(), link ? this._dialogStays() : undefined;
    if (link) return void this._fromOutside(() => this._closeSheet());
    if (this._leaving && ev.data.fora !== true) return this._leaveDiscard();
    this._requestClose();
  }

  /** The person stays in this window: who waits for it to close forgets it. */
  _dialogStays() {
    this._tellDialog("continua");
  }
};
