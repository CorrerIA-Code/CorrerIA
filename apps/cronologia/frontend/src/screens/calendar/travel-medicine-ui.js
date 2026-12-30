// «Quantos remédios levar na viagem». O Remédios da viagem, na ficha de um compromisso de dois dias ou mais e nos Dias fora, abre a janela com quem
// vai, os dias de reserva e, de cada um, quanto levar e se o que há em casa chega até a volta. O que se muda nela grava na hora, com a viagem. As
// contas e o que fica guardado: services/travel-medicine.js.
import { html, nothing, unsafeSVG } from "../../../vendor/lit-all.min.js";
import { ICONS } from "../../helpers/icons.js";
import { homeText, isTrip, missingTextList, takeText, buildPacking, dateRangeOf, BOOKING_MAX, BOOKINGS, packingText } from "../../../../rootfs/app/services/travel-medicine.js";
import { personColor } from "../family/calendar-owners.js";
import { otherCloses, otherRightThen, howMuch } from "../now/other-number.js";
import { periodLabel } from "../../../../rootfs/app/services/score.js";
import { addDays, clip, fromYmd, failedMsg, plural, startOfDay, ymd } from "../../helpers/util.js";

const icon = (name, cls = "") =>
  html`<svg class="i ${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${unsafeSVG(ICONS[name])}</svg>`;
const yes = (x) => (x ? "true" : "false");
const whose = (n) => n || "Sem pessoa";
const ofEvent = (e) => (e.allDay ? [ymd(e.start), ymd(e.end)] : [e.start.toISOString(), e.end.toISOString()]);

