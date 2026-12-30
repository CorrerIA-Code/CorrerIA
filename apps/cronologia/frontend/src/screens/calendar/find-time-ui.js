// Combinar um evento com os outros. O Achar um horário livre, no Horário do evento: as pessoas, a duração e a semana, e três horários em que ninguém
// tem nada; o toque num deles volta para o evento com o dia e a hora. E o Mandar, na ficha: a mensagem do WhatsApp para quem não usa o app. As
// contas: services/free-time.js e services/send-invite.js.
import { html, nothing, unsafeSVG } from "../../../vendor/lit-all.min.js";
import { ICONS } from "../../helpers/icons.js";
import { DURATIONS, DUR_MAX, PARTS, schedules, dialogsText, freeList } from "../../../../rootfs/app/services/free-time.js";
import { message } from "../../../../rootfs/app/services/send-invite.js";
import { zapLink } from "../../../../rootfs/app/services/cleaner-rules.js";
import { personColor } from "../family/calendar-owners.js";
import { otherButton, otherRow, howMuch, isValid } from "../now/other-number.js";
import { addDays, cap, dateShort, dayDiff, dayLabel, fromYmd, hm, splitLinks, startOfDay, ymd } from "../../helpers/util.js";

const icon = (name, cls = "") =>
  html`<svg class="i ${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${unsafeSVG(ICONS[name])}</svg>`;
const DUR = { 30: "30 min", 60: "1 hora", 120: "2 horas", 180: "3 horas" };
const PER_TIME = 3;
const durationLen = (f) => (f.outro ? (isValid(f.outro, DUR_MAX) ? Number(f.outro.n) * (f.outro.unit === "horas" ? 60 : 1) : 0) : f.minutos);
const durationText = (f) => (f.outro ? howMuch(f.outro) : DUR[f.minutos]);

