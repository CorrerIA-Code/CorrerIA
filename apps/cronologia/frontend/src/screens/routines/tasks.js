// Tarefas com prazo: the items with a due date in the Home Assistant to-do
// lists (the ResolvIA lists). Agora card, calendar entries, the task sheet and
// the settings in Mais. Mixed into <cronologia-app>.
import { html, nothing, repeat, live } from "../../../vendor/lit-all.min.js";
import { colorById, colorVars, nearestColor, plural, clip, cap, hm, ymd, fromYmd, startOfDay, addDays, dayDiff, dayLabel, splitLinks, shortNames, visibleHeight, failedMsg } from "../../helpers/util.js";
import { icon } from "../../helpers/icon.js";
import { foldText, mirrorLists } from "../../../../rootfs/app/services/kinds.js";
import { renderEquipPicker } from "../../shared/equip-picker.js";
import { placeTags, roomsShown } from "../../components/place-tags.js";
import { timeField } from "../../components/when-picker.js";
import { offFold } from "../../components/off-fold.js";
import { dayNoSentence } from "../calendar/title-date.js";

import { onCal, calOptions, calColor, personColor } from "../family/calendar-owners.js";

const TF = { CREATE: 1, UPDATE: 4, DUE_DATE: 16, DUE_DATETIME: 32, DESCRIPTION: 64 };
export const LAST_LIST = "cronologia.todo_list";


export const TODO_COLOR = "laranja";
const initial = (name) => (name || "?").trim().charAt(0).toUpperCase();
const dueDate = (t) => (t.allDay ? fromYmd(t.due) : new Date(t.due));

function dueText(t, now) {
  if (t.undated) return "sem prazo";
  const d = dueDate(t);
  const days = dayDiff(d, now);
  const time = t.allDay ? "" : ` às ${hm(d)}`;
  if (t.done) return "concluída";
  if (t.overdue) {
    if (days === 0) return `venceu hoje${time}`;
    if (days === -1) return `venceu ontem${time}`;
    return `venceu há ${-days} dias`;
  }
  if (days === 0) return t.allDay ? "vence hoje" : `hoje${time}`;
  if (days === 1) return `amanhã${time}`;
  return `${dayLabel(d, now, { long: false, cap: false })}${time}`;
}

/** The tone of the due, as the tag of the ResolvIA: late (red) or today (yellow); else nothing. */
export function dueTone(t, now) {
  if (t.done || t.undated) return "";
  if (t.overdue) return "late";
  return dayDiff(dueDate(t), now) === 0 ? "today" : "";
}

/** "todo dia", "a cada 2 dias", "toda semana"… as in the ResolvIA (empty when it doesn't repeat). */
const everyLabel = (days) => (!days ? "" : days === 1 ? "todo dia" : days === 7 ? "toda semana" : days === 14 ? "a cada 2 semanas" : days === 30 ? "todo mês" : `a cada ${days} dias`);