export const PackingMixin = (Base) =>
  class extends Base {
    _renderSuitcaseOption() {
      return html`<div class="row switch-row">
        <div class="grow"><div class="label">Remédios da viagem</div><div class="hint">Na viagem da agenda e nos Dias fora: quantos levar de cada um, e quantos faltam em casa.</div></div>
        <label class="switch"><input type="checkbox" switch role="switch" .checked=${this._app("mala_on", false) === true} @change=${(e) => this._saveAppPrefs({ mala_on: e.target.checked ? true : null })} aria-label="Remédios da viagem" /><span class="track"></span></label>
      </div>`;
    }

    // ---------------------------------------------------------------- os botões

    /** Ligado, com algum remédio cadastrado; com visita em casa, não (como os remédios da Tela cheia). */
    _packingHas() {
      return this._app("mala_on", false) === true && (this._ix().catalog || []).some((c) => c.kind === "remedio") && !(this._withVisit && this._withVisit());
    }

    _packingBtn(id, opens) {
      return html`<button type="button" class="btn outline ${id === "mala" ? "kind-act" : ""}" id=${id} @click=${opens}>${icon("luggage")}Remédios da viagem</button>`;
    }

    /** Na ficha de um compromisso que passa a noite fora e não acabou. */
    _renderSuitcaseButton(e) {
      if (!e.uid || e.end <= new Date(this._now) || !this._packingHas()) return nothing;
      const [start, end] = ofEvent(e);
      if (!isTrip(dateRangeOf(start, end))) return nothing;
      const ref = { entity_id: e.cal, uid: e.uid, ...(e.rid ? { recurrence_id: e.rid } : {}), antes: { summary: e.summary, start, end, description: e.description || "" } };
      return this._packingBtn("mala", () => this._openSuitcase(ref, this._calOwners().get(e.cal) || ""));
    }

    /** Nos Dias fora de Mais › Família. */
    _renderSuitcaseOutside() {
      const a = this._away();
      return a && a.to >= ymd(new Date(this._now)) && this._packingHas() ? this._packingBtn("suitcase-outside", () => this._openSuitcase({ fora: true })) : nothing;
    }

    // ---------------------------------------------------------------- a janela

    _openSuitcase(ref, owner = "") {
      otherCloses(this, "mala");
      this._malaIndo = 0;
      this._openSubSheet("mala", { ref, dono: owner, v: null, erro: "" });
      return this._packingRead();
    }

    /** A conta, do app. Só vale a última pedida, e nenhuma enquanto o que a pessoa mudou está indo. */
    async _packingRead() {
      const { ref } = this._form;
      const occasion = (this._malaVez = (this._malaVez || 0) + 1);
      let ch;
      try {
        ch = { v: await this.api.packingView(ref), erro: "" };
      } catch (err) {
        ch = { erro: failedMsg("Não consegui fazer a conta", err) };
      }
      if (occasion === this._malaVez && this._sheet === "mala" && this._form.ref === ref) this._setForm(ch);
    }

    /** O índice mudou (uma dose tomada, a compra somada, outra pessoa que marcou): a janela aberta relê, sem piscar. */
    _packingSee(changed) {
      if (changed.has("_home") && this._sheet === "mala" && this._form.v && !this._malaIndo) this._packingRead();
    }

    /** muda: {quem}, {reserva} ou {item, total} (null: saiu da mala). A tela mostra na hora; se não gravou, volta ao que era. */
    async _packingChange(change, f = this._form) {
      const { item, total, ...rest } = change;
      const { [item]: _, ...na } = f.v.mala.na;
      const v = { ...f.v, mala: { ...f.v.mala, ...rest, na: total == null ? (item ? na : f.v.mala.na) : { ...na, [item]: total } } };
      const fromHere = () => this._sheet === "mala" && this._form.ref === f.ref;
      if (fromHere()) this._setForm({ v });
      this._malaVez = (this._malaVez || 0) + 1;
      this._malaIndo = (this._malaIndo || 0) + 1;
      let failed = false;
      try {
        await this.api.packingStore({ ...f.ref, ...change });
      } catch (err) {
        failed = true;
        this._showToast(failedMsg("Não consegui guardar", err));
      }
      this._malaIndo = Math.max(0, this._malaIndo - 1);
      if (failed && fromHere()) await this._packingRead();
    }

    /** «22 a 29 de jan»; «8 a 17 de jan de 2027», a do ano que vem. */
    _packingWhen(v) {
      const [src, until] = [new Date(v.de), fromYmd(v.ultimo)];
      const t = periodLabel(startOfDay(src), addDays(until, 1));
      return src.getFullYear() === new Date(this._now).getFullYear() || /\d{4}$/.test(t) ? t : `${t} de ${until.getFullYear()}`;
    }

    _renderSuitcaseSheet() {
      const { v, erro: error, dono: owner } = this._form;
      const top = this._sheetHead("Remédios da viagem", () => this._requestClose(), "luggage");
      const notice = (ic, text) => html`<div class="field-hint">${icon(ic)}<span>${text}</span></div>`;
      if (!v) return html`${top}${error ? notice("triangle-alert", error) : notice("hourglass", "Fazendo a conta…")}`;
      const m = buildPacking(v, owner);
      const peopleList = m.pessoas.filter((p) => p.itens.length);
      const brand = (x, total, text, underneath = nothing) => html`<button type="button" class="bring-row ${x.na ? "gone" : ""}" role="checkbox" aria-checked=${yes(x.na)} aria-label="${x.nome}: ${text ? `${text}. ` : ""}Já foi para a mala" @click=${() => this._packingChange({ item: x.chave, total: x.na ? null : total })}>
        <span class="chk ${x.na ? "on" : ""}">${x.na ? icon("check") : nothing}</span>
        <span class="bring-tx"><b>${x.nome}</b>${text || x.na ? html`<small>${x.na ? "Na mala" : ""}${x.na && text ? (x.conta ? ": " : " · ") : ""}${text}</small>` : nothing}${underneath}</span>
      </button>`;
      return html`${top}
        <p class="sheet-note top">${clip(v.nome, 60)} · ${this._packingWhen(v)} · ${plural(v.dias, "dia", "dias")}</p>
        ${v.pessoas.length > 1 ? this._renderSuitcaseWho(v, m) : nothing}
        ${v.itens.length ? this._renderSuitcaseBooking(v) : nothing}
        ${peopleList.map((p) => html`<div class="field suitcase-list">
          <span class="flabel">${icon(p.pet ? "paw-print" : p.nome ? "user-round" : "users", "lbl-ic")}${whose(p.nome)}<span class="fl-val">· ${plural(p.itens.length, "remédio", "remédios")}</span></span>
          <div class="bring-list">${p.itens.map((x) => {
            const [home, missing] = x.na ? ["", ""] : [homeText(x.conta), missingTextList(x.conta)];
            const e = missing ? this._stockFor(x.nome, x.quem) : null;
            return html`<div class="suitcase-item">${brand(x, x.conta.total, takeText(x.conta), home ? html`<small>${home}${missing ? html` · <b class="missing">${missing}</b>` : nothing}</small>` : nothing)}${e ? this._listBtn(e, "dose-btn") : nothing}</div>`;
          })}</div>
        </div>`)}
        ${m.avulsos.length ? html`<div class="field suitcase-list" id="suitcase-loose">
          <span class="flabel">De vez em quando: leve também<span class="fl-val" hidden></span></span>
          <div class="bring-list">${m.avulsos.map((x) => html`<div class="suitcase-item">${brand(x, 0, v.pessoas.length > 1 ? whose(x.quem) : "")}</div>`)}</div>
        </div>` : nothing}
        ${!m.quem.length && v.pessoas.length ? notice("info", "Marque quem vai.") : !peopleList.length ? notice("info", "Nenhuma dose nesses dias.") : nothing}
        ${v.sem_resposta.length ? notice("triangle-alert", `Não consegui ler o calendário ${v.sem_resposta.map((c) => this._calLabel(c)).join(" e ")}: pode faltar remédio aqui.`) : nothing}
        ${peopleList.length || m.avulsos.length
          ? html`<div class="sheet-actions"><button type="button" class="btn primary" @click=${() => this._copyTextOf(packingText(m, `${v.nome}, ${this._packingWhen(v)}`), "Lista copiada")}>${icon("copy")}Copiar a lista</button></div>`
          : nothing}`;
    }

    _renderSuitcaseWho(v, m) {
      const swap = (n) => this._packingChange({ quem: v.pessoas.map((p) => p.nome).filter((x) => (x === n) !== m.quem.includes(x)) });
      return html`<div class="field">
        <span class="flabel">Quem vai</span>
        <div class="chip-row grid" role="group" aria-label="Quem vai">${v.pessoas.map(({ nome: name, pet }) => {
          const on = m.quem.includes(name);
          return html`<button type="button" class="pick list ${on ? "on" : ""}" style=${personColor(this, name)} role="checkbox" aria-checked=${yes(on)} @click=${() => swap(name)}>${pet ? icon("paw-print") : html`<span class="dot"></span>`}<span>${whose(name)}</span></button>`;
        })}</div>
      </div>`;
    }

    _renderSuitcaseBooking(v) {
      const f = this._form;
      const days = { n: v.mala.reserva, unit: "dias" };
      const name = (n) => (n ? howMuch({ n, unit: "dias" }) : "Sem reserva");
      const other = otherRightThen(this, "mala", { pronta: BOOKINGS.includes(days.n), atual: days, max: { dias: BOOKING_MAX }, rotulo: "Dias de reserva", grava: ({ n }) => this._packingChange({ reserva: n }, this._sheet === "mala" && this._form.ref === f.ref ? this._form : f) });
      const chooses = (n) => {
        otherCloses(this, "mala");
        if (n !== days.n) this._packingChange({ reserva: n });
      };
      return html`<div class="field">
        <span class="flabel">Reserva<span class="fl-val">· ${name(days.n)}</span></span>
        <div class="chip-row c3" role="radiogroup" aria-label="Reserva">${BOOKINGS.map((n) => {
          const on = !other.on && days.n === n;
          return html`<button type="button" class="pick ${on ? "on" : ""}" role="radio" aria-checked=${yes(on)} @click=${() => chooses(n)}><span>${name(n)}</span></button>`;
        })}${other.botao}</div>
        ${other.linha}
      </div>`;
    }
  };
