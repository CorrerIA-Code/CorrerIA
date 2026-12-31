// A ficha de um remédio, conta, rotina ou manutenção. Mixed into <cronologia-app>.
import { html, nothing } from "../../../vendor/lit-all.min.js";
import { VERB } from "../../../../rootfs/app/services/device-rules.js";
import { formatMoney, everyLabel, eachLabel, namesOf, periodInfo } from "../../../../rootfs/app/services/kinds.js";
import { currentId } from "../../../../rootfs/app/services/take-turns.js";
import { roomsShown } from "../../components/place-tags.js";
import { otherLabel } from "../../components/date-picker.js";
import { renderCalendar, monthOf } from "../../shared/calendar.js";
import { plural, cap, ymd, hm, fromYmd, startOfDay, addDays, dayDiff, dayLabel, dateShort } from "../../helpers/util.js";
import { icon } from "../../helpers/icon.js";
import { KIND_UI, EXIT_UI, leaveName, partLeft } from "./labels.js";

export const KindSheet = (Base) =>
  class extends Base {
    // ------------------------------------------------------------ event sheet

    /** Facts and the Tomei/Paguei/Feito button of a model event. */
    /** E é a próxima vez de uma rotina (o next do catálogo), a que as Próximas rotinas deixam marcar antes do dia. */
    _nextTime(e, k) {
      return k.kind === "rotina" && (this._ix().catalog || []).some((c) => c.kind === "rotina" && c.cal === e.cal && c.uid === e.uid && c.next === ymd(e.start));
    }

    /**
     * As linhas de informação e os botões de um remédio, rotina, conta ou manutenção; `parte` "info" só as linhas (a seção Detalhes da janela),
     * "acoes" só os botões; sem ela, os dois.
     */
    _renderKindFacts(e, piece = "") {
      const k = e.kind;
      const now = new Date(this._now);
      let chk = this._checkOf(e);
      // a routine that comes back N days after done, done or skipped today: the event is already on its
      // next date (another key); today's check is found by the event, and Desfazer uses its key
      let doneKey = null;
      if (k.kind === "rotina" && k.after && !e.rrule && (!chk || chk !== this._ix().checks[e.key])) {
        // (one left on a day it was done, 1.86.0: the routine of the same name, done; or what its history says) (not on the day it is due again,
        // where Agora has it to do)
        const a = e.afterDue ? null : this._afterDone(e);
        const r = a ? null : (this._ix().routines || []).find((x) => x.cal === e.cal && x.uid === e.uid && x.done);
        if (a) {
          chk = a.chk;
          doneKey = a.key;
        } else if (r) {
          chk = r.done;
          doneKey = r.key;
        }
      }
      const facts = [];
      if (k.kind === "remedio") {
        if (k.dose) facts.push(["pill", `Dose: ${k.dose}`]);
        if (k.who) facts.push(["user-round", `Quem toma: ${k.who}`]);
        const atHome = this._stockFact(e);
        if (atHome) facts.push(atHome);
        const owner = this._phoneOwner(k.who);
        const alertsOn = (this._app("alerts", null) || {}).meds !== false;
        facts.push(["bell-ring", !k.alert ? "Sem aviso no celular" : !alertsOn ? "Avisos no celular desligados" : owner ? `Aviso no celular de ${owner}` : this._careOn() ? "Aviso no celular de quem cuida" : "Sem celular: escolha quem cuida em Configurações › Opções"]);
        if (k.alert && k.alto && alertsOn) facts[facts.length - 1][1] += ", e toca no silencioso";
      } else if (k.kind === "conta") {
        if (k.value != null) facts.push(["receipt", formatMoney(k.value)]);
      } else if (k.kind === "rotina") {
        if (k.reveza) {
          const occasion = this._whoOf(e);
          const t = (this._ix().vezes || {})[currentId(e.cal, e)];
          if (occasion) facts.push(["user-round", !chk || chk.skipped || chk.part ? cap(occasion) : `Foi a ${occasion}${t ? `. Agora é a vez de ${t.vez}` : ""}`]);
          facts.push(["users", `Revezam: ${(t ? t.ordem : k.reveza).join(", ")}`]);
        } else if (k.who) facts.push(["user-round", `Quem faz: ${k.who}`]);
        if (namesOf(k.rooms, k.room).length) facts.push(["door-open", roomsShown(namesOf(k.rooms, k.room), this._roomNamesAll()).join(", ")]);
        if (k.points > 0 && this._scoreOn()) facts.push(["award", `${k.points} pontos para quem fizer`]);
        if (periodInfo(k.period)) facts.push([periodInfo(k.period).icon, cap(periodInfo(k.period).when)]);
        if (k.skipHolidays && this._app("feriados", true) !== false) facts.push(["party-popper", "Pula os feriados"]);
        const dev = this._deviceOfThe(e);
        if (dev) facts.push(["plug", `${dev.modo === "marca" ? "Marca sozinha quando" : "Aparece quando"} ${dev.aparelho} ${VERB[dev.faz]}`]);
        if (k.after && !e.rrule) {
          facts.push(["repeat", `Volta ${everyLabel(k.after)} depois de feita (na agenda, só a próxima vez)`]);
          if (k.history && k.history.length) facts.push(["check", `Feito em ${k.history.map((d) => dateShort(fromYmd(d), now)).join(", ")}`]);
        }
      } else if (k.kind === "manutencao") {
        if (k.points > 0 && this._scoreOn()) facts.push(["award", `${k.points} pontos para quem fizer`]);
        facts.push(["repeat", `A cada ${eachLabel(k)}, contando da última vez`]);
        if (k.km) facts.push(...this._kmFacts((this._ix().maint || []).find((x) => x.cal === e.cal && x.uid === e.uid)));
        if (k.who) facts.push(["user-round", `Quem faz: ${k.who}`]);
        // the rooms on one line, then one line per equipment
        const rooms = namesOf(k.rooms, k.room);
        if (rooms.length) facts.push(["door-open", roomsShown(rooms, this._roomNamesAll()).join(", ")]);
        for (const e of namesOf(k.equips, k.equip)) facts.push(["package", e]);
        facts.push(["bell-ring", `Aparece na tela inicial ${plural(k.warn, "dia", "dias")} antes`]);
        if (k.history && k.history.length) facts.push(["check", `Feito em ${k.history.map((d) => dateShort(fromYmd(d), now)).join(", ")}`]);
      }
      const ui = KIND_UI[k.kind];
      // Feito em parte: how much was done, with the circle filled that much; the rest, for whoever finishes it
      const part = k.kind === "rotina" ? this._partOfEvent(e) : null;
      const pf = chk && chk.part ? (part && part.done) || chk.part.frac : !chk && part ? part.done : 0;
      const pct = Math.round(pf * 100);
      const pie = html`<span class="ev-done part kind-pie" style="--f:${pct}%" aria-hidden="true"></span>`;
      const restToday = chk && chk.part && chk.at && dayDiff(new Date(chk.at), now) === 0;
      const pts = pf && k.points ? partLeft({ points: k.points, part: part || { done: pf, points: Math.round(k.points * pf) } }) : k.points || 0;
      if (pf && !chk) facts.push(["", html`${pct}% feito${part.by && part.by.length ? ` por ${part.by.join(" e ")}` : ""} · falta ${100 - pct}%`, pie]);
      // Amanhã, ao lado do Pular: esta vez fica para amanhã (não para a próxima), sem pontos. Numa rotina ou manutenção de hoje ou atrasada que a
      // agenda não repete (a que se repete já tem a próxima na agenda). Também numa que a agenda repete, só esta vez (o rid, ainda não feita),
      // quando a série não tem outra vez no dia de destino
      const today0 = startOfDay(now);
      const free = (d) => (!e.rrule && !e.rid) || (!!e.rid && !chk && !this._seriesOnDay(e, d));
      const tomorrow = (k.kind === "rotina" || k.kind === "manutencao") && free(addDays(today0, 1)) && e.start < addDays(today0, 1)
        ? html`<button class="btn outline kind-tomorrow" @click=${() => this._toTomorrow(e)}>${icon("sunrise")}Amanhã</button>`
        : nothing;
      // Hoje, só no atrasado
      const mLate = k.kind === "manutencao" ? (this._ix().maint || []).find((x) => x.cal === e.cal && x.uid === e.uid) : null;
      // Fazer hoje, numa rotina ou manutenção de outro dia ainda não feita; na que a agenda repete, só esta vez (o rid)
      const future = (k.kind === "rotina" || k.kind === "manutencao") && !chk && free(today0) && (mLate ? mLate.days > 0 : e.start >= addDays(startOfDay(now), 1));
      const today = tomorrow !== nothing && free(today0) && (mLate ? mLate.days < 0 : e.start < startOfDay(now))
        ? html`<button class="btn outline kind-today" @click=${() => this._toTomorrow(e, true)}>${icon("calendar-check")}Hoje</button>`
        : future
          ? html`<button class="btn outline kind-today" @click=${() => this._toTomorrow(e, true)}>${icon("calendar-check")}Fazer hoje</button>`
          : nothing;
      const later = (skip) => {
        const bs = [skip, today, tomorrow].filter((b) => b !== nothing);
        return !bs.length ? nothing : bs.length === 1 && bs[0] === skip ? skip : html`<div class="kind-later ${["", "", "two", "three"][bs.length]}">${bs}</div>`;
      };
      let action = nothing;
      if (k.kind === "manutencao") {
        const m = (this._ix().maint || []).find((x) => x.cal === e.cal && x.uid === e.uid);
        // Pular, como numa rotina: não feita desta vez, vai para a próxima, sem pontos
        const skip = later(html`<button class="btn outline kind-skip" @click=${() => this._maintSkip(m)}>${icon("skip-forward")}Pular</button>`);
        if (m && m.canMove) action = this._pickWho() ? html`${this._renderWhoButtons(this._scoreOn() ? m.points || 0 : 0, (p) => this._maintDone(m, p))}${skip}` : html`<button class="btn primary kind-act" @click=${() => this._maintDone(m)}>${icon("check")}Feito hoje</button>${skip}`;
      } else if (e.start < addDays(startOfDay(now), 2) || (k.kind === "rotina" && k.after && !e.rrule) || this._nextTime(e, k)) {
        // (a routine that comes back N days after done: also earlier, any day; it then counts from today): a próxima vez de uma rotina que a agenda
        // repete também, como nas Próximas rotinas (Fez antes do dia?)
        const it = { key: doneKey || e.key, summary: e.summary };
        const skip = later(k.kind === "rotina" || k.kind === "remedio" ? html`<button class="btn outline kind-skip" @click=${() => this._closeSheet().then(() => this._skip(it, k.kind))}>${icon("skip-forward")}Pular</button>` : nothing);
        action = chk && chk.skipped
          ? html`<div class="kind-state skipped">${icon("skip-forward")}<span>${k.kind === "remedio" ? "Pulado" : "Pulada"}${chk.at ? ` ${dayDiff(new Date(chk.at), now) === 0 ? "hoje" : dateShort(new Date(chk.at), now)} às ${hm(new Date(chk.at))}` : ""}</span><button class="text-btn" @click=${() => this._undoCheck(it, k.kind)}>${icon("undo-2")}Desfazer</button></div>`
          : chk && chk.part
          ? html`<div class="kind-state part">${pie}<span>${pct}% feito${chk.at ? ` ${dayDiff(new Date(chk.at), now) === 0 ? "hoje" : dateShort(new Date(chk.at), now)} às ${hm(new Date(chk.at))}` : ""}${chk.by ? ` · ${chk.by}` : ""} · ${restToday ? "o resto amanhã" : `falta ${100 - pct}%`}</span><button class="text-btn" @click=${() => this._undoCheck(it, k.kind)}>${icon("undo-2")}Desfazer</button></div>
              ${restToday ? nothing : this._pickWho()
                ? this._renderWhoButtons(pts, (p) => this._closeSheet().then(() => this._markDone({ ...it, points: k.points || 0, part }, k.kind, p)))
                : html`<button class="btn primary kind-act" @click=${() => this._closeSheet().then(() => this._markDone({ ...it, points: k.points || 0, part }, k.kind))}>${icon("check")}${ui.verb}${pts > 0 && this._scoreOn() ? ` · +${pts}` : ""}</button>`}`
          : chk
          ? html`<div class="kind-state">${icon("circle-check")}<span>${cap(ui.done)}${chk.at ? ` ${dayDiff(new Date(chk.at), now) === 0 ? "hoje" : dateShort(new Date(chk.at), now)} às ${hm(new Date(chk.at))}` : chk.day ? ` ${dayDiff(fromYmd(chk.day), now) === 0 ? "hoje" : `em ${dateShort(fromYmd(chk.day), now)}`}` : ""}${chk.by ? ` · ${chk.by}` : ""}</span>${chk.day ? nothing : html`<button class="text-btn" @click=${() => this._undoCheck(it, k.kind)}>${icon("undo-2")}Desfazer</button>`}</div>`
          : (k.kind === "rotina" || k.kind === "manutencao") && this._pickWho()
            ? html`${this._renderWhoButtons(pts, (p) => this._closeSheet().then(() => this._markDone({ ...it, points: k.points || 0, part }, k.kind, p)))}${skip}`
          : k.kind === "rotina" || k.kind === "manutencao"
            ? html`<button class="btn primary kind-act" @click=${() => this._closeSheet().then(() => this._markDone({ ...it, points: k.points || 0, part }, k.kind))}>${icon("check")}${ui.verb}${pts > 0 && this._scoreOn() ? ` · +${pts}` : ""}</button>${skip}`
            : html`<button class="btn primary kind-act" @click=${() => this._check(it, k.kind).then(() => this._sheet === "event" && this._closeSheet())}>${icon("check")}${k.kind === "remedio" ? this._doseVerb(k.who, true) : ui.verb}</button>${skip}`;
      }
      const info = html`${facts.map(([ic, t, mark]) => html`<div class="fact">${mark || icon(ic)}<span>${t}</span></div>`)}
        ${k.notes ? html`<div class="fact notes">${icon("file-text")}<span>${k.notes}</span></div>` : nothing}`;
      if (piece === "info") return info;
      // O Comprei mais e o Pôr na lista do remédio que a pessoa conta 1.234.0: e o Lembrar alguém, na rotina e na manutenção que faltam
      const missing = action !== nothing && ["rotina", "manutencao"].includes(k.kind) && (!chk || (chk.part && !restToday));
      const actions = k.kind === "remedio" ? html`${action}${this._renderStockActions(e)}` : missing ? html`${action}${this._rememberButton({ key: e.key, summary: e.summary })}` : action;
      if (piece === "acoes") return actions;
      return html`${info}${actions}`;
    }

    /** 1.239.0 (GerencIA 1.204.0): o código do boleto ou do Pix da conta que falta pagar, para colar no app do banco, e o que conferir antes. */
    _renderCode(c, cls) {
      if (!c || c.pago || !c.codigo) return nothing;
      return html`<div class=${cls}>
        ${c.codigo_aviso ? html`<p class="code-notice">${c.codigo_aviso}</p>` : nothing}
        <button class="btn outline" @click=${() => this._copyCode(c.codigo)}>${icon("copy")}Copiar código</button>
      </div>`;
    }

    /** Em http o navegador não tem a área de transferência: o texto vai por um campo escondido. */
    async _copyTextOf(text, wasDone, error = "Não consegui copiar.") {
      try {
        if (navigator.clipboard && window.isSecureContext) await navigator.clipboard.writeText(text);
        else {
          const field = Object.assign(document.createElement("textarea"), { value: text, readOnly: true });
          field.style.cssText = "position:fixed;top:0;left:0;opacity:0";
          document.body.append(field);
          field.select();
          const didCopy = document.execCommand("copy");
          field.remove();
          if (!didCopy) throw new Error("não copiou");
        }
        this._showToast(wasDone);
      } catch {
        this._showToast(error);
      }
    }

    _copyCode(code) {
      return this._copyTextOf(code, "Código copiado. Cole no app do banco.", "Não consegui copiar. Copie o código na conta, no GerencIA.");
    }

    _renderBillSheet() {
      const b = this._form.b;
      const c = ((this._ix().gerencia || {}).contas || []).find((x) => x.id === b.id) || b.c;
      const now = new Date(this._now);
      const due = fromYmd(c.vencimento);
      return html`
        ${this._profileHead("receipt", c.descricao, html`GerencIA · <b>${c.pago ? `paga, vencimento ${dayLabel(due, now, { cap: false })}` : `${dayDiff(due, now) < 0 ? "Venceu" : "Vence"} ${dayLabel(due, now, { cap: false })}`}</b>`, !c.pago && dayDiff(due, now) < 0 ? "--ci:var(--rv-late)" : "")}
        <div class="ev-facts">
          <div class="fact">${icon("receipt")}<span><b>${formatMoney(c.valor)}</b>${c.tipo === "fatura" ? ` · ${plural(c.itens || 0, "compra", "compras")} na fatura` : c.tipo === "fixo" ? " · fixo do mês" : ""}</span></div>
          ${c.categoria ? html`<div class="fact">${icon("layers")}<span>${c.categoria}</span></div>` : nothing}
          ${c.conta ? html`<div class="fact">${icon("wallet")}<span>${c.conta}</span></div>` : nothing}
        </div>
        ${c.pago ? html`<p class="sheet-note">${icon("info")} Já está paga no GerencIA.</p>` : nothing}
        ${this._renderCode(c, "sheet-code")}
        ${c.pago ? nothing : this._renderPayWhen({ ...b, id: c.id, title: c.descricao }, now)}
        <div class="sheet-actions">
          ${c.pago
            ? html`<button class="btn outline" @click=${() => this._unpay({ ...b, id: c.id, title: c.descricao, source: "gerencia" }).then(() => this._closeSheet())}>${icon("undo-2")}Desfazer pagamento</button>`
            : html`<button class="btn primary" @click=${() => this._pay({ ...b, id: c.id, title: c.descricao, source: "gerencia" }).then(() => this._closeSheet())}>${icon("check")}Paguei</button>`}
        </div>`;
    }

    /** A ficha do que sai no OdisseIA (só para ler): o dia, de quem é e o botão que abre lá. */
    _renderReleaseSheet() {
      const { x } = this._form;
      const o = this._ix().odisseia || {};
      const day = fromYmd(x.dia);
      return html`
        ${this._profileHead(EXIT_UI[x.tipo][0], x.titulo, html`OdisseIA · <b>${leaveName(x)}</b>`)}
        <div class="ev-facts">
          <div class="fact">${icon("calendar")}<span><b>${cap(dayLabel(day, new Date(this._now)))}</b></span></div>
          ${x.quem.length ? html`<div class="fact">${icon("users")}<span>${x.quem.join(", ")}</span></div>` : nothing}
        </div>
        ${o.painel ? html`<div class="sheet-actions"><a class="btn outline" href=${o.painel} target="_top">${icon(EXIT_UI[x.tipo][0])}Abrir o OdisseIA</a></div>` : nothing}`;
    }

    /**
     * Hoje e Amanhã, o dia em que vou pagar (como o Hoje e o Amanhã das rotinas); o marcado tira. E o Outro dia, com o mês do app aberto embaixo: um
     * que vem marca o dia de pagar; um que já passou dá baixa nele (só com o GerencIA que guarda o dia do pagamento; com um de antes, eles nem dá
     * para escolher).
     */
    _renderPayWhen(b, now) {
      const f = this._form;
      const at = (n) => ymd(addDays(startOfDay(now), n));
      const [today, tomorrow] = [at(0), at(1)];
      const plan = this._payOn(b.id, today);
      const other = !!plan && plan !== today && plan !== tomorrow;
      const { paga_com_data: past, paga_sem_prazo: anyDay } = this._ix().gerencia || {};
      const bt = (on, ic, name, run, more = {}) => html`<button type="button" class="btn outline pay-when ${on ? "on" : ""}" aria-pressed=${on ? "true" : "false"} aria-expanded=${more.aberto == null ? nothing : String(more.aberto)} @click=${run}>${icon(ic)}${name}</button>`;
      const day = (d) => () => (this._setForm({ mes: null }), this._payWhen(b, d));
      return html`<div class="kind-later pay-on">
          ${bt(plan === today, "calendar-check", "Pagar hoje", day(today))}
          ${bt(plan === tomorrow, "sunrise", "Pagar amanhã", day(tomorrow))}
          ${/* até um ano na frente: sem o ano, o dia cabe numa linha */ ""}
          ${bt(other, "calendar", other ? otherLabel(plan, now).replace(/ de \d{4}$/, "") : "Outro dia", () => this._payOpensMonth(other ? plan : today), { aberto: !!f.mes })}
        </div>
        ${f.mes
          ? html`<div class="pay-month">${renderCalendar({
              icon,
              month: f.mes,
              value: plan,
              today: today,
              min: past ? (anyDay ? "" : at(-60)) : today,
              max: at(364),
              weekStart: this._app("week_start", 1),
              months: f.meses || false,
              onMonth: (month) => this._setForm({ mes: month }),
              onMonths: (months) => this._setForm({ meses: months }),
              onPick: (d) => (d < today ? this._pay(b, d).then(() => this._closeSheet()) : day(d)()),
            })}${past ? html`<p class="field-hint">Se a conta já foi paga, toque no dia do pagamento.</p>` : nothing}</div>`
          : nothing}`;
    }

    /** O Outro dia: abre o mês (o do dia marcado) embaixo dos botões, à vista; de novo, fecha. */
    _payOpensMonth(day) {
      this._setForm({ mes: this._form.mes ? null : monthOf(day), meses: false });
      if (this._form.mes) this.updateComplete.then(() => {
        const c = this.renderRoot.querySelector(".pay-month");
        if (c && c.scrollIntoView) c.scrollIntoView({ block: "nearest", behavior: "smooth" });
      });
    }
  };
