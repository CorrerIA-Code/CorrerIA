// Peso, pressão e febre: a janela de cada pessoa e pet, com o gráfico e a lista, o Anotar medida, o cartão do Agora e as opções. As contas e a
// escala ficam em services/measure-rules.js; o que se guarda, em services/measures.js. O app mostra o número e nunca diz se está bom ou ruim.
import { html, keyed, nothing, svg, unsafeSVG } from "../../../vendor/lit-all.min.js";
import { ICONS } from "../../helpers/icons.js";
import { QUAIS, TIPOS, confere, doPeriodo, grafico, lerNumero, numero, quando, texto } from "../../../../rootfs/app/services/measure-rules.js";
import { foldText } from "../../../../rootfs/app/services/kinds.js";
import { corPessoa } from "./calendar-owners.js";
import { datePickField } from "../../components/date-picker.js";
import { outroBotao, outroLinha, vale } from "../now/other-number.js";
import { plural, ymd } from "../../helpers/util.js";
import { timeField } from "../../components/when-picker.js";

const icon = (name, cls = "") =>
  html`<svg class="i ${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${unsafeSVG(ICONS[name])}</svg>`;
const inicial = (n) => (n || "?").trim().charAt(0).toUpperCase();
const PRONTAS = [[30, "30 dias"], [90, "3 meses"], [365, "1 ano"], [0, "Tudo"]];
const MAX = { dias: 3650, semanas: 520, meses: 120, anos: 10 };
const DIAS = { dias: 1, semanas: 7, meses: 30, anos: 365 };
const VE = 30; // quantas linhas a lista mostra antes do Ver todas
const pad = (n) => String(n).padStart(2, "0");
const hm = (d) => `${pad(d.getHours())}:${pad(d.getMinutes())}`;
const dm = (s) => `${s.slice(8, 10)}/${s.slice(5, 7)}`;
/** «62,4 kg» por extenso, para quem ouve a tela: a pressão ganha a unidade. */
const dita = (m) => (m.t === "pressao" ? `${texto(m)} mmHg` : texto(m));

