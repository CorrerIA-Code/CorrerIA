// O Preparar de um compromisso: escolher o modelo (Festa, Viagem, Volta às aulas ou um da casa), acertar as tarefas e pôr todas numa lista do
// ResolvIA, com o prazo contado para trás. No compromisso, os Preparativos com o que falta; no Agora, a pergunta quando ele sai da agenda. Os
// modelos e as contas: services/preparation-rules.js; quem grava e acompanha: services/preparations.js.
import { html, nothing, repeat, unsafeSVG } from "../../../vendor/lit-all.min.js";
import { ICONS } from "../../helpers/icons.js";
import { DIAS_MAX, diasAntes, emOrdem, igualAoPronto, MAX_TAREFAS, modelosDe, prazoDe, PRONTOS, sugereModelo } from "../../../../rootfs/app/services/preparation-rules.js";
import { LAST_LIST } from "../routines/tasks.js";
import { outroBotao, outroLinha, faixa, vale } from "../now/other-number.js";
import { cap, clip, colorVars, dateShort, dayLabel, fromYmd, naoDeu, plural, ymd } from "../../helpers/util.js";

const icon = (name, cls = "") =>
  html`<svg class="i ${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${unsafeSVG(ICONS[name])}</svg>`;
const [CRIA, PRAZO] = [1, 48]; // o que a lista aceita (supported_features): criar; prazo com dia ou com hora
const ANTES = [0, 1, 3, 7, 15, 30];
const chaveDe = (e) => `${e.cal}|${e.uid}${e.rid ? `|${e.rid}` : ""}`;
let conta = 0;
const linha = (t = {}) => ({ id: ++conta, nome: "", dias: 7, ...t });

