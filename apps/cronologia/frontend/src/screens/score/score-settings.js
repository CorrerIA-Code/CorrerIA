// Mais › Recompensas e as opções do placar: quem disputa, o que vale e o lembrete. Mixed into <cronologia-app>.
import { html, nothing, repeat } from "../../../vendor/lit-all.min.js";
import { foldText, everyLabel, PERIODS as PERIODS_DAY, periodOfHour } from "../../../../rootfs/app/services/kinds.js";
import { PERIODS, SCORE_MAX } from "../../../../rootfs/app/services/score.js";
import { saysWho } from "../../../../rootfs/app/services/take-turns.js";
import { colorVars, ymd, withAnd, failedMsg } from "../../helpers/util.js";
import { icon } from "../../helpers/icon.js";
import { KIND_UI } from "../routines/labels.js";
import { pathOf } from "../../core/routes.js";
import { personColor } from "../family/calendar-owners.js";
import { timeField } from "../../components/when-picker.js";
import { whenSearch } from "../now/panel-rules.js";
import { otherRightThen, otherCloses } from "../now/other-number.js";
import { initial } from "./terms.js";

// o Outro do O placar fecha abre com o de agora
const EACH_OF = { semana: { n: 7, unit: "dias" }, quinzena: { n: 2, unit: "semanas" }, mes: { n: 1, unit: "meses" } };

