// Os dois recursos de Mais › Configurações › Opções › No Agora, desligados de início: Tenho um tempinho: o cartão com 10 min, 20 min, 1 hora e
// Outro, e até três tarefas que cabem. Cada tarefa tem quanto tempo leva: a pessoa diz no Editar item ou, com o Usar IA, a IA dá um palpite, uma
// vez. Rever as paradas: uma vez por mês, o Agora oferece rever o que está na lista há mais de 30 dias, uma por vez: Fazer nesta semana, Deixar para
// depois ou Não preciso mais. O servidor guarda pelo nome da tarefa (services/por-tarefa.js). Mixed into <resolvia-panel>.
import { html, nothing, repeat, unsafeSVG } from "../../vendor/lit-all.min.js";
import { ICONS } from "../helpers/icons.js";
import { addDays, clip, dayDiff, dueInfo, F, fromYmd, has, isDone, keyOf, naoDeu, naoSalvou, parseDue, plural, porque, soNumero, ymd } from "../helpers/util.js";
import { stripMark } from "./points.js";
import { taskKey } from "./rooms.js";
import { ageText } from "./suggest.js";
import { jaPergunta, PARADA, TEMPO_LOTE, TEMPO_MAX, tempoOk } from "../../../rootfs/app/services/por-tarefa.js";

const icon = (name, cls = "") =>
  html`<svg class="i ${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${unsafeSVG(ICONS[name] || ICONS["list-checks"])}</svg>`;

/** «20 min», «1 h», «1 h 30 min» */
export const tempoTxt = (m) => [m >= 60 ? `${Math.floor(m / 60)}\u00a0h` : "", m % 60 || m < 60 ? `${m % 60}\u00a0min` : ""].filter(Boolean).join(" ");
const PRONTOS = [10, 20, 60]; // os do cartão
const LEVA = [5, 10, 15, 20, 30, 45, 60, 120]; // os do Editar item
const CABEM = 3; // quantas o cartão mostra por vez
const MES = 30; // dias até o Agora oferecer de novo
const rotulo = (m) => (m === 60 ? "1 hora" : m === 120 ? "2 horas" : tempoTxt(m));

/** O sábado desta semana (no próprio sábado, a sexta que vem): sempre dentro dos próximos 7 dias. */
export const nestaSemana = (now = new Date()) => ymd(addDays(now, 6 - now.getDay() || 6));

