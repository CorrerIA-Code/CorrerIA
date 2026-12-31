// A lista: Nova lista, Personalizar, de quem é e arrastar os itens para mudar a ordem. Mixed into <resolvia-panel>.
import { html, nothing } from "../../vendor/lit-all.min.js";
import { colorPicker } from "../shared/look.js";
import { PALETTE, colorById, colorVars, fold, guessIcon, LIST_ICONS, ICON_NAMES, NO_COLOR, keyOf } from "../helpers/util.js";
import { icon } from "../helpers/icon.js";

export const EditList = (Base) => class extends Base {
  /**
   * A janela Nova lista (o Nome e a Cor; a nova vem com a cor menos usada), que cria a Lista de tarefas local pelo servidor. Só para quem administra
   * o Home Assistant e com o servidor do app (sem ele, a janela não abre e a janela sozinha diz o porquê).
   */
  _openNewList() {
    if (!this._canNewList() || !this._prefsRemote) return;
    this._openSheet("lista", { name: "", color: this._leastUsedColor() });
  }

  /** The color of the Personalizar form: Sem cor, the one chosen, or (Padrão) the list's automatic one. */
  _formColor(f, l) {
    return f.color === "sem" ? NO_COLOR : colorById(f.color) || l.autoColor || l.color;
  }

  /** Opções › Exibição › De quem é (off unless turned on): each list can be of a person. */
  _ownersOn() {
    return this._app("owners_on", false) === true;
  }

  _openCustomize(list) {
    const now = {
      name: list.name === list.origName ? "" : list.name,
      color: list.colorId,
      icon: list.iconPref,
      hidden: list.hidden,
      deadlines: !list.datesInfo,
      owner: list.owner || "",
    };
    this._openSheet("customize", { listId: list.id, ...now, de: now }); // de: como estava ao abrir (o Salvar manda só o que a pessoa mudou)
    if (this._people === undefined) this._loadPeople();
  }

  // ------------------------------------------------------------ drag to reorder

  _dragStart(ev, list, item) {
    if (ev.pointerType === "mouse" && ev.button !== 0) return;
    const handle = ev.currentTarget;
    const row = handle.closest(".item");
    const container = row.parentElement;
    const rows = [...container.querySelectorAll(":scope > .item[data-drag]")];
    const index = rows.indexOf(row);
    if (index < 0) return;
    const commit = (to) => this._commitMove(list, item, rows.map((r) => r.dataset.key), index, to, container.classList.contains("list-grp"));
    // o Alt com as setas (accessibility.js): uma posição, sem arrastar
    if (ev.type === "row-move") {
      if (rows[index + ev.detail.step]) commit(index + ev.detail.step);
      return;
    }
    ev.preventDefault();
    const scroller = this.renderRoot.querySelector("main");
    const rects = rows.map((r) => r.getBoundingClientRect());
    const startScroll = scroller.scrollTop;
    const mids = rects.map((r) => r.top + r.height / 2 + startScroll);
    const height = rects[index].height;
    // No computador, os itens em duas colunas: o item anda nas duas direções, e cada um que abre espaço vai para o lugar do vizinho
    const grid = new Set(rects.map((r) => Math.round(r.left))).size > 1;
    const st = { y: ev.clientY, x: ev.clientX, target: index, raf: 0, lastY: ev.clientY, lastX: ev.clientX };
    try {
      handle.setPointerCapture(ev.pointerId);
    } catch {
      /* ignore */
    }
    row.classList.add("dragging");
    rows.forEach((r, i) => i !== index && r.classList.add("shifting"));
    this._haptic("selection");

    const layout = () => {
      const delta = st.lastY - st.y + (scroller.scrollTop - startScroll);
      const dx = grid ? st.lastX - st.x : 0;
      row.style.transform = grid ? `translate(${dx}px, ${delta}px)` : `translateY(${delta}px)`;
      let t = 0;
      if (grid) {
        // o lugar mais perto do meio do item
        const cx = rects[index].left + rects[index].width / 2 + dx;
        const cy = mids[index] + delta;
        let best = Infinity;
        rects.forEach((r, i) => {
          const d = Math.hypot(r.left + r.width / 2 - cx, mids[i] - cy);
          if (d < best) [best, t] = [d, i];
        });
      } else {
        const center = mids[index] + delta;
        for (let i = 0; i < rows.length; i++) if (i !== index && mids[i] < center) t++;
      }
      if (t !== st.target) {
        st.target = t;
        this._haptic("selection");
      }
      rows.forEach((r, i) => {
        if (i === index) return;
        const goes = index < t && i > index && i <= t ? -1 : t < index && i >= t && i < index ? 1 : 0;
        if (!goes) r.style.transform = "";
        else if (grid) r.style.transform = `translate(${rects[i + goes].left - rects[i].left}px, ${rects[i + goes].top - rects[i].top}px)`;
        else r.style.transform = `translateY(${goes * height}px)`;
      });
    };
    const autoScroll = () => {
      const box = scroller.getBoundingClientRect();
      const edge = 70;
      let dy = 0;
      if (st.lastY < box.top + edge) dy = -Math.ceil((box.top + edge - st.lastY) / 6);
      else if (st.lastY > box.bottom - edge) dy = Math.ceil((st.lastY - (box.bottom - edge)) / 6);
      if (dy) {
        scroller.scrollTop += dy;
        layout();
      }
      st.raf = requestAnimationFrame(autoScroll);
    };
    st.raf = requestAnimationFrame(autoScroll);

    const move = (e) => {
      st.lastY = e.clientY;
      st.lastX = e.clientX;
      layout();
    };
    const end = () => {
      cancelAnimationFrame(st.raf);
      handle.removeEventListener("pointermove", move);
      handle.removeEventListener("pointerup", end);
      handle.removeEventListener("pointercancel", end);
      rows.forEach((r) => {
        r.classList.remove("shifting", "dragging");
        r.style.transform = "";
      });
      if (st.target !== index) commit(st.target);
    };
    handle.addEventListener("pointermove", move);
    handle.addEventListener("pointerup", end);
    handle.addEventListener("pointercancel", end);
  }

  async _commitMove(list, item, keys, from, to, inGroup = false) {
    const order = keys.slice();
    const [moved] = order.splice(from, 1);
    order.splice(to, 0, moved);
    // Optimistic reorder of the full list (completed items keep their spots).
    const items = list.items.slice();
    const curIdx = items.findIndex((i) => keyOf(i) === moved);
    const [obj] = items.splice(curIdx, 1);
    // Inside a group, the first place is right before the one that was first (the list goes on above it)
    let previous = to === 0 ? undefined : order[to - 1];
    if (inGroup && to === 0 && order.length > 1) {
      const at = items.findIndex((i) => keyOf(i) === order[1]);
      previous = at > 0 ? keyOf(items[at - 1]) : undefined;
    }
    const prevIdx = previous ? items.findIndex((i) => keyOf(i) === previous) : -1;
    items.splice(prevIdx + 1, 0, obj);
    this._setItems(list.id, items);
    const msg = { type: "todo/item/move", entity_id: list.id, uid: moved };
    if (previous) msg.previous_uid = previous;
    try {
      await this.hass.callWS(msg);
    } catch {
      this._setItems(list.id, list.items);
      this._showToast("Não deu para reordenar esta lista");
    }
  }

  /**
   * A janela Nova lista do app (o Nome e a Cor, a do Adicionar do CorrerIA); sem o servidor do app, o Adicionar integração › Lista de tarefas local
   * do Home Assistant.
   */
  _newList() {
    if (this._prefsRemote) return this._openNewList();
    this._openInHA("/config/integrations/dashboard/add?domain=local_todo");
  }

  _renderNewList() {
    if (!this._canNewList()) return nothing;
    return html`<div class="btn-row sec-actions new-end"><button class="btn new-button" @click=${() => this._newList()}>${icon("plus")}Nova lista</button></div>`;
  }

  /** A janela Nova lista (o Adicionar do CorrerIA e o /novo/lista): o Nome e a Cor, como a de uma categoria. */
  _renderNewListForm() {
    const f = this._form;
    return html`
      <div class="sheet-head">
        <h3 class="display">${icon("plus", "sh-ic")}Nova lista</h3>
        <button class="icon-btn" tabindex="-1" @click=${() => this._requestClose()} aria-label="Fechar">${icon("x")}</button>
      </div>
      <label class="field">
        <span class="flabel">${icon("pencil", "lbl-ic")}Nome</span>
        <textarea rows="1" data-obrigatorio="name" aria-required="true" aria-invalid=${this._missing === "name" ? "true" : "false"} aria-describedby="missing-name" .value=${f.name} @input=${(e) => ((this._missing = ""), this._setForm({ name: e.target.value }))} @keydown=${(e) => e.key === "Enter" && !e.shiftKey && !e.isComposing && e.keyCode !== 229 && (e.preventDefault(), this._saveNewList())} placeholder="Nome da lista"></textarea>
        ${this._whatIsMissing("name", "Escreva o nome da lista.")}
      </label>
      <div class="field">
        <span class="flabel">${icon("palette", "lbl-ic")}Cor</span>
        ${colorPicker({ palette: PALETTE, value: f.color, rotulo: "Cor", onPick: (id) => this._setForm({ color: id }) })}
      </div>
      ${this._noticeSave(f)}
      <div class="sheet-actions">
        <button class="btn outline other" ?disabled=${!!f.busy} @click=${() => this._saveNewList(true)}>${this._icSave(f, "outro", "plus")}Adicionar e abrir outro</button>
        <button class="btn primary" ?disabled=${!!f.busy} @click=${() => this._saveNewList()}>${this._icSave(f, "salvar", "plus")}Adicionar</button>
      </div>
    `;
  }

  _renderCustomize() {
    const f = this._form;
    const l = this._list(f.listId);
    if (!l) return nothing;
    const color = this._formColor(f, l);
    const ic = f.icon === "sem" ? null : f.icon || guessIcon(`${l.origName} ${l.group || ""} ${l.id}`);
    // Sem o cartão de cima; a cor escolhida aparecia no ícone do título (a janela fica com a cor do app; a cor escolhida, nas amostras e nos ícones)
    return html`
      <div class="sheet-head">
        <h3 class="display">${icon("sliders-horizontal", "sh-ic")}Personalizar</h3>
        <button class="icon-btn" tabindex="-1" @click=${() => this._requestClose()} aria-label="Fechar">${icon("x")}</button>
      </div>
      <label class="field">
        <span class="flabel">${icon("pencil", "lbl-ic")}Nome</span>
        <textarea rows="1" .value=${f.name} placeholder=${l.origName} @input=${(e) => this._setForm({ name: e.target.value })} @keydown=${(e) => e.key === "Enter" && !e.shiftKey && !e.isComposing && e.keyCode !== 229 && e.preventDefault()}></textarea>
      </label>
      <div class="field">
        <span class="flabel">${icon("palette", "lbl-ic")}Cor</span>
        <div class="chip-row grid"><button type="button" class="pick ${color.none ? "on" : ""}" aria-pressed=${color.none ? "true" : "false"} @click=${() => this._setForm({ color: "sem" })}>${icon("ban")}<span>Sem cor</span></button></div>
        ${colorPicker({ palette: PALETTE, value: color.none ? "" : color.id, rotulo: "Cor", onPick: (id) => this._setForm({ color: id }) })}
      </div>
      <div class="field">
        <span class="flabel">${icon("blocks", "lbl-ic")}Ícone</span>
        <div class="icon-grid" style=${colorVars(color, this._dark)}>
          <button class="ig none ${ic ? "" : "on"}" aria-label="Sem ícone" title="Sem ícone" @click=${() => this._setForm({ icon: "sem" })}>${icon("ban")}</button>
          ${LIST_ICONS.map((n) => html`<button class="ig ${ic === n ? "on" : ""}" aria-label=${ICON_NAMES[n] || n} title=${ICON_NAMES[n] || n} @click=${() => this._setForm({ icon: n })}>${icon(n)}</button>`)}
        </div>
      </div>
      ${this._renderOwnerPick(f)}
      <div class="field" data-f="opcoes">
        <span class="flabel">${icon("toggle-right", "lbl-ic")}Opções</span>
        <div class="opt-rows">
      <div class="row">
        <div class="grow">
          <div class="label">${icon("eye", "lbl-ic")}Mostrar a lista</div>
          ${'' }
          <div class="hint" style="white-space:normal">Aparece no Agora, nas Tarefas e na barra lateral.</div>
        </div>
        <label class="switch"><input type="checkbox" switch role="switch" .checked=${!f.hidden} @change=${(e) => this._setForm({ hidden: !e.target.checked })} aria-label="Mostrar a lista" /><span class="track"></span></label>
      </div>
      ${!this._dueOn()
        ? nothing
        : l.canDue
        ? html`<div class="row">
            <div class="grow">
              <div class="label">${icon("calendar-clock", "lbl-ic")}Controlar prazos</div>
              <div class="hint" style="white-space:normal">O que vence fica vermelho e aparece no Agora.</div>
            </div>
            <label class="switch"><input type="checkbox" switch role="switch" .checked=${f.deadlines} @change=${(e) => this._setForm({ deadlines: e.target.checked })} aria-label="Controlar prazos" /><span class="track"></span></label>
          </div>`
        : l.hasDates
          ? html`<p class="sheet-note with-icon">${icon("info")}<span>Esta lista não aceita prazo. A data que aparece veio de fora e é só para você ver.</span></p>`
          : nothing}
        </div>
      </div>
      ${this._noticeSave(f)}
      <div class="sheet-actions">
        <button class="btn outline" @click=${() => this._setForm({ name: "", color: null, icon: null, hidden: false, deadlines: l.canDue, owner: "" })}>${icon("rotate-ccw")}Padrão</button>
        <button class="btn primary" ?disabled=${!!f.busy} @click=${() => this._saveCustomize()}>${this._icSave(f, "salvar", "check")}Salvar</button>
      </div>
    `;
  }

  /**
   * Personalizar › De quem é: Todos (the house) or one person. A list of a person: the alert of Prazos
   * goes only to their phone (said only when that alert is on), and the CronologIA shows it only to them. A name that is no longer a person
   * of the house stays as a choice, so it isn't lost.
   */
  _renderOwnerPick(f) {
    if (!this._ownersOn()) return nothing;
    const people = this._people || [];
    const names = f.owner && !people.some((n) => fold(n) === fold(f.owner)) ? [...people, f.owner] : people;
    if (!names.length) return nothing;
    return html`<div class="field">
      <span class="flabel">${icon("user-round", "lbl-ic")}De quem é</span>
      <div class="chip-row grid owner-pick" role="radiogroup" aria-label="De quem é">
        ${["", ...names].map((n) => {
          const on = n ? fold(f.owner || "") === fold(n) : !f.owner;
          const color = n ? this._personColor(n) : ""; // A pessoa na cor dela (a da CronologIA), com o pontinho
          return html`<button class="pick ${color ? "list" : ""} ${on ? "on" : ""}" style=${color} role="radio" aria-checked=${on ? "true" : "false"} @click=${() => this._setForm({ owner: n })}>${color ? html`<span class="dot"></span>` : icon(n ? "user-round" : "users")}<span>${n || "Todos"}</span></button>`;
        })}
      </div>
      ${'' /* Sem o aviso */}
    </div>`;
  }
};
