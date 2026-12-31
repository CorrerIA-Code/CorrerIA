// O carro pelos quilômetros: os carros em Mais › Família, a janela de cada um (anotar o painel, as manutenções e as leituras), o Quilômetros da
// manutenção, a pergunta do Feito e a do Agora. As contas ficam em services/car-rules.js.
import { html, nothing } from "../../../vendor/lit-all.min.js";
import { findCar, EVERY_KM_MAX, EVERY_KM_MIN, withReading, KM_EVERY, kmOnDay, kmText, readKm, MAX_CARS, MONTH_MAX, PER_MONTH, nextTime } from "../../../../rootfs/app/services/car-rules.js";
import { addEvery, thousands } from "../../../../rootfs/app/services/kinds.js";
import { datePickField } from "../../components/date-picker.js";
import { dateShort, fromYmd, failedMsg, ymd } from "../../helpers/util.js";
import { icon } from "../../helpers/icon.js";

const yes = (x) => (x ? "true" : "false");
const READINGS = 6; // na janela do carro, de início

/** «faltam 800 km», «passou 230 km»: quanto falta para a manutenção, pelo que o carro anda. */
export const kmMissing = (m) => (m.falta == null ? "" : m.falta > 0 ? `faltam ${kmText(m.falta)}` : m.falta === 0 ? "chegou nos quilômetros" : `passou ${kmText(-m.falta)}`);

