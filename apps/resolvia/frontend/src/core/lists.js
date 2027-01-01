// As listas e os itens: ler, acompanhar o que muda, as cores e as preferências de cada lista. Mixed into <resolvia-panel>.
import { colorOfDay } from "../shared/look.js";
import { OptionsWaiting } from "../shared/options-waiting.js";
import {
  F, has, PALETTE, colorById, autoColor, plural, listMeta, guessIcon, NO_COLOR, dueInfo, ymd, keyOf, isDone, didNotSave, noConnection,
  NO_CONNECTION,
} from "../helpers/util.js";
import { LOCAL_PREFS_KEY, store } from "./keys.js";

export const ListsCore = (Base) => class extends Base {
  // ------------------------------------------------------------ data

  _todoIds() {
    return Object.keys(this.hass.states).filter((id) => id.startsWith("todo."));
  }

  _syncSubscriptions() {
    if (!this.hass || !this.hass.connection || !this.isConnected) return;
    const ids = this._todoIds();
    for (const id of ids) {
      if (!this._subs.has(id)) this._subscribe(id);
    }
    for (const [id, unsub] of [...this._subs]) {
      if (!ids.includes(id)) {
        this._unsub(unsub);
        this._subs.delete(id);
        this._polling.delete(id);
        const next = new Map(this._items);
        next.delete(id);
        this._items = next;
      }
    }
  }

  _subscribe(id) {
    const p = this.hass.connection
      .subscribeMessage((msg) => this._setItems(id, (msg && msg.items) || []), {
        type: "todo/item/subscribe",
        entity_id: id,
      })
      .catch(() => {
        // Older/odd integrations: fall back to fetching on state change.
        this._polling.add(id);
        this._fetchItems(id);
        return null;
      });
    this._subs.set(id, p);
  }

  _unsub(promise) {
    Promise.resolve(promise)
      .then((fn) => typeof fn === "function" && fn())
      .catch(() => {});
  }

  async _fetchItems(id) {
    try {
      const res = await this.hass.callWS({ type: "todo/item/list", entity_id: id });
      this._setItems(id, (res && res.items) || []);
    } catch {
      this._setItems(id, this._items.get(id) || []);
    }
  }

  _refreshPolled(oldHass) {
    if (!oldHass || !this._polling.size) return;
    for (const id of this._polling) {
      if (oldHass.states[id] !== this.hass.states[id]) this._fetchItems(id);
    }
  }

  _setItems(id, items) {
    const next = new Map(this._items);
    next.set(id, this._paintQueue(id, items)); // Com o que foi marcado sem conexão e ainda vai
    this._items = next;
  }

  _patchItem(listId, key, changes) {
    const items = this._items.get(listId);
    if (!items) return;
    this._setItems(
      listId,
      items.map((i) => (keyOf(i) === key ? { ...i, ...changes } : i)),
    );
  }

  _computeLists() {
    const prefs = (this._prefs && this._prefs.lists) || {};
    const dueOff = !this._dueOn();
    const ids = this._todoIds();
    const rows = ids.map((id) => {
      const st = this.hass.states[id];
      const meta = listMeta(this.hass, id);
      return { id, st, meta };
    });
    rows.sort(
      (a, b) =>
        (a.meta.group || "").localeCompare(b.meta.group || "", "pt-BR") ||
        a.meta.name.localeCompare(b.meta.name, "pt-BR"),
    );
    return rows.map(({ id, st, meta }, index) => {
      const p = prefs[id] || {};
      const items = this._items.get(id);
      const pendingItems = items ? items.filter((i) => !isDone(i)) : null;
      const pending = pendingItems ? pendingItems.length : Number(st.state) || 0;
      const done = items ? items.length - pendingItems.length : 0;
      // Sem cor and Sem ícone ("sem"): the list without a palette color and without the icon
      const color = p.color === "sem" ? NO_COLOR : colorById(p.color) || autoColor(index);
      const features = st.attributes.supported_features || 0;
      const canDue = has(features, F.DUE_DATE) || has(features, F.DUE_DATETIME);
      // A deadline is only what you set: a list that doesn't let you set one gets
      // its dates from the integration ("unavailable since…"), shown as information.
      // Lists that do accept deadlines can turn them off (Personalizar).
      const datesInfo = !canDue || p.dates_info === true;
      // Mais › Configurações › Opções › Controlar prazos off: every date is only information
      const noDue = datesInfo || dueOff;
      const dues = pendingItems && !noDue ? pendingItems.map((i) => dueInfo(i.due)).filter(Boolean) : [];
      return {
        id,
        name: p.name || meta.name,
        origName: meta.name,
        group: meta.group,
        color,
        colorId: p.color || null,
        autoColor: autoColor(index),
        icon: p.icon === "sem" ? null : p.icon || guessIcon(`${meta.name} ${meta.group || ""} ${id}`),
        iconPref: p.icon || null,
        shopping: (p.icon && p.icon !== "sem" ? p.icon : guessIcon(`${p.name || ""} ${meta.name} ${meta.group || ""} ${id}`)) === "shopping-cart", // a de compras tem itens; as outras, tarefas
        hidden: !!p.hidden,
        owner: (this._ownersOn() && p.owner) || null, // De quem é off, every list is everyone's
        features,
        canDue,
        // The integration takes no date (the Alexa): the deadline is kept by the app
        appDue: !!st.attributes.resolvia_prazo,
        appNotas: !!st.attributes.resolvia_notas, // And the notes, for one without notes
        datesInfo,
        noDue,
        hasDates: !!(items && items.some((i) => i.due)),
        unavailable: st.state === "unavailable" || st.state === "unknown",
        items,
        pending,
        done,
        late: dues.filter((d) => d.overdue).length,
        today: dues.filter((d) => !d.overdue && d.diff === 0).length,
      };
    });
  }

  _list(id) {
    return this._L.find((l) => l.id === id);
  }

  _visible() {
    return this._L.filter((l) => !l.hidden);
  }

  _app(key, fallback) {
    const v = this._prefs && this._prefs.app ? this._prefs.app[key] : undefined;
    return v === undefined ? fallback : v;
  }

  _accent() {
    if (this._accentDaily()) return colorOfDay(PALETTE, new Date());
    return colorById(this._app("accent", "vermelho")) || PALETTE[0];
  }

  /** A cor da paleta que menos listas usam (no empate, a primeira da paleta). */
  _leastUsedColor() {
    const n = new Map(PALETTE.map((c) => [c.id, 0]));
    for (const l of this._L) if (l.color && n.has(l.color.id)) n.set(l.color.id, n.get(l.color.id) + 1);
    return PALETTE.reduce((a, c) => (n.get(c.id) < n.get(a.id) ? c : a)).id;
  }

  /** As opções que o servidor ainda não confirmou, do app e das listas. */
  _waitingOptions() {
    return (this._optionsWaiting = this._optionsWaiting || new OptionsWaiting());
  }

  /** As preferências com as de uma lista trocadas (sem nenhuma, a lista sai). */
  _prefsWithList(id, prefs) {
    const lists = { ...this._prefs.lists };
    if (Object.keys(prefs).length) lists[id] = prefs;
    else delete lists[id];
    return { ...this._prefs, lists };
  }

  /** false: não foi (a tela volta ao que o servidor tem). */
  async _saveListPrefs(id, changes) {
    const waiting = this._waitingOptions();
    const request = waiting.starts(this._prefs.lists[id], changes, id);
    const merged = { ...(this._prefs.lists[id] || {}) };
    for (const [k, v] of Object.entries(changes)) {
      if (v === null || v === "") delete merged[k];
      else merged[k] = v;
    }
    this._prefs = this._prefsWithList(id, merged);
    if (this._prefsRemote) {
      try {
        const res = await this.hass.callWS({ type: "resolvia/prefs/set_list", entity_id: id, prefs: changes });
        this._prefs = { lists: res.lists || {}, app: res.app || {} };
        waiting.ends(request);
      } catch (e) {
        this._prefs = this._prefsWithList(id, waiting.putsBack(request, this._prefs.lists[id]));
        didNotSave(this, e, "", noConnection(e) ? "" : "Não consegui salvar a personalização");
        return false;
      }
    } else {
      waiting.ends(request);
      store.set(LOCAL_PREFS_KEY, this._prefs);
    }
    return true;
  }

  async _saveAppPrefs(changes) {
    const waiting = this._waitingOptions();
    const request = waiting.starts(this._prefs.app, changes);
    const app = { ...this._prefs.app };
    for (const [k, v] of Object.entries(changes)) {
      if (v === null || v === "") delete app[k];
      else app[k] = v;
    }
    this._prefs = { ...this._prefs, app };
    if (this._prefsRemote) {
      try {
        const res = await this.hass.callWS({ type: "resolvia/prefs/set_app", prefs: changes });
        this._prefs = { lists: res.lists || {}, app: res.app || {} };
        waiting.ends(request);
      } catch (e) {
        this._prefs = { ...this._prefs, app: waiting.putsBack(request, this._prefs.app) };
        this._showToast(noConnection(e) ? NO_CONNECTION : "Não consegui salvar a preferência");
        return false; // quem chamou não diz que salvou
      }
    } else {
      waiting.ends(request);
      store.set(LOCAL_PREFS_KEY, this._prefs);
    }
    return true;
  }

  // ------------------------------------------------------------ recurring

  _subscribeRules() {
    if (!this.hass || !this.hass.connection) return;
    this._rulesUnsub = this.hass.connection
      .subscribeMessage((ev) => (this._rules = (ev && ev.rules) || []), { type: "resolvia/recurring/subscribe" })
      .then((unsub) => {
        this._rulesOk = true;
        return unsub;
      })
      .catch(() => {
        this._rulesOk = false;
        return null;
      });
  }

  /**
   * Uma ferramenta do CorrerIA gravou (as opções, os pontos, o cômodo, as fotos): a tela aberta lê de novo o que guarda, uma vez depois da última
   * (as tarefas e as repetições já chegam sozinhas).
   */
  _subscribeData() {
    if (!this.hass || !this.hass.connection) return;
    this._dataUnsub = this.hass.connection.subscribeMessage(() => this._dataWasUpdated(), { type: "resolvia/data/subscribe" }).catch(() => null);
  }

  _dataWasUpdated() {
    clearTimeout(this._dadosTimer);
    this._dadosTimer = setTimeout(() => {
      this._loadPrefs();
      this._loadPoints();
      this._loadRooms();
      this._loadExternal();
      this._loadSteps();
      this._loadFromTask();
      this._loadSheets();
      this._loadArrive();
      this._loadRepairs();
      this._loadPhotos();
    }, 300);
  }

  /** Mais › Configurações › Opções › Repetição: automatic repetition on (unset: on when there are rules, like the server). */
  _repeatOn() {
    const v = this._app("repeat_on", undefined);
    return v === undefined ? this._rules.length > 0 : v === true;
  }

  _ruleFor(listId, item) {
    if (!item || !this._repeatOn()) return null;
    return (
      this._rules.find((r) => r.entity_id === listId && r.uid && r.uid === item.uid) ||
      (item.status !== "completed" && this._rules.find((r) => r.entity_id === listId && !r.uid && r.match === item.summary)) ||
      null
    );
  }

  _returnLabel(ms) {
    const d = new Date(ms);
    const info = dueInfo(ymd(d));
    if (!info) return "";
    if (info.diff <= 0) return "hoje";
    if (info.diff === 1) return "amanhã";
    if (info.diff < 7) return info.text.toLowerCase();
    return info.text;
  }

  _reopenAt(days, from = Date.now()) {
    const d = new Date(from);
    return new Date(d.getFullYear(), d.getMonth(), d.getDate() + days).getTime();
  }

  _setRule(entityId, { uid, summary, days, tipo: kind, dias: dayList, dia: day, mes: month, cada: each, desde: since, uteis: workdays }) {
    if (!this._rulesOk) return Promise.resolve();
    return this.hass
      .callWS({ type: "resolvia/recurring/set", entity_id: entityId, uid: uid || undefined, summary, days: days || null, tipo: kind, dias: dayList, dia: day, mes: month, cada: each, desde: since, uteis: !!workdays })
      .catch((e) => didNotSave(this, e, "a repetição", noConnection(e) ? "" : "Não consegui salvar a repetição"));
  }

  /** Mais › Configurações › Opções › Controlar prazos: off, no deadline field and Sugestões without what is due. */
  _dueOn() {
    return !this._app("due_off", false);
  }

  /** Mais › Configurações › Opções › Exibição › Observações: off hides that field (unless the item already has notes). */
  _notesOn() {
    return !this._app("notes_off", false);
  }

  /** De quem é: the people of the house (Home Assistant) and of the scoreboard; undefined while looking. */
  async _loadPeople() {
    if (this._peopleLoading) return;
    this._peopleLoading = true;
    try {
      this._people = this._prefsRemote ? await this.hass.callWS({ type: "resolvia/people" }) : [];
    } catch {
      this._people = [];
    }
    this._peopleLoading = false;
    this.requestUpdate();
  }

  /** No fim da lista das listas, o Nova lista (só para administradores: a lista é uma integração do Home Assistant, que pede o nome). */
  _canNewList() {
    return !!(this.hass.user && this.hass.user.is_admin);
  }

  /**
   * Só quem administra o Home Assistant importa, restaura e apaga tudo; dos outros, a tela esconde. Sem saber quem é (a prévia, dentro do CorrerIA),
   * aparece tudo: quem decide é o servidor.
   */
  _manages() {
    const u = this.hass && this.hass.user;
    return !u || u.is_admin !== false;
  }

  _listsStatus() {
    const hidden = this._L.filter((l) => l.hidden).length;
    return { text: this._L.length ? `${plural(this._L.length, "lista", "listas")}${hidden ? ` · ${plural(hidden, "oculta", "ocultas")}` : ""}` : "Nenhuma lista" };
  }
};
