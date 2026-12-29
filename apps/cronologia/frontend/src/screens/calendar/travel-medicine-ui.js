// «Quantos remédios levar na viagem». O Remédios da viagem, na ficha de um compromisso de dois dias ou mais e nos Dias fora, abre a janela com quem
// vai, os dias de reserva e, de cada um, quanto levar e se o que há em casa chega até a volta. O que se muda nela grava na hora, com a viagem. As
// contas e o que fica guardado: services/travel-medicine.js.
import { html, nothing, unsafeSVG } from "../../../vendor/lit-all.min.js";
import { ICONS } from "../../helpers/icons.js";
import { casaTexto, eViagem, faltamTexto, levaTexto, montaMala, periodoDe, RESERVA_MAX, RESERVAS, textoDaMala } from "../../../../rootfs/app/services/travel-medicine.js";
import { corPessoa } from "../family/calendar-owners.js";
import { outroFecha, outroNaHora, quanto } from "../now/other-number.js";
import { periodLabel } from "../../../../rootfs/app/services/score.js";
import { addDays, clip, fromYmd, naoDeu, plural, startOfDay, ymd } from "../../helpers/util.js";

const icon = (name, cls = "") =>
  html`<svg class="i ${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${unsafeSVG(ICONS[name])}</svg>`;
const sim = (x) => (x ? "true" : "false");
const deQuem = (n) => n || "Sem pessoa";
const doEvento = (e) => (e.allDay ? [ymd(e.start), ymd(e.end)] : [e.start.toISOString(), e.end.toISOString()]);

