// Configurações: os avisos no celular e os cartões dos outros apps (CorrerIA, OdisseIA e GerencIA). Mixed into <cronologia-app>.
import { html, nothing } from "../../../vendor/lit-all.min.js";
import { foldText } from "../../../../rootfs/app/services/kinds.js";
import { otherRightThen, otherCloses } from "../now/other-number.js";
import { plural, hm, dayDiff, dateShort } from "../../helpers/util.js";
import { icon } from "../../helpers/icon.js";
import { personColor } from "../family/calendar-owners.js";
import { initial, LATE_READY, LATE_MAX, inHours } from "../routines/labels.js";
import { snoozeOf, snoozeSaid } from "../../../../rootfs/app/services/house-hours.js";

const SNOOZE_READY = [[5, "5 min"], [15, "15 min"], [30, "30 min"], [60, "1 hora"]];

export const IntegrationsPanels = (Base) =>
  class extends Base {
    // ------------------------------------------------------------ Mais

    /**
     * Mais › Avisos. The app looks at the person, never at a device: each person gets the alerts on the phones
     * tied to them in Home Assistant. One without a phone (a pet, a child) gets them on the phone of the person
     * chosen for it, or of Quem cuida. Quem cuida is people too.
     */
    _renderAlertsPanel(part = "pessoas") {
      const ix = this._ix();
      const a = this._app("alerts", null) || {};
      const on = a.meds !== false;
      const late = a.late == null ? 30 : a.late;
      const care = a.caregivers || [];
      const people = ix.people || [];
      // who can get alerts: the people with a phone tied to them in Home Assistant
      const phoned = people.filter((p) => p.phone);
      const snooze = snoozeOf(a.snooze);
      const setAlerts = (ch) => this._saveAppPrefs({ alerts: { meds: on, late, caregivers: care, snooze, ...ch } });
      const redo = otherRightThen(this, "late", {
        pronta: LATE_READY.some(([n]) => n === late),
        atual: late ? inHours(late) : null,
        inicio: { n: 45, unit: "minutos" },
        max: LATE_MAX,
        antes: "Depois de",
        rotulo: "Tempo até avisar de novo",
        grava: (e) => setAlerts({ late: e.unit === "horas" ? 60 * e.n : e.n }),
      });
      const wait = otherRightThen(this, "snooze", {
        pronta: SNOOZE_READY.some(([n]) => n === snooze),
        atual: inHours(snooze),
        max: LATE_MAX,
        rotulo: "Adiar por quanto tempo",
        grava: (e) => setAlerts({ snooze: e.unit === "horas" ? 60 * e.n : e.n }),
      });
      // at the bottom, the whole width, like the alerts of every app of the family
      const me = this._me ? this._me() : "";
      const mine = people.find((p) => me && foldText(p.name) === foldText(me));
      const testMine = html`<button class="btn outline notice-test" ?disabled=${!(mine && mine.phone)} @click=${() => this._testAlert(mine.name, true)}>${icon("send")}Testar no meu celular</button>${
        // o porquê na tela, embaixo do botão: no celular o title não aparece (a skill textos, regra 6)
        mine && mine.phone ? nothing : html`<p class="field-hint test-why">${icon("info")}<span>${mine || !window.appsDoSite.casa().ha ? window.appsDoSite.casa().semCelular : "Sua conta não está ligada a uma pessoa no Home Assistant."}</span></p>`
      }`;
      // O aviso de remédio no celular fica em Configurações › Opções (parte "aviso"); as pessoas e os pets, com os dias fora, em Mais › Pessoas e
      // férias (parte "pessoas")
      if (part === "aviso") return html`<div class="panel" id="avisos">
        ${this._secHead("bell-ring", "Avisos de remédio no celular", html`Na hora da dose, com <b>Tomei</b> e <b>Adiar ${snoozeSaid(snooze)}</b>.`)}
        <div class="row switch-row">
          <div class="grow"><div class="label">Avisar no celular</div><div class="hint">Dá para desligar em cada remédio.</div></div>
          <label class="switch"><input type="checkbox" switch role="switch" .checked=${on} @change=${(e) => setAlerts({ meds: e.target.checked })} aria-label="Avisar no celular" /><span class="track"></span></label>
        </div>
        ${on
          ? html`<div class="sub-op"><div class="sub-box"><div class="field">
                <span class="flabel">Avisar de novo se não tomar</span>
                <div class="chip-row" role="group" aria-label="Avisar de novo se não tomar">${LATE_READY.map(([n, l]) => { const on = !redo.on && late === n; return html`<button type="button" class="pick ${on ? "on" : ""}" aria-pressed=${on ? "true" : "false"} @click=${() => { otherCloses(this, "late"); setAlerts({ late: n }); }}>${icon(n ? "hourglass" : "x")}<span>${l}</span></button>`; })}${redo.botao}</div>
                ${redo.linha}
              </div>
              <div class="field">
                <span class="flabel">Adiar por</span>
                <div class="chip-row" role="group" aria-label="Adiar por">${SNOOZE_READY.map(([n, l]) => { const on = !wait.on && snooze === n; return html`<button type="button" class="pick ${on ? "on" : ""}" aria-pressed=${on ? "true" : "false"} @click=${() => { otherCloses(this, "snooze"); setAlerts({ snooze: n }); }}>${icon("hourglass")}<span>${l}</span></button>`; })}${wait.botao}</div>
                ${wait.linha}
              </div>
              ${phoned.length
                ? html`<div class="field">
                    <span class="flabel">Quem cuida</span>
                    <div class="chip-row care-pick">${phoned.map((p) => {
                      const sel = care.some((n) => foldText(n) === foldText(p.name));
                      return html`<button class="pick who-p list ${sel ? "on" : ""}" style=${personColor(this, p.name)} aria-pressed=${sel ? "true" : "false"} @click=${() => setAlerts({ caregivers: sel ? care.filter((n) => foldText(n) !== foldText(p.name)) : [...care, p.name] })}>${icon("user-round", "dot-ic")}<b>${p.name}</b></button>`;
                    })}</div>
                  </div>`
                : nothing}
              ${testMine}</div></div>`
          : nothing}
      </div>`;
      return html`<div class="panel" id="pessoas">
        ${this._secHead("users", "Pessoas e pets")}
        <div class="field people-field">
          ${people.length
            ? people.map(
                (p) => html`<button type="button" class="row person-row" title="Editar" @click=${() => this._openPersonEdit(p)}>
                  <span class="avatar pc" style=${personColor(this, p.name)} aria-hidden="true">${p.pet ? icon("paw-print") : initial(p.name)}</span>
                  <span class="grow"><div class="label">${p.name}</div><div class="hint">${this._personSummary(p)}</div></span>
                  ${icon("pencil")}
                </button>`,
              )
            : html`<p class="hint">As pessoas ${window.appsDoSite.casa().ha ? "do Home Assistant" : "cadastradas no site"} aparecem aqui.</p>`}
          ${people.length
            ? nothing
            : html`<button class="btn new-button" @click=${() => this._openPerson()}>${icon("plus")}Adicionar pessoa ou pet</button>`}
          ${on && !phoned.length
            ? html`<span class="field-hint">${icon("info")}<span>${window.appsDoSite.casa().ha ? "Ninguém tem celular ligado no Home Assistant. Ligue por lá, em Configurações › Pessoas." : window.appsDoSite.casa().ninguemTem}</span></span>`
            : nothing}
        </div>

      </div>`;
    }

    /**
     * Mais › Configurações › Integrações › CorrerIA: the WhatsApp, the Claude and the Gemini read and change the agenda
     * through the CorrerIA app (off by default; apart from Usar IA: the AI that thinks is theirs). On: the last use.
     */
    _renderCorreriaPanel() {
      const on = this._app("correria_on", false) === true;
      const u = on ? (this._ix().correria || {}).ultimo : null;
      let used = "";
      if (u && Number.isFinite(Date.parse(u.em))) {
        const d = new Date(u.em);
        const n = dayDiff(new Date(this._now || Date.now()), d);
        used = `${u.cliente} usou ${n === 0 ? "hoje" : n === 1 ? "ontem" : `em ${dateShort(d, new Date(this._now || Date.now()))}`} às ${hm(d)}.`;
      }
      return html`<div class="panel" id="correria">
        ${this._secHead("zap", "CorrerIA")}
        <div class="row switch-row integ-switch">
          <div class="grow"><div class="label">Usar com o CorrerIA</div><div class="hint" style="white-space:normal">Veja e mude a agenda pela Conversa do CorrerIA, pelo WhatsApp ou por outra IA.</div></div>
          <label class="switch"><input type="checkbox" switch role="switch" .checked=${on} @change=${(e) => this._saveAppPrefs({ correria_on: e.target.checked ? true : null })} aria-label="Usar com o CorrerIA" /><span class="track"></span></label>
        </div>
        ${on
          ? html`<div class="sub-op"><div class="sub-box"><div class="ai-state ${used ? "ok" : "off"}"><span class="dot"></span><div>${used ? html`<b>${used}</b>` : html`<b>Nenhum pedido</b><span>Faça um pedido na Conversa do CorrerIA.</span>`}</div></div></div></div>`
          : nothing}
      </div>`;
    }

    /** Integrações › OdisseIA: o que sai nos próximos 30 dias, na agenda. */
    _renderOdisseiaPanel() {
      const on = this._app("odisseia_on", false) === true;
      const o = this._ix().odisseia || {};
      return html`<div class="panel" id="odisseia">
        ${this._secHead("clapperboard", "OdisseIA")}
        <div class="row switch-row integ-switch">
          <div class="grow"><div class="label">O que sai na agenda</div><div class="hint" style="white-space:normal">Os episódios, os filmes e os jogos da lista que saem nos próximos 30 dias.</div></div>
          <label class="switch"><input type="checkbox" switch role="switch" .checked=${on} @change=${(e) => this._saveAppPrefs({ odisseia_on: e.target.checked ? true : null })} aria-label="Mostrar na agenda o que sai no OdisseIA" /><span class="track"></span></label>
        </div>
        ${on && o.ligado
          ? html`<div class="sub-op"><div class="sub-box"><div class="ai-state ${o.encontrado && !o.fechado ? "ok" : "off"}"><span class="dot"></span><div>
              <b>${o.fechado ? "O OdisseIA não está liberado para você" : o.encontrado ? `Conectado ao OdisseIA ${o.versao || ""}` : "OdisseIA não encontrado"}</b>
              <span>${o.fechado ? "O que sai só aparece para quem abre o OdisseIA." : o.encontrado ? ((o.saem || []).length ? `${plural(o.saem.length, "título", "títulos")} nos próximos 30 dias.` : "Nada sai nos próximos 30 dias.") : "Instale o OdisseIA, ou atualize para a versão 0.86.0."}</span>
            </div></div></div></div>`
          : nothing}
      </div>`;
    }

    _renderGerenciaPanel() {
      const on = this._app("gerencia_on", false) === true;
      const toggle = html`<div class="row switch-row integ-switch">
        <div class="grow"><div class="label">Usar a integração</div><div class="hint" style="white-space:normal">As contas a pagar do GerencIA na agenda.</div></div>
        <label class="switch"><input type="checkbox" switch role="switch" .checked=${on} @change=${(e) => this._saveAppPrefs({ gerencia_on: e.target.checked ? true : null })} aria-label="Usar a integração com o GerencIA" /><span class="track"></span></label>
      </div>`;
      if (!on) {
        return html`<div class="panel" id="gerencia">
          ${this._secHead("wallet", "Contas do GerencIA")}
          ${toggle}
        </div>`;
      }
      const g = this._ix().gerencia || {};
      const open = (g.contas || []).filter((c) => !c.pago).length;
      const tone = g.ligado ? (g.erro ? "warn" : "ok") : "off";
      return html`<div class="panel" id="gerencia">
        ${this._secHead("wallet", "Contas do GerencIA")}
        ${toggle}
        <div class="sub-op"><div class="sub-box">
        <div class="ai-state ${tone}"><span class="dot"></span><div>
          <b>${g.ligado ? (g.erro ? "Não consegui falar com o GerencIA" : `Conectado ao GerencIA ${g.versao || ""}`) : g.fechado ? "O GerencIA não está liberado para você" : "GerencIA não encontrado"}</b>
          <span>${g.ligado
            ? g.erro || `${plural(open, "conta a pagar", "contas a pagar")} entre os últimos 2 meses e os próximos 4. O Paguei daqui dá baixa lá.`
            : g.fechado
              ? "As contas de lá só aparecem para quem abre o GerencIA."
              : "Com o GerencIA (o módulo de finanças) instalado, as contas a pagar, os fixos e as faturas aparecem aqui sozinhos."}</span>
        </div></div>
        ${g.ligado
          ? html`<div class="row switch-row">
              <div class="grow"><div class="label">Mostrar no calendário</div><div class="hint">No dia do vencimento.</div></div>
              <label class="switch"><input type="checkbox" switch role="switch" .checked=${!this._app("gerencia_hidden", false)} @change=${(e) => this._saveAppPrefs({ gerencia_hidden: e.target.checked ? null : true })} aria-label="Mostrar contas no calendário" /><span class="track"></span></label>
            </div>`
          : nothing}
        </div></div>
      </div>`;
    }
  };
