// Quem consertou: ao concluir um Serviço externo, a janela pergunta quem fez, o telefone, o valor e a garantia do serviço. Quando o mesmo
// equipamento quebra de novo, a tarefa mostra quem consertou da outra vez, com o WhatsApp a um toque. A tela é Mais › Consertos; o servidor é o
// services/repairs.js. Mixed into <resolvia-panel>.
import { html, nothing } from "../../vendor/lit-all.min.js";
import { warrantyDays } from "../../../rootfs/app/services/consumer-law.js";
import { addDays, dayDiff, fold, fromYmd, failedMsg, number, plural, ymd } from "../helpers/util.js";
import { icon } from "../helpers/icon.js";
import { renderEquipPicker } from "../shared/equip-picker.js";
import { loadInto } from "../core/load.js";
import { houseDial, wholePhone } from "../../../rootfs/app/shared/phone-codes.js";
import { NAME, TEXT } from "../../../rootfs/app/shared/text-sizes.js";


const pad = (n) => String(n).padStart(2, "0");
/** «26/03/2027», ou «26/03» quando é deste ano. */
export const brDay = (d, year = String(new Date().getFullYear())) => (d ? d.split("-").reverse().slice(0, d.startsWith(year) ? 2 : 3).join("/") : "");
const months = (d, n) => {
  const x = fromYmd(d);
  const target = new Date(x.getFullYear(), x.getMonth() + n, 1);
  const last = new Date(target.getFullYear(), target.getMonth() + 1, 0).getDate();
  return `${target.getFullYear()}-${pad(target.getMonth() + 1)}-${pad(Math.min(x.getDate(), last))}`;
};
/** As garantias prontas: o último dia de cada uma, contado do conserto. A primeira é a da lei. */
export const guarantees = () => [
  ["lei", `${warrantyDays()} dias`, (d) => ymd(addDays(fromYmd(d), warrantyDays()))],
  ["6m", "6 meses", (d) => months(d, 6)],
  ["1a", "1 ano", (d) => months(d, 12)],
];
/** Qual das prontas é esta (o dia do conserto e o último dia da garantia); "outra" ou "nao". */
export const whichWarranty = (data, until) => (!until ? "nao" : (guarantees().find(([, , f]) => f(data) === until) || ["outra"])[0]);

/** «1.250,50», «1250.5» ou «1250» em número; 0 sem nada. */
export function brlOf(txt) {
  const s = String(txt || "").replace(/[^\d.,]/g, "");
  const centsBr = /[.,]\d{1,2}$/.exec(s);
  const integer = (centsBr ? s.slice(0, centsBr.index) : s).replace(/\D/g, "");
  return Number(`${integer || 0}.${centsBr ? centsBr[0].slice(1) : 0}`) || 0;
}
export const brlBR = (n) => (n ? n.toLocaleString("pt-BR", { style: "currency", currency: "BRL" }) : "");
/** «(51) 99999-1234»; o de outro país, só os números. */
export const brPhone = (f) => (/^\d{10,11}$/.test(f || "") ? `(${f.slice(0, 2)}) ${f.slice(2, -4)}-${f.slice(-4)}` : f || "");
/** A conversa do WhatsApp com esse número. */
export const zapOf = (f) => `https://wa.me/${wholePhone(f)}`;
const phoneWorks = (txt) => { const n = String(txt || "").replace(/\D/g, "").length; return n === 0 || (n >= (houseDial() === "55" ? 10 : 7) && n <= 15); };

