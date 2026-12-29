// O carro pelos quilômetros: os carros em Mais › Família, a janela de cada um (anotar o painel, as manutenções e as leituras), o Quilômetros da
// manutenção, a pergunta do Feito e a do Agora. As contas ficam em services/carro-regras.js.
import { html, nothing, unsafeSVG } from "../../../vendor/lit-all.min.js";
import { ICONS } from "../../helpers/icons.js";
import { acharCarro, CADA_KM_MAX, CADA_KM_MIN, comLeitura, KM_CADA, kmNoDia, kmTexto, lerKm, MAX_CARROS, MES_MAX, POR_MES, proximaVez } from "../../../../rootfs/app/services/carro-regras.js";
import { addEvery, milhar } from "../../../../rootfs/app/services/kinds.js";
import { datePickField } from "../../components/datepick.js";
import { dateShort, fromYmd, naoDeu, ymd } from "../../helpers/util.js";

const icon = (name, cls = "") =>
  html`<svg class="i ${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${unsafeSVG(ICONS[name])}</svg>`;
const sim = (x) => (x ? "true" : "false");
const LEITURAS = 6; // na janela do carro, de início

/** «faltam 800 km», «passou 230 km»: quanto falta para a manutenção, pelo que o carro anda. */
export const kmFalta = (m) => (m.falta == null ? "" : m.falta > 0 ? `faltam ${kmTexto(m.falta)}` : m.falta === 0 ? "chegou nos quilômetros" : `passou ${kmTexto(-m.falta)}`);

