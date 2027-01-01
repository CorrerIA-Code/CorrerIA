// Vacinas em dia: a lista de cada pessoa e pet (Mais › Família), a janela com o que falta marcar, as próximas e as tomadas, o cartão do Agora e as
// opções. A tabela e as contas ficam em services/vaccine-rules.js; o que se marca, em people[nome].
import { html, nothing } from "../../../vendor/lit-all.min.js";
import { calendarVersion, brDate, daysUntil, dosesOf, ageText, brand, nameOf, listNamesOf, pendingItems, whenText, repeats, summaryOf, sumMonths } from "../../../../rootfs/app/services/vaccine-rules.js";
import { personColor } from "./calendar-owners.js";
import { datePickField } from "../../components/date-picker.js";
import { otherButton, otherRow, isValid } from "../now/other-number.js";
import { clip, fromYmd, plural, ymd } from "../../helpers/util.js";
import { daysBeforeField, noticeHourField } from "../settings/house-hours-ui.js";
import { icon } from "../../helpers/icon.js";

const initial = (n) => (n || "?").trim().charAt(0).toUpperCase();
const EACH = { dias: 365, semanas: 104, meses: 120, anos: 30 };
const READY_LIST = [["", "Não repete", null], ["ano", "Todo ano", { n: 1, unit: "anos" }], ["seis", "A cada 6 meses", { n: 6, unit: "meses" }]];
const FIELDS = ["vac", "vacx", "docs"]; // docs: documents-ui.js; o nascimento é do cadastro (people.js)
const empty = (v) => !v || (typeof v === "object" && !Object.keys(v).length);

