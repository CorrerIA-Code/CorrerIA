// «Quanto resta do remédio» (as contas estão no services/medicine-stock.js): o Tenho em casa nas Opções do cadastro, quanto resta e o Comprei mais na
// ficha, e no cartão dos remédios do Agora o que acaba em 5 dias ou menos, com o Pôr na lista (a lista de compras do EconomIA; na lista, o mesmo
// toque tira). Sem o número preenchido, nada disso aparece. Mixed into <cronologia-app>.
import { html, nothing, unsafeSVG } from "../../../vendor/lit-all.min.js";
import { ICONS } from "../../helpers/icons.js";
import { clip, failedMsg } from "../../helpers/util.js";
import { medInfoKey } from "./medicine-info-ui.js";
import { parseKind } from "../../../../rootfs/app/services/kinds.js";
import { runsOutText, howMuchText, howMuchGoes, numberOf, total, HAS_MAX, LEAVE_MAX } from "../../../../rootfs/app/services/medicine-stock.js";

const icon = (name, cls = "") =>
  html`<svg class="i ${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${unsafeSVG(ICONS[name] || ICONS.pill)}</svg>`;

const lowercase = (t) => t.charAt(0).toLowerCase() + t.slice(1);
/** «12 comprimidos, acaba em 12 dias»; com doses que acabam antes da caixa, só o número. */
export const remainingText = (e) => [howMuchText(e.tem, e), lowercase(runsOutText(e))].filter(Boolean).join(", ");

/** O campo de quantidade: só números e a vírgula («7,5»); o que não é sai ao digitar. Devolve o que ficou. */
export const quantityOnly = (e) => {
  const t = e.target.value;
  const [integer, ...rest] = t.replace(/\./g, ",").replace(/[^\d,]/g, "").split(",");
  const v = rest.length ? `${integer},${rest.join("")}` : integer;
  if (v !== t) e.target.value = v;
  return v;
};

const inField = (n) => String(n).replace(".", ",");

