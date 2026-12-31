// The Tela cheia as the panel of the house (the TV, the tablet on the wall): what has to be done in the next hours, from everything that comes into
// the CronologIA (the calendars of everyone, the medicines, the routines and the maintenance of the house, the tasks of the ResolvIA, the bills of
// the GerencIA), in one place. On one side, A seguir (the next thing with a time: when it passes, the first of Depois takes its place) and Depois
// (the rest with a time, to the end of the day, then Amanhã cedo); on the other, Tarefas do dia (what has no time, by when it must be done:
// Atrasadas, each part of the day, Qualquer hora, Contas a pagar) and the placar as it was; the sheet of the MemorIA, when there is one now, on the
// right. Out of the Tela cheia, the Agora stays as it is. Mixed into <cronologia-app>.
import { html, nothing, repeat } from "../../../vendor/lit-all.min.js";
import { foldText } from "../../../../rootfs/app/services/kinds.js";
import { saysWho } from "../../../../rootfs/app/services/take-turns.js";
import { colorById, colorVars, hm, fromYmd, addDays, dayDiff, untilLabel, durationLabel, dateShort, plural } from "../../helpers/util.js";
import { icon } from "../../helpers/icon.js";
import { doseName, routineSub, partLeft, placeText, payTxt } from "../routines/labels.js";
import { TODO_COLOR } from "../routines/tasks.js";
import { calLabel } from "../family/calendar-owners.js";
import { tidyColumn } from "./time-column.js";
import { CHAT_SLOT, KIND_IC, pnSizes, panelPlan, periodsAhead, whatAt } from "./panel-rules.js";
import { PanelBlocks } from "./panel-blocks.js";
import { PanelSearch } from "./panel-search.js";
const initial = (name) => (name || "?").trim().charAt(0).toUpperCase();
// O respiro entre uma janela e a Conversa ao lado dela (_chatSide)
export const CHAT_SLACK = 16;