export const VaccinesMixin = (Base) =>
  class extends Base {
    _vacOptions() {
      return { on: false, avisar: false, ...(this._app("vacinas", null) || {}) };
    }

    _vacToday() {
      return ymd(new Date(this._now || Date.now()));
    }

    /** O que se guarda de uma pessoa ou de um pet, com o perfil e o pet do índice (quem é do Home Assistant pode não ter registro). */
    _vacOf(name) {
      const p = (this._ix().people || []).find((x) => x.name === name) || {};
      const r = (this._app("people", null) || {})[this._personKey(name)] || {};
      return { ...r, pet: !!(p.pet || r.pet), perfil: r.perfil || p.perfil || "" };
    }

    /** O que pede uma ação, por pessoa: [{quem, pet, doses}]; vazio com a opção desligada. */
    _vacPending() {
      return this._vacOptions().on ? pendingItems(this._app("people", null) || {}, this._vacToday()) : [];
    }

    /** Grava as doses, as de fora da lista ou os documentos; com aviso, o Desfazer volta só esses campos. */
    async _vacWrite(name, ch, notice = "") {
      const key = this._personKey(name);
      const people = this._app("people", null) || {};
      const was = people[key] || {};
      const with_ = (r, newItem) => {
        const rec = { ...r };
        for (const k of FIELDS) {
          if (k in newItem) rec[k] = newItem[k];
          if (empty(rec[k])) delete rec[k];
        }
        return rec;
      };
      if ((await this._saveAppPrefs({ people: { ...people, [key]: with_(was, ch) } })) === false) return false;
      if (notice) {
        const back = Object.fromEntries(FIELDS.filter((k) => k in ch).map((k) => [k, was[k]]));
        this._showToast(notice, {
          label: "Desfazer",
          run: () => {
            const now = this._app("people", null) || {};
            return this._saveAppPrefs({ people: { ...now, [key]: with_(now[key] || {}, back) } });
          },
        });
      }
      return true;
    }

    // ---------------------------------------------------------------- Mais › Família

    _renderVaccinesPanel() {
      const people = this._ix().people || [];
      if (!this._vacOptions().on || !people.length) return nothing;
      const today = this._vacToday();
      return html`<div class="panel" id="vacinas">
        ${this._secHead("syringe", "Vacinas")}
        <div class="field people-field">
          ${people.map(
            (p) => html`<button type="button" class="row person-row" @click=${() => this._openVaccines(p.name)}>
              <span class="avatar pc" style=${personColor(this, p.name)} aria-hidden="true">${p.pet ? icon("paw-print") : initial(p.name)}</span>
              <span class="grow"><div class="label">${p.name}</div><div class="hint">${summaryOf(this._vacOf(p.name), today)}</div></span>
              ${icon("chevron-right")}
            </button>`,
          )}
        </div>
      </div>`;
    }

    // ---------------------------------------------------------------- a janela

    _openVaccines(who) {
      this._openSheet("vacinas", { quem: who, aberta: "", lida: null });
    }

    _renderVaccinesSheet() {
      const f = this._form;
      const p = this._vacOf(f.quem);
      const today = this._vacToday();
      const doses = dosesOf(p, today);
      const check = doses.filter((d) => d.grupo === "conferir");
      const nextOnes = doses.filter((d) => d.grupo === "proximas");
      const doneList = doses.filter((d) => d.grupo === "feitas");
      const year = sumMonths(today, 12);
      const near = groupsBy(nextOnes.filter((d) => d.quando <= year));
      const far = groupsBy(nextOnes.filter((d) => d.quando > year));
      const ai = this._ai || {};
      const sec = (title, body, action = nothing) => html`<div class="field vaccine-sec"><div class="vaccine-header"><h4 class="flabel">${title}</h4>${action}</div>${body}</div>`;
      return html`${this._sheetHead(`Vacinas de ${f.quem}`, null, "syringe")}
        ${p.pet || p.nasc ? nothing : this._renderVacNoBirth(f.quem)}
        ${this._aiOn() && ai.ready && ai.images && !f.lida && (p.pet || p.nasc)
          ? html`<div class="field imp-field"><span class="flabel">Ler a caderneta com IA</span><div class="imp-tiles">
              <button type="button" class="imp-tile" @click=${() => this._pickFiles("photos")}>${icon("image")}<span>Escolher fotos ou PDF</span></button>
              <button type="button" class="imp-tile ${this._camOk() ? "" : "no-cam"}" @click=${() => this._openCamera()}>${icon("camera")}<span>Tirar foto</span>${this._camOk() ? nothing : html`<small>Precisa de endereço seguro</small>`}</button>
            </div></div>`
          : nothing}
        ${f.lida ? this._renderBooklet(f) : nothing}
        ${check.length
          ? sec(
              "Confira na caderneta",
              html`<div class="vaccine-list">${check.map((d) => this._renderVacDose(d, p, today))}</div>`,
              check.length > 1 ? html`<button type="button" class="text-btn" @click=${() => this._vacAll(f.quem, check)}>${icon("list-checks")}Já tomou todas</button>` : nothing,
            )
          : nothing}
        ${nextOnes.length
          ? sec(
              "Próximas",
              html`${[...near].map(
                ([day, l]) => html`<div class="vaccine-day"><div><b>${brDate(day)}</b><span>${[l.every((d) => d.idade === l[0].idade) && l[0].idade != null ? ageText(l[0].idade) : "", daysUntil(day, today) <= 14 ? whenText(day, today) : ""].filter(Boolean).join(" · ")}</span></div>
                    <button type="button" class="text-btn" @click=${() => this._vacCalendar(f.quem, day, l)} aria-label="Pôr na agenda: ${brDate(day)}">${icon("calendar-plus")}Pôr na agenda</button></div>
                  <div class="vaccine-list">${l.map((d) => this._renderVacDose(d, p, today))}</div>`,
              )}
              ${far.size ? html`<div class="vaccine-far">${[...far].map(([day, l]) => html`<div class="vaccine-day"><div><b>${brDate(day)}</b><span>${listNamesOf(l, 9)}</span></div></div>`)}</div>` : nothing}`,
            )
          : nothing}
        ${doneList.length ? sec("Tomadas", html`<div class="vaccine-list">${doneList.map((d) => this._renderVacDose(d, p, today))}</div>`) : nothing}
        ${doses.length ? html`<span class="field-hint">${icon("info")}<span>${p.pet ? "O veterinário decide a dose e a data." : `Pelo calendário do SUS de ${calendarVersion()}. O posto ou o médico decide a dose e a data.`}</span></span>` : nothing}
        <div class="sheet-actions"><button type="button" class="btn outline" @click=${() => this._openSubSheet("vacina", { quem: f.quem, nome: "", data: today, rep: "", outro: null })}>${icon("plus")}Outra vacina</button></div>`;
    }

    /** Sem o nascimento: para que ele serve, onde se preenche e o atalho para lá. */
    _renderVacNoBirth(who) {
      const person = (this._ix().people || []).find((x) => x.name === who) || { name: who };
      return html`<div class="field vaccine-no-birth">
        <span class="field-hint vaccine-tip">${icon("info")}<span>As vacinas do SUS aparecem pela data de nascimento. Preencha em Mais › Família › ${clip(who, 28)}.</span></span>
        <button type="button" class="btn outline" @click=${() => this._openPersonEdit(person)}>${icon("cake")}Preencher o nascimento</button>
      </div>`;
    }

    /** Uma dose: o toque abre o quando; na tomada, o Desmarcar. */
    _renderVacDose(d, p, today) {
      const f = this._form;
      const key = `${d.grupo}:${d.id}`;
      const opened = f.aberta === key;
      const done = d.grupo === "feitas";
      const child = p.nasc && today < sumMonths(p.nasc, 120);
      const end = !done && d.ate && daysUntil(d.ate, today) <= 60 ? `só até ${brDate(d.ate)}` : "";
      const sentence = done
        ? d.feita === "nao" ? "Não precisa" : d.feita === "sim" ? `Tomada${d.semData ? ". Com o dia, a próxima aparece aqui" : ""}` : brDate(d.feita)
        : [d.grupo === "conferir" && d.idade != null && child ? ageText(d.idade) : d.grupo === "conferir" && d.idade == null && d.quando < today ? `desde ${brDate(d.quando)}` : "", d.contra].filter(Boolean).join(" · ");
      const change = (value) => this._vacMark(f.quem, d, value);
      return html`<button type="button" class="row vaccine-dose" aria-expanded=${opened ? "true" : "false"} @click=${() => this._setForm({ aberta: opened ? "" : key })}>
          <span class="sel-mark ${done ? "on" : ""}" aria-hidden="true">${done ? icon(d.feita === "nao" ? "x" : "check") : nothing}</span>
          <span class="grow"><div class="vaccine-name">${d.nome}${d.dose ? html` <span>${d.dose}</span>` : nothing}</div>${sentence || end ? html`<div class="hint">${sentence}${sentence && end ? " · " : ""}${end ? html`<span class="late">${end}</span>` : nothing}</div>` : nothing}</span>
        </button>
        ${opened
          ? html`<div class="vaccine-opener">
              ${done && d.feita !== "nao" && !repeats(d.id) ? datePickField("Quando tomou", d.feita === "sim" ? "" : d.feita, change, { kind: "nenhum", min: p.nasc, max: today, bid: "vac-quando" }) : nothing}
              ${done ? nothing : datePickField("Quando tomou", "", change, { kind: "passado", min: p.nasc, max: today, bid: "vac-quando" })}
              <div class="chip-row">
                ${done
                  ? html`<button type="button" class="pick" @click=${() => change("")}>${icon("undo-2")}<span>${repeats(d.id) && d.feita !== "nao" ? "Desmarcar a última" : "Desmarcar"}</span></button>`
                  : html`<button type="button" class="pick" @click=${() => change("sim")}>${icon("check")}<span>Tomou, sem o dia</span></button>
                      ${d.minha ? html`<button type="button" class="pick" @click=${() => this._vacRemove(f.quem, d)}>${icon("x")}<span>Tirar da lista</span></button>` : html`<button type="button" class="pick" @click=${() => change("nao")}>${icon("x")}<span>Não precisa</span></button>`}`}
                ${done && d.minha ? html`<button type="button" class="pick" @click=${() => this._vacRemove(f.quem, d)}>${icon("x")}<span>Tirar da lista</span></button>` : nothing}
              </div>
            </div>`
          : nothing}`;
    }

    async _vacMark(who, d, value) {
      // o dia trocado numa já tomada: não é uma dose a mais
      const ch = brand(this._vacOf(who), d.id, value);
      this._setForm({ aberta: "" });
      const name = `${d.nome}${d.dose && !repeats(d.id) ? ` (${d.dose})` : ""}`;
      if (await this._vacWrite(who, ch, `${name}: ${value === "" ? "desmarcada" : value === "nao" ? "não precisa" : "marcada"}`)) this._haptic("success");
    }

    _vacAll(who, doses) {
      const p = this._vacOf(who);
      const newItem = doses.reduce((r, d) => ({ ...r, ...brand(r, d.id, "sim") }), p);
      return this._vacWrite(who, { vac: newItem.vac, vacx: newItem.vacx }, `${plural(doses.length, "dose marcada", "doses marcadas")}`);
    }

    _vacRemove(who, d) {
      this._setForm({ aberta: "" });
      return this._vacWrite(who, { vacx: (this._vacOf(who).vacx || []).filter((x) => x.id !== d.id) }, `${d.nome}: fora da lista`);
    }

    /** O Novo evento já preenchido: a pessoa escolhe a hora e o lugar. */
    _vacCalendar(who, day, doses) {
      this._openForm({ date: fromYmd(day) });
      if (this._sheet !== "form") return;
      this._setForm({ title: `Vacina: ${who}`, notes: doses.map((d) => `${d.nome}${d.dose ? `, ${d.dose}` : ""}`).join("\n") });
      this._storeOpened();
    }

    // ---------------------------------------------------------------- a caderneta lida pela IA

    _renderBooklet(f) {
      const { itens: items } = f.lida;
      const n = items.filter((x) => x.on).length;
      return html`<div class="field vaccine-sec">
        <h4 class="flabel">Lidas na caderneta</h4>
        <div class="vaccine-list">${items.map(
          (x, i) => html`<button type="button" class="row vaccine-dose" role="checkbox" aria-checked=${x.on ? "true" : "false"} @click=${() => this._setForm({ lida: { itens: items.map((y, j) => (j === i ? { ...y, on: !y.on } : y)) } })}>
            <span class="sel-mark ${x.on ? "on" : ""}" aria-hidden="true">${x.on ? icon("check") : nothing}</span>
            <span class="grow"><div class="vaccine-name">${x.nome || nameOf(x.id)}</div><div class="hint">${brDate(x.data)}</div></span>
          </button>`,
        )}</div>
        <div class="vaccine-read-acts">
          <button type="button" class="btn outline" @click=${() => this._setForm({ lida: null })}>${icon("x")}Descartar</button>
          <button type="button" class="btn primary" ?disabled=${!n} @click=${() => this._vacStoreRead()}>${icon("check")}${n ? `Marcar ${n}` : "Marcar"}</button>
        </div>
      </div>`;
    }

    /** O que a IA leu vira a lista para conferir; o que já está marcado com o mesmo dia fica de fora. */
    _vacRead(item, f) {
      const p = this._vacOf(f.quem);
      const vac = p.vac || {};
      const doses = item.doses
        .filter((x) => (repeats(x.id) ? !(Array.isArray(vac[x.id]) && vac[x.id].includes(x.data)) : vac[x.id] !== x.data))
        .filter((x) => !!p.pet === (x.id === "raiva"))
        .map((x) => ({ ...x, on: true }));
      const otherOnes = item.outras.filter((x) => !(p.vacx || []).some((y) => y.nome.toLowerCase() === x.nome.toLowerCase() && y.datas.includes(x.data))).map((x) => ({ ...x, on: true }));
      return [...doses, ...otherOnes].sort((a, b) => a.data.localeCompare(b.data));
    }

    async _vacStoreRead() {
      const f = this._form;
      const items = f.lida.itens.filter((x) => x.on);
      let r = this._vacOf(f.quem);
      for (const x of items) r = { ...r, ...(x.id ? brand(r, x.id, x.data) : putMine(r, x.nome, x.data, null)) };
      if (await this._vacWrite(f.quem, { vac: r.vac, vacx: r.vacx }, plural(items.length, "dose marcada", "doses marcadas"))) {
        this._haptic("success");
        if (this._sheet === "vacinas") this._setForm({ lida: null });
      }
    }

    // ---------------------------------------------------------------- Outra vacina

    _renderVaccineSheet() {
      const f = this._form;
      const today = this._vacToday();
      const rep = f.outro ? "outro" : f.rep;
      return html`${this._sheetHead("Outra vacina", () => this._backToParent(), "syringe")}
        <label class="field"><span class="flabel">Nome</span>
          <input type="text" id="vaccine-name" maxlength="200" data-obrigatorio="nome" aria-required="true" aria-invalid=${this._missing === "nome" ? "true" : "false"} placeholder=${this._vacOf(f.quem).pet ? "Ex.: V10" : "Ex.: Herpes-zóster"} .value=${f.nome} @input=${(e) => this._setForm({ nome: e.target.value })} /></label>
        <div class="field"><span class="flabel">Repete</span>
          <div class="chip-row">
            ${READY_LIST.map(([id, name]) => html`<button type="button" class="pick ${rep === id ? "on" : ""}" aria-pressed=${rep === id ? "true" : "false"} @click=${() => this._setForm({ rep: id, outro: null })}>${icon(id ? "repeat" : "x")}<span>${name}</span></button>`)}
            ${otherButton({ on: !!f.outro, abre: () => !f.outro && this._setForm({ outro: { n: 3, unit: "anos" } }) })}
          </div>
          ${f.outro ? otherRow({ e: f.outro, max: EACH, antes: "A cada", rotulo: "De quanto em quanto tempo", muda: (e) => this._setForm({ outro: e }) }) : nothing}
        </div>
        ${datePickField("Quando tomou", f.data, (v) => this._setForm({ data: v }), { kind: "passado", max: today, bid: "vac-data", none: "Vai tomar" })}
        ${f.data ? nothing : datePickField("Quando vai tomar", f.para || "", (v) => this._setForm({ para: v }), { kind: "futuro", min: today, bid: "vac-para" })}
        <div class="sheet-actions"><button type="button" class="btn primary" @click=${() => this._saveVaccine()}>${icon("plus")}Adicionar</button></div>`;
    }

    async _saveVaccine() {
      const f = this._form;
      if (f.saving) return; // o segundo toque, antes de gravar
      const name = (f.nome || "").replace(/\s+/g, " ").trim();
      if (!name) {
        this._showToast("Escreva o nome da vacina");
        return this._refuse("nome");
      }
      if (f.outro && !isValid(f.outro, EACH)) return this._showToast("Confira de quanto em quanto tempo ela repete");
      const each = f.outro ? { n: Number(f.outro.n), unit: f.outro.unit } : (READY_LIST.find(([id]) => id === f.rep) || [])[2];
      const ch = putMine(this._vacOf(f.quem), name, f.data, each, f.data ? "" : f.para || "");
      const here = this._ofThisWindow({ saving: true });
      const wasDone = await this._vacWrite(f.quem, { vacx: ch.vacx }, `${name}: na lista`);
      if (here()) wasDone ? this._backToParent() : this._setForm({ saving: false });
    }

    // ---------------------------------------------------------------- o Agora e as opções

    _renderVaccinesNow() {
      const l = this._vacPending();
      if (!l.length) return nothing;
      const today = this._vacToday();
      return html`<div class="panel vaccines" id="vacinas-agora">
        ${this._panelHead("syringe", "accent", "Vacinas")}
        ${l.map(({ quem: who, pet, doses }) => {
          const passed = doses[0].quando < today;
          return html`<button type="button" class="bill gerencia-notice vaccine-now" @click=${() => this._openVaccines(who)}>
            <span class="avatar pc" style=${personColor(this, who)} aria-hidden="true">${pet ? icon("paw-print") : initial(who)}</span>
            <span class="bill-tx"><b>${who}</b><small class=${passed ? "late" : ""}>${listNamesOf(doses)}${passed ? "" : ` · ${whenText(doses[0].quando, today)}`}</small></span>
            ${icon("chevron-right")}
          </button>`;
        })}
      </div>`;
    }

    /** Configurações › Opções › Família (até a 1.244.0, Saúde da família). */
    _renderHealthOptions() {
      const o = this._vacOptions();
      const key = (id, name, sentence) => html`<div class="row switch-row">
        <div class="grow"><div class="label">${name}</div><div class="hint">${sentence}</div></div>
        <label class="switch"><input type="checkbox" switch role="switch" .checked=${o[id]} @change=${(e) => this._saveAppPrefs({ vacinas: { ...o, [id]: e.target.checked } })} aria-label=${name} /><span class="track"></span></label>
      </div>`;
      return html`<div class="panel" id="saude-familia">
        ${this._secHead("users", "Família")}
        ${key("on", "Vacinas", "A lista de cada pessoa e pet em Mais › Família. As que faltam aparecem no Agora.")}
        ${o.on ? html`<div class="sub-op"><div class="sub-box cleaner-op">${key("avisar", "Avisar das vacinas no celular", "Antes de cada dose.")}
          ${o.avisar ? html`${daysBeforeField(this, "vacinas", o.antes, (antes) => this._saveAppPrefs({ vacinas: { ...o, antes } }))}${noticeHourField("vacinas", o.hora, (hora) => this._saveAppPrefs({ vacinas: { ...o, hora } }))}` : nothing}</div></div>` : nothing}
        ${this._renderMeasuresOptions()}
        ${this._renderDocumentsOptions()}
        ${this._renderSuitcaseOption()}
        ${this._renderCarsOptions()}
      </div>`;
    }
  };

/** As próximas por dia: Map dia → doses, na ordem. */
function groupsBy(l) {
  const m = new Map();
  for (const x of l) m.set(x.quando, [...(m.get(x.quando) || []), x]);
  return m;
}

/** {vacx} com uma de fora da lista: a do mesmo nome ganha a data; a nova entra com o próximo id. */
export function putMine(p, name, data, each, to = "") {
  const l = p.vacx || [];
  const has = l.find((x) => x.nome.toLowerCase() === name.toLowerCase());
  const dates = data ? [data] : [];
  if (has) return { vacx: l.map((x) => (x === has ? { ...x, datas: [...x.datas, ...dates], ...(each ? { cada: each } : {}), ...(to ? { para: to } : {}) } : x)) };
  const id = `x${1 + Math.max(0, ...l.map((x) => Number(x.id.slice(1))))}`;
  return { vacx: [...l, { id, nome: name, datas: dates, ...(each ? { cada: each } : {}), ...(to ? { para: to } : {}) }] };
}
