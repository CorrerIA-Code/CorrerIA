// O modo férias e os voos: o aviso no alto, as datas e o acompanhamento de cada voo. Mixed into <cronologia-app>.
import { html, nothing } from "../../../vendor/lit-all.min.js";
import { datePickField } from "../../components/date-picker.js";
import { didNotCome } from "../../shared/search.js";
import { plural, ymd, fromYmd, startOfDay, addDays, dayDiff, dayLabel, dateShort, failedMsg } from "../../helpers/util.js";
import { icon } from "../../helpers/icon.js";

/** O que as férias deixaram fora do lugar no calendário: [o que houve, por quê, como resolver]. sai e fica: os dias do que sobra e do certo. */
const LEFT = {
  recusou: (sai) => [
    "ficou em dois dias",
    "O dia mudou por causa dos dias fora, mas o calendário não deixou apagar o de antes. O CronologIA tenta de novo a cada meia hora.",
    `Para resolver agora, apague o de ${sai} no próprio calendário.`,
  ],
  dois: (_sai, fica) => [
    "ficou em dois dias",
    "O dia mudou por causa dos dias fora. O CronologIA não tem certeza de qual dos dois é o dele, e não apaga nenhum.",
    `Para resolver, veja os dois no próprio calendário e apague o que sobra. O dia certo é ${fica}.`,
  ],
  um: (sai, fica) => [
    `ficou em ${sai}`,
    `O dia mudou por causa dos dias fora. O CronologIA não tem certeza de qual compromisso de ${sai} é o dele, e não mexe em nenhum.`,
    `Para resolver, mude o certo para ${fica} no próprio calendário.`,
  ],
};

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

  /** O que as férias mudaram de dia e o calendário não deixou tirar do dia de antes: o nome, os dois dias e qual apagar. */
  _renderAwayLeft() {
    const now = new Date(this._now);
    const day = (d) => dateShort(fromYmd(d), now);
    return (this._ix().ferias_sobras || [])
      .filter((x) => this._visible().some((c) => c.id === x.cal))
      .map((x) => {
        const [out, right] = [day(x.sai), day(x.fica)];
        const [where, says, solve] = (LEFT[x.duvida] || LEFT.recusou)(out, right);
        return html`<details class="notice-detail time-notice">
          <summary>${icon("calendar-x")}<span class="av-t">${x.nome} ${where}<small>${x.duvida === "um" ? `O dia certo é ${right}` : `${out} e ${right}`} · ${(this._cal(x.cal) || {}).name || "Calendário"}</small></span>${icon("chevron-down", "av-ch")}</summary>
          <div class="av-body"><p>${says}</p><p>${solve}</p></div>
        </details>`;
      });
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
      ${this._renderFlightsBanner()}${this._renderTripDocs()}
      <button class="text-btn aw-end" @click=${() => this._saveAppPrefs({ away: null })}>${icon("x")}${a.ferias ? (on ? "Encerrar férias" : "Cancelar férias") : on ? "Encerrar" : "Cancelar"}</button>
    </div>`;
  }

  _flightTime(s) {
    const m = String(s || "").match(/\b(\d{2}:\d{2})\b/);
    return m ? m[1] : "";
  }

  _renderFlightsBanner() {
    const st = this._voos;
    const itemList = st && Array.isArray(st.voos) ? st.voos : [];
    if (!itemList.length) return nothing;
    const now = new Date(this._now);
    return html`<div class="aw-flights">
      ${itemList.map((v) => {
        const s = v.status;
        const hasRoute = !!(s && s.origem && s.destino);
        const hPart = s ? this._flightTime(s.partida_est || s.partida_prev) : "";
        const hArrival = s ? this._flightTime(s.chegada_est || s.chegada_prev) : "";
        const delay = !!(s && s.atraso_min >= 10);
        const canceled = !!(s && (s.situacao === "cancelled" || s.situacao === "diverted"));
        const inFlight = !!(s && s.situacao === "active");
        const stCls = delay || canceled ? "bad" : inFlight ? "live" : "ok";
        return html`<div class="aw-flight ${delay || canceled ? "warning" : ""}">
          <div class="aw-flight-top">
            <span class="aw-flight-code">${icon("plane")}<b>${v.codigo}</b></span>
            ${v.nota ? html`<span class="aw-flight-note">${v.nota}</span>` : nothing}
            ${s
              ? html`<span class="aw-flight-st ${stCls}">${delay ? `Atrasado ${s.atraso_min} min` : s.situacao_txt}</span>`
              : nothing}
            <span class="aw-flight-date">${dateShort(fromYmd(v.data), now)}</span>
          </div>
          ${hasRoute
            ? html`<div class="aw-flight-track">
                <div class="aw-flight-pt"><b>${s.origem}</b>${hPart ? html`<small>${hPart}</small>` : nothing}</div>
                <div class="aw-flight-line" aria-hidden="true"><i></i>${icon("plane")}<i></i></div>
                <div class="aw-flight-pt at-right"><b>${s.destino}</b>${hArrival ? html`<small>${hArrival}</small>` : nothing}</div>
              </div>`
            : nothing}
          <div class="aw-flight-sub">
            ${s
              ? html`${!hasRoute && hPart ? html`<span class="aw-flight-chip">${icon("clock")}${hPart}</span>` : nothing}
                  ${s.terminal_partida ? html`<span class="aw-flight-chip">Terminal ${s.terminal_partida}</span>` : nothing}
                  ${s.portao_partida ? html`<span class="aw-flight-chip highlight">Portão ${s.portao_partida}</span>` : nothing}
                  ${!hasRoute && !hPart && !s.terminal_partida && !s.portao_partida ? html`<span>${s.situacao_txt}</span>` : nothing}`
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
    const set = (from, to) => this._saveAppPrefs({ away: { ...a, from, to: to < from ? from : to } });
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
          <div class="row switch-row away-vacation">
            <div class="grow"><div class="label">De férias</div><div class="hint">No Agora, aparece «De férias» no lugar de «Ninguém em casa».</div></div>
            <label class="switch"><input type="checkbox" switch role="switch" .checked=${!!a.ferias} @change=${(e) => this._saveAppPrefs({ away: { ...a, ferias: e.target.checked || undefined } })} aria-label="De férias" /><span class="track"></span></label>
          </div>
          ${this._renderSuitcaseOutside()}
          ${this._renderFlightsBox(a.from)}
        </div></div>`
        : this._voos && this._voos.voos && this._voos.voos.length
          ? html`<div class="sub-op"><div class="sub-box">${this._renderFlightsBox(today)}</div></div>`
          : nothing}
    </div>`;
  }

  /** A janela Dias fora, com as mesmas datas de Mais › Pessoas e férias (o away das preferências). Já com dias fora, abre com eles e o Tirar. */
  _openOutside() {
    const a = this._away();
    const today = ymd(new Date(this._now));
    this._openSheet("fora", { from: a ? a.from : today, to: a ? a.to : ymd(addDays(fromYmd(today), 4)), tinha: !!a });
  }

  _renderOutsideSheet() {
    const f = this._form || {};
    const ws = this._app("week_start", 1);
    return html`${this._sheetHead("Dias fora", null, "plane")}
      <div class="away-dates">
        ${datePickField("De", f.from, (v) => this._outsideOf(v), { weekStart: ws, bid: "fora-from" })}
        ${datePickField("Até", f.to, (v) => this._outUntil(v), { min: f.from, weekStart: ws, bid: "fora-to" })}
      </div>
      <span class="field-hint away-cal">${icon("calendar-x")}<span>As rotinas, as tarefas e as manutenções voltam em ${dateShort(addDays(fromYmd(f.to), 1), new Date(this._now))}.</span></span>
      <div class="sheet-actions">
        ${f.tinha ? html`<button class="btn outline" data-outside="tirar" @click=${() => this._saveOutside(null)}>${icon("x")}Tirar os dias fora</button>` : nothing}
        <button class="btn primary" data-outside="salvar" @click=${() => this._saveOutside({ ...this._away(), from: f.from, to: f.to })}>${icon("check")}Salvar</button>
      </div>`;
  }

  /** O De: o Até nunca fica antes dele. */
  _outsideOf(v) {
    const f = this._form || {};
    if (v) this._setForm({ from: v, to: f.to < v ? v : f.to });
  }

  /** O Até: nunca antes do De. */
  _outUntil(v) {
    const f = this._form || {};
    if (v) this._setForm({ to: v < f.from ? f.from : v });
  }

  async _saveOutside(away) {
    const here = this._ofThisWindow();
    if ((await this._saveAppPrefs({ away })) === false) return;
    if (this._dialog) this._janelaSalvo = true;
    await this._closeSheet(here);
    this._showToast(away ? "Dias fora salvos" : "Dias fora tirados");
  }

  async _loadFlights() {
    if (!this.api || !this.api.voosEstado) return;
    try {
      this._voos = await this.api.voosEstado();
      this._voosErro = "";
    } catch (err) {
      this._voosErro = didNotCome(err, "CronologIA"); // o que já tinha chegado continua na tela
    }
    this.requestUpdate();
  }

  async _saveAirLabsKey() {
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
      this._showToast(failedMsg("Não consegui salvar", e));
    } finally {
      this._airlabsBusy = false;
      this.requestUpdate();
    }
  }

  async _testAirLabs() {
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

  async _deleteAirLabs() {
    this._airlabsBusy = true;
    this.requestUpdate();
    try {
      this._voos = await this.api.voosChave(null);
      this._airlabsKey = "";
      this._airlabsMsg = "";
      this._showToast("Chave da AirLabs apagada.");
    } catch (e) {
      this._showToast(failedMsg("Não consegui apagar", e));
    } finally {
      this._airlabsBusy = false;
      this.requestUpdate();
    }
  }

  _openFlightForm({ date = null } = {}) {
    this._openPerson({ fromAvisos: true, aba: "voo", date: date ? ymd(date) : "" });
  }

  async _saveFlightForm(other = false) {
    const f = this._form || {};
    const code = String(f.codigo || "").trim();
    if (!code) {
      this._showToast("Escreva o código do voo (ex.: LA3021).");
      this._refuse("codigo");
      return;
    }
    const data = f.date || ymd(new Date(this._now));
    const note = String(f.nota || "").trim();
    const here = this._ofThisWindow({ saving: true });
    this._voosBusy = true;
    try {
      this._voos = await this.api.voosAdicionar({ codigo: code, data, nota: note });
      if (other && here()) {
        this._showToast("Voo adicionado.");
        return this._openOther(() => this._openPerson({ fromAvisos: true, aba: "voo", date: data }));
      }
      this._closeSheet(here);
      this._showToast("Voo adicionado.");
    } catch (e) {
      if (here()) this._setForm({ saving: false });
      this._showToast(e.message);
    } finally {
      this._voosBusy = false;
      this.requestUpdate();
    }
  }

  async _removeFlight(id) {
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

  async _refreshFlights(id = "") {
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

  _renderFlightsBox() {
    const st = this._voos || { tem_chave: false, voos: [] };
    const itemList = st.voos || [];
    const now = new Date(this._now);
    return html`<div class="flights-box">
      <div class="flights-head">
        <span class="label">${icon("plane")}Voos acompanhados</span>
        ${st.tem_chave && itemList.length ? html`<button type="button" class="text-btn" ?disabled=${!!this._voosBusy} @click=${() => this._refreshFlights()}>${icon("rotate-cw")}Atualizar</button>` : nothing}
      </div>
      ${itemList.length
        ? html`<div class="flights-list">
            ${itemList.map((v) => {
              const s = v.status;
              const route = s && s.origem && s.destino ? `${s.origem} → ${s.destino}` : "";
              const h = s ? this._flightTime(s.partida_est || s.partida_prev) : "";
              const local = s ? [s.terminal_partida ? `Terminal ${s.terminal_partida}` : "", s.portao_partida ? `Portão ${s.portao_partida}` : ""].filter(Boolean).join(" · ") : "";
              return html`<div class="flight-row">
                <span class="flight-ic" aria-hidden="true">${icon("plane")}</span>
                <div class="flight-info">
                  <div class="flight-title"><b>${v.codigo}</b>${route ? html`<span>${route}</span>` : nothing}</div>
                  <div class="flight-meta">${[v.nota, dateShort(fromYmd(v.data), now)].filter(Boolean).join(" · ")} · ${s ? html`${s.situacao_txt}${h ? ` · ${h}` : ""}${local ? ` · ${local}` : ""}${s.atraso_min >= 10 ? html` <span class="aw-flight-delay">Atrasado ${s.atraso_min} min</span>` : nothing}` : "Aguardando dados do voo"}</div>
                </div>
                <div class="flight-acts">
                  ${st.tem_chave ? html`<button type="button" class="icon-btn" title="Atualizar voo" aria-label="Atualizar voo ${v.codigo}" ?disabled=${!!this._voosBusy} @click=${() => this._refreshFlights(v.id)}>${icon("rotate-ccw")}</button>` : nothing}
                  <button type="button" class="icon-btn danger" title="Apagar voo" aria-label="Apagar voo ${v.codigo}" ?disabled=${!!this._voosBusy} @click=${() => this._removeFlight(v.id)}>${icon("trash")}</button>
                </div>
              </div>`;
            })}
          </div>`
        : html`<div class="hint">Nenhum voo acompanhado. Toque em Adicionar e escolha Voo.</div>`}
      ${st.tem_chave ? nothing : html`<span class="field-hint">${icon("info")}<span>Para receber avisos de atraso e portão, ligue Voos (AirLabs) em Mais › Configurações › Integrações.</span></span>`}
    </div>`;
  }

  _renderAirLabsPanel() {
    if (this._voosErro && !this._voos) return this._didNotArrive("airlabs", this._secHead("plane", "Voos (AirLabs)"), this._voosErro, () => this._loadFlights());
    const st = this._voos || { tem_chave: false, cota: null, voos: [] };
    const c = st.cota;
    const u = c ? Math.max(0, Number(c.usadas) || 0) : 0;
    const lim = c ? Math.max(1, Number(c.limite) || 0) : 1;
    const rest = c ? Math.max(0, Number(c.restam != null ? c.restam : lim - u) || 0) : 0;
    const pct = Math.min(100, Math.round((u * 100) / lim));
    const quotaCls = pct >= 90 || rest === 0 ? " error" : pct >= 70 ? " notice" : "";
    return html`<div class="panel" id="airlabs">
      ${this._secHead("plane", "Voos (AirLabs)", "Avisa no celular atraso, horário e portão dos voos das férias.")}
      <p class="airlabs-help">A chave é grátis em <a class="site" href="https://airlabs.co/" target="_blank" rel="noopener noreferrer">airlabs.co</a>.</p>
      ${this._airlabsMsg ? html`<p class="airlabs-st${st.tem_chave ? " ok" : ""}">${this._airlabsMsg}</p>` : nothing}
      ${st.tem_chave && c ? html`<div class="airlabs-quota${quotaCls}">
        <div class="airlabs-quota-top"><span class="airlabs-quota-k">Usado neste mês</span><b class="airlabs-quota-v">${u.toLocaleString("pt-BR")} de ${lim.toLocaleString("pt-BR")} consultas</b><span class="airlabs-quota-r">restam ${rest.toLocaleString("pt-BR")}</span></div>
        <div class="airlabs-quota-bar" aria-hidden="true"><i style="width:${pct}%"></i></div>
      </div>` : nothing}
      ${this._manages() ? this._airLabsKey(st) : html`<span class="field-hint">${icon("info")}<span>Só quem administra muda as chaves e as contas da casa.</span></span>
        ${st.tem_chave ? html`<div class="ai-actions"><button type="button" class="btn outline" ?disabled=${!!this._airlabsBusy} @click=${() => this._testAirLabs()}>${icon("rotate-cw")}Testar</button></div>` : nothing}`}
    </div>`;
  }

  /** O campo e os botões da chave, só para quem administra (o servidor confere); os outros veem o uso do mês e o Testar. */
  _airLabsKey(st) {
    return html`<div class="field">
        <label class="flabel" for="airlabs-key">Chave${st.tem_chave ? html`<span class="airlabs-badge">Guardada</span>` : nothing}</label>
        <input id="airlabs-key" type="password" autocomplete="off" placeholder=${st.tem_chave ? "••••••••••••••••" : "Cole a chave aqui"} .value=${this._airlabsKey || ""} @input=${(e) => { this._airlabsKey = e.target.value; }} />
      </div>
      <div class="ai-actions"><button type="button" class="btn primary" ?disabled=${!!this._airlabsBusy} @click=${() => this._saveAirLabsKey()}>${icon("check")}Salvar e testar</button></div>
      ${st.tem_chave
        ? html`<div class="ai-actions two">
            <button type="button" class="btn outline" ?disabled=${!!this._airlabsBusy} @click=${() => this._testAirLabs()}>${icon("rotate-cw")}Testar</button>
            <button type="button" class="btn danger" ?disabled=${!!this._airlabsBusy} @click=${() => this._deleteAirLabs()}>${icon("trash")}Apagar</button>
          </div>`
        : nothing}`;
  }
};
