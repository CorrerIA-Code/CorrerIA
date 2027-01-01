// Num bloco com a opção Cardápio da semana, o que vai em cada um dos próximos 7 dias: uma folha do bloco (a receita) ou um texto curto (Outro). O
// Agora e a Tela cheia mostram o de hoje, e o Pôr tudo na lista leva os ingredientes da semana ao EconomIA (shopping-list.js). O Repetir uma semana
// põe nos dias livres o que foi numa semana que já passou. As contas são do
// services/week-menu.js, iguais no servidor.
import { html, nothing } from "../../vendor/lit-all.min.js";
import { enterKey, fold, ymd } from "../helpers/util.js";
import { icon } from "../helpers/icon.js";
import { withMealPlan, todays, weekItems, MAX_TXT, sheetName, onDay, pastWeeks, week } from "../../../rootfs/app/services/week-menu.js";
import { freeDay, when, useBefore } from "../../../rootfs/app/integrations/expiring.js";

/** Com mais folhas que isto, a escolha do dia tem o Procurar. */
const SEARCH = 12;

const SHOWN = 8; // receitas do que vence, antes do Mostrar mais
export const MealPlanMixin = (Base) =>
  class extends Base {
    _today() {
      return new Date(this._now);
    }

    /** No Agora e na Tela cheia: o de hoje, de cada bloco com cardápio desta pessoa; o toque abre a receita. */
    _renderTodayInNow() {
      return this._todayRows(withMealPlan(this._data).filter((b) => this._mine(b)));
    }

    /** No bloco com cardápio: o botão da semana, com o de hoje; na Tela cheia, só o de hoje. */
    _renderBlockMealPlan(b) {
      if (b.cardapio !== true || b.archived) return nothing;
      if (this._fullOn()) return this._todayRows([b]);
      const x = onDay(this._data, b, ymd(this._today()));
      return html`<button class="btn outline meal-plan-today" @click=${() => this._openMealPlan(b.id)}>${icon("utensils")}<span>${x ? html`Hoje: <b>${x.nome}</b>` : "Cardápio da semana"}</span></button>`;
    }

    _todayRows(blocks) {
      const items = todays(this._data, blocks, ymd(this._today()));
      if (!items.length) return nothing;
      return html`<div class="meal-plan-lines">${items.map(
        (x) => html`<button class="btn outline meal-plan-today" @click=${() => (x.page ? this._openPage(x.bloco.id, x.page) : this._fullOn() || this._openMealPlan(x.bloco.id))}>${icon("utensils")}<span>${x.rotulo}: <b>${x.nome}</b></span></button>`,
      )}</div>`;
    }

    _openMealPlan(id) {
      this._haptic("light");
      this._openSheet("cardapio", { bloco: id });
      return this._readExpiring();
    }

    /** O que vence nos consumíveis do InventarIA; sem ele, ou sem resposta, a janela fica como sempre. */
    async _readExpiring() {
      try {
        const { itens: items } = await this.api.cardapioVencendo();
        this._vencendo = items;
      } catch {
        this._vencendo = [];
      }
    }

    /** O Usar antes de vencer: cada receita que leva algo que está para vencer; o toque põe no primeiro dia livre até lá. */
    _renderUseBefore(b) {
      const items = useBefore(this._data, b, this._pagesOf(b.id), this._vencendo || [], this._today());
      if (!items.length) return nothing;
      return html`<div class="field use-before">
        <span class="flabel">${icon("hourglass", "lbl-ic")}Usar antes de vencer</span>
        <div class="meal-plan-days">
          ${items.slice(0, this._form.allDue ? items.length : SHOWN).map((r) => html`<button class="menu-row op-tip" ?disabled=${this._form.busy} @click=${() => this._usesBefore(b, r)}><span class="op-txt"><b>${r.nome}</b><small>${r.usa.map((x) => `${x.nome} vence ${this._whenDue(x.vence)}`).join(" · ")}</small></span>${icon("plus", "arrow")}</button>`)}
        </div>${items.length > SHOWN && !this._form.allDue ? html`<button type="button" class="btn outline" @click=${() => this._setForm({ allDue: true })}>${icon("chevron-down")}Mostrar mais</button>` : nothing}
      </div>`;
    }

    _whenDue(due) {
      const q = when(due, this._today());
      return /^\d/.test(q) ? `em ${q}` : q;
    }

    async _usesBefore(b, r) {
      const d = freeDay(this._data, b, r.vence, this._today());
      if (!d) return this._showToast("Nenhum dia livre até vencer. Toque num dia para trocar.");
      this._setForm({ busy: true });
      try {
        await this._storesDay(b.id, d.dia, { page: r.page });
        this._haptic("light");
        this._showToast(`${d.nome}: ${r.nome}`, { label: "Desfazer", run: () => this._storesDay(b.id, d.dia, null).catch((err) => this._showToast(this._whyNotCame(err))) });
      } catch (err) {
        this._showToast(this._whyNotCame(err));
      }
      if (this._sheet === "cardapio") this._setForm({ busy: false });
    }

    _renderMealPlan() {
      const b = this._block(this._form.bloco);
      if (!b) return this._sheetHead("Cardápio da semana");
      const days = week(this._today());
      const purchases = this._compras === true && weekItems(this._data, b, this._today()).length > 0;
      const repeats = pastWeeks(this._data, b, this._today()).length > 0;
      return html`
        ${this._sheetHead("Cardápio da semana", null, "utensils")}
        <div class="meal-plan-days">
          ${days.map(({ dia: day, nome: name }) => {
            const x = onDay(this._data, b, day);
            return html`<button class="menu-row op-tip" @click=${() => this._openMealPlanDay(b.id, day, name)}><span class="op-txt"><b>${name}</b><small>${x ? x.nome : "Nada escolhido"}</small></span>${icon("chevron-right", "arrow")}</button>`;
          })}
        </div>
        ${this._renderUseBefore(b)}
        ${purchases || repeats
          ? html`<div class="sheet-actions">
              ${repeats ? html`<button class="btn outline" @click=${() => this._openSubSheet("cardapiorepetir", { bloco: b.id })}>${icon("rotate-ccw")}Repetir uma semana</button>` : nothing}
              ${purchases ? html`<button class="btn primary" @click=${() => this._openWeekShopping(b)}>${icon("shopping-cart")}Pôr tudo na lista</button>` : nothing}
            </div>`
          : nothing}
      `;
    }

    /** As semanas que já foram, da mais nova para a mais antiga; o toque preenche os dias livres dos próximos 7. */
    _renderRepeatWeek() {
      const b = this._block(this._form.bloco);
      if (!b) return this._sheetHead("Repetir uma semana");
      return html`
        ${this._sheetHead("Repetir uma semana", null, "rotate-ccw")}
        <p class="sheet-note top">O que foi em cada dia vai para o mesmo dia da semana. O dia que já tem algo escolhido fica como está.</p>
        <div class="meal-plan-days">
          ${pastWeeks(this._data, b, this._today()).map(
            (w) => html`<button class="menu-row op-tip" ?disabled=${this._form.busy} @click=${() => this._repeatWeek(b, w)}><span class="op-txt"><b>${w.rotulo}</b><small>${w.nomes.join(" · ")}</small></span>${icon("plus", "arrow")}</button>`,
          )}
        </div>
      `;
    }

    async _repeatWeek(b, w) {
      this._setForm({ busy: true });
      try {
        const { block, dias: days } = await this.api.cardapioRepetir(b.id, w.de);
        this._onEvent({ kind: "block", block });
        this._haptic("light");
        if (this._sheet === "cardapiorepetir") this._sheetBack();
        const undo = async () => {
          for (const d of days) await this._storesDay(b.id, d.dia, null);
        };
        if (!days.length) this._showToast("Os próximos 7 dias já têm algo escolhido. Toque num dia para trocar.");
        else this._showToast(days.length === 1 ? `${days[0].nome}: ${days[0].oque}` : `${days.length} dias preenchidos`, { label: "Desfazer", run: () => undo().catch((err) => this._showToast(this._whyNotCame(err))) });
      } catch (err) {
        if (this._sheet === "cardapiorepetir") this._setForm({ busy: false });
        this._showToast(this._whyNotCame(err));
      }
    }

    _openMealPlanDay(block, day, name) {
      const x = ((this._block(block) || {}).menu || {})[day] || {};
      this._openSubSheet("cardapiodia", { bloco: block, dia: day, nome: name, sheetQ: "", txt: x.txt || "" });
    }

    /** Guarda a escolha do dia (x: {page}, {txt} ou null, que tira) e volta para a semana; o Desfazer põe a de antes. */
    async _putOnDay(x) {
      const f = this._form;
      if (f.busy) return;
      const before = ((this._block(f.bloco) || {}).menu || {})[f.dia] || null;
      this._setForm({ busy: true });
      try {
        await this._storesDay(f.bloco, f.dia, x);
        this._haptic("light");
        if (this._sheet === "cardapiodia") this._subDone();
        if (!x) this._showToast(`${f.nome}: nada escolhido`, { label: "Desfazer", run: () => this._storesDay(f.bloco, f.dia, before).catch((err) => this._showToast(this._whyNotCame(err))) });
      } catch (err) {
        if (this._sheet === "cardapiodia") this._setForm({ busy: false });
        this._showToast(this._whyNotCame(err));
      }
    }

    /** O Salvar do dia, também o da pergunta ao fechar: o que foi escrito no Outro; apagado, tira o que havia. */
    _saveMealPlanDay() {
      const f = this._form;
      const x = ((this._block(f.bloco) || {}).menu || {})[f.dia] || {};
      const txt = f.txt.trim();
      if (txt) return this._putOnDay({ txt });
      if (x.txt) return this._putOnDay(null);
      if (x.page) return this._subDone();
      return this._showToast("Escreva o que vai nesse dia.");
    }

    async _storesDay(blockRow, day, x) {
      const block = await this.api.cardapioDia(blockRow, day, x);
      this._onEvent({ kind: "block", block });
    }

    _renderMealPlanDay() {
      const f = this._form;
      const b = this._block(f.bloco);
      if (!b) return this._sheetHead(f.nome);
      const x = (b.menu || {})[f.dia] || {};
      const sheets = this._pagesOf(b.id).map((p) => ({ id: p.id, nome: sheetName(p) })).filter((p) => p.nome).sort((p, q) => p.nome.localeCompare(q.nome, "pt-BR"));
      const search = fold(f.sheetQ.trim());
      const sights = search ? sheets.filter((p) => fold(p.nome).includes(search)) : sheets;
      return html`
        ${this._sheetHead(f.nome, null, "utensils")}
        ${sheets.length > SEARCH
          ? html`<label class="search-box">${icon("search")}<input type="search" placeholder="Procurar" .value=${f.sheetQ} @input=${(e) => this._setForm({ sheetQ: e.target.value })} enterkeyhint="search" aria-label="Procurar a folha" />${f.sheetQ ? html`<button class="icon-btn" @click=${() => this._setForm({ sheetQ: "" })} aria-label="Limpar">${icon("x")}</button>` : nothing}</label>`
          : nothing}
        ${!sheets.length
          ? html`<p class="sheet-note top">Nenhuma folha escrita neste bloco.</p>`
          : !sights.length
            ? html`<p class="sheet-note top">Nenhuma folha com «${f.sheetQ.trim()}».</p>`
            : html`<div class="chip-row grid meal-plan-sheets" role="group" aria-label="Folhas do bloco">${sights.map(
                (p) => html`<button class="pick ${x.page === p.id ? "on" : ""}" aria-pressed=${x.page === p.id ? "true" : "false"} ?disabled=${f.busy} @click=${() => this._putOnDay(x.page === p.id ? null : { page: p.id })}><span>${p.nome}</span></button>`,
              )}</div>`}
        <label class="field meal-plan-other">
          <span class="flabel">${icon("pencil", "lbl-ic")}Outro</span>
          <input type="text" maxlength=${MAX_TXT} .value=${f.txt} placeholder="Ex.: Pizza, sobras" @input=${(e) => this._setForm({ txt: e.target.value })} @keydown=${(e) => enterKey(e) && this._saveMealPlanDay()} />
        </label>
        <div class="sheet-actions">
          <button class="btn outline" @click=${() => this._sheetBack()}>${icon("x")}Cancelar</button>
          <button class="btn primary" ?disabled=${f.busy} @click=${() => this._saveMealPlanDay()}>${icon("check")}Salvar</button>
        </div>
      `;
    }
  };

