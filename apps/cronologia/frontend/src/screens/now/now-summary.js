// Agora › a folhinha e o Resumo. A folhinha, o calendário de mesa da casa: a faixa do mês e do ano na cor do app, com as duas argolas; a folha do
// dia (o número grande e o dia da semana) e, ao lado, o olá e o que ainda falta hoje; sem nada, o carimbo EM DIA; embaixo, as folhas dos próximos
// dias. No computador, ao lado dela, o cartão Resumo (o _renderHomeFacts do ResolvIA): uma linha por assunto, que leva ao cartão dele; os dois ficam
// no alto da grade dos cartões (nowQueue). Na Tela cheia, nada disso. Mixed into <cronologia-app>.
import { html, nothing, unsafeSVG, css } from "../../../vendor/lit-all.min.js";
import { ICONS } from "../../helpers/icons.js";
import { greeting, plural, ymd, hm, startOfDay, fromYmd, dayLabel, MONTHS, WEEKDAYS, cap } from "../../helpers/util.js";
import { formatMoney } from "../../../../rootfs/app/services/kinds.js";
import { routineLate } from "../routines/labels.js";
import { upcoming } from "../../../../rootfs/app/shared/holidays.js";

const icon = (name, cls = "") =>
  html`<svg class="i ${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${unsafeSVG(ICONS[name] || ICONS.calendar)}</svg>`;

/** Até 2 nomes, «e mais N» depois. */
export const names = (itemList) => (itemList.length > 2 ? `${itemList.slice(0, 2).join(", ")} e mais ${itemList.length - 2}` : itemList.join(", "));

/** Os cartões do Agora que ocupam a largura toda no computador (styles.js, .now-grid); os outros, meia largura. */
const WIDE_CARDS = new Set(["gavisos", "home", "todos"]);

/**
 * Os cartões do Agora no computador, na grade em que a folhinha e o Resumo são os dois primeiros. A ordem é a da pessoa, com o primeiro grupo de
 * meia largura antes dos largos que vinham na frente dele: ele começa embaixo da folhinha. solo: um só de meia largura fica na largura toda, e a
 * folhinha e o Resumo, com a mesma altura.
 */
export function nowQueue(ids) {
  const halfHour = (id) => !WIDE_CARDS.has(id);
  if (ids.filter(halfHour).length < 2) return { fila: ids, solo: true };
  const src = ids.findIndex(halfHour);
  let until = src;
  while (until < ids.length && halfHour(ids[until])) until++;
  return { fila: [...ids.slice(src, until), ...ids.slice(0, src), ...ids.slice(until)], solo: false };
}

/**
 * O que ainda falta hoje, de quem olha: as doses não tomadas (as puladas não contam), as rotinas não feitas e as tarefas
 * com prazo hoje ou atrasadas (nas férias, a casa e as tarefas descansam), e as contas que vencem hoje ou já venceram.
 */
export function todayRemaining(c, now) {
  const ix = c._ix();
  const away = c._awayNow();
  const meds = (ix.meds || []).filter((m) => m.state !== "pulado");
  const medsMissing = meds.filter((m) => !m.taken);
  const labelText = away ? [] : ix.routines || [];
  const labelMissing = labelText.filter((r) => !r.done);
  const allItems = away ? [] : c._all().items.filter((t) => !t.done && !t.undated && (t.overdue || t.days === 0));
  const today = ymd(startOfDay(now));
  const openOnes = c._billsList().filter((b) => !b.paid);
  const accounts = openOnes.filter((b) => b.overdue || b.due <= today);
  const overdue = [
    ...medsMissing.filter((m) => m.state === "atrasado").map((m) => ({ nome: m.summary, card: "remedios-hoje" })),
    ...labelMissing.filter((r) => routineLate(r, now)).map((r) => ({ nome: r.summary, card: "casa" })),
    ...allItems.filter((t) => t.overdue).map((t) => ({ nome: t.summary, card: "tarefas" })),
    ...accounts.filter((b) => b.overdue).map((b) => ({ nome: b.title, card: "contas" })),
  ];
  const runningOut = c._runningOut().filter((e) => !e.na_lista); // Não é de hoje, mas pede uma compra
  return { meds, medsFalta: medsMissing, rot: labelText, rotFalta: labelMissing, todos: allItems, abertas: openOnes, contas: accounts, atrasados: overdue, acabando: runningOut, total: medsMissing.length + labelMissing.length + allItems.length + accounts.length };
}

