// O Preparar de um compromisso: escolher o modelo (Festa, Viagem, Volta às aulas ou um da casa), acertar as tarefas e pôr todas numa lista do
// ResolvIA, com o prazo contado para trás. No compromisso, os Preparativos com o que falta; no Agora, a pergunta quando ele sai da agenda. Os
// modelos e as contas: services/preparation-rules.js; quem grava e acompanha: services/preparations.js.
import { html, nothing, repeat } from "../../../vendor/lit-all.min.js";
import { DAYS_LIMIT, daysBefore, inOrder, sameAsReady, MAX_TASKS, modelsOf, dueDateOf, PRESETS, suggestsModel } from "../../../../rootfs/app/services/preparation-rules.js";
import { LAST_LIST } from "../routines/tasks.js";
import { otherButton, otherRow, band, isValid } from "../now/other-number.js";
import { cap, clip, colorVars, dateShort, dayLabel, fromYmd, failedMsg, plural, ymd } from "../../helpers/util.js";
import { icon } from "../../helpers/icon.js";

const [CREATE_FEATURE, DUE_DATE] = [1, 48]; // o que a lista aceita (supported_features): criar; prazo com dia ou com hora
const BEFORE = [0, 1, 3, 7, 15, 30];
const keyOf = (e) => `${e.cal}|${e.uid}${e.rid ? `|${e.rid}` : ""}`;
let account = 0;
const row = (t = {}) => ({ id: ++account, nome: "", dias: 7, ...t });

