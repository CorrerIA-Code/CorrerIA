// Peso, pressão e febre: a janela de cada pessoa e pet, com o gráfico e a lista, o Anotar medida, o cartão do Agora e as opções. As contas e a
// escala ficam em services/measure-rules.js; o que se guarda, em services/measures.js. O app mostra o número e nunca diz se está bom ou ruim.
import { html, keyed, nothing, svg } from "../../../vendor/lit-all.min.js";
import { WHICH_ONES, KINDS, checks, ofPeriod, chart, readNumber, number, when, text } from "../../../../rootfs/app/services/measure-rules.js";
import { foldText } from "../../../../rootfs/app/services/kinds.js";
import { personColor } from "./calendar-owners.js";
import { datePickField } from "../../components/date-picker.js";
import { otherButton, otherRow, isValid } from "../now/other-number.js";
import { plural, ymd } from "../../helpers/util.js";
import { icon } from "../../helpers/icon.js";
import { timeField } from "../../components/when-picker.js";

const initial = (n) => (n || "?").trim().charAt(0).toUpperCase();
const READY_LIST = [[30, "30 dias"], [90, "3 meses"], [365, "1 ano"], [0, "Tudo"]];
const MAX = { dias: 3650, semanas: 520, meses: 120, anos: 10 };
const DAYS = { dias: 1, semanas: 7, meses: 30, anos: 365 };
const SEES = 30; // quantas linhas a lista mostra antes do Ver todas
const pad = (n) => String(n).padStart(2, "0");
const hm = (d) => `${pad(d.getHours())}:${pad(d.getMinutes())}`;
const dm = (s) => `${s.slice(8, 10)}/${s.slice(5, 7)}`;
/** «62,4 kg» por extenso, para quem ouve a tela: a pressão ganha a unidade. */
const spoken = (m) => (m.t === "pressao" ? `${text(m)} mmHg` : text(m));

