// Rotinas: os remédios, as contas, a rotina da casa e a manutenção. Mixed into <cronologia-app>.
import { html, nothing, repeat } from "../../../vendor/lit-all.min.js";
import { formatMoney, eachLabel, foldText, namesOf } from "../../../../rootfs/app/services/kinds.js";
import { placeTags } from "../../components/place-tags.js";
import { kmMissing } from "../family/car-ui.js";
import { plural, hm, fromYmd, dayDiff, MONTHS_SHORT } from "../../helpers/util.js";
import { icon } from "../../helpers/icon.js";
import { personColor } from "../family/calendar-owners.js";
import { KIND_UI, EXIT_UI, initial, lateLabel, dueLabel, payTxt, doseVerb, doseName, maintLabel, partLeft, donePoints, routineSub, routineLate, byPeriod } from "./labels.js";

export const RoutinePanels = (Base) =>
  class extends Base {
    /** The icon of the kind before the name; a plain event gets the Evento one (the calendar), like in Novo. */
    _kindIcon(e) {
      const ui = KIND_UI[e.kind ? e.kind.kind : ""] || KIND_UI[""];
      return html`<span class="kind-ic">${icon(e.odisseia ? EXIT_UI[e.odisseia.tipo][0] : e.football ? "soccer-ball" : ui.icon)}</span>`;
    }

    // ------------------------------------------------------------ Agora panels

    _renderMedsPanel() {
      const meds = this._ix().meds || [];
      // O que está acabando aparece também no dia sem dose nenhuma, com o título dele
      if (!meds.length) return this._runningOut().length ? html`<div class="panel meds" id="remedios-hoje">${this._renderRunningOut(false)}</div>` : nothing;
      // Pular: a dose skipped on purpose leaves the count of the day (it stays on the list, to undo)
      const live = meds.filter((m) => m.state !== "pulado");
      const taken = live.filter((m) => m.taken).length;
      const late = meds.filter((m) => m.state === "atrasado");
      const groups = [];
      for (const m of meds) {
        const who = m.who || "";
        let g = groups.find((x) => foldText(x.who) === foldText(who));
        if (!g) groups.push((g = { who, list: [], phone: false }));
        g.list.push(m);
        // the bell only when an alert goes to a phone of that person (Avisos on, the medicine with its alert)
        if (m.alert && m.phone) g.phone = true;
      }
      const all = taken === live.length;
      // What was taken (or skipped) leaves the list, so the card doesn't keep the whole day; whoever has nothing left is one name on a line (✓ took
      // all, the yellow mark with a skipped one); Tomados (n) opens them
      const doneN = meds.filter((m) => m.taken).length;
      // all undone: folded again for the next one taken
      if (!doneN && this._medsDoneN) this._medsDoneOpen = false;
      this._medsDoneN = doneN;
      // Tela cheia: a dose shows from 1 h before its time (the late ones and the ones of now stay); no Tomados (n) and no line about who takes care;
      // Only the doses to take (no "tomou todos"), none: no card
      const full = !!(this._fullOn && this._fullOn());
      const soon = (m) => !full || m.allDay || m.state !== "depois" || new Date(m.start).getTime() - this._now <= 3600000;
      const open = !full && !!this._medsDoneOpen;
      const untaken = (g) => g.list.filter((m) => !m.taken);
      const left = (g) => untaken(g).filter(soon);
      const pet = (who) => (this._ix().people || []).some((p) => p.pet && foldText(p.name) === foldText(who));
      // Em cima, só o que falta; o Tomados (n) abre, embaixo dele, o que foi tomado (ou pulado), por pessoa
      const shown = groups.filter((g) => left(g).length);
      const takenDoses = open ? groups.filter((g) => g.list.some((m) => m.taken)) : [];
      if (full && !shown.length) return nothing;
      const whoHead = (g) =>
        groups.length > 1 || g.who
          ? html`<div class="meds-who"><span class="avatar ${g.who ? "pc" : ""}" style=${g.who ? personColor(this, g.who) : ""}>${pet(g.who) ? icon("paw-print") : initial(g.who)}</span><b>${g.who || "Sem pessoa"}</b>${g.list.some((m) => m.state !== "pulado") ? html`<small>${g.list.filter((m) => m.state === "tomado").length} de ${g.list.filter((m) => m.state !== "pulado").length}</small>` : nothing}${g.phone ? html`<span class="who-bell" title="Aviso no celular de ${this._phoneOwner(g.who)}">${icon("bell-ring")}</span>` : nothing}</div>`
          : nothing;
      return html`<div class="panel meds ${late.length ? "alert" : ""} ${all ? "all" : ""}" id="remedios-hoje">
        <div class="meds-head">
          <span class="meds-ic">${icon("pill")}</span>
          <div class="meds-tt"><div class="overline">Remédios de hoje</div><b>${all ? (taken ? "Tudo tomado" : "Doses puladas") : `${taken} de ${live.length} ${live.length === 1 ? "tomado" : "tomados"}`}</b></div>
          ${this._ring(live.length ? taken / live.length : 1, late.length ? "bad" : all ? "ok" : "acc", `${taken}/${live.length}`)}
        </div>
        ${late.length
          ? html`<div class="meds-alert" role="alert">${icon("triangle-alert")}<span>${late.length === 1
              ? html`<b>${late[0].summary}</b>${late[0].who ? ` de ${late[0].who}` : ""} está atrasado ${lateLabel(late[0].late_min)}`
              : html`<b>${late.length} doses atrasadas</b>: ${late.map((m) => m.summary).join(", ")}`}</span></div>`
          : nothing}
        ${shown.map((g) => html`${whoHead(g)}${repeat(left(g), (m) => m.key, (m) => this._renderDose(m))}`)}
        ${doneN && !full
          ? html`<button class="add-line done-fold" tabindex="-1" aria-expanded=${open ? "true" : "false"} @click=${() => ((this._medsDoneOpen = !open), this.requestUpdate())}>
              ${icon(open ? "chevron-down" : "chevron-right")}<span>Tomados (${doneN})</span>
            </button>
            ${takenDoses.length ? html`<div class="meds-taken">${takenDoses.map((g) => html`${whoHead(g)}${repeat(g.list.filter((m) => m.taken), (m) => m.key, (m) => this._renderDose(m))}`)}</div>` : nothing}`
          : nothing}
        ${full ? nothing : this._alertsHint(meds)}
        ${this._renderRunningOut(true)}
      </div>`;
    }

    _doseVerb(who, long = false) {
      return doseVerb(who, this._me ? this._me() : "", long);
    }

    _renderDose(m) {
      const st = m.state;
      const info = [m.dose ? `Dose: ${m.dose}` : "", st === "tomado" ? `tomou às ${hm(new Date(m.taken.at))}${m.taken.by && foldText(m.taken.by) !== foldText(m.who) ? ` · ${m.taken.by}` : ""}` : st === "pulado" ? "pulado" : st === "atrasado" ? `atrasado ${lateLabel(m.late_min)}` : st === "agora" ? "hora de tomar" : ""].filter(Boolean).join(" · ");
      return html`<div class="dose ${st}">
        <button class="dose-main" @click=${() => this._openIndexItem(m)}>
          <span class="dose-time">${m.time || "dia"}</span>
          <span class="dose-tx"><b>${m.summary}</b>${info ? html`<small>${info}</small>` : nothing}</span>
        </button>
        ${st === "tomado" || st === "pulado"
          ? html`<button class="dose-done ${st === "pulado" ? "skipped" : ""}" @click=${() => this._undoCheck(m, "remedio")} aria-label="Desmarcar ${m.summary}">${icon(st === "pulado" ? "skip-forward" : "check")}</button>`
          : html`<button class="dose-btn ${st}" aria-label=${doseName(this._doseVerb(m.who), m)} @click=${() => this._check(m, "remedio")}>${icon("check")}${this._doseVerb(m.who)}</button>${this._renderAsRow(m)}`}
      </div>`;
    }

    // Only when something needs doing (no phone for someone, nobody to take care): who gets the alerts is in Mais › Avisos, not on the card
    _alertsHint(meds) {
      const a = this._app("alerts", null) || {};
      if (a.meds === false || !meds.some((m) => m.alert)) return nothing;
      const noPhone = [...new Set(meds.filter((m) => m.alert && !m.phone && m.who).map((m) => m.who))];
      const careOn = this._careOn();
      // whose phones get the alerts: a pet has none, its alert goes to the person chosen for it (by name)
      const withPhone = [...new Set(meds.filter((m) => m.alert && m.phone).map((m) => this._phoneOwner(m.who) || m.who))];
      const warn = !careOn && (noPhone.length > 0 || !withPhone.length);
      if (!warn) return nothing;
      const text = noPhone.length ? `Sem celular para ${noPhone.join(", ")}: escolha quem cuida` : "Escolha quem cuida";
      return html`<button class="panel-foot warn" @click=${() => this._goAlerts()}>${icon("bell-ring")}<span>${text}</span>${icon("chevron-right")}</button>`;
    }

    _renderBillsPanel() {
      const bills = this._billsList();
      if (!bills.length) return nothing;
      const now = new Date(this._now);
      const open = bills.filter((b) => !b.paid);
      const late = open.filter((b) => b.overdue);
      const sum = open.reduce((s, b) => s + (b.total ?? b.value ?? 0), 0);
      const lateCount = late.reduce((n, b) => n + 1 + (b.more || 0), 0);
      const shown = bills; // o PADROES.md: a lista inteira de uma vez, sem o Mostrar mais
      const g = this._ix().gerencia || {};
      return html`<div class="panel bills ${late.length ? "alert" : ""}" id="contas">
        <div class="bills-head">
          <span class="sec-ic ${late.length ? "late" : "gold"}">${icon("receipt")}</span>
          <span class="overline">Contas a pagar</span>
          ${open.length ? html`<span class="bills-sum"><b>${formatMoney(sum, false)}</b><small>${late.length ? `${plural(lateCount, "atrasada", "atrasadas")}` : "próximos 8 dias"}</small></span>` : html`<span class="bills-sum"><small>tudo pago</small></span>`}
        </div>
        ${repeat(shown, (b) => b.id, (b) => {
          const d = fromYmd(b.due);
          const today = dayDiff(d, now) === 0;
          return html`<div class="bill ${b.paid ? "paid" : b.overdue ? "late" : today ? "today" : ""}">
            <button class="bill-main" @click=${() => (b.source === "gerencia" ? this._openSheet("bill", { b }) : this._openIndexItem(b.item))}>
              <span class="bill-due"><b>${d.getDate()}</b><small>${MONTHS_SHORT[d.getMonth()]}</small></span>
              <span class="bill-tx"><b>${b.title}</b><small>${b.value != null ? html`<span class="bill-val">${formatMoney(b.value)}</span> · ` : nothing}${[dueLabel(b.due, now, b.paid), payTxt(b.plan, now), b.more ? `e mais ${plural(b.more, "atrasada", "atrasadas")}` : "", b.sub].filter(Boolean).join(" · ")}</small></span>
            </button>
            ${b.paid
              ? html`<button class="dose-done" @click=${() => this._unpay(b)} aria-label="Desfazer pagamento de ${b.title}">${icon("check")}</button>`
              : html`<button class="dose-btn ${b.overdue ? "atrasado" : today ? "agora" : ""}" ?disabled=${b.busy} @click=${() => this._pay(b)}>${icon("check")}Paguei</button>`}
          </div>
          ${b.source === "gerencia" ? this._renderCode(b.c, "bill-code") : nothing}`;
        })}
        ${g.ligado && g.erro ? html`<div class="panel-foot plain">${icon("wallet")}<span>${/GerencIA/.test(g.erro) ? g.erro : `GerencIA: ${g.erro}`}</span></div>` : nothing}
      </div>`;
    }

    /** GerencIA 1.61.0: the Avisos of the Início there (bills that came by e-mail, investments that end, benefits to use...),
     * without the bills (they are in Contas a pagar, above). A touch opens the GerencIA there (/app/<slug><caminho>). */
    _renderGerenciaNotices() {
      const g = this._ix().gerencia || {};
      const list = g.ligado && !g.erro && Array.isArray(g.avisos) ? g.avisos : [];
      if (!list.length) return nothing;
      const ICON = { email: "mail", whatsapp: "message-circle", senha: "lock", erro: "circle-alert", venceu: "triangle-alert", vence: "calendar", valores: "clock", indices: "trending-up", beneficio: "gift", beneficio_para: "triangle-alert", compra: "wallet", banco: "wallet" };
      const LATE = ["erro", "venceu", "beneficio_para"];
      const row = (a) => {
        const right = a.valor != null ? html`<span class="gerencia-notice-n">${formatMoney(a.valor, false)}</span>` : a.dias != null ? html`<span class="gerencia-notice-n late">${a.dias}<small>${a.dias === 1 ? "dia" : "dias"}</small></span>` : a.n ? html`<span class="gerencia-notice-n">${a.n}</span>` : nothing;
        const inner = html`<span class="bill-due gerencia-notice-ic">${icon(ICON[a.tipo] || "info")}</span><span class="bill-tx"><b>${a.titulo}</b><small>${a.texto}</small></span>${right}${g.painel ? icon("chevron-right", "gerencia-notice-chev") : nothing}`;
        const cls = `bill gerencia-notice ${LATE.includes(a.tipo) ? "warning" : ""}`;
        return g.painel ? html`<a class=${cls} href=${g.painel + (a.caminho || "")} target="_top">${inner}</a>` : html`<div class=${cls}>${inner}</div>`;
      };
      return html`<div class="panel gerencia-notices" id="gerencia-avisos">
        ${this._panelHead("triangle-alert", "gold", "Avisos do GerencIA", String(list.length))}
        ${repeat(list, (a) => a.id, row)}
      </div>`;
    }

    _renderHomePanel() {
      // Modo férias: the house rests (the banner at the top says so)
      if (this._awayNow && this._awayNow()) return nothing;
      const ix = this._ix();
      // all of today's routines done: they leave Agora (the calendar has them, done); right after the
      // last Feito here they stay, until you leave Agora
      const all = ix.routines || [];
      const routines = all.length && all.every((r) => r.done) && !this._choresHold ? [] : all;
      const maint = (ix.maint || []).filter((m) => m.state !== "ok");
      const total = (ix.maint || []).length;
      const theyAsk = this._carsAsk(); // O carro com a leitura do painel de mais de 30 dias
      // Nada para fazer hoje e a manutenção em dia: nada na tela Agora (a lista fica em Mais › Rotinas e na agenda)
      if (!routines.length && !maint.length && !theyAsk.length) return nothing;
      const done = routines.filter((r) => r.done).length;
      // the done ones stay folded (a long day has dozens): "Concluídas (n)" opens them
      const now = new Date(this._now);
      const open = byPeriod(routines.filter((r) => !r.done), now);
      const shut = routines.filter((r) => r.done);
      const row = (r) => this._choreRow(r, now);
      return html`<div class="panel chores" id="casa">
        ${routines.length
          ? html`${this._panelHead("spray-can", "ok", "Rotina da casa", "", { anel: [done, routines.length, routines.some((r) => routineLate(r, now))] })}
              ${open.length ? this._renderPartPick() : nothing}
              ${repeat(open, (r) => r.key, row)}
              ${!open.length ? html`<p class="empty-line all-done">${icon("circle-check")}Tudo feito hoje.</p>` : nothing}
              ${shut.length
                ? html`<button class="add-line done-fold" tabindex="-1" aria-expanded=${this._choresDoneOpen ? "true" : "false"} @click=${() => ((this._choresDoneOpen = !this._choresDoneOpen), this.requestUpdate())}>
                      ${icon(this._choresDoneOpen ? "chevron-down" : "chevron-right")}<span>Concluídas (${shut.length})</span>
                    </button>
                    ${this._choresDoneOpen ? repeat(shut, (r) => r.key, row) : nothing}`
                : nothing}`
          : nothing}
        ${maint.length || theyAsk.length
          ? html`${this._panelHead("wrench", "gold", "Manutenção da casa", "", { cls: routines.length ? "sub" : "" })}
              ${repeat(maint, (m) => m.key, (m) => this._renderMaintRow(m))}
              ${theyAsk.map((c) => this._renderCarAsks(c))}`
          : nothing}
        ${total ? html`<button class="add-line" @click=${() => this._openSheet("maint", {})}>${icon("wrench")}Todas as manutenções (${total})</button>` : nothing}
      </div>`;
    }

    /** One routine of today: the circle, the name and how it is, the initials (or the points, or who got them). */
    _choreRow(r, now) {
      return html`<div class="chore ${r.done ? "done" : ""} ${r.done && r.done.skipped ? "skipped" : ""}" data-resultado>
        ${this._renderChk(r)}
        <button class="chore-tx" data-abre @click=${() => this._openIndexItem(r)}><b>${r.summary}</b><small class=${routineLate(r, now) ? "late" : ""}>${!r.done && this._pickWho() && r.points > 0 ? html`<span class="pts-inline">+${partLeft(r)}</span> · ` : nothing}${routineSub(r, now)}</small></button>
        ${!r.done && this._pickWho()
          ? this._renderQuickWho(r.summary, partLeft(r), (p) => this._markDone(r, "rotina", p))
          : r.points > 0 && this._scoreOn()
            ? r.done
              ? this._renderWon(this._pointsWho(r.done.part ? r.done.part.entry : r.key, r.done.by), donePoints(r))
              : html`<span class="pts">+${partLeft(r)}</span>`
            : nothing}
        ${r.done ? nothing : this._renderAsRow(r)}
      </div>`;
    }

    _renderMaintRow(m) {
      const now = new Date(this._now);
      const tone = m.state === "vencida" ? "bad" : m.state === "perto" ? "warn" : "ok";
      return html`<div class="maint ${m.state}">
        <button class="maint-main" @click=${() => this._openIndexItem(m)}>
          ${this._ring(m.progress, tone, null, icon("wrench"))}
          <span class="maint-tx"><b>${m.summary}</b><small>${maintLabel(m, now)} · a cada ${eachLabel(m)}${m.falta != null ? ` · ${kmMissing(m)}` : ""}${m.who ? ` · ${m.who}` : ""}${m.points > 0 && this._scoreOn() ? ` · +${m.points}` : ""}</small>${placeTags(namesOf(m.rooms, m.room), namesOf(m.equips, m.equip), undefined, (n) => this._roomColor(n))}</span>
        </button>
        ${m.canMove
          ? this._pickWho()
            ? this._renderQuickWho(m.summary, m.points || 0, (p) => this._maintDone(m, p))
            : html`<button class="dose-btn ${m.state === "vencida" ? "atrasado" : m.state === "perto" ? "agora" : "later"}" @click=${() => this._maintDone(m)}>${icon("check")}Feito</button>`
          : nothing}
        ${this._renderAsRow(m)}
      </div>`;
    }

    _renderMaintSheet() {
      const list = this._ix().maint || [];
      return html`${this._sheetHead("Manutenção da casa")}
                <div class="maint-list">${list.length ? repeat(list, (m) => m.key, (m) => this._renderMaintRow(m)) : html`<p class="empty-line">Nenhuma manutenção.</p>`}</div>
        <div class="sheet-actions"><button class="btn new-button" @click=${() => this._openKindForm({ kind: "manutencao" })}>${icon("plus")}Nova manutenção</button></div>`;
    }
  };