export const PreparosMixin = (Base) =>
  class extends Base {
    _prepIx() {
      return this._ix().preparos || { on: false };
    }

    /** Os preparativos de um compromisso, ou null. */
    _prepDe(e) {
      return (e.uid && (this._prepIx().feitos || {})[chaveDe(e)]) || null;
    }

    /** As listas em que o prazo entra: as desta pessoa e as de todos. */
    _prepListas() {
      return this._todoLists().filter((l) => l.features & CRIA && l.features & PRAZO);
    }

    /** O Preparar aparece: ligado, num compromisso que não passou, com uma lista que aceita prazo. */
    _prepPode(e) {
      return !!(this._prepIx().on && e.uid && !e.kind && !e.todo && !e.gerencia && this._cal(e.cal) && ymd(e.start) >= this._prepHoje() && this._todoDueOk() && this._prepListas().length);
    }

    _prepHoje() {
      return ymd(new Date(this._now));
    }

    // ---------------------------------------------------------------- na janela do compromisso

    _renderPrepBotao(e) {
      if (!this._prepPode(e) || this._prepDe(e)) return nothing;
      return html`<button type="button" class="btn outline kind-act" id="preparar" @click=${() => this._abrePreparar(e)}>${icon("list-checks")}Preparar</button>`;
    }

    _renderPreparos(e) {
      const p = this._prepDe(e);
      if (!p) return nothing;
      const now = new Date(this._now);
      const hoje = this._prepHoje();
      const l = p.tarefas.filter((t) => !t.saiu);
      const feitas = l.filter((t) => t.feita).length;
      const app = this._todosAll().app;
      const quando = (t) => (t.feita ? "feita" : t.prazo ? `${t.prazo < hoje ? "venceu " : ""}${dayLabel(fromYmd(t.prazo), now, { cap: false, long: false })}` : diasAntes(t.dias));
      return html`<div class="field prep" id="preparativos">
        <span class="flabel">Preparativos<span class="fl-val">· ${l.length ? `${feitas} de ${plural(l.length, "feita", "feitas")}` : "nenhuma tarefa"}</span></span>
        ${l.length ? html`<p class="prep-n">${feitas} de ${plural(l.length, "feita", "feitas")}</p>` : html`<p class="prep-n">Nenhuma tarefa na lista.</p>`}
        <div class="prep-lista">
          ${l.map((t) => {
            const late = !t.feita && t.prazo && t.prazo < hoje;
            const alvo = { key: `todo|${p.lista}|${t.uid}`, list: p.lista, uid: t.uid, summary: t.nome, points: 0 };
            const dela = t.uid ? this._todosAll().items.find((x) => x.key === alvo.key) || alvo : null;
            const texto = html`<b>${t.nome}</b><small>${t.uid ? cap(quando(t)) : "Entrando na lista…"}</small>`;
            return html`<div class="chore todo ${t.feita ? "done" : ""} ${late ? "late" : ""}">
              <button type="button" class="chk sq ${t.feita ? "on" : ""}" ?disabled=${!dela} @click=${() => this._todoDone(dela, !t.feita)} aria-label="${t.feita ? "Reabrir" : "Concluir"} ${t.nome}">${t.feita ? icon("check") : nothing}</button>
              ${dela && app && app.tela ? html`<button type="button" class="chore-tx" @click=${() => this._abrirTarefa(dela.key, dela)}>${texto}</button>` : html`<span class="chore-tx">${texto}</span>`}
            </div>`;
          })}
        </div>
        <div class="sheet-actions prep-acts">
          ${l.some((t) => t.uid && !t.feita) ? html`<button type="button" class="btn danger lixeira" @click=${() => this._apagaPreparos(e, p)} aria-label="Apagar as tarefas que faltam">${icon("trash")}</button>` : nothing}
          ${this._prepPode(e) && p.tarefas.length < MAX_TAREFAS ? html`<button type="button" class="btn outline" @click=${() => this._abrePreparar(e, true)}>${icon("plus")}Adicionar tarefa</button>` : nothing}
        </div>
      </div>`;
    }

    async _apagaPreparos(e, p) {
      const chave = chaveDe(e);
      try {
        const { sairam } = await this.api.preparosApagar(chave);
        this._haptic("medium");
        this._showToast(`${plural(sairam, "tarefa saiu", "tarefas saíram")} do ResolvIA`, {
          label: "Desfazer",
          run: () => this.api.preparosVoltar(chave).then(() => this._showToast(`Preparativos de ${clip(p.nome, 28)} de volta`), (err) => this._showToast(naoDeu("Não consegui trazer de volta", err))),
        });
      } catch (err) {
        this._showToast(naoDeu("Não consegui apagar", err));
      }
    }

    // ---------------------------------------------------------------- a janela Preparar

    /** mais: só somar tarefas ao que já está preparado. */
    _abrePreparar(e, mais = false) {
      const casa = this._prepIx().casa || {};
      const listas = this._prepListas();
      let last = "";
      try {
        last = JSON.parse(localStorage.getItem(LAST_LIST) || '""');
      } catch {
        /* private mode */
      }
      const minhas = listas.filter((l) => !this._otherOwner(l.id));
      const lista = (minhas.find((l) => l.id === last) || minhas.find((l) => !l.hidden) || minhas[0] || listas[0]).id;
      const modelo = mais ? "" : sugereModelo(e.summary, casa);
      const nova = linha();
      const m = modelosDe(casa).find((x) => x.id === modelo);
      this._openSubSheet("preparar", { ev: e, mais, modelo, nome: "", lista, tarefas: mais ? [nova] : m ? m.tarefas.map(linha) : [], prepOpen: mais ? nova.id : 0 });
      if (mais) this._prepFoco(nova.id);
    }

    _prepFoco(id) {
      this.updateComplete.then(() => {
        const i = this.renderRoot && this.renderRoot.querySelector(`#prep-nome-${id}`);
        if (i) i.focus();
      });
    }

    _prepModelo(id) {
      const m = modelosDe(this._prepIx().casa || {}).find((x) => x.id === id);
      const nova = linha();
      this._setForm(m ? { modelo: id, nome: "", tarefas: m.tarefas.map(linha), prepOpen: 0 } : { modelo: "novo", nome: "", tarefas: [nova], prepOpen: nova.id });
    }

    _prepMuda(id, ch) {
      this._setForm({ tarefas: this._form.tarefas.map((t) => (t.id === id ? { ...t, ...ch } : t)) });
    }

    _prepNova() {
      const nova = linha();
      this._setForm({ tarefas: [...this._form.tarefas, nova], prepOpen: nova.id });
      this._prepFoco(nova.id);
    }

    _prepTira(t) {
      const antes = this._form.tarefas;
      this._setForm({ tarefas: antes.filter((x) => x.id !== t.id), prepOpen: 0 });
      if (t.nome.trim()) this._showToast(`${clip(t.nome, 28)}: fora do modelo`, { label: "Desfazer", run: () => this._sheet === "preparar" && this._setForm({ tarefas: antes }) });
    }

    _renderPrepLinha(t, data, mais) {
      const f = this._form;
      const now = new Date(this._now);
      const aberta = f.prepOpen === t.id;
      const certo = Number.isInteger(t.dias);
      const outro = !!t.outro || !ANTES.includes(t.dias);
      const dia = certo ? fromYmd(prazoDe(data, t.dias, this._prepHoje())) : null;
      const sub = certo ? `${cap(diasAntes(t.dias))} · ${dayLabel(dia, now, { cap: false, long: false })}` : "Escreva quantos dias antes";
      const muda = (e) => this._prepMuda(t.id, { outro: e, dias: vale(e, { dias: DIAS_MAX }, 0) ? Number(e.n) : null });
      return html`<div class="prep-item ${aberta ? "aberta" : ""}">
        <div class="bring-row ${t.fora ? "off" : ""}">
          ${mais ? nothing : html`<button type="button" class="chk ${t.fora ? "" : "on"}" role="checkbox" aria-checked=${t.fora ? "false" : "true"} aria-label=${t.nome || "Tarefa nova"} @click=${() => this._prepMuda(t.id, { fora: !t.fora })}>${t.fora ? nothing : icon("check")}</button>`}
          <button type="button" class="prep-abre" aria-expanded=${aberta ? "true" : "false"} @click=${() => this._setForm({ prepOpen: aberta ? 0 : t.id })}>
            <span class="bring-tx"><b>${t.nome || "Tarefa nova"}</b><small>${sub}</small></span>${icon(aberta ? "chevron-up" : "chevron-down")}
          </button>
        </div>
        ${aberta
          ? html`<div class="sub-box di-op">
              <label class="field"><span class="flabel">Nome</span>
                <input type="text" id="prep-nome-${t.id}" maxlength="200" data-obrigatorio="prep-${t.id}" aria-required="true" aria-invalid=${this._falta === `prep-${t.id}` ? "true" : "false"} placeholder="Ex.: Encomendar o bolo" .value=${t.nome}
                  @input=${(e) => this._prepMuda(t.id, { nome: e.target.value })} @keydown=${(e) => e.key === "Enter" && !e.isComposing && (e.preventDefault(), this._salvaPreparar())} /></label>
              <div class="field"><span class="flabel">Quando</span>
                <div class="chip-row grid" role="group" aria-label="Quando">
                  ${ANTES.map((n) => html`<button type="button" class="pick ${!outro && t.dias === n ? "on" : ""}" aria-pressed=${!outro && t.dias === n ? "true" : "false"} @click=${() => this._prepMuda(t.id, { dias: n, outro: null })}><span>${cap(diasAntes(n))}</span></button>`)}
                  ${outroBotao({ on: outro, dito: certo ? diasAntes(t.dias) : "", abre: () => !outro && this._prepMuda(t.id, { outro: { n: t.dias, unit: "dias" } }) })}
                </div>
                ${outro ? outroLinha({ e: t.outro || { n: t.dias, unit: "dias" }, max: { dias: DIAS_MAX }, min: 0, depois: "antes", rotulo: "Quantos dias antes", muda }) : nothing}
              </div>
              ${f.tarefas.length > 1 ? html`<button type="button" class="btn danger" @click=${() => this._prepTira(t)}>${icon("trash")}Tirar</button>` : nothing}
            </div>`
          : nothing}
      </div>`;
    }

    _renderPreparar() {
      const f = this._form;
      const { ev, mais } = f;
      const casa = this._prepIx().casa || {};
      const modelos = modelosDe(casa);
      const m = modelos.find((x) => x.id === f.modelo);
      const data = ymd(ev.start);
      const listas = this._prepListas();
      const n = f.tarefas.filter((t) => !t.fora).length;
      const mudou = m && JSON.stringify(emOrdem(this._prepLimpas())) !== JSON.stringify(emOrdem(m.tarefas));
      const chip = (id, ic, nome) => html`<button type="button" class="pick ${f.modelo === id ? "on" : ""}" aria-pressed=${f.modelo === id ? "true" : "false"} @click=${() => this._prepModelo(id)}>${icon(ic)}<span>${nome}</span></button>`;
      return html`${this._sheetHead(mais ? "Adicionar tarefa" : "Preparar", () => this._fechar(), "list-checks")}
        <p class="sheet-note top">${clip(ev.summary, 60)} · ${dayLabel(ev.start, new Date(this._now), { cap: false })}</p>
        ${mais
          ? nothing
          : html`<div class="field" data-obrigatorio="modelo"><span class="flabel">Modelo</span>
              <div class="chip-row grid" role="group" aria-label="Modelo">
                ${modelos.map((x) => chip(x.id, x.icone, x.nome))}${chip("novo", "plus", "Novo modelo")}
              </div>
            </div>`}
        ${f.modelo === "novo"
          ? html`<label class="field"><span class="flabel">Nome do modelo</span>
              <input type="text" id="prep-modelo" maxlength="40" data-obrigatorio="nome" aria-required="true" aria-invalid=${this._falta === "nome" ? "true" : "false"} placeholder="Ex.: Festa junina" .value=${f.nome} @input=${(e) => this._setForm({ nome: e.target.value })} /></label>`
          : nothing}
        ${f.tarefas.length
          ? html`<div class="field prep-tarefas" data-sem-dobrar><span class="flabel">Tarefas</span>
              <div class="bring-list">${repeat(f.tarefas, (t) => t.id, (t) => this._renderPrepLinha(t, data, mais))}</div>
              ${f.tarefas.length < MAX_TAREFAS ? html`<button type="button" class="btn nova" @click=${() => this._prepNova()}>${icon("plus")}Adicionar tarefa</button>` : nothing}
              ${mudou ? html`<p class="field-hint">${icon("info")}<span>Suas mudanças ficam no modelo ${m.nome} para a próxima vez.</span></p>` : nothing}
              ${m && m.pronto && !igualAoPronto(m.id, this._prepLimpas())
                ? html`<button type="button" class="btn outline" @click=${() => this._setForm({ tarefas: PRONTOS[m.id].tarefas.map(([nome, dias]) => linha({ nome, dias })), prepOpen: 0 })}>${icon("rotate-ccw")}Voltar ao modelo original</button>`
                : nothing}
            </div>`
          : nothing}
        ${!mais && f.tarefas.length && listas.length > 1
          ? html`<div class="field"><span class="flabel">Lista do ResolvIA</span>
              <div class="chip-row">${listas.map((l) => html`<button type="button" class="pick list ${f.lista === l.id ? "on" : ""}" aria-pressed=${f.lista === l.id ? "true" : "false"} style=${colorVars(this._listColor(l), this._dark)} @click=${() => this._setForm({ lista: l.id })}><span class="dot"></span><span>${l.name}</span></button>`)}</div>
            </div>`
          : nothing}
        ${f.tarefas.length
          ? html`<div class="sheet-actions">
              ${m && !m.pronto ? html`<button type="button" class="btn danger lixeira" ?disabled=${!!f.prepBusy} @click=${() => this._apagaModelo(m)} aria-label="Apagar o modelo ${m.nome}">${icon("trash")}</button>` : nothing}
              <button type="button" class="btn primary" ?disabled=${!!f.prepBusy} @click=${() => this._salvaPreparar()}>${icon(mais ? "plus" : "list-checks")}${f.prepBusy ? "Criando…" : mais ? "Adicionar" : `Criar ${plural(n, "tarefa", "tarefas")}`}</button>
            </div>`
          : nothing}`;
    }

    /** As linhas da janela como o modelo as guarda. */
    _prepLimpas() {
      return this._form.tarefas.map((t) => ({ nome: t.nome.replace(/\s+/g, " ").trim(), dias: t.dias, ...(t.fora ? { fora: true } : {}) }));
    }

    async _salvaPreparar() {
      const f = this._form;
      if (f.prepBusy) return;
      const falta = (campo, frase, ch = {}) => (this._setForm(ch), this._showToast(frase), this._recusar(campo));
      if (!f.mais && !f.modelo) return falta("modelo", "Escolha o modelo");
      if (f.modelo === "novo" && !f.nome.trim()) return falta("nome", "Escreva o nome do modelo");
      const sem = f.tarefas.find((t) => !t.nome.trim());
      if (sem) return falta(`prep-${sem.id}`, "Escreva o nome da tarefa", { prepOpen: sem.id });
      const torta = f.tarefas.find((t) => !Number.isInteger(t.dias));
      if (torta) return this._setForm({ prepOpen: torta.id }), this._showToast(`Quando: ${faixa({ unit: "dias" }, { dias: DIAS_MAX }, 0).toLowerCase()}`);
      if (!f.tarefas.some((t) => !t.fora)) return this._showToast("Marque pelo menos uma tarefa");
      this._setForm({ prepBusy: true });
      const { ev } = f;
      const quer = f.tarefas.filter((t) => !t.fora).length;
      try {
        const r = await this.api.preparosCriar({
          entity_id: ev.cal, uid: ev.uid, recurrence_id: ev.rid || "", antes: ev.raw, lista: f.lista, mais: f.mais,
          modelo: f.modelo === "novo" ? "" : f.modelo, nome: f.nome.trim(), tarefas: this._prepLimpas(),
        });
        this._haptic("success");
        if (!f.mais) {
          try {
            localStorage.setItem(LAST_LIST, JSON.stringify(f.lista));
          } catch {
            /* private mode */
          }
        }
        this._showToast(r.faltam ? `${r.criadas} de ${quer} no ResolvIA. As outras entram sozinhas.` : `${plural(r.criadas, "tarefa", "tarefas")} no ResolvIA`);
        if (this._sheet === "preparar") this._voltarAoPai();
      } catch (err) {
        this._showToast(naoDeu("Não consegui preparar", err));
        if (this._sheet === "preparar") this._setForm({ prepBusy: false });
      }
    }

    async _apagaModelo(m) {
      const casa = (this._prepIx().casa || {})[m.id];
      try {
        await this.api.preparosModelo(m.id, null);
        this._showToast(`Modelo ${m.nome} apagado`, { label: "Desfazer", run: () => this.api.preparosModelo(m.id, casa).catch((err) => this._showToast(naoDeu("Não consegui trazer de volta", err))) });
        if (this._sheet === "preparar") this._setForm({ modelo: "", tarefas: [], prepOpen: 0 });
      } catch (err) {
        this._showToast(naoDeu("Não consegui apagar", err));
      }
    }

    // ---------------------------------------------------------------- o compromisso apagado

    /** Quantas tarefas abertas um compromisso tem na lista. */
    _prepAbertas(p) {
      return p ? p.tarefas.filter((t) => t.uid && !t.feita && !t.saiu).length : 0;
    }

    /** No Apagar do compromisso: a chave das tarefas (ligada de início). */
    _renderPrepApagar() {
      const n = this._form.prepN;
      if (!n) return nothing;
      const nome = n === 1 ? "Apagar também a tarefa dos preparativos" : `Apagar também as ${n} tarefas dos preparativos`;
      return html`<div class="field prep-apaga" data-sem-dobrar><div class="opt-rows"><div class="row">
        <div class="grow"><div class="label">${nome}</div><div class="hint">As que faltam fazer, no ResolvIA.</div></div>
        <label class="switch"><input type="checkbox" switch role="switch" .checked=${this._form.prepSai} @change=${(e) => this._setForm({ prepSai: e.target.checked })} aria-label=${nome} /><span class="track"></span></label>
      </div></div></div>`;
    }

    /** Depois que o compromisso saiu: as tarefas saem com ele (e voltam com o Desfazer), ou o app deixa de cuidar delas. */
    async _prepDepois(chave, sai) {
      try {
        await (sai ? this.api.preparosApagar(chave, true) : this.api.preparosDeixar(chave));
      } catch (err) {
        this._showToast(naoDeu("O compromisso saiu, mas as tarefas não", err));
      }
    }

    /** Os que saíram da agenda com tarefas por fazer: {chave, p, n}. Na Tela cheia, não. */
    _prepOrfaos() {
      if (this._fullOn && this._fullOn()) return [];
      return Object.entries(this._prepIx().feitos || {}).map(([chave, p]) => ({ chave, p, n: this._prepAbertas(p) })).filter((x) => x.p.sumiu && x.n);
    }

    _renderPreparosAgora() {
      const l = this._prepOrfaos();
      if (!l.length) return nothing;
      const responde = async (x, sai) => {
        try {
          await (sai ? this.api.preparosApagar(x.chave) : this.api.preparosDeixar(x.chave));
          this._haptic("light");
          this._showToast(sai ? `${plural(x.n, "tarefa saiu", "tarefas saíram")} do ResolvIA` : "As tarefas continuam no ResolvIA");
        } catch (err) {
          this._showToast(naoDeu("Não consegui", err));
        }
      };
      return html`<div class="panel preparos" id="preparos-agora">
        ${this._panelHead("list-checks", "accent", "Preparativos")}
        ${l.map(
          (x) => html`<div class="prep-orfao">
            <p><b>${x.p.nome}</b> saiu da agenda (era ${dateShort(fromYmd(x.p.data), new Date(this._now))}). ${x.n === 1 ? "1 tarefa continua" : `${x.n} tarefas continuam`} no ResolvIA.</p>
            <div class="btn-row">
              <button type="button" class="btn outline" @click=${() => responde(x, false)}>${icon("check")}Deixar</button>
              <button type="button" class="btn danger" @click=${() => responde(x, true)}>${icon("trash")}Apagar as tarefas</button>
            </div>
          </div>`,
        )}
      </div>`;
    }

    // ---------------------------------------------------------------- Integrações › Tarefas do ResolvIA

    _renderPrepOpcao() {
      return html`<div class="row switch-row">
        <div class="grow"><div class="label">Preparar festas e viagens</div><div class="hint" style="white-space:normal">No compromisso, o Preparar cria as tarefas com o prazo contado para trás.</div></div>
        <label class="switch"><input type="checkbox" switch role="switch" .checked=${this._app("preparar_on", false) === true} @change=${(e) => this._saveAppPrefs({ preparar_on: e.target.checked ? true : null })} aria-label="Preparar festas e viagens" /><span class="track"></span></label>
      </div>`;
    }
  };
