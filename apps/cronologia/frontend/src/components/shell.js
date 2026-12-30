// A moldura do app: a barra de baixo, a lateral com o mês, o alto da tela, a marca e os avisos. Mixed into <cronologia-app>.
import { html, nothing } from "../../vendor/lit-all.min.js";
import { eventsOfDay } from "../core/events.js";
import { plural, cap, WEEKDAYS_SHORT, MONTHS, ymd, fromYmd, startOfDay, addDays, addMonths, sameDay, startOfWeek, dayName } from "../helpers/util.js";
import { icon } from "../helpers/icon.js";
import { SHORT_SIDE, local } from "../core/keys.js";
import { ShellBase } from "../shared/shell.js";
import { sheetIc } from "../core/labels.js";

// An icon on every title (of each screen, each window, each option and each field), every
// section folds with a tap on its heading and each field of choices of a window with a tap on its title (the device
// keeps the closed ones)
const PAGE_IC = { Hoje: "clock-3", Agora: "clock-3", Recompensas: "trophy", "Pontuação": "award", Rotinas: "repeat", "Gráficos": "chart-column", "Relatório": "clipboard-list", Mais: "ellipsis", "Calendários": "layers", "Calendário": "calendar-days", Avisos: "bell-ring", "Férias": "plane", "Família": "users", "Configurações": "settings-2", Sobre: "info" };