export const CarMixin = (Base) =>
  class extends Base {
    _carsOn() {
      return this._app("carros_on", null) === true;
    }

    _carros() {
      return (this._carsOn() && this._ix().carros) || [];
    }

    // ---------------------------------------------------------------- Opções › Família e Mais › Família

    _renderCarsOptions() {
      return html`<div class="row switch-row">
        <div class="grow"><div class="label">Carro pelos quilômetros</div><div class="hint">A manutenção vence pelo tempo ou pelos quilômetros, o que vier primeiro.</div></div>
        <label class="switch"><input type="checkbox" switch role="switch" .checked=${this._carsOn()} @change=${(e) => this._saveAppPrefs({ carros_on: e.target.checked ? true : null })} aria-label="Carro pelos quilômetros" /><span class="track"></span></label>
      </div>`;
    }

    _carRow(c) {
      const now = new Date(this._now);
      return c.km == null ? "Sem os quilômetros do painel" : `${kmText(c.km)} em ${dateShort(fromYmd(c.em), now)}`;
    }

    _renderCarsPanel() {
      if (!this._carsOn()) return nothing;
      const l = this._carros();
      return html`<div class="panel" id="carros">
        ${this._secHead("car", "Carros")}
        ${l.length
          ? html`<div class="field people-field">
              ${l.map((c) => html`<button type="button" class="row person-row" @click=${() => this._openCar(c.id)}>
                <span class="tile doc-ic">${icon("car")}</span>
                <span class="grow"><div class="label">${c.nome}</div><div class="hint">${this._carRow(c)}</div></span>
                ${icon("chevron-right")}
              </button>`)}
            </div>`
          : nothing}
        ${l.length < MAX_CARS ? html`<button type="button" class="add-line" @click=${() => this._openNewCar()}>${icon("plus")}Novo carro</button>` : nothing}
      </div>`;
    }

    // ---------------------------------------------------------------- o Agora: a leitura que ficou velha

    _carsAsk() {
      return !this._carsOn() || this._fullOn() ? [] : this._carros().filter((c) => c.pede);
    }

    _renderCarAsks(c) {
      const now = new Date(this._now);
      return html`<div class="maint">
        <button type="button" class="maint-main" @click=${() => this._openCar(c.id)}>
          <span class="tile doc-ic">${icon("car")}</span>
          <span class="maint-tx"><b>Quantos quilômetros tem o ${c.nome}?</b><small>${c.em ? `última leitura em ${dateShort(fromYmd(c.em), now)}` : "nenhuma leitura do painel"}</small></span>
        </button>
        <button type="button" class="dose-btn later" @click=${() => this._openCar(c.id)}>${icon("pencil")}Anotar</button>
      </div>`;
    }

    // ---------------------------------------------------------------- a janela de um carro

    _openCar(id) {
      this._openSheet("carro", { id, km: "", em: ymd(new Date(this._now)), todas: false });
    }

    /** O número do painel: só os algarismos, com os pontos dos milhares ao sair do campo. */
    _kmField({ rotulo: label, valor: value, muda: change, id, exemplo: example = "", obrigatorio: requiredField = "", envia: sends = null }) {
      return html`<input type="text" inputmode="numeric" maxlength="11" id=${id} aria-label=${label} placeholder=${example ? `Ex.: ${example}` : nothing} autocomplete="off"
        data-obrigatorio=${requiredField || nothing} aria-required=${requiredField ? "true" : nothing} aria-invalid=${yes(!!requiredField && this._missing === requiredField)}
        .value=${String(value ?? "")} @input=${(e) => change(e.target.value.replace(/[^\d.]/g, ""))} @keydown=${(e) => sends && e.key === "Enter" && !e.isComposing && sends()} />`;
    }

    _renderCarSheet() {
      const f = this._form;
      const c = this._carros().find((x) => x.id === f.id);
      if (!c) return html`${this._sheetHead("Carro", null, "car")}<p class="empty-line">Esse carro já não está na lista.</p>`;
      const now = new Date(this._now);
      const today = ymd(now);
      const dele = (this._ix().maint || []).filter((m) => m.km && (findCar(this._carros(), m.carro) || {}).id === c.id);
      const readings = [...c.leituras].reverse();
      const shows = f.todas ? readings : readings.slice(0, READINGS);
      return html`${this._sheetHead(c.nome, null, "car")}
        <div class="ev-facts">
          <div class="fact">${icon("car")}<span><b>${c.km == null ? "Sem os quilômetros do painel" : kmText(c.km)}</b>${c.em ? ` em ${dateShort(fromYmd(c.em), now)}` : ""}</span></div>
          <div class="fact">${icon("trending-up")}<span>Anda ${kmText(c.porMes)} por mês${c.medido ? "" : ", como você disse"}</span></div>
          ${c.sensor ? html`<div class="fact">${icon("house")}<span>Lê o painel pelo Home Assistant</span></div>` : nothing}
        </div>
        <div class="field"><span class="flabel">Quilômetros no painel</span>
          ${this._kmField({ rotulo: "Quilômetros no painel", valor: f.km, muda: (km) => this._setForm({ km }), id: "carro-km", exemplo: kmOnDay(c, today) ? kmText(kmOnDay(c, today)).replace(/\u00a0km$/, "") : "45.230", obrigatorio: "km", envia: () => this._noteKm() })}
        </div>
        ${datePickField("Dia da leitura", f.em, (at) => at && this._setForm({ em: at }), { kind: "passado", max: today, weekStart: this._app("week_start", 1), bid: "carro-em" })}
        <div class="field"><span class="flabel">Manutenções</span>
          ${dele.length
            ? html`<div class="maint-list">${dele.map((m) => this._renderMaintRow(m))}</div>`
            : html`<p class="field-hint">${icon("info")}<span>Nenhuma pelos quilômetros. Numa manutenção, escolha os <b>Quilômetros</b> e este carro.</span></p>`}
        </div>
        ${readings.length
          ? html`<div class="field"><span class="flabel">Leituras</span>
              <div class="opt-rows">${shows.map((l) => html`<div class="row" data-leitura>
                <div class="grow"><div class="label">${kmText(l.km)}</div><div class="hint">${dateShort(fromYmd(l.em), now)}${l.de === "carro" ? " · pelo Home Assistant" : ""}</div></div>
                <button type="button" class="icon-btn" aria-label="Tirar a leitura de ${dateShort(fromYmd(l.em), now)}" @click=${() => this._stripKm(c, l)}>${icon("x")}</button>
              </div>`)}</div>
              ${readings.length > READINGS && !f.todas ? html`<button type="button" class="add-line" @click=${() => this._setForm({ todas: true })}>${icon("chevron-down")}Mostrar mais (${readings.length - READINGS})</button>` : nothing}
            </div>`
          : nothing}
        <div class="sheet-actions">
          <button type="button" class="btn outline" @click=${() => this._openCarEdit(c)}>${icon("pencil")}Editar</button>
          <button type="button" class="btn primary" ?disabled=${f.saving} @click=${() => this._noteKm()}>${icon("check")}${f.saving ? "Salvando…" : "Anotar"}</button>
        </div>`;
    }

    /** O erro da leitura (o número menor que o de antes), dito antes de salvar. */
    _kmError(c, km, at) {
      try {
        withReading(c, { em: at, km }, ymd(new Date(this._now)));
        return "";
      } catch (err) {
        return err.message;
      }
    }

    _textChanged(l) {
      const now = new Date(this._now);
      return (l || []).length ? `. ${l[0].nome}: agora ${dateShort(fromYmd(l[0].dia), now)}${l.length > 1 ? ` e mais ${l.length - 1}` : ""}` : "";
    }

    async _noteKm() {
      const f = this._form;
      const c = this._carros().find((x) => x.id === f.id);
      if (f.saving || !c) return;
      const error = this._kmError(c, f.km, f.em);
      if (error) return this._showToast(error), this._refuse("km");
      this._setForm({ saving: true });
      // uma leitura por dia: a de antes, corrigida agora, volta no Desfazer
      const was = c.leituras.find((l) => l.em === f.em);
      try {
        const r = await this.api.carroAnota(c.id, readKm(f.km), f.em);
        this._haptic("success");
        this._showToast(`${c.nome}: ${kmText(r.leitura.km)}${this._textChanged(r.mudaram)}`, { label: "Desfazer", run: () => this._carTries(was ? this.api.carroAnota(c.id, was.km, was.em) : this.api.carRemoves(c.id, r.leitura.em)) });
        if (this._sheet === "carro") this._setForm({ km: "", saving: false });
      } catch (err) {
        if (this._sheet === "carro") this._setForm({ saving: false });
        this._showToast(failedMsg("Não consegui anotar", err));
      }
    }

    _carTries(p) {
      return p.catch((err) => this._showToast(failedMsg("Não consegui", err)));
    }

    async _stripKm(c, l) {
      try {
        await this.api.carRemoves(c.id, l.em);
        this._haptic("light");
        this._showToast(`${kmText(l.km)}: leitura apagada`, { label: "Desfazer", run: () => this._carTries(this.api.carroAnota(c.id, l.km, l.em)) });
      } catch (err) {
        this._showToast(failedMsg("Não consegui apagar", err));
      }
    }

    // ---------------------------------------------------------------- o cadastro

    _openNewCar(back = "") {
      this._carSensors();
      this._openSubSheet("carro-ed", { id: "", nome: "", km: "", porMes: 1000, mesOutro: false, sensor: "", medido: false, volta: back });
    }

    _openCarEdit(c) {
      this._carSensors();
      const byMonth = c.por_mes || 1000;
      this._openSubSheet("carro-ed", { id: c.id, nome: c.nome, km: "", porMes: byMonth, mesOutro: !PER_MONTH.includes(byMonth), sensor: c.sensor || "", medido: c.medido, volta: "" });
    }

    /** Os sensores do Home Assistant que marcam os quilômetros; sem nenhum, a escolha não aparece. */
    async _carSensors() {
      try {
        this._carroSens = await this.api.carSensors();
      } catch {
        this._carroSens = this._carroSens || [];
      }
      this.requestUpdate();
    }

    _renderCarEditSheet() {
      const f = this._form;
      const sens = this._carroSens || [];
      const lost = f.sensor && !sens.some((s) => s.id === f.sensor) ? [{ id: f.sensor, nome: f.sensor, km: null }] : [];
      const enter = (e) => e.key === "Enter" && !e.isComposing && this._saveCarInfo();
      return html`${this._sheetHead(f.id ? "Editar carro" : "Novo carro", () => this._backToParent(), "car")}
        <label class="field"><span class="flabel">Nome</span>
          <input type="text" id="car-name" maxlength="200" data-obrigatorio="nome" aria-required="true" aria-invalid=${yes(this._missing === "nome")} placeholder="Ex.: Carro da Ana" autocomplete="off" .value=${f.nome} @input=${(e) => this._setForm({ nome: e.target.value })} @keydown=${enter} /></label>
        ${f.id || f.sensor
          ? nothing
          : html`<div class="field"><span class="flabel">Quilômetros no painel</span>
              ${this._kmField({ rotulo: "Quilômetros no painel", valor: f.km, muda: (km) => this._setForm({ km }), id: "carro-novo-km", exemplo: "45.230", obrigatorio: "km", envia: () => this._saveCarInfo() })}
            </div>`}
        ${sens.length || lost.length
          ? html`<div class="field"><span class="flabel">Ligado ao Home Assistant</span>
              <div class="chip-row grid" role="radiogroup" aria-label="Ligado ao Home Assistant">
                <button type="button" class="pick ${f.sensor ? "" : "on"}" role="radio" aria-checked=${yes(!f.sensor)} @click=${() => this._setForm({ sensor: "" })}>${icon("x")}<span>Não</span></button>
                ${[...sens, ...lost].map((s) => html`<button type="button" class="pick ${f.sensor === s.id ? "on" : ""}" role="radio" aria-checked=${yes(f.sensor === s.id)} @click=${() => this._setForm({ sensor: s.id })}>${icon("car")}<span>${s.nome}</span></button>`)}
              </div>
            </div>`
          : nothing}
        ${f.medido
          ? nothing
          : html`<div class="field"><span class="flabel">Quanto anda por mês</span>
              <div class="chip-row grid" role="radiogroup" aria-label="Quanto anda por mês">
                ${PER_MONTH.map((n) => { const on = !f.mesOutro && f.porMes === n; return html`<button type="button" class="pick ${on ? "on" : ""}" role="radio" aria-checked=${yes(on)} @click=${() => this._setForm({ porMes: n, mesOutro: false })}>${icon("trending-up")}<span>${kmText(n)}</span></button>`; })}
                <button type="button" class="pick ${f.mesOutro ? "on" : ""}" role="radio" aria-checked=${yes(f.mesOutro)} @click=${() => this._setForm({ mesOutro: true })}>${icon("pencil")}<span>Outro</span></button>
              </div>
              ${f.mesOutro ? this._kmOther("Quilômetros por mês", f.porMes, (byMonth) => this._setForm({ porMes: byMonth }), 1, MONTH_MAX) : nothing}
              <p class="field-hint">${icon("info")}<span>Vale até o CronologIA aprender com as leituras.</span></p>
            </div>`}
        <div class="sheet-actions">
          ${f.id ? html`<button type="button" class="btn danger trash" @click=${() => this._deletesCar()} aria-label="Apagar">${icon("trash")}</button>` : nothing}
          <button type="button" class="btn primary" ?disabled=${f.saving} @click=${() => this._saveCarInfo()}>${icon("check")}${f.saving ? "Salvando…" : "Salvar"}</button>
        </div>`;
    }

    /** A linha do Outro, em quilômetros. */
    _kmOther(label, value, change, min, max) {
      const n = readKm(value);
      const bom = n !== null && n >= min && n <= max;
      return html`<div class="time-row other-row" data-do-outro>
          <input type="text" inputmode="numeric" maxlength="11" class="num-input km" aria-label=${label} aria-invalid=${yes(!bom)} .value=${typeof value === "number" ? thousands(value) : String(value ?? "")} @input=${(e) => change(e.target.value.replace(/[^\d.]/g, ""))} />
          <span class="tl">quilômetros</span>
        </div>
        ${bom ? nothing : html`<span class="field-hint other-strip" role="status">${icon("info")}<span>Um número a partir de ${kmText(min)}.</span></span>`}`;
    }

    async _saveCarInfo() {
      const f = this._form;
      if (f.saving) return;
      const missing = (field, sentence) => (this._showToast(sentence), this._refuse(field));
      const name = f.nome.replace(/\s+/g, " ").trim();
      if (!name) return missing("nome", "Escreva o nome do carro");
      const km = readKm(f.km);
      if (!f.id && !f.sensor && km === null) return missing("km", "Escreva os quilômetros do painel, como 45.230");
      const byMonth = readKm(f.porMes, MONTH_MAX);
      if (!byMonth) return this._showToast("Diga quanto o carro anda por mês");
      this._setForm({ saving: true });
      try {
        const c = await this.api.carSaves({ ...(f.id ? { id: f.id } : {}), nome: name, sensor: f.sensor, por_mes: byMonth, ...(!f.id && km !== null ? { km } : {}) });
        this._haptic("success");
        this._showToast(`${c.nome}: salvo`);
        if (this._sheet === "carro-ed") this._backToParent(f.volta === "manutencao" ? { carro: c.nome } : {});
      } catch (err) {
        if (this._sheet === "carro-ed") this._setForm({ saving: false });
        this._showToast(failedMsg("Não consegui salvar", err));
      }
    }

    async _deletesCar() {
      const { id, saving } = this._form;
      if (saving) return;
      const here = this._ofThisWindow({ saving: true });
      try {
        const c = await this.api.carDeletes(id);
        this._haptic("light");
        await this._closeSheet(here);
        this._showToast(`${c.nome}: apagado`, { label: "Desfazer", run: () => this._carTries(this.api.carReturns(id)) });
      } catch (err) {
        if (here()) this._setForm({ saving: false });
        this._showToast(failedMsg("Não consegui apagar", err));
      }
    }

    // ---------------------------------------------------------------- na manutenção

    /** O começo do formulário: o Quilômetros da manutenção (nenhum, numa nova). */
    _kmForm(k = {}) {
      return { km: k.km || 0, kmOutro: !!k.km && !KM_EVERY.includes(k.km), carro: k.carro || "", kmFeita: k.kmFeita == null ? "" : kmText(k.kmFeita).replace(/\u00a0km$/, ""), kmEra: JSON.stringify([k.km || 0, k.carro || "", k.kmFeita ?? null]) };
    }

    /** O que o formulário diz dos quilômetros: {km, carro, kmFeita} ou {} (não conta). Com `erro`, recusa o que falta. */
    _kmFromForm(f, error = false) {
      const deny = (field, sentence) => {
        if (error) throw Object.assign(new Error(sentence), { campo: field });
        return {};
      };
      if (!f.km && !f.kmOutro) return {};
      const km = readKm(f.km);
      if (km === null || km < EVERY_KM_MIN || km > EVERY_KM_MAX) return deny("km", `Quilômetros: um número a partir de ${kmText(EVERY_KM_MIN)}`);
      // com a opção desligada, ou o carro apagado, fica o que estava
      if (!this._carsOn()) return { km, carro: f.carro, kmFeita: readKm(f.kmFeita) };
      const c = findCar(this._carros(), f.carro);
      if (!c) return f.mode === "edit" && f.carro ? { km, carro: f.carro, kmFeita: readKm(f.kmFeita) } : deny("carro", "Escolha o carro");
      const spoken = readKm(f.kmFeita);
      const last = f.mode === "edit" ? (f.history || [])[0] : f.last;
      const kmDone = spoken !== null ? spoken : kmOnDay(c, last || ymd(new Date(this._now)));
      return kmDone === null ? deny("kmFeita", "Escreva quantos quilômetros o carro tinha na última vez") : { km, carro: c.nome, kmFeita: kmDone };
    }

    /** A próxima vez, no formulário: {dia, por}; null sem quilômetros (ou com o dia mudado pela pessoa). */
    _kmNext(f, every) {
      const q = this._kmFromForm(f);
      const was = JSON.parse(f.kmEra || "[0]");
      if (!q.km && !was[0]) return null;
      if (f.mode === "edit" && (f.date !== f.dataEra || JSON.stringify([q.km || 0, q.carro || "", q.kmFeita ?? null]) === f.kmEra)) return null;
      const last = f.mode === "edit" ? (f.history || [])[0] : f.last || ymd(new Date(this._now));
      const duration = last ? ymd(addEvery(fromYmd(last), every)) : f.date;
      return nextTime(q, this._carros(), { tempo: duration, hoje: ymd(new Date(this._now)) });
    }

    /** Os quilômetros da última vez, digitados numa manutenção nova, também são uma leitura do painel; false: o número não bate. */
    async _kmLast(f) {
      const c = findCar(this._carros(), f.carro);
      const km = readKm(f.kmFeita);
      if (f.mode !== "add" || !f.km || !c || km === null || !f.last || c.leituras.some((l) => l.em === f.last)) return true;
      const error = this._kmError(c, km, f.last);
      if (error) {
        this._setForm({ saving: false });
        this._showToast(error);
        this._refuse("kmFeita");
        return false;
      }
      await this.api.carroAnota(c.id, km, f.last).catch(() => {}); // sem ela, a manutenção vale do mesmo jeito
      return true;
    }

    _renderKmField() {
      const f = this._form;
      if (!this._carsOn()) return nothing;
      const other = !!f.kmOutro;
      const account = !!f.km || other;
      const l = this._carros();
      const c = findCar(l, f.carro);
      const last = f.mode === "edit" ? (f.history || [])[0] : f.last;
      const guess = c && kmOnDay(c, last || ymd(new Date(this._now)));
      const put = (km) => this._setForm({ km, kmOutro: false, ...(!f.carro && l.length === 1 ? { carro: l[0].nome } : {}) });
      return html`<div class="field"><span class="flabel">Quilômetros<span class="fl-val">· ${account ? (readKm(f.km) ? `a cada ${kmText(readKm(f.km))}` : "…") : "não contar"}</span></span>
          <div class="chip-row grid" role="radiogroup" aria-label="Quilômetros">
            <button type="button" class="pick ${account ? "" : "on"}" role="radio" aria-checked=${yes(!account)} @click=${() => this._setForm({ km: 0, kmOutro: false })}>${icon("x")}<span>Não contar</span></button>
            ${KM_EVERY.map((n) => { const on = !other && f.km === n; return html`<button type="button" class="pick ${on ? "on" : ""}" role="radio" aria-checked=${yes(on)} @click=${() => put(n)}>${icon("car")}<span>${kmText(n)}</span></button>`; })}
            <button type="button" class="pick ${other ? "on" : ""}" role="radio" aria-checked=${yes(other)} @click=${() => (put(f.km || 20000), this._setForm({ kmOutro: true }))}>${icon("pencil")}<span>Outro</span></button>
          </div>
          ${other ? this._kmOther("De quantos em quantos quilômetros", f.km, (km) => this._setForm({ km }), EVERY_KM_MIN, EVERY_KM_MAX) : nothing}
        </div>
        ${account
          ? html`<div class="field" data-obrigatorio="carro"><span class="flabel">Carro<span class="fl-val">· ${c ? c.nome : f.carro || "nenhum"}</span></span>
                <div class="chip-row grid" role="radiogroup" aria-label="Carro">
                  ${l.map((x) => html`<button type="button" class="pick ${c && c.id === x.id ? "on" : ""}" role="radio" aria-checked=${yes(!!c && c.id === x.id)} @click=${() => this._setForm({ carro: x.nome })}>${icon("car")}<span>${x.nome}</span></button>`)}
                  ${l.length < MAX_CARS ? html`<button type="button" class="pick" @click=${() => this._openNewCar("manutencao")}>${icon("plus")}<span>Novo carro</span></button>` : nothing}
                </div>
              </div>
              <div class="field"><span class="flabel">Quilômetros na última vez</span>
                ${this._kmField({ rotulo: "Quilômetros na última vez", valor: f.kmFeita, muda: (kmDone) => this._setForm({ kmFeita: kmDone }), id: "kf-kmfeita", exemplo: kmText(guess || 35230).replace(/\u00a0km$/, ""), obrigatorio: guess ? "" : "kmFeita" })}
                ${guess && !f.kmFeita ? html`<p class="field-hint">${icon("info")}<span>Em branco, o CronologIA usa cerca de ${kmText(guess)}.</span></p>` : nothing}
              </div>`
          : nothing}`;
    }

    /** As linhas da ficha de uma manutenção com quilômetros: quantos faltam e de quando é a leitura. */
    _kmFacts(m) {
      if (!m || !m.km || !this._carsOn()) return [];
      const c = findCar(this._carros(), m.carro);
      const now = new Date(this._now);
      if (!c) return [["car", `${m.carro || "O carro"} não está em Mais › Família: só o tempo conta`]];
      if (m.limite == null) return [["car", `${c.nome}: anote os quilômetros do painel em Mais › Família`]];
      return [
        ["car", `${c.nome}: até ${kmText(m.limite)}, ${kmMissing(m)}`],
        ["info", `Última leitura do painel: ${kmText(c.km)} em ${dateShort(fromYmd(c.em), now)}`],
      ];
    }

    // ---------------------------------------------------------------- o Feito pergunta o painel

    /** Abre a pergunta antes do Feito; false quando não precisa (o carro lê sozinho, ou os quilômetros não contam). */
    _askKm(m, by) {
      if (!m.km || m.kmDito !== undefined || !this._carsOn()) return false;
      const c = findCar(this._carros(), m.carro);
      if (!c || c.sensor) return false;
      this._openSheet("kmfeito", { m, by, id: c.id, km: "" });
      return true;
    }

    _renderKmDoneSheet() {
      const f = this._form;
      const c = this._carros().find((x) => x.id === f.id) || { nome: f.m.carro, leituras: [] };
      const guess = kmOnDay(c, ymd(new Date(this._now)));
      return html`${this._sheetHead(f.m.summary, null, "wrench")}
        <div class="field"><span class="flabel">Quantos quilômetros tem o ${c.nome}?</span>
          ${this._kmField({ rotulo: "Quilômetros no painel", valor: f.km, muda: (km) => this._setForm({ km }), id: "kmfeito-km", exemplo: kmText(guess || 45230).replace(/\u00a0km$/, ""), obrigatorio: "km", envia: () => this._doneWithKm() })}
          ${guess ? html`<p class="field-hint">${icon("info")}<span>Sem o número, o CronologIA usa cerca de ${kmText(guess)}.</span></p>` : nothing}
        </div>
        <div class="sheet-actions">
          <button type="button" class="btn outline" @click=${() => this._doneWithKm(true)}>${icon("x")}Não sei</button>
          <button type="button" class="btn primary" @click=${() => this._doneWithKm()}>${icon("check")}Feito</button>
        </div>`;
    }

    async _doneWithKm(dontKnow = false) {
      const { m, by, id, km } = this._form;
      const c = this._carros().find((x) => x.id === id);
      const error = !dontKnow && c ? this._kmError(c, km, ymd(new Date(this._now))) : "";
      if (error) return this._showToast(error), this._refuse("km");
      await this._closeSheet();
      this._maintDone({ ...m, kmDito: dontKnow ? null : readKm(km) }, by);
    }
  };