export const MedidasMixin = (Base) =>
  class extends Base {
    _medOpcoes() {
      return { on: false, celular: false, ...(this._app("medidas", null) || {}) };
    }

    _medAgora() {
      return this._now || Date.now();
    }

    /** As pessoas e os pets da casa e, depois, quem só tem medida (saiu da lista). */
    _medPessoas() {
      const casa = this._ix().people || [];
      const ditas = (this._ix().medidas || {}).pessoas || [];
      const de = (nome) => (ditas.find((x) => foldText(x.quem) === foldText(nome)) || {}).ultimas || [];
      return [
        ...casa.map((p) => ({ nome: p.name, pet: !!p.pet, ultimas: de(p.name) })),
        ...ditas.filter((x) => !casa.some((p) => foldText(p.name) === foldText(x.quem))).map((x) => ({ nome: x.quem, pet: false, ultimas: x.ultimas })),
      ];
    }

    _medAvatar(p) {
      return html`<span class="avatar pc" style=${corPessoa(this, p.nome)} aria-hidden="true">${p.pet ? icon("paw-print") : inicial(p.nome)}</span>`;
    }

    // ---------------------------------------------------------------- Mais › Família e o Agora

    _renderMedidasPainel() {
      const people = this._medPessoas();
      if (!this._medOpcoes().on || !people.length) return nothing;
      return html`<div class="panel" id="medidas">
        ${this._secHead("activity", "Peso, pressão e febre")}
        <div class="field people-field">
          ${people.map(
            (p) => html`<button type="button" class="row person-row" @click=${() => this._abreMedidas(p.nome)}>
              ${this._medAvatar(p)}
              <span class="grow"><div class="label">${p.nome}</div><div class="hint">${p.ultimas.length ? p.ultimas.map(texto).join(" · ") : "Nenhuma medida"}</div></span>
              ${icon("chevron-right")}
            </button>`,
          )}
        </div>
      </div>`;
    }

    /** No Agora: a última de cada um (dos últimos 60 dias) e o Anotar medida. Na Tela cheia, não: a sala não precisa ver. */
    _renderMedidasAgora() {
      if (!this._medOpcoes().on || this._fullOn()) return nothing;
      const l = this._medPessoas().map((p) => ({ ...p, ultimas: p.ultimas.filter((m) => m.recente) })).filter((p) => p.ultimas.length);
      return html`<div class="panel medidas" id="medidas-agora">
        ${this._panelHead("activity", "accent", "Peso, pressão e febre")}
        ${l.map(
          (p) => html`<button type="button" class="bill gav" @click=${() => this._abreMedidas(p.nome)}>
            ${this._medAvatar(p)}
            <span class="bill-tx"><b>${p.nome}</b><small>${p.ultimas.map((m) => `${texto(m)}, ${quando(m.em, this._medAgora())}`).join(" · ")}</small></span>
            ${icon("chevron-right")}
          </button>`,
        )}
        <div class="med-agora"><button type="button" class="btn outline" @click=${() => this._abreMedida("")}>${icon("plus")}Anotar medida</button></div>
      </div>`;
    }

    // ---------------------------------------------------------------- a janela

    _abreMedidas(quem) {
      this._openSheet("medidas", { quem, t: "", dias: 90, outro: null, todas: false });
      return this._leMedidas(quem);
    }

    async _leMedidas(quem) {
      if (!this._med || this._med.quem !== quem) this._med = { quem, lista: null, erro: "", remedios: [] };
      try {
        this._med = { ...this._med, lista: (await this.api.medidas(quem)).medidas, erro: "" };
      } catch (err) {
        if (this._med.quem === quem) this._med = { ...this._med, erro: err.message };
      }
      this.requestUpdate();
      // quando cada remédio começou: vem do calendário, depois, sem segurar a janela
      const r = this._med.lista && this._med.lista.length > 1 ? await this.api.folhaMedica().catch(() => null) : null;
      const p = r && r.pessoas.find((x) => foldText(x.nome) === foldText(quem));
      if (p && this._med.quem === quem) {
        this._med = { ...this._med, remedios: p.remedios || [] };
        this.requestUpdate();
      }
    }

    _renderMedidasSheet() {
      const f = this._form;
      const m = this._med || {};
      const head = this._sheetHead(`Medidas de ${f.quem}`, null, "activity");
      if (m.erro) return html`${head}<p class="field-hint" role="alert">${icon("circle-alert")}<span>${m.erro}</span></p><div class="sheet-actions"><button type="button" class="btn outline" @click=${() => this._leMedidas(f.quem)}>${icon("rotate-cw")}Tentar de novo</button></div>`;
      if (!m.lista) return html`${head}<p class="field-hint">Lendo as medidas…</p>`;
      let tipo = "";
      const anotar = html`<button type="button" class="btn primary" @click=${() => this._abreMedida(f.quem, tipo)}>${icon("plus")}Anotar medida</button>`;
      const tem = QUAIS.filter((t) => m.lista.some((x) => x.t === t));
      tipo = tem.includes(f.t) ? f.t : ([...m.lista].pop() || {}).t || "";
      if (!tipo) return html`${head}<p class="field-hint">${icon("info")}<span>Nenhuma medida anotada.</span></p><div class="sheet-actions">${anotar}</div>`;
      const dias = f.outro ? (vale(f.outro, MAX) ? Number(f.outro.n) * DIAS[f.outro.unit] : 0) : f.dias;
      const l = doPeriodo(m.lista, tipo, dias, this._medAgora());
      const fim = l[l.length - 1];
      const dif = tipo === "peso" && l.length > 1 ? Math.round((fim.v - l[0].v) * 100) / 100 : null;
      const vista = [...l].reverse().slice(0, f.todas ? undefined : VE);
      return html`${head}
        ${tem.length > 1
          ? html`<div class="field"><span class="flabel">Medida</span><div class="chip-row" role="group" aria-label="Medida">
              ${tem.map((t) => html`<button type="button" class="pick ${tipo === t ? "on" : ""}" aria-pressed=${tipo === t ? "true" : "false"} @click=${() => this._setForm({ t, todas: false })}>${icon(TIPOS[t].icone)}<span>${TIPOS[t].nome}</span></button>`)}
            </div></div>`
          : nothing}
        <div class="field"><span class="flabel">Período</span>
          <div class="chip-row cinco">
            ${PRONTAS.map(([d, nome]) => {
              const on = !f.outro && f.dias === d;
              return html`<button type="button" class="pick ${on ? "on" : ""}" aria-pressed=${on ? "true" : "false"} @click=${() => this._setForm({ dias: d, outro: null, todas: false })}>${icon("calendar-range")}<span>${nome}</span></button>`;
            })}
            ${outroBotao({ on: !!f.outro, abre: () => !f.outro && this._setForm({ outro: { n: 6, unit: "meses" } }) })}
          </div>
          ${f.outro ? outroLinha({ e: f.outro, max: MAX, antes: "Últimos", rotulo: "Quantos dias, semanas, meses ou anos", muda: (e) => this._setForm({ outro: e }) }) : nothing}
        </div>
        ${l.length
          ? html`<div class="field med-sec">
                ${keyed(tipo, html`<h4 class="flabel">${TIPOS[tipo].nome}</h4>`)}
                <div class="med-ultima"><b>${texto(fim)}</b><span>${quando(fim.em, this._medAgora())}${dif === null ? "" : ` · ${dif > 0 ? "+" : dif < 0 ? "−" : ""}${numero(Math.abs(dif))}\u00a0kg no período`}</span></div>
                ${this._renderMedGrafico(l, m.remedios)}
              </div>
              <div class="field med-sec med-lista">
                <h4 class="flabel">${plural(l.length, "medida", "medidas")}</h4>
                ${vista.map(
                  (x) => html`<button type="button" class="row" @click=${() => this._abreMedida(f.quem, x.t, x)} aria-label="${dita(x)}, ${quando(x.em, this._medAgora(), true)}: editar">
                    <b>${texto(x)}</b><span>${quando(x.em, this._medAgora(), true)}</span>${x.de === "cel" ? icon("smartphone") : nothing}${icon("chevron-right")}
                  </button>`,
                )}
                ${vista.length < l.length ? html`<button type="button" class="text-btn" @click=${() => this._setForm({ todas: true })}>${icon("chevron-down")}Ver todas as ${l.length}</button>` : nothing}
              </div>`
          : html`<p class="field-hint">${icon("info")}<span>Nenhuma medida nesse período.</span></p>`}
        <div class="comeco-acts"><button type="button" class="btn outline" @click=${() => this._medFolha(f.quem)}>${icon("stethoscope")}Levar para o médico</button></div>
        <div class="sheet-actions">${anotar}</div>`;
    }

    /** Só mostra: nada nele se toca. A linha tracejada é o dia em que um remédio começou. */
    _renderMedGrafico(l, remedios) {
      const g = grafico(l, remedios);
      if (!g) return nothing;
      const [W, H] = [300, 120];
      const pt = (p) => `${(p.x * W).toFixed(1)} ${(p.y * H).toFixed(1)}`;
      return html`<div class="med-graf" role="img" aria-label="${TIPOS[l[0].t].nome}: ${l.slice(-12).map((m) => `${dm(ymd(new Date(m.em)))} ${dita(m)}`).join(", ")}">
          <div class="med-esc" aria-hidden="true">${g.escala.map((e) => html`<span style="top:${(e.y * 100).toFixed(1)}%">${e.n}</span>`)}</div>
          <svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" aria-hidden="true">
            ${g.escala.map((e) => svg`<path class="med-regua" d="M0 ${(e.y * H).toFixed(1)}H${W}"></path>`)}
            ${g.marcas.map((m) => svg`<path class="med-marca" d="M${(m.x * W).toFixed(1)} 0V${H}"></path>`)}
            ${g.linhas.map((x) => svg`<path class="med-traco" d="M${x.map(pt).join("L")}"></path>${x.length <= 60 ? svg`<path class="med-ponto" d=${x.map((p) => `M${pt(p)}h.01`).join("")}></path>` : nothing}`)}
          </svg>
          <div class="med-eixo" aria-hidden="true"><span>${dm(ymd(new Date(g.de)))}</span><span>${dm(ymd(new Date(g.ate)))}</span></div>
        </div>
        ${g.marcas.length ? html`<ul class="med-remedios">${g.marcas.map((m) => html`<li>${icon("pill")}<span>${m.nome}: começou em ${dm(m.dia)}</span></li>`)}</ul>` : nothing}`;
    }

    _medFolha(quem) {
      this._openSubSheet("medico", { quem, dias: 90, outro: null, fixo: true });
      return this._leFolha();
    }

    // ---------------------------------------------------------------- Anotar medida

    /** quem "": do Agora, e a pessoa que usa já vem marcada. x: a medida que se muda. */
    _abreMedida(quem, t = "", x = null) {
      const people = this._medPessoas();
      const eu = this._nowKey();
      const dela = quem || (people.find((p) => foldText(p.nome) === foldText(eu) || foldText(eu).split(" ")[0] === foldText(p.nome)) || (people.length === 1 ? people[0] : {})).nome || "";
      const d = new Date(x ? x.em : this._medAgora());
      const ultimo = ((people.find((p) => p.nome === dela) || {}).ultimas || [])[0];
      const form = { quem: dela, escolhe: !quem, t: t || (ultimo && ultimo.t) || "peso", v: x ? numero(x.v) : "", w: x && x.w ? String(x.w) : "", data: ymd(d), hora: hm(d), id: x ? x.id : "", era: x };
      return quem ? this._openSubSheet("medida", form) : this._openSheet("medida", form);
    }

    _renderMedidaSheet() {
      const f = this._form;
      const k = TIPOS[f.t];
      const campo = (chave, rotulo, un, exemplo) => html`<label class="field"><span class="flabel">${rotulo}</span>
        <span class="money med-num"><input type="text" id="med-${chave}" inputmode="decimal" maxlength="14" data-obrigatorio=${chave} aria-required="true" aria-invalid=${this._falta === chave ? "true" : "false"} placeholder=${exemplo} .value=${f[chave]} @input=${(e) => {
          e.target.value = e.target.value.replace(/[^\d.,]/g, "");
          this._setForm({ [chave]: e.target.value });
        }} @keydown=${(e) => e.key === "Enter" && !e.isComposing && this._saveMedida()} /><span>${un}</span></span></label>`;
      return html`${this._sheetHead(f.id ? "Editar medida" : "Anotar medida", this._parentSheet ? () => this._voltarAoPai() : null, k.icone)}
        ${f.escolhe
          ? html`<div class="field"><span class="flabel">Quem</span><div class="chip-row" role="group" aria-label="Quem">
              ${this._medPessoas().map(
                (p) => html`<button type="button" class="pick person list ${f.quem === p.nome ? "on" : ""}" style=${corPessoa(this, p.nome)} aria-pressed=${f.quem === p.nome ? "true" : "false"} @click=${() => this._setForm({ quem: p.nome })}><span class="avatar sm">${p.pet ? icon("paw-print") : inicial(p.nome)}</span><span>${p.nome}</span></button>`,
              )}
            </div></div>`
          : nothing}
        <div class="field"><span class="flabel">Medida</span><div class="chip-row" role="group" aria-label="Medida">
          ${QUAIS.map((t) => html`<button type="button" class="pick ${f.t === t ? "on" : ""}" aria-pressed=${f.t === t ? "true" : "false"} @click=${() => f.t !== t && this._setForm({ t, v: "", w: "" })}>${icon(TIPOS[t].icone)}<span>${TIPOS[t].nome}</span></button>`)}
        </div></div>
        ${f.t === "pressao"
          ? html`<div class="med-par">${campo("v", "Máxima", k.un, "120")}${campo("w", "Mínima", k.un, "80")}</div>`
          : keyed(f.t, campo("v", k.nome, k.un, f.t === "peso" ? "Ex.: 62,4" : "Ex.: 37,8"))}
        ${datePickField("Dia", f.data, (v) => this._setForm({ data: v }), { kind: "passado", max: ymd(new Date(this._medAgora())), bid: "med-dia" })}
        <div class="field"><span class="flabel">Horário</span>${timeField(f.hora, (v) => this._setForm({ hora: v }))}</div>
        <div class="sheet-actions">
          ${f.id ? html`<button type="button" class="btn danger lixeira" @click=${() => this._apagaMedida()} aria-label="Apagar">${icon("trash")}</button>` : nothing}
          <button type="button" class="btn primary" ?disabled=${f.saving} @click=${() => this._saveMedida()}>${icon("check")}${f.saving ? "Salvando…" : "Salvar"}</button>
        </div>`;
    }

    async _saveMedida() {
      const f = this._form;
      if (f.saving) return;
      if (!f.quem) return this._showToast("Escolha de quem é a medida");
      const v = lerNumero(f.v);
      const w = lerNumero(f.w);
      const c = confere({ t: f.t, v, w });
      if (c.erro) {
        this._showToast(c.erro);
        return this._recusar(f.t === "pressao" && !Number.isNaN(v) && Number.isNaN(w) ? "w" : "v");
      }
      const em = new Date(`${f.data}T${f.hora}:00`);
      if (!(em <= this._medAgora() + 60000)) return this._showToast("O dia e a hora não podem ser depois de agora");
      this._setForm({ saving: true });
      const { quem, era } = f;
      try {
        const r = await this.api.anotaMedida(quem, { t: c.t, v: c.v, w: c.w, em: em.toISOString(), ...(f.id ? { id: f.id } : {}) });
        this._haptic("success");
        this._medSai({ t: c.t });
        this._showToast(`${quem}: ${dita(r.medida)}`, { label: "Desfazer", run: () => this._medDesfaz(quem, era ? () => this.api.anotaMedida(quem, era) : () => this.api.apagaMedida(quem, r.medida.id)) });
      } catch (err) {
        if (this._sheet === "medida") this._setForm({ saving: false });
        this._showToast(`Não consegui gravar: ${err.message}`);
      }
    }

    async _apagaMedida() {
      const { quem, era } = this._form;
      try {
        await this.api.apagaMedida(quem, era.id);
        this._medSai({});
        this._showToast(`${dita(era)}: apagada`, { label: "Desfazer", run: () => this._medDesfaz(quem, () => this.api.anotaMedida(quem, era)) });
      } catch (err) {
        this._showToast(`Não consegui apagar: ${err.message}`);
      }
    }

    /** Volta para a janela da pessoa, com a lista de novo, ou fecha (o Anotar do Agora). */
    _medSai(ch) {
      if (!this._parentSheet) return this._closeSheet();
      this._voltarAoPai(ch);
      this._leMedidas(this._form.quem);
    }

    async _medDesfaz(quem, volta) {
      try {
        await volta();
      } catch (err) {
        this._showToast(err.message);
      }
      if (this._sheet === "medidas" && this._form.quem === quem) this._leMedidas(quem);
    }

    // ---------------------------------------------------------------- Opções › Família

    _renderMedidasOpcoes() {
      const o = this._medOpcoes();
      const s = (this._ix().medidas || {}).sensores || 0;
      const chave = (id, nome, frase) => html`<div class="row switch-row">
        <div class="grow"><div class="label">${nome}</div><div class="hint">${frase}</div></div>
        <label class="switch"><input type="checkbox" switch role="switch" .checked=${o[id]} @change=${(e) => this._saveAppPrefs({ medidas: { ...o, [id]: e.target.checked } })} aria-label=${nome} /><span class="track"></span></label>
      </div>`;
      return html`${chave("on", "Peso, pressão e febre", "Para anotar a medida de cada pessoa e pet e levar o gráfico ao médico.")}
        ${o.on
          ? html`<div class="sub-op"><div class="sub-box di-op">
              ${chave("celular", "Trazer do Saúde do celular", "O peso da balança, a pressão e a temperatura entram sem ninguém digitar.")}
              ${o.celular
                ? s
                  ? html`<div class="ai-state ok"><span class="dot"></span><div><b>${plural(s, "celular manda", "celulares mandam")} as medidas</b></div></div>`
                  : !window.appsDoSite.casa().ha
                  ? html`<ol class="steps">
                      <li>No celular Android de cada pessoa, no aplicativo CorrerIA, abra <b>A sua conta › Este celular › Escolher o que os módulos usam</b>.</li>
                      <li>Ligue <b>Peso, pressão e febre</b> e deixe o aplicativo ler o Conexão Saúde.</li>
                    </ol>`
                  : html`<ol class="steps">
                      <li>No celular de cada pessoa, no app Home Assistant: <b>Configurações › Aplicativo complementar</b>.</li>
                      <li>No Android, em <b>Gerenciar sensores</b>; no iPhone, em <b>Sensores › Apple Health</b>: ligue o peso, as duas pressões e a temperatura do corpo.</li>
                      <li>Deixe o app ler os dados do Saúde quando o celular perguntar.</li>
                    </ol>`
                : nothing}
            </div></div>`
          : nothing}`;
    }
  };