export const PrepsMixin = (Base) =>
  class extends Base {
    _prepIx() {
      return this._ix().preparos || { on: false };
    }

    /** Os preparativos de um compromisso, ou null. */
    _prepOf(e) {
      return (e.uid && (this._prepIx().feitos || {})[keyOf(e)]) || null;
    }

    /** As listas em que o prazo entra: as desta pessoa e as de todos. */
    _prepLists() {
      return this._todoLists().filter((l) => l.features & CREATE_FEATURE && l.features & DUE_DATE);
    }

    /** O Preparar aparece: ligado, num compromisso que não passou, com uma lista que aceita prazo. */
    _prepCan(e) {
      return !!(this._prepIx().on && e.uid && !e.kind && !e.todo && !e.gerencia && this._cal(e.cal) && ymd(e.start) >= this._prepToday() && this._todoDueOk() && this._prepLists().length);
    }

    _prepToday() {
      return ymd(new Date(this._now));
    }

    // ---------------------------------------------------------------- na janela do compromisso

    _renderPrepButton(e) {
      if (!this._prepCan(e) || this._prepOf(e)) return nothing;
      return html`<button type="button" class="btn outline kind-act" id="prepare" @click=${() => this._openPrepare(e)}>${icon("list-checks")}Preparar</button>`;
    }

    _renderPreps(e) {
      const p = this._prepOf(e);
      if (!p) return nothing;
      const now = new Date(this._now);
      const today = this._prepToday();
      const l = p.tarefas.filter((t) => !t.saiu);
      const doneList = l.filter((t) => t.feita).length;
      const app = this._todosAll().app;
      const when = (t) => (t.feita ? "feita" : t.prazo ? `${t.prazo < today ? "venceu " : ""}${dayLabel(fromYmd(t.prazo), now, { cap: false, long: false })}` : daysBefore(t.dias));
      return html`<div class="field prep" id="preparations">
        <span class="flabel">Preparativos<span class="fl-val">· ${l.length ? `${doneList} de ${plural(l.length, "feita", "feitas")}` : "nenhuma tarefa"}</span></span>
        ${l.length ? html`<p class="prep-n">${doneList} de ${plural(l.length, "feita", "feitas")}</p>` : html`<p class="prep-n">Nenhuma tarefa na lista.</p>`}
        <div class="prep-list">
          ${l.map((t) => {
            const late = !t.feita && t.prazo && t.prazo < today;
            const target = { key: `todo|${p.lista}|${t.uid}`, list: p.lista, uid: t.uid, summary: t.nome, points: 0 };
            const its = t.uid ? this._todosAll().items.find((x) => x.key === target.key) || target : null;
            const text = html`<b>${t.nome}</b><small>${t.uid ? cap(when(t)) : "Entrando na lista…"}</small>`;
            return html`<div class="chore todo ${t.feita ? "done" : ""} ${late ? "late" : ""}">
              <button type="button" class="chk sq ${t.feita ? "on" : ""}" ?disabled=${!its} @click=${() => this._todoDone(its, !t.feita)} aria-label="${t.feita ? "Reabrir" : "Concluir"} ${t.nome}">${t.feita ? icon("check") : nothing}</button>
              ${its && app && app.tela ? html`<button type="button" class="chore-tx" @click=${() => this._openTask(its.key, its)}>${text}</button>` : html`<span class="chore-tx">${text}</span>`}
            </div>`;
          })}
        </div>
        <div class="sheet-actions prep-acts">
          ${l.some((t) => t.uid && !t.feita) ? html`<button type="button" class="btn danger trash" @click=${() => this._deletesPrep(e, p)} aria-label="Apagar as tarefas que faltam">${icon("trash")}</button>` : nothing}
          ${this._prepCan(e) && p.tarefas.length < MAX_TASKS ? html`<button type="button" class="btn outline" @click=${() => this._openPrepare(e, true)}>${icon("plus")}Adicionar tarefa</button>` : nothing}
        </div>
      </div>`;
    }

    async _deletesPrep(e, p) {
      const key = keyOf(e);
      try {
        const { sairam: theyLeft } = await this.api.prepsDelete(key);
        this._haptic("medium");
        this._showToast(`${plural(theyLeft, "tarefa saiu", "tarefas saíram")} do ResolvIA`, {
          label: "Desfazer",
          run: () => this.api.prepsBack(key).then(() => this._showToast(`Preparativos de ${clip(p.nome, 28)} de volta`), (err) => this._showToast(failedMsg("Não consegui trazer de volta", err))),
        });
      } catch (err) {
        this._showToast(failedMsg("Não consegui apagar", err));
      }
    }

    // ---------------------------------------------------------------- a janela Preparar

    /** mais: só somar tarefas ao que já está preparado. */
    _openPrepare(e, more = false) {
      const home = this._prepIx().casa || {};
      const allLists = this._prepLists();
      let last = "";
      try {
        last = JSON.parse(localStorage.getItem(LAST_LIST) || '""');
      } catch {
        /* private mode */
      }
      const myList = allLists.filter((l) => !this._otherOwner(l.id));
      const itemList = (myList.find((l) => l.id === last) || myList.find((l) => !l.hidden) || myList[0] || allLists[0]).id;
      const model = more ? "" : suggestsModel(e.summary, home);
      const newOne = row();
      const m = modelsOf(home).find((x) => x.id === model);
      this._openSubSheet("preparar", { ev: e, mais: more, modelo: model, nome: "", lista: itemList, tarefas: more ? [newOne] : m ? m.tarefas.map(row) : [], prepOpen: more ? newOne.id : 0 });
      if (more) this._prepFocus(newOne.id);
    }

    _prepFocus(id) {
      this.updateComplete.then(() => {
        const i = this.renderRoot && this.renderRoot.querySelector(`#prep-name-${id}`);
        if (i) i.focus();
      });
    }

    _prepModel(id) {
      const m = modelsOf(this._prepIx().casa || {}).find((x) => x.id === id);
      const newOne = row();
      this._setForm(m ? { modelo: id, nome: "", tarefas: m.tarefas.map(row), prepOpen: 0 } : { modelo: "novo", nome: "", tarefas: [newOne], prepOpen: newOne.id });
    }

    _prepChange(id, ch) {
      this._setForm({ tarefas: this._form.tarefas.map((t) => (t.id === id ? { ...t, ...ch } : t)) });
    }

    _prepNew() {
      const newOne = row();
      this._setForm({ tarefas: [...this._form.tarefas, newOne], prepOpen: newOne.id });
      this._prepFocus(newOne.id);
    }

    _prepRemove(t) {
      const before = this._form.tarefas;
      this._setForm({ tarefas: before.filter((x) => x.id !== t.id), prepOpen: 0 });
      const { ev } = this._form;
      // só esta volta, no lugar dela: o que foi escrito depois fica
      const goesBack = () => {
        if (this._sheet !== "preparar" || this._form.ev !== ev || this._form.tarefas.some((x) => x.id === t.id)) return;
        const after = new Set(before.slice(before.indexOf(t) + 1).map((x) => x.id));
        const now = this._form.tarefas;
        const at = now.findIndex((x) => after.has(x.id));
        this._setForm({ tarefas: at < 0 ? [...now, t] : [...now.slice(0, at), t, ...now.slice(at)] });
      };
      if (t.nome.trim()) this._showToast(`${clip(t.nome, 28)}: fora do modelo`, { label: "Desfazer", run: goesBack });
    }

    _renderPrepRow(t, data, more) {
      const f = this._form;
      const now = new Date(this._now);
      const opened = f.prepOpen === t.id;
      const correct = Number.isInteger(t.dias);
      const other = !!t.outro || !BEFORE.includes(t.dias);
      const day = correct ? fromYmd(dueDateOf(data, t.dias, this._prepToday())) : null;
      const sub = correct ? `${cap(daysBefore(t.dias))} · ${dayLabel(day, now, { cap: false, long: false })}` : "Escreva quantos dias antes";
      const change = (e) => this._prepChange(t.id, { outro: e, dias: isValid(e, { dias: DAYS_LIMIT }, 0) ? Number(e.n) : null });
      return html`<div class="prep-item ${opened ? "is-open" : ""}">
        <div class="bring-row ${t.fora ? "off" : ""}">
          ${more ? nothing : html`<button type="button" class="chk ${t.fora ? "" : "on"}" role="checkbox" aria-checked=${t.fora ? "false" : "true"} aria-label=${t.nome || "Tarefa nova"} @click=${() => this._prepChange(t.id, { fora: !t.fora })}>${t.fora ? nothing : icon("check")}</button>`}
          <button type="button" class="prep-opener" aria-expanded=${opened ? "true" : "false"} @click=${() => this._setForm({ prepOpen: opened ? 0 : t.id })}>
            <span class="bring-tx"><b>${t.nome || "Tarefa nova"}</b><small>${sub}</small></span>${icon(opened ? "chevron-up" : "chevron-down")}
          </button>
        </div>
        ${opened
          ? html`<div class="sub-box cleaner-op">
              <label class="field"><span class="flabel">Nome</span>
                <input type="text" id="prep-name-${t.id}" maxlength="200" data-obrigatorio="prep-${t.id}" aria-required="true" aria-invalid=${this._missing === `prep-${t.id}` ? "true" : "false"} placeholder="Ex.: Encomendar o bolo" .value=${t.nome}
                  @input=${(e) => this._prepChange(t.id, { nome: e.target.value })} @keydown=${(e) => e.key === "Enter" && !e.isComposing && (e.preventDefault(), this._savePrepare())} /></label>
              <div class="field"><span class="flabel">Quando</span>
                <div class="chip-row grid" role="group" aria-label="Quando">
                  ${BEFORE.map((n) => html`<button type="button" class="pick ${!other && t.dias === n ? "on" : ""}" aria-pressed=${!other && t.dias === n ? "true" : "false"} @click=${() => this._prepChange(t.id, { dias: n, outro: null })}><span>${cap(daysBefore(n))}</span></button>`)}
                  ${otherButton({ on: other, dito: correct ? daysBefore(t.dias) : "", abre: () => !other && this._prepChange(t.id, { outro: { n: t.dias, unit: "dias" } }) })}
                </div>
                ${other ? otherRow({ e: t.outro || { n: t.dias, unit: "dias" }, max: { dias: DAYS_LIMIT }, min: 0, depois: "antes", rotulo: "Quantos dias antes", muda: change }) : nothing}
              </div>
              ${f.tarefas.length > 1 ? html`<button type="button" class="btn danger" @click=${() => this._prepRemove(t)}>${icon("trash")}Tirar</button>` : nothing}
            </div>`
          : nothing}
      </div>`;
    }

    _renderPrepare() {
      const f = this._form;
      const { ev, mais: more } = f;
      const home = this._prepIx().casa || {};
      const modelList = modelsOf(home);
      const m = modelList.find((x) => x.id === f.modelo);
      const data = ymd(ev.start);
      const allLists = this._prepLists();
      const n = f.tarefas.filter((t) => !t.fora).length;
      const changed = m && JSON.stringify(inOrder(this._cleanPreps())) !== JSON.stringify(inOrder(m.tarefas));
      const chip = (id, ic, name) => html`<button type="button" class="pick ${f.modelo === id ? "on" : ""}" aria-pressed=${f.modelo === id ? "true" : "false"} @click=${() => this._prepModel(id)}>${icon(ic)}<span>${name}</span></button>`;
      return html`${this._sheetHead(more ? "Adicionar tarefa" : "Preparar", () => this._requestClose(), "list-checks")}
        <p class="sheet-note top">${clip(ev.summary, 60)} · ${dayLabel(ev.start, new Date(this._now), { cap: false })}</p>
        ${more
          ? nothing
          : html`<div class="field" data-obrigatorio="modelo"><span class="flabel">Modelo</span>
              <div class="chip-row grid" role="group" aria-label="Modelo">
                ${modelList.map((x) => chip(x.id, x.icone, x.nome))}${chip("novo", "plus", "Novo modelo")}
              </div>
            </div>`}
        ${f.modelo === "novo"
          ? html`<label class="field"><span class="flabel">Nome do modelo</span>
              <input type="text" id="prep-template" maxlength="200" data-obrigatorio="nome" aria-required="true" aria-invalid=${this._missing === "nome" ? "true" : "false"} placeholder="Ex.: Festa junina" .value=${f.nome} @input=${(e) => this._setForm({ nome: e.target.value })} /></label>`
          : nothing}
        ${f.tarefas.length
          ? html`<div class="field prep-tasks" data-sem-dobrar><span class="flabel">Tarefas</span>
              <div class="bring-list">${repeat(f.tarefas, (t) => t.id, (t) => this._renderPrepRow(t, data, more))}</div>
              ${f.tarefas.length < MAX_TASKS ? html`<button type="button" class="btn new-button" @click=${() => this._prepNew()}>${icon("plus")}Adicionar tarefa</button>` : nothing}
              ${changed ? html`<p class="field-hint">${icon("info")}<span>Suas mudanças ficam no modelo ${m.nome} para a próxima vez.</span></p>` : nothing}
              ${m && m.pronto && !sameAsReady(m.id, this._cleanPreps())
                ? html`<button type="button" class="btn outline" @click=${() => this._setForm({ tarefas: PRESETS[m.id].tarefas.map(([name, days]) => row({ nome: name, dias: days })), prepOpen: 0 })}>${icon("rotate-ccw")}Voltar ao modelo original</button>`
                : nothing}
            </div>`
          : nothing}
        ${!more && f.tarefas.length && allLists.length > 1
          ? html`<div class="field"><span class="flabel">Lista do ResolvIA</span>
              <div class="chip-row">${allLists.map((l) => html`<button type="button" class="pick list ${f.lista === l.id ? "on" : ""}" aria-pressed=${f.lista === l.id ? "true" : "false"} style=${colorVars(this._listColor(l), this._dark)} @click=${() => this._setForm({ lista: l.id })}><span class="dot"></span><span>${l.name}</span></button>`)}</div>
            </div>`
          : nothing}
        ${f.tarefas.length
          ? html`<div class="sheet-actions">
              ${m && !m.pronto ? html`<button type="button" class="btn danger trash" ?disabled=${!!f.prepBusy} @click=${() => this._deletesModel(m)} aria-label="Apagar o modelo ${m.nome}">${icon("trash")}</button>` : nothing}
              <button type="button" class="btn primary" ?disabled=${!!f.prepBusy} @click=${() => this._savePrepare()}>${icon(more ? "plus" : "list-checks")}${f.prepBusy ? "Criando…" : more ? "Adicionar" : `Criar ${plural(n, "tarefa", "tarefas")}`}</button>
            </div>`
          : nothing}`;
    }

    /** As linhas da janela como o modelo as guarda. */
    _cleanPreps() {
      return this._form.tarefas.map((t) => ({ nome: t.nome.replace(/\s+/g, " ").trim(), dias: t.dias, ...(t.fora ? { fora: true } : {}) }));
    }

    async _savePrepare() {
      const f = this._form;
      if (f.prepBusy) return;
      const missing = (field, sentence, ch = {}) => (this._setForm(ch), this._showToast(sentence), this._refuse(field));
      if (!f.mais && !f.modelo) return missing("modelo", "Escolha o modelo");
      if (f.modelo === "novo" && !f.nome.trim()) return missing("nome", "Escreva o nome do modelo");
      const without = f.tarefas.find((t) => !t.nome.trim());
      if (without) return missing(`prep-${without.id}`, "Escreva o nome da tarefa", { prepOpen: without.id });
      const pie = f.tarefas.find((t) => !Number.isInteger(t.dias));
      if (pie) return this._setForm({ prepOpen: pie.id }), this._showToast(`Quando: ${band({ unit: "dias" }, { dias: DAYS_LIMIT }, 0).toLowerCase()}`);
      if (!f.tarefas.some((t) => !t.fora)) return this._showToast("Marque pelo menos uma tarefa");
      this._setForm({ prepBusy: true });
      const { ev } = f;
      const wants = f.tarefas.filter((t) => !t.fora).length;
      try {
        const r = await this.api.prepsCreate({
          entity_id: ev.cal, uid: ev.uid, recurrence_id: ev.rid || "", antes: ev.raw, lista: f.lista, mais: f.mais,
          modelo: f.modelo === "novo" ? "" : f.modelo, nome: f.nome.trim(), tarefas: this._cleanPreps(),
        });
        this._haptic("success");
        if (!f.mais) {
          try {
            localStorage.setItem(LAST_LIST, JSON.stringify(f.lista));
          } catch {
            /* private mode */
          }
        }
        this._showToast(r.faltam ? `${r.criadas} de ${wants} no ResolvIA. As outras entram sozinhas.` : `${plural(r.criadas, "tarefa", "tarefas")} no ResolvIA`);
        if (this._sheet === "preparar") this._backToParent();
      } catch (err) {
        this._showToast(failedMsg("Não consegui preparar", err));
        if (this._sheet === "preparar") this._setForm({ prepBusy: false });
      }
    }

    async _deletesModel(m) {
      const home = (this._prepIx().casa || {})[m.id];
      try {
        await this.api.prepsModel(m.id, null);
        this._showToast(`Modelo ${m.nome} apagado`, { label: "Desfazer", run: () => this.api.prepsModel(m.id, home).catch((err) => this._showToast(failedMsg("Não consegui trazer de volta", err))) });
        if (this._sheet === "preparar") this._setForm({ modelo: "", tarefas: [], prepOpen: 0 });
      } catch (err) {
        this._showToast(failedMsg("Não consegui apagar", err));
      }
    }

    // ---------------------------------------------------------------- o compromisso apagado

    /** Quantas tarefas abertas um compromisso tem na lista. */
    _openPreps(p) {
      return p ? p.tarefas.filter((t) => t.uid && !t.feita && !t.saiu).length : 0;
    }

    /** No Apagar do compromisso: a chave das tarefas (ligada de início). */
    _renderPrepDelete() {
      const n = this._form.prepN;
      if (!n) return nothing;
      const name = n === 1 ? "Apagar também a tarefa dos preparativos" : `Apagar também as ${n} tarefas dos preparativos`;
      return html`<div class="field prep-deletes" data-sem-dobrar><div class="opt-rows"><div class="row">
        <div class="grow"><div class="label">${name}</div><div class="hint">As que faltam fazer, no ResolvIA.</div></div>
        <label class="switch"><input type="checkbox" switch role="switch" .checked=${this._form.prepSai} @change=${(e) => this._setForm({ prepSai: e.target.checked })} aria-label=${name} /><span class="track"></span></label>
      </div></div></div>`;
    }

    /** Depois que o compromisso saiu: as tarefas saem com ele (e voltam com o Desfazer), ou o app deixa de cuidar delas. */
    async _prepAfter(key, leaves) {
      try {
        await (leaves ? this.api.prepsDelete(key, true) : this.api.prepsKeep(key));
      } catch (err) {
        this._showToast(failedMsg("O compromisso saiu, mas as tarefas não", err));
      }
    }

    /** Os que saíram da agenda com tarefas por fazer: {chave, p, n}. Na Tela cheia, não. */
    _prepOrphans() {
      if (this._fullOn && this._fullOn()) return [];
      return Object.entries(this._prepIx().feitos || {}).map(([key, p]) => ({ chave: key, p, n: this._openPreps(p) })).filter((x) => x.p.sumiu && x.n);
    }

    _renderPrepsNow() {
      const l = this._prepOrphans();
      if (!l.length) return nothing;
      const answers = async (x, leaves) => {
        try {
          await (leaves ? this.api.prepsDelete(x.chave) : this.api.prepsKeep(x.chave));
          this._haptic("light");
          this._showToast(leaves ? `${plural(x.n, "tarefa saiu", "tarefas saíram")} do ResolvIA` : "As tarefas continuam no ResolvIA");
        } catch (err) {
          this._showToast(failedMsg("Não consegui", err));
        }
      };
      return html`<div class="panel preparations" id="preparos-agora">
        ${this._panelHead("list-checks", "accent", "Preparativos")}
        ${l.map(
          (x) => html`<div class="prep-orphan">
            <p><b>${x.p.nome}</b> saiu da agenda (era ${dateShort(fromYmd(x.p.data), new Date(this._now))}). ${x.n === 1 ? "1 tarefa continua" : `${x.n} tarefas continuam`} no ResolvIA.</p>
            <div class="btn-row">
              <button type="button" class="btn outline" @click=${() => answers(x, false)}>${icon("check")}Deixar</button>
              <button type="button" class="btn danger" @click=${() => answers(x, true)}>${icon("trash")}Apagar as tarefas</button>
            </div>
          </div>`,
        )}
      </div>`;
    }

    // ---------------------------------------------------------------- Integrações › Tarefas do ResolvIA

    _renderPrepOption() {
      return html`<div class="row switch-row">
        <div class="grow"><div class="label">Preparar festas e viagens</div><div class="hint" style="white-space:normal">No compromisso, o Preparar cria as tarefas com o prazo contado para trás.</div></div>
        <label class="switch"><input type="checkbox" switch role="switch" .checked=${this._app("preparar_on", false) === true} @change=${(e) => this._saveAppPrefs({ preparar_on: e.target.checked ? true : null })} aria-label="Preparar festas e viagens" /><span class="track"></span></label>
      </div>`;
    }
  };
