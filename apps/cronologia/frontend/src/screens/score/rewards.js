// Recompensas: the scoreboard tab. Chores and maintenance with points, who did
// them, the period's prize and the history. Mixed into <cronologia-app>.
import { html, nothing, repeat } from "../../../vendor/lit-all.min.js";
import { everyLabel, parseMoney } from "../../../../rootfs/app/services/kinds.js";
import { periodLabel } from "../../../../rootfs/app/services/score.js";
import { saysWho } from "../../../../rootfs/app/services/take-turns.js";
import { colorVars, plural, cap, ymd, fromYmd, dayDiff, dayLabel, failedMsg } from "../../helpers/util.js";
import { icon } from "../../helpers/icon.js";
import { routineSub, routineLate, routineLateRank, byPeriod, partLeft } from "../routines/labels.js";
import { fold, hasAll } from "../../shared/search.js";
import { oneLine, initial, THIS } from "./terms.js";
import { WhoDid } from "./who-did.js";
import { DemeritsMixin } from "./demerits.js";
import { ScoreHistory } from "./history.js";
import { ScoreSettings } from "./score-settings.js";

/** As linhas que a busca da aba Recompensas olha, cartão por cartão (o resto do cartão é o título dele). */
export const REC_ROWS = ".chore, .demerit, .statement-row, .hist-row, .prize-person, .prize-next, .allowance-row";

/**
 * Esconde, em cada cartão da raiz, as linhas que não casam com q (já dobrado), e o dia do Extrato que ficou sem linha; o cartão sem nenhuma linha
 * que case (e sem o texto dele casar, como o placar) some inteiro. Devolve true quando algum cartão ficou.
 */
export function searchRewards(root, q) {
  let someOne = false;
  for (const p of root.querySelectorAll(":scope > .panel")) {
    const rows = [...p.querySelectorAll(REC_ROWS)];
    let has = false;
    for (const l of rows) {
      const v = !q || hasAll(l.textContent, q);
      l.toggleAttribute("data-search-outside", !v);
      has = has || v;
    }
    for (const d of p.querySelectorAll(".statement-day")) {
      let n = d.nextElementSibling;
      let alive = false;
      while (n && !n.classList.contains("statement-day")) {
        if (n.matches(REC_ROWS) && !n.hasAttribute("data-search-outside")) alive = true;
        n = n.nextElementSibling;
      }
      d.toggleAttribute("data-search-outside", !!q && !alive);
    }
    const stays = !q || has || (!rows.length && hasAll(p.textContent, q));
    p.toggleAttribute("data-search-outside", !stays);
    someOne = someOne || stays;
  }
  return someOne;
}
// Outro, o placar que fecha a cada N dias, semanas ou meses
const NOUN = { semana: "semana", quinzena: "quinzena", mes: "mês", outro: "período" };
const NEXT = { semana: "da próxima semana", quinzena: "da próxima quinzena", mes: "do próximo mês", outro: "do próximo período" };
const BY = { semana: "Por semana", quinzena: "Por quinzena", mes: "Por mês", outro: "Por período" };
const LAST = { semana: "Semana passada", quinzena: "Quinzena passada", mes: "Mês passado", outro: "Período passado" };

