// O histórico das disputas e o extrato dos pontos. Mixed into <cronologia-app>.
import { html, nothing, repeat } from "../../../vendor/lit-all.min.js";
import { foldText } from "../../../../rootfs/app/services/kinds.js";
import { periodLabel } from "../../../../rootfs/app/services/score.js";
import { colorVars, plural, cap, ymd, hm, dayDiff, dateShort, WEEKDAYS } from "../../helpers/util.js";
import { icon } from "../../helpers/icon.js";
import { initial, THIS, IN } from "./terms.js";

export const ScoreHistory = (Base) =>
  class extends Base {
    _renderHistory(s) {
      const h = s.history || [];
      if (!h.length) return nothing;
      const list = this._allHistory || this._searching("recompensas") ? h : h.slice(0, 10); // O Procurar olha todos
      const wins = {};
      for (const x of h) if (x.winner) wins[x.winner] = (wins[x.winner] || 0) + 1;
      return html`<div class="panel history" data-results>
        ${this._panelHead("archive", "muted", "Histórico", Object.entries(wins).map(([n, c]) => `${n} ${c}`).join(" · "))}
        ${repeat(
          list,
          (x) => x.key,
          (x) => html`<div class="hist-row" data-resultado>
            <button class="hist-open" aria-label="Extrato de ${periodLabel(x.start, x.end)}" @click=${() => this._openPeriodLog(x)}>
              <span class="hist-ic ${x.winner ? "" : "tie"}" style=${x.winner ? colorVars(this._pColor(x.winner), this._dark) : ""}>${x.winner ? initial(x.winner) : "="}</span>
              <span class="hist-tx"><b>${x.winner ? `${x.winner} venceu` : "Empate"} · ${Object.values(x.totals || {}).join("\u00a0×\u00a0")}</b><small>${periodLabel(x.start, x.end)}${x.reward ? ` · ${x.reward}` : ""}</small></span>
              ${icon("chevron-right")}
            </button>
            ${/* Toda vitória tem o prêmio para marcar, também sem o prêmio escrito; o empate, o aperto de mãos (ninguém leva) */ ""}
            ${x.winner
              ? html`<button class="hist-gift ${x.delivered ? "on" : ""}" aria-pressed=${x.delivered ? "true" : "false"} aria-label="${x.delivered ? "Prêmio entregue" : "Marcar prêmio como entregue"}" @click=${() => this._setDelivered(x.key, !x.delivered)}>${icon(x.delivered ? "check" : "gift")}</button>`
              : html`<span class="hist-gift tie" role="img" aria-label="Empate: ninguém leva">${icon("handshake")}</span>`}
          </div>`,
        )}
        ${list.length < h.length ? html`<button type="button" class="btn outline" @click=${() => ((this._allHistory = true), this.requestUpdate())}>${icon("chevron-down")}Ver mais</button>` : nothing}
      </div>`;
    }

    // ------------------------------------------------------------ Extrato

    /** Every change to the points, newest first: who won, lost, took, gave back. */
    /**
     * Extrato of this period (semana, quinzena or mês, as in Mais › Placar): every change to the points, the whole list at once: the older lines come from the server by themselves, page after page,
     * until the end.
     */
    _renderBankStatement(s) {
      // a new period starts a new Extrato: what was loaded belongs to the old one
      if (this._extFor !== s.current.key) {
        this._extFor = s.current.key;
        this._extMore = [];
        this._extEnd = false;
      }
      const first = s.log || [];
      const low = first.length ? Math.min(...first.map((l) => l.id)) : Infinity;
      const list = [...first, ...(this._extMore || []).filter((l) => l.id < low)];
      const total = Math.max(s.log_count || 0, list.length);
      // Depois de uma falha, só com o placar novo do servidor: ele chega de novo quando a conexão volta
      if (first.length && !this._extEnd && !this._extBusy && this._extFailed !== first && list.length < total) {
        const before = Math.min(...list.map((l) => l.id));
        Promise.resolve().then(() => this._loadStatement(before, s.current, first));
      }
      // O Abrir tudo e o Fechar tudo dos dias no título do cartão, à direita; o Procurar é o do alto da aba (o _searchRewards também olha estas
      // linhas)
      const fold = html`<button type="button" class="fold-all-button" data-cabecas=".statement-date > .statement-day" data-escopo="^.panel" data-min="1" hidden></button>`;
      return html`<div class="panel statement">
        ${this._panelHead("file-text", "accent", `Extrato ${THIS[s.period]}`, list.length ? plural(total, "mudança", "mudanças") : "", { extra: list.length ? fold : nothing })}
        ${list.length ? this._extRows(list, s, new Map((s.entries || []).map((e) => [e.key, e])), { busca: "recompensas" }) : html`<p class="empty-line">Nada mexeu nos pontos ${IN[s.period]}.</p>`}
        ${this._extBusy ? html`<p class="empty-line">Carregando…</p>` : nothing}
      </div>`;
    }

    /**
     * The lines with a header per day. `live` (this period only): the entries still on the placar; the × goes on the newest line of each. Cada dia é
     * um bloco (.statement-date) que fecha e abre no título (.statement-day, com quantas linhas e a seta; os fechados no _extFechados, pela data). `busca`: a
     * chave do Procurar em volta; com algo escrito, os dias ficam abertos, para o achado aparecer. `filtra`: só as linhas que casam (a janela do
     * Extrato de um período; na aba, o _searchRewards esconde depois do desenho). O calendário antes do nome do dia.
     */
    _extRows(list, s, live = null, { busca: search = "", filtra: applyFilter = false } = {}) {
      const now = new Date(this._now);
      const dayOf = (iso) => {
        const d = new Date(iso);
        const diff = dayDiff(d, now);
        return diff === 0 ? "Hoje" : diff === -1 ? "Ontem" : `${cap(WEEKDAYS[d.getDay()])}, ${dateShort(d, now)}`;
      };
      const closed = this._extFechados || (this._extFechados = new Set());
      const query = !!search && this._searching(search);
      const seen = new Set();
      const days = [];
      for (const l of list) {
        const k = ymd(new Date(l.at));
        let g = days[days.length - 1];
        if (!g || g.k !== k) days.push((g = { k, label: dayOf(l.at), rows: [] }));
        const entry = live && l.key && !seen.has(l.key) && ["ganhou", "perdeu", "trocou", "voltou", "ajuste"].includes(l.type) ? live.get(l.key) : null;
        if (l.key) seen.add(l.key);
        if (applyFilter && !this._matches(search, ...this._extSearch(l))) continue;
        g.rows.push(this._renderExtLine(l, s, entry, !!live));
      }
      return days
        .filter((g) => g.rows.length)
        .map((g) => {
          const shut = closed.has(g.k) && !query;
          return html`<div class="statement-date ${shut ? "shut" : ""}" data-dia=${g.k}>
            <button type="button" class="statement-day" tabindex="-1" aria-expanded=${shut ? "false" : "true"} @click=${() => this._extFold(g.k)}>${icon("calendar-days", "statement-ic")}<span>${g.label}</span><small class="statement-n">${g.rows.length}</small>${icon(shut ? "chevron-right" : "chevron-down", "statement-arrow")}</button>
            ${shut ? nothing : g.rows}
          </div>`;
        });
    }

    /** Um dia do Extrato fecha ou abre. */
    _extFold(k) {
      const f = this._extFechados || (this._extFechados = new Set());
      if (f.has(k)) f.delete(k);
      else f.add(k);
      this.requestUpdate();
    }

    /** O que o Procurar da janela do Extrato olha numa linha (as pessoas, o título e a frase dela). */
    _extSearch(l) {
      const base = [l.who, l.by, l.from, l.title, l.winner, l.reward].filter(Boolean);
      return l.type === "fechou" ? base : [...base, ...this._extText(l)];
    }

    /** `log`: a primeira página, a do placar de agora. */
    async _loadStatement(before, period, log) {
      this._extBusy = true;
      this.requestUpdate();
      try {
        const got = (await this.api.scoreLog(before, 40, period.start, period.end)) || [];
        const seen = new Set((this._extMore || []).map((l) => l.id));
        this._extMore = [...(this._extMore || []), ...got.filter((l) => !seen.has(l.id))];
        if (got.length < 40 || !got.some((l) => l.id < before)) this._extEnd = true;
      } catch (err) {
        this._extFailed = log;
        this._showToast(err.message);
      }
      this._extBusy = false;
      this.requestUpdate();
    }

    /** Histórico › a period: its result and its Extrato (no ×: it is closed). */
    async _openPeriodLog(x) {
      this._searchClear("plog"); // Cada abertura começa sem busca
      await this._openSheet("periodlog", { period: x, lines: null, end: false, busy: true });
      this._morePeriodLog();
    }

    async _morePeriodLog() {
      const f = this._form;
      if (!f || !f.period) return;
      const x = f.period;
      this._setForm({ busy: true });
      try {
        const before = f.lines && f.lines.length ? Math.min(...f.lines.map((l) => l.id)) : 0;
        const got = (await this.api.scoreLog(before, 60, x.start, x.end)) || [];
        if (!this._form || this._form.period !== x) return;
        const end = got.length < 60;
        this._setForm({ lines: [...(this._form.lines || []), ...got], end, busy: false });
        if (!end && got.length) this._morePeriodLog(); // The whole list at once, page after page
      } catch (err) {
        if (this._form && this._form.period === x) this._setForm({ busy: false, lines: this._form.lines || [], end: true });
        this._showToast(err.message);
      }
    }

    _renderPeriodLogSheet() {
      const f = this._form;
      const s = this._score() || {};
      const x = f.period;
      const totals = Object.entries(x.totals || {});
      return html`${this._sheetHead(`Extrato · ${periodLabel(x.start, x.end)}`)}
        <div class="plog-result">
          <span class="hist-ic ${x.winner ? "" : "tie"}" style=${x.winner ? colorVars(this._pColor(x.winner), this._dark) : ""}>${x.winner ? initial(x.winner) : "="}</span>
          <span class="hist-tx"><b>${x.winner ? `${x.winner} venceu` : "Empate"}</b><small>${totals.map(([n, p]) => `${n} ${p}`).join(" × ")}${x.reward ? ` · ${x.reward}` : ""}</small></span>
        </div>
        ${f.lines && f.lines.length
          ? this._searchField(
              "plog",
              "Procurar no extrato",
              !f.lines.some((l) => this._matches("plog", ...this._extSearch(l))),
              html`<button type="button" class="fold-all-button" data-cabecas=".statement-date > .statement-day" data-escopo="^.sheet" data-min="1" hidden></button>`,
            )
          : nothing}
        <div class="statement plog">
          ${f.lines == null
            ? html`<p class="empty-line">Carregando…</p>`
            : f.lines.length
              ? this._extRows(f.lines, s, null, { busca: "plog", filtra: true })
              : html`<p class="empty-line">Nada registrado nesse período.</p>`}
          ${f.lines && f.lines.length && !f.end ? html`<p class="empty-line">Carregando…</p>` : nothing}
        </div>`;
    }

    /** One line: "Davi tirou 10 pontos de Aurora", "Aurora ganhou 10 pontos, marcado por Davi". */
    _extText(l) {
      const same = (a, b) => foldText(a || "").split(" ")[0] === foldText(b || "").split(" ")[0];
      const who = l.who || "";
      const by = l.by && !same(l.by, who) ? l.by : "";
      const self = !!l.by && !by;
      const n = Math.abs(l.points || 0);
      const pts = plural(n, "ponto", "pontos");
      // the CorrerIA's tools say who asked through them (pelo Claude, pelo WhatsApp)
      const via = l.via === "ResolvIA" ? " no ResolvIA" : l.via === "Automação" ? " por automação" : ["Claude", "Gemini", "ChatGPT", "WhatsApp", "CorrerIA"].includes(l.via) ? ` pelo ${l.via}` : "";
      const t = l.title || "";
      const kindTag = l.kind === "extra" ? "Avulso: " : l.kind === "demerito" ? "Demérito: " : l.kind === "manutencao" ? "Manutenção: " : l.kind === "tarefa" ? "Tarefa do ResolvIA: " : "";
      switch (l.type) {
        case "ganhou":
          return [`${who} ganhou ${pts}${by ? `, marcado por ${by}` : ""}${via}`, `${kindTag}${t}`];
        case "perdeu":
          return [by ? `${by} tirou ${pts} de ${who}${via}` : `${who} perdeu ${pts}${via}`, `${kindTag}${t}`];
        case "tirou":
          if (l.points > 0) return [by ? `${by} devolveu ${pts} para ${who}` : `${who} recebeu ${pts} de volta`, `Tirado do placar: ${t}`];
          return [by ? `${by} tirou ${pts} de ${who}` : self ? `${who} tirou os próprios ${pts}` : `${who} perdeu ${pts}`, `Tirado do placar: ${t}`];
        case "desmarcou":
          return [`${who} ${l.points > 0 ? "recebeu de volta" : "perdeu"} ${pts}${by ? `, desmarcado por ${by}` : self ? " ao desmarcar" : via ? `, reaberto${via}` : ""}`, `Desmarcado: ${t}`];
        case "trocou":
          return [`${pts} passaram de ${l.from || "?"} para ${who}${by ? `, por ${by}` : ""}${via}`, t];
        case "voltou":
          return [l.points < 0 ? `${who} perdeu ${pts} de novo${by ? `, ${by} desfez` : ""}` : by ? `${by} desfez: ${pts} voltaram para ${who}` : `${pts} voltaram para ${who}`, `Desfeito: ${t}`];
        case "ajuste":
          return [`${who} ${l.points > 0 ? "ganhou mais" : "perdeu"} ${pts}${by ? `, por ${by}` : ""}`, `Pontos mudaram: ${t}`];
        default:
          return [`${who} ${l.points < 0 ? "perdeu" : "ganhou"} ${pts}`, t];
      }
    }

    _renderExtLine(l, s, entry, current = true) {
      const time = hm(new Date(l.at));
      if (l.type === "fechou") {
        const totals = Object.values(l.totals || {}).join(" × ");
        return html`<div class="statement-row closed">
          <span class="hist-ic" style=${l.winner ? colorVars(this._pColor(l.winner), this._dark) : ""}>${icon("trophy")}</span>
          <span class="feed-tx"><b>${l.winner ? `${l.winner} venceu` : "Empate"}${totals ? ` · ${totals}` : ""}</b><small>Fechou: ${l.period ? periodLabel(l.period.start, l.period.end) : ""}${l.reward && l.winner ? ` · ${l.reward}` : ""} · ${time}</small></span>
        </div>`;
      }
      const [main, sub] = this._extText(l);
      const n = Math.abs(l.points || 0);
      return html`<div class="statement-row" style=${colorVars(this._pColor(l.who), this._dark)}>
        <span class="avatar sm2">${initial(l.who)}</span>
        <span class="feed-tx"><b>${main}</b><small>${sub ? `${sub} · ` : ""}${time}</small></span>
        ${l.type === "trocou"
          ? html`<span class="pts swap" title="Passaram de ${l.from} para ${l.who}">${icon("repeat")}${n}</span>`
          : html`<span class="pts ${l.points < 0 ? "neg" : "got"}">${l.points > 0 ? "+" : l.points < 0 ? "−" : ""}${n}</span>`}
        ${entry
          ? html`<button class="icon-btn mini" aria-label="Tirar do placar: ${entry.title}" title="Tirar do placar" @click=${() => this._removePoints(entry)}>${icon("x")}</button>`
          : current
            ? html`<span class="statement-x-gap"></span>`
            : nothing}
      </div>`;
    }
  };