export const TasksMixin = (Base) =>
  class extends Base {
    /** Every list and task, whoever they belong to (for the settings). */
    _todosAll() {
      return this._ix().todos || { lists: [], items: [] };
    }

    /**
     * The lists and tasks this person sees: a list with an owner (Mais › Configurações › Integrações ›
     * Tarefas do ResolvIA › De quem é) only shows to them. A device whose user isn't a
     * person of the house (a shared tablet) sees everything.
     */
    _all() {
      const t = this._todosAll();
      const owners = this._listOwners();
      const me = this._me();
      const known = me && (this._ix().people || []).some((p) => p.person && foldText(p.name) === foldText(me));
      if (!Object.keys(owners).length || !known) return t;
      const c = this._todosView;
      const key = JSON.stringify(owners);
      if (c && c.src === t && c.me === me && c.key === key) return c.view;
      const mine = (id) => !owners[id] || foldText(owners[id]) === foldText(me);
      const view = { ...t, lists: t.lists.filter((l) => mine(l.id)), items: t.items.filter((i) => mine(i.list)) };
      this._todosView = { src: t, me, key, view };
      return view;
    }

    /**
     * Whose each list is: chosen in the ResolvIA (Personalizar › De quem é, 2.42.0+); with an older
     * ResolvIA, here as before (Tarefas do ResolvIA › De quem é).
     */
    _listOwners() {
      const app = this._todosAll().app;
      return (app && app.donos) || this._app("todo_owner", null) || {};
    }

    /** The owners come from the ResolvIA (2.42.0+): here they are only shown. */
    _ownersFromResolvia() {
      const app = this._todosAll().app;
      return !!(app && app.donos);
    }

    /** Who can be the owner of a list: the people of the house (Home Assistant persons). */
    _todoOwners() {
      const people = (this._ix().people || []).filter((p) => p.person).map((p) => p.name);
      const s = this._score && this._score();
      return [...new Set([...people, ...((s && s.participants) || [])])];
    }

    /** Tasks as events for the calendar screens. */
    _todoEvents(start, end) {
      if (this._app("todo_off_calendar", false)) return [];
      const t = this._all();
      if (!this._tEvCache || this._tEvCache.t !== t) {
        this._tEvCache = {
          t,
          list: t.items.filter((it) => !it.undated).map((it) => {
            const s = dueDate(it);
            return { key: it.key, cal: "todo", uid: null, rid: null, rrule: null, summary: it.summary, description: it.description, location: "", allDay: it.allDay, start: s, end: it.allDay ? addDays(s, 1) : new Date(s.getTime() + 30 * 60000), raw: {}, kind: null, todo: it };
          }),
        };
      }
      // Modo férias: no tasks on the days away (like the routines)
      return this._tEvCache.list.filter((e) => e.start < end && e.end > start && !(this._awayDay && this._awayDay(e.start)));
    }

    /**
     * O toque numa tarefa abre a janela dela no próprio ResolvIA, num quadro da mesma origem, como a ficha do InventarIA:
     * <tela>/?novo=item&janela=1&editar=<uid>&lista=<todo.x>. Ela avisa pronto, salvo e fechou; o X, o toque fora, o Esc e o Voltar daqui pedem o
     * fechar a ela (com uma mudança, ela pergunta se salva). Sem a tela (um ResolvIA de antes, ou nunca aberto), ou sem o pronto em 10 s, a janela
     * Tarefa daqui.
     */
    _openTask(key, target = null) {
      const inside = !!this._sheet; // De dentro do compromisso (os Preparativos), volta para ele
      const t = this._todosAll().items.find((x) => x.key === key) || target;
      const app = this._todosAll().app;
      const screen = app && app.tela;
      if (!t || !t.uid || !screen || this._dialog) return this._openSheet("todo", { key });
      const url = `${screen}/?novo=item&janela=1&editar=${encodeURIComponent(t.uid)}&lista=${encodeURIComponent(t.list)}`;
      const q = { key, url, nome: t.summary, pronto: false, fim: false };
      this._rvq = q;
      if (this._rvOuvir) window.removeEventListener("message", this._rvOuvir);
      this._rvOuvir = (e) => {
        const board = this.renderRoot && this.renderRoot.querySelector(".sheet-rv iframe");
        if (this._rvq !== q || !board || e.source !== board.contentWindow || e.origin !== location.origin || !e.data || typeof e.data.novo !== "string") return;
        if (e.data.novo === "pronto") {
          q.pronto = true;
          this.requestUpdate();
          clearInterval(q.mede);
          q.mede = setInterval(() => this._rvMeasure(q), 250);
          this._rvMeasure(q);
        } else if (e.data.novo === "salvo") this._rvEnd(q, typeof e.data.nome === "string" ? e.data.nome.slice(0, 120) || t.summary : t.summary);
        else if (e.data.novo === "fechou") this._rvEnd(q, null);
        else if (e.data.novo === "continua") this._forgetsLink();
      };
      window.addEventListener("message", this._rvOuvir);
      q.tempo = setTimeout(() => {
        if (q.pronto || q.fim) return;
        // fechada antes (o Voltar), não abre outra
        if (this._sheet !== "rvtodo" || this._rvq !== q) return void this._rvEnd(q, null);
        this._showToast("O ResolvIA não abriu.");
        this._rvEnd(q, null).then(() => (inside ? null : this._openSheet("todo", { key })));
      }, 10000);
      return inside ? this._openSubSheet("rvtodo", null) : this._openSheet("rvtodo", null);
    }

    /** O fim da janela do ResolvIA: fecha aqui; salvo (o nome), o aviso. */
    _rvEnd(q, wasSaved) {
      if (q.fim) return Promise.resolve();
      q.fim = true;
      clearTimeout(q.tempo);
      clearInterval(q.mede);
      if (this._rvOuvir) window.removeEventListener("message", this._rvOuvir);
      this._rvOuvir = null;
      if (wasSaved) this._showToast(`Tarefa salva no ResolvIA: ${clip(wasSaved, 40)}`);
      if (this._sheet === "rvtodo" && this._parentSheet) this._backToParent();
      return this._sheet === "rvtodo" ? this._closeSheet() : Promise.resolve();
    }

    /** A altura de dentro da janela do ResolvIA (o visibleHeight), a cada 250 ms depois do pronto. */
    _rvMeasure(q) {
      const board = this.renderRoot && this.renderRoot.querySelector(".sheet-rv iframe");
      const h = visibleHeight(board);
      if (h && h !== q.alt) {
        q.alt = h;
        this.requestUpdate();
      }
    }

    /**
     * O X, o toque fora, o Esc e o Voltar: pede à janela do ResolvIA (ela fecha e avisa); antes do pronto, fecha direto. link: quem pede é um link que
     * espera, e ela diz se a pessoa ficou («continua»). fora: foi o toque fora ou o Esc; com a pergunta dela aberta, a pessoa continua editando.
     */
    _rvClose({ link = false, fora: outside = false } = {}) {
      const q = this._rvq;
      if (!q || q.fim || !q.pronto) return this._rvEnd(q || { fim: false }, null);
      const board = this.renderRoot && this.renderRoot.querySelector(".sheet-rv iframe");
      if (board && board.contentWindow) board.contentWindow.postMessage({ novo: "fechar", ...(link === true ? { link } : {}), ...(outside ? { fora: true } : {}) }, location.origin);
      else return this._rvEnd(q, null);
      return Promise.resolve();
    }

    _renderRvTask() {
      const q = this._rvq;
      if (!q) return nothing;
      return html`<div class="rv-waiting" aria-hidden="true">${icon("hourglass")}<span>Abrindo o ResolvIA…</span></div><iframe title="Tarefa no ResolvIA" src=${q.url}></iframe>`;
    }

    /** Concluir/Reabrir; a task with ResolvIA points goes to whoever did it (asks when unknown, or `by` from the quick buttons). */
    async _todoDone(t, done, by = null) {
      const run = async (who) => {
        if (this._sheet === "who") await this._closeSheet();
        try {
          const r = await this.api.setTodo(t.list, t.uid, done, who);
          this._haptic(done ? "success" : "light");
          if (done && r && r.points) this._doneToast(t, r.who, r.points, { reassignKey: r.key });
          else this._showToast(`${clip(t.summary, 28)}: ${done ? "concluída" : "reaberta"}`, { label: "Desfazer", run: () => this.api.setTodo(t.list, t.uid, !done).catch((err) => this._showToast(err.message)) });
        } catch (err) {
          this._showToast(failedMsg("Não consegui", err));
        }
      };
      if (done && t.points > 0) return by ? run(by) : this._withWho(t.points, t.summary, run);
      return run("");
    }

    _renderTodosPanel() {
      // Modo férias: the tasks rest too (the banner on top says so)
      if (this._awayNow && this._awayNow()) return nothing;
      const now = new Date(this._now);
      const all = this._all().items;
      // Tela cheia: only the ones with a due date, all of them (no Mais N, no line about the lists)
      const full = !!(this._fullOn && this._fullOn());
      // late, today and tomorrow (done ones of today stay with ✓), then the ones without a due date (option)
      const items = all.filter((t) => (t.undated ? !full : t.done ? t.days === 0 : t.overdue || t.days <= 1));
      if (!items.length) return nothing;
      const late = items.filter((t) => t.overdue);
      const open = items.filter((t) => !t.done);
      const shown = this._todosOpen || full ? items : items.slice(0, 6);
      // tasks worth points: one quick button per person (up to 3) concludes and gives them the points
      const people = this._scoreOn() ? (this._score() || {}).participants || [] : [];
      const row = (t) => {
        const quick = t.points > 0 && !t.done && people.length && people.length <= 3;
        const equips = t.equips && t.equips.length ? t.equips : t.equip ? [t.equip] : [];
        const rms = t.rooms && t.rooms.length ? t.rooms : t.room ? [t.room] : [];
        // What is late or due today in a tag, in the colors of the ResolvIA
        const tone = dueTone(t, now);
        const rest = [everyLabel(t.every), t.listName].filter(Boolean).join(" · ");
        const sub = tone
          ? html`<span class="due-tag ${tone}">${icon(tone === "late" ? "circle-alert" : "clock")}${dueText(t, now)}</span>${rest ? ` · ${rest}` : ""}`
          : [t.undated ? "" : dueText(t, now), rest].filter(Boolean).join(" · ");
        return html`<div class="chore todo ${t.done ? "done" : ""} ${t.overdue ? "late" : ""} ${t.undated ? "sem" : ""}" data-resultado>
          <button class="chk sq ${t.done ? "on" : ""}" @click=${() => this._todoDone(t, !t.done)} aria-label="${t.done ? "Reabrir" : "Concluir"} ${t.summary}">${t.done ? icon("check") : nothing}</button>
          <button class="chore-tx" data-abre @click=${() => this._openTask(t.key)}><b>${t.summary}</b><small>${quick ? html`<span class="pts-inline">+${t.points}</span> · ${sub}` : sub}</small>${placeTags(rms.map((r) => r.nome), equips.map((e) => e.nome), this._roomNamesAll(), (n) => this._roomColor(n))}</button>
          ${quick
            ? // Os botões das rotinas, com o Todos
              this._renderQuickWho(t.summary, t.points, (p) => this._todoDone(t, true, p))
            : t.points > 0 && this._scoreOn()
              ? html`<span class="pts ${t.done ? "got" : ""}">+${t.points}</span>`
              : nothing}
        </div>`;
      };
      return html`<div class="panel everyone ${late.length ? "alert" : ""}" id="tarefas">
        ${this._panelHead("list-checks", "violet", items.some((t) => t.undated) ? "Tarefas" : "Tarefas com prazo", late.length ? plural(late.length, "atrasada", "atrasadas") : open.length ? `${open.length} para fazer` : "tudo feito", { smallCls: late.length ? "late" : "" })}
        ${repeat(
          shown.filter((t) => !t.undated),
          (t) => t.key,
          (t) => row(t),
        )}
        ${shown.some((t) => t.undated)
          ? html`${shown.some((t) => !t.undated) ? html`<div class="chores-head sub"><span class="overline">Sem prazo</span></div>` : nothing}
              ${repeat(
                shown.filter((t) => t.undated),
                (t) => t.key,
                (t) => row(t),
              )}`
          : nothing}
        ${items.length > 6 && !full ? html`<button class="add-line" @click=${() => ((this._todosOpen = !this._todosOpen), this.requestUpdate())}>${icon(this._todosOpen ? "chevron-up" : "chevron-down")}${this._todosOpen ? "Mostrar menos" : `Mais ${items.length - 6}`}</button>` : nothing}
      </div>`;
    }

    _renderTodoSheet() {
      const now = new Date(this._now);
      const t = this._all().items.find((x) => x.key === this._form.key);
      if (!t) return html`${this._sheetHead("Tarefa")}<p class="sheet-note top">Essa tarefa não está mais na lista.</p>`;
      const d = t.undated ? null : dueDate(t);
      return html`
        ${this._profileHead("list-checks", t.summary, html`${t.listName} (ResolvIA) · <b>${d ? `${t.overdue ? "Venceu" : "Prazo:"} ${t.overdue ? dayLabel(d, now, { cap: false }) : cap(dayLabel(d, now))}${t.allDay ? "" : ` às ${hm(d)}`}` : "Sem prazo"}</b>`, t.overdue ? "--ci:var(--rv-late)" : "")}
        <div class="ev-facts">
          ${(t.rooms && t.rooms.length ? t.rooms : t.room ? [t.room] : []).length ? html`<div class="fact">${icon("door-open")}<span>${roomsShown((t.rooms && t.rooms.length ? t.rooms : [t.room]).map((r) => r.nome), this._roomNamesAll()).join(", ")}</span></div>` : nothing}
          ${(t.equips && t.equips.length ? t.equips : t.equip ? [t.equip] : []).map((e) => html`<div class="fact">${icon("package")}<span>${e.nome}${e.comodo && !t.room ? ` (${e.comodo})` : ""}</span></div>`)}
          ${t.every ? html`<div class="fact">${icon("repeat")}<span>Volta ${everyLabel(t.every)} depois de concluída</span></div>` : nothing}
          ${t.points > 0 && this._scoreOn() ? html`<div class="fact">${icon("award")}<span>${t.points} pontos para quem concluir</span></div>` : nothing}
          ${t.description ? html`<div class="fact notes">${icon("file-text")}<span>${splitLinks(t.description).map((p) => (p.url ? html`<a href=${p.url} target="_blank" rel="noopener noreferrer">${p.url}</a>` : p.text))}</span></div>` : nothing}
        </div>
        <p class="sheet-note">${icon("info")} O prazo, as observações e a repetição se mudam no ResolvIA.</p>
        <div class="sheet-actions">
          ${t.done
            ? html`<button class="btn outline" @click=${() => this._closeSheet().then(() => this._todoDone(t, false))}>${icon("undo-2")}Reabrir</button>`
            : html`<button class="btn primary" @click=${() => this._closeSheet().then(() => this._todoDone(t, true))}>${icon("check")}Concluir${t.points > 0 && this._scoreOn() ? ` · +${t.points}` : ""}</button>`}
        </div>`;
    }

    // ------------------------------------------------------------ new task

    /** Lists Novo › Tarefa offers: this person's and everyone's, plus the other people's with Criar tarefas nas listas dos outros. */
    _todoLists() {
      const src = this._app("todo_create_any", false) === true ? this._todosAll() : this._all();
      return src.lists.filter((l) => !l.unavailable && l.features & TF.CREATE);
    }

    /**
     * The color of the list in the ResolvIA (its integracao.json, `cor`), as the nearest of the palette; without one (an older ResolvIA, or only
     * Home Assistant), the orange of the tasks.
     */
    _listColor(l) {
      return nearestColor(l && l.cor) || colorById(TODO_COLOR);
    }

    /** The person a list belongs to when it isn't this one (null for theirs or everyone's). */
    _otherOwner(id) {
      const owner = this._listOwners()[id];
      const me = this._me();
      return owner && !(me && foldText(owner) === foldText(me)) ? owner : null;
    }

    _openTodoForm({ date = null, ini = {} } = {}) {
      const lists = this._todoLists();
      let last = "";
      try {
        last = JSON.parse(localStorage.getItem(LAST_LIST) || '""');
      } catch {
        /* private mode */
      }
      const pick = lists.find((l) => l.id === last) || lists.find((l) => !l.hidden && l.features & TF.DUE_DATE && !this._otherOwner(l.id)) || lists.find((l) => !this._otherOwner(l.id)) || lists[0];
      this._openSheet("form", this._withStart({ mode: "add", kind: "tarefa", title: "", list: pick ? pick.id : "", date: ymd(date ? startOfDay(date) : startOfDay(new Date())), noDue: false, timed: false, time: "09:00", notes: "", rooms: [], room: null, equips: [], ...ini }));
      this.updateComplete.then(() => {
        const ta = this.renderRoot.querySelector(".sheet .ev-title-input");
        if (ta) ta.focus();
      });
    }

    /** Controlar prazos in the ResolvIA (off there: new tasks go without a deadline). */
    _todoDueOk() {
      return ((this._todosAll().app || {}).prazos) !== false;
    }

    /**
     * The rooms and items of the InventarIA, when the ResolvIA uses them (it shares them):
     * {rooms: [{id, nome}], items: [{id, nome, zona, roomId, roomName}]}.
     */
    _invLists() {
      const app = this._todosAll().app || {};
      const rooms = app.comodos || [];
      const items = (app.equipamentos || []).map((e) => {
        const r = rooms.find((c) => c.nome === e.comodo);
        return { id: e.id, nome: e.nome, zona: "", roomId: r ? r.id : null, roomName: e.comodo || "" };
      });
      return { rooms, items };
    }

    /** The names of the rooms of the house (from the InventarIA, by the ResolvIA). */
    _roomNamesAll() {
      return this._invLists().rooms.map((c) => c.nome);
    }

    /**
     * A cor de um cômodo, a do InventarIA (que o ResolvIA passa), pelo id ou pelo nome, como as variáveis de uma lista (--c, --ci, --cs); sem ela,
     * "" (o botão neutro, com a porta).
     */
    _roomColor(idOrName) {
      const k = foldText(idOrName || "");
      const c = k ? this._invLists().rooms.find((x) => x.id === idOrName || foldText(x.nome) === k) : null;
      const color = c && colorById(c.cor);
      return color ? colorVars(color, this._dark) : "";
    }

    /**
     * Cômodo and Equipamento (Novo › Tarefa, Manutenção): f.room is an id and f.equips the ids of the
     * items (several); with items, the rooms are theirs and locked.
     */
    _renderRoomEquipFields(f, { equips = true, multiRoom = false } = {}) {
      const { rooms, items } = this._invLists();
      // a routine: only the room
      const its = equips ? items : [];
      if (!rooms.length && !its.length) return nothing;
      return this._renderRoomEquipMulti(f, rooms, its, { multiRoom });
    }

    /**
     * multiRoom (a maintenance, a task of the ResolvIA): without equipments, several rooms (f.rooms; f.room is the first). Casa ou Bens (like the
     * ResolvIA 2.62.0): the area Bens of the InventarIA (house, car) is not a room of the house; the form first says where (f.where), Casa shows the
     * rooms, and each side has its own equipment.
     */
    _renderRoomEquipMulti(f, allRooms, allItems, { multiRoom = false } = {}) {
      const ids = f.equips || [];
      const locked = ids.length > 0;
      const roomsOf = (list) => [...new Set(list.map((id) => (allItems.find((x) => x.id === id) || {}).roomId).filter((r) => r && allRooms.some((c) => c.id === r)))];
      const assetsId = (allRooms.find((c) => c.tipo === "bens") || {}).id || null;
      const pickedAll = multiRoom ? ((f.rooms || []).length ? f.rooms : f.room ? [f.room] : []).filter((r) => allRooms.some((c) => c.id === r)) : f.room ? [f.room] : [];
      // Nenhum | Casa | Bens. Nenhum comes first and is where a new one starts: no
      // rooms and no equipment until Casa or Bens. Without the area Bens there is nothing to choose ("casa").
      const dele = locked ? roomsOf(ids) : pickedAll;
      const now = !assetsId ? "casa" : f.where || (dele.includes(assetsId) ? "bens" : dele.length || locked ? "casa" : "nenhum");
      const assets = now === "bens";
      const rooms = now === "casa" ? allRooms.filter((c) => c.id !== assetsId) : [];
      const items = now === "nenhum" ? [] : assetsId ? allItems.filter((i) => (i.roomId === assetsId) === assets) : allItems;
      const picked = pickedAll.filter((r) => r !== assetsId);
      const marked = locked ? roomsOf(ids) : picked;
      const go = (to) => {
        if (to === now) return;
        const keep = to === "nenhum" ? [] : ids.filter((id) => ((allItems.find((x) => x.id === id) || {}).roomId === assetsId) === (to === "bens"));
        this._setForm({ where: to, equips: keep, equipQ: "", equipMore: false, equipAdding: false, ...(to === "bens" ? { room: assetsId, rooms: [assetsId] } : { room: null, rooms: [] }) });
      };
      const opt = (id, ic, label) => html`<button class=${now === id ? "on" : ""} aria-pressed=${now === id ? "true" : "false"} @click=${() => go(id)}>${icon(ic)}<span>${label}</span></button>`;
      const where = assetsId
        ? html`<div class="field where-field">
            <span class="flabel">Onde</span>
            <div class="seg where" role="group" aria-label="Nenhum, Casa ou Bens">${opt("nenhum", "x", "Nenhum")}${opt("casa", "house", "Casa")}${opt("bens", "car", "Bens")}</div>
          </div>`
        : nothing;
      const toggle = (id) => {
        if (!multiRoom) return this._setForm({ room: f.room === id ? null : id });
        const next = picked.includes(id) ? picked.filter((x) => x !== id) : [...picked, id];
        this._setForm({ rooms: next, room: next[0] || null });
      };
      // Todos: every room of the house (a task of the whole house); tapped again, none
      const allIds = rooms.map((c) => c.id);
      const all = multiRoom && !locked && rooms.length > 1 && allIds.every((id) => marked.includes(id));
      const searchRoom = assets ? assetsId : locked ? marked[0] || null : all ? null : f.room || null;
      return html`${where}${rooms.length
          ? html`<div class="field">
              <span class="flabel">${marked.length > 1 ? "Cômodos" : "Cômodo"}</span>
              <div class="chip-row ${locked ? "locked" : ""}">
                <button class="pick ${!marked.length ? "on" : ""}" ?disabled=${locked} @click=${() => this._setForm({ room: null, rooms: [] })}>${icon("x")}<span>Nenhum</span></button>
                ${multiRoom && rooms.length > 1
                  ? html`<button class="pick all-rooms ${all ? "on" : ""}" aria-pressed=${all ? "true" : "false"} ?disabled=${locked} @click=${() => this._setForm(all ? { room: null, rooms: [] } : { rooms: allIds, room: allIds[0] })}>${icon("house")}<span>Todos</span></button>`
                  : nothing}
                ${rooms.map((c) => {
                  const color = this._roomColor(c.id); // O cômodo na cor dele, com o pontinho; marcado, tingido
                  return html`<button class="pick ${color ? "list" : ""} ${marked.includes(c.id) ? "on" : ""}" style=${color} aria-pressed=${marked.includes(c.id) ? "true" : "false"} ?disabled=${locked} @click=${() => toggle(c.id)}>${color ? html`<span class="dot"></span>` : icon("door-open")}<span>${c.nome}</span></button>`;
                })}
              </div>
              ${locked ? html`<span class="field-hint">${icon("lock")}<span>Vem ${ids.length > 1 ? "dos equipamentos" : "do equipamento"}.</span></span>` : nothing}
            </div>`
          : nothing}
        ${items.length
          ? html`<div class="field" data-varios=${assets ? "Vários bens" : "Vários equipamentos"}>
              <span class="flabel">${assets ? (ids.length > 1 ? "Bens" : "Bem") : ids.length > 1 ? "Equipamentos" : "Equipamento"}</span>
              ${renderEquipPicker({
                lit: { html, nothing },
                roomField: rooms.length > 0,
                icon,
                items,
                bens: assets,
                room: searchRoom,
                roomName: searchRoom ? (allRooms.find((c) => c.id === searchRoom) || {}).nome || "" : "",
                value: ids,
                query: f.equipQ || "",
                more: !!f.equipMore,
                adding: !!f.equipAdding,
                autofocus: !!f.equipAdding,
                onQuery: (q) => this._setForm({ equipQ: q, equipMore: false }),
                onMore: () => this._setForm({ equipMore: true }),
                onAdd: () => this._setForm({ equipAdding: true, equipQ: "", equipMore: false }),
                onPick: (id) => this._setForm({ equips: [...ids, id], equipQ: "", equipMore: false, equipAdding: false }),
                onRemove: (id) => {
                  const next = ids.filter((x) => x !== id);
                  // the last one out: the room is free again, starting from the one it had
                  this._setForm({ equips: next, ...(assets ? { where: "bens" } : {}), ...(!next.length ? { room: roomsOf(ids)[0] || f.room || null, ...(multiRoom ? { rooms: roomsOf(ids) } : {}) } : {}) });
                },
              })}
            </div>`
          : nothing}`;
    }

    _renderTodoForm() {
      const f = this._form;
      const lists = this._todoLists();
      const l = lists.find((x) => x.id === f.list);
      const names = shortNames(lists);
      const feats = l ? l.features : 0;
      const dueOk = this._todoDueOk();
      const canDate = dueOk && !!(feats & TF.DUE_DATE);
      const canTime = dueOk && !!(feats & TF.DUE_DATETIME);
      const canNotes = !!(feats & TF.DESCRIPTION);
      return html`
        ${this._sheetHead("Adicionar")}
        ${this._renderModelChips("tarefa")}
        ${this._titleField("Tarefa", "Ex.: Levar o carro na revisão", () => this._saveTodoForm())}
        ${/* O Trazer de mensagem ou foto vem depois do nome */ ""}
        ${this._aiOn && this._aiOn() ? this._renderImportTiles() : nothing}
        <div class="field">
          <span class="flabel">Lista do ResolvIA</span>
          <div class="chip-row">${lists.map((x) => html`<button class="pick list ${f.list === x.id ? "on" : ""}" style=${colorVars(this._listColor(x), this._dark)} title=${x.name} @click=${() => this._setForm({ list: x.id })}>${this._otherOwner(x.id) ? icon("user-round", "dot-ic") : html`<span class="dot"></span>`}<span>${names.get(x.id).short}</span></button>`)}</div>
          ${l && names.get(l.id).short !== l.name ? html`<div class="field-hint">${icon("list-checks")}<span>No Home Assistant: <b>${l.name}</b></span></div>` : nothing}
          ${ ""}
        </div>
        ${canDate || canTime
          ? html`${/* O Prazo fica à vista, sem dia marcado com o Sem prazo; escolher um dia tira o Sem prazo */ ""}
              ${this._dateField("Prazo", f.noDue ? "" : f.date, (v) => this._setForm({ date: v, noDue: false }), "td-date")}
              ${ ""}
              <div class="chip-row with-prev">
                <button class="pick ${f.noDue ? "on" : ""}" @click=${() => this._setForm({ noDue: !f.noDue })}>${icon("x")}<span>Sem prazo</span></button>
                ${canTime && !f.noDue
                  ? html`<button class="pick ${f.timed ? "on" : ""}" @click=${() => this._setForm({ timed: !f.timed })}>${icon("clock")}<span>Com horário</span></button>
                      ${f.timed ? timeField(f.time, (v) => this._setForm({ time: v }), { label: "Horário", cls: "inline-time" }) : nothing}`
                  : nothing}
              </div>`
          : html`<p class="field-hint deadline-tip">${icon("info")}<span>${dueOk
              ? "Essa lista não aceita prazo."
              : "Os prazos estão desligados no ResolvIA."}</span></p>`}
        ${this._renderRoomEquipFields(f, { multiRoom: true })}
        ${canNotes && this._app("event_details", false) === true ? html`<div class="field fold-txt"><span class="flabel">Observações${(f.notes || "").trim() ? html`<span class="fl-val">· ${f.notes.trim().split("\n")[0]}</span>` : nothing}</span><textarea rows="2" aria-label="Observações" .value=${f.notes} placeholder="Detalhes, links" @input=${(e) => this._setForm({ notes: e.target.value })}></textarea></div>` : nothing}
        <div class="sheet-actions">
          ${html`<button class="btn outline other" ?disabled=${f.saving || !l} @click=${() => this._saveTodoForm(true)}>${icon("plus")}Adicionar e abrir outro</button>`}
          <button class="btn primary" ?disabled=${f.saving || !l} @click=${() => this._saveTodoForm()}>${icon("plus")}${f.saving ? "Salvando…" : "Adicionar"}</button>
        </div>`;
    }

    /** O que a lista guarda do prazo de uma tarefa nova: {hora}, ou null (sem prazo). */
    _listDueDate(id) {
      const feats = (this._todoLists().find((x) => x.id === id) || {}).features;
      return this._todoDueOk() && feats & (TF.DUE_DATE | TF.DUE_DATETIME) ? { hora: !!(feats & TF.DUE_DATETIME) } : null;
    }

    async _saveTodoForm(other = false) {
      // a revisão: o Enter de novo (ou a tecla repetida) enquanto grava não salva duas vezes
      if (this._form.saving) return;
      const f = this._stripSentence(); // O nome sem a data que ele disse
      const l = this._todoLists().find((x) => x.id === f.list);
      if (!l) return this._showToast("Escolha a lista");
      if (!(f.title || "").trim()) { this._showToast("Dê um nome à tarefa"); return this._refuse("title"); }
      const withDue = this._todoDueOk() && !f.noDue && l.features & (TF.DUE_DATE | TF.DUE_DATETIME);
      const timed = withDue && f.timed && l.features & TF.DUE_DATETIME;
      const task = { summary: f.title.trim(), date: withDue ? f.date : "", time: timed ? f.time : "", description: f.notes || "", ...((f.equips || []).length ? { equips: f.equips } : (f.rooms || []).length > 1 ? { rooms: f.rooms } : f.room ? { room: f.room } : {}) };
      if (withDue && !timed && !(l.features & TF.DUE_DATE)) task.time = "09:00";
      const here = this._ofThisWindow({ saving: true });
      try {
        await this.api.addTodo(l.id, task);
        const another = this._otherOwner(l.id);
        // another person's list isn't remembered: the next task starts on one's own
        if (!another) {
          try {
            localStorage.setItem(LAST_LIST, JSON.stringify(l.id));
          } catch {
            /* private mode */
          }
        }
        // O Adicionar e abrir outro: a lista é a última (o LAST_LIST), o mesmo dia
        if (other && here()) return this._openOther(() => this._openTodoForm({ date: dayNoSentence(f) ? fromYmd(dayNoSentence(f)) : null }));
        this._haptic("success");
        await this._closeSheet(here);
        this._showToast(`Tarefa criada em ${clip(l.name, 24)}${another ? ` (lista de ${another})` : l.hidden ? " (lista oculta aqui)" : ""}`);
      } catch (err) {
        if (here()) this._setForm({ saving: false });
        this._showToast(failedMsg("Não consegui criar", err));
      }
    }

    /**
     * Mais › Configurações › Integrações › Levar para o ResolvIA: the maintenance and the routines as tasks, each in the list chosen for it (the
     * same list for both is fine).
     */
    _renderMirrorSettings(lists) {
      const m = mirrorLists(this._app("mirror", null));
      const st = this._ix().mirror || {};
      const usable = lists.filter((l) => l.features & TF.CREATE && l.features & TF.UPDATE && !l.unavailable);
      const save = (ch) => this._saveAppPrefs({ mirror: { ...m, ...ch } });
      const pick = (key, label) => html`<label class="field mirror-pick">
          <span class="flabel">${label}</span>
          <select class="select" aria-label=${`Lista: ${label}`} @change=${(e) => save({ [key]: e.target.value || null })}>
            <option value="" ?selected=${!m[key]}>Nenhuma (não levar)</option>
            ${usable.map((l) => html`<option value=${l.id} ?selected=${m[key] === l.id}>${l.name}${l.features & TF.DUE_DATE ? "" : " (sem prazo)"}</option>`)}
            ${m[key] && !usable.some((l) => l.id === m[key]) ? html`<option value=${m[key]} selected>${m[key]} (não encontrada)</option>` : nothing}
          </select>
        </label>`;
      const active = m.maint_list || m.routine_list;
      // the points only with the placar on (off, nobody gets them)
      const score = this._scoreOn();
      return html`<div class="sub-overline" id="bring-along">Levar para o ResolvIA</div>
        <p class="sub-lead">Cada manutenção e cada rotina da casa vira uma tarefa numa lista do ResolvIA, com a próxima data${score ? " e os pontos" : ""}. Concluir lá vale como feito aqui${score ? ", e os pontos vão para quem concluiu" : ""}. A tarefa volta com a data seguinte.</p>
        ${pick("maint_list", "Manutenções")} ${pick("routine_list", "Rotina da casa")}
        ${st.problem
          ? html`<p class="data-note">${st.problem}</p>`
          : active
            ? html`<p class="sub-lead with-icon">${icon("circle-check")}<span>${plural(st.count || 0, "tarefa", "tarefas")} ${m.maint_list && m.routine_list && m.maint_list !== m.routine_list ? "nas listas" : "na lista"}. O cartão Tarefas daqui não repete essas tarefas.</span></p>`
            : nothing}`;
    }

    /** Mais › Configurações › Integrações › Tarefas do ResolvIA › Usar a integração (off by default). */
    _resolviaOn() {
      return this._app("resolvia_on", false) === true;
    }

    _renderTodosSettings() {
      const on = this._resolviaOn();
      const onSwitch = html`<div class="row switch-row integ-switch">
        <div class="grow"><div class="label">Usar a integração</div><div class="hint" style="white-space:normal">As tarefas das listas do ResolvIA na agenda.</div></div>
        <label class="switch"><input type="checkbox" switch role="switch" .checked=${on} @change=${(e) => this._saveAppPrefs({ resolvia_on: e.target.checked ? true : null })} aria-label="Usar a integração com o ResolvIA" /><span class="track"></span></label>
      </div>`;
      if (!on) {
        return html`<div class="panel" id="resolvia">
          ${this._secHead("list-checks", "Tarefas do ResolvIA")}
          ${onSwitch}
        </div>`;
      }
      const { lists, app } = this._todosAll();
      const owners = this._listOwners();
      const fromResolvia = this._ownersFromResolvia();
      const people = this._todoOwners();
      const setOwner = (id, name) => {
        const next = { ...owners };
        if (name) next[id] = name;
        else delete next[id];
        this._saveAppPrefs({ todo_owner: Object.keys(next).length ? next : null });
      };
      const hidden = this._app("todo_hidden", null) || [];
      const toggle = (id, show) => this._saveAppPrefs({ todo_hidden: show ? hidden.filter((x) => x !== id) : [...hidden, id] });
      const shown = lists.filter((l) => !l.hidden);
      const due = shown.reduce((n, l) => n + l.due, 0);
      const late = shown.reduce((n, l) => n + l.overdue, 0);
      // Controlar prazos off in the ResolvIA: no deadline anywhere, so neither the count nor Mostrar no calendário
      const dueOk = this._todoDueOk();
      const counts = dueOk
        ? `${plural(lists.length, "lista", "listas")} · ${plural(due, "tarefa com prazo", "tarefas com prazo")}${late ? `, ${plural(late, "atrasada", "atrasadas")}` : ""}.`
        : `${plural(lists.length, "lista", "listas")} · prazos desligados no ResolvIA.`;
      const state = !lists.length
        ? { tone: "off", title: "Nenhuma lista de tarefas encontrada", text: "Com o ResolvIA (ou qualquer lista de tarefas do Home Assistant), as tarefas com prazo aparecem aqui sozinhas." }
        : app
          ? { tone: "ok", title: `Conectado ao ResolvIA ${app.versao || ""}`.trim(), text: `${counts} Concluir aqui conclui lá, e a repetição do ResolvIA continua valendo.` }
          : { tone: "ok", title: "Lendo as listas de tarefas do Home Assistant", text: `${counts} Concluir aqui conclui lá.` };
      // the hidden ones last, folded under Ocultas
      const listRow = (l) => html`<div class="row switch-row ${l.hidden ? "off" : ""}">
            <span class="tile" style=${colorVars(this._listColor(l), this._dark)}>${icon("list-checks")}</span>
            <div class="grow"><div class="label">${l.name}</div><div class="hint">${l.info === "integracao" ? "não aceita prazo" : l.info === "resolvia" ? "prazos desligados no ResolvIA" : l.due ? `${plural(l.due, "tarefa com prazo", "tarefas com prazo")}${l.overdue ? ` · ${plural(l.overdue, "atrasada", "atrasadas")}` : ""}` : "nenhuma com prazo"}</div>
              ${fromResolvia && owners[l.id] && !l.hidden ? html`<div class="owner-of">${icon("user-round")}<span>De ${owners[l.id]}</span></div>` : nothing}
            </div>
            <label class="switch"><input type="checkbox" switch role="switch" .checked=${live(!l.hidden)} @change=${(e) => toggle(l.id, e.target.checked)} aria-label="Mostrar ${l.name}" /><span class="track"></span></label>
            ${/* As escolhas de pessoas como as outras (o De quem do calendário), na largura da linha: o ícone estava em cima do nome */ ""}
            ${!fromResolvia && people.length && !l.hidden
              ? html`<div class="owner-pick" role="radiogroup" aria-label="De quem é ${l.name}">
                  <span class="op-l">De quem é</span>
                  <div class="chip-row">${["", ...people].map((p) => {
                    const on = p ? foldText(owners[l.id] || "") === foldText(p) : !owners[l.id];
                    return html`<button type="button" class="pick person ${p ? "list" : ""} ${on ? "on" : ""}" style=${personColor(this, p)} role="radio" aria-checked=${on ? "true" : "false"} @click=${() => setOwner(l.id, p)}><span class="avatar sm">${p ? initial(p) : icon("users")}</span><span>${p || "Todos"}</span></button>`;
                  })}</div>
                </div>`
              : nothing}
          </div>`;
      return html`<div class="panel" id="resolvia">
        ${this._secHead("list-checks", "Tarefas do ResolvIA")}
        ${onSwitch}
        <div class="sub-op"><div class="sub-box">
        <div class="ai-state ${state.tone}"><span class="dot"></span><div><b>${state.title}</b><span>${state.text}</span></div></div>
        ${lists.length
          ? html`${dueOk
                ? html`<div class="row switch-row">
                    <div class="grow"><div class="label">Mostrar no calendário</div><div class="hint">No dia do prazo.</div></div>
                    <label class="switch"><input type="checkbox" switch role="switch" .checked=${!this._app("todo_off_calendar", false)} @change=${(e) => this._saveAppPrefs({ todo_off_calendar: e.target.checked ? null : true })} aria-label="Tarefas no calendário" /><span class="track"></span></label>
                  </div>`
                : nothing}
              <div class="row switch-row">
                <div class="grow"><div class="label">${dueOk ? "Tarefas sem prazo no Agora" : "Tarefas no Agora"}</div>${dueOk ? html`<div class="hint">Depois das que têm prazo.</div>` : nothing}</div>
                <label class="switch"><input type="checkbox" switch role="switch" .checked=${!!this._app("todo_undated", false)} @change=${(e) => this._saveAppPrefs({ todo_undated: e.target.checked ? true : null })} aria-label=${dueOk ? "Tarefas sem prazo no Agora" : "Tarefas no Agora"} /><span class="track"></span></label>
              </div>
              ${this._todoOwners().length
                ? html`<div class="row switch-row">
                    <div class="grow"><div class="label">Criar tarefas nas listas dos outros</div><div class="hint" style="white-space:normal">Para pedir algo a outra pessoa da casa.</div></div>
                    <label class="switch"><input type="checkbox" switch role="switch" .checked=${this._app("todo_create_any", false) === true} @change=${(e) => this._saveAppPrefs({ todo_create_any: e.target.checked ? true : null })} aria-label="Criar tarefas nas listas dos outros" /><span class="track"></span></label>
                  </div>`
                : nothing}
              ${dueOk && this._renderPrepOption ? this._renderPrepOption() : nothing}
              <div class="sub-overline">Listas</div>
              ${fromResolvia
                ? html`<p class="sub-lead">Escolha quais listas entram. De quem é cada uma se escolhe no ResolvIA (⋯ › Personalizar): a lista de uma pessoa só aparece no CronologIA dela.</p>`
                : this._todoOwners().length
                  ? html`<p class="sub-lead">Escolha quais listas entram. Se quiser, diga de quem é cada uma: a lista de uma pessoa só aparece no CronologIA dela. Num aparelho sem pessoa da casa, aparece tudo.</p>`
                  : nothing}`
          : nothing}
        ${repeat(shown, (l) => l.id, listRow)}
        ${offFold(this, "todo-lists", "Ocultas", lists.length - shown.length, () => repeat(lists.filter((l) => l.hidden), (l) => l.id, listRow))}
        ${lists.length ? this._renderMirrorSettings(lists) : nothing}
        ${lists.length && this._writable().length
          ? html`<button class="row" @click=${() => this._openBring()}>
              <span class="tile" style=${colorVars(this._accent(), this._dark)}>${icon("download")}</span>
              <span class="grow"><div class="label">Trazer uma lista para o CronologIA</div><div class="hint" style="white-space:normal">Cada tarefa vira uma Rotina da casa.</div></span>
              ${icon("chevron-right")}
            </button>`
          : nothing}
        </div></div>
      </div>`;
    }

    // ------------------------------------------------------------ Trazer uma lista do ResolvIA

    _openBring() {
      this._openSheet("bring", { step: "pick", listId: null, preview: null, chosen: [], cal: this._kindCal("rotina"), error: null, busy: false });
    }

    async _bringLoad(listId) {
      const here = this._ofThisWindow({ listId, step: "loading", error: null });
      try {
        const p = await this.api.bringPreview(listId);
        if (!here()) return;
        this._setForm({ step: "review", preview: p, chosen: p.items.filter((i) => !i.exists && !i.anexos).map((i) => i.uid) });
      } catch (err) {
        if (here()) this._setForm({ step: "pick", error: err.message });
      }
    }

    async _bringRun() {
      const f = this._form;
      if (!f.chosen.length || f.busy) return;
      const here = this._ofThisWindow({ busy: true, error: null });
      try {
        const r = await this.api.bring(f.listId, f.cal, f.chosen, true);
        const cal = this._cal(r.calendar);
        await this._closeSheet(here);
        this._haptic("success");
        this._showToast(`${plural(r.created, "rotina criada", "rotinas criadas")}${cal ? ` ${onCal(this, cal, 18)}` : ""}${r.removed ? " · tiradas do ResolvIA" : ""}`);
      } catch (err) {
        if (here()) this._setForm({ busy: false, error: err.message });
        else this._showToast(err.message);
      }
    }

    _renderBringSheet() {
      const f = this._form;
      const now = new Date(this._now);
      const error = f.error ? html`<div class="imp-error">${icon("circle-alert")}<span>${f.error}</span></div>` : nothing;
      if (f.step === "loading") return html`${this._sheetHead("Trazer do ResolvIA")}<div class="imp-loading"><span class="spin">${icon("loader-circle")}</span><span>Lendo a lista…</span></div>`;
      if (f.step === "review" && f.preview) {
        const p = f.preview;
        const on = new Set(f.chosen);
        const toggle = (uid) => this._setForm({ chosen: on.has(uid) ? f.chosen.filter((x) => x !== uid) : [...f.chosen, uid] });
        const writable = this._writable();
        const when = (it) => {
          const d = fromYmd(it.date);
          const day = dayDiff(d, now) === 0 ? "hoje" : dayLabel(d, now, { long: false, cap: false });
          return `${it.every ? `a partir de ${day}` : day}${it.time ? ` às ${it.time}` : ""}`;
        };
        return html`
          ${this._sheetHead(p.name, () => this._setForm({ step: "pick", preview: null, error: null }), "list-checks")}
          <p class="sheet-note top">Cada tarefa marcada vira uma <b>Rotina da casa</b>.${p.canDelete ? " Depois, ela sai do ResolvIA." : ""}</p>
          ${p.items.length
            ? html`<div class="bring-list">
                ${p.items.map(
                  (it) => html`<button class="bring-row ${on.has(it.uid) ? "" : "off"}" role="checkbox" aria-checked=${on.has(it.uid) ? "true" : "false"} @click=${() => toggle(it.uid)}>
                    <span class="chk sq ${on.has(it.uid) ? "on" : ""}">${on.has(it.uid) ? icon("check") : nothing}</span>
                    <span class="bring-tx"><b>${it.summary}</b><small>${[it.points > 0 ? `+${it.points}` : "", it.every ? `volta ${it.every > 365 ? plural(Math.round(it.every / 30), "mês", "meses") : plural(it.every, "dia", "dias")} depois de feita` : "só uma vez", when(it), it.exists ? "já existe uma rotina com esse nome" : "", it.anexos ? (it.anexos > 1 ? `os ${it.anexos} anexos não vão junto` : "o anexo não vai junto") : ""].filter(Boolean).join(" · ")}</small></span>
                  </button>`,
                )}
              </div>`
            : html`<p class="empty-line">Nenhuma tarefa para trazer nessa lista.</p>`}
          ${p.items.length > 1
            ? html`<div class="bring-all"><button class="text-btn" @click=${() => this._setForm({ chosen: f.chosen.length === p.items.length ? [] : p.items.map((i) => i.uid) })}>${f.chosen.length === p.items.length ? html`${icon("x")}<span>Desmarcar todas</span>` : html`${icon("check")}<span>Marcar todas</span>`}</button></div>`
            : nothing}
          ${writable.length > 1
            ? html`<div class="field"><span class="flabel">Calendário das rotinas</span>
                <div class="chip-row">${calOptions(this, writable).lista.map(({ c, label }) => html`<button class="pick list ${f.cal === c.id ? "on" : ""}" style=${calColor(this, c)} @click=${() => this._setForm({ cal: c.id })}><span class="dot"></span><span>${label}</span></button>`)}</div>
              </div>`
            : nothing}
          ${error}
          <div class="sheet-actions">
            <button class="btn primary" ?disabled=${!f.chosen.length || f.busy} @click=${() => this._bringRun()}>${icon("download")}${f.busy ? "Trazendo…" : f.chosen.length ? `Trazer ${plural(f.chosen.length, "tarefa", "tarefas")}` : "Nenhuma marcada"}</button>
          </div>`;
      }
      const lists = this._todosAll().lists.filter((l) => !l.unavailable);
      return html`
        ${this._sheetHead("Trazer do ResolvIA")}
        <p class="sheet-note top">Escolha a lista.</p>
        <div class="bring-lists">
          ${lists.map(
            (l) => html`<button class="row" @click=${() => this._bringLoad(l.id)}>
              <span class="tile" style=${colorVars(this._listColor(l), this._dark)}>${icon("list-checks")}</span>
              <span class="grow"><div class="label">${l.name}</div><div class="hint">${plural(l.open, "tarefa pendente", "tarefas pendentes")}</div></span>
              ${icon("chevron-right")}
            </button>`,
          )}
        </div>
        ${error}`;
    }
  };