export const NoAgoraMixin = (Base) =>
  class extends Base {
    async _loadDaTarefa() {
      if (!this.hass || !this.hass.resolvia) return;
      try {
        this._daTarefa = await this.hass.callWS({ type: "resolvia/tarefa/get" });
      } catch {
        this._daTarefa = this._daTarefa || {};
      }
      this.requestUpdate();
    }

    _guardado(campo, listId, summary) {
      const map = ((this._daTarefa || {})[campo] || {})[listId];
      return (map && map[taskKey(summary)]) || null;
    }

    /** Guarda em várias ([{entity_id, summary, valor, previous_summary?}]); true quando foi. */
    async _guardaNasTarefas(campo, itens, oque) {
      if (!this.hass || !this.hass.resolvia) return false;
      try {
        this._daTarefa = await this.hass.callWS({ type: "resolvia/tarefa/set", campo, itens });
        this.requestUpdate();
        return true;
      } catch (err) {
        naoSalvou(this, err, oque, naoDeu(`Não consegui guardar ${oque}.`, err));
        return false;
      }
    }

    // ------------------------------------------------------------ Opções › No Agora

    _renderNoAgoraOption(sw) {
      return html`<div class="panel" id="no-agora">
        ${this._secHead("house", "No Agora")}
        <div class="row switch-row">
          <div class="grow"><div class="label">${icon("hourglass", "lbl-ic")}Tenho um tempinho</div><div class="hint" style="white-space:normal">Diga quanto tempo você tem, e o Agora mostra o que cabe nele.${this._aiOn() ? " A IA dá um palpite de quanto cada tarefa leva." : ""}</div></div>
          ${sw(this._tempoOn(), "Tenho um tempinho", (e) => this._saveAppPrefs({ tempo_on: e.target.checked ? true : null }))}
        </div>
        <div class="row switch-row">
          <div class="grow"><div class="label">${icon("list-restart", "lbl-ic")}Rever as paradas</div><div class="hint" style="white-space:normal">Uma vez por mês, o Agora pergunta se ainda vale o que está parado há mais de 30 dias.</div></div>
          ${sw(this._reverOn(), "Rever as paradas", (e) => this._saveAppPrefs({ rever_on: e.target.checked ? true : null }))}
        </div>
      </div>`;
    }

    // ------------------------------------------------------------ Tenho um tempinho

    _tempoOn() {
      return this._app("tempo_on", false) === true;
    }

    /** {m, ia} de uma tarefa, ou null; também com a chave desligada: um nome novo leva junto. */
    _tempoRaw(listId, summary) {
      return tempoOk(this._guardado("tempos", listId, summary));
    }

    async _saveTaskTempo(listId, summary, g, previous = null) {
      const now = tempoOk(g.tempo);
      const before = tempoOk(g.tempoOrig);
      if (JSON.stringify(now) === JSON.stringify(before) && !(previous && before)) return;
      await this._guardaNasTarefas("tempos", [{ entity_id: listId, summary, valor: now, ...(previous != null ? { previous_summary: previous } : {}) }], "o tempo");
    }

    /** O campo do Editar item e do Novo item. */
    _renderTempoField(f) {
      if (!this._tempoOn() || f.mirrored) return nothing;
      const t = tempoOk(f.tempo);
      const m = t ? t.m : 0;
      const outro = f.tempoOpen || (m > 0 && !LEVA.includes(m));
      const poe = (v) => this._setForm({ tempo: v ? { m: v } : null, tempoOpen: false });
      return html`<div class="field" data-vazio="Não sei">
        <span class="flabel">${icon("hourglass", "lbl-ic")}Quanto tempo leva</span>
        <div class="chip-row grid pts-row">
          ${LEVA.map((v) => html`<button class="pick ${m === v && !outro ? "on" : ""}" aria-pressed=${m === v && !outro ? "true" : "false"} @click=${() => poe(m === v && !outro ? 0 : v)}>${icon("clock")}<span>${rotulo(v)}</span></button>`)}
          <button class="pick ${outro ? "on" : ""}" aria-pressed=${outro ? "true" : "false"} @click=${() => (outro ? poe(0) : this._setForm({ tempoOpen: true, tempo: m ? { m } : null }))}>${icon("pencil")}<span>Outro</span></button>
        </div>
        ${outro
          ? html`<div class="time-row">
              <input type="text" inputmode="numeric" maxlength="3" class="num" aria-label="Quantos minutos" .value=${String(m || "")} @input=${(e) => this._setForm({ tempoOpen: true, tempo: tempoOk(Math.min(TEMPO_MAX, parseInt(soNumero(e), 10) || 0)) })} />
              <span class="tl">minutos</span>
            </div>`
          : nothing}
        ${t && t.ia ? html`<div class="field-hint">${icon("sparkles")}<span>Palpite da IA. Toque no certo para mudar.</span></div>` : nothing}
      </div>`;
    }

    /** As pendentes que são da casa (sem as de um serviço de fora), das mais urgentes para as outras. */
    _paraOTempo() {
      return this._ranking().rows.filter((r) => !this._externalOf(r.l.id, r.i.summary));
    }

    /** O toque num tempo (o mesmo de novo: fecha). */
    _tempinhoEscolhe(min, outro = false) {
      const t = this._tempinho || {};
      const mesmo = outro ? t.outro : !t.outro && t.min === min;
      this._tempinho = mesmo ? null : { min, outro, pula: 0 };
      this._haptic("light");
      this.requestUpdate();
      if (!mesmo && !outro) this._palpitaTempos();
    }

    _tempinhoOutro(e) {
      const min = Math.min(TEMPO_MAX, parseInt(soNumero(e), 10) || 0);
      this._tempinho = { min, outro: true, pula: 0 };
      this.requestUpdate();
      clearTimeout(this._tempinhoTimer);
      if (min) this._tempinhoTimer = setTimeout(() => this._palpitaTempos(), 900); // o resto do número ainda vem
    }

    /** O palpite da IA, para as que não têm tempo: até 80 por vez, as mais urgentes primeiro. */
    async _palpitaTempos(linhas = this._paraOTempo()) {
      if (!this._aiOn() || !this.hass || !this.hass.resolvia || this._tempoPensa || !this._aiInfo().ready) return;
      const itens = linhas.filter((r) => !this._tempoRaw(r.l.id, r.i.summary)).slice(0, TEMPO_LOTE);
      if (!itens.length) return;
      this._tempoPensa = true;
      this._tempoErro = "";
      this.requestUpdate();
      try {
        this._daTarefa = await this.hass.callWS({ type: "resolvia/tarefa/tempos_ia", itens: itens.map((r) => ({ key: `${r.l.id}|${r.i.summary}`, lista: r.l.name, texto: r.i.summary })) });
      } catch (err) {
        this._tempoErro = porque(err, "Não consegui falar com a IA. Tente de novo.");
      }
      this._tempoPensa = false;
      this.requestUpdate();
    }

    _renderTempinho() {
      if (!this._tempoOn()) return nothing;
      const linhas = this._paraOTempo();
      if (!linhas.length) return nothing;
      const t = this._tempinho || {};
      const com = linhas.map((r) => ({ ...r, tempo: this._tempoRaw(r.l.id, r.i.summary) })).filter((r) => r.tempo);
      const cabem = t.min ? com.filter((r) => r.tempo.m <= t.min) : [];
      const pula = cabem.length > t.pula ? t.pula : 0;
      const ver = cabem.slice(pula, pula + CABEM);
      const vazio = this._tempoPensa ? "" : com.length ? `Nada cabe em ${tempoTxt(t.min)}.` : this._tempoErro ? "" : "Nenhuma tarefa diz quanto tempo leva. Abra uma e escolha em Quanto tempo leva.";
      const bt = (on, ic, nome, run) => html`<button class="pick ${on ? "on" : ""}" aria-pressed=${on ? "true" : "false"} @click=${run}>${icon(ic)}<span>${nome}</span></button>`;
      return html`<div class="panel items tempinho">
        <div class="mais-head"><span class="mais-ic" aria-hidden="true">${icon("hourglass")}</span><h2>Quanto tempo você tem?</h2></div>
        <div class="chip-row grid tempinho-op" role="group" aria-label="Quanto tempo você tem?">
          ${PRONTOS.map((m) => bt(!t.outro && t.min === m, "clock", rotulo(m), () => this._tempinhoEscolhe(m)))}
          ${bt(!!t.outro, "pencil", "Outro", () => this._tempinhoEscolhe(0, true))}
        </div>
        ${t.outro
          ? html`<div class="field"><div class="time-row"><input type="text" inputmode="numeric" maxlength="3" class="num" aria-label="Quantos minutos você tem" .value=${String(t.min || "")} @input=${(e) => this._tempinhoOutro(e)} /><span class="tl">minutos</span></div></div>`
          : nothing}
        ${t.min
          ? html`${repeat(ver, (r) => r.l.id + (r.i.uid || r.i.summary), (r) => this._renderItem(r.l, r.i, { showList: true, why: `${r.tempo.ia ? "Cerca de " : ""}${tempoTxt(r.tempo.m)}`, whyIcon: "clock" }))}
              ${!ver.length && vazio ? html`<p class="ai-note">${vazio}</p>` : nothing}
              ${this._tempoErro ? html`<p class="ai-note err">${this._tempoErro}</p>` : nothing}
              ${this._tempoPensa ? html`<p class="ai-note" role="status">${icon("loader-circle", "ai-spin")} Vendo quanto tempo leva cada uma…</p>` : nothing}
              ${cabem.length > CABEM ? html`<div class="ai-actions start-acts"><button class="btn outline sm" @click=${() => ((this._tempinho = { ...t, pula: pula + CABEM }), this.requestUpdate())}>${icon("rotate-ccw")}Mostrar outras</button></div>` : nothing}`
          : nothing}
      </div>`;
    }

    // ------------------------------------------------------------ Rever as paradas («Ainda vale?»)

    _reverOn() {
      return this._app("rever_on", false) === true;
    }

    /** As paradas que dá para decidir aqui, da mais velha para a mais nova: sem prazo de hoje em diante, sem repetição, e que não vêm do CronologIA nem de uma integração do Home Assistant (a data de lá é desde quando). */
    _paradas(now = new Date()) {
      const hoje = ymd(now);
      const out = [];
      for (const l of this._suggestLists()) {
        for (const i of l.items) {
          if (isDone(i) || !i.uid || this._sinceDate(l, i)) continue;
          const dias = this._ageOf(l, i, now);
          const due = !l.noDue && l.canDue && i.due ? parseDue(i.due) : null;
          if (dias == null || dias <= PARADA || (due && dayDiff(due.date, now) >= 0) || this._ruleFor(l.id, i) || this._mirrored(l.id, i.uid)) continue;
          if (jaPergunta(this._guardado("depois", l.id, i.summary), hoje)) out.push({ l, i, dias });
        }
      }
      return out.sort((a, b) => b.dias - a.dias || a.i.summary.localeCompare(b.i.summary, "pt-BR"));
    }

    /** O cartão aparece uma vez por mês para cada pessoa: depois do Agora não ou do fim, só dali a 30 dias. */
    _reverHoje(now = new Date()) {
      const em = (this._app("rever_em", null) || {})[this._nowKey()];
      return !em || !fromYmd(em) || -dayDiff(em, now) >= MES;
    }

    _reverMarca() {
      return this._saveAppPrefs({ rever_em: { ...(this._app("rever_em", null) || {}), [this._nowKey()]: ymd(new Date()) } });
    }

    _renderRever() {
      if (!this._reverOn() || !this._reverHoje()) return nothing;
      const n = this._paradas().length;
      if (!n) return nothing;
      return html`<div class="panel rever">
        <div class="mais-head"><span class="mais-ic" aria-hidden="true">${icon("list-restart")}</span><h2>Ainda vale?</h2></div>
        <p class="rever-txt">${n === 1 ? "1 tarefa está parada" : `${n} tarefas estão paradas`} há mais de 30 dias.</p>
        <div class="ai-actions start-acts">
          <button class="btn outline sm" @click=${() => this._reverAgoraNao()}>${icon("clock")}Agora não</button>
          <button class="btn primary sm" @click=${() => this._abreRever()}>${icon("list-restart")}Rever</button>
        </div>
      </div>`;
    }

    async _reverAgoraNao() {
      const era = this._app("rever_em", null);
      this._haptic("light");
      await this._reverMarca();
      this._showToast("Pergunto de novo no mês que vem.", { label: "Desfazer", run: () => this._saveAppPrefs({ rever_em: era }) });
    }

    _abreRever() {
      this._openSheet("rever", { total: this._paradas().length, fiz: 0, depois: 0, saiu: 0 });
    }

    /** A decisão de uma: na tela já aparece a próxima; o Desfazer volta a tarefa e a conta. */
    async _reverDecide(qual, r) {
      if (this._form.busy) return;
      const { l, i } = r;
      this._setForm({ busy: true });
      this._haptic(qual === "saiu" ? "warning" : "light");
      let volta = null;
      if (qual === "fiz") {
        const era = parseDue(i.due) || {};
        const novo = { date: nestaSemana(), time: era.time || null };
        if (await this._poePrazo(l, keyOf(i), novo, i.due)) volta = () => this._poePrazo(l, keyOf(i), era, i.due);
      } else if (qual === "depois") {
        const poe = (valor) => this._guardaNasTarefas("depois", [{ entity_id: l.id, summary: i.summary, valor }], "o que ficou para depois");
        const era = this._guardado("depois", l.id, i.summary);
        if (await poe(ymd(new Date()))) volta = () => poe(era);
      } else {
        const [tinha] = await this._apaga(l, [i]);
        if (tinha) volta = has(l.features, F.CREATE) ? () => this._devolve({ l, item: i, tinha }) : () => {};
      }
      const aqui = this._sheet === "rever";
      if (aqui) this._setForm({ busy: false, ...(volta ? { [qual]: this._form[qual] + 1 } : {}) });
      if (!volta) return;
      const diz = { fiz: `“${clip(i.summary, 28)}” ficou para esta semana`, depois: `“${clip(i.summary, 28)}” ficou para depois`, saiu: `“${clip(i.summary, 28)}” saiu da lista` }[qual];
      const desfaz = async () => {
        await volta();
        if (this._sheet === "rever") this._setForm({ [qual]: Math.max(0, this._form[qual] - 1) });
        else if (!this._reverHoje()) this._saveAppPrefs({ rever_em: null });
      };
      this._showToast(diz, qual === "saiu" && !has(l.features, F.CREATE) ? null : { label: "Desfazer", run: desfaz });
      if (aqui && !this._paradas().length) this._reverMarca(); // acabou: só no mês que vem
    }

    _renderRever1(r) {
      const { l, i, dias } = r;
      const f = this._form;
      const d = !l.noDue && l.canDue && i.due ? dueInfo(i.due) : null;
      const notas = stripMark(i.description).trim();
      const pode = this._podeAdiar(l, i);
      const bt = (qual, ic, nome, diz, cls = "") => html`<button class="rever-op ${cls}" ?disabled=${!!f.busy} @click=${() => this._reverDecide(qual, r)}>${icon(ic)}<span><b>${nome}</b><small>${diz}</small></span></button>`;
      const ja = f.fiz + f.depois + f.saiu;
      return html`
        <p class="passos-n">${Math.min(ja + 1, Math.max(f.total, ja + 1))} de ${Math.max(f.total, ja + 1)}</p>
        <p class="rever-nome">${i.summary}</p>
        <p class="rever-onde">${l.name} · na lista há ${ageText(dias)}${d ? ` · prazo: ${d.text.charAt(0).toLowerCase()}${d.text.slice(1)}` : ""}</p>
        ${notas ? html`<p class="rever-notas">${clip(notas, 200)}</p>` : nothing}
        <div class="rever-ops">
          ${pode ? bt("fiz", "calendar-check", "Fazer nesta semana", `Com prazo até ${this._diaDaSemana(nestaSemana())}.`) : nothing}
          ${bt("depois", "clock", "Deixar para depois", "Pergunto de novo daqui a 3 meses.")}
          ${has(l.features, F.DELETE) ? bt("saiu", "trash", "Não preciso mais", "Sai da lista.", "perigo") : nothing}
        </div>`;
    }

    /** «sábado, 02/01» */
    _diaDaSemana(iso) {
      const d = fromYmd(iso);
      return `${["domingo", "segunda", "terça", "quarta", "quinta", "sexta", "sábado"][d.getDay()]}, ${String(d.getDate()).padStart(2, "0")}/${String(d.getMonth() + 1).padStart(2, "0")}`;
    }

    _renderReverSheet() {
      const f = this._form;
      const [r] = this._paradas();
      const conta = [f.fiz && `${f.fiz} para esta semana`, f.depois && `${f.depois} para depois`, f.saiu && plural(f.saiu, "fora da lista", "fora da lista")].filter(Boolean);
      return html`
        <div class="sheet-head">
          <h3 class="display">${icon("list-restart", "sh-ic")}Ainda vale?</h3>
          <button class="icon-btn" tabindex="-1" @click=${() => this._fechar()} aria-label="Fechar">${icon("x")}</button>
        </div>
        ${r
          ? this._renderRever1(r)
          : html`<div class="empty"><div class="em-icon">${icon("circle-check")}</div><h3>Tudo revisto</h3>${conta.length ? html`<p>${conta.join(", ")}.</p>` : nothing}</div>
              <div class="sheet-actions"><button class="btn primary" @click=${() => this._fechar()}>${icon("check")}Pronto</button></div>`}
      `;
    }
  };