export const NowSummaryMixin = (Base) =>
  class extends Base {
    /** Na folhinha, o feriado de hoje ou o próximo, em até 7 dias, com o nome; sem nenhum, nada. */
    _holidayCalendar(now) {
      if (this._app("feriados", true) === false) return nothing; // Opções › Feriados desligado
      const today = ymd(startOfDay(now));
      const f = upcoming(today, 1)[0];
      if (!f || (fromYmd(f.data) - startOfDay(now)) / 86400000 > 7) return nothing;
      const when = f.data === today ? "Hoje é feriado" : `Feriado ${dayLabel(fromYmd(f.data), now, { long: false, cap: false })}`;
      return html`<div class="fl-holiday">${icon("party-popper")}<span>${when}: ${f.nome}</span></div>`;
    }

    /** A folhinha do alto do Agora; antes de o índice chegar, nada (senão diria «em dia» à toa). */
    _renderNowHero(now) {
      if (!this._home) return nothing;
      const f = todayRemaining(this, now);
      const bits = [
        f.medsFalta.length ? plural(f.medsFalta.length, "remédio", "remédios") : "",
        f.rotFalta.length ? plural(f.rotFalta.length, "rotina", "rotinas") : "",
        f.todos.length ? plural(f.todos.length, "tarefa", "tarefas") : "",
        f.contas.length ? plural(f.contas.length, "conta", "contas") : "",
        f.acabando.length ? plural(f.acabando.length, "remédio acabando", "remédios acabando") : "",
      ].filter(Boolean);
      const runsOut = f.acabando.length;
      return html`<div class="calendar-leaf now-hero">
        <div class="fl-top"><span class="fl-ring" aria-hidden="true"></span><span class="fl-ring" aria-hidden="true"></span><span class="fl-month">${MONTHS[now.getMonth()]}</span><span class="fl-year">${now.getFullYear()}</span></div>
        <div class="fl-leaf">
          <div class="fl-day"><b class="fl-num">${now.getDate()}</b><span class="fl-none">${cap(WEEKDAYS[now.getDay()])}</span></div>
          <div class="fl-info">
            <div class="fl-greeting">${greeting(this._userName(), now)}</div>
            ${f.total
              ? html`<div class="fl-big">${f.total}<small>para hoje${f.atrasados.length ? `, ${plural(f.atrasados.length, "atrasado", "atrasados")}` : ""}</small></div>
                  <div class="fl-sub">${bits.join(" · ")}</div>`
              : runsOut
              ? html`<div class="fl-big">${runsOut}<small>${runsOut === 1 ? "remédio acabando" : "remédios acabando"}</small></div>
                  <div class="fl-sub">${names(f.acabando.map((e) => e.nome))}</div>`
              : html`<div class="fl-big">Tudo<small>em dia</small></div>
                  <div class="fl-sub">Nada pendente hoje. Aproveita.</div>`}
            ${this._holidayCalendar(now)}
            ${f.total || runsOut ? nothing : html`<div class="fl-stamp">EM DIA</div>`}
          </div>
        </div>
        <div class="fl-bottom" aria-hidden="true"></div>
        <div class="fl-bottom two-cols" aria-hidden="true"></div>
      </div>`;
    }

    /** Leva ao cartão do Agora (aberto, se estava fechado: o fechado sempre tem o título que fecha). */
    _goToCard(id) {
      const el = this.renderRoot.querySelector(`#${id}`);
      if (!el) return;
      if (el.classList.contains("folded")) this._toggleFold(el.querySelector(":scope > .fold-head"));
      el.scrollIntoView({ behavior: "smooth", block: "start" });
    }

    /** As linhas do Resumo: cada uma {ic, tom, nome, valor, lado, ir}. */
    _summaryRows(now, { current = null, next = null } = {}) {
      const f = todayRemaining(this, now);
      const goTo = (id) => () => this._goToCard(id);
      const out = [];
      if (f.atrasados.length) out.push({ ic: "circle-alert", tom: "late", nome: "Atrasados", valor: names(f.atrasados.map((a) => a.nome)), lado: String(f.atrasados.length), ir: goTo(f.atrasados[0].card) });
      if (current) out.push({ ic: "clock-3", tom: "accent", nome: "Agora", valor: current.summary, lado: `até ${hm(current.end)}`, ir: () => this._openEvent(current) });
      if (next) out.push({ ic: "calendar-clock", tom: "accent", nome: "A seguir", valor: next.summary, lado: hm(next.start), ir: () => this._openEvent(next) });
      if (f.meds.length) {
        const nxt = f.medsFalta[0];
        const taken = f.meds.length - f.medsFalta.length;
        out.push({ ic: "pill", tom: f.medsFalta.some((m) => m.state === "atrasado") ? "late" : "accent", nome: "Remédios", valor: nxt ? `${nxt.summary}${nxt.who ? ` · ${nxt.who}` : ""}` : "Todos tomados", lado: `${taken}/${f.meds.length}`, ir: nxt ? goTo("remedios-hoje") : null });
      }
      if (f.acabando.length) out.push({ ic: "package", tom: f.acabando.some((e) => e.dias === 0) ? "late" : "gold", nome: "Acabando", valor: names(f.acabando.map((e) => e.nome)), lado: String(f.acabando.length), ir: goTo("remedios-hoje") });
      if (f.rot.length) {
        const nxt = f.rotFalta[0];
        out.push({ ic: "spray-can", tom: f.rotFalta.some((r) => routineLate(r, now)) ? "late" : "ok", nome: "Rotinas", valor: nxt ? nxt.summary : "Tudo feito hoje", lado: `${f.rot.length - f.rotFalta.length}/${f.rot.length}`, ir: nxt ? goTo("casa") : null });
      }
      if (f.todos.length) out.push({ ic: "list-checks", tom: f.todos.some((t) => t.overdue) ? "late" : "violet", nome: "Tarefas", valor: names(f.todos.map((t) => t.summary)), lado: String(f.todos.length), ir: goTo("tarefas") });
      if (f.abertas.length) {
        const b = f.abertas[0];
        const today = ymd(startOfDay(now));
        const when = b.overdue ? "atrasada" : b.due === today ? "vence hoje" : `vence ${dayLabel(fromYmd(b.due), now, { long: false, cap: false })}`;
        out.push({ ic: "receipt", tom: b.overdue ? "late" : "gold", nome: "Contas", valor: `${b.title} · ${when}`, lado: b.value != null ? formatMoney(b.value) : String(f.abertas.length), ir: goTo("contas") });
      }
      if (!out.length) out.push({ ic: "circle-check", tom: "ok", nome: "Hoje", valor: "Nada pendente", lado: "Em dia", ir: null });
      return out;
    }

    /** O cartão Resumo (só no computador, ao lado da folhinha). */
    _renderNowSummary(now, when = {}) {
      if (!this._home) return nothing;
      const rows = this._summaryRows(now, when);
      return html`<section class="panel home-summary" id="agora-resumo">
        ${this._panelHead("clipboard-list", "accent", "Resumo")}
        <div class="facts">
          ${rows.map(
            (l) => html`<div class="fact-row ${l.ir ? "go" : ""}" role=${l.ir ? "link" : "group"} tabindex=${l.ir ? "0" : "-1"} @click=${l.ir || nothing} @keydown=${l.ir ? (e) => e.key === "Enter" && !e.isComposing && e.keyCode !== 229 && l.ir() : nothing}>
              <span class="fact-name"><span class="sec-ic ${l.tom}" aria-hidden="true">${icon(l.ic)}</span>${l.nome}</span>
              <span class="fact-value">${l.valor}</span>
              <span class="fact-value fv ${l.tom === "late" ? "late" : ""}">${l.lado}</span>
            </div>`,
          )}
        </div>
      </section>`;
    }
  };