export const mealPlanStyles = `
  .meal-plan-today { width: 100%; margin: 0 0 12px; }
  .meal-plan-today > span { min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .meal-plan-today b { font-weight: 600; }
  .meal-plan-lines { display: grid; gap: 8px; margin-bottom: 12px; }
  .meal-plan-lines > .meal-plan-today { margin: 0; }
  .meal-plan-days > .menu-row { padding-inline: 0; }
  .meal-plan-days > .menu-row + .menu-row { border-top: 1px solid var(--rv-line); }
  .meal-plan-days .op-txt { flex: 1; min-width: 0; }
  .meal-plan-days .op-txt > small { overflow-wrap: anywhere; }
  .meal-plan-days .arrow { align-self: center; color: var(--rv-muted); }
  .meal-plan-days + .sheet-actions, .use-before, .use-before + .sheet-actions { margin-top: 18px; }
  .sheet > .search-box:has(+ .meal-plan-sheets, + .sheet-note) { margin-bottom: 12px; }
  .meal-plan-other { margin-top: 18px; }
  @media (min-width: 1000px) {
    .meal-plan-lines { grid-auto-flow: column; grid-auto-columns: minmax(0, 1fr); }
    .meal-plan-days { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); column-gap: 24px; }
    .meal-plan-days > .menu-row:nth-child(2) { border-top: 0; }
  }
  .page:has(> .meal-plan-lines) > .pad { --page-h: clamp(358px, calc(100vh - 392px), 980px); }
  :host([full]) .meal-plan-today { font-size: 20px; }
  :host([full]) .page:has(> .meal-plan-lines) > .pad { --page-h: clamp(420px, calc(100vh - 262px), 1600px); }
  :host([full]) .page:has(> .meal-plan-lines) > .pad.tall { --page-h: clamp(420px, calc(100vh - 212px), 1600px); }
`;