export const CarroMixin = (Base) =>
  class extends Base {
    _carrosOn() {
      return this._app("carros_on", null) === true;
    }

    _carros() {
      return (this._carrosOn() && this._ix().carros) || [];
    }

    // ---------------------------------------------------------------- Opções › Família e Mais › Família

    _renderCarrosOpcoes() {
      return html`<div class="row switch-row">
        <div class="grow"><div class="label">Carro pelos quilômetros</div><div class="hint">A manutenção vence pelo tempo ou pelos quilômetros, o que vier primeiro.</div></div>
        <label class="switch"><input type="checkbox" switch role="switch" .checked=${this._carrosOn()} @change=${(e) => this._saveAppPrefs({ carros_on: e.target.checked ? true : null })} aria-label="Carro pelos quilômetros" /><span class="track"></span></label>
      </div>`;
    }

    _carroLinha(c) {
      const now = new Date(this._now);
      return c.km == null ? "Sem os quilômetros do painel" : `${kmTexto(c.km)} em ${dateShort(fromYmd(c.em), now)}`;
    }

    _renderCarrosPainel() {
      if (!this._carrosOn()) return nothing;
      const l = this._carros();
      return html`<div class="panel" id="carros">
        ${this._secHead("car", "Carros")}
        ${l.length
          ? html`<div class="field people-field">
              ${l.map((c) => html`<button type="button" class="row person-row" @click=${() => this._abreCarro(c.id)}>
                <span class="tile doc-ic">${icon("car")}</span>
                <span class="grow"><div class="label">${c.nome}</div><div class="hint">${this._carroLinha(c)}</div></span>
                ${icon("chevron-right")}
              </button>`)}
            </div>`
          : nothing}
        ${l.length < MAX_CARROS ? html`<button type="button" class="add-line" @click=${() => this._abreCarroNovo()}>${icon("plus")}Novo carro</button>` : nothing}
      </div>`;
    }

    // ---------------------------------------------------------------- o Agora: a leitura que ficou velha

    _carrosPedem() {
      return !this._carrosOn() || this._fullOn() ? [] : this._carros().filter((c) => c.pede);
    }

    _renderCarroPede(c) {
      const now = new Date(this._now);
      return html`<div class="maint">
        <button type="button" class="maint-main" @click=${() => this._abreCarro(c.id)}>
          <span class="tile doc-ic">${icon("car")}</span>
          <span class="maint-tx"><b>Quantos quilômetros tem o ${c.nome}?</b><small>${c.em ? `última leitura em ${dateShort(fromYmd(c.em), now)}` : "nenhuma leitura do painel"}</small></span>
        </button>
        <button type="button" class="dose-btn later" @click=${() => this._abreCarro(c.id)}>${icon("pencil")}Anotar</button>
      </div>`;
    }

    // ---------------------------------------------------------------- a janela de um carro

    _abreCarro(id) {
      this._openSheet("carro", { id, km: "", em: ymd(new Date(this._now)), todas: false });
    }

    /** O número do painel: só os algarismos, com os pontos dos milhares ao sair do campo. */
    _kmCampo({ rotulo, valor, muda, id, exemplo = "", obrigatorio = "", envia = null }) {
      return html`<input type="text" inputmode="numeric" maxlength="9" id=${id} aria-label=${rotulo} placeholder=${exemplo ? `Ex.: ${exemplo}` : nothing} autocomplete="off"
        data-obrigatorio=${obrigatorio || nothing} aria-required=${obrigatorio ? "true" : nothing} aria-invalid=${sim(!!obrigatorio && this._falta === obrigatorio)}
        .value=${String(valor ?? "")} @input=${(e) => muda(e.target.value.replace(/[^\d.]/g, ""))} @keydown=${(e) => envia && e.key === "Enter" && !e.isComposing && envia()} />`;
    }

    _renderCarroSheet() {
      const f = this._form;
      const c = this._carros().find((x) => x.id === f.id);
      if (!c) return html`${this._sheetHead("Carro", null, "car")}<p class="empty-line">Esse carro já não está na lista.</p>`;
      const now = new Date(this._now);
      const hoje = ymd(now);
      const dele = (this._ix().maint || []).filter((m) => m.km && (acharCarro(this._carros(), m.carro) || {}).id === c.id);
      const leituras = [...c.leituras].reverse();
      const mostra = f.todas ? leituras : leituras.slice(0, LEITURAS);
      return html`${this._sheetHead(c.nome, null, "car")}
        <div class="ev-facts">
          <div class="fact">${icon("car")}<span><b>${c.km == null ? "Sem os quilômetros do painel" : kmTexto(c.km)}</b>${c.em ? ` em ${dateShort(fromYmd(c.em), now)}` : ""}</span></div>
          <div class="fact">${icon("trending-up")}<span>Anda ${kmTexto(c.porMes)} por mês${c.medido ? "" : ", como você disse"}</span></div>
          ${c.sensor ? html`<div class="fact">${icon("house")}<span>Lê o painel pelo Home Assistant</span></div>` : nothing}
        </div>
        <div class="field"><span class="flabel">Quilômetros no painel</span>
          ${this._kmCampo({ rotulo: "Quilômetros no painel", valor: f.km, muda: (km) => this._setForm({ km }), id: "carro-km", exemplo: kmNoDia(c, hoje) ? kmTexto(kmNoDia(c, hoje)).replace(/\u00a0km$/, "") : "45.230", obrigatorio: "km", envia: () => this._anotaKm() })}
        </div>
        ${datePickField("Dia da leitura", f.em, (em) => em && this._setForm({ em }), { kind: "passado", max: hoje, weekStart: this._app("week_start", 1), bid: "carro-em" })}
        <div class="field"><span class="flabel">Manutenções</span>
          ${dele.length
            ? html`<div class="maint-list">${dele.map((m) => this._renderMaintRow(m))}</div>`
            : html`<p class="field-hint">${icon("info")}<span>Nenhuma pelos quilômetros. Numa manutenção, escolha os <b>Quilômetros</b> e este carro.</span></p>`}
        </div>
        ${leituras.length
          ? html`<div class="field"><span class="flabel">Leituras</span>
              <div class="opt-rows">${mostra.map((l) => html`<div class="row" data-leitura>
                <div class="grow"><div class="label">${kmTexto(l.km)}</div><div class="hint">${dateShort(fromYmd(l.em), now)}${l.de === "carro" ? " · pelo Home Assistant" : ""}</div></div>
                <button type="button" class="icon-btn" aria-label="Tirar a leitura de ${dateShort(fromYmd(l.em), now)}" @click=${() => this._tiraKm(c, l)}>${icon("x")}</button>
              </div>`)}</div>
              ${leituras.length > LEITURAS && !f.todas ? html`<button type="button" class="add-line" @click=${() => this._setForm({ todas: true })}>${icon("chevron-down")}Mostrar mais (${leituras.length - LEITURAS})</button>` : nothing}
            </div>`
          : nothing}
        <div class="sheet-actions">
          <button type="button" class="btn outline" @click=${() => this._abreCarroEd(c)}>${icon("pencil")}Editar</button>
          <button type="button" class="btn primary" ?disabled=${f.saving} @click=${() => this._anotaKm()}>${icon("check")}${f.saving ? "Salvando…" : "Anotar"}</button>
        </div>`;
    }

    /** O erro da leitura (o número menor que o de antes), dito antes de salvar. */
    _kmErro(c, km, em) {
      try {
        comLeitura(c, { em, km }, ymd(new Date(this._now)));
        return "";
      } catch (err) {
        return err.message;
      }
    }

    _mudaramTexto(l) {
      const now = new Date(this._now);
      return (l || []).length ? `. ${l[0].nome}: agora ${dateShort(fromYmd(l[0].dia), now)}${l.length > 1 ? ` e mais ${l.length - 1}` : ""}` : "";
    }

    async _anotaKm() {
      const f = this._form;
      const c = this._carros().find((x) => x.id === f.id);
      if (f.saving || !c) return;
      const erro = this._kmErro(c, f.km, f.em);
      if (erro) return this._showToast(erro), this._recusar("km");
      this._setForm({ saving: true });
      try {
        const r = await this.api.carroAnota(c.id, lerKm(f.km), f.em);
        this._haptic("success");
        this._showToast(`${c.nome}: ${kmTexto(r.leitura.km)}${this._mudaramTexto(r.mudaram)}`, { label: "Desfazer", run: () => this._carroTenta(this.api.carroTira(c.id, r.leitura.em)) });
        if (this._sheet === "carro") this._setForm({ km: "", saving: false });
      } catch (err) {
        if (this._sheet === "carro") this._setForm({ saving: false });
        this._showToast(naoDeu("Não consegui anotar", err));
      }
    }

    _carroTenta(p) {
      return p.catch((err) => this._showToast(naoDeu("Não consegui", err)));
    }

    async _tiraKm(c, l) {
      try {
        await this.api.carroTira(c.id, l.em);
        this._haptic("light");
        this._showToast(`${kmTexto(l.km)}: leitura apagada`, { label: "Desfazer", run: () => this._carroTenta(this.api.carroAnota(c.id, l.km, l.em)) });
      } catch (err) {
        this._showToast(naoDeu("Não consegui apagar", err));
      }
    }

    // ---------------------------------------------------------------- o cadastro

    _abreCarroNovo(volta = "") {
      this._carroSensores();
      this._openSubSheet("carro-ed", { id: "", nome: "", km: "", porMes: 1000, mesOutro: false, sensor: "", medido: false, volta });
    }

    _abreCarroEd(c) {
      this._carroSensores();
      const porMes = c.por_mes || 1000;
      this._openSubSheet("carro-ed", { id: c.id, nome: c.nome, km: "", porMes, mesOutro: !POR_MES.includes(porMes), sensor: c.sensor || "", medido: c.medido, volta: "" });
    }

    /** Os sensores do Home Assistant que marcam os quilômetros; sem nenhum, a escolha não aparece. */
    async _carroSensores() {
      try {
        this._carroSens = await this.api.carroSensores();
      } catch {
        this._carroSens = this._carroSens || [];
      }
      this.requestUpdate();
    }

    _renderCarroEdSheet() {
      const f = this._form;
      const sens = this._carroSens || [];
      const perdido = f.sensor && !sens.some((s) => s.id === f.sensor) ? [{ id: f.sensor, nome: f.sensor, km: null }] : [];
      const enter = (e) => e.key === "Enter" && !e.isComposing && this._saveCarro();
      return html`${this._sheetHead(f.id ? "Editar carro" : "Novo carro", () => this._voltarAoPai(), "car")}
        <label class="field"><span class="flabel">Nome</span>
          <input type="text" id="carro-nome" maxlength="40" data-obrigatorio="nome" aria-required="true" aria-invalid=${sim(this._falta === "nome")} placeholder="Ex.: Carro da Ana" autocomplete="off" .value=${f.nome} @input=${(e) => this._setForm({ nome: e.target.value })} @keydown=${enter} /></label>
        ${f.id || f.sensor
          ? nothing
          : html`<div class="field"><span class="flabel">Quilômetros no painel</span>
              ${this._kmCampo({ rotulo: "Quilômetros no painel", valor: f.km, muda: (km) => this._setForm({ km }), id: "carro-novo-km", exemplo: "45.230", obrigatorio: "km", envia: () => this._saveCarro() })}
            </div>`}
        ${sens.length || perdido.length
          ? html`<div class="field"><span class="flabel">Ligado ao Home Assistant</span>
              <div class="chip-row grid" role="radiogroup" aria-label="Ligado ao Home Assistant">
                <button type="button" class="pick ${f.sensor ? "" : "on"}" role="radio" aria-checked=${sim(!f.sensor)} @click=${() => this._setForm({ sensor: "" })}>${icon("x")}<span>Não</span></button>
                ${[...sens, ...perdido].map((s) => html`<button type="button" class="pick ${f.sensor === s.id ? "on" : ""}" role="radio" aria-checked=${sim(f.sensor === s.id)} @click=${() => this._setForm({ sensor: s.id })}>${icon("car")}<span>${s.nome}</span></button>`)}
              </div>
            </div>`
          : nothing}
        ${f.medido
          ? nothing
          : html`<div class="field"><span class="flabel">Quanto anda por mês</span>
              <div class="chip-row grid" role="radiogroup" aria-label="Quanto anda por mês">
                ${POR_MES.map((n) => { const on = !f.mesOutro && f.porMes === n; return html`<button type="button" class="pick ${on ? "on" : ""}" role="radio" aria-checked=${sim(on)} @click=${() => this._setForm({ porMes: n, mesOutro: false })}>${icon("trending-up")}<span>${kmTexto(n)}</span></button>`; })}
                <button type="button" class="pick ${f.mesOutro ? "on" : ""}" role="radio" aria-checked=${sim(f.mesOutro)} @click=${() => this._setForm({ mesOutro: true })}>${icon("pencil")}<span>Outro</span></button>
              </div>
              ${f.mesOutro ? this._kmOutro("Quilômetros por mês", f.porMes, (porMes) => this._setForm({ porMes }), 1, MES_MAX) : nothing}
              <p class="field-hint">${icon("info")}<span>Vale até o CronologIA aprender com as leituras.</span></p>
            </div>`}
        <div class="sheet-actions">
          ${f.id ? html`<button type="button" class="btn danger lixeira" @click=${() => this._apagaCarro()} aria-label="Apagar">${icon("trash")}</button>` : nothing}
          <button type="button" class="btn primary" ?disabled=${f.saving} @click=${() => this._saveCarro()}>${icon("check")}${f.saving ? "Salvando…" : "Salvar"}</button>
        </div>`;
    }

    /** A linha do Outro, em quilômetros. */
    _kmOutro(rotulo, valor, muda, min, max) {
      const n = lerKm(valor);
      const bom = n !== null && n >= min && n <= max;
      return html`<div class="time-row outro-row" data-do-outro>
          <input type="text" inputmode="numeric" maxlength="7" class="num-input km" aria-label=${rotulo} aria-invalid=${sim(!bom)} .value=${typeof valor === "number" ? milhar(valor) : String(valor ?? "")} @input=${(e) => muda(e.target.value.replace(/[^\d.]/g, ""))} />
          <span class="tl">quilômetros</span>
        </div>
        ${bom ? nothing : html`<span class="field-hint outro-faixa" role="status">${icon("info")}<span>De ${kmTexto(min)} a ${kmTexto(max)}.</span></span>`}`;
    }

    async _saveCarro() {
      const f = this._form;
      if (f.saving) return;
      const falta = (campo, frase) => (this._showToast(frase), this._recusar(campo));
      const nome = f.nome.replace(/\s+/g, " ").trim();
      if (!nome) return falta("nome", "Escreva o nome do carro");
      const km = lerKm(f.km);
      if (!f.id && !f.sensor && km === null) return falta("km", "Escreva os quilômetros do painel, como 45.230");
      const porMes = lerKm(f.porMes, MES_MAX);
      if (!porMes) return this._showToast("Diga quanto o carro anda por mês");
      this._setForm({ saving: true });
      try {
        const c = await this.api.carroSalva({ ...(f.id ? { id: f.id } : {}), nome, sensor: f.sensor, por_mes: porMes, ...(!f.id && km !== null ? { km } : {}) });
        this._haptic("success");
        this._showToast(`${c.nome}: salvo`);
        if (this._sheet === "carro-ed") this._voltarAoPai(f.volta === "manutencao" ? { carro: c.nome } : {});
      } catch (err) {
        if (this._sheet === "carro-ed") this._setForm({ saving: false });
        this._showToast(naoDeu("Não consegui salvar", err));
      }
    }

    async _apagaCarro() {
      const { id } = this._form;
      try {
        const c = await this.api.carroApaga(id);
        this._haptic("light");
        await this._closeSheet();
        this._showToast(`${c.nome}: apagado`, { label: "Desfazer", run: () => this._carroTenta(this.api.carroVolta(id)) });
      } catch (err) {
        this._showToast(naoDeu("Não consegui apagar", err));
      }
    }

    // ---------------------------------------------------------------- na manutenção

    /** O começo do formulário: o Quilômetros da manutenção (nenhum, numa nova). */
    _kmForm(k = {}) {
      return { km: k.km || 0, kmOutro: !!k.km && !KM_CADA.includes(k.km), carro: k.carro || "", kmFeita: k.kmFeita == null ? "" : kmTexto(k.kmFeita).replace(/\u00a0km$/, ""), kmEra: JSON.stringify([k.km || 0, k.carro || "", k.kmFeita ?? null]) };
    }

    /** O que o formulário diz dos quilômetros: {km, carro, kmFeita} ou {} (não conta). Com `erro`, recusa o que falta. */
    _kmDoForm(f, erro = false) {
      const nega = (campo, frase) => {
        if (erro) throw Object.assign(new Error(frase), { campo });
        return {};
      };
      if (!f.km && !f.kmOutro) return {};
      const km = lerKm(f.km);
      if (km === null || km < CADA_KM_MIN || km > CADA_KM_MAX) return nega("km", `Quilômetros: de ${kmTexto(CADA_KM_MIN)} a ${kmTexto(CADA_KM_MAX)}`);
      // com a opção desligada, ou o carro apagado, fica o que estava
      if (!this._carrosOn()) return { km, carro: f.carro, kmFeita: lerKm(f.kmFeita) };
      const c = acharCarro(this._carros(), f.carro);
      if (!c) return f.mode === "edit" && f.carro ? { km, carro: f.carro, kmFeita: lerKm(f.kmFeita) } : nega("carro", "Escolha o carro");
      const dito = lerKm(f.kmFeita);
      const ultima = f.mode === "edit" ? (f.history || [])[0] : f.last;
      const kmFeita = dito !== null ? dito : kmNoDia(c, ultima || ymd(new Date(this._now)));
      return kmFeita === null ? nega("kmFeita", "Escreva quantos quilômetros o carro tinha na última vez") : { km, carro: c.nome, kmFeita };
    }

    /** A próxima vez, no formulário: {dia, por}; null sem quilômetros (ou com o dia mudado pela pessoa). */
    _kmProxima(f, every) {
      const q = this._kmDoForm(f);
      const era = JSON.parse(f.kmEra || "[0]");
      if (!q.km && !era[0]) return null;
      if (f.mode === "edit" && (f.date !== f.dataEra || JSON.stringify([q.km || 0, q.carro || "", q.kmFeita ?? null]) === f.kmEra)) return null;
      const ultima = f.mode === "edit" ? (f.history || [])[0] : f.last || ymd(new Date(this._now));
      const tempo = ultima ? ymd(addEvery(fromYmd(ultima), every)) : f.date;
      return proximaVez(q, this._carros(), { tempo, hoje: ymd(new Date(this._now)) });
    }

    /** Os quilômetros da última vez, digitados numa manutenção nova, também são uma leitura do painel; false: o número não bate. */
    async _kmUltima(f) {
      const c = acharCarro(this._carros(), f.carro);
      const km = lerKm(f.kmFeita);
      if (f.mode !== "add" || !f.km || !c || km === null || !f.last || c.leituras.some((l) => l.em === f.last)) return true;
      const erro = this._kmErro(c, km, f.last);
      if (erro) {
        this._setForm({ saving: false });
        this._showToast(erro);
        this._recusar("kmFeita");
        return false;
      }
      await this.api.carroAnota(c.id, km, f.last).catch(() => {}); // sem ela, a manutenção vale do mesmo jeito
      return true;
    }

    _renderKmField() {
      const f = this._form;
      if (!this._carrosOn()) return nothing;
      const outro = !!f.kmOutro;
      const conta = !!f.km || outro;
      const l = this._carros();
      const c = acharCarro(l, f.carro);
      const ultima = f.mode === "edit" ? (f.history || [])[0] : f.last;
      const palpite = c && kmNoDia(c, ultima || ymd(new Date(this._now)));
      const poe = (km) => this._setForm({ km, kmOutro: false, ...(!f.carro && l.length === 1 ? { carro: l[0].nome } : {}) });
      return html`<div class="field"><span class="flabel">Quilômetros<span class="fl-val">· ${conta ? (lerKm(f.km) ? `a cada ${kmTexto(lerKm(f.km))}` : "…") : "não contar"}</span></span>
          <div class="chip-row grid" role="radiogroup" aria-label="Quilômetros">
            <button type="button" class="pick ${conta ? "" : "on"}" role="radio" aria-checked=${sim(!conta)} @click=${() => this._setForm({ km: 0, kmOutro: false })}>${icon("x")}<span>Não contar</span></button>
            ${KM_CADA.map((n) => { const on = !outro && f.km === n; return html`<button type="button" class="pick ${on ? "on" : ""}" role="radio" aria-checked=${sim(on)} @click=${() => poe(n)}>${icon("car")}<span>${kmTexto(n)}</span></button>`; })}
            <button type="button" class="pick ${outro ? "on" : ""}" role="radio" aria-checked=${sim(outro)} @click=${() => (poe(f.km || 20000), this._setForm({ kmOutro: true }))}>${icon("pencil")}<span>Outro</span></button>
          </div>
          ${outro ? this._kmOutro("De quantos em quantos quilômetros", f.km, (km) => this._setForm({ km }), CADA_KM_MIN, CADA_KM_MAX) : nothing}
        </div>
        ${conta
          ? html`<div class="field" data-obrigatorio="carro"><span class="flabel">Carro<span class="fl-val">· ${c ? c.nome : f.carro || "nenhum"}</span></span>
                <div class="chip-row grid" role="radiogroup" aria-label="Carro">
                  ${l.map((x) => html`<button type="button" class="pick ${c && c.id === x.id ? "on" : ""}" role="radio" aria-checked=${sim(!!c && c.id === x.id)} @click=${() => this._setForm({ carro: x.nome })}>${icon("car")}<span>${x.nome}</span></button>`)}
                  ${l.length < MAX_CARROS ? html`<button type="button" class="pick" @click=${() => this._abreCarroNovo("manutencao")}>${icon("plus")}<span>Novo carro</span></button>` : nothing}
                </div>
              </div>
              <div class="field"><span class="flabel">Quilômetros na última vez</span>
                ${this._kmCampo({ rotulo: "Quilômetros na última vez", valor: f.kmFeita, muda: (kmFeita) => this._setForm({ kmFeita }), id: "kf-kmfeita", exemplo: kmTexto(palpite || 35230).replace(/\u00a0km$/, ""), obrigatorio: palpite ? "" : "kmFeita" })}
                ${palpite && !f.kmFeita ? html`<p class="field-hint">${icon("info")}<span>Em branco, o CronologIA usa cerca de ${kmTexto(palpite)}.</span></p>` : nothing}
              </div>`
          : nothing}`;
    }

    /** As linhas da ficha de uma manutenção com quilômetros: quantos faltam e de quando é a leitura. */
    _kmFatos(m) {
      if (!m || !m.km || !this._carrosOn()) return [];
      const c = acharCarro(this._carros(), m.carro);
      const now = new Date(this._now);
      if (!c) return [["car", `${m.carro || "O carro"} não está em Mais › Família: só o tempo conta`]];
      if (m.limite == null) return [["car", `${c.nome}: anote os quilômetros do painel em Mais › Família`]];
      return [
        ["car", `${c.nome}: até ${kmTexto(m.limite)}, ${kmFalta(m)}`],
        ["info", `Última leitura do painel: ${kmTexto(c.km)} em ${dateShort(fromYmd(c.em), now)}`],
      ];
    }

    // ---------------------------------------------------------------- o Feito pergunta o painel

    /** Abre a pergunta antes do Feito; false quando não precisa (o carro lê sozinho, ou os quilômetros não contam). */
    _perguntaKm(m, by) {
      if (!m.km || m.kmDito !== undefined || !this._carrosOn()) return false;
      const c = acharCarro(this._carros(), m.carro);
      if (!c || c.sensor) return false;
      this._openSheet("kmfeito", { m, by, id: c.id, km: "" });
      return true;
    }

    _renderKmFeitoSheet() {
      const f = this._form;
      const c = this._carros().find((x) => x.id === f.id) || { nome: f.m.carro, leituras: [] };
      const palpite = kmNoDia(c, ymd(new Date(this._now)));
      return html`${this._sheetHead(f.m.summary, null, "wrench")}
        <div class="field"><span class="flabel">Quantos quilômetros tem o ${c.nome}?</span>
          ${this._kmCampo({ rotulo: "Quilômetros no painel", valor: f.km, muda: (km) => this._setForm({ km }), id: "kmfeito-km", exemplo: kmTexto(palpite || 45230).replace(/\u00a0km$/, ""), obrigatorio: "km", envia: () => this._feitoComKm() })}
          ${palpite ? html`<p class="field-hint">${icon("info")}<span>Sem o número, o CronologIA usa cerca de ${kmTexto(palpite)}.</span></p>` : nothing}
        </div>
        <div class="sheet-actions">
          <button type="button" class="btn outline" @click=${() => this._feitoComKm(true)}>${icon("x")}Não sei</button>
          <button type="button" class="btn primary" @click=${() => this._feitoComKm()}>${icon("check")}Feito</button>
        </div>`;
    }

    async _feitoComKm(naoSei = false) {
      const { m, by, id, km } = this._form;
      const c = this._carros().find((x) => x.id === id);
      const erro = !naoSei && c ? this._kmErro(c, km, ymd(new Date(this._now))) : "";
      if (erro) return this._showToast(erro), this._recusar("km");
      await this._closeSheet();
      this._maintDone({ ...m, kmDito: naoSei ? null : lerKm(km) }, by);
    }
  };