export const RepairsMixin = (Base) =>
  class extends Base {
    _loadRepairs() {
      return loadInto(this, "resolvia/consertos/get", (r) => (this._consertos = r), () => (this._consertos = this._consertos || null));
    }

    /** Mais › Configurações › Opções › Quem faz › Quem consertou: desligado de início, e só com os Serviços externos. */
    _repairsOn() {
      return this._extOn() && this._app("consertos_on", false) === true;
    }

    _repairsList() {
      return (this._repairsOn() && this._consertos && this._consertos.consertos) || [];
    }

    _repairItems(c) {
      return (this._equipsOn() ? c.itens : []).map((id) => (this._equipItems().find((i) => i.id === id) || {}).nome).filter(Boolean);
    }

    /** «Na garantia até 26/03», «Garantia até 12/03 (terminou)» ou nada. */
    _warrantySays(c) {
      if (!c.garantia) return nothing;
      const isValid = dayDiff(c.garantia) >= 0;
      return html`<span class="warranty ${isValid ? "worth" : ""}">${icon("shield-check")}${isValid ? `Na garantia até ${brDay(c.garantia)}` : `A garantia acabou em ${brDay(c.garantia)}`}</span>`;
    }

    /** O botão que abre a conversa com quem consertou. */
    _repairWhatsapp(c) {
      return c.fone ? html`<a class="btn outline zap" href=${zapOf(c.fone)} target="_blank" rel="noreferrer" aria-label="Chamar ${c.nome} no WhatsApp">${icon("message-circle")}WhatsApp</a>` : nothing;
    }

    /** Quem já fez um serviço aqui, um de cada, do mais novo; com q, os que têm isso no nome. */
    _whoRepaired(q = "") {
      const seenItems = new Set();
      return this._repairsList().filter((c) => !seenItems.has(fold(c.nome)) && seenItems.add(fold(c.nome)) && fold(c.nome).includes(fold(q)) && fold(c.nome) !== fold(q));
    }

    /** Na janela do item: o último conserto do mesmo equipamento ou, sem ele, o de quem está escrito em Quem faz. */
    _renderRepairHint(f) {
      const itemList = this._repairsList();
      const eq = f.equips || [];
      const who = typeof f.ext === "string" ? fold(f.ext) : "";
      const c = itemList.find((x) => x.itens.some((id) => eq.includes(id))) || (who && itemList.find((x) => fold(x.nome) === who));
      if (!c) return nothing;
      return html`<div class="repair-tip">
        <div><b>${c.nome}</b><span>${[c.oque, brDay(c.data), brlBR(c.valor)].filter(Boolean).join(" · ")}</span>${this._warrantySays(c)}</div>
        ${this._repairWhatsapp(c)}
      </div>`;
    }

    /** Embaixo do «Quem?» da tarefa: os nomes de quem já veio, para um toque. */
    _renderWhoAlreadyCame(q, onPick) {
      const l = this._whoRepaired(q).slice(0, 4);
      return l.length ? html`<div class="chip-row grid already-came" role="group" aria-label="Quem já consertou aqui">${l.map((c) => html`<button type="button" class="pick" @click=${() => onPick(c)}>${icon("hard-hat")}<span>${c.nome}</span></button>`)}</div>` : nothing;
    }

    // ------------------------------------------------------------ ao concluir

    /** Concluiu um Serviço externo: a pergunta (a que volta toda semana, não). Os pontos podem ter aberto o Quem fez?: espera ele fechar. */
    _askRepair(list, item, rule) {
      const ext = this._repairsOn() && this._externalOf(list.id, item.summary);
      if (!ext || (rule && (rule.tipo === "semana" || (rule.days && rule.days < 28)))) return;
      const data = { depois: true, nome: ext === true ? "" : ext, oque: item.summary, equips: this._equipsOn() ? this._equipIdsOf(list.id, item.summary) : [] };
      const opens = () => (this._sheet ? setTimeout(opens, 400) : this._openRepair(data));
      opens();
    }

    /** A janela: um conserto novo ({nome, oque, equips}) ou um guardado (com id). */
    _openRepair(c = {}) {
      const data = c.data || ymd(new Date());
      const warranty = c.id ? c.garantia : guarantees()[0][2](data);
      const before = !c.id && c.nome && this._repairsList().find((x) => fold(x.nome) === fold(c.nome));
      this._openSheet("conserto", {
        id: c.id || "",
        novo: number(), // o número do conserto que ainda não tem um: o Salvar sem resposta pode ter entrado, e o de novo muda o mesmo
        depois: !!c.depois,
        nome: c.nome || "",
        fone: brPhone(c.fone || (before && before.fone) || ""),
        valor: c.valor ? c.valor.toLocaleString("pt-BR", { minimumFractionDigits: 2 }) : "",
        oque: c.oque || "",
        equips: c.itens || c.equips || [],
        data,
        gar: whichWarranty(data, warranty),
        garantia: warranty,
        gasto: !c.id,
        noGerencia: !!c.gasto,
        calOpen: "",
      });
      this._loadRepairs(); // outro aparelho pode ter guardado algum
    }

    _repairDate(data) {
      const f = this._form;
      const ready = guarantees().find(([k]) => k === f.gar);
      this._setForm({ data, cal: null, calOpen: "", ...(ready ? { garantia: ready[2](data) } : f.garantia && f.garantia < data ? { gar: "lei", garantia: guarantees()[0][2](data) } : {}) });
    }

    _repairCal(which) {
      const f = this._form;
      const opens = f.calOpen !== which;
      this._setForm({ calOpen: opens ? which : "", cal: opens ? (f[which] || f.data).slice(0, 7) : null, calMonths: false });
    }

    _renderRepair() {
      const f = this._form;
      const today = ymd(new Date());
      const yesterday = ymd(addDays(new Date(), -1));
      const value = brlOf(f.valor);
      const gerencia = !!(this._consertos && this._consertos.gerencia);
      const cal = (which, onPick) => (f.calOpen === which ? this._renderCal(f[which], onPick) : nothing);
      return html`
        <div class="sheet-head">
          <h3 class="display">${icon("wrench", "sh-ic")}${f.id ? "Editar conserto" : f.depois ? "Quem consertou" : "Novo conserto"}</h3>
          <button class="icon-btn" tabindex="-1" @click=${() => this._requestClose()} aria-label="Fechar">${icon("x")}</button>
        </div>
        <div class="field">
          <span class="flabel">${icon("hard-hat", "lbl-ic")}Quem fez</span>
          <input type="text" class="ext-who" maxlength="${NAME}" data-obrigatorio="nome" aria-required="true" aria-label="Quem fez" aria-invalid=${this._missing === "nome" ? "true" : "false"} aria-describedby="missing-nome" .value=${f.nome} placeholder="A pessoa ou a empresa"
            @input=${(e) => ((this._missing = ""), this._setForm({ nome: e.target.value }))} />
          ${this._whatIsMissing("nome", "Escreva quem fez.")}
          ${f.id ? nothing : this._renderWhoAlreadyCame(f.nome, (c) => this._setForm({ nome: c.nome, fone: brPhone(c.fone) }))}
        </div>
        <label class="field">
          <span class="flabel">${icon("phone", "lbl-ic")}Telefone</span>
          <input type="text" inputmode="tel" maxlength="24" .value=${f.fone} placeholder=${houseDial() === "55" ? "Com o DDD" : ""} @input=${(e) => this._setForm({ fone: e.target.value })} />
        </label>
        <label class="field">
          <span class="flabel">${icon("banknote", "lbl-ic")}Valor</span>
          <input type="text" inputmode="decimal" maxlength="14" .value=${f.valor} placeholder="0,00" @input=${(e) => {
            const s = e.target.value.replace(/[^\d.,]/g, "");
            if (s !== e.target.value) e.target.value = s;
            this._setForm({ valor: s });
          }} />
        </label>
        <label class="field">
          <span class="flabel">${icon("wrench", "lbl-ic")}O que foi feito</span>
          <textarea rows="2" maxlength="${TEXT}" .value=${f.oque} @input=${(e) => this._setForm({ oque: e.target.value })}></textarea>
        </label>
        ${this._equipsOn()
          ? html`<div class="field" data-varios="Vários equipamentos">
              <span class="flabel">${icon("package", "lbl-ic")}${f.equips.length > 1 ? "Equipamentos" : "Equipamento"}</span>
              ${renderEquipPicker({
                lit: { html, nothing },
                icon,
                items: this._equipItems(),
                roomField: false,
                room: null,
                roomName: "",
                value: f.equips,
                query: f.equipQ || "",
                more: !!f.equipMore,
                adding: !!f.equipAdding,
                autofocus: !!f.equipAdding,
                onQuery: (q) => this._setForm({ equipQ: q, equipMore: false }),
                onMore: () => this._setForm({ equipMore: true }),
                onAdd: () => this._setForm({ equipAdding: true, equipQ: "", equipMore: false }),
                onPick: (id) => this._setForm({ equips: [...f.equips, id], equipQ: "", equipMore: false, equipAdding: false }),
                onRemove: (id) => this._setForm({ equips: f.equips.filter((x) => x !== id) }),
              })}
            </div>`
          : nothing}
        <div class="field">
          <span class="flabel">${icon("calendar", "lbl-ic")}Quando</span>
          <div class="chip-row grid">
            ${[[today, "Hoje", "sun"], [yesterday, "Ontem", "calendar"]].map(([d, n, ic]) => html`<button type="button" class="pick ${f.data === d ? "on" : ""}" @click=${() => this._repairDate(d)}>${icon(ic)}<span>${n}</span></button>`)}
            <button type="button" class="pick ${![today, yesterday].includes(f.data) ? "on" : ""}" aria-expanded=${f.calOpen === "data" ? "true" : "false"} @click=${() => this._repairCal("data")}>${icon("calendar")}<span>${[today, yesterday].includes(f.data) ? "Outra data" : brDay(f.data)}</span></button>
          </div>
          ${cal("data", (d) => this._repairDate(d > today ? today : d))}
        </div>
        <div class="field">
          <span class="flabel">${icon("shield-check", "lbl-ic")}Garantia do serviço</span>
          <div class="chip-row grid">
            ${guarantees().map(([k, n, until]) => html`<button type="button" class="pick ${f.gar === k ? "on" : ""}" @click=${() => this._setForm({ gar: k, garantia: until(f.data), cal: null, calOpen: "" })}>${icon("shield-check")}<span>${n}</span></button>`)}
            <button type="button" class="pick ${f.gar === "outra" ? "on" : ""}" aria-expanded=${f.calOpen === "garantia" ? "true" : "false"} @click=${() => this._repairCal("garantia")}>${icon("calendar")}<span>${f.gar === "outra" ? brDay(f.garantia) : "Outra data"}</span></button>
            <button type="button" class="pick ${f.gar === "nao" ? "on" : ""}" @click=${() => this._setForm({ gar: "nao", garantia: null, cal: null, calOpen: "" })}>${icon("x")}<span>Nenhuma</span></button>
          </div>
          ${cal("garantia", (d) => this._setForm({ garantia: d < f.data ? f.data : d, gar: whichWarranty(f.data, d < f.data ? f.data : d), cal: null, calOpen: "" }))}
          ${f.garantia ? html`<p class="field-hint">${icon("info")}<span>Até ${brDay(f.garantia)}${f.gar === "lei" ? ", o prazo da lei para reclamar do serviço" : ""}.</span></p>` : nothing}
        </div>
        ${f.noGerencia
          ? html`<p class="field-hint">${icon("wallet")}<span>O gasto já foi para o GerencIA. Se o valor mudar, mude lá também.</span></p>`
          : gerencia && value
            ? html`<div class="row switch-row repair-spending">
                <div class="grow"><div class="label">${icon("wallet", "lbl-ic")}Lançar no GerencIA</div><div class="hint" style="white-space:normal">Entra como despesa paga, no dia do conserto.</div></div>
                <label class="switch"><input type="checkbox" switch role="switch" .checked=${!!f.gasto} @change=${(e) => this._setForm({ gasto: e.target.checked })} aria-label="Lançar no GerencIA" /><span class="track"></span></label>
              </div>`
            : nothing}
        ${this._noticeSave(f)}
        <div class="sheet-actions">
          ${f.id ? html`<button class="btn danger" ?disabled=${!!f.busy} @click=${() => this._deletesRepair(f.id)} aria-label="Apagar">${icon("trash")}</button>` : nothing}
          ${f.depois ? html`<button class="btn outline" ?disabled=${!!f.busy} @click=${() => this._closeSheet()}>${icon("x")}Agora não</button>` : nothing}
          <button class="btn primary" ?disabled=${!!f.busy} @click=${() => this._saveRepair()}>${this._icSave(f, "salvar", "check")}Salvar</button>
        </div>
      `;
    }

    async _saveRepair() {
      const f = this._form;
      if (f.busy) return;
      if (!f.nome.trim()) {
        this._missing = "nome";
        this.requestUpdate();
        await this.updateComplete;
        const el = this.renderRoot && this.renderRoot.querySelector(".sheet [data-obrigatorio]");
        if (el) el.scrollIntoView({ block: "center" });
        return;
      }
      if (!phoneWorks(f.fone)) return this._saveSays({ erro: houseDial() === "55" ? "Confira o telefone: ele precisa do DDD." : "Confira o telefone." });
      const value = brlOf(f.valor);
      const expense = !!(f.gasto && value && !f.noGerencia && this._consertos && this._consertos.gerencia);
      const request = { gasto: expense, conserto: { id: f.id || f.novo, nome: f.nome, fone: f.fone, valor: value || null, oque: f.oque, itens: f.equips, data: f.data, garantia: f.garantia } };
      // a resposta que se perdeu: o mesmo conserto vai com o mesmo número, e nem ele nem o gasto entram em dobro
      const says = JSON.stringify(request);
      const sent = f.enviado && f.enviado.diz === says ? f.enviado : { diz: says, n: number() };
      this._setForm({ busy: "salvar", erro: "", enviado: sent });
      let r;
      try {
        r = await this.hass.callWS({ type: "resolvia/consertos/set", n: sent.n, ...request });
      } catch (err) {
        if (this._sheet === "conserto") this._setForm({ busy: "", erro: failedMsg("Não consegui guardar o conserto.", err) });
        return;
      }
      this._consertos = r;
      this._haptic("success");
      if (this._sheet === "conserto") this._closeSheet();
      this._showToast(r.falhou ? `Conserto guardado, sem o gasto. ${r.falhou}` : r.valor_mudou ? "Conserto guardado. O gasto já estava no GerencIA com o valor de antes: mude lá também." : expense ? "Conserto guardado. O gasto foi para o GerencIA." : "Conserto guardado");
    }

    async _deletesRepair(id) {
      const was = this._repairsList().find((c) => c.id === id);
      this._closeSheet();
      if (!was) return;
      try {
        this._consertos = await this.hass.callWS({ type: "resolvia/consertos/del", conserto: id });
        this.requestUpdate();
        this._showToast("Conserto apagado", {
          label: "Desfazer",
          run: async () => {
            try {
              this._consertos = await this.hass.callWS({ type: "resolvia/consertos/set", n: number(), conserto: was, volta: true });
              this.requestUpdate();
            } catch (err) {
              this._showToast(failedMsg("O conserto não voltou.", err));
            }
          },
        });
      } catch (err) {
        this._showToast(failedMsg("Não consegui apagar o conserto.", err));
      }
    }

    // ------------------------------------------------------------ Mais › Consertos

    _repairsStatus() {
      const l = this._repairsList();
      const na = l.filter((c) => c.garantia && dayDiff(c.garantia) >= 0).length;
      return l.length ? { text: `${plural(l.length, "conserto", "consertos")}${na ? ` · ${na} na garantia` : ""}` } : null;
    }

    _renderRepairs() {
      const l = this._repairsList();
      return html`<div class="panel" id="consertos">
        ${this._secHead("wrench", "Quem consertou")}
        ${l.length
          ? html`<div class="data-list repairs">
              ${l.map((c) => html`<div class="data-item">
                <button type="button" class="repair" @click=${() => this._openRepair(c)}>
                  <b>${c.nome}</b>
                  ${c.oque ? html`<span>${c.oque}</span>` : nothing}
                  <span>${[...this._repairItems(c), brDay(c.data), brlBR(c.valor)].filter(Boolean).join(" · ")}</span>
                  ${this._warrantySays(c)}
                </button>
                ${this._repairWhatsapp(c)}
              </div>`)}
            </div>`
          : html`<p class="sheet-note top">${this._consertos ? "Nenhum conserto guardado. Ao concluir um serviço externo, o ResolvIA pergunta quem fez." : "Carregando…"}</p>`}
      </div>
      <div class="btn-row sec-actions new-end"><button class="btn new-button" @click=${() => this._openRepair()}>${icon("plus")}Novo conserto</button></div>`;
    }
  };