export const MeasurementsMixin = (Base) =>
  class extends Base {
    _medOptions() {
      return { on: false, celular: false, ...(this._app("medidas", null) || {}) };
    }

    _medNow() {
      return this._now || Date.now();
    }

    /** As pessoas e os pets da casa e, depois, quem só tem medida (saiu da lista). */
    _medPeople() {
      const home = this._ix().people || [];
      const spoken = (this._ix().medidas || {}).pessoas || [];
      const src = (name) => (spoken.find((x) => foldText(x.quem) === foldText(name)) || {}).ultimas || [];
      return [
        ...home.map((p) => ({ nome: p.name, pet: !!p.pet, ultimas: src(p.name) })),
        ...spoken.filter((x) => !home.some((p) => foldText(p.name) === foldText(x.quem))).map((x) => ({ nome: x.quem, pet: false, ultimas: x.ultimas })),
      ];
    }

    _medAvatar(p) {
      return html`<span class="avatar pc" style=${personColor(this, p.nome)} aria-hidden="true">${p.pet ? icon("paw-print") : initial(p.nome)}</span>`;
    }

    // ---------------------------------------------------------------- Mais › Família e o Agora

    _renderMeasuresPanel() {
      const people = this._medPeople();
      if (!this._medOptions().on || !people.length) return nothing;
      return html`<div class="panel" id="medidas">
        ${this._secHead("activity", "Peso, pressão e febre")}
        <div class="field people-field">
          ${people.map(
            (p) => html`<button type="button" class="row person-row" @click=${() => this._openMeasures(p.nome)}>
              ${this._medAvatar(p)}
              <span class="grow"><div class="label">${p.nome}</div><div class="hint">${p.ultimas.length ? p.ultimas.map(text).join(" · ") : "Nenhuma medida"}</div></span>
              ${icon("chevron-right")}
            </button>`,
          )}
        </div>
      </div>`;
    }

    /** No Agora: a última de cada um (dos últimos 60 dias) e o Anotar medida. Na Tela cheia, não: a sala não precisa ver. */
    _renderMeasuresNow() {
      if (!this._medOptions().on || this._fullOn()) return nothing;
      const l = this._medPeople().map((p) => ({ ...p, ultimas: p.ultimas.filter((m) => m.recente) })).filter((p) => p.ultimas.length);
      return html`<div class="panel measures" id="medidas-agora">
        ${this._panelHead("activity", "accent", "Peso, pressão e febre")}
        ${l.map(
          (p) => html`<button type="button" class="bill gerencia-notice" @click=${() => this._openMeasures(p.nome)}>
            ${this._medAvatar(p)}
            <span class="bill-tx"><b>${p.nome}</b><small>${p.ultimas.map((m) => `${text(m)}, ${when(m.em, this._medNow())}`).join(" · ")}</small></span>
            ${icon("chevron-right")}
          </button>`,
        )}
        <div class="med-now"><button type="button" class="btn outline" @click=${() => this._openMeasure("")}>${icon("plus")}Anotar medida</button></div>
      </div>`;
    }

    // ---------------------------------------------------------------- a janela

    _openMeasures(who) {
      this._openSheet("medidas", { quem: who, t: "", dias: 90, outro: null, todas: false });
      return this._readMeasures(who);
    }

    async _readMeasures(who) {
      if (!this._med || this._med.quem !== who) this._med = { quem: who, lista: null, erro: "", remedios: [] };
      try {
        const { medidas: measures } = await this.api.medidas(who);
        // a janela de outra pessoa já abriu: a pressão de Ana não aparece como a de Beto
        if (this._med.quem !== who) return;
        this._med = { ...this._med, lista: measures, erro: "" };
      } catch (err) {
        if (this._med.quem === who) this._med = { ...this._med, erro: err.message };
      }
      this.requestUpdate();
      // quando cada remédio começou: vem do calendário, depois, sem segurar a janela
      const r = this._med.lista && this._med.lista.length > 1 ? await this.api.medicalSheet().catch(() => null) : null;
      const p = r && r.pessoas.find((x) => foldText(x.nome) === foldText(who));
      if (p && this._med.quem === who) {
        this._med = { ...this._med, remedios: p.remedios || [] };
        this.requestUpdate();
      }
    }

    _renderMeasuresSheet() {
      const f = this._form;
      const m = this._med || {};
      const head = this._sheetHead(`Medidas de ${f.quem}`, null, "activity");
      if (m.erro) return html`${head}<p class="field-hint" role="alert">${icon("circle-alert")}<span>${m.erro}</span></p><div class="sheet-actions"><button type="button" class="btn outline" @click=${() => this._readMeasures(f.quem)}>${icon("rotate-cw")}Tentar de novo</button></div>`;
      if (!m.lista) return html`${head}<p class="field-hint">Lendo as medidas…</p>`;
      let kind = "";
      const noteDown = html`<button type="button" class="btn primary" @click=${() => this._openMeasure(f.quem, kind)}>${icon("plus")}Anotar medida</button>`;
      const has = WHICH_ONES.filter((t) => m.lista.some((x) => x.t === t));
      kind = has.includes(f.t) ? f.t : ([...m.lista].pop() || {}).t || "";
      if (!kind) return html`${head}<p class="field-hint">${icon("info")}<span>Nenhuma medida anotada.</span></p><div class="sheet-actions">${noteDown}</div>`;
      const days = f.outro ? (isValid(f.outro, MAX) ? Number(f.outro.n) * DAYS[f.outro.unit] : 0) : f.dias;
      const l = ofPeriod(m.lista, kind, days, this._medNow());
      const end = l[l.length - 1];
      const diff = kind === "peso" && l.length > 1 ? Math.round((end.v - l[0].v) * 100) / 100 : null;
      const sight = [...l].reverse().slice(0, f.todas ? undefined : SEES);
      return html`${head}
        ${has.length > 1
          ? html`<div class="field"><span class="flabel">Medida</span><div class="chip-row" role="group" aria-label="Medida">
              ${has.map((t) => html`<button type="button" class="pick ${kind === t ? "on" : ""}" aria-pressed=${kind === t ? "true" : "false"} @click=${() => this._setForm({ t, todas: false })}>${icon(KINDS[t].icone)}<span>${KINDS[t].nome}</span></button>`)}
            </div></div>`
          : nothing}
        <div class="field"><span class="flabel">Período</span>
          <div class="chip-row five-cols">
            ${READY_LIST.map(([d, name]) => {
              const on = !f.outro && f.dias === d;
              return html`<button type="button" class="pick ${on ? "on" : ""}" aria-pressed=${on ? "true" : "false"} @click=${() => this._setForm({ dias: d, outro: null, todas: false })}>${icon("calendar-range")}<span>${name}</span></button>`;
            })}
            ${otherButton({ on: !!f.outro, abre: () => !f.outro && this._setForm({ outro: { n: 6, unit: "meses" } }) })}
          </div>
          ${f.outro ? otherRow({ e: f.outro, max: MAX, antes: "Últimos", rotulo: "Quantos dias, semanas, meses ou anos", muda: (e) => this._setForm({ outro: e }) }) : nothing}
        </div>
        ${l.length
          ? html`<div class="field med-sec">
                ${keyed(kind, html`<h4 class="flabel">${KINDS[kind].nome}</h4>`)}
                <div class="med-last"><b>${text(end)}</b><span>${when(end.em, this._medNow())}${diff === null ? "" : ` · ${diff > 0 ? "+" : diff < 0 ? "−" : ""}${number(Math.abs(diff))}\u00a0kg no período`}</span></div>
                ${this._renderMedChart(l, m.remedios)}
              </div>
              <div class="field med-sec med-items">
                <h4 class="flabel">${plural(l.length, "medida", "medidas")}</h4>
                ${sight.map(
                  (x) => html`<button type="button" class="row" @click=${() => this._openMeasure(f.quem, x.t, x)} aria-label="${spoken(x)}, ${when(x.em, this._medNow(), true)}: editar">
                    <b>${text(x)}</b><span>${when(x.em, this._medNow(), true)}</span>${x.de === "cel" ? icon("smartphone") : nothing}${icon("chevron-right")}
                  </button>`,
                )}
                ${sight.length < l.length ? html`<button type="button" class="text-btn" @click=${() => this._setForm({ todas: true })}>${icon("chevron-down")}Ver todas as ${l.length}</button>` : nothing}
              </div>`
          : html`<p class="field-hint">${icon("info")}<span>Nenhuma medida nesse período.</span></p>`}
        <div class="intro-acts"><button type="button" class="btn outline" @click=${() => this._medSheet(f.quem)}>${icon("stethoscope")}Levar para o médico</button></div>
        <div class="sheet-actions">${noteDown}</div>`;
    }

    /** Só mostra: nada nele se toca. A linha tracejada é o dia em que um remédio começou. */
    _renderMedChart(l, medicines) {
      const g = chart(l, medicines);
      if (!g) return nothing;
      const [W, H] = [300, 120];
      const pt = (p) => `${(p.x * W).toFixed(1)} ${(p.y * H).toFixed(1)}`;
      return html`<div class="med-chart" role="img" aria-label="${KINDS[l[0].t].nome}: ${l.slice(-12).map((m) => `${dm(ymd(new Date(m.em)))} ${spoken(m)}`).join(", ")}">
          <div class="med-choice" aria-hidden="true">${g.escala.map((e) => html`<span style="top:${(e.y * 100).toFixed(1)}%">${e.n}</span>`)}</div>
          <svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" aria-hidden="true">
            ${g.escala.map((e) => svg`<path class="med-ruler" d="M0 ${(e.y * H).toFixed(1)}H${W}"></path>`)}
            ${g.marcas.map((m) => svg`<path class="med-brand" d="M${(m.x * W).toFixed(1)} 0V${H}"></path>`)}
            ${g.linhas.map((x) => svg`<path class="med-dash" d="M${x.map(pt).join("L")}"></path>${x.length <= 60 ? svg`<path class="med-dot" d=${x.map((p) => `M${pt(p)}h.01`).join("")}></path>` : nothing}`)}
          </svg>
          <div class="med-axis" aria-hidden="true"><span>${dm(ymd(new Date(g.de)))}</span><span>${dm(ymd(new Date(g.ate)))}</span></div>
        </div>
        ${g.marcas.length ? html`<ul class="med-medicines">${g.marcas.map((m) => html`<li>${icon("pill")}<span>${m.nome}: começou em ${dm(m.dia)}</span></li>`)}</ul>` : nothing}`;
    }

    _medSheet(who) {
      this._openSubSheet("medico", { quem: who, dias: 90, outro: null, fixo: true });
      return this._readSheet();
    }

    // ---------------------------------------------------------------- Anotar medida

    /** quem "": do Agora, e a pessoa que usa já vem marcada. x: a medida que se muda. */
    _openMeasure(who, t = "", x = null) {
      const people = this._medPeople();
      const me = this._nowKey();
      const its = who || (people.find((p) => foldText(p.nome) === foldText(me) || foldText(me).split(" ")[0] === foldText(p.nome)) || (people.length === 1 ? people[0] : {})).nome || "";
      const d = new Date(x ? x.em : this._medNow());
      const last = ((people.find((p) => p.nome === its) || {}).ultimas || [])[0];
      const form = { quem: its, escolhe: !who, t: t || (last && last.t) || "peso", v: x ? number(x.v) : "", w: x && x.w ? String(x.w) : "", data: ymd(d), hora: hm(d), id: x ? x.id : "", era: x };
      return who ? this._openSubSheet("medida", form) : this._openSheet("medida", form);
    }

    _renderMeasureSheet() {
      const f = this._form;
      const k = KINDS[f.t];
      const field = (key, label, unit, example) => html`<label class="field"><span class="flabel">${label}</span>
        <span class="money med-num"><input type="text" id="med-${key}" inputmode="decimal" maxlength="14" data-obrigatorio=${key} aria-required="true" aria-invalid=${this._missing === key ? "true" : "false"} placeholder=${example} .value=${f[key]} @input=${(e) => {
          e.target.value = e.target.value.replace(/[^\d.,]/g, "");
          this._setForm({ [key]: e.target.value });
        }} @keydown=${(e) => e.key === "Enter" && !e.isComposing && this._saveMeasure()} /><span>${unit}</span></span></label>`;
      return html`${this._sheetHead(f.id ? "Editar medida" : "Anotar medida", this._parentSheet ? () => this._backToParent() : null, k.icone)}
        ${f.escolhe
          ? html`<div class="field"><span class="flabel">Quem</span><div class="chip-row" role="group" aria-label="Quem">
              ${this._medPeople().map(
                (p) => html`<button type="button" class="pick person list ${f.quem === p.nome ? "on" : ""}" style=${personColor(this, p.nome)} aria-pressed=${f.quem === p.nome ? "true" : "false"} @click=${() => this._setForm({ quem: p.nome })}><span class="avatar sm">${p.pet ? icon("paw-print") : initial(p.nome)}</span><span>${p.nome}</span></button>`,
              )}
            </div></div>`
          : nothing}
        <div class="field"><span class="flabel">Medida</span><div class="chip-row" role="group" aria-label="Medida">
          ${WHICH_ONES.map((t) => html`<button type="button" class="pick ${f.t === t ? "on" : ""}" aria-pressed=${f.t === t ? "true" : "false"} @click=${() => f.t !== t && this._setForm({ t, v: "", w: "" })}>${icon(KINDS[t].icone)}<span>${KINDS[t].nome}</span></button>`)}
        </div></div>
        ${f.t === "pressao"
          ? html`<div class="med-pair">${field("v", "Máxima", k.un, "120")}${field("w", "Mínima", k.un, "80")}</div>`
          : keyed(f.t, field("v", k.nome, k.un, f.t === "peso" ? "Ex.: 62,4" : "Ex.: 37,8"))}
        ${datePickField("Dia", f.data, (v) => this._setForm({ data: v }), { kind: "passado", max: ymd(new Date(this._medNow())), bid: "med-dia" })}
        <div class="field"><span class="flabel">Horário</span>${timeField(f.hora, (v) => this._setForm({ hora: v }))}</div>
        <div class="sheet-actions">
          ${f.id ? html`<button type="button" class="btn danger trash" @click=${() => this._deletesMeasure()} aria-label="Apagar">${icon("trash")}</button>` : nothing}
          <button type="button" class="btn primary" ?disabled=${f.saving} @click=${() => this._saveMeasure()}>${icon("check")}${f.saving ? "Salvando…" : "Salvar"}</button>
        </div>`;
    }

    async _saveMeasure() {
      const f = this._form;
      if (f.saving) return;
      if (!f.quem) return this._showToast("Escolha de quem é a medida");
      const v = readNumber(f.v);
      const w = readNumber(f.w);
      const c = checks({ t: f.t, v, w });
      if (c.erro) {
        this._showToast(c.erro);
        return this._refuse(f.t === "pressao" && !Number.isNaN(v) && Number.isNaN(w) ? "w" : "v");
      }
      const at = new Date(`${f.data}T${f.hora}:00`);
      if (!(at <= this._medNow() + 60000)) return this._showToast("O dia e a hora não podem ser depois de agora");
      const here = this._ofThisWindow({ saving: true });
      const { quem: who, era: was } = f;
      try {
        const r = await this.api.noteMeasure(who, { t: c.t, v: c.v, w: c.w, em: at.toISOString(), ...(f.id ? { id: f.id } : {}) });
        this._haptic("success");
        if (here()) this._medLeaves({ t: c.t });
        this._showToast(`${who}: ${spoken(r.medida)}`, { label: "Desfazer", run: () => this._medUndo(who, was ? () => this.api.noteMeasure(who, was) : () => this.api.deletesMeasure(who, r.medida.id)) });
      } catch (err) {
        if (here()) this._setForm({ saving: false });
        this._showToast(`Não consegui gravar: ${err.message}`);
      }
    }

    async _deletesMeasure() {
      const { quem: who, era: was, saving } = this._form;
      if (saving) return; // o segundo toque dizia «Não consegui apagar» por cima do Desfazer
      const here = this._ofThisWindow({ saving: true });
      try {
        await this.api.deletesMeasure(who, was.id);
        if (here()) this._medLeaves({});
        this._showToast(`${spoken(was)}: apagada`, { label: "Desfazer", run: () => this._medUndo(who, () => this.api.noteMeasure(who, was)) });
      } catch (err) {
        if (here()) this._setForm({ saving: false });
        this._showToast(`Não consegui apagar: ${err.message}`);
      }
    }

    /** Volta para a janela da pessoa, com a lista de novo, ou fecha (o Anotar do Agora). */
    _medLeaves(ch) {
      if (!this._parentSheet) return this._closeSheet();
      this._backToParent(ch);
      this._readMeasures(this._form.quem);
    }

    async _medUndo(who, back) {
      try {
        await back();
      } catch (err) {
        this._showToast(err.message);
      }
      if (this._sheet === "medidas" && this._form.quem === who) this._readMeasures(who);
    }

    // ---------------------------------------------------------------- Opções › Família

    _renderMeasuresOptions() {
      const o = this._medOptions();
      const chose = Object.values(this._sensoresDe("medidas")).some((v) => Object.keys(v).length);
      const key = (id, name, sentence) => html`<div class="row switch-row">
        <div class="grow"><div class="label">${name}</div><div class="hint">${sentence}</div></div>
        <label class="switch"><input type="checkbox" switch role="switch" .checked=${o[id]} @change=${(e) => this._saveAppPrefs({ medidas: { ...o, [id]: e.target.checked } })} aria-label=${name} /><span class="track"></span></label>
      </div>`;
      return html`${key("on", "Peso, pressão e febre", "Para anotar a medida de cada pessoa e pet e levar o gráfico ao médico.")}
        ${o.on
          ? html`<div class="sub-op"><div class="sub-box cleaner-op">
              ${key("celular", "Trazer do celular ou da balança", "O peso, a pressão e a temperatura entram sem ninguém digitar.")}
              ${o.celular ? html`${this._renderSensoresPessoas("medidas", (this._ix().people || []).map((p) => p.name))}${chose ? nothing : this._passosSensores("medidas")}` : nothing}
            </div></div>`
          : nothing}`;
    }
  };