export const StockMixin = (Base) =>
  class extends Base {
    /** O que há em casa deste remédio desta pessoa; null quando ela não conta. */
    _stockFor(name, who = "") {
      const key = medInfoKey(name || "", who || "");
      return (this._ix().estoque || []).find((e) => e.chave === key) || null;
    }

    /** Os que acabam em 5 dias ou menos, para o Agora (na Tela cheia, só as doses). */
    _runningOut() {
      return this._fullOn && this._fullOn() ? [] : (this._ix().estoque || []).filter((e) => e.acaba);
    }

    // ---------------------------------------------------------------- o cadastro

    /** Editar e Adicionar › Opções: o Tocar no silencioso, o Tenho em casa e, quando a dose não diz a quantidade («50 mg»), o Quantos vão em cada dose. */
    _renderStockForm(f) {
      const current = this._stockFor(f.title, f.who);
      const has = f.tem != null ? f.tem : current ? inField(current.tem) : "";
      const leaves = f.sai != null ? f.sai : inField((current && current.sai) || 1);
      const readData = howMuchGoes(f.dose);
      const n = numberOf(has);
      const field = (name, value, change) => html`<input type="text" inputmode="decimal" maxlength="8" class="num-input" aria-label=${name} .value=${value} @input=${(e) => this._setForm({ [change]: quantityOnly(e) })} />`;
      const notifies = f.alert && (this._app("alerts", null) || {}).meds !== false;
      const spoken = [notifies && f.alto ? "Toca no silencioso" : "", this._tagOf(f) ? "com etiqueta" : "", n != null ? `${howMuchText(n, readData || {})} em casa` : ""].filter(Boolean);
      return html`<div class="field" data-f="opcoes">
        <span class="flabel">Opções${spoken.length ? html`<span class="fl-val">· ${spoken.join(", ")}</span>` : nothing}</span>
        <div class="opt-rows">
          ${notifies
            ? html`<div class="row">
                <div class="grow"><div class="label">Tocar no silencioso</div><div class="hint">Se ninguém marcar Tomei, o segundo aviso toca como um despertador.</div></div>
                <label class="switch"><input type="checkbox" switch role="switch" .checked=${!!f.alto} @change=${(ev) => this._setForm({ alto: ev.target.checked })} aria-label="Tocar no silencioso" /><span class="track"></span></label>
              </div>`
            : nothing}
          <div class="row">
            <div class="grow"><div class="label">Tenho em casa</div><div class="hint">O Agora avisa 5 dias antes de acabar. Cada dose tomada desconta daqui.${readData && readData.un === "gota" ? " 1 ml tem cerca de 20 gotas." : ""}</div></div>
            ${field("Tenho em casa", has, "tem")}
          </div>
          ${has !== "" && !readData
            ? html`<div class="row">
                <div class="grow"><div class="label">Quantos vão em cada dose</div><div class="hint">Em comprimidos, cápsulas ou gotas.</div></div>
                ${field("Quantos vão em cada dose", leaves, "sai")}
              </div>`
            : nothing}
          ${this._renderTag(f)}
        </div>
      </div>`;
    }

    /** O que está errado no Tenho em casa e no Quantos vão em cada dose, para o Salvar dizer; "" quando está certo. */
    _stockError(f) {
      if (f.kind !== "remedio") return "";
      if (f.tem && numberOf(f.tem) == null) return `Tenho em casa: de 0 a ${howMuchText(HAS_MAX)}`;
      if (f.sai != null && f.tem !== "" && !howMuchGoes(f.dose) && numberOf(f.sai, LEAVE_MAX, 0.01) == null) return `Quantos vão em cada dose: mais que 0, até ${LEAVE_MAX}`;
      return "";
    }

    /** Só o Tenho em casa mudou na janela do Editar: grava o número, sem mexer na agenda (nem perguntar «só este dia?»). */
    _stockOnly(f) {
      const g = this._stores;
      if (f.kind !== "remedio" || f.mode !== "edit" || (f.tem == null && f.sai == null) || !g || g.sheet !== "form") return false;
      return JSON.stringify(g.chaves.map((k) => (k === "tem" || k === "sai" ? null : f[k]))) === g.sinal;
    }

    /** Grava o que a pessoa mudou nos dois campos. "" quando deu, ou a frase do erro (o remédio já está na agenda). */
    async _saveStockFromForm(f, { nome: name = f.title, quem: who = f.who } = {}) {
      if (f.kind !== "remedio" || (f.tem == null && f.sai == null)) return "";
      const current = this._stockFor(name, who);
      const has = f.tem != null ? f.tem : current ? current.tem : "";
      if (has === "" && !current) return "";
      try {
        await this.api.estoqueSave({ nome: name.trim(), quem: who || "", tem: has, sai: howMuchGoes(f.dose) ? "" : f.sai != null ? f.sai : (current && current.sai) || "" });
        return "";
      } catch (err) {
        return failedMsg("Não consegui gravar quanto há em casa", err);
      }
    }

    /** «Só este dia» muda a dose de um dia, e o que há em casa continua do remédio da série. */
    _seriesStock(f) {
      const raw = f.raw || {};
      const k = parseKind(raw.description) || {};
      return { nome: raw.summary || f.title, quem: k.who || "" };
    }

    // ---------------------------------------------------------------- a ficha

    _stockFact(e) {
      const x = this._stockFor(e.summary, e.kind.who);
      return x ? ["package", `Em casa: ${remainingText(x)}`] : null;
    }

    _renderStockActions(e) {
      const x = this._stockFor(e.summary, e.kind.who);
      if (!x) return nothing;
      const itemList = x.acaba || x.na_lista ? this._listBtn(x, "btn outline") : nothing;
      return html`<div class="kind-later stock-acts ${itemList === nothing ? "" : "two"}">${itemList}${this._boughtBtn(x, "btn outline")}</div>`;
    }

    _boughtBtn(x, cls) {
      return html`<button class="${cls} bought-more" aria-label="Comprei mais: ${x.nome}" @click=${() => this._openSubSheet("comprei", { chave: x.chave, nome: x.nome, quem: x.quem, n: "" })}>${icon("plus")}Comprei mais</button>`;
    }

    /** O botão que põe também tira. Sem o EconomIA que aceita pedidos daqui, não há botão. */
    _listBtn(x, cls) {
      if (!this._ix().compras) return nothing;
      const na = !!x.na_lista;
      return html`<button class="${cls} in-list ${na ? "on" : ""}" aria-pressed=${na ? "true" : "false"} aria-label="${na ? "Tirar da lista de compras" : "Pôr na lista de compras"}: ${x.nome}" ?disabled=${this._naListaIndo === x.chave} @click=${() => this._inList(x, !na)}>${icon("shopping-cart")}${na ? "Na lista" : "Pôr na lista"}</button>`;
    }

    async _inList(x, by, undoes = true) {
      if (this._naListaIndo) return;
      this._naListaIndo = x.chave;
      this.requestUpdate();
      try {
        const r = await this.api.stockList({ nome: x.nome, por: by, ...(undoes ? {} : { desfazer: true }) });
        this._haptic("success");
        this._showToast(r.texto || (r.na_lista ? `${clip(x.nome, 26)}: na lista de compras` : `${clip(x.nome, 26)}: saiu da lista de compras`), undoes ? { label: "Desfazer", run: () => this._inList(x, !by, false) } : null);
      } catch (err) {
        this._showToast(failedMsg(by ? "Não consegui pôr na lista" : "Não consegui tirar da lista", err));
      }
      this._naListaIndo = "";
      this.requestUpdate();
    }

    // ---------------------------------------------------------------- o Comprei mais

    _renderBoughtSheet() {
      const f = this._form;
      const x = (this._ix().estoque || []).find((e) => e.chave === f.chave) || { tem: 0 };
      const n = numberOf(f.n, HAS_MAX, 0.01);
      return html`${this._sheetHead("Comprei mais")}
        <label class="field">
          <span class="flabel">Quantos você comprou</span>
          <input type="text" inputmode="decimal" maxlength="8" data-obrigatorio="n" aria-required="true" aria-invalid=${this._missing === "n" ? "true" : "false"} .value=${f.n} placeholder="Ex.: 30" @input=${(e) => this._setForm({ n: quantityOnly(e) })} @keydown=${(e) => e.key === "Enter" && !e.isComposing && this._saveBought()} />
          ${x.un === "gota" ? html`<div class="field-hint">1 ml tem cerca de 20 gotas.</div>` : nothing}
        </label>
        <p class="next-line with-prev">${icon("package")}<span>${f.nome}${f.quem ? ` de ${f.quem}` : ""}: ${n ? html`fica com <b>${howMuchText(total(x.tem, n), x)}</b>` : html`<b>${howMuchText(x.tem, x)}</b> em casa`}</span></p>
        <div class="sheet-actions"><button class="btn primary" ?disabled=${f.saving} @click=${() => this._saveBought()}>${icon("check")}${f.saving ? "Salvando…" : "Salvar"}</button></div>`;
    }

    async _saveBought() {
      const f = this._form;
      if (f.saving) return;
      const n = numberOf(f.n, HAS_MAX, 0.01);
      if (n == null) {
        this._showToast("Escreva quantos você comprou");
        return this._refuse("n");
      }
      this._setForm({ saving: true });
      const src = { nome: f.nome, quem: f.quem };
      const unit = this._stockFor(f.nome, f.quem) || {};
      try {
        const r = await this.api.stockSum({ ...src, n });
        this._haptic("success");
        this._closeSheet();
        this._showToast(`${clip(f.nome, 26)}: ${howMuchText(r.tem, unit)} em casa`, { label: "Desfazer", run: () => this.api.stockSum({ ...src, n: -n }).catch((err) => this._showToast(err.message)) });
      } catch (err) {
        if (this._sheet === "comprei") this._setForm({ saving: false });
        this._showToast(failedMsg("Não consegui gravar", err));
      }
    }

    // ---------------------------------------------------------------- o Agora

    /** A ficha do remédio, na próxima vez dele. */
    _openStock(x) {
      const c = (this._ix().catalog || []).find((y) => y.kind === "remedio" && medInfoKey(y.summary, y.who || "") === x.chave);
      if (c) this._openIndexItem(c);
    }

    /** sub: embaixo das doses de hoje, no mesmo cartão. */
    _renderRunningOut(sub) {
      const l = this._runningOut();
      if (!l.length) return nothing;
      return html`${this._panelHead("package", l.some((x) => x.dias === 0 && !x.na_lista) ? "late" : "gold", "Remédios acabando", "", { cls: sub ? "sub" : "" })}
        ${l.map(
          (x) => html`<div class="bill ends ${x.dias === 0 && !x.na_lista ? "late" : ""}" data-chave=${x.chave}>
            <button class="bill-main" @click=${() => this._openStock(x)}>
              <span class="bill-due gerencia-notice-ic">${icon("pill")}</span>
              <span class="bill-tx"><b>${x.nome}</b><small>${[runsOutText(x), x.tem > 0 ? howMuchText(x.tem, x) : "", x.quem].filter(Boolean).join(" · ")}</small></span>
            </button>
            <div class="ends-bts">${this._listBtn(x, "dose-btn")}${this._boughtBtn(x, "dose-btn")}</div>
          </div>`,
        )}`;
    }
  };
