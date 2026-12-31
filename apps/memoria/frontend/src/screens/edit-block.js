// A janela do bloco e a da categoria: criar, mudar, arquivar e apagar. Mixed into <memoria-app>.
import { html, nothing, repeat } from "../../vendor/lit-all.min.js";
import { PASSWORD_GOES } from "./wifi.js";
import { colorPicker } from "../shared/look.js";
import { renderEquipPicker } from "../shared/equip-picker.js";
import { whereOf, whereGoes } from "../core/where.js";
import { PALETTE, colorById, colorVars, local, plural, clip, enterKey, failedMsg } from "../helpers/util.js";
import { freeColor } from "../../../rootfs/app/helpers/writing.js";
import { icon } from "../helpers/icon.js";
import { PERIODS, PAPERS, periodTimes, normTime, sameName, ownerName } from "../../../rootfs/app/services/schedule.js";
import { SHELF_KEY } from "../core/keys.js";
import { typedTime } from "../core/labels.js";
import { NAME } from "../../../rootfs/app/shared/text-sizes.js";
import { dueOf, idleOf } from "../../../rootfs/app/services/block-days.js";

const PAPER_LABEL = { pautado: "Pautado", quadriculado: "Quadriculado", pontilhado: "Pontilhado", liso: "Liso" };
const TIME_LIKE = "Escreva o horário, como 07:10";
const pad2 = (n) => String(n).padStart(2, "0");

const manyDays = (n) => (n % 365 ? `${n} dias` : n === 365 ? "1 ano" : `${n / 365} anos`);
/** Um campo de dias, com o valor de agora entre as escolhas mesmo quando veio da Conversa. */
const daysField = (id, ic, label, choices, value, onPick, hint = "") => html`<div class="field" id=${id}>
  <span class="flabel">${icon(ic, "lbl-ic")}${label}</span>
  <select class="select" aria-label=${label} @change=${(e) => onPick(Number(e.target.value))}>
    ${[...new Set([...choices, value])].sort((a, b) => a - b).map((n) => html`<option value=${n} ?selected=${n === value}>${manyDays(n)}</option>`)}
  </select>
  ${hint ? html`<p class="field-hint">${icon("info")}<span>${hint}</span></p>` : nothing}
</div>`;