export const RewardsMixin = (Base) =>
  class extends WhoDid(DemeritsMixin(ScoreHistory(ScoreSettings(Base)))) {

    // ------------------------------------------------------------ the tab

    _renderRewards() {
      const s = this._score();
      // off, the bar shows Rotinas instead (_shownView); this only while the index catches up
      if (!s || !s.enabled || !s.participants.length) return this._renderRoutinesTab();
      const now = new Date(this._now);
      const cur = s.current;
      const left = dayDiff(fromYmd(cur.end), now);
      const closes = left <= 1 ? "fecha hoje à meia-noite" : `fecha em ${plural(left, "dia", "dias")}`;
      const total = s.rows.reduce((a, r) => a + r.points, 0);
      // O Procurar no alto, com o Abrir tudo na mesma linha (como em Mais › Calendários); o _searchRewards, no updated, esconde as linhas e os
      // cartões que não casam
      const side = html`<button type="button" class="fold-all-button" data-cabecas=".panel.fold > .fold-head" data-escopo=".page" data-min="1" hidden></button>`;
      return html`<section class="page rewards">
        ${this._renderHead("Recompensas", { text: `${cap(NOUN[s.period])} de ${cur.label} · ${closes}` })}
        ${this._searchField("recompensas", "Procurar nas recompensas", false, side)}${this._searching("recompensas") ? this._searchNothing("recompensas", "rec-nothing") : nothing}
        ${this._renderLastResult(s)}
        <div class="panel board">
          ${s.rows.length === 2 ? this._renderDuel(s, total) : this._renderRanking(s)}
          ${this._boardFoot(s, total)}
        </div>
        ${this._renderPrize(s)}
        ${this._renderAllowance(s)}
        ${s.manual ? this._renderToScore() : nothing}
        ${s.manual ? this._renderFutureScore() : nothing}
        ${this._renderDemerits(s)}
        ${this._renderBankStatement(s)}
        ${this._renderHistory(s)}
      </section>`;
    }

    /** A busca da aba Recompensas (no updated): as linhas e os cartões que não casam somem. */
    _searchRewards() {
      const root = this.renderRoot && this.renderRoot.querySelector(".page.rewards");
      if (!root) return;
      const q = this._searching("recompensas") ? fold(this._search.recompensas) : "";
      const someOne = searchRewards(root, q);
      const nothingVal = root.querySelector("#rec-nothing");
      if (nothingVal) nothingVal.hidden = someOne || !q;
    }

    /** Who is ahead (and by how much), a tie, or nobody yet. */
    _boardFoot(s, total) {
      const lead = s.leader;
      return html`<div class="board-foot">${lead ? html`${icon("crown")}<span><b>${lead}</b> na frente${s.rows[1] ? ` por ${plural(s.rows[0].points - s.rows[1].points, "ponto", "pontos")}` : ""}</span>` : html`<span>${total ? "Empatados" : "Ninguém pontuou"}</span>`}</div>`;
    }

    /** Placar na tela cheia (Mais › Recompensas; on unless turned off): app.placar_cheia false is off. */
    _scoreboardFullOn() {
      return this._app("placar_cheia", true) !== false;
    }

    /**
     * Agora › Placar: only in the Tela cheia (the screen of the house), with the placar on: the points of the period and who is ahead, the same
     * board as Recompensas.
     */
    /** Nav, the ‹ › of the block of the CorrerIA when the Placar is one of its lists. */
    /** Compacto, uma linha por pessoa, sem o duelo grande nem a linha de baixo. */
    _renderScoreboardNow(nav = nothing, compact = false) {
      if (!this._scoreboardHere()) return nothing;
      const s = this._score();
      const total = s.rows.reduce((a, r) => a + r.points, 0);
      return html`<div class="panel board now-board ${compact ? "is-compact" : ""}" id="placar-agora">
        ${this._panelHead("trophy", "gold", "Placar", nav === nothing ? s.current.label : "", { extra: nav })}
        ${compact ? this._renderRanking(s) : s.rows.length === 2 ? this._renderDuel(s, total) : this._renderRanking(s)}
        ${compact ? nothing : this._boardFoot(s, total)}
        ${/* Com visita em casa, sem os valores do cofrinho */ compact || (this._withVisit && this._withVisit()) ? nothing : this._allowanceTargets(s)}
      </div>`;
    }

    // ------------------------------------------------------------ Mesada pelos pontos (services/allowance.js)

    /** Quanto falta para o que a pessoa quer comprar (o cofrinho do GerencIA), com a barra. */
    _allowanceRemaining(m) {
      const isReady = m.falta <= 0;
      return html`<small>${isReady ? `Já dá para ${m.quer}` : `Faltam ${this._money(m.falta)} para ${m.quer}`}</small><span class="rank-bar"><i style="width:${Math.min(100, Math.max(0, (m.saldo / m.custa) * 100)).toFixed(1)}%"></i></span>`;
    }

    /** Recompensas › Mesada: o que os pontos já dão neste período, o que há no cofrinho e quanto falta. */
    _renderAllowance(s) {
      const rows = s.mesada_agora || [];
      if (!rows.length) return nothing;
      return html`<div class="panel allowance" id="mesada">
        ${this._panelHead("wallet", "gold", `Mesada ${THIS[s.period]}`)}
        <div class="allowance-list">${rows.map((m) => html`<div class="allowance-row" style=${colorVars(this._pColor(m.nome), this._dark)}>
          <span class="avatar">${initial(m.nome)}</span>
          <span class="rank-main"><b>${m.nome}</b>${m.saldo == null ? nothing : html`<small>No cofrinho: ${this._money(m.saldo)}</small>`}${m.quer ? this._allowanceRemaining(m) : nothing}</span>
          <span class="rank-pts">${this._money(m.valor)}</span>
        </div>`)}</div>
      </div>`;
    }

    /** O Placar da Tela cheia: só quem quer comprar alguma coisa. */
    _allowanceTargets(s) {
      const rows = (s.mesada_agora || []).filter((m) => m.quer);
      if (!rows.length) return nothing;
      return html`<div class="allowance-list targets">${rows.map((m) => html`<div class="allowance-row" style=${colorVars(this._pColor(m.nome), this._dark)}>
        <span class="avatar sm2">${initial(m.nome)}</span><span class="rank-main">${this._allowanceRemaining(m)}</span>
      </div>`)}</div>`;
    }

    /**
     * Configurações › Opções › Placar › Mesada pelos pontos: para cada pessoa, um valor fixo e quanto vale cada ponto. Só com o GerencIA ligado e
     * que tenha os cofrinhos; sem ele, a chave diz o que falta.
     */
    _renderAllowanceOption(s) {
      const m = s.mesada || { on: false, pessoas: {} };
      const g = (this._home && this._home.gerencia) || {};
      const has = g.ligado && Array.isArray(g.cofrinhos);
      const on = m.on && this._app("gerencia_on", false) === true;
      const missing = on || has ? "" : g.fechado ? "Só para quem abre o GerencIA." : !g.ligado ? "Ligue antes o GerencIA em Integrações." : "Atualize o GerencIA para usar.";
      const change = (name, field, text) => {
        const v = parseMoney(text) || 0;
        const src = m.pessoas[name] || { fixo: 0, ponto: 0 };
        if (v !== src[field]) this._scorePrefs({ mesada: { on: true, pessoas: { ...m.pessoas, [name]: { ...src, [field]: v } } } });
      };
      const field = (name, k, label) => html`<label class="allowance-field"><span>${label}</span><span class="money"><span>R$</span><input type="text" inputmode="decimal" maxlength="10" placeholder="0,00" aria-label="${label}, ${name}" .value=${m.pessoas[name] && m.pessoas[name][k] ? m.pessoas[name][k].toFixed(2).replace(".", ",") : ""} @change=${(e) => change(name, k, e.target.value)} /></span></label>`;
      return html`<div class="row switch-row">
          <div class="grow"><div class="label">Mesada pelos pontos</div><div class="hint">${missing || "Quando o placar fecha, o valor vai para o cofrinho no GerencIA."}</div></div>
          <label class="switch"><input type="checkbox" switch role="switch" .checked=${on} ?disabled=${!!missing} @change=${(e) => this._scorePrefs({ mesada: { ...m, on: e.target.checked } })} aria-label="Mesada pelos pontos" /><span class="track"></span></label>
        </div>
        ${on ? html`<div class="sub-op"><div class="sub-box allowance-op">${s.participants.map((n) => html`<div class="field allowance-who"><span class="flabel">${icon("user-round", "lbl-ic")}${n}</span><div class="allowance-fields">${field(n, "fixo", BY[s.period])}${field(n, "ponto", "Por ponto")}</div></div>`)}</div></div>` : nothing}`;
    }

    /**
     * Which fixed lists of the panel have something to show now (the CorrerIA puts only those in its blocks). The Acontecendo agora only with
     * something going on now (_pnAgoraTem, of the last draw of the panel).
     */
    _recurringsHave() {
      return { agora: !!this._pnAgoraTem, aseguir: true, depois: true, tarefasdia: true, folha: !!this._folhaTem, placar: this._scoreboardHere() };
    }

    /** The Placar of the Tela cheia has something to show (the CorrerIA asks before putting it in a block). */
    _scoreboardHere() {
      try {
        return !!(this._fullOn && this._fullOn()) && this._scoreOn() && this._scoreboardFullOn();
      } catch {
        return false; // before the data comes
      }
    }

    _renderDuel(s, total) {
      const [a, b] = s.participants.map((p) => s.rows.find((r) => r.name === p) || { name: p, points: 0, count: 0, demerits: 0 });
      // with deméritos a side can go below zero: measure both from the lowest
      const lo = Math.min(0, a.points, b.points);
      const span = a.points - lo + (b.points - lo);
      const share = span ? (a.points - lo) / span : 0.5;
      const side = (r, right) => html`<div class="duel-side ${right ? "right" : ""} ${s.leader === r.name ? "lead" : ""}" style=${colorVars(this._pColor(r.name), this._dark)}>
        <span class="avatar xl">${initial(r.name)}${s.leader === r.name ? html`<span class="crown">${icon("crown")}</span>` : nothing}</span>
        <b class="duel-name">${r.name}</b>
        <span class="duel-pts">${r.points}</span>
        <small>${plural(r.count, "tarefa", "tarefas")}${r.demerits ? html` · <span class="neg-text">${plural(r.demerits, "demérito", "deméritos")}</span>` : nothing}</small>
      </div>`;
      return html`<div class="duel">
          ${side(a, false)}
          <span class="duel-x">×</span>
          ${side(b, true)}
        </div>
        <div class="tug" style="--a:${this._pColor(a.name).fill};--b:${this._pColor(b.name).fill}" role="img" aria-label="${a.name} ${a.points} pontos, ${b.name} ${b.points} pontos">
          <span style="width:${(share * 100).toFixed(1)}%"></span>
        </div>`;
    }

    _renderRanking(s) {
      const max = Math.max(1, ...s.rows.map((r) => r.points));
      const bar = (r) => Math.max(0, (r.points / max) * 100).toFixed(1);
      return html`<div class="ranking">
        ${s.rows.map(
          (r, i) => html`<div class="rank-row ${s.leader === r.name ? "lead" : ""}" style=${colorVars(this._pColor(r.name), this._dark)}>
            <span class="rank-n">${i + 1}</span><span class="avatar">${initial(r.name)}</span>
            <span class="rank-main"><b>${r.name}</b><span class="rank-bar"><i style="width:${bar(r)}%"></i></span></span>
            <span class="rank-pts">${r.points}</span>
          </div>`,
        )}
      </div>`;
    }

    _renderLastResult(s) {
      const h = s.history && s.history[0];
      if (!h || h.delivered) return nothing;
      const now = new Date(this._now);
      if (dayDiff(now, fromYmd(h.end)) > 14) return nothing;
      const score = Object.values(h.totals || {}).join(" × ");
      return html`<div class="result-card ${h.winner ? "" : "tie"}" style=${h.winner ? colorVars(this._pColor(h.winner), this._dark) : ""}>
        <span class="result-ic">${icon("trophy")}</span>
        <div class="result-tx">
          <span class="overline">${LAST[s.period]} · ${periodLabel(h.start, h.end)}</span>
          <b>${h.winner ? `${h.winner} venceu` : "Empate"} <span class="result-score">${score}</span></b>
          ${h.reward ? html`<small>${h.winner ? "Prêmio" : "Prêmio em jogo"}: ${h.reward}</small>` : nothing}
        </div>
        ${h.winner && h.reward ? html`<button class="dose-btn agora" @click=${() => this._setDelivered(h.key, true)}>${icon("check")}Entregue</button>` : html`<button class="icon-btn" aria-label="Fechar" @click=${() => this._setDelivered(h.key, true)}>${icon("x")}</button>`}
      </div>`;
    }

    /** Prize of the period: one for whoever wins, or one for each person. */
    _renderPrize(s) {
      const cur = s.current;
      const nx = s.next;
      const per = (p) => Object.keys(p.prizes || {}).length > 0;
      const prizeOf = (p, n) => (p.prizes && p.prizes[n]) || p.reward || "";
      const curSet = per(cur) || !!cur.reward;
      const nextSet = per(nx) || !!nx.reward;
      // O cabeçalho de todo cartão (o _panelHead: o troféu num quadrado de 38 px, o título em 23 px, fecha pelo título) e, embaixo, a linha do
      // prêmio com o Definir; antes, o ícone de 44 px e o título pequeno em maiúsculas, com outro respiro
      return html`<div class="panel prize ${curSet ? "set" : ""}" id="premio">
        ${this._panelHead("trophy", "gold", `${per(cur) ? "Prêmios" : "Prêmio"} ${THIS[s.period]}`)}
        <div class="prize-head">
          ${per(cur) ? nothing : html`<div class="prize-tx">${cur.reward ? html`<b>${cur.reward}</b>` : html`<span class="prize-empty">Sem prêmio. Defina um para todos ou um para cada pessoa.</span>`}</div>`}
          <button class="text-btn" @click=${() => this._openPrize("current")}>${icon(curSet ? "pencil" : "plus")}${curSet ? "Mudar" : "Definir"}</button>
        </div>
        ${per(cur)
          ? html`<div class="prize-people">
              ${s.participants.map((n) => {
                const t = prizeOf(cur, n);
                return html`<div class="prize-person ${s.leader === n ? "lead" : ""}" style=${colorVars(this._pColor(n), this._dark)}>
                  <span class="avatar sm2">${initial(n)}</span>
                  <span class="pp-tx"><small>Se ${n} vencer</small>${t ? html`<b>${t}</b>` : html`<i>sem prêmio</i>`}</span>
                  ${s.leader === n ? html`<span class="pp-lead">${icon("crown")}</span>` : nothing}
                </div>`;
              })}
            </div>`
          : nothing}
        <div class="prize-next">
          <span>${icon("gift")}<span>${per(nx)
            ? html`${cap(NEXT[s.period].replace(/^d[ao] /, ""))}: <b>${s.participants.map((n) => `${n}: ${prizeOf(nx, n) || "sem prêmio"}`).join(" · ")}</b>`
            : nx.reward
              ? html`Prêmio ${NEXT[s.period]}: <b>${nx.reward}</b>`
              : `${cap(NEXT[s.period].replace(/^d[ao] /, ""))}: sem prêmio`}</span></span>
          <button class="text-btn" @click=${() => this._openPrize("next")}>${icon(nextSet ? "pencil" : "plus")}${nextSet ? "Mudar" : "Definir"}</button>
        </div>
      </div>`;
    }

    _openPrize(which) {
      const s = this._score();
      const p = which === "next" ? s.next : s.current;
      const per = p.prizes || {};
      const each = Object.keys(per).length > 0;
      this._openSheet("prize", {
        which,
        key: p.key,
        label: p.label,
        mode: each ? "cada" : "todos",
        shared: p.reward || "",
        per: Object.fromEntries(s.participants.map((n) => [n, per[n] || (each ? "" : p.reward || "")])),
      });
    }

    async _savePrize() {
      const f = this._form;
      if (f.busy) return;
      const shared = f.mode === "todos" ? (f.shared || "").trim() : "";
      const per = f.mode === "cada" ? Object.fromEntries(Object.entries(f.per || {}).map(([n, t]) => [n, (t || "").trim()]).filter(([, t]) => t)) : {};
      const here = this._ofThisWindow({ busy: true });
      try {
        await this.api.scorePrizes(f.key, shared, per);
        this._haptic("success");
        await this._closeSheet(here);
        this._showToast(shared || Object.keys(per).length ? (Object.keys(per).length ? "Prêmios salvos" : "Prêmio salvo") : "Prêmio apagado");
      } catch (err) {
        if (here()) this._setForm({ busy: false }); // a janela fica, com o que foi escrito
        this._showToast(failedMsg("Não consegui salvar", err));
      }
    }

    _renderPrizeSheet() {
      const f = this._form;
      const s = this._score();
      const examples = ["Ex.: jantar fora", "Ex.: café na cama", "Ex.: escolher o filme", "Ex.: folga da louça"];
      return html`${this._sheetHead(`Prêmio ${f.which === "next" ? NEXT[s.period] : THIS[s.period]}`)}
        <p class="sheet-note top">${cap(f.label || "")}</p>
        <div class="seg kind-prize" role="radiogroup" aria-label="Tipo de prêmio">
          ${[
            ["todos", "O mesmo para todos"],
            ["cada", "Um para cada pessoa"],
          ].map(([k, l]) => html`<button class=${f.mode === k ? "on" : ""} role="radio" aria-checked=${f.mode === k ? "true" : "false"} @click=${() => this._setForm({ mode: k })}>${icon(k === "todos" ? "users" : "user-round")}<span>${l}</span></button>`)}
        </div>
        ${f.mode === "todos"
          ? html`<label class="field" data-sem-dobrar>
              <span class="flabel">Quem fizer mais pontos ganha</span>
              <textarea class="grow" rows="1" .value=${f.shared || ""} placeholder="Ex.: escolher o restaurante de domingo" maxlength="200" @keydown=${oneLine} @input=${(e) => this._setForm({ shared: e.target.value })}></textarea>
            </label>`
          : html`${s.participants.map(
                (n, i) => html`<label class="field" data-sem-dobrar style=${i ? "" : "margin-top:14px"}>
                  <span class="flabel">Se ${n} vencer</span>
                  <textarea class="grow" rows="1" .value=${(f.per && f.per[n]) || ""} placeholder=${examples[i % examples.length]} maxlength="200" @keydown=${oneLine} @input=${(e) => this._setForm({ per: { ...this._form.per, [n]: e.target.value } })}></textarea>
                </label>`,
              )}
              <span class="field-hint">${icon("info")}<span>Empate: ninguém leva.</span></span>`}
        <div class="sheet-actions">
          <button class="btn primary" ?disabled=${!!f.busy} @click=${() => this._savePrize()}>${icon("check")}Salvar</button>
        </div>`;
    }

    async _setDelivered(period, delivered) {
      try {
        await this.api.scoreDelivered(period, delivered);
        if (delivered) this._haptic("success");
      } catch (err) {
        this._showToast(err.message);
      }
    }

    /**
     * Para pontuar hoje › Concluídas hoje (n), closed until tapped: the routines and tasks with points done today, the same lines as Agora's (the
     * circle undoes; who got the points). O «hoje» no nome.
     */
    _renderScoreDone(chores, tasks, now) {
      const n = chores.length + tasks.length;
      if (!n) return nothing;
      const open = !!this._scoreDoneOpen;
      return html`<button class="add-line done-fold score-done-fold" tabindex="-1" aria-expanded=${open ? "true" : "false"} @click=${() => ((this._scoreDoneOpen = !open), this.requestUpdate())}>
          ${icon(open ? "chevron-down" : "chevron-right")}<span>Concluídas hoje (${n})</span>
        </button>
        ${open
          ? html`${repeat(chores, (r) => r.key, (r) => this._choreRow(r, now))}
            ${repeat(tasks, (t) => t.key, (t) => html`<div class="chore todo done" data-resultado>
                <button class="chk sq on" @click=${() => this._todoDone(t, false)} aria-label="Reabrir ${t.summary}">${icon("check")}</button>
                <button class="chore-tx" data-abre @click=${() => this._openTask(t.key)}><b>${t.summary}</b><small>concluída · ${t.listName} · ResolvIA</small></button>
                <span class="pts got">+${t.points}</span>
              </div>`)}`
          : nothing}`;
    }

    /**
     * Rotinas futuras: the routines with points that are not for today, to do them earlier and score now. One that comes back N days after done
     * counts from the day it is marked. Era o «Próximas rotinas (n)» recolhido no fim do Para pontuar hoje; agora é o cartão #rotinas-futuras, que
     * fecha pelo título (o aparelho lembra), fora das férias.
     */
    _renderFutureScore() {
      if (this._awayNow && this._awayNow() && this._away()) return nothing;
      const ix = this._ix();
      const now = new Date(this._now);
      const pick = this._pickWho();
      const chores = (ix.routines || []).filter((r) => r.points > 0);
      const t = ymd(now);
      const todays = new Set(chores.map((r) => `${r.cal}|${r.uid}`));
      const list = (ix.catalog || [])
        .filter((c) => c.kind === "rotina" && c.points > 0 && !c.late && c.next > t && !todays.has(`${c.cal}|${c.uid}`) && !this._checkOf(c))
        .sort((a, b) => a.next.localeCompare(b.next) || (a.time || "").localeCompare(b.time || "") || a.summary.localeCompare(b.summary, "pt-BR"));
      if (!list.length) return nothing;
      // Um título por dia (Amanhã, Sexta, 20 de nov…), na ordem em que vencem
      const days = [];
      for (const c of list) {
        const d = days[days.length - 1];
        if (d && d.ymd === c.next) d.list.push(c);
        else days.push({ ymd: c.next, list: [c] });
      }
      return html`<div class="panel chores score-future" id="rotinas-futuras" data-results>
        ${this._panelHead("calendar-range", "ok", "Rotinas futuras", String(list.length))}
        <p class="future-note">Fez antes do dia? Marque aqui.</p>
              ${repeat(days, (d) => d.ymd, (d) => html`<p class="future-day">${icon("calendar-days")}<span>${dayLabel(fromYmd(d.ymd), now, { long: false })}</span><small>${d.list.length}</small></p>
              <div class="future-list">${repeat(d.list, (c) => c.key, (c) => {
                const it = { key: c.key, summary: c.summary, points: c.points };
                // the day is in the title above; the line says the time, the back after and who
                const sub = [c.time || "", c.after ? `volta ${everyLabel(c.after)} depois` : "", saysWho(c)].filter(Boolean).join(" · ");
                return html`<div class="chore future" data-resultado>
                  <button class="chk" @click=${() => this._markDone(it, "rotina")} aria-label="Marcar ${c.summary} como feita hoje"></button>
                  <button class="chore-tx" data-abre @click=${() => this._openIndexItem(c)}><b>${c.summary}</b>${pick || sub ? html`<small>${pick ? html`<span class="pts-inline">+${c.points}</span>${sub ? " · " : ""}` : nothing}${sub}</small>` : nothing}</button>
                  ${pick ? this._renderQuickWho(c.summary, c.points, (p) => this._markDone(it, "rotina", p)) : html`<span class="pts">+${c.points}</span>`}
                </div>`;
              })}</div>`)}
      </div>`;
    }

    _renderToScore() {
      const ix = this._ix();
      const now = new Date(this._now);
      const chores = (ix.routines || []).filter((r) => r.points > 0);
      // Modo férias: no maintenance to score (the routines are paused by the server), and it says so
      const away = this._awayNow && this._awayNow() ? this._away() : null;
      const maint = away ? [] : (ix.maint || []).filter((m) => m.points > 0 && m.state !== "ok");
      // ResolvIA tasks with points that are due (or were done) today
      const tasks = away ? [] : this._all().items.filter((t) => t.points > 0 && (t.undated || (t.done ? t.days === 0 : t.overdue || t.days === 0)));
      const done = chores.filter((r) => r.done).length + tasks.filter((t) => t.done).length;
      const total = chores.length + tasks.length;
      // Marcar por outras pessoas: the initials on each row, as on the start screen
      const pick = this._pickWho();
      // what still gives points; the done ones of today at the end, folded (Concluídas (n), as on Agora)
      const openChores = byPeriod(chores.filter((r) => !r.done), now);
      const openTasks = tasks.filter((t) => !t.done);
      // Uma lista só, os vencidos em cima (as rotinas atrasadas, as tarefas atrasadas e a manutenção vencida), depois o resto; cada parte na ordem
      // de sempre (as rotinas pelo período, depois as tarefas, depois a manutenção)
      const rows = [
        ...openChores.map((r) => ({ key: `r|${r.key}`, late: routineLateRank(r, now), row: () => html`<div class="chore" data-resultado>
            ${this._renderChk(r)}
            <button class="chore-tx" data-abre @click=${() => this._openIndexItem(r)}><b>${r.summary}</b><small class=${routineLate(r, now) ? "late" : ""}>${pick ? html`<span class="pts-inline">+${partLeft(r)}</span> · ` : nothing}${routineSub(r, now)}</small></button>
            ${pick ? this._renderQuickWho(r.summary, partLeft(r), (p) => this._markDone(r, "rotina", p)) : html`<span class="pts">+${partLeft(r)}</span>`}
          </div>` })),
        ...openTasks.map((t) => ({ key: `t|${t.key}`, late: !t.undated && t.overdue ? 2 : 0, row: () => html`<div class="chore" data-resultado>
            <button class="chk sq" @click=${() => this._todoDone(t, true)} aria-label="Concluir ${t.summary}"></button>
            <button class="chore-tx" data-abre @click=${() => this._openTask(t.key)}><b>${t.summary}</b><small class=${!t.undated && t.overdue ? "late" : ""}>${pick ? html`<span class="pts-inline">+${t.points}</span> · ` : nothing}${t.undated ? "sem prazo" : t.overdue ? "atrasada" : "hoje"} · ${t.listName} · ResolvIA</small></button>
            ${pick ? this._renderQuickWho(t.summary, t.points, (p) => this._todoDone(t, true, p)) : html`<span class="pts">+${t.points}</span>`}
          </div>` })),
        ...maint.map((m) => ({ key: `m|${m.key}`, late: m.days < 0 ? 2 : 0, row: () => html`<div class="chore maint-score" data-resultado>
            <span class="chk wrench ${m.state}">${icon("wrench")}</span>
            <button class="chore-tx" data-abre @click=${() => this._openIndexItem(m)}><b>${m.summary}</b><small>${pick ? html`<span class="pts-inline">+${m.points}</span> · ` : nothing}${m.days < 0 ? `venceu há ${plural(-m.days, "dia", "dias")}` : m.days === 0 ? "é hoje" : `em ${plural(m.days, "dia", "dias")}`} · manutenção</small></button>
            ${pick ? this._renderQuickWho(m.summary, m.points, (p) => this._maintDone(m, p)) : html`<button class="pts btn-pts" @click=${() => this._maintDone(m)}>${icon("check")}<span>+${m.points}</span></button>`}
          </div>` })),
      ];
      // Os de um dia antes (o que ficou de ontem também) em cima, depois os de hoje com o período passado, depois o resto
      const inOrder = [2, 1, 0].flatMap((n) => rows.filter((l) => l.late === n));
      return html`<div class="panel chores score-today" data-results>
        ${this._panelHead("star", "ok", "Para pontuar hoje", "", { anel: [done, total, inOrder.some((l) => l.late)] })}
        ${openChores.length ? this._renderPartPick() : nothing}
        ${repeat(inOrder, (l) => l.key, (l) => l.row())}
        ${total && !openChores.length && !openTasks.length && !maint.length ? html`<p class="empty-line all-done">${icon("circle-check")}Tudo pontuado hoje.</p>` : nothing}
        ${this._renderScoreDone(chores.filter((r) => r.done), tasks.filter((t) => t.done), now)}
        ${away
          ? html`<p class="empty-line away-line">${icon("plane")}<span><b>De férias até ${dayLabel(fromYmd(away.to), now, { long: false, cap: false })}</b>: rotinas, tarefas e manutenção pausadas.</span></p>`
          : html`${!chores.length && !maint.length && !tasks.length
              ? html`<p class="empty-line">Nenhuma tarefa com pontos hoje. Dê pontos às tarefas em <b>Adicionar › Rotina</b> ou <b>Manutenção</b>${this._resolviaOn() ? ", ou a uma tarefa no ResolvIA" : ""}.</p>`
              : nothing}`}
        ${away
          ? nothing
          : html`<div class="score-actions">
              <button class="btn outline sm" @click=${() => this._openSheet("extra", { who: this._participant(this._me()) || "", points: 10, title: "" })}>${icon("award")}Pontos avulsos</button>
            </div>`}
      </div>`;
    }
  };