// A folhinha (a assinatura da CronologIA no Agora), o lado dela e o Resumo (o do ResolvIA).
export const nowSummaryStyles = css`
  .calendar-leaf {
    position: relative;
    margin: 24px 4px 18px;
    filter: drop-shadow(0 6px 14px rgb(0 0 0 / 0.1));
  }
  .fl-top {
    position: relative;
    display: flex;
    align-items: baseline;
    gap: 10px;
    padding: 16px 20px 12px;
    border-radius: 16px 16px 0 0;
    background: var(--rv-accent);
    color: var(--rv-on-accent);
    font-family: var(--rv-display);
    text-transform: uppercase;
    letter-spacing: 1.5px;
  }
  /* as duas argolas do calendário de mesa, passando pela faixa */
  .fl-ring {
    position: absolute;
    top: -13px;
    left: 24%;
    width: 13px;
    height: 27px;
    border: 3px solid var(--rv-text-2);
    border-radius: 7px;
    opacity: 0.85;
  }
  .fl-ring + .fl-ring {
    left: auto;
    right: 24%;
  }
  .fl-ring::after {
    content: "";
    position: absolute;
    left: 50%;
    bottom: -6px;
    width: 9px;
    height: 9px;
    margin-left: -4.5px;
    border-radius: 50%;
    background: var(--rv-bg);
    box-shadow: inset 0 1px 2px rgb(0 0 0 / 0.35);
  }
  .fl-month {
    font-size: 20px;
    font-weight: 700;
  }
  .fl-year {
    margin-left: auto;
    font-size: 15px;
    font-weight: 600;
    opacity: 0.8;
  }
  /* a folha do dia, com o picotado em cima (onde se arranca a de ontem) */
  .fl-leaf {
    position: relative;
    display: grid;
    grid-template-columns: auto minmax(0, 1fr);
    gap: 18px;
    align-items: center;
    padding: 20px 20px 20px 18px;
    background-color: var(--rv-surface);
    background-image: radial-gradient(circle at 6px 0, var(--rv-bg) 2.5px, transparent 3px);
    background-size: 12px 8px;
    background-repeat: repeat-x;
    color: var(--rv-text);
    border: 1px solid var(--rv-line);
    border-top: 0;
    border-radius: 0 0 16px 16px;
  }
  .fl-day {
    display: grid;
    justify-items: center;
    min-width: 76px;
    padding-right: 18px;
    border-right: 2px dashed var(--rv-line);
  }
  .fl-num {
    font-family: var(--rv-display);
    font-size: clamp(56px, 16vw, 84px);
    font-weight: 800;
    line-height: 0.9;
    color: var(--rv-accent-ink);
    font-variant-numeric: tabular-nums;
  }
  /* O dia da semana em frase normal («Sexta») */
  .fl-none {
    margin-top: 6px;
    font-size: 15px;
    font-weight: 500;
    color: var(--rv-muted);
  }
  .fl-greeting {
    margin-bottom: 6px;
    font-size: 15px;
    font-weight: 500;
    color: var(--rv-muted);
  }
  .fl-big {
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    gap: 8px;
    font-family: var(--rv-display);
    font-size: clamp(36px, 10vw, 52px);
    font-weight: 700;
    line-height: 1;
    font-variant-numeric: tabular-nums;
  }
  .fl-big small {
    font-size: 20px;
    font-weight: 600;
  }
  .fl-sub {
    margin-top: 8px;
    font-size: 14px;
    font-weight: 500;
    color: var(--rv-text-2);
  }
  .fl-holiday {
    display: flex;
    align-items: center;
    gap: 6px;
    margin-top: 8px;
    font-size: 14px;
    font-weight: 600;
    color: var(--rv-late);
  }
  .fl-holiday svg {
    width: 16px;
    height: 16px;
    flex: none;
  }
  /* No celular o carimbo tem a linha dele, e não cai em cima do texto */
  @media (max-width: 600px) {
    .calendar-leaf .fl-stamp {
      position: static;
      width: fit-content;
      margin: 8px 0 0 auto;
    }
  }
  .fl-stamp {
    position: absolute;
    right: 18px;
    bottom: 18px;
    padding: 4px 10px 3px;
    border: 3px solid var(--rv-accent-ink);
    border-radius: 10px;
    color: var(--rv-accent-ink);
    font-family: var(--rv-display);
    font-size: 20px;
    font-weight: 700;
    letter-spacing: 1.5px;
    opacity: 0.4;
    transform: rotate(-8deg);
    animation: fl-stamp 0.45s cubic-bezier(0.2, 1.6, 0.4, 1) both;
  }
  @keyframes fl-stamp {
    from {
      transform: rotate(-8deg) scale(1.6);
      opacity: 0;
    }
  }
  /* as folhas dos próximos dias, embaixo */
  .fl-bottom {
    height: 6px;
    margin: 0 9px;
    background: var(--rv-surface);
    border: 1px solid var(--rv-line);
    border-top: 0;
    border-radius: 0 0 12px 12px;
  }
  .fl-bottom.two-cols {
    margin: 0 18px;
  }
  @media (max-width: 360px) {
    .fl-leaf {
      gap: 14px;
      padding: 18px 14px;
    }
    .fl-day {
      min-width: 62px;
      padding-right: 14px;
    }
  }
  .facts {
    display: none;
  }
  @media (min-width: 1000px) {
    /* As mesmas colunas dos cartões; Na própria grade deles (o .now-grid), a folhinha à esquerda e o Resumo à direita, com o alto na mesma linha, e
       o primeiro cartão embaixo da folhinha. Para ficar com a altura do Resumo, quem cresce é a folha do dia */
    .now-grid > .calendar-leaf {
      grid-column: 1;
      display: flex;
      flex-direction: column;
      margin: 0 0 18px;
    }
    .now-grid > .calendar-leaf > .fl-leaf {
      flex: 1 0 auto;
    }
    .now-grid > .panel.home-summary {
      grid-column: 2;
      padding: 0 0 4px;
    }
    .now-grid > .home-summary + * {
      grid-column: 1;
    }
    /* (o ícone de cada linha embaixo do ícone do título) */
    .facts {
      display: grid;
      margin: 0;
      padding: 0 18px;
      container-type: inline-size;
    }
    .fact-row:last-child {
      border-bottom: 0;
    }
    .fact-row .sec-ic {
      display: grid;
      place-items: center;
      flex: none;
      width: 32px;
      height: 32px;
      border-radius: 9px;
    }
    .fact-row .sec-ic .i {
      width: 18px;
      height: 18px;
    }
    .fact-row .fact-value {
      margin: 0;
      min-width: 0;
      overflow-wrap: anywhere; /* O nome inteiro (a 1000 px saía com «…») */
      font-weight: 500;
    }
    .fact-row .fv {
      font-family: var(--rv-display);
      font-size: 19px;
      font-weight: 600;
      text-align: right;
    }
  }
`;
