// Agora: a primeira tela, com os cartões de hoje, e a ordem deles. Mixed into <cronologia-app>.
import { html, nothing } from "../../../vendor/lit-all.min.js";
import { beginning } from "../../shared/first-steps.js";
import { eventsOfDay, atSameStart } from "../../core/events.js";
import { NOW_CARDS, nowOrder } from "../../../../rootfs/app/services/kinds.js";
import { nowQueue } from "./now-summary.js";
import { dialogOrder, noCards } from "../../components/card-order-window.js";
import { colorVars, plural, cap, hm, startOfDay, addDays, dayDiff, dateLong, dateShort, untilLabel, durationLabel } from "../../helpers/util.js";
import { icon } from "../../helpers/icon.js";
import { isShowOnly } from "../routines/labels.js";
import { NowOrderBase } from "../../shared/now-order.js";

export const NowScreen = (Base) => class extends NowOrderBase(Base) {
  _nowCards() {
    return NOW_CARDS;
  }
  _applyNowOrder(stored) {
    return nowOrder(stored);
  }

  // ---------- Agora

  _renderNow() {
    const now = new Date(this._now);
    const today = startOfDay(now);
    // Doses, chores, bills and maintenance have their own panels: the agenda shows appointments.
    // Agora is today: the days ahead are in the Calendário
    const events = this._events(addDays(today, -1), addDays(today, 2)).filter((e) => !e.kind && !e.todo);
    const loading = this._store.loading(addDays(today, -1), addDays(today, 2));
    const lateMeds = this._ix().meds.filter((m) => m.state === "atrasado");
    const todays = eventsOfDay(events, today);
    // Very long timed events (a 15-hour giveaway…) read like all-day ones: chips, not "Agora".
    const long = (e) => e.end - e.start >= 12 * 3600000;
    // the all-day ones marked Feito leave Agora (the Calendário has them, done)
    const allDay = todays.filter((e) => (e.allDay || long(e)) && !this._checkOf(e));
    const timed = todays.filter((e) => !e.allDay && !long(e));
    // one already marked Feito is not "Agora" or "A seguir" any more
    const current = timed.filter((e) => e.start <= now && e.end > now && !this._checkOf(e)).sort((a, b) => b.start - a.start);
    // A seguir: only what is still ahead today (tomorrow's are in the Calendário)
    const tomorrow = addDays(today, 1);
    const upcoming = events.filter((e) => !e.allDay && e.start > now && e.start < tomorrow && !long(e) && !this._checkOf(e)).sort((a, b) => a.start - b.start);
    const next = upcoming[0];
    // Every appointment that starts at the same time as the next one, from all the calendars
    const nexts = atSameStart(upcoming);
    const cals = this._visible();
    if (!this._cals().length) return this._renderNoCalendars();
    // A casa nova, só com o «Vamos começar»
    if (this._newHome(today)) {
      // na Tela cheia, o alto é o do painel: sem a classe dele, o Procurar e o Pedir algo ficavam sem o desenho
      return html`<section class="page ${this._fullOn() ? "full-page wall-panel" : ""}">${this._renderHead("Agora", { text: cap(dateLong(now)) }, nothing, false, false)}${beginning("Cadastre a primeira rotina da casa ou o primeiro compromisso.", [
        ["plus", "Nova rotina", () => this._openKindForm({ kind: "rotina" }), "new-button"],
        ["calendar-plus", "Novo compromisso", () => this._openForm({ date: today })],
        ...(this._manages() ? [["upload", "Importar backup", () => this._go("/config/dados")]] : []),
      ])}</section>`;
    }
    // the ones marked Feito don't count: "1 evento hoje" is what is still to do
    // nem o que é só para ver (o que sai no OdisseIA e os jogos do time)
    const openToday = todays.filter((e) => !this._checkOf(e) && !isShowOnly(e));
    const openTimed = timed.filter((e) => !this._checkOf(e) && !isShowOnly(e));
    const left = openTimed.filter((e) => e.end > now).length;
    const dayText = this._awayNow() ? "de férias" : !todays.some((e) => !isShowOnly(e)) ? "nada hoje" : !openToday.length ? "tudo feito hoje" : `${plural(openToday.length, "compromisso", "compromissos")} hoje${left && left < openTimed.length ? ` · ${left} pela frente` : ""}`;
    const status = lateMeds.length
      ? { text: `${cap(dateLong(now))} · ${lateMeds.length === 1 ? `${lateMeds[0].summary} atrasado` : `${lateMeds.length} remédios atrasados`}`, tone: "late" }
      : { text: `${cap(dateLong(now))} · ${dayText}` };
    let hero;
    let heroEv = null;
    if (current.length) {
      heroEv = current[0];
      const e = current[0];
      const cal = this._cal(e.cal);
      hero = this._ticket(e, {
        label: "Agora",
        pill: `termina ${untilLabel(e.end - now)}`,
        when: html`<b>${hm(e.start)}</b> – <b>${hm(e.end)}</b> · ${durationLabel(e.end - e.start)}${this._renderTime(e, " · ")}`,
        stub: next ? html`<span class="tk-next">Depois <b>${hm(next.start)}</b> ${nexts.map((x) => x.summary).join(", ")}</span>` : html`<span class="dot"></span><span>${[cal && this._calLabel(cal), e.location].filter(Boolean).join(" · ")}</span>`,
        now,
        live: true,
      });
    } else if (nexts.length > 1) {
      heroEv = next;
      hero = this._ticketMany(nexts, { label: "A seguir", pill: untilLabel(next.start - now), now });
    } else if (next) {
      heroEv = next;
      const cal = this._cal(next.cal);
      hero = this._ticket(next, {
        label: "A seguir",
        pill: untilLabel(next.start - now),
        when: html`<b>${hm(next.start)}</b> – ${hm(next.end)} · hoje${this._renderTime(next, " · ")}`,
        stub: html`<span class="dot"></span><span>${[cal && this._calLabel(cal), next.location].filter(Boolean).join(" · ")}</span>`,
        now,
      });
    }
    // the only appointment of today is already the "Agora"/"A seguir" card: no second copy below it;
    // and nothing more today (all past or done): no Hoje card (the Calendário has the day)
    const sameAsHero = (heroEv && timed.length === 1 && timed[0] === heroEv) || !timed.some((e) => e.end > now && !this._checkOf(e));
    const shownAllDay = this._showAllDay || allDay.length <= 3 ? allDay : allDay.slice(0, 2);
    const nowLine = html`<div class="now-line"><span>${hm(now)}</span></div>`;
    let lineDone = false;
    // All of today's doses taken: the card leaves Agora (the calendar has them, done). It stays put
    // right after the last Tomei here, until you leave Agora, so it doesn't vanish from under the finger.
    const meds = this._ix().meds || [];
    const medsDone = meds.length > 0 && meds.every((m) => m.taken) && !this._medsHold && !this._runningOut().length;
    const hidden = !cals.length ? html`<div class="hint-card">${icon("eye-off")}<span>Todos os calendários estão ocultos.</span><button class="text-btn" @click=${() => this._go("/mais/calendarios")}>${icon("eye")}Mostrar</button></div>` : nothing;
    html`${medsDone ? nothing : this._renderMedsPanel()} ${this._renderBillsPanel()}`;
    // the all-day ones (a hotel stay, a birthday) live in the Hoje card, under its title, with when they end
    const untilOf = (e) => {
      const last = addDays(new Date(e.end), e.allDay ? -1 : 0);
      return e.end - e.start > 86400000 && dayDiff(last, today) >= 1 ? ` · até ${dateShort(last, now)}` : "";
    };
    const allDayPart = allDay.length
      ? html`<div class="allday" aria-label="O dia todo">
          ${shownAllDay.map((e) => html`<button class="ad-chip" style=${colorVars(this._colorOfEvent(e), this._dark)} @click=${() => this._openEvent(e)}><span class="dot"></span><span>${e.summary}<small>${untilOf(e)}</small></span></button>`)}
          ${allDay.length > shownAllDay.length ? html`<button class="ad-chip more" @click=${() => ((this._showAllDay = true), this.requestUpdate())}>${icon("chevron-down")}<span>+${allDay.length - shownAllDay.length} o dia todo</span></button>` : nothing}
        </div>`
      : nothing;
    // the Hoje card: not when the only appointment is the one of Agora or A seguir, nor with nothing more today
    const dayShown = !(sameAsHero && !allDay.length);
    // for Ordem dos cartões: which of the two have something now
    this._nowShown = { now: !!hero, day: dayShown };
    const dayPart = html`${!dayShown
        ? nothing
        : html`<div class="panel agenda">
        ${this._panelHead("calendar-days", "accent", `Hoje · ${dateShort(now, now)}`)}
        ${allDayPart}
        ${sameAsHero
          ? hero
            ? nothing
            : html`<p class="empty-line">${loading ? "Carregando…" : timed.length ? "Nada mais com horário hoje." : "Nenhum horário marcado hoje."}</p>`
          : html`${timed.length
              ? timed.map((e) => {
                  const line = !lineDone && e.start > now ? ((lineDone = true), nowLine) : nothing;
                  return html`${line}${this._renderRow(e, today)}`;
                })
              : html`<p class="empty-line">${loading ? "Carregando…" : "Nenhum horário marcado hoje."}</p>`}
            ${timed.length && !lineDone && timed[timed.length - 1].end <= now ? nowLine : nothing}`}
        <button class="add-line" @click=${() => this._openForm({ date: today })}>${icon("plus")}Compromisso hoje</button>
      </div>`}`;
    // the cards in the order of the person (Ordem dos cartões, at the end of Agora)
    const parts = {
      away: this._renderAwayBanner(),
      // O Abrir tudo e o Fechar tudo dos cartões que fecham, na linha da busca, à direita do Procurar
      search: html`<div class="search-line now-search">${this._renderNowSearch()}<button type="button" class="fold-all-button" data-cabecas=".panel.fold > .fold-head" data-escopo=".page" data-min="1" hidden></button></div> ${hidden}`,
      meds: medsDone ? nothing : this._renderMedsPanel(),
      bills: this._renderBillsPanel(),
      // Tela cheia: without the Avisos do GerencIA
      gavisos: this._fullOn() ? nothing : this._renderGerenciaNotices(),
      now: hero || nothing,
      day: dayShown ? dayPart : nothing,
      contagem: this._renderCountNow(),
      diarista: this._renderCleaner(),
      vacinas: this._renderVaccinesNow(),
      medidas: this._renderMeasuresNow(),
      documentos: this._renderDocumentsNow(),
      preparos: this._renderPrepsNow(),
      noite: this._renderNight(),
      memoria: this._renderMemoryPanel(),
      home: this._renderHomePanel(),
      todos: this._renderTodosPanel(),
    };
    // Sem os cartões que a pessoa escondeu na Ordem dos cartões (a chave Mostrar)
    const concealedOnes = this._nowHidden();
    const order = this._nowOrder().filter((id) => !concealedOnes.has(id));
    const pick = (ids) => order.filter((id) => ids.includes(id)).map((id) => parts[id]);
    const has = (x) => x != null && x !== nothing && x !== "";
    // Escondeu todos os que apareceriam agora (a Busca não conta): a frase no lugar deles
    const full = (id) => id !== "search" && has(parts[id]);
    const empty = !order.some(full) && [...concealedOnes].some(full) ? noCards() : nothing;
    const orderBtn = html`<button class="add-line now-order" @click=${() => this._openSheet("nowcards")}>${icon("sliders-horizontal")}Ordem dos cartões</button>`;
    // Tela cheia with a sheet of the MemorIA now: the sheet, whole and big, on one side (on the phone, first), and the other cards on the other, in
    // the order of the person
    const memoFull = this._fullOn() ? this._renderMemoryPanel(true) : nothing;
    // For the CorrerIA (_recurringsHave). _folhaTem, never _memoHas, the method of memoria-card.js (written over, the next render broke in _renderMemoBtn
    // and the app stayed in «Abrindo a agenda…")
    this._folhaTem = memoFull !== nothing;
    // Tela cheia: the placar, at the top of the side of the cards (Mais › Recompensas › Na tela cheia da Agora) (fora do CorrerIA, embaixo do
    // Depois; O completo, com o duelo, como na Agora; os nove blocos do CorrerIA ficam com o compacto deles, no wall-panel.js)
    const scoreboard = this._renderScoreboardNow();
    // The Tela cheia is the panel of the house (wall-panel.js): A seguir and Depois, Tarefas do dia and the placar, the sheet of the MemorIA
    if (this._fullOn()) return this._renderPanel({ head: this._renderHead("Hoje", status), events, memo: memoFull, top: html`${this._renderWeatherNotices()}${this._renderAwayLeft()}${parts.away}${this._renderCountPanel()}`, placar: scoreboard });
    // Computador, like the InventarIA: the day on the left (next appointment, Hoje, tasks), doses, bills
    // and the house on the right, each column in the order of the person. Phone: one column, in that order.
    if (this._desk) {
      // Uma coluna vazia sai, e a outra fica na largura toda (.now-grid.solo), com as doses em duas colunas: os cartões numa grade só, na ordem da
      // pessoa, em mosaico (_mosaic): cada um entra na coluna mais curta; a Rotina da casa na largura toda, com as rotinas em duas colunas. Um
      // cartão só: na largura toda (.solo), com a lista em duas colunas. A folhinha e o Resumo; No alto da grade dos cartões (nowQueue), com o
      // Procurar numa linha só dele em cima
      const { fila: queue, solo } = nowQueue(order.filter((id) => id !== "away" && id !== "search" && has(parts[id])));
      return html`<section class="page now-page">
        ${this._renderHead("Agora", status, nothing, false, false)}
        ${this._renderFromBefore()}
        ${this._renderWeatherNotices()}${this._renderAwayLeft()}
        ${pick(["away", "search"])}
        <div class="now-grid ${solo ? "solo" : ""}">${this._renderNowHero(now)}${this._renderNowSummary(now, { current: current[0] || null, next: next || null })}${queue.map((id) => parts[id])}</div>
        ${empty}
        ${orderBtn}
      </section>`;
    }
    return html`<section class="page">
      ${this._renderHead("Agora", status, nothing, false, false)}
      ${this._renderFromBefore()}
      ${this._renderWeatherNotices()}${this._renderAwayLeft()}
      ${this._renderNowHero(now)}
      ${scoreboard}
      ${order.map((id) => parts[id])}
      ${empty}
      ${orderBtn}
    </section>`;
  }

  // ------------------------------------------------------------ Agora › Ordem dos cartões Each person their own order (app.now_order, by the person
  // of the user; a device without one: ""). Every card is in the list, also the ones with nothing now or with the integration off: the order holds
  // when they come back.
  _nowKey() {
    return (this._user && (this._user.person || this._user.name)) || "";
  }
  _renderNowCardsSheet() {
    const ids = this._nowOrder();
    const off = (flag) => this._app(flag, false) !== true;
    const shown = this._nowShown || {};
    const meta = {
      away: ["plane", "Ninguém em casa", () => (this._renderAwayBanner() === nothing ? "Só com dias marcados" : "")],
      search: ["search", "Busca", () => ""],
      meds: ["pill", "Remédios de hoje", () => (this._renderMedsPanel() === nothing ? "Sem nada agora" : "")],
      bills: ["receipt", "Contas do GerencIA", () => (off("gerencia_on") ? "Integração desligada" : this._renderBillsPanel() === nothing ? "Sem nada agora" : "")],
      gavisos: ["triangle-alert", "Avisos do GerencIA", () => (off("gerencia_on") ? "Integração desligada" : this._renderGerenciaNotices() === nothing ? "Sem nada agora" : "")],
      now: ["clock", "Agora ou a seguir", () => (shown.now === false ? "Sem nada agora" : "")],
      day: ["calendar-days", "Hoje", () => (shown.day === false ? "Nada mais hoje" : "")],
      contagem: ["hourglass", "Contando os dias", () => (this._renderCountNow() === nothing ? "Só com um compromisso contando" : "")],
      diarista: ["spray-can", "Dia da diarista", () => (this._renderCleaner() === nothing ? "Só na véspera e no dia" : "")],
      vacinas: ["syringe", "Vacinas", () => (this._renderVaccinesNow() === nothing ? "Só quando falta alguma" : "")],
      medidas: ["activity", "Peso, pressão e febre", () => ""],
      documentos: ["id-card", "Documentos que vencem", () => (this._renderDocumentsNow() === nothing ? "Só quando um está para vencer" : "")],
      preparos: ["list-checks", "Preparativos", () => (this._renderPrepsNow() === nothing ? "Só quando um compromisso sai da agenda" : "")],
      noite: ["moon", "A noite", () => (this._renderNight() === nothing ? "Sem nada agora" : "")],
      memoria: ["book-open", "MemorIA", () => (off("memoria_on") ? "Integração desligada" : this._renderMemoryPanel() === nothing ? "Sem nada agora" : "")],
      home: ["spray-can", "Rotina da casa", () => (this._renderHomePanel() === nothing ? "Sem nada agora" : "")],
      todos: ["list-checks", "Tarefas do ResolvIA", () => (off("resolvia_on") ? "Integração desligada" : this._renderTodosPanel() === nothing ? "Sem nada agora" : "")],
    };
    // A mesma janela dos Gráficos (card-order-window.js). A chave Mostrar; o escondido fica apagado, sem a frase de baixo (que é só dos ligados); o
    // Voltar à ordem de sempre volta só a ordem
    const hidden = this._nowHidden();
    // Com a opção desligada, o cartão não entra na janela (e guarda o lugar dele na ordem)
    const shows = (id) => (id === "diarista" ? this._cleanerOptions().on : id === "vacinas" ? this._vacOptions().on : id === "medidas" ? this._medOptions().on : id === "documentos" ? this._docOptions().on : id === "preparos" ? this._prepIx().on : id === "contagem" ? this._countdownOn() : id !== "noite" || this._sleepOn());
    return dialogOrder(this, icon, {
      note: "A ordem do Agora e quais cartões aparecem, só para você.",
      rows: ids.filter(shows).map((id) => ({ id, ic: meta[id][0], name: meta[id][1], sub: hidden.has(id) ? "" : meta[id][2](), off: hidden.has(id) })),
      drop: (id, to) => this._dropNowCard(id, to),
      reset: ids.join() !== NOW_CARDS.join() ? () => this._saveNowOrder(null) : null,
      show: (id, on) => this._showNowCard(id, on),
    });
  }

  /** The box of Agora (like the InventarIA and the ResolvIA): the first letter opens the search with it. */
  _renderNowSearch() {
    return html`<form class="search-box home-search" role="search" @submit=${(e) => {
      e.preventDefault();
      this._toSearch(e.target.q.value.trim());
    }}>
      ${icon("search")}
      <input type="search" name="q" placeholder="Procurar" aria-label="Procurar nos compromissos" autocomplete="off" enterkeyhint="search" @input=${(e) => {
        if (!e.target.value.trim()) return;
        const v = e.target.value;
        e.target.value = "";
        this._toSearch(v);
      }} />
      <kbd>/</kbd>
    </form>`;
  }

  /** Nada cadastrado e nenhum evento, do mês passado aos próximos dois: quem já usa o app num dia vazio não vê o começo. */
  _newHome(today) {
    if (this._dataFailedToOpen() || (this._ix().catalog || []).length) return false;
    const [src, until] = [addDays(today, -30), addDays(today, 60)];
    return !this._events(src, until).length && !this._store.loading(src, until);
  }

  /**
   * App recém-instalado e os calendários já com rotinas dele (de_antes, do servidor: services/calendar-index.js): o backup traz de volta o resto. Some no
   * Restaurar, no Agora não (para a casa toda) e quando alguém marca o primeiro Feito.
   */
  _renderFromBefore() {
    if (this._app("de_antes", null) !== "tinha" || !this._manages()) return nothing;
    return beginning("Os calendários já têm rotinas do CronologIA. Um backup traz de volta as marcações, os pontos e as configurações.", [
      ["archive-restore", "Restaurar um backup", () => this._openBackups(), "primary"],
      ["x", "Agora não", () => this._saveAppPrefs({ de_antes: null })],
    ]);
  }

  _renderNoCalendars() {
    return html`<section class="page">
      ${this._renderHead("Agora", { text: "Nenhum calendário no Home Assistant", tone: "off" })}
      ${beginning("O CronologIA mostra os calendários do Home Assistant. Adicione o primeiro.")}
      ${this._renderAddCalendars()}
    </section>`;
  }
};
