// A data escrita no nome, no Adicionar. «Dentista sexta às 10h» já marca o dia e a hora: o trecho fica pintado no campo, embaixo aparece o que o app
// entendeu, e o nome salvo vai sem ele. Um toque desfaz. Vale no Evento, na Tarefa e na Conta a pagar, que têm um dia só; numa rotina, «sexta» é o
// nome ou a repetição. O achar da data (date-in-name.js) é o arquivo igual do ResolvIA.
import { html, nothing, unsafeSVG } from "../../../vendor/lit-all.min.js";
import { ICONS } from "../../helpers/icons.js";
import { findDate, markedBackground, scrollBackground } from "../../shared/date-in-name.js";
import { dayLabel, fromYmd, ymd } from "../../helpers/util.js";

const icon = (name) =>
  html`<svg class="i" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${unsafeSVG(ICONS[name])}</svg>`;

// os campos que a data do nome muda em cada janela, e o nome do campo de data dela
const DIALOGS = {
  "": { campos: ["date", "endDate", "start", "end", "allDay"], rotulo: "Começa" },
  tarefa: { campos: ["date", "noDue", "timed", "time"], rotulo: "Prazo" },
  conta: { campos: ["date"], rotulo: "Vence" },
};
const when = (f) => Object.fromEntries(((DIALOGS[f.kind || ""] || {}).campos || []).map((c) => [c, f[c]]));
const signal = (q) => JSON.stringify(q);
const minutesCount = (t) => Number(t.slice(0, 2)) * 60 + Number(t.slice(3));
const clock = (n) => `${String(Math.floor(n / 60) % 24).padStart(2, "0")}:${String(n % 60).padStart(2, "0")}`;

/** Quantos minutos o evento tem. O que acaba às 23:59 vai até a meia-noite: o novo aberto depois das 22h nasce das 23:00 às 23:59, e tem 1 hora. */
export const durationOf = (start, end) => ((end === "23:59" ? 1440 : minutesCount(end)) - minutesCount(start) + 1440) % 1440 || 60;

/** Os campos da janela com a data achada no nome; a duração do evento é a que ele tinha. */
function withDate(kind, before, { date, time }) {
  if (kind === "conta") return { date };
  if (kind === "tarefa") return { date, noDue: false, timed: !!time, time: time || before.time };
  if (!time) return { ...before, date, endDate: "" };
  const lasts = before.allDay || before.endDate ? 60 : durationOf(before.start, before.end);
  return { date, endDate: "", start: time, end: clock(minutesCount(time) + lasts), allDay: false };
}

/** O dia da janela sem o que o nome disse: o que segue para a próxima, no Adicionar e abrir outro e na troca do Tipo. */
export const dayNoSentence = (f) => (f.antes || f).date;

export const TitleDateMixin = (Base) =>
  class extends Base {
    /** O formulário novo, com o dia de quando abriu: mudado pela pessoa, o nome não mexe mais nele. */
    _withStart(f) {
      return { ...f, inicio: signal(when(f)) };
    }

    /** A janela tem um dia que o nome pode marcar? {hora: se ela guarda a hora}, ou null. */
    _dateFits(f) {
      if (f.mode !== "add" || !DIALOGS[f.kind || ""]) return null;
      if (f.kind === "conta") return { hora: false };
      return f.kind === "tarefa" ? this._listDueDate(f.list) : { hora: true };
    }

    /** O que muda na janela com o nome que a pessoa escreve. */
    _dateFromTitle(title) {
      const f = this._form;
      const fits = this._dateFits(f);
      if (!fits) return { title };
      const hasTouched = signal(when(f)) !== (f.frase ? f.fraseQuando : f.inicio);
      if (!f.frase && hasTouched) return { title };
      const no = f.fraseNao || "";
      const before = f.frase ? f.antes : when(f);
      const a = findDate(title, { hora: fits.hora, nao: no });
      if (!a) return f.frase ? { title, ...(hasTouched ? {} : before), frase: null, antes: null } : { title };
      // o mesmo trecho: fica o dia ou a hora que a pessoa trocou nos botões
      if (f.frase === a.trecho) return { title };
      // só a hora, na janela aberta num dia do calendário: o dia é o dele
      const timeOnly = a.time && !findDate(title, { hora: false, nao: no });
      const newItem = withDate(f.kind, before, timeOnly && before.date !== ymd(new Date()) ? { ...a, date: before.date } : a);
      return { title, ...newItem, frase: a.trecho, antes: before, fraseQuando: signal(newItem) };
    }

    /** O trecho do nome que é a data ({ini, fim, trecho, nome, diz}), ou null: o nome fica como foi escrito. */
    _sentenceFor(f) {
      const fits = f.frase && !f.noDue ? this._dateFits(f) : null;
      const a = fits && findDate(f.title, { hora: fits.hora });
      if (!a) return null;
      const time = f.kind === "tarefa" ? f.timed && f.time : !f.kind && a.time && !f.allDay && f.start;
      return { ...a, diz: `${dayLabel(fromYmd(f.date), new Date(), { long: false, cap: false })}${time ? `, ${time}` : ""}` };
    }

    /** Ao salvar: o nome sem o trecho que virou a data. */
    _stripSentence() {
      const a = this._sentenceFor(this._form);
      if (a) this._form = { ...this._form, title: a.nome, frase: null };
      return this._form;
    }

    /** O campo do nome (Título, Tarefa, Conta, O que fazer), com a data que ele diz embaixo. */
    _titleField(label, example, enter = null) {
      const f = this._form;
      const a = this._sentenceFor(f);
      const who = (DIALOGS[f.kind || ""] || {}).rotulo;
      return html`<label class="field" data-sem-dobrar>
        <span class="flabel">${label}</span>
        <span class="with-brand">${markedBackground(html, f.title, a)}<textarea class="ev-title-input grow" rows="1" data-obrigatorio="title" aria-required="true" aria-invalid=${this._missing === "title" ? "true" : "false"} .value=${f.title} placeholder=${example} @scroll=${scrollBackground} @input=${(e) => this._setForm(this._dateFromTitle(e.target.value))} @keydown=${(e) => enter && e.key === "Enter" && !e.shiftKey && (e.preventDefault(), enter())}></textarea></span>
        ${a
          ? html`<button type="button" class="pick brand-action" aria-label="${who}: ${a.diz}. Tirar a data e deixar “${a.trecho}” no nome" @click=${(e) => (e.preventDefault(), this._setForm({ ...f.antes, frase: null, antes: null, fraseNao: a.trecho }))}>${icon("calendar")}<span>${who}: ${a.diz}</span>${icon("x")}</button>`
          : nothing}
      </label>`;
    }
  };
