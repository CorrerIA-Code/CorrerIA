// A janela do CronologIA aberta por outro app da família (o Novo compromisso, a ficha de um evento) e o recado de volta. Mixed into <cronologia-app>.
import { eventoDoId } from "./events.js";
import { NOVOS } from "../../../rootfs/app/services/kinds.js";
import { fromYmd } from "../helpers/util.js";
import { EMBED_CHAT } from "./keys.js";

// the types of the + of this app (the novos of the correria.json)
const NOVOS_TIPOS = new Set(NOVOS.map((n) => n.tipo));

export const EmbeddedMixin = (Base) => class extends Base {
  /** To the CorrerIA around (?painel=1&conversa=1): "conversa" (open or close its Conversa) or "sair". */
  _tellParent(acao, extra = {}) {
    try {
      window.parent.postMessage({ painel: acao, ...extra }, location.origin);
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
  _novoAbre(tipo, { nome = "", data = "", hora = "" } = {}) {
    // O nome, o dia e a hora que vieram no endereço (o O que fazer do MemorIA)
    const date = data ? fromYmd(data) : null;
    const ini = nome ? { title: nome } : {};
    if (tipo === "evento") {
      const h = hora ? { start: hora, end: hora < "23" ? `${String(+hora.slice(0, 2) + 1).padStart(2, "0")}${hora.slice(2)}` : "23:59" } : data ? { allDay: true } : {};
      this._openForm({ date, ini: { ...ini, ...h } });
    } else if (tipo === "tarefa") {
      if (!this._todoLists().length) return false;
      this._openTodoForm({ date, ini: { ...ini, ...(hora ? { timed: true, time: hora } : {}) } });
    } else if (tipo === "fora") this._openFora();
    else if (tipo === "pessoa") this._openPessoa();
    else if (tipo === "demerito") {
      if (!this._scoreOn()) return false;
      this._openDemeritForm();
    } else if (NOVOS_TIPOS.has(tipo)) this._openKindForm({ kind: tipo, date, ini: { ...ini, ...(hora && tipo === "remedio" ? { times: [hora] } : {}) } });
    else return false;
    return true;
  }

  /**
   * ?editar=<calendário>|<uid>&janela=1 (do ResolvIA e do InventarIA, numa tarefa que veio daqui): a janela Editar do cadastro (o mesmo lápis de
   * Mais › Rotinas). false: não está mais no índice, ou o calendário não deixa.
   */
  _editarAbre({ cal, uid }) {
    const c = cal && uid ? (this._ix().catalog || []).find((x) => x.cal === cal && x.uid === uid) : null;
    if (!c || !this._canEdit(c.cal)) return false;
    this._openForm({ ev: this._eventOfItem(c) });
    return true;
  }

  /** /app/<slug>/novo/<tipo> (the CorrerIA without the tela): the app of always, with the window of the type open (and
   *  its entry in the history) as soon as the data came. */
  _novoPede(tipo) {
    this._novoQuer = tipo;
    this.requestUpdate();
  }

  /** /evento/<id das ferramentas> (o Procurar do CorrerIA): a ficha dele, assim que o app tiver os dados. */
  _eventoPede(id) {
    this._eventoQuer = id;
    this.requestUpdate();
  }

  async _eventoAbre(id) {
    try {
      const e = this._cal(id.split("|")[0]) && (await eventoDoId(this.api, id));
      if (!e) return void this._showToast("Este evento não existe mais.");
      // a rotina por fazer que ficou no calendário no dia em que foi feita: no dia em que vence, como no Agora
      const noAgora = (this._ix().routines || []).find((r) => r.key === e.key);
      if (noAgora) this._openIndexItem(noAgora);
      else this._openEvent(e);
    } catch {
      this._showToast("Não consegui abrir o evento. Tente de novo.");
    }
  }

  /** The data the windows need: the calendars and the people (the start) and the index of Agora (the lists of tasks). */
  _novoDados() {
    return this._ready && !!(this._home || !(this.api && this.api.subscribeHome));
  }

  /** At each render: opens the window asked by the path (/novo/<tipo>) or, inside the CorrerIA, the one of the address. */
  _novoPasso() {
    if (this._novoQuer && this._novoDados()) {
      const tipo = this._novoQuer;
      this._novoQuer = "";
      this._novoAbre(tipo);
    }
    if (this._eventoQuer && this._novoDados()) {
      const id = this._eventoQuer;
      this._eventoQuer = "";
      this._eventoAbre(id);
    }
    const j = this._janela;
    if (!j || this._janelaFase) return;
    if (j.tipo === "editar") {
      if (!this._novoDados()) return;
      this._janelaFase = "aberta";
      if (!this._editarAbre(j)) return this._janelaFim("fechou", { erro: "evento" });
      return void this.updateComplete.then(() => this._janelaFase === "aberta" && this._tellJanela("pronto"));
    }
    if (!NOVOS_TIPOS.has(j.tipo)) return this._janelaFim("fechou", { erro: "tipo" });
    if (!this._novoDados()) return;
    this._janelaFase = "aberta";
    if (!this._novoAbre(j.tipo, j)) return this._janelaFim("fechou", { erro: "tipo" });
    this.updateComplete.then(() => this._janelaFase === "aberta" && this._tellJanela("pronto"));
  }

  /** To the CorrerIA around (only window.parent, with the origin of this app): {novo: acao, tipo, ...extra}. */
  _tellJanela(acao, extra = {}) {
    if (window.parent === window) return;
    try {
      window.parent.postMessage({ novo: acao, tipo: this._janela.tipo, ...extra }, location.origin);
    } catch {
      /* nothing around */
    }
  }

  /** O Adicionar e abrir outro na janela do CorrerIA: {novo: "adicionado", nome}, sem fechar. */
  _janelaAdicionou(nome) {
    if (!this._janela) return;
    const n = String(nome || "").trim().slice(0, 80);
    this._tellJanela("adicionado", n ? { nome: n } : {});
  }

  /** The window is over: «salvo» (with the name of what was made) or «fechou», told once. */
  _janelaFim(acao, extra = {}) {
    if (this._janelaFase === "fim") return;
    this._janelaFase = "fim";
    this._tellJanela(acao, extra);
  }

  /** _closeSheet inside the CorrerIA: no entries to take out; saved (the _done, or a form closed while saving: the task
   *  and the bill of the GerencIA close so after saving) or not. The page stays empty: the CorrerIA closes its frame. */
  _janelaFecha() {
    const f = this._form || {};
    const salvo = !!(this._janelaSalvo || f.saving === true);
    const nome = String(f.title || "").trim().slice(0, 80);
    this._janelaSalvo = false;
    this._parentSheet = null;
    this._passo = false;
    this._sobra = false;
    this._sair = false;
    this._sheet = null;
    this._form = null;
    this._janelaFim(salvo ? "salvo" : "fechou", salvo && nome ? { nome } : {});
    return Promise.resolve();
  }

  /** The order of the CorrerIA ({novo: "fechar"}: its Voltar, its Esc, a tap outside), only from window.parent and the
   *  same origin: the same as the X (with the question when something changed; with the question open, closes without
   *  saving, like the Voltar); the camera open, it closes first. Before the window opened, it closes at once. */
  _janelaOrdem(ev) {
    if (window.parent === window || ev.source !== window.parent || ev.origin !== location.origin) return;
    if (!ev.data || typeof ev.data !== "object" || ev.data.novo !== "fechar") return;
    if (this._janelaFase !== "aberta" || !this._sheet) return this._janelaFim("fechou");
    if (this._cam) return this._closeCamera();
    if (this._sair) return this._sairDescartar();
    this._fechar();
  }
};