export const CombineMixin = (Base) =>
  class extends Base {
    // ---------------------------------------------------------------- Opções › Adicionar e a ficha

    _renderAgreeOptions() {
      const key = (id, name, sentence) => html`<div class="row switch-row">
        <div class="grow"><div class="label">${name}</div><div class="hint">${sentence}</div></div>
        <label class="switch"><input type="checkbox" switch role="switch" .checked=${this._app(id, false) === true} @change=${(e) => this._saveAppPrefs({ [id]: e.target.checked ? true : null })} aria-label=${name} /><span class="track"></span></label>
      </div>`;
      return html`${key("horario_livre", "Achar um horário livre", "Ao adicionar um compromisso, sugere três horários em que ninguém tem nada.")}
      ${key("mandar_on", "Mandar para quem é de fora", "No compromisso, o WhatsApp abre com o dia, o endereço e um link para a agenda.")}
      ${key("contagem_on", "Contar os dias", "No compromisso, escolha uma figura: os dias que faltam aparecem no Agora e na Tela cheia.")}`;
    }

    // ---------------------------------------------------------------- Achar um horário livre

    _renderFreeButton() {
      if (this._app("horario_livre", false) !== true || !this._peopleCals().length) return nothing;
      return html`<button type="button" class="btn outline livre-abre" id="horario-livre" @click=${() => this._openFree()}>${icon("calendar-search")}Achar um horário livre</button>`;
    }

    _openFree() {
      const f = this._form;
      const onDay = (h) => Number(h.slice(0, 2)) * 60 + Number(h.slice(3));
      const min = f.allDay || f.endDate || !(f.end > f.start) ? 60 : onDay(f.end) - onDay(f.start);
      const today = startOfDay(new Date(this._now));
      const who = this._peopleCals().map((x) => x.name);
      const week = dayDiff(this._weekOf(today)[1], today) > 2 ? "esta" : "vem"; // no fim da semana, a que vem
      this._openSubSheet("livre", {
        quem: who, semana: week, dia: "", parte: "", pula: 0, uid: f.mode === "edit" ? f.uid : "",
        minutos: DURATIONS.includes(min) ? min : 60, outro: !DURATIONS.includes(min) && min <= DUR_MAX.minutos ? (min % 60 ? { n: min, unit: "minutos" } : { n: min / 60, unit: "horas" }) : null,
      });
    }

    /** A semana de um dia: [o primeiro dia, o primeiro da seguinte]. */
    _weekOf(d) {
      const src = addDays(startOfDay(d), -((d.getDay() - this._app("week_start", 1) + 7) % 7));
      return [src, addDays(src, 7)];
    }

    _freeDays(f) {
      const today = startOfDay(new Date(this._now));
      const [src, until] = this._weekOf(f.semana === "outra" && f.dia ? fromYmd(f.dia) : addDays(today, f.semana === "vem" ? 7 : 0));
      return [src < today ? today : src, until];
    }

    /**
     * O que ocupa as pessoas em [de, ate): os eventos do calendário de cada uma e os dos calendários da casa (o de ninguém que dá para
     * mudar; o dos feriados e o de um time, só de leitura, não). Os remédios, as rotinas, as contas e as tarefas não ocupam.
     */
    _freeEvents(who, src, until, uid = "") {
      const owners = this._calOwners();
      const cals = this._writable().filter((c) => !c.hidden && (owners.has(c.id) ? who.includes(owners.get(c.id)) : true)).map((c) => c.id);
      this._store.ensure(src, until);
      const l = this._store.query(src, until, cals).filter((e) => !e.kind && !(uid && e.uid === uid));
      return { cals, eventos: l.map((e) => ({ inicio: e.start, fim: e.end, diaTodo: e.allDay, titulo: e.summary })) };
    }

    _freeExcluded(day) {
      const a = this._away();
      return !!a && ymd(day) >= a.from && ymd(day) <= a.to;
    }

    _renderFreeSheet() {
      const f = this._form;
      const change = (ch) => this._setForm({ pula: 0, ...ch });
      const now = new Date(this._now);
      const peopleList = this._peopleCals();
      const pick = (on, ic, name, run, role = "radio") => html`<button type="button" class="pick ${on ? "on" : ""}" role=${role} aria-checked=${on ? "true" : "false"} @click=${run}>${icon(ic)}<span>${name}</span></button>`;
      const swap = (n) => change({ quem: f.quem.includes(n) ? f.quem.filter((x) => x !== n) : [...f.quem, n] });
      const [src, until] = this._freeDays(f);
      return html`${this._sheetHead("Achar um horário livre", () => this._backToParent(), "calendar-search")}
        <div class="field">
          <span class="flabel">Quem vai</span>
          <div class="chip-row grid" role="group" aria-label="Quem vai">${peopleList.map(({ name }) => html`<button type="button" class="pick list ${f.quem.includes(name) ? "on" : ""}" style=${personColor(this, name)} role="checkbox" aria-checked=${f.quem.includes(name) ? "true" : "false"} @click=${() => swap(name)}><span class="dot"></span><span>${name}</span></button>`)}</div>
        </div>
        <div class="field">
          <span class="flabel">Duração<span class="fl-val">· ${durationText(f)}</span></span>
          <div class="chip-row dur c3" role="radiogroup" aria-label="Duração">${DURATIONS.map((m) => pick(!f.outro && f.minutos === m, "hourglass", DUR[m], () => change({ minutos: m, outro: null })))}
            ${otherButton({ on: !!f.outro, dito: f.outro && isValid(f.outro, DUR_MAX) ? howMuch(f.outro) : "", abre: () => !f.outro && change({ outro: { n: 4, unit: "horas" } }) })}</div>
          ${f.outro ? otherRow({ e: f.outro, max: DUR_MAX, rotulo: "Quanto tempo", muda: (other) => change({ outro: other }) }) : nothing}
        </div>
        <div class="field">
          <span class="flabel">Quando<span class="fl-val">· ${this._freeWeek(f)}</span></span>
          <div class="chip-row c3" role="radiogroup" aria-label="Quando">${pick(f.semana === "esta", "calendar-days", "Esta semana", () => change({ semana: "esta" }))}${pick(f.semana === "vem", "calendar-days", "Semana que vem", () => change({ semana: "vem" }))}${pick(f.semana === "outra", "pencil", "Outra semana", () => change({ semana: "outra", dia: f.dia || ymd(addDays(startOfDay(now), 14)) }))}</div>
          ${f.semana === "outra" ? html`<date-pick .value=${f.dia} kind="nenhum" .min=${ymd(now)} .weekStart=${this._app("week_start", 1)} .bid=${"livre-dia"} .label=${"Um dia da semana"} @pick=${(e) => e.detail.value && change({ dia: e.detail.value })}></date-pick>` : nothing}
        </div>
        <div class="field">
          <span class="flabel">Parte do dia<span class="fl-val">· ${PARTS.find((p) => p.id === f.parte).label}</span></span>
          <div class="chip-row grid" role="radiogroup" aria-label="Parte do dia">${PARTS.map((p) => pick(f.parte === p.id, p.icon, p.label, () => change({ parte: p.id })))}</div>
        </div>
        <div class="field livre-lista">
          <span class="flabel">Horários livres</span>
          ${this._renderFreeList(f, src, until, now)}
        </div>`;
    }

    _freeWeek(f) {
      const [src, until] = this._freeDays(f);
      const now = new Date(this._now);
      return f.semana === "esta" ? "Esta semana" : `${dateShort(src, now)} a ${dateShort(addDays(until, -1), now)}`;
    }

    _renderFreeList(f, src, until, now) {
      const notice = (ic, text) => html`<div class="field-hint">${icon(ic)}<span>${text}</span></div>`;
      const minutesCount = durationLen(f);
      if (!f.quem.length) return notice("info", "Marque quem vai.");
      if (!minutesCount) return notice("info", "Diga quanto tempo.");
      const { cals, eventos: events } = this._freeEvents(f.quem, src, until, f.uid);
      if (this._store.loading(src, until)) return notice("hourglass", "Lendo a agenda…");
      const errors = this._store.errors();
      const failed = cals.filter((c) => errors.has(c)).map((c) => this._calLabel(c));
      const l = schedules({ eventos: events, de: src, ate: until, minutos: minutesCount, parte: f.parte, agora: now, fora: (d) => this._freeExcluded(d) });
      const occasion = l.slice(f.pula, f.pula + PER_TIME);
      return html`${occasion.map((x) => html`<button type="button" class="livre-op" @click=${() => this._freeChooses(x)}>${icon("calendar-check")}<span><b>${cap(dayLabel(x.inicio, now))}</b><small>${hm(x.inicio)} – ${hm(x.fim)}${x.junto.length ? ` · no dia: ${x.junto.join(", ")}` : ""}</small></span>${icon("chevron-right", "sm")}</button>`)}
        ${l.length ? nothing : notice("info", `Nenhum horário de ${durationText(f)}. Escolha outra semana, outra parte do dia ou menos tempo.`)}
        ${failed.length ? notice("triangle-alert", `Não consegui ler o calendário de ${failed.join(" e de ")}.`) : nothing}
        ${l.length > PER_TIME ? html`<button type="button" class="btn outline" @click=${() => this._setForm({ pula: f.pula + PER_TIME < l.length ? f.pula + PER_TIME : 0 })}>${icon("chevron-down")}Mostrar outros</button>` : nothing}
        ${notice("info", "Só conta o que está na agenda de cada pessoa.")}`;
    }

    _freeChooses({ inicio: start, fim: end }) {
      this._backToParent({ date: ymd(start), start: hm(start), end: hm(end), endDate: "", allDay: false });
    }

    /** Para a Conversa: o que está livre para todos nas próximas duas semanas, já calculado (a IA erra a conta). */
    _freeForAi() {
      const peopleList = this._app("horario_livre", false) === true ? this._peopleCals().map((x) => x.name) : [];
      if (!peopleList.length) return [];
      const now = new Date(this._now);
      const [src, until] = [startOfDay(now), addDays(startOfDay(now), 14)];
      const { eventos: events } = this._freeEvents(peopleList, src, until);
      if (this._store.loading(src, until)) return [];
      return freeList({ eventos: events, de: src, ate: until, agora: now, fora: (d) => this._freeExcluded(d) }).map((d) => ({ data: ymd(d.dia), livre: dialogsText(d.janelas) }));
    }

    // ---------------------------------------------------------------- Mandar

    /** O Mandar: ligado, num compromisso que não acabou. */
    _renderSendButton(e) {
      if (this._app("mandar_on", false) !== true || e.end <= new Date(this._now)) return nothing;
      return html`<button type="button" class="btn outline kind-act" id="mandar" @click=${() => this._openSubSheet("mandar", { ev: e, notas: false })}>${icon("send")}Mandar</button>`;
    }

    _renderSendSheet() {
      const { ev: e, notas: notesList } = this._form;
      const obs = (e.description || "").trim();
      const text = message({ titulo: e.summary, inicio: e.start, fim: e.end, diaTodo: e.allDay, local: e.location, notas: notesList ? obs : "" }, new Date(this._now));
      return html`${this._sheetHead("Mandar", () => this._backToParent(), "send")}
        <div class="field">
          <span class="flabel">Mensagem</span>
          <div class="mandar-texto">${splitLinks(text.replace(/^\*(.+)\*$/m, "$1")).map((p) => (p.url ? html`<a href=${p.url} target="_blank" rel="noopener noreferrer">${new URL(p.url).host}/…</a>` : p.text))}</div>
          <div class="field-hint">${icon("info")}<span>Quem recebe toca no último link e põe na agenda. Se o compromisso mudar, mande de novo.</span></div>
        </div>
        ${obs
          ? html`<div class="row switch-row"><div class="grow"><div class="label">Com as observações</div><div class="hint">${obs.length > 90 ? `${obs.slice(0, 90)}…` : obs}</div></div>
              <label class="switch"><input type="checkbox" switch role="switch" .checked=${notesList} @change=${(ev) => this._setForm({ notas: ev.target.checked })} aria-label="Com as observações" /><span class="track"></span></label></div>`
          : nothing}
        <div class="sheet-actions">
          <button type="button" class="btn outline" @click=${() => this._copyTextOf(text, "Mensagem copiada")}>${icon("copy")}Copiar</button>
          <a class="btn primary" href=${zapLink("", text)} target="_blank" rel="noopener noreferrer">${icon("message-circle")}WhatsApp</a>
        </div>`;
    }
  };