export const MalaMixin = (Base) =>
  class extends Base {
    _renderMalaOpcao() {
      return html`<div class="row switch-row">
        <div class="grow"><div class="label">Remédios da viagem</div><div class="hint">Na viagem da agenda e nos Dias fora: quantos levar de cada um, e quantos faltam em casa.</div></div>
        <label class="switch"><input type="checkbox" switch role="switch" .checked=${this._app("mala_on", false) === true} @change=${(e) => this._saveAppPrefs({ mala_on: e.target.checked ? true : null })} aria-label="Remédios da viagem" /><span class="track"></span></label>
      </div>`;
    }

    // ---------------------------------------------------------------- os botões

    /** Ligado, com algum remédio cadastrado; com visita em casa, não (como os remédios da Tela cheia). */
    _malaTem() {
      return this._app("mala_on", false) === true && (this._ix().catalog || []).some((c) => c.kind === "remedio") && !(this._comVisita && this._comVisita());
    }

    _malaBtn(id, abre) {
      return html`<button type="button" class="btn outline ${id === "mala" ? "kind-act" : ""}" id=${id} @click=${abre}>${icon("luggage")}Remédios da viagem</button>`;
    }

    /** Na ficha de um compromisso que passa a noite fora e não acabou. */
    _renderMalaBotao(e) {
      if (!e.uid || e.end <= new Date(this._now) || !this._malaTem()) return nothing;
      const [start, end] = doEvento(e);
      if (!eViagem(periodoDe(start, end))) return nothing;
      const ref = { entity_id: e.cal, uid: e.uid, ...(e.rid ? { recurrence_id: e.rid } : {}), antes: { summary: e.summary, start, end, description: e.description || "" } };
      return this._malaBtn("mala", () => this._abreMala(ref, this._donosCal().get(e.cal) || ""));
    }

    /** Nos Dias fora de Mais › Família. */
    _renderMalaFora() {
      const a = this._away();
      return a && a.to >= ymd(new Date(this._now)) && this._malaTem() ? this._malaBtn("mala-fora", () => this._abreMala({ fora: true })) : nothing;
    }

    // ---------------------------------------------------------------- a janela

    _abreMala(ref, dono = "") {
      outroFecha(this, "mala");
      this._malaIndo = 0;
      this._openSubSheet("mala", { ref, dono, v: null, erro: "" });
      return this._malaLe();
    }

    /** A conta, do app. Só vale a última pedida, e nenhuma enquanto o que a pessoa mudou está indo. */
    async _malaLe() {
      const { ref } = this._form;
      const vez = (this._malaVez = (this._malaVez || 0) + 1);
      let ch;
      try {
        ch = { v: await this.api.malaVer(ref), erro: "" };
      } catch (err) {
        ch = { erro: naoDeu("Não consegui fazer a conta", err) };
      }
      if (vez === this._malaVez && this._sheet === "mala" && this._form.ref === ref) this._setForm(ch);
    }

    /** O índice mudou (uma dose tomada, a compra somada, outra pessoa que marcou): a janela aberta relê, sem piscar. */
    _malaVe(changed) {
      if (changed.has("_home") && this._sheet === "mala" && this._form.v && !this._malaIndo) this._malaLe();
    }

    /** muda: {quem}, {reserva} ou {item, total} (null: saiu da mala). A tela mostra na hora; se não gravou, volta ao que era. */
    async _malaMuda(muda, f = this._form) {
      const { item, total, ...resto } = muda;
      const { [item]: _, ...na } = f.v.mala.na;
      const v = { ...f.v, mala: { ...f.v.mala, ...resto, na: total == null ? (item ? na : f.v.mala.na) : { ...na, [item]: total } } };
      const daqui = () => this._sheet === "mala" && this._form.ref === f.ref;
      if (daqui()) this._setForm({ v });
      this._malaVez = (this._malaVez || 0) + 1;
      this._malaIndo = (this._malaIndo || 0) + 1;
      let falhou = false;
      try {
        await this.api.malaGuarda({ ...f.ref, ...muda });
      } catch (err) {
        falhou = true;
        this._showToast(naoDeu("Não consegui guardar", err));
      }
      this._malaIndo = Math.max(0, this._malaIndo - 1);
      if (falhou && daqui()) await this._malaLe();
    }

    /** «22 a 29 de jan»; «8 a 17 de jan de 2027», a do ano que vem. */
    _malaQuando(v) {
      const [de, ate] = [new Date(v.de), fromYmd(v.ultimo)];
      const t = periodLabel(startOfDay(de), addDays(ate, 1));
      return de.getFullYear() === new Date(this._now).getFullYear() || /\d{4}$/.test(t) ? t : `${t} de ${ate.getFullYear()}`;
    }

    _renderMalaSheet() {
      const { v, erro, dono } = this._form;
      const topo = this._sheetHead("Remédios da viagem", () => this._fechar(), "luggage");
      const aviso = (ic, texto) => html`<div class="field-hint">${icon(ic)}<span>${texto}</span></div>`;
      if (!v) return html`${topo}${erro ? aviso("triangle-alert", erro) : aviso("hourglass", "Fazendo a conta…")}`;
      const m = montaMala(v, dono);
      const pessoas = m.pessoas.filter((p) => p.itens.length);
      const marca = (x, total, texto, embaixo = nothing) => html`<button type="button" class="bring-row ${x.na ? "foi" : ""}" role="checkbox" aria-checked=${sim(x.na)} aria-label="${x.nome}: ${texto ? `${texto}. ` : ""}Já foi para a mala" @click=${() => this._malaMuda({ item: x.chave, total: x.na ? null : total })}>
        <span class="chk ${x.na ? "on" : ""}">${x.na ? icon("check") : nothing}</span>
        <span class="bring-tx"><b>${x.nome}</b>${texto || x.na ? html`<small>${x.na ? "Na mala" : ""}${x.na && texto ? (x.conta ? ": " : " · ") : ""}${texto}</small>` : nothing}${embaixo}</span>
      </button>`;
      return html`${topo}
        <p class="sheet-note top">${clip(v.nome, 60)} · ${this._malaQuando(v)} · ${plural(v.dias, "dia", "dias")}</p>
        ${v.pessoas.length > 1 ? this._renderMalaQuem(v, m) : nothing}
        ${v.itens.length ? this._renderMalaReserva(v) : nothing}
        ${pessoas.map((p) => html`<div class="field mala-lista">
          <span class="flabel">${icon(p.pet ? "paw-print" : p.nome ? "user-round" : "users", "lbl-ic")}${deQuem(p.nome)}<span class="fl-val">· ${plural(p.itens.length, "remédio", "remédios")}</span></span>
          <div class="bring-list">${p.itens.map((x) => {
            const [casa, falta] = x.na ? ["", ""] : [casaTexto(x.conta), faltamTexto(x.conta)];
            const e = falta ? this._estoqueDe(x.nome, x.quem) : null;
            return html`<div class="mala-item">${marca(x, x.conta.total, levaTexto(x.conta), casa ? html`<small>${casa}${falta ? html` · <b class="falta">${falta}</b>` : nothing}</small>` : nothing)}${e ? this._listaBtn(e, "dose-btn") : nothing}</div>`;
          })}</div>
        </div>`)}
        ${m.avulsos.length ? html`<div class="field mala-lista" id="mala-avulsos">
          <span class="flabel">De vez em quando: leve também<span class="fl-val" hidden></span></span>
          <div class="bring-list">${m.avulsos.map((x) => html`<div class="mala-item">${marca(x, 0, v.pessoas.length > 1 ? deQuem(x.quem) : "")}</div>`)}</div>
        </div>` : nothing}
        ${!m.quem.length && v.pessoas.length ? aviso("info", "Marque quem vai.") : !pessoas.length ? aviso("info", "Nenhuma dose nesses dias.") : nothing}
        ${v.sem_resposta.length ? aviso("triangle-alert", `Não consegui ler o calendário ${v.sem_resposta.map((c) => this._calLabel(c)).join(" e ")}: pode faltar remédio aqui.`) : nothing}
        ${pessoas.length || m.avulsos.length
          ? html`<div class="sheet-actions"><button type="button" class="btn primary" @click=${() => this._copiaTexto(textoDaMala(m, `${v.nome}, ${this._malaQuando(v)}`), "Lista copiada")}>${icon("copy")}Copiar a lista</button></div>`
          : nothing}`;
    }

    _renderMalaQuem(v, m) {
      const troca = (n) => this._malaMuda({ quem: v.pessoas.map((p) => p.nome).filter((x) => (x === n) !== m.quem.includes(x)) });
      return html`<div class="field">
        <span class="flabel">Quem vai</span>
        <div class="chip-row grid" role="group" aria-label="Quem vai">${v.pessoas.map(({ nome, pet }) => {
          const on = m.quem.includes(nome);
          return html`<button type="button" class="pick list ${on ? "on" : ""}" style=${corPessoa(this, nome)} role="checkbox" aria-checked=${sim(on)} @click=${() => troca(nome)}>${pet ? icon("paw-print") : html`<span class="dot"></span>`}<span>${deQuem(nome)}</span></button>`;
        })}</div>
      </div>`;
    }

    _renderMalaReserva(v) {
      const f = this._form;
      const dias = { n: v.mala.reserva, unit: "dias" };
      const nome = (n) => (n ? quanto({ n, unit: "dias" }) : "Sem reserva");
      const outro = outroNaHora(this, "mala", { pronta: RESERVAS.includes(dias.n), atual: dias, max: { dias: RESERVA_MAX }, rotulo: "Dias de reserva", grava: ({ n }) => this._malaMuda({ reserva: n }, this._sheet === "mala" && this._form.ref === f.ref ? this._form : f) });
      const escolhe = (n) => {
        outroFecha(this, "mala");
        if (n !== dias.n) this._malaMuda({ reserva: n });
      };
      return html`<div class="field">
        <span class="flabel">Reserva<span class="fl-val">· ${nome(dias.n)}</span></span>
        <div class="chip-row c3" role="radiogroup" aria-label="Reserva">${RESERVAS.map((n) => {
          const on = !outro.on && dias.n === n;
          return html`<button type="button" class="pick ${on ? "on" : ""}" role="radio" aria-checked=${sim(on)} @click=${() => escolhe(n)}><span>${nome(n)}</span></button>`;
        })}${outro.botao}</div>
        ${outro.linha}
      </div>`;
    }
  };