export const ShellMixin = (Base) => class extends ShellBase(Base) {
  _storesSide(short) {
    local.set(SHORT_SIDE, short);
  }
  _sheetIc(title) {
    return sheetIc(title);
  }
  _confirmExtra() {
    return this._renderPrepDelete();
  }

  /**
   * Em Mais › Rotinas, o + cria uma rotina; em Mais › Pessoas e férias, uma pessoa ou um pet; em Mais › Pontos e deméritos, um demérito; no resto, o
   * Adicionar.
   */
  _addHere(view) {
    if (this._inRoutines(view)) return this._openKindForm({ kind: "rotina" });
    if (this._inPeople(view)) return this._openPerson({ fromAvisos: true });
    if (this._inDemerits(view)) return this._openDemeritForm();
    return this._openForm({ date: view.name === "calendar" ? this._cursor : null });
  }

  /** O que o _addHere cria na tela (o title do Adicionar do alto e do + da barra). */
  _addName(view) {
    return this._inRoutines(view) ? "Nova rotina" : this._inPeople(view) ? "Nova pessoa ou pet" : this._inDemerits(view) ? "Novo demérito" : "Adicionar";
  }

  /**
   * O nome do botão (o aria-label) começa sempre por Adicionar, como o addButton do CorrerIA: «Adicionar: nova rotina» quando cria uma coisa
   * só; o formulário com os tipos, só «Adicionar».
   */
  _addButtonLabel(view) {
    const n = this._addName(view);
    return n === "Adicionar" ? n : `Adicionar: ${n.toLowerCase()}`;
  }

  _renderNav(view) {
    const on = (name) => view.name === name;
    const badge = this._nowAttention();
    const tab = (name, path, label, ic, n = 0) => html`<button class="tab ${on(name) ? "on" : ""}" @click=${() => this._goTab(path)} aria-label=${n ? `${label}: ${n} ${n === 1 ? "item precisa" : "itens precisam"} de atenção` : label}>${icon(ic)}<span>${label}</span>${n ? html`<span class="badge">${n > 99 ? "99+" : n}</span>` : nothing}</button>`;
    return html`<nav>
      <div class="tabs">
        ${tab("now", "", "Agora", "clock", badge)} ${tab("calendar", "/calendario", "Calendário", "calendar-days")}
        <button class="tab fab" @click=${() => this._addHere(view)} aria-label=${this._addButtonLabel(view)} title=${this._addName(view)}>
          <span class="pill">${icon("plus")}</span>
        </button>
        ${tab(...this._fourthTab())} ${tab("more", "/mais", "Mais", "ellipsis")}
      </div>
    </nav>`;
  }

  _renderSide(view) {
    const on = (name) => view.name === name;
    const badge = this._nowAttention();
    // O data-caminho do new-tab.js: .side-badge no Agora
    const item = (name, path, label, ic, n = 0) => html`<button class="side-link" data-caminho=${path || "/"} aria-current=${on(name) ? "page" : "false"} @click=${() => this._goTab(path)} title=${this._ladoCurto ? label : nothing}>${icon(ic)}<span>${label}</span>${n ? html`<span class="side-badge" aria-label="${n} ${n === 1 ? "item precisa" : "itens precisam"} de atenção">${n > 99 ? "99+" : n}</span>` : nothing}</button>`;
    // Embaixo do mês, nada (até a 1.158.0, os Remédios; antes, os Calendários)
    return html`<aside class="side" aria-label="Navegação">
      <div class="side-upper">${this._brand("side-brand", this._ladoCurto)}${this._foldsSide()}</div>
      <div class="side-nav">
        ${item("now", "", "Agora", "clock", badge)}
        ${item("calendar", "/calendario", "Calendário", "calendar-days")}
        ${this._scoreOn() ? item("routines", "/rotinas", "Rotinas", "repeat") : nothing}
        ${item(...this._fourthTab())}
        ${item("graficos", "/graficos", "Gráficos", "chart-column")}
        ${item("relatorio", "/relatorio", "Relatório", "clipboard-list")}
        ${item("more", "/mais", "Mais", "ellipsis")}
      </div>
      ${this._renderSideMonth(view)}
      <apps-do-site></apps-do-site>
      <div class="side-foot">CronologIA${this._version ? ` ${this._version}` : ""}</div>
    </aside>`;
  }

  /** The small month of the sidebar: a tap opens that day in the Calendário. */
  _renderSideMonth(view) {
    const now = new Date(this._now);
    const base = this._sideMonth || this._cursor;
    const first = new Date(base.getFullYear(), base.getMonth(), 1);
    const ws = this._app("week_start", 1);
    const start = startOfWeek(first, ws);
    const weeks = addDays(start, 35).getMonth() === first.getMonth() ? 6 : 5;
    const days = Array.from({ length: weeks * 7 }, (_, i) => addDays(start, i));
    const sel = view.name === "calendar" ? this._cursor : null;
    // O dia verde com tudo feito, vermelho com algo para trás, as férias e as cores do que há no dia, como no Mês
    const events = this._events(start, addDays(start, weeks * 7));
    const move = (n) => {
      this._sideMonth = addMonths(first, n);
      this.requestUpdate();
    };
    // O Hoje, só longe de hoje (outro mês à vista ou outro dia escolhido); volta o mês e o Calendário para hoje, como o Hoje do Calendário
    const far = first.getMonth() !== now.getMonth() || first.getFullYear() !== now.getFullYear() || !sameDay(this._cursor, now);
    const today = () => {
      this._sideMonth = null;
      this._cursor = startOfDay(now);
      this._scrollWeek = true;
      this.requestUpdate();
    };
    // a auditoria UX de 9/12: o mês é uma parada só do Tab, no dia que tinha o foco, senão no escolhido, em hoje ou no dia 1; as setas andam entre
    // os dias (o keyboard-keys.js, pelo role=group)
    const inMonth = (x) => x && days.some((y) => sameDay(y, x));
    const runs = [this._smFoco, sel, now].find(inMonth) || first;
    return html`<div class="side-month">
      <div class="sm-head">
        <b>${cap(MONTHS[first.getMonth()])}${first.getFullYear() !== now.getFullYear() ? ` ${first.getFullYear()}` : ""}</b>
        ${far ? html`<button class="sm-today" aria-label="Voltar para hoje" @click=${today}>${icon("sun")}<span>Hoje</span></button>` : nothing}
        <button class="icon-btn mini" aria-label="Mês anterior" @click=${() => move(-1)}>${icon("chevron-left")}</button>
        <button class="icon-btn mini" aria-label="Próximo mês" @click=${() => move(1)}>${icon("chevron-right")}</button>
      </div>
      <div class="sm-grid" role="group" aria-label="Dias de ${MONTHS[first.getMonth()]}" @focusin=${(e) => this._smFocused(e)}>
        ${[0, 1, 2, 3, 4, 5, 6].map((i) => html`<span class="sm-wd">${WEEKDAYS_SHORT[(i + ws) % 7].slice(0, 1).toUpperCase()}</span>`)}
        ${days.map(
          (d) => {
            const list = eventsOfDay(events, d);
            const st = this._dayState(list, d, now);
            const away = this._awayDay(d);
            const colors = [...new Set(list.map((e) => this._colorOfEvent(e).fill))].slice(0, 3);
            return html`<button tabindex=${sameDay(d, runs) ? "0" : "-1"} data-dia=${ymd(d)} class="sm-day ${d.getMonth() !== first.getMonth() ? "out" : ""} ${sameDay(d, now) ? "today" : ""} ${sel && sameDay(d, sel) ? "sel" : ""} ${away ? "away" : ""} ${st}" aria-label="${dayName(d, now)}${away ? " (férias)" : ""}: ${plural(list.length, "compromisso", "compromissos")}${st === "all-done" ? ", tudo feito" : st === "left" ? ", algo ficou para trás" : ""}" aria-pressed=${sel && sameDay(d, sel) ? "true" : "false"} aria-current=${sameDay(d, now) ? "date" : "false"} @click=${() => {
              this._sideMonth = null;
              this._openDay(d);
            }}><span class="num">${d.getDate()}</span><span class="dots">${colors.map((c) => html`<i style="background:${c}"></i>`)}</span></button>`;
          },
        )}
      </div>
    </div>`;
  }

  /** O dia do mês da barra que recebeu o foco fica com a parada do Tab (o tabindex 0), a mesma depois de desenhar de novo. */
  _smFocused(e) {
    const b = e.target && e.target.closest ? e.target.closest(".sm-day") : null;
    if (!b || !b.dataset.dia) return;
    const d = fromYmd(b.dataset.dia);
    if (this._smFoco && sameDay(this._smFoco, d)) return;
    this._smFoco = d;
    this.requestUpdate();
  }

  /** The top of every screen; up: the "‹ Mais" link of the screens of Mais, back to the menu. */
  /** ola: sem o «Olá, Davi» onde a folhinha do Agora já diz «Bom dia, Davi». */
  _renderHead(title, status, extra = nothing, up = false, hello = true) {
    const name = hello ? this._userName() : "";
    // Nada embaixo do título; sem conexão, quem diz é a faixa do alto (a .offline)
    return html`<header class="brand-head">
      <div class="head-row"><p class="eyebrow">${this._brand("brand")}${name ? html`<span class="greeting"><span class="sep"> · </span>Olá, ${name}</span>` : ""}</p>${this._renderChatBtn()}${this._renderMicBtn()}${this._renderTopActs()}</div>
      ${up ? html`<button class="uplink" @click=${() => this._goMenu()}>${icon("chevron-left")}<span>Mais</span></button>` : nothing}
      ${this._withFullBtn(html`<h1 class="page-title">${PAGE_IC[title] ? html`<span class="more-ic page-ic" aria-hidden="true">${icon(PAGE_IC[title])}</span>` : nothing}${title}</h1>`)}
      ${extra}
    </header>${title === "Agora" ? this._cardData() : nothing}`;
  }

  /** Computador: the actions at the top right (Conversar, Falar, Adicionar). Sem o Ler com IA, que fica nos quadrinhos do Novo › Evento. */
  _renderTopActs() {
    const onCal = this._view().name === "calendar";
    return html`<div class="top-acts">
      ${this._renderChatBtn()}${this._renderMicBtn()}
      ${'' /* O do alto sabe onde está, como o + da barra (_addHere): o dia do Calendário, a rotina nas Rotinas */}
      ${this._fullTopBtn()}
      <button class="btn new-button sm" aria-label=${this._addButtonLabel(this._view())} title=${this._addName(this._view())} @click=${() => (onCal ? this._openForm({ date: this._cursor }) : this._addHere(this._view()))}>${icon("plus")}Adicionar</button>
    </div>`;
  }
};