export const EditBlock = (Base) => class extends Base {
  // ------------------------------------------------------------ blocks & settings

  _openBlockSheet(block, pre = {}) {
    const b = block || null;
    const cat = this._cat(this._shelfCat());
    this._tpTyping = "";
    this._openSheet("block", {
      id: b ? b.id : null,
      de: b, // Como o bloco estava ao abrir (o Salvar manda só o que mudou)
      name: b ? b.name : pre.name || "",
      color: b ? b.color : freeColor(this._data.blocks, PALETTE.map((c) => c.id), "lilas"),
      paper: b ? b.paper : "pautado",
      periods: b ? [...(b.periods || [])] : [],
      times: b ? [...(b.times || [])] : [],
      dur: b ? b.dur || 0 : 0,
      // a new block from Blocos filtered by a category goes into it
      category: b ? b.category || "" : cat && !cat.inactive ? cat.id : "",
      // De quem é: "" = Todos. De Blocos com uma pessoa escolhida no Filtros, dela
      owner: b ? b.owner || "" : this._newOwner(),
      so: !!(b && b.so), // A chave Só eu vejo
      archived: !!(b && b.archived), // A chave Arquivar das Opções
      cardapio: !!(b && b.cardapio), // A chave Cardápio da semana das Opções
      parado: idleOf(b), // Parado depois de, em dias
      vence: dueOf(b), // Receitas do que vence em, em dias
      nbAuto: !!(b && b.nb_auto), // Mandar de novo quando mudar (o Gemini Notebook)
      nb: !!b && (b.nb === true || b.nb_auto === true), // A opção Gemini Notebook (os de antes: ligada com o nb_auto)
      // Os cômodos e os equipamentos do InventarIA (eqQ e eqAdding são da tela: a busca e o Outro equipamento)
      rooms: b ? [...(b.rooms || [])] : [],
      equips: b ? [...(b.equips || [])] : [...(pre.equips || [])], // O equipamento da ficha do InventarIA
      eqQ: "",
      eqAdding: false,
    });
    this._loadPeople();
    if (!b) this._cursorNo(".sheet input[type=text]");
  }

  /**
   * The cursor in a field, once the window is drawn. Who is already in another field of that window stays there: on a slow machine this can come
   * late, and what the person typed went to the wrong field.
   */
  _cursorNo(selector) {
    this.updateComplete.then(() => {
      const field = this.renderRoot.querySelector(selector), at = this.renderRoot.activeElement;
      if (!field || (at && at !== field && at.matches("input, textarea, select") && at.closest(".sheet") === field.closest(".sheet"))) return;
      field.focus();
    });
  }

  /**
   * extra: {archived: true|false}; the Arquivar of Opções goes in it when it changed. outro: o bloco novo é criado e a janela fica aberta, limpa,
   * com a mesma categoria, de quem é e o papel (sem fechar: nenhuma entrada nova no histórico; a folha do bloco não abre).
   */
  async _saveBlockSheet(extra = {}, other = false) {
    // salvando: o Enter de novo, o F4 ou outro toque no botão não criam o bloco (e a categoria nova) em dobro
    if (this._form.busy || (this._tpTyping && !this._typedGoes())) return;
    const f = this._form;
    const dialog = this._stores; // A resposta que demora e acha outra janela aberta não fecha nem muda essa outra
    // O que mudou é contado desde que a janela abriu: o que outra pessoa mudou no meio, nos ajustes do mesmo bloco, fica
    const src = f.de || this._block(f.id) || {};
    if (f.id && !("archived" in extra) && !!f.archived !== !!src.archived) extra = { ...extra, archived: !!f.archived };
    // A opção Gemini Notebook (desligada, sai também o Mandar de novo quando mudar); ligada agora, manda depois de salvar
    if (!!f.so !== !!src.so) extra = { ...extra, so: !!f.so };
    if (f.id && !!f.cardapio !== !!src.cardapio) extra = { ...extra, cardapio: !!f.cardapio };
    if (f.id && f.parado && f.parado !== idleOf(src)) extra = { ...extra, parado: f.parado };
    if (f.id && f.vence && f.vence !== dueOf(src)) extra = { ...extra, vence: f.vence };
    const nbBefore = !!f.id && (src.nb === true || src.nb_auto === true);
    const nbTurnedOn = !!f.id && !!f.nb && !nbBefore;
    if (f.id && !!f.nb !== nbBefore) extra = { ...extra, nb: !!f.nb };
    if (f.id && f.nb && !!f.nbAuto !== !!src.nb_auto) extra = { ...extra, nb_auto: !!f.nbAuto };
    const block = {
      name: (f.name || "").trim() || "Novo bloco",
      color: f.color,
      paper: f.paper,
      periods: f.periods,
      times: f.times,
      dur: f.periods.length || f.times.length ? f.dur || 0 : 0,
      category: f.category || "",
      owner: ownerName(f.owner || ""),
      // Só com a opção ligada (desligada, o que o bloco tinha fica)
      ...(this._roomsOn() && this._invRooms().length ? { rooms: f.rooms || [] } : {}),
      ...(this._equipsOn() && this._invItems().length ? { equips: f.equips || [] } : {}),
      ...extra,
    };
    if (f.id) block.id = f.id;
    this._setForm({ busy: true });
    try {
      const nothingVal = (v) => !v || v.length === 0;
      if (f.id && f.de) for (const k of Object.keys(block)) if (k !== "id" && (JSON.stringify(block[k]) === JSON.stringify(src[k]) || (nothingVal(block[k]) && nothingVal(src[k])))) delete block[k];
      const saved = await this.api.saveBlock(block);
      if (this._stores !== dialog) return this._onEvent({ kind: "block", block: saved });
      if (other && !f.id) {
        this._onEvent({ kind: "block", block: saved });
        this._openBlockSheet(null);
        this._form = { ...this._form, category: block.category, owner: f.owner || "", paper: f.paper };
        this._openedOther(saved.name);
        return;
      }
      // O bloco novo da Nova folha de um equipamento segue para a folha (o aviso salvo vem depois, da folha)
      const j = this._janelaEst, follow = !f.id && !!this.janela && !!j && j.depois === "folha";
      if (follow) j.trocando = true;
      else this._dialogSaved(saved.name); // No modo janela, o aviso salvo antes de fechar
      await this._closeSheet();
      this._onEvent({ kind: "block", block: saved });
      this._haptic("success");
      if ("archived" in extra) this._afterArchive(saved, !!extra.archived);
      else if (!f.id) {
        if (follow) {
          j.depois = null;
          await this._openNew("pick", saved.id);
          j.trocando = false;
        } else if (!this.janela) this._openPage(saved.id, "new");
      } else this._showToast("Bloco salvo");
      if (nbTurnedOn) await this._nbSend(saved.id);
    } catch (err) {
      if (err.code === "largado") return;
      if (this._sheet === "block" && this._stores === dialog) this._setForm({ busy: false });
      this._showToast(failedMsg("Não consegui salvar o bloco", err));
    }
  }

  /**
   * Arquivar bloco (nothing is deleted): it leaves Agora, the shelf, Nova and Buscar and waits under Arquivados, at
   * the end of Blocos. From its own screen, back to Blocos; Desfazer brings it back.
   */
  _afterArchive(block, on) {
    if (!on) return this._showToast("Bloco de volta aos blocos");
    const v = this._view();
    if (v.name === "block" && v.id === block.id) this._go("/blocos", true);
    this._showToast("Bloco arquivado", { label: "Desfazer", run: () => this._setArchived(block, false) });
  }

  /** Arquivar / Desarquivar without the sheet (Desarquivar on the block's screen, Desfazer). */
  async _setArchived(block, on) {
    try {
      const saved = await this.api.saveBlock({ id: block.id, archived: on });
      this._onEvent({ kind: "block", block: saved });
      this._haptic("success");
      this._afterArchive(saved, on);
    } catch (err) {
      this._showToast(`Não consegui ${on ? "arquivar" : "desarquivar"}: ${err.message}`);
    }
  }

  _confirmDeleteBlock() {
    const f = this._form;
    const b = this._block(f.id);
    if (!b) return;
    const n = this._pagesOf(b.id).length;
    const wifi = Object.fromEntries(this._pagesOf(b.id).filter((p) => this._wifiOf(p.id)).map((p) => [p.id, this._wifiOf(p.id)]));
    this._openConfirm({
      title: `Apagar “${clip(b.name, 24)}”?`,
      text: `${n > 1 ? `As ${n} folhas deste bloco também serão apagadas.` : n ? "A folha deste bloco também será apagada." : "Este bloco está vazio."}${Object.keys(wifi).length ? ` ${PASSWORD_GOES}` : ""}`,
      label: "Apagar bloco",
      danger: true,
      run: async () => {
        this._closeSheet();
        try {
          await Promise.all(this._pagesOf(b.id).map((p) => this._flushSave(p.id))); // o Desfazer traz também o que acabou de ser escrito
          await this.api.deleteBlock(b.id);
          this._removeBlock(b.id, true);
          this._showToast("Bloco apagado", { label: "Desfazer", run: () => this._undoDeleteBlock(b.id, wifi) }); // Como o da folha
        } catch (err) {
          this._showToast(`Não consegui apagar: ${err.message}`);
        }
      },
    });
  }

  async _undoDeleteBlock(id, wifi = {}) {
    try {
      this._onEvent({ kind: "block_restored", ...(await this.api.restoreBlock(id)) });
      this._restoreWifi(wifi);
      this._haptic("success");
      this._showToast("Bloco de volta aos blocos");
    } catch (err) {
      this._showToast(failedMsg("Não consegui desfazer", err));
    }
  }

  // ---------- Mais › Categorias

  /** The color for a new category: one not used yet by the others. */
  _freeCatColor() {
    return freeColor(this._cats(), PALETTE.map((c) => c.id), "grafite");
  }

  _openCategorySheet(cat) {
    this._openSheet("category", { id: cat ? cat.id : null, de: cat || null, name: cat ? cat.name : "", color: cat ? cat.color : this._freeCatColor(), inactive: !!(cat && cat.inactive) });
    if (!cat) this._cursorNo(".sheet input[type=text]");
  }

  _putCategory(c) {
    this._onEvent({ kind: "category", category: c });
  }

  async _saveCategorySheet(other = false) {
    const f = this._form;
    const name = (f.name || "").trim();
    if (f.busy) return;
    if (!name) return this._refuse("name");
    const dialog = this._stores;
    this._setForm({ busy: true });
    try {
      // só o que mudou desde que a janela abriu: o que outra pessoa mudou na mesma categoria enquanto isso fica
      const was = f.de && { name: f.de.name, color: f.de.color, inactive: !!f.de.inactive };
      const mine = Object.entries({ name, color: f.color, inactive: !!f.inactive });
      const saved = await this.api.saveCategory(was ? { id: f.id, ...Object.fromEntries(mine.filter(([k, v]) => v !== was[k])) } : { name, color: f.color });
      this._putCategory(saved);
      if (this._stores !== dialog) return;
      if (other && !f.id) {
        // A categoria nova gravada e a janela limpa, com a próxima cor livre
        this._openCategorySheet(null);
        this._openedOther(saved.name);
        return;
      }
      this._dialogSaved(saved.name);
      this._closeSheet();
      this._haptic("success");
      this._showToast(f.id ? "Categoria salva" : "Categoria criada");
    } catch (err) {
      if (err.code === "largado") return;
      if (this._sheet === "category" && this._stores === dialog) this._setForm({ busy: false });
      this._showToast(err.message);
    }
  }

  /**
   * Numa categoria em algum bloco (também arquivado), o Apagar a deixa inativa (o servidor decide; Categorias › Inativas); em nenhum, apaga de vez.
   */
  _confirmDeleteCategory() {
    const c = this._cat(this._form.id);
    if (!c) return;
    const n = this._data.blocks.filter((b) => b.category === c.id).length;
    this._openConfirm({
      title: n ? `Inativar “${clip(c.name, 24)}”?` : `Apagar “${clip(c.name, 24)}”?`,
      ...(n ? { icon: "eye-off" } : {}),
      text: n ? `Está em ${n === 1 ? "1 bloco" : `${n} blocos`}: vai para Inativas e sai da escolha dos blocos novos. Os blocos continuam na categoria.` : "Nenhum bloco usa esta categoria.",
      label: n ? "Inativar" : "Apagar categoria",
      danger: !n,
      run: async () => {
        this._closeSheet();
        try {
          const r = await this.api.deleteCategory(c.id);
          if (r && r.inativa) {
            this._putCategory(r.category);
            return this._showToast("Categoria inativa");
          }
          this._onEvent({ kind: "category_deleted", id: c.id });
          if (local.get(SHELF_KEY, "") === c.id) local.set(SHELF_KEY, "");
          this._showToast("Categoria apagada");
        } catch (err) {
          this._showToast(`Não consegui apagar: ${err.message}`);
        }
      },
    });
  }

  /**
   * Mais › Categorias: the categories of the blocks; tap one to change its name or color, or delete it. O cartão Ativas e, com alguma inativa, o
   * Inativas embaixo, fechado de início (o data-inicio-fechado); o Abrir tudo e o Fechar tudo dos dois ao lado do Procurar (sem a busca, na linha
   * fina).
   */
  _renderCategories() {
    const cats = this._cats();
    const blocks = this._blocks();
    const active = cats.filter((c) => !c.inactive && this._matches("cats", c.name));
    const inactiveList = cats.filter((c) => c.inactive && this._matches("cats", c.name));
    const searching = this._searching("cats");
    const hdr = (ic, title, n) => html`<div class="more-head"><span class="more-ic" aria-hidden="true">${icon(ic)}</span><h2>${title}</h2><small class="mh-count">${plural(n, "categoria", "categorias")}</small></div>`;
    const fold = html`<button type="button" class="fold-all-button" data-cabecas=".cats-panel > .more-head" data-escopo=".page" data-min="1" hidden></button>`;
    const row = (c) => {
      const mine = blocks.filter((b) => b.category === c.id);
      const arch = this._data.blocks.filter((b) => b.archived && b.category === c.id).length;
      const hint = [mine.length ? `${plural(mine.length, "bloco", "blocos")}: ${mine.map((b) => b.name).join(", ")}` : arch ? "" : "Nenhum bloco", arch ? plural(arch, "arquivado", "arquivados") : ""].filter(Boolean).join(" · ");
      return html`<button class="row cat-row" data-resultado style=${colorVars(colorById(c.color) || colorById("grafite"), this._dark)} @click=${() => this._openCategorySheet(c)}>
        <span class="tile">${icon("tag")}</span>
        <div class="grow"><div class="label">${c.name}</div><div class="hint">${hint}</div></div>
        ${icon("chevron-right", "chev")}
      </button>`;
    };
    return html`<section class="page">
      ${this._renderHead("Categorias", null, true)}
      ${cats.length > 1 ? this._searchField("cats", "Procurar categoria", !active.length && !inactiveList.length, fold) : cats.length ? html`<div class="fold-all-line">${fold}</div>` : nothing}
      ${active.length || !searching
        ? html`<section class="panel cats-panel" id="cats-ativas" data-results>
            ${cats.length ? hdr("tag", "Ativas", active.length) : nothing}
            ${cats.length
              ? active.length
                ? repeat(active, (c) => c.id, row)
                : html`<div class="row"><div class="hint">Nenhuma categoria ativa.</div></div>`
              : html`<div class="empty"><div class="emoji-icon">${icon("tag")}</div><h3>Agrupe os blocos</h3><p>Por exemplo Trabalho, Casa e Estudos. Em Blocos, filtre por categoria.</p></div>`}
            ${cats.length ? nothing : html`<div class="btn-row new-end"><button class="btn new-button new-cat" @click=${() => this._openCategorySheet(null)}>${icon("plus")}Nova categoria</button></div>`}
          </section>`
        : nothing}
      ${inactiveList.length
        ? html`<section class="panel cats-panel inactive ${searching ? "searching" : ""}" id="cats-inativas" data-inicio-fechado data-results>${hdr("eye-off", "Inativas", inactiveList.length)}${repeat(inactiveList, (c) => c.id, row)}</section>`
        : nothing}
    </section>`;
  }

  /**
   * A time in a box of choice in the look of the app: never the clock of the phone (nor AM/PM). Every half hour, plus the time it has when that is
   * another one; opens the sheet of select-sheet.js.
   */
  _timeSelect(value, label, onPick) {
    const cur = normTime(value) || "";
    const times = Array.from({ length: 48 }, (_, k) => `${pad2(k >> 1)}:${k % 2 ? "30" : "00"}`);
    if (cur && !times.includes(cur)) times.push(cur), times.sort();
    return html`<select class="select time-select" aria-label=${label} @change=${(e) => normTime(e.target.value) && onPick(normTime(e.target.value))}>
      ${times.map((t) => html`<option value=${t} ?selected=${t === cur}>${t}</option>`)}
    </select>`;
  }

  /** O Salvar com um horário digitado e ainda sem o ✓: ele entra junto; o que não é um horário, o aviso, e a janela fica. */
  _typedGoes() {
    if (!this._tpText) return true;
    const t = normTime(typedTime(this._tpText));
    if (!t) return void this._showToast(TIME_LIKE);
    this._tpTyping = "";
    this._setForm({ times: [...new Set([...(this._form.times || []), t])].sort() });
    return true;
  }

  /**
   * + Horário (a block, a sheet): the hour and then the minutes, each in the sheet of select-sheet.js, never the clock of the phone. The two boxes
   * stay hidden; they start on nothing, so any choice counts.
   */
  _timePicker(onPick, label = "Horário") {
    const boxes = (el) => el.closest(".add-time-wrap").querySelectorAll("select");
    const open = (ev) => {
      const [h, m] = boxes(ev.currentTarget);
      h.value = "";
      m.value = "";
      this._tpHour = "";
      if (window.__selectSheet && window.__selectSheet.open) window.__selectSheet.open(h);
    };
    const hour = this._tpHour || "00";
    // Na janela da Hora, Digitar o horário: um campo de números no lugar do botão (07:10, 7h10, 0710), sem o relógio do celular; o ✓ ou o Enter põe
    if (this._tpTyping === label) {
      const put = (input) => {
        const t = normTime(typedTime(input.value));
        if (!t) {
          this._showToast(TIME_LIKE);
          input.focus();
          return;
        }
        this._tpTyping = "";
        this.requestUpdate();
        onPick(t);
      };
      return html`<span class="add-time-wrap"><span class="tp-typing">
        <input class="tp-input" type="text" inputmode="numeric" maxlength="5" placeholder="07:10" aria-label="Horário" enterkeyhint="done"
          @input=${(e) => (this._tpText = e.target.value = typedTime(e.target.value))}
          @keydown=${(e) => {
            if (enterKey(e)) {
              e.preventDefault();
              put(e.target);
            } else if (e.key === "Escape") {
              this._tpTyping = "";
              this.requestUpdate();
            }
          }} />
        <button class="icon-btn tp-ok" aria-label="Pôr o horário" @click=${(e) => put(e.currentTarget.parentElement.querySelector("input"))}>${icon("check")}</button>
        <button class="icon-btn tp-x" aria-label="Cancelar" @click=${() => ((this._tpTyping = ""), this.requestUpdate())}>${icon("x")}</button>
      </span></span>`;
    }
    return html`<span class="add-time-wrap"><button class="pick add-time" @click=${open}>${icon("plus")}<span>${label}</span></button>
      <select class="tp-box" tabindex="-1" aria-label="Hora" @change=${(e) => {
        if (e.target.value === "digitar") {
          e.target.value = "";
          this._tpTyping = label;
          this._tpText = "";
          this.requestUpdate();
          this._cursorNo(".tp-input");
          return;
        }
        this._tpHour = e.target.value;
        this.requestUpdate();
        const m = boxes(e.target)[1];
        // the minutes of that hour, then the second sheet
        this.updateComplete.then(() => window.__selectSheet && window.__selectSheet.open(m));
      }}><option value="" hidden selected></option><option value="digitar">Digitar o horário</option>${Array.from({ length: 24 }, (_, k) => html`<option value=${pad2(k)}>${pad2(k)}h</option>`)}</select>
      <select class="tp-box" tabindex="-1" aria-label="Minutos" @change=${(e) => {
        const t = normTime(`${this._tpHour}:${e.target.value}`);
        const [h, m] = boxes(e.target);
        h.value = "";
        m.value = "";
        if (t) onPick(t);
      }}><option value="" hidden selected></option>${Array.from({ length: 12 }, (_, k) => html`<option value=${pad2(k * 5)}>${hour}:${pad2(k * 5)}</option>`)}</select>
    </span>`;
  }

  _renderBlockSheet() {
    const f = this._form;
    const periods = periodTimes(this._data);
    const toggle = (id) => this._setForm({ periods: f.periods.includes(id) ? f.periods.filter((p) => p !== id) : [...f.periods, id] });
    return html`
      ${this._sheetHead(f.id ? "Ajustes do bloco" : "Novo bloco")}
      <label class="field">
        <span class="flabel">${icon("pencil", "lbl-ic")}Nome</span>
        <input type="text" maxlength="${NAME}" .value=${f.name} placeholder="Ex.: Diário, Treino, Trabalho" @input=${(e) => this._setForm({ name: e.target.value })} @keydown=${(e) => enterKey(e) && this._saveBlockSheet()} />
      </label>
      ${/* Sem a Nova; as categorias nascem em Mais › Categorias */ this._catsOn() && this._cats().some((c) => !c.inactive || c.id === f.category) ? html`<div class="field">
        <span class="flabel">${icon("tag", "lbl-ic")}Categoria</span>
        <div class="chip-row grid cat-pick">
          <button class="pick ${!f.category ? "on" : ""}" @click=${() => this._setForm({ category: "" })}>${icon("x")}<span>Sem categoria</span></button>
          ${this._cats().filter((c) => !c.inactive || c.id === f.category).map(
            (c) => html`<button class="pick list ${f.category === c.id ? "on" : ""}" style=${colorVars(colorById(c.color) || colorById("grafite"), this._dark)} @click=${() => this._setForm({ category: c.id })}><span class="dot"></span><span>${c.name}</span></button>`,
          )}
        </div>
      </div>` : nothing}
      ${this._ownersOn() || f.so ? this._renderOwnerPick(f) : nothing}
      ${this._renderInvFields(f)}
      <div class="field">
        <span class="flabel">${icon("palette", "lbl-ic")}Cor da capa</span>
        ${colorPicker({ palette: PALETTE, value: f.color, rotulo: "Cor da capa", onPick: (id) => this._setForm({ color: id }) })}
      </div>
      <div class="field">
        <span class="flabel">${icon("notebook-text", "lbl-ic")}Folha</span>
        <div class="papers">
          ${PAPERS.map((p) => html`<button class="paper-opt ${f.paper === p ? "on" : ""}" @click=${() => this._setForm({ paper: p })}><span class="sw-paper ${p}"></span>${PAPER_LABEL[p]}</button>`)}
        </div>
      </div>
      <div class="field" data-vazio="Nunca">
        <span class="flabel">${icon("clock", "lbl-ic")}Quando abrir sozinho</span>
        <div class="chip-row grid periods-pick">
          ${PERIODS.map(
            (p) => html`<button class="pick ${f.periods.includes(p.id) ? "on" : ""}" aria-pressed=${f.periods.includes(p.id) ? "true" : "false"} @click=${() => toggle(p.id)}>${icon(p.icon)}<span>${p.label}</span><small class="pick-sub">${periods[p.id]}</small></button>`,
          )}
        </div>
        <div class="time-list">
          ${f.times.map(
            (t) => html`<span class="time-chip">${t}<button aria-label="Tirar ${t}" @click=${() => this._setForm({ times: f.times.filter((x) => x !== t) })}>${icon("x")}</button></span>`,
          )}
          ${this._timePicker((t) => this._setForm({ times: [...new Set([...f.times, t])].sort() }), f.times.length ? "Outro horário" : "Horário exato")}
        </div>
      </div>
      ${f.periods.length || f.times.length ? this._durPick(f.dur || 0, (d) => this._setForm({ dur: d })) : nothing}
      ${'' /* A chave Arquivar no campo Opções, com a frase do que faz; vale ao Salvar */}
      ${f.id
        ? html`<div class="field block-opts">
            <span class="flabel">${icon("toggle-right", "lbl-ic")}Opções</span>
            <div class="opt-rows">
              <div class="row">
                <div class="grow">
                  <div class="label">${icon("archive", "lbl-ic")}Arquivar</div>
                  <div class="hint">Fica em Arquivados, no fim de Blocos, e não abre sozinho. Nada é apagado.</div>
                </div>
                <label class="switch"><input type="checkbox" switch role="switch" .checked=${!!f.archived} @change=${(e) => this._setForm({ archived: e.target.checked })} aria-label="Arquivar" /><span class="track"></span></label>
              </div>
              <div class="row">
                <div class="grow">
                  <div class="label">${icon("utensils", "lbl-ic")}Cardápio da semana</div>
                  <div class="hint">Escolha o que vai em cada dia. O Agora e a Tela cheia mostram o de hoje.</div>
                </div>
                <label class="switch"><input type="checkbox" switch role="switch" .checked=${!!f.cardapio} @change=${(e) => this._setForm({ cardapio: e.target.checked })} aria-label="Cardápio da semana" /><span class="track"></span></label>
              </div>
              ${this._nbOn() && !f.so ? this._renderNotebookRows(f) : nothing}
            </div>
          </div>
          ${f.cardapio && (this._rooms || {}).encontrado ? daysField("use-days", "hourglass", "Receitas do que vence em", [3, 7, 14, 30, 60], f.vence, (n) => this._setForm({ vence: n })) : nothing}
          ${daysField("idle-days", "calendar-clock", "Parado depois de", [7, 15, 30, 60, 90, 180, 365, 730], f.parado, (n) => this._setForm({ parado: n }), "Sem ninguém escrever por esse tempo, o bloco entra em Blocos parados, nos Gráficos.")}`
        : nothing}
      <div class="sheet-actions">
        ${f.id ? html`<button class="btn danger" @click=${() => this._confirmDeleteBlock()} aria-label="Apagar bloco">${icon("trash")}</button>` : nothing}
        ${f.id || (this._janelaEst && this._janelaEst.depois === "folha")
          ? nothing
          : html`<button class="btn outline other" ?disabled=${f.busy} @click=${() => this._saveBlockSheet({}, true)}>${icon("plus")}Adicionar e abrir outro</button>`}
        <button class="btn primary" ?disabled=${f.busy} @click=${() => this._saveBlockSheet()}>${icon(f.id ? "check" : "plus")}${f.id ? "Salvar" : "Adicionar"}</button>
      </div>
    `;
  }

  /**
   * No Ajustes do bloco, o Cômodo (Nenhum, Todos e um botão por cômodo, como no ResolvIA) e o Equipamento (a escolha com busca do ResolvIA e da
   * CronologIA, o equip-picker.js; até 10), cada um só com a opção ligada e o InventarIA lido. Com a área Bens do InventarIA, antes deles o **Onde**
   * (Nenhum, Casa ou Bens; o where.js): Casa mostra os cômodos e os equipamentos da casa; Bens, só os bens (o bloco fica com o cômodo da área Bens);
   * Nenhum, nada.
   */
  _renderInvFields(f) {
    const roomsOn = this._roomsOn();
    const all = roomsOn || this._equipsOn() ? this._invRooms() : [];
    const allItems = this._equipsOn() ? this._invItems() : [];
    if (!(roomsOn && all.length) && !allItems.length) return nothing;
    const equips = f.equips || [];
    const o = whereOf({ rooms: all, items: allItems, sel: f.rooms || [], eqs: equips, where: f.where || "" });
    const rooms = roomsOn ? o.rooms : [];
    const items = o.items;
    const sel = (f.rooms || []).filter((id) => id !== o.bensId);
    const opt = (id, ic, label) =>
      html`<button class=${o.now === id ? "on" : ""} aria-pressed=${o.now === id ? "true" : "false"} @click=${() => o.now !== id && this._setForm(whereGoes(id, { bensId: o.bensId, items: allItems, eqs: equips }))}>${icon(ic)}<span>${label}</span></button>`;
    const whereField = o.bensId
      ? html`<div class="field where-field" data-chave="Onde">
          <span class="flabel">${icon("map-pin", "lbl-ic")}Onde</span>
          <div class="seg where" role="group" aria-label="Nenhum, Casa ou Bens">${opt("nenhum", "x", "Nenhum")}${opt("casa", "house", "Casa")}${opt("bens", "car", "Bens")}</div>
        </div>`
      : nothing;
    let roomField = nothing;
    if (rooms.length) {
      const toggle = (id) => this._setForm({ rooms: sel.includes(id) ? sel.filter((x) => x !== id) : [...sel, id] });
      const allItems = rooms.length > 1 && rooms.every((c) => sel.includes(c.id));
      roomField = html`<div class="field" data-chave="Cômodo">
        <span class="flabel">${icon("door-open", "lbl-ic")}${sel.length > 1 ? "Cômodos" : "Cômodo"}</span>
        <div class="chip-row grid room-pick">
          <button class="pick ${!sel.length ? "on" : ""}" aria-pressed=${!sel.length ? "true" : "false"} @click=${() => this._setForm({ rooms: [] })}>${icon("x")}<span>Nenhum</span></button>
          ${rooms.length > 1
            ? html`<button class="pick all-rooms ${allItems ? "on" : ""}" aria-pressed=${allItems ? "true" : "false"} @click=${() => this._setForm({ rooms: allItems ? [] : rooms.map((c) => c.id) })}>${icon("house")}<span>Todos</span></button>`
            : nothing}
          ${rooms.map((c) => {
            const color = this._roomColor(c.id); // O cômodo na cor dele (a do InventarIA), com o pontinho
            return html`<button class="pick ${color ? "list" : ""} ${sel.includes(c.id) ? "on" : ""}" style=${color} aria-pressed=${sel.includes(c.id) ? "true" : "false"} @click=${() => toggle(c.id)}>${color ? html`<span class="dot"></span>` : icon("door-open")}<span>${c.nome}</span></button>`;
          })}
        </div>
      </div>`;
    }
    let equipField = nothing;
    if (items.length) {
      const room = o.bens ? o.bensId : sel.find((id) => rooms.some((c) => c.id === id)) || null;
      equipField = html`<div class="field" data-chave="Equipamento" data-varios=${o.bens ? "Vários bens" : "Vários equipamentos"}>
        <span class="flabel">${icon(o.bens ? "car" : "package", "lbl-ic")}${o.bens ? (equips.length > 1 ? "Bens" : "Bem") : equips.length > 1 ? "Equipamentos" : "Equipamento"}</span>
        ${renderEquipPicker({
          lit: { html, nothing },
          roomField: rooms.length > 0,
          icon: (n) => icon(n),
          items: roomsOn ? items : items.map((i) => ({ ...i, roomName: "" })),
          bens: o.bens,
          room,
          roomName: room ? (all.find((c) => c.id === room) || {}).nome || "" : "",
          value: equips,
          query: f.eqQ || "",
          more: !!f.eqMore,
          adding: !!f.eqAdding,
          onQuery: (q) => this._setForm({ eqQ: q, eqMore: false }),
          onMore: () => this._setForm({ eqMore: true }),
          onPick: (id) => this._setForm({ equips: [...new Set([...equips, id])], eqQ: "", eqMore: false, eqAdding: false }),
          onRemove: (id) => this._setForm({ equips: equips.filter((x) => x !== id) }),
          onAdd: () => this._setForm({ eqAdding: true, eqQ: "", eqMore: false }),
        })}
      </div>`;
    }
    return html`${whereField}${roomField}${equipField}`;
  }

  /**
   * De quem é: Todos (the house) or one person of the house. A block of a person opens by itself only in their Agora
   * (Blocos still shows every block). A name that is no longer a person of the house stays as a choice, so it isn't
   * lost. Without the people of Home Assistant (out of reach), the name is written.
   */
  _renderOwnerPick(f) {
    const people = this._people || [];
    const owner = ownerName(f.owner || "");
    if (!people.length || !this._ownersOn()) {
      return html`<div class="field only-field">
        <span class="flabel">${icon("user-round", "lbl-ic")}De quem é</span>
        ${this._ownersOn() ? html`<input type="text" maxlength="${NAME}" .value=${f.owner || ""} placeholder="Todos" aria-label="De quem é" @input=${(e) => this._setForm({ owner: e.target.value, so: false })} />` : nothing}
        ${this._renderOnlyMe(f)}
      </div>`;
    }
    const names = owner && !people.some((n) => sameName(n, owner)) ? [...people, owner] : people;
    return html`<div class="field only-field">
      <span class="flabel">${icon("user-round", "lbl-ic")}De quem é</span>
      <div class="chip-row grid owner-pick" role="radiogroup" aria-label="De quem é">
        ${["", ...names].map((n) => {
          const on = n ? sameName(owner, n) : !owner;
          const color = n ? this._personColor(n) : ""; // A pessoa na cor dela (a da CronologIA), com o pontinho
          return html`<button class="pick ${color ? "list" : ""} ${on ? "on" : ""}" style=${color} role="radio" aria-checked=${on ? "true" : "false"} @click=${() => this._setForm({ owner: n, ...(sameName(n, this._me()) ? {} : { so: false }) })}>${color ? html`<span class="dot"></span>` : icon(n ? "user-round" : "users")}<span>${n || "Todos"}</span></button>`;
        })}
      </div>
      ${this._renderOnlyMe(f)}
    </div>`;
  }

  /** A chave Só eu vejo, embaixo do De quem é. Ligar escolhe a pessoa deste login; escolher outra desliga. */
  _renderOnlyMe(f) {
    if (!this._user.login) return nothing; // sem o login do Home Assistant, ninguém saberia de quem é
    return html`<div class="opt-rows only-me">
      <div class="row">
        <div class="grow">
          <div class="label">${icon("lock", "lbl-ic")}Só eu vejo</div>
          <div class="hint">O bloco some para as outras pessoas e para os outros módulos. Quem administra alcança os arquivos do MemorIA.</div>
        </div>
        <label class="switch"><input type="checkbox" switch role="switch" .checked=${!!f.so} @change=${(e) => this._setForm({ so: e.target.checked, ...(e.target.checked ? { owner: this._me() } : {}) })} aria-label="Só eu vejo" /><span class="track"></span></label>
      </div>
    </div>`;
  }

  /** Nova categoria / Categoria: the name and the color; delete (its blocks stay, without a category). */
  _renderCategorySheet() {
    const f = this._form;
    return html`
      ${this._sheetHead(f.id ? "Categoria" : "Nova categoria")}
      <label class="field">
        <span class="flabel">${icon("pencil", "lbl-ic")}Nome</span>
        <input type="text" maxlength="${NAME}" data-obrigatorio="name" aria-required="true" aria-invalid=${this._missing === "name" ? "true" : "false"} .value=${f.name} placeholder="Ex.: Trabalho, Casa, Estudos" @input=${(e) => this._setForm({ name: e.target.value })} @keydown=${(e) => enterKey(e) && this._saveCategorySheet()} />
        ${this._missing === "name" ? html`<span class="field-error" role="alert">Escreva o nome.</span>` : nothing}
      </label>
      <div class="field">
        <span class="flabel">${icon("palette", "lbl-ic")}Cor</span>
        ${colorPicker({ palette: PALETTE, value: f.color, rotulo: "Cor", onPick: (id) => this._setForm({ color: id }) })}
      </div>
      ${'' /* A chave Inativa no campo Opções (como o Arquivar do bloco), com a frase do que faz; vale ao Salvar */}
      ${f.id
        ? html`<div class="field cat-opts">
            <span class="flabel">${icon("toggle-right", "lbl-ic")}Opções</span>
            <div class="opt-rows">
              <div class="row">
                <div class="grow">
                  <div class="label">${icon("eye-off", "lbl-ic")}Inativa</div>
                  <div class="hint">Fica em Inativas e sai da escolha dos blocos novos. Os blocos continuam na categoria.</div>
                </div>
                <label class="switch"><input type="checkbox" switch role="switch" .checked=${!!f.inactive} @change=${(e) => this._setForm({ inactive: e.target.checked })} aria-label="Inativa" /><span class="track"></span></label>
              </div>
            </div>
          </div>`
        : nothing}
      <div class="sheet-actions">
        ${f.id && !(f.inactive && this._data.blocks.some((b) => b.category === f.id)) ? html`<button class="btn danger" @click=${() => this._confirmDeleteCategory()} aria-label="Apagar categoria">${icon("trash")}</button>` : nothing}
        ${f.id ? nothing : html`<button class="btn outline other" ?disabled=${f.busy} @click=${() => this._saveCategorySheet(true)}>${icon("plus")}Adicionar e abrir outro</button>`}
        <button class="btn primary" ?disabled=${f.busy} @click=${() => this._saveCategorySheet()}>${icon(f.id ? "check" : "plus")}${f.id ? "Salvar" : "Adicionar"}</button>
      </div>
    `;
  }
};
