// O modo férias e os voos: o aviso no alto, as datas e o acompanhamento de cada voo. Mixed into <cronologia-app>.
import { html, nothing } from "../../../vendor/lit-all.min.js";
import { datePickField } from "../../components/datepick.js";
import { naoVeio } from "../../shared/busca.js";
import { plural, ymd, fromYmd, startOfDay, addDays, dayDiff, dayLabel, dateShort, naoDeu } from "../../helpers/util.js";
import { icon } from "../../core/keys.js";

export const AwayMixin = (Base) => class extends Base {
  /**
   * Modo férias: a routine that comes back N days after done and a maintenance item are one event that waits
   * for its Feito, so one due in the days away would leave the calendar; it shows on the day back instead (as on
   * Agora, where it counts from that day), with its time.
   */
  _awayBack(away, start, end) {
    const back = addDays(fromYmd(away.to), 1);
    if (!(back < end && addDays(back, 1) > start)) return [];
    const from = fromYmd(away.from);
    this._store.ensure(from, back);
    const waits = (e) => e.kind && !e.rrule && ((e.kind.kind === "rotina" && e.kind.after) || e.kind.kind === "manutencao");
    return this._store.query(from, back).filter((e) => waits(e) && this._awayDay(e.start)).map((e) => {
      const s = e.allDay ? back : new Date(back.getFullYear(), back.getMonth(), back.getDate(), e.start.getHours(), e.start.getMinutes());
      return { ...e, start: s, end: e.allDay ? addDays(back, 1) : new Date(s.getTime() + Math.max(0, e.end - e.start)), awayBack: true };
    });
  }

  /** Modo férias (Mais › Configurações › Opções): {from, to} as YYYY-MM-DD, or null. */
  _away() {
    const a = this._app("away", null);
    return a && a.from && a.to ? a : null;
  }

  /** A day inside the vacation. */
  _awayDay(d) {
    const a = this._away();
    const s = ymd(d);
    return !!(a && s >= a.from && s <= a.to);
  }

  /** On vacation today. */
  _awayNow() {
    return this._awayDay(new Date(this._now));
  }

  /** Agora: on vacation (or about to be), with Encerrar. */
  _renderAwayBanner() {
    const a = this._away();
    const now = new Date(this._now);
    if (!a || a.to < ymd(now)) return nothing;
    const on = this._awayNow();
    const from = fromYmd(a.from);
    const to = fromYmd(a.to);
    const total = dayDiff(to, from) + 1;
    const day = dayDiff(startOfDay(now), from) + 1;
    const label = (d) => dayLabel(d, now, { long: false, cap: false });
    // on: which day of how many, with a bar; ahead: from when, for how long
    const sub = on ? (day >= total ? "Último dia" : `Dia ${day} de ${total}`) : `${plural(total, "dia", "dias")}, até ${label(to)}`;
    return html`<div class="away-card ${on ? "on" : "ahead"}" role="status">
      <div class="aw-top">
        <span class="aw-ic" aria-hidden="true">${icon("plane")}</span>
        <span class="aw-tx">
          <span class="aw-over">${a.ferias ? (on ? "De férias" : "Férias marcadas") : on ? "Ninguém em casa" : "Ninguém em casa a partir de"}</span>
          <b class="aw-title">${on ? `até ${label(to)}` : `a partir de ${label(from)}`}</b>
          <small>${sub}</small>
        </span>
      </div>
      ${on ? html`<div class="aw-bar" role="progressbar" aria-valuemin="1" aria-valuemax=${total} aria-valuenow=${Math.min(day, total)} aria-label="Dia ${Math.min(day, total)} de ${total}"><span style="width:${Math.round((Math.min(day, total) / total) * 100)}%"></span></div>` : nothing}
      <div class="aw-chips">
        <span class="aw-chip">${icon("circle-pause")}Rotinas, tarefas e manutenção pausadas</span>
      </div>
      ${this._renderVoosBanner()}${this._renderDocsViagem()}
      <button class="text-btn aw-end" @click=${() => this._saveAppPrefs({ away: null })}>${icon("x")}${a.ferias ? (on ? "Encerrar férias" : "Cancelar férias") : on ? "Encerrar" : "Cancelar"}</button>
    </div>`;
  }

  _vooHora(s) {
    const m = String(s || "").match(/\b(\d{2}:\d{2})\b/);
    return m ? m[1] : "";
  }

  _renderVoosBanner() {
    const st = this._voos;
    const lista = st && Array.isArray(st.voos) ? st.voos : [];
    if (!lista.length) return nothing;
    const now = new Date(this._now);
    return html`<div class="aw-voos">
      ${lista.map((v) => {
        const s = v.status;
        const temRota = !!(s && s.origem && s.destino);
        const hPart = s ? this._vooHora(s.partida_est || s.partida_prev) : "";
        const hCheg = s ? this._vooHora(s.chegada_est || s.chegada_prev) : "";
        const atraso = !!(s && s.atraso_min >= 10);
        const cancelado = !!(s && (s.situacao === "cancelled" || s.situacao === "diverted"));
        const emVoo = !!(s && s.situacao === "active");
        const stCls = atraso || cancelado ? "bad" : emVoo ? "live" : "ok";
        return html`<div class="aw-voo ${atraso || cancelado ? "alerta" : ""}">
          <div class="aw-voo-top">
            <span class="aw-voo-cod">${icon("plane")}<b>${v.codigo}</b></span>
            ${v.nota ? html`<span class="aw-voo-nota">${v.nota}</span>` : nothing}
            ${s
              ? html`<span class="aw-voo-st ${stCls}">${atraso ? `Atrasado ${s.atraso_min} min` : s.situacao_txt}</span>`
              : nothing}
            <span class="aw-voo-data">${dateShort(fromYmd(v.data), now)}</span>
          </div>
          ${temRota
            ? html`<div class="aw-voo-trilha">
                <div class="aw-voo-pt"><b>${s.origem}</b>${hPart ? html`<small>${hPart}</small>` : nothing}</div>
                <div class="aw-voo-linha" aria-hidden="true"><i></i>${icon("plane")}<i></i></div>
                <div class="aw-voo-pt dir"><b>${s.destino}</b>${hCheg ? html`<small>${hCheg}</small>` : nothing}</div>
              </div>`
            : nothing}
          <div class="aw-voo-sub">
            ${s
              ? html`${!temRota && hPart ? html`<span class="aw-voo-chip">${icon("clock")}${hPart}</span>` : nothing}
                  ${s.terminal_partida ? html`<span class="aw-voo-chip">Terminal ${s.terminal_partida}</span>` : nothing}
                  ${s.portao_partida ? html`<span class="aw-voo-chip destaque">Portão ${s.portao_partida}</span>` : nothing}
                  ${!temRota && !hPart && !s.terminal_partida && !s.portao_partida ? html`<span>${s.situacao_txt}</span>` : nothing}`
              : html`<span>${st.tem_chave ? "Atualiza sozinho na véspera e no dia do voo" : "Configure a AirLabs em Integrações para acompanhar"}</span>`}
          </div>
        </div>`;
      })}
    </div>`;
  }

  /**
   * Mais › Férias: from when to when the routines and the maintenance rest (the medicines go on). On its own
   * screen (head false) the title is already Férias: only the line about it.
   */
  _renderAwayOptions(head = true) {
    const a = this._away();
    const today = ymd(new Date(this._now));
    const set = (from, to) => this._saveAppPrefs({ away: { from, to: to < from ? from : to } });
    return html`<div class="panel" id="ferias">
      ${/* A chave é o Ninguém em casa; dentro dela, com as datas, a de férias */ ""}
      ${head === "tela" ? this._secHead("plane", "Dias fora") : head ? this._secHead("plane", "Ninguém em casa") : nothing}
      <div class="row switch-row">
        <div class="grow"><div class="label">Ninguém em casa</div><div class="hint">Pausa as rotinas, as tarefas e as manutenções nesses dias.</div></div>
        <label class="switch"><input type="checkbox" switch role="switch" .checked=${!!a} @change=${(e) => this._saveAppPrefs({ away: e.target.checked ? { from: today, to: ymd(addDays(fromYmd(today), 4)) } : null })} aria-label="Ninguém em casa" /><span class="track"></span></label>
      </div>
      ${a
        ? html`<div class="sub-op"><div class="sub-box"><div class="away-dates">
            ${datePickField("De", a.from, (v) => v && set(v, a.to), { weekStart: this._app("week_start", 1), bid: "away-from" })}
            ${datePickField("Até", a.to, (v) => v && set(a.from, v), { min: a.from, weekStart: this._app("week_start", 1), bid: "away-to" })}
          </div>
          <span class="field-hint away-cal">${icon("calendar-x")}<span>As rotinas e as manutenções voltam em ${dateShort(addDays(fromYmd(a.to), 1), new Date(this._now))}. O Google Agenda também não avisa nesses dias.</span></span>
          <div class="row switch-row away-ferias">
            <div class="grow"><div class="label">De férias</div><div class="hint">No Agora, aparece «De férias» no lugar de «Ninguém em casa».</div></div>
            <label class="switch"><input type="checkbox" switch role="switch" .checked=${!!a.ferias} @change=${(e) => this._saveAppPrefs({ away: { ...a, ferias: e.target.checked || undefined } })} aria-label="De férias" /><span class="track"></span></label>
          </div>
          ${this._renderMalaFora()}
          ${this._renderVoosBox(a.from)}
        </div></div>`
        : this._voos && this._voos.voos && this._voos.voos.length
          ? html`<div class="sub-op"><div class="sub-box">${this._renderVoosBox(today)}</div></div>`
          : nothing}
    </div>`;
  }

  /** A janela Dias fora, com as mesmas datas de Mais › Pessoas e férias (o away das preferências). Já com dias fora, abre com eles e o Tirar. */
  _openFora() {
    const a = this._away();
    const today = ymd(new Date(this._now));
    this._openSheet("fora", { from: a ? a.from : today, to: a ? a.to : ymd(addDays(fromYmd(today), 4)), tinha: !!a });
  }

  _renderForaSheet() {
    const f = this._form || {};
    const ws = this._app("week_start", 1);
    return html`${this._sheetHead("Dias fora", null, "plane")}
      <div class="away-dates">
        ${datePickField("De", f.from, (v) => this._foraDe(v), { weekStart: ws, bid: "fora-from" })}
        ${datePickField("Até", f.to, (v) => this._foraAte(v), { min: f.from, weekStart: ws, bid: "fora-to" })}
      </div>
      <span class="field-hint away-cal">${icon("calendar-x")}<span>As rotinas, as tarefas e as manutenções voltam em ${dateShort(addDays(fromYmd(f.to), 1), new Date(this._now))}.</span></span>
      <div class="sheet-actions">
        ${f.tinha ? html`<button class="btn outline" data-fora="tirar" @click=${() => this._saveFora(null)}>${icon("x")}Tirar os dias fora</button>` : nothing}
        <button class="btn primary" data-fora="salvar" @click=${() => this._saveFora({ from: f.from, to: f.to })}>${icon("check")}Salvar</button>
      </div>`;
  }

  /** O De: o Até nunca fica antes dele. */
  _foraDe(v) {
    const f = this._form || {};
    if (v) this._setForm({ from: v, to: f.to < v ? v : f.to });
  }

  /** O Até: nunca antes do De. */
  _foraAte(v) {
    const f = this._form || {};
    if (v) this._setForm({ to: v < f.from ? f.from : v });
  }

  async _saveFora(away) {
    if ((await this._saveAppPrefs({ away })) === false) return;
    if (this._janela) this._janelaSalvo = true;
    await this._closeSheet();
    this._showToast(away ? "Dias fora salvos" : "Dias fora tirados");
  }

  async _loadVoos() {
    if (!this.api || !this.api.voosEstado) return;
    try {
      this._voos = await this.api.voosEstado();
      this._voosErro = "";
    } catch (err) {
      this._voosErro = naoVeio(err, "CronologIA"); // o que já tinha chegado continua na tela
    }
    this.requestUpdate();
  }

  async _salvarChaveAirLabs() {
    const key = String(this._airlabsKey || "").trim();
    if (!key) return this._showToast("Cole a chave da AirLabs antes de salvar.");
    this._airlabsBusy = true;
    this.requestUpdate();
    try {
      this._voos = await this.api.voosChave(key);
      this._airlabsKey = "";
      const r = await this.api.voosTestar();
      this._airlabsMsg = r.msg || "";
      if (r.cota && this._voos) this._voos = { ...this._voos, cota: r.cota };
      this._showToast(r.ok ? "Chave da AirLabs salva e testada." : r.msg || "Chave salva, mas o teste falhou.");
    } catch (e) {
      this._showToast(naoDeu("Não consegui salvar", e));
    } finally {
      this._airlabsBusy = false;
      this.requestUpdate();
    }
  }

  async _testarAirLabs() {
    this._airlabsBusy = true;
    this.requestUpdate();
    try {
      const r = await this.api.voosTestar();
      this._airlabsMsg = r.msg || "";
      if (r.cota && this._voos) this._voos = { ...this._voos, cota: r.cota };
      this._showToast(r.msg || (r.ok ? "AirLabs pronta." : "Falhou."));
    } catch (e) {
      this._airlabsMsg = e.message;
      this._showToast(e.message);
    } finally {
      this._airlabsBusy = false;
      this.requestUpdate();
    }
  }

  async _apagarAirLabs() {
    this._airlabsBusy = true;
    this.requestUpdate();
    try {
      this._voos = await this.api.voosChave(null);
      this._airlabsKey = "";
      this._airlabsMsg = "";
      this._showToast("Chave da AirLabs apagada.");
    } catch (e) {
      this._showToast(naoDeu("Não consegui apagar", e));
    } finally {
      this._airlabsBusy = false;
      this.requestUpdate();
    }
  }

  _openVooForm({ date = null } = {}) {
    this._openPessoa({ fromAvisos: true, aba: "voo", date: date ? ymd(date) : "" });
  }

  async _saveVooForm(outro = false) {
    const f = this._form || {};
    const codigo = String(f.codigo || "").trim();
    if (!codigo) {
      this._showToast("Escreva o código do voo (ex.: LA3021).");
      this._recusar("codigo");
      return;
    }
    const data = f.date || ymd(new Date(this._now));
    const nota = String(f.nota || "").trim();
    this._setForm({ saving: true });
    this._voosBusy = true;
    try {
      this._voos = await this.api.voosAdicionar({ codigo, data, nota });
      if (outro) {
        this._showToast("Voo adicionado.");
        return this._abrirOutro(() => this._openPessoa({ fromAvisos: true, aba: "voo", date: data }));
      }
      this._closeSheet();
      this._showToast("Voo adicionado.");
    } catch (e) {
      this._setForm({ saving: false });
      this._showToast(e.message);
    } finally {
      this._voosBusy = false;
      this.requestUpdate();
    }
  }

  async _adicionarVoo() {
    const a = this._away();
    const codigo = String(this._vooCod || "").trim();
    const data = this._vooData || (a && a.from) || ymd(new Date(this._now));
    const nota = String(this._vooNota || "").trim();
    if (!codigo) return this._showToast("Escreva o código do voo (ex.: LA3021).");
    this._voosBusy = true;
    this.requestUpdate();
    try {
      this._voos = await this.api.voosAdicionar({ codigo, data, nota });
      this._vooCod = "";
      this._vooNota = "";
      this._showToast("Voo adicionado.");
    } catch (e) {
      this._showToast(e.message);
    } finally {
      this._voosBusy = false;
      this.requestUpdate();
    }
  }

  async _removerVoo(id) {
    this._voosBusy = true;
    this.requestUpdate();
    try {
      this._voos = await this.api.voosRemover(id);
      this._showToast("Voo apagado.");
    } catch (e) {
      this._showToast(e.message);
    } finally {
      this._voosBusy = false;
      this.requestUpdate();
    }
  }

  async _atualizarVoos(id = "") {
    this._voosBusy = true;
    this.requestUpdate();
    try {
      this._voos = await this.api.voosAtualizar(id);
      this._showToast("Voos atualizados.");
    } catch (e) {
      this._showToast(e.message);
    } finally {
      this._voosBusy = false;
      this.requestUpdate();
    }
  }

  _renderVoosBox() {
    const st = this._voos || { tem_chave: false, voos: [] };
    const lista = st.voos || [];
    const now = new Date(this._now);
    return html`<div class="voos-box">
      <div class="voos-head">
        <span class="label">${icon("plane")}Voos acompanhados</span>
        ${st.tem_chave && lista.length ? html`<button type="button" class="text-btn" ?disabled=${!!this._voosBusy} @click=${() => this._atualizarVoos()}>${icon("rotate-ccw")}Atualizar</button>` : nothing}
      </div>
      ${lista.length
        ? html`<div class="voos-list">
            ${lista.map((v) => {
              const s = v.status;
              const rota = s && s.origem && s.destino ? `${s.origem} → ${s.destino}` : "";
              const h = s ? this._vooHora(s.partida_est || s.partida_prev) : "";
              const local = s ? [s.terminal_partida ? `Terminal ${s.terminal_partida}` : "", s.portao_partida ? `Portão ${s.portao_partida}` : ""].filter(Boolean).join(" · ") : "";
              return html`<div class="voo-row">
                <span class="voo-ic" aria-hidden="true">${icon("plane")}</span>
                <div class="voo-info">
                  <div class="voo-title"><b>${v.codigo}</b>${rota ? html`<span>${rota}</span>` : nothing}</div>
                  <div class="voo-meta">${[v.nota, dateShort(fromYmd(v.data), now)].filter(Boolean).join(" · ")} · ${s ? html`${s.situacao_txt}${h ? ` · ${h}` : ""}${local ? ` · ${local}` : ""}${s.atraso_min >= 10 ? html` <span class="aw-voo-atraso">Atrasado ${s.atraso_min} min</span>` : nothing}` : "Aguardando dados do voo"}</div>
                </div>
                <div class="voo-acts">
                  ${st.tem_chave ? html`<button type="button" class="icon-btn" title="Atualizar voo" aria-label="Atualizar voo ${v.codigo}" ?disabled=${!!this._voosBusy} @click=${() => this._atualizarVoos(v.id)}>${icon("rotate-ccw")}</button>` : nothing}
                  <button type="button" class="icon-btn danger" title="Apagar voo" aria-label="Apagar voo ${v.codigo}" ?disabled=${!!this._voosBusy} @click=${() => this._removerVoo(v.id)}>${icon("trash")}</button>
                </div>
              </div>`;
            })}
          </div>`
        : html`<div class="hint">Nenhum voo acompanhado. Toque em Adicionar e escolha Voo.</div>`}
      ${st.tem_chave ? nothing : html`<span class="field-hint">${icon("info")}<span>Para receber avisos de atraso e portão, ligue Voos (AirLabs) em Mais › Configurações › Integrações.</span></span>`}
    </div>`;
  }

  _renderAirLabsPanel() {
    if (this._voosErro && !this._voos) return this._naoChegou("airlabs", this._secHead("plane", "Voos (AirLabs)"), this._voosErro, () => this._loadVoos());
    const st = this._voos || { tem_chave: false, cota: null, voos: [] };
    const c = st.cota;
    const u = c ? Math.max(0, Number(c.usadas) || 0) : 0;
    const lim = c ? Math.max(1, Number(c.limite) || 1000) : 1000;
    const rest = c ? Math.max(0, Number(c.restam != null ? c.restam : lim - u) || 0) : 1000;
    const pct = Math.min(100, Math.round((u * 100) / lim));
    const cotaCls = pct >= 90 || rest === 0 ? " erro" : pct >= 70 ? " aviso" : "";
    return html`<div class="panel" id="airlabs">
      ${this._secHead("plane", "Voos (AirLabs)", "Avisa no celular atraso, horário e portão dos voos das férias.")}
      <p class="airlabs-help">Até 1.000 consultas grátis por mês em <a class="site" href="https://airlabs.co/" target="_blank" rel="noopener noreferrer">airlabs.co</a>.</p>
      ${this._airlabsMsg ? html`<p class="airlabs-st${st.tem_chave ? " ok" : ""}">${this._airlabsMsg}</p>` : nothing}
      ${st.tem_chave && c ? html`<div class="airlabs-cota${cotaCls}">
        <div class="airlabs-cota-top"><span class="airlabs-cota-k">Usado neste mês</span><b class="airlabs-cota-v">${u.toLocaleString("pt-BR")} de ${lim.toLocaleString("pt-BR")} consultas</b><span class="airlabs-cota-r">restam ${rest.toLocaleString("pt-BR")}</span></div>
        <div class="airlabs-cota-bar" aria-hidden="true"><i style="width:${pct}%"></i></div>
      </div>` : nothing}
      ${this._administra() ? this._airLabsChave(st) : html`<span class="field-hint">${icon("info")}<span>Só quem administra muda as chaves e as contas da casa.</span></span>
        ${st.tem_chave ? html`<div class="ai-actions"><button type="button" class="btn outline" ?disabled=${!!this._airlabsBusy} @click=${() => this._testarAirLabs()}>${icon("rotate-ccw")}Testar</button></div>` : nothing}`}
    </div>`;
  }

  /** O campo e os botões da chave, só para quem administra (o servidor confere); os outros veem o uso do mês e o Testar. */
  _airLabsChave(st) {
    return html`<div class="field">
        <label class="flabel" for="airlabs-key">Chave${st.tem_chave ? html`<span class="airlabs-badge">Guardada</span>` : nothing}</label>
        <input id="airlabs-key" type="password" autocomplete="off" placeholder=${st.tem_chave ? "••••••••••••••••" : "Cole a chave aqui"} .value=${this._airlabsKey || ""} @input=${(e) => { this._airlabsKey = e.target.value; }} />
      </div>
      <div class="ai-actions"><button type="button" class="btn primary" ?disabled=${!!this._airlabsBusy} @click=${() => this._salvarChaveAirLabs()}>${icon("check")}Salvar e testar</button></div>
      ${st.tem_chave
        ? html`<div class="ai-actions two">
            <button type="button" class="btn outline" ?disabled=${!!this._airlabsBusy} @click=${() => this._testarAirLabs()}>${icon("rotate-ccw")}Testar</button>
            <button type="button" class="btn danger" ?disabled=${!!this._airlabsBusy} @click=${() => this._apagarAirLabs()}>${icon("trash")}Apagar</button>
          </div>`
        : nothing}`;
  }
};