export const PanelMixin = (Base) =>
  class extends PanelBlocks(PanelSearch(Base)) {
    /** Há visita em casa (o botão do alto, do CorrerIA 1.181.0): o painel fica sem os remédios e as contas. */
    _withVisit() {
      return !!(this._embedChat && this._conv && this._conv.visita);
    }

    /** The plan of the panel from what the Agora has (the events of yesterday to tomorrow, the index, the bills). */
    _planPanel(events) {
      const ix = this._ix();
      const away = this._awayNow && this._awayNow();
      const visit = this._withVisit();
      return panelPlan({
        events,
        meds: visit ? [] : ix.meds || [],
        // Modo férias: the house and the tasks rest (the banner says so)
        routines: away ? [] : ix.routines || [],
        maint: away ? [] : ix.maint || [],
        todos: away ? [] : this._all().items || [],
        bills: visit ? [] : this._billsList(),
        now: new Date(this._now),
        isDone: (e) => !!this._checkOf(e),
      });
    }

    /**
     * The Tela cheia as the panel: head (the Hoje of always, with the clock), then the columns. memo: the sheet of the
     * MemorIA now (or nothing); top: what goes above A seguir (the banner of the Férias); placar: as it was.
     */
    _renderPanel({ head, events, memo, top = nothing, placar: scoreboard = nothing }) {
      const now = new Date(this._now);
      const p = this._planPanel(events);
      // Whether the Acontecendo agora has something to show (the _recurringsHave of rewards.js, for the CorrerIA)
      this._pnAgoraTem = p.current.length > 0;
      // Inside the CorrerIA, its Conversa open takes the place of the sheet (the rest stays where it was): an empty column here, where the page
      // around puts it (_tellChatSlot)
      const chat = !!(this._embedChat && this._conv && (this._conv.aberta || this._conv.youtube_aberto || this._conv.spotify_aberto || this._conv.radio_aberto)); // O YouTube, o Spotify ou a rádio no lugar da Conversa
      const has = memo !== nothing || chat;
      // As divisórias entre as colunas e, em cada coluna, entre a lista e o bloco de baixo; o tamanho fica no aparelho (PN_SIZE_KEY), e dois toques
      // na divisória voltam ao de sempre
      const mode = has ? "three" : "two";
      const size = pnSizes();
      const cols = Array.isArray(size[mode]) && size[mode].length === (has ? 3 : 2) ? size[mode] : null;
      const topEdge = (col) => (size[col] > 0 ? `--wall-upper:${Math.round(size[col])}px` : "");
      const hasAny = (b) => b !== nothing && b !== "" && b != null;
      if (this._embedChat && this._blocos && this._blocos.nove) return this._renderPanel9({ head, p, now, memo, top, chat, tam: size, alto: topEdge, tem: hasAny });
      const blockE = this._pnBlock("esquerda", scoreboard);
      const blockM = this._pnBlock("meio", scoreboard);
      return html`<section class="page now-page full-page wall-panel">
        ${head}
        <div class="full-cols wall-cols ${mode}" style=${cols ? cols.map((v, i) => `--wall-c${i + 1}:${v}fr`).join(";") : ""}>
          <div class="wall-col wall-time ${size.esquerda > 0 ? "upper" : ""}" data-col="esquerda" style=${topEdge("esquerda")}>${top}${this._pnNow(p, now)}${this._pnHero(p, now)}${this._pnLater(p, now)}${hasAny(blockE) ? this._pnSplitH("esquerda") : nothing}${blockE}</div>
          ${this._pnSplitV(0, mode)}
          <div class="wall-col wall-day ${size.meio > 0 ? "upper" : ""}" data-col="meio" style=${topEdge("meio")}>${this._pnTasks(p, now)}${hasAny(blockM) ? this._pnSplitH("meio") : nothing}${blockM}</div>
          ${has ? this._pnSplitV(1, mode) : nothing}
          ${chat && this._memoForce && memo !== nothing
            ? html`<div class="wall-col wall-together">${CHAT_SLOT}<div class="full-memo">${memo}</div></div>`
            : chat
              ? CHAT_SLOT
              : has
                ? html`<div class="full-memo">${memo}</div>`
                : nothing}
        </div>
      </section>`;
    }

    /**
     * Cada coluna da Tela cheia em linhas inteiras (time-column.js): o que acontece agora inteiro, três linhas do Depois e só então o placar
     * grande; sem lugar, o mesmo duelo mais baixo (data-tight). Nos nove blocos do CorrerIA, o mesmo com o que cada coluna tiver.
     */
    _scoreboardFits() {
      const r = this.renderRoot;
      if (!r || !r.querySelectorAll || typeof getComputedStyle !== "function") return;
      for (const col of r.querySelectorAll(".wall-panel .wall-col")) tidyColumn(col, (x) => getComputedStyle(x));
    }

    /**
     * Where the Conversa of the CorrerIA goes (the place of the sheet), told to the page around when it changes ({painel: "lugar", x, y, w, h}, in
     * the pixels of this page, which fills the frame).
     */
    _tellChatSlot() {
      if (!this._embedChat) return;
      const el = this.renderRoot && this.renderRoot.querySelector("#place-conversation");
      const r = el ? el.getBoundingClientRect() : null;
      this._chatSide(r);
      const box = r ? { x: Math.round(r.left), y: Math.round(r.top), w: Math.round(r.width), h: Math.round(r.height) } : null;
      const key = JSON.stringify(box);
      if (key === this._slotSent) return;
      this._slotSent = key;
      try {
        window.parent.postMessage({ painel: "lugar", ...(box || { w: 0, h: 0, x: 0, y: 0 }) }, location.origin);
      } catch {
        /* nothing around */
      }
    }

    /**
     * Com a Conversa aberta no lugar dela (fixada ou não), toda janela fica no meio do lugar livre à esquerda dela e da folha das Anotações embaixo
     * dela. Aqui, o atributo chat-lado e o --chat-free do app (da borda esquerda da Conversa até a borda direita da página, mais o CHAT_SLACK), que
     * o CSS da .sheet usa; sem a Conversa, nada (as janelas como sempre). r: o lugar da Conversa, ou null.
     */
    _chatSide(r, width = (document.documentElement || {}).clientWidth || window.innerWidth) {
      const opened = !!r && r.width > 0;
      const memos = opened ? [...this.renderRoot.querySelectorAll("#place-conversation ~ .full-memo")].map((m) => m.getBoundingClientRect().left) : [];
      const free = opened ? Math.max(0, Math.round(width - Math.min(r.left, ...memos) + CHAT_SLACK)) : 0;
      this.toggleAttribute("chat-lado", free > 0);
      if (free > 0) this.style.setProperty("--chat-free", `${free}px`);
      else this.style.removeProperty("--chat-free");
    }

    /** The appointments of the whole day (a birthday, a trip), at the end of Depois: a few, then +N. */
    _pnAllDay(list, now) {
      if (!list.length) return nothing;
      const MAX = 4;
      const shown = list.length > MAX ? list.slice(0, MAX - 1) : list;
      return html`<div class="wall-sep"><span>O dia todo</span></div><div class="wall-allday" role="group" aria-label="O dia todo">
        ${shown.map((e) => {
          const last = addDays(new Date(e.end), e.allDay ? -1 : 0);
          const until = e.end - e.start > 86400000 && dayDiff(last, now) >= 1 ? ` · até ${dateShort(last, now)}` : "";
          return html`<button class="wall-chip" style=${colorVars(this._colorOfEvent(e), this._dark)} @click=${() => this._openEvent(e)}>${e.odisseia || e.football ? this._kindIcon(e) : icon("calendar")}<span>${e.summary}${until}</span></button>`;
        })}
        ${shown.length < list.length ? html`<span class="wall-chip more">+${list.length - shown.length}</span>` : nothing}
      </div>`;
    }

    /** Agora, under A seguir: what goes on now (an appointment, a dose whose time came). */
    _pnNow(p, now) {
      if (!p.current.length) return nothing;
      // Acontecendo agora, the first thing (above A seguir), big, with the live dot and how much of it went by 1.99.0: with its big round icon at
      // the side (that pulses), like the clock of A seguir 1.221.0: dois ou mais dizem quantos são, como os grupos das Tarefas do dia: numa tela
      // baixa a lista rola
      return html`<div class="wall-now${p.current.length > 1 ? " several" : ""}" role="group" aria-label="Acontecendo agora" id="happening-now" style=${colorVars(this._pnColor(p.current[0]), this._dark)}>
        <span class="wall-now-badge" aria-hidden="true">${icon("activity")}</span>
        <div class="wall-now-body">
          <div class="wall-now-head"><span class="overline">Acontecendo agora</span>${p.current.length > 1 ? html`<small>${p.current.length}</small>` : nothing}</div>
          ${repeat(p.current, (x) => this._pnKey(x), (x) => this._pnLine(x, now, { live: true }))}
        </div>
      </div>`;
    }

    /** A seguir, always the first thing: the next time ahead, big; one appointment alone is the ticket of always. */
    _pnHero(p, now) {
      const strip = nothing;
      if (!p.next.length) {
        // nothing more with a time today
        const done = !p.current.length;
        return html`${strip}<div class="hero-ev ticket empty wall-hero">
          <span class="tk-main">
            <span class="tk-clock">${this._clock(null, now)}</span>
            <span class="tk-info"><span class="tk-top"><span class="overline">A seguir</span></span><span class="hero-title">${done ? "Nada mais com horário hoje" : "Nada depois disso hoje"}</span></span>
          </span>
        </div>`;
      }
      const first = p.next[0];
      const pill = untilLabel(first.at - now);
      if (p.next.length === 1 && first.kind === "evento") {
        const e = first.ref;
        const cal = this._cal(e.cal);
        return html`${strip}${this._ticket(e, {
          label: "A seguir",
          pill,
          when: html`<b>${hm(e.start)}</b> – ${hm(e.end)} · hoje`,
          stub: html`<span class="dot"></span><span>${[cal && calLabel(this, cal), e.location].filter(Boolean).join(" · ")}</span>`,
          now,
        })}`;
      }
      return html`${strip}<div class="hero-ev ticket many wall-hero" role="group" aria-label="A seguir: ${whatAt(p.next)} às ${hm(first.at)}" style=${colorVars(this._pnColor(first), this._dark)}>
        <span class="tk-main">
          <span class="tk-clock">${this._clock(first.kind === "evento" ? first.ref : null, first.kind === "evento" ? now : first.at)}</span>
          <span class="tk-info">
            <span class="tk-top"><span class="overline">A seguir</span><span class="tk-pill">${icon("clock", "sm")}${pill}</span></span>
            <span class="wall-big"><b>${hm(first.at)}</b><small>${whatAt(p.next)}</small></span>
          </span>
        </span>
        <span class="tk-cut" aria-hidden="true"></span>
        <span class="tk-list">${repeat(p.next, (x) => this._pnKey(x), (x) => this._pnLine(x, now, { hero: true }))}</span>
      </div>`;
    }

    /** Depois: the rest with a time today, in order (when A seguir passes, the first one goes up); then Amanhã cedo. */
    _pnLater(p, now) {
      if (!p.later.length && !p.soon.length && !p.allDay.length) return nothing;
      return html`<div class="panel wall-later" id="depois">
        ${this._panelHead("calendar-clock", "accent", "Depois", p.later.length ? `${p.later.length} até o fim do dia` : "nada mais hoje")}
        <div class="wall-tl">
          ${repeat(p.later, (x) => this._pnKey(x), (x) => this._pnLine(x, now, { time: true }))}
          ${p.soon.length
            ? html`<div class="wall-sep"><span>Amanhã cedo</span></div>
                ${repeat(p.soon, (x) => this._pnKey(x), (x) => this._pnLine(x, now, { time: true, soon: true }))}
                ${p.soonMore ? html`<div class="wall-sep"><span>e mais ${p.soonMore}</span></div>` : nothing}`
            : nothing}
          ${this._pnAllDay(p.allDay, now)}
        </div>
      </div>`;
    }

    /** Tarefas do dia: what has no time, by when it must be done; the bills last. */
    _pnTasks(p, now) {
      const parts = periodsAhead(now).filter((x) => p.groups[x.id].length);
      const open = p.late.length + parts.reduce((n, x) => n + p.groups[x.id].length, 0) + p.groups.dia.length + p.contas.length;
      const routine = [p.late, p.groups.manha, p.groups.tarde, p.groups.noite, p.groups.dia].some((l) => l.some((x) => x.kind === "rotina"));
      const grp = (ic, label, right = "", cls = "") => html`<div class="wall-grp ${cls}">${icon(ic)}<span>${label}</span>${right ? html`<small>${right}</small>` : nothing}</div>`;
      const rows = (list, late = false) => repeat(list, (x) => this._pnKey(x), (x) => this._pnLine(x, now, { late }));
      // O Procurar saiu daqui e foi para o alto do painel, ao lado do Pedir algo (_pnSearchField)
      return html`<div class="panel wall-tasks ${p.late.length ? "alert" : ""}" id="tarefas-do-dia">
        ${this._panelHead("list-checks", "ok", "Tarefas do dia", open ? `${open} para fazer` : "tudo feito")}
        ${this._pnTasksBody(p, now, parts, open, routine, grp, rows)}
      </div>`;
    }

    _pnTasksBody(p, now, parts, open, routine, grp, rows) {
      return html`
        ${routine ? this._renderPartPick() : nothing}
        ${p.late.length ? html`${grp("triangle-alert", "Atrasadas", String(p.late.length), "late")}${rows(p.late, true)}` : nothing}
        ${parts.map((x) => html`${grp(x.icon, x.label, x.now ? `até ${x.end} · ${Math.round(x.left / 60000) === 1 ? "falta" : "faltam"} ${durationLabel(x.left)}` : x.span, x.now ? "cur" : "")}${rows(p.groups[x.id])}`)}
        ${p.groups.dia.length ? html`${grp("sun", "Qualquer hora", "hoje")}${rows(p.groups.dia)}` : nothing}
        ${p.contas.length
          ? html`${grp("receipt", "Contas a pagar")}${repeat(p.contas, (b) => b.id, (b) => this._pnBill(b, now))}`
          : nothing}
        ${!open ? html`<p class="empty-line all-done">${icon("circle-check")}Tudo feito hoje.</p>` : nothing}`;
    }

    _pnKey(x) {
      return `${x.kind}|${x.ref.key || `${x.ref.cal}|${x.ref.uid}|${+x.ref.start}`}`;
    }

    _pnColor(x) {
      return x.kind === "tarefa" ? colorById(TODO_COLOR) : this._colorOfEvent(x.ref);
    }

    /** The avatar of a person (a pet: the paw), in their color. */
    _pnWho(name) {
      if (!name) return nothing;
      const pet = (this._ix().people || []).some((p) => p.pet && foldText(p.name) === foldText(name));
      return html`<span class="wall-av ${pet ? "pet" : ""}" style=${colorVars(this._pColor(name), this._dark)} title=${name}>${pet ? icon("paw-print") : initial(name)}</span>`;
    }

    /**
     * One line of the panel: the time (in Depois), the icon of what it is in the color of its calendar, the title and
     * how it is, who, and its button (Tomei, Feito, the initials of who did it, Concluir). A tap on the text opens it.
     */
    _pnLine(x, now, { time = false, hero = false, soon = false, late = false, live = false } = {}) {
      const it = x.ref;
      const title = it.summary;
      let meta = [];
      let act = nothing;
      let who = "";
      let open = () => this._openIndexItem(it);
      const points = (n) => (n > 0 && this._scoreOn() ? html`<span class="pts">+${n}</span>` : nothing);
      const quick = (n, go) => this._pickWho() ? this._renderQuickWho(it.summary, n, go) : null;
      if (x.kind === "evento") {
        const cal = this._cal(it.cal);
        meta = [time || hero ? `${hero ? `${hm(it.start)} – ` : "até "}${hm(it.end)}` : `até ${hm(it.end)}`, this._timeText(it), cal && calLabel(this, cal), it.location];
        open = () => this._openEvent(it);
      } else if (x.kind === "remedio") {
        who = it.who;
        meta = [it.dose ? `Dose: ${it.dose}` : "", it.state === "atrasado" ? `atrasado${it.late_min ? ` ${it.late_min < 60 ? `${it.late_min} min` : `${Math.floor(it.late_min / 60)} h`}` : ""}` : it.state === "agora" ? "hora de tomar" : ""];
        if (!soon) act = html`<button class="dose-btn ${it.state}" aria-label=${doseName(this._doseVerb(it.who), it)} @click=${() => this._check(it, "remedio")}>${icon("check")}${this._doseVerb(it.who)}</button>`;
      } else if (x.kind === "rotina") {
        const n = partLeft(it);
        meta = [late || !x.at ? routineSub(it, now) : saysWho(it)];
        const q = quick(n, (p) => this._markDone(it, "rotina", p));
        act = q ? html`${points(n)}${q}` : html`${points(n)}${this._renderChk(it)}`;
        if (!q) who = it.who;
      } else if (x.kind === "tarefa") {
        const people = this._scoreOn() ? (this._score() || {}).participants || [] : [];
        const due = it.allDay ? "" : hm(new Date(it.due));
        meta = [it.overdue ? (it.days < 0 ? (it.days === -1 ? "venceu ontem" : `venceu há ${-it.days} dias`) : `venceu${due ? ` às ${due}` : " hoje"}`) : soon ? "" : due && !time ? `até ${due}` : "", it.listName, "ResolvIA"];
        open = () => this._openTask(it.key);
        if (!soon)
          act =
            it.points > 0 && people.length && people.length <= 3
              ? html`${points(it.points)}${this._renderQuickWho(it.summary, it.points, (p) => this._todoDone(it, true, p))}`
              : html`${points(it.points)}<button class="chk sq" @click=${() => this._todoDone(it, true)} aria-label="Concluir ${it.summary}"></button>`;
      } else if (x.kind === "manutencao") {
        meta = [it.days < -1 ? `venceu há ${-it.days} dias` : it.days === -1 ? "venceu ontem" : "é hoje", placeText(it)];
        const q = it.canMove ? quick(it.points || 0, (p) => this._maintDone(it, p)) : null;
        act = it.canMove ? (q ? html`${points(it.points)}${q}` : html`${points(it.points)}<button class="dose-btn ${it.days < 0 ? "atrasado" : "agora"}" @click=${() => this._maintDone(it)}>${icon("check")}Feito</button>`) : nothing;
        if (!q) who = it.who;
      }
      const how = soon || x.kind === "evento" || x.kind === "tarefa" ? nothing : this._renderAsRow(it);
      const sub = meta.filter(Boolean).join(" · ");
      // going on now: how much of it went by (an appointment)
      const span = live && x.kind === "evento" ? it.end - it.start : 0;
      const went = span > 0 ? Math.min(100, Math.max(0, Math.round(((now - it.start) / span) * 100))) : -1;
      return html`<div class="wall-line ${x.kind} ${late ? "late" : ""} ${soon ? "soon" : ""} ${hero || live ? "big" : ""}" style=${colorVars(this._pnColor(x), this._dark)}>
        ${time ? html`<span class="wall-t">${hm(x.at)}</span><span class="wall-dot" aria-hidden="true"></span>` : nothing}
        <span class="wall-ic" aria-hidden="true">${icon(KIND_IC[x.kind])}</span>
        <span class="wall-main"><button class="wall-tx" @click=${open}><b>${title}</b>${sub ? html`<small>${sub}</small>` : nothing}${went >= 0 ? html`<span class="wall-went" aria-hidden="true"><i style="width:${went}%"></i></span>` : nothing}</button>${who || act !== nothing ? html`<span class="wall-act">${who ? this._pnWho(who) : nothing}${act}</span>` : nothing}${how}</span>
      </div>`;
    }

    /** A bill not paid: the day, the value, Paguei (in the GerencIA, or the bill of the calendar). */
    _pnBill(b, now) {
      const d = fromYmd(b.due);
      const days = dayDiff(d, now);
      const when = b.overdue ? (days === -1 ? "venceu ontem" : days < 0 ? `venceu há ${-days} dias` : "venceu") : days === 0 ? "vence hoje" : days === 1 ? "vence amanhã" : `vence em ${days} dias`;
      const money = b.value != null ? new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL" }).format(b.value) : "";
      return html`<div class="wall-line conta ${b.overdue ? "late" : ""}" style=${colorVars(colorById("ouro"), this._dark)}>
        <span class="wall-ic wall-due ${days <= 0 ? "today" : ""}" aria-hidden="true"><b>${d.getDate()}</b></span>
        <button class="wall-tx" @click=${() => (b.source === "gerencia" ? this._openSheet("bill", { b }) : this._openIndexItem(b.item))}><b>${b.title}${money ? ` · ${money}` : ""}</b><small>${[when, payTxt(b.plan, now), b.more ? `e mais ${plural(b.more, "atrasada", "atrasadas")}` : "", b.source === "gerencia" ? "GerencIA" : b.sub].filter(Boolean).join(" · ")}</small></button>
        <button class="dose-btn ${b.overdue ? "atrasado" : days === 0 ? "agora" : ""}" ?disabled=${b.busy} @click=${() => this._pay(b)}>${icon("check")}Paguei</button>
      </div>`;
    }
  };