export const ScoreSettings = (Base) =>
  class extends Base {
    _scorePrefs(changes) {
      const s = this._score() || {};
      const cur = { enabled: !!s.enabled, participants: s.participants || [], period: s.period || "semana", ...(s.every ? { every: s.every } : {}), anchor: s.anchor || ymd(new Date()), notify: s.notify !== false, manual: !!s.manual, remind: s.remind || null, remind_to: Array.isArray(s.remind_to) ? s.remind_to : null, ...(s.mesada ? { mesada: s.mesada } : {}) };
      return this._saveAppPrefs({ score: { ...cur, ...changes } });
    }

    /**
     * Mais › Configurações › Recompensas: Usar recompensas at the top, like the other options. Off, nothing else
     * (no deméritos either). On: who plays, when the period closes, the result on the phones, the deméritos.
     */
    _renderScoreSettings() {
      const s = this._score();
      const on = !!(s && s.enabled && s.participants.length);
      // turned on here: who played before, else the people of Home Assistant (pets do not play)
      const start = s && s.participants && s.participants.length ? s.participants : (this._ix().people || []).filter((p) => p.person && !p.pet).map((p) => p.name);
      const sw = html`<div class="row switch-row">
        <div class="grow"><div class="label">Usar recompensas</div><div class="hint">${on || start.length ? "Placar da casa, prêmio e deméritos." : window.appsDoSite.casa().ha ? "Nenhuma pessoa da casa no Home Assistant." : "Nenhuma pessoa cadastrada no site."}</div></div>
        <label class="switch"><input type="checkbox" switch role="switch" .checked=${on} ?disabled=${!on && !start.length} @change=${(e) => this._scorePrefs(e.target.checked ? { enabled: true, participants: start, anchor: ymd(new Date()) } : { enabled: false })} aria-label="Usar recompensas" /><span class="track"></span></label>
      </div>`;
      // Mais › Recompensas (its own screen since 1.64.0: the title is already Recompensas)
      // With a heading (Placar), the card closes and opens in a tap like the others
      if (!on) return html`<div class="panel score-set" id="placar">${this._secHead("trophy", "Placar")}${sw}</div>`;
      return this._renderScoreSettingsPanel(s, sw);
    }

    /**
     * Mais › Recompensas com os Deméritos (criar, mudar, apagar) e o que vale pontos (as rotinas, manutenções e remédios com pontos; o toque abre a
     * ficha). O Placar foi para Configurações › Opções; desligado, a tela diz onde ligar.
     */
    _renderMoreRewards(side = nothing) {
      const s = this._score();
      if (!(s && s.enabled && s.participants.length))
        return html`<div class="panel score-off" id="recompensas-off">
          ${this._secHead("trophy", "Placar desligado", "Ligue o Usar recompensas em Configurações › Opções.")}
          <div class="ai-actions"><button class="btn outline" @click=${() => this._go(pathOf({ name: "more", tab: "opcoes", config: true }))}>${icon("settings-2")}Abrir as Opções</button></div>
        </div>`;
      // Um Procurar só, no alto, como nos Calendários (o Abrir tudo na mesma linha, `lado`), que procura nos Deméritos e no Valem pontos
      const didFind = this._demerits().some((d) => this._matches("rec", d.title)) || this._validList().some((c) => this._matches("rec", c.summary, saysWho(c)));
      return html`${this._searchField("rec", "Procurar nos deméritos e no que vale pontos", !didFind, side)}
        ${this._renderDemeritsSettings()} ${this._renderWorthPoints()}`;
    }

    /** O que vale pontos, do catálogo (Mais › Rotinas), do que vale mais para o que vale menos. */
    _validList() {
      const all = (this._ix().catalog || []).filter((c) => c.points > 0);
      const seen = new Set();
      const list = all
        .filter((c) => {
          // um remédio com vários horários é uma linha só
          const id = `${c.kind}|${c.cal}|${c.summary}|${c.who || ""}`;
          if (seen.has(id)) return false;
          seen.add(id);
          return true;
        })
        .sort((a, b) => b.points - a.points || String(a.summary).localeCompare(String(b.summary), "pt-BR"));
      return list;
    }

    _renderWorthPoints() {
      const list = this._validList();
      // O quando de cada uma depois do tipo e de quem («Rotina · Beto · amanhã às 07:00», «venceu há 2 dias»), o whenSearch da busca da Tela cheia,
      // pelo next e o time do catálogo (a atrasada, sem a próxima, pelo late)
      const now = new Date(this._now);
      const when = (c) => (c.next ? ` · ${whenSearch({ when: c.next, time: c.time || "", late: !!c.late }, now)}` : "");
      const sights = list.filter((c) => this._matches("rec", c.summary, saysWho(c)));
      if (this._searching("rec") && !sights.length) return nothing;
      return html`<div class="panel worth-points" id="valem-pontos" data-results>
        ${this._secHead("star", "Valem pontos", list.length ? null : "Nenhuma rotina vale pontos. Escolha os pontos na ficha de cada rotina.")}
        ${repeat(
          sights,
          (c) => c.key,
          (c) => html`<button class="row cat-row vp-row" data-resultado style=${colorVars(this._colorOfEvent(c), this._dark)} @click=${() => this._openIndexItem(c)}>
            <span class="tile" aria-hidden="true">${icon(KIND_UI[c.kind] ? KIND_UI[c.kind].icon : "repeat")}</span>
            <span class="grow"><div class="label">${c.summary}</div><div class="hint">${KIND_UI[c.kind] ? KIND_UI[c.kind].label : ""}${c.who ? ` · ${saysWho(c)}` : ""}<span class="vp-when">${when(c)}</span></div></span>
            <span class="pts">+${c.points}</span>
            ${icon("chevron-right")}
          </button>`,
        )}
      </div>`;
    }

    _renderScoreSettingsPanel(s, sw) {
      // pets do not play
      const people = (this._ix().people || []).filter((p) => !p.pet).map((p) => p.name);
      const names = [...new Set([...s.participants, ...people])];
      // Conta do começo do período de agora: os pontos e o prêmio dele ficam
      const other = otherRightThen(this, "placar", {
        seg: true,
        pronta: s.period !== "outro",
        atual: s.every || EACH_OF[s.period] || EACH_OF.semana,
        max: SCORE_MAX,
        antes: "A cada",
        rotulo: "De quanto em quanto tempo o placar fecha",
        dito: (e) => `A cada ${everyLabel(e)}`,
        base: (s.current && s.current.start) || ymd(new Date()),
        grava: (every, anchor) => this._scorePrefs({ period: "outro", every, anchor }),
      });
      const ready = (period) => {
        otherCloses(this, "placar");
        if (s.period !== period) this._scorePrefs({ period, anchor: ymd(new Date()) });
      };
      return html`<div class="panel score-set" id="placar">
        ${this._secHead("trophy", "Placar")}
        ${sw}
        <div class="sub-op"><div class="sub-box">
        <div class="field"><span class="flabel">Quem participa</span>
          <div class="chip-row">${names.map((n) => {
            const on = s.participants.includes(n);
            return html`<button class="pick person list ${on ? "on" : ""}" style=${personColor(this, n)} aria-pressed=${on ? "true" : "false"} @click=${() => this._scorePrefs({ participants: on ? s.participants.filter((x) => x !== n) : [...s.participants, n] })}><span class="avatar sm">${initial(n)}</span><span>${n}</span></button>`;
          })}</div>
        </div>
        <div class="field"><span class="flabel">O placar fecha</span>
          <div class="seg four-cols" role="radiogroup" aria-label="O placar fecha">${Object.entries(PERIODS).filter(([k]) => k !== "outro").map(([k, p]) => { const on = !other.on && s.period === k; return html`<button type="button" class=${on ? "on" : ""} role="radio" aria-checked=${on ? "true" : "false"} @click=${() => ready(k)}>${icon({ semana: "calendar-days", quinzena: "calendar-range", mes: "calendar" }[k])}<span>${p.label}</span></button>`; })}${other.botao}</div>
          ${other.linha}
        </div>
        <div class="row switch-row">
          <div class="grow"><div class="label">Marcar pontos em Recompensas</div><div class="hint">Mostra o cartão <b>Para pontuar hoje</b>.</div></div>
          <label class="switch"><input type="checkbox" switch role="switch" .checked=${!!s.manual} @change=${(e) => this._scorePrefs({ manual: e.target.checked })} aria-label="Marcar pontos em Recompensas" /><span class="track"></span></label>
        </div>
        <div class="row switch-row">
          <div class="grow"><div class="label">Marcar por outras pessoas</div><div class="hint" style="white-space:normal">As iniciais de cada pessoa ao lado das tarefas.</div></div>
          <label class="switch"><input type="checkbox" switch role="switch" .checked=${this._app("who_pick", false) === true} @change=${(e) => this._saveAppPrefs({ who_pick: e.target.checked ? true : null })} aria-label="Marcar por outras pessoas" /><span class="track"></span></label>
        </div>
        <div class="row switch-row">
          <div class="grow"><div class="label">Resultado no celular</div><div class="hint">Quem venceu, quando o período fecha.</div></div>
          <label class="switch"><input type="checkbox" switch role="switch" .checked=${s.notify !== false} @change=${(e) => this._scorePrefs({ notify: e.target.checked })} aria-label="Resultado no celular" /><span class="track"></span></label>
        </div>
        <div class="row switch-row">
          <div class="grow"><div class="label">Na tela cheia do Agora</div><div class="hint">Os pontos e quem está ganhando.</div></div>
          <label class="switch"><input type="checkbox" switch role="switch" .checked=${this._scoreboardFullOn()} @change=${(e) => this._saveAppPrefs({ placar_cheia: e.target.checked ? null : false })} aria-label="Placar na tela cheia do Agora" /><span class="track"></span></label>
        </div>
        <div class="row switch-row">
          <div class="grow"><div class="label">Lembrete diário</div><div class="hint">Os pontos e quem está ganhando, no celular.</div></div>
          <label class="switch"><input type="checkbox" switch role="switch" .checked=${!!s.remind} @change=${(e) => this._scorePrefs({ remind: e.target.checked ? "20:00" : null })} aria-label="Lembrete diário" /><span class="track"></span></label>
        </div>
        ${s.remind ? html`<div class="sub-op"><div class="sub-box">${this._renderScoreRemind(s)}</div></div>` : nothing}
        ${this._renderAllowanceOption(s)}
        </div></div>
      </div>`;
    }

    /**
     * Lembrete diário, in the look of the alerts of every app of the family: when (Manhã, Tarde, Noite or the
     * exact time), Quem recebe (a button for each player, the same size, side by side) and, at the bottom,
     * Testar no meu celular.
     */
    _renderScoreRemind(s) {
      const SLOTS = Object.fromEntries(PERIODS_DAY.map((p) => [p.id, p.at]));
      const cur = periodOfHour(Number(s.remind.slice(0, 2)));
      // the phones are the ones tied to each person in Home Assistant (a child without one: the person chosen in Avisos)
      const people = this._ix().people || [];
      const reach = (n) => !!(people.find((p) => foldText(p.name) === foldText(n)) || {}).reach;
      const to = Array.isArray(s.remind_to) ? s.participants.filter((n) => s.remind_to.includes(n)) : s.participants;
      const without = to.filter((n) => !reach(n));
      const mine = reach(this._me ? this._me() : "");
      const toggle = (n) => {
        const next = to.includes(n) ? to.filter((x) => x !== n) : s.participants.filter((x) => x === n || to.includes(x));
        this._scorePrefs({ remind_to: next.length === s.participants.length ? null : next });
      };
      return html`<div class="field remind-field">
        <span class="flabel">Quando</span>
        <div class="seg remind-seg">${PERIODS_DAY.map((p) => html`<button class=${cur === p.id ? "on" : ""} @click=${() => this._scorePrefs({ remind: SLOTS[p.id] })}>${icon(p.icon)}${p.label}</button>`)}</div>
        <div class="remind-row">
          ${timeField(s.remind, (v) => this._scorePrefs({ remind: v }), { label: "Horário do lembrete", cls: "remind-time" })}
        </div>
        <span class="flabel who-l">Quem recebe</span>
        <div class="chip-row who" role="group" aria-label="Quem recebe o lembrete">${s.participants.map((n) => {
          const on = to.includes(n);
          return html`<button class="pick who-p list ${on ? "on" : ""} ${reach(n) ? "" : "sem"}" style=${personColor(this, n)} aria-pressed=${on ? "true" : "false"} @click=${() => toggle(n)}>${icon("user-round", "dot-ic")}<b>${n}</b>${reach(n) ? nothing : html`<small>sem celular</small>`}</button>`;
        })}</div>
        ${to.length && without.length
            ? html`<span class="field-hint">${icon("info")}<span>Sem celular para ${withAnd(without)}: ${window.appsDoSite.casa().comoLigar}</span></span>`
            : nothing}
        <button class="btn outline remind-test" ?disabled=${!mine} @click=${() => this._testScoreReminder()}>${icon("send")}Testar no meu celular</button>
        ${/* o porquê na tela, embaixo do botão (a skill textos, regra 6) */ ""}${mine ? nothing : html`<p class="field-hint test-why">${icon("info")}<span>${window.appsDoSite.casa().semCelular}</span></p>`}
      </div>`;
    }

    async _testScoreReminder() {
      try {
        await this.api.testScoreReminder();
        this._showToast("Lembrete enviado para o seu celular. Toque no lembrete para abrir Recompensas.");
      } catch (err) {
        this._showToast(failedMsg("Não consegui enviar o lembrete", err));
      }
    }
  };
