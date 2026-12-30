// Aba Gráficos do MemorIA (no padrão dos outros apps da família: cartões dobráveis, Abrir/Fechar tudo e mosaico no computador). Os números e os
// gráficos de services/chart-data.js (os mesmos do Relatório e da ferramenta indicadores), cada um com o sinal e a ação dele: Abrir e Arquivar nos
// parados. Sem o Abrem sozinhos, sem escrita.
import { html, nothing, css } from "../../vendor/lit-all.min.js";
import { memoriaChartStats, memoryCards, memoryNumbers, dayLevel, orderOfCards, CARDS_OF_REPORT, ALL_HIDDEN } from "../../../rootfs/app/services/chart-data.js";
import { sameName } from "../../../rootfs/app/services/schedule.js";
import { colorById, plural, hasSheet } from "../helpers/util.js";

const FILTERS_KEY = "memoria.graficos.filtros"; // o Filtros fechado ou aberto, no aparelho
const OF_HOME = "__casa__"; // no De quem é, os blocos sem dono (o who do services/chart-data.js)

/**
 * Os cartões dos Gráficos, na ordem de sempre, com o ícone e o nome da linha de Configurações › Opções › Gráficos. A ordem e os escondidos ficam nos
 * ajustes do app (charts_order, charts_hidden): os mesmos em todo aparelho.
 */
export const CHART_CARDS = [
  { id: "resumo", ic: "chart-column", titulo: "Resumo" },
  { id: "parados", ic: "archive", titulo: "Blocos parados" },
  { id: "habito", ic: "calendar-days", titulo: "Hábito de escrita" },
  { id: "checklists", ic: "list-checks", titulo: "Listas por marcar há muito tempo" },
  { id: "ritmo", ic: "calendar-clock", titulo: "Ritmo de escrita" },
  { id: "pessoas", ic: "users", titulo: "Quem escreve" },
];

/** Os do Relatório, na ordem do services/chart-data.js: os mesmos e, no fim, as folhas de cada bloco. */
export const REPORT_CARDS = CARDS_OF_REPORT.map((id) => CHART_CARDS.find((c) => c.id === id) || { id, ic: "notebook", titulo: "Blocos e folhas" });

/** A ordem dos Gráficos: a guardada primeiro; um cartão novo, no fim. */
export const chartsSortOrder = (stored, allItems = CHART_CARDS.map((c) => c.id)) => orderOfCards(stored, allItems);

/** O cartão solto no lugar de outro, na ordem inteira (o Quem escreve, fora da lista sem o Controle por pessoa, fica no lugar). */
export function moveChart(order, id, to) {
  const ids = [...order];
  const i = ids.indexOf(id);
  const j = ids.indexOf(to);
  if (i < 0 || j < 0 || i === j) return ids;
  ids.splice(i, 1);
  ids.splice(j, 0, id);
  return ids;
}

/**
 * Arrastar pela alça (como a Ordem dos cartões do Agora do ResolvIA e do CronologIA): a linha segue o dedo, as outras abrem espaço; ao soltar noutro
 * lugar, drop(id, noLugarDe). Perto da borda (o título e o pé, que ficam presos), a janela rola sozinha, e os vizinhos abrem o espaço da altura da
 * linha levada (era a do vizinho).
 */
export function dragCard(ev, drop) {
  if (ev.button > 0) return;
  const handle = ev.currentTarget;
  const row = handle.closest(".nc-row");
  const rows = [...row.parentElement.querySelectorAll(":scope > .nc-row")];
  const index = rows.indexOf(row);
  if (index < 0 || rows.length < 2) return;
  // o Alt com as setas (accessibility.js): uma posição, sem arrastar
  if (ev.type === "row-move") {
    const next = rows[index + ev.detail.step];
    if (next) drop(row.dataset.card, next.dataset.card);
    return;
  }
  ev.preventDefault();
  const sheet = row.closest(".sheet");
  const [head, foot] = [".sheet-head", ".sheet-actions"].map((q) => sheet.querySelector(`:scope > ${q}`));
  const from = sheet.scrollTop;
  const max = sheet.scrollHeight - sheet.clientHeight; // medido antes: a linha que passa do pé faria a janela crescer
  const rects = rows.map((r) => r.getBoundingClientRect());
  const mids = rects.map((r) => r.top + r.height / 2);
  const st = { y: ev.clientY, lastY: ev.clientY, target: index, raf: 0 };
  try {
    handle.setPointerCapture(ev.pointerId);
  } catch {
    /* sem captura */
  }
  row.classList.add("dragging");
  rows.forEach((r, i) => i !== index && r.classList.add("shifting"));
  const layout = () => {
    const d = st.lastY - st.y + (sheet.scrollTop - from);
    row.style.transform = `translateY(${d}px)`;
    let t = 0;
    for (let i = 0; i < rows.length; i++) if (i !== index && mids[i] < mids[index] + d) t++;
    st.target = t;
    rows.forEach((r, i) => {
      if (i === index) return;
      const goes = index < t && i > index && i <= t ? -1 : t < index && i >= t && i < index ? 1 : 0;
      r.style.transform = goes ? `translateY(${goes * rects[index].height}px)` : "";
    });
  };
  const autoScroll = () => {
    const box = sheet.getBoundingClientRect();
    const edge = 48; // meia linha das mais altas: rola quando ela encosta no título ou no pé
    const top = Math.max(box.top, head.getBoundingClientRect().bottom) + edge;
    const bottom = Math.min(box.bottom, foot.getBoundingClientRect().top) - edge;
    // só para o lado em que a linha foi: pegar a que já está na borda não rola nada
    const over = st.lastY < Math.min(st.y, top) ? st.lastY - top : st.lastY > Math.max(st.y, bottom) ? st.lastY - bottom : 0;
    const to = Math.max(0, Math.min(max, sheet.scrollTop + Math.sign(over) * Math.min(10, Math.ceil(Math.abs(over) / 6))));
    if (over && to !== sheet.scrollTop) {
      sheet.scrollTop = to;
      layout();
    }
    st.raf = requestAnimationFrame(autoScroll);
  };
  st.raf = requestAnimationFrame(autoScroll);
  const move = (e) => {
    st.lastY = e.clientY;
    layout();
  };
  const end = () => {
    cancelAnimationFrame(st.raf);
    handle.removeEventListener("pointermove", move);
    handle.removeEventListener("pointerup", end);
    handle.removeEventListener("pointercancel", end);
    rows.forEach((r) => {
      r.style.transform = "";
      r.classList.remove("dragging", "shifting");
    });
    if (st.target !== index) drop(row.dataset.card, rows[st.target].dataset.card);
  };
  handle.addEventListener("pointermove", move);
  handle.addEventListener("pointerup", end);
  handle.addEventListener("pointercancel", end);
}

/**
 * Gráficos › Ordem dos cartões: a janela da Ordem dos cartões do Agora do ResolvIA e da Agora do CronologIA: o título, a frase, uma linha por cartão
 * com o ícone, o nome, a alça e a chave Mostrar e, preso no pé, o Voltar à ordem de sempre. Sem o Controle por pessoa, sem o Quem escreve (que nem
 * aparece nos Gráficos).
 */
export const renderChartsOrder = (host, icon) =>
  orderDialog(host, icon, { cartoes: CHART_CARDS, k: ["charts_order", "charts_hidden"], nota: "A ordem dos Gráficos e quais cartões aparecem, para todos da casa." });

/** A do Relatório, igual, com a ordem dele (o PDF sai na mesma). */
export const renderReportOrder = (host, icon) =>
  orderDialog(host, icon, { cartoes: REPORT_CARDS, k: ["relatorio_ordem", "relatorio_ocultos"], nota: "A ordem do Relatório e do PDF e quais cartões aparecem, para todos da casa." });

/** cartoes: [{id, ic, titulo}] na ordem de sempre; k: o ajuste da ordem e o dos escondidos. */
function orderDialog(host, icon, { cartoes: cardList, k: [setting, concealedOnes], nota: note }) {
  const hiddenItems = new Set(host._app(concealedOnes, null) || []);
  const always = cardList.map((c) => c.id);
  const order = orderOfCards(host._app(setting, null), always);
  const vis = order.filter((id) => id !== "pessoas" || host._ownersOn());
  const show = (id, on) => {
    const h = [...hiddenItems].filter((x) => x !== id);
    if (!on) h.push(id);
    host._saveSettings({ app: { [concealedOnes]: h.length ? h : null } });
  };
  const drop = (id, to) => host._saveSettings({ app: { [setting]: moveChart(order, id, to) } });
  const own = order.join() !== always.join();
  return html`${host._sheetHead("Ordem dos cartões", null, "sliders-horizontal")}
    <p class="sheet-note top">${note}</p>
    <ol class="now-cards">
      ${vis.map((id) => {
        const c = cardList.find((x) => x.id === id);
        return html`<li class="row nc-row ${hiddenItems.has(id) ? "off" : ""}" data-card=${id}>
          <span class="tile">${icon(c.ic)}</span>
          <div class="grow"><div class="label">${c.titulo}</div></div>
          <button type="button" class="icon-btn grip" tabindex="-1" aria-label="Arrastar ${c.titulo}" title="Arrastar para mudar a ordem" @pointerdown=${(e) => dragCard(e, drop)} @row-move=${(e) => dragCard(e, drop)} @click=${(e) => e.preventDefault()}>${icon("grip-vertical")}</button>
          ${host._switch(!hiddenItems.has(id), `Mostrar ${c.titulo}`, (e) => show(id, e.target.checked))}
        </li>`;
      })}
    </ol>
    ${/* No pé da janela, sempre à vista, como o Salvar das outras */ ""}
    <div class="sheet-actions"><button type="button" class="btn outline" ?disabled=${!own} @click=${() => own && host._saveSettings({ app: { [setting]: null } })}>${icon("rotate-ccw")}Voltar à ordem de sempre</button></div>`;
}

export const chartsStyles = css`
  /* Gráficos › Ordem dos cartões, o botão no fim da aba e a lista da janela (os do Agora do ResolvIA e da Agora do CronologIA: o .now-order e o
     .now-cards) */
  .now-order {
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 8px;
    width: 100%;
    min-height: 50px;
    padding: 14px 4px 18px;
    font-weight: 600;
    font-size: 14px;
    color: var(--rv-muted);
  }
  .now-cards {
    list-style: none;
    margin: 0;
    padding: 0 4px;
  }
  .now-cards .grip {
    touch-action: none;
    cursor: grab;
    flex: none;
  }
  .now-cards .grip:active {
    cursor: grabbing;
  }
  .now-cards .nc-row.dragging {
    position: relative;
    z-index: 5;
    background: var(--rv-surface);
    border-radius: 12px;
    box-shadow: 0 10px 28px rgba(0, 0, 0, 0.18);
  }
  .now-cards .nc-row.shifting {
    transition: transform 0.16s ease;
  }
  /* O fim do cartão com o mesmo respiro do alto (22 px: os 6 do cartão e os 16 do título), e os dois cartões de uma linha com a altura do maior (o
     fechado fica só com o título) */
  .graf-grid {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    gap: 18px;
    align-items: stretch;
  }
  /* Duas colunas com o vão dos .g-grid do ResolvIA (20 px entre as linhas, 24 px entre as colunas) */
  @media (min-width: 1000px) {
    .graf-grid {
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 20px 24px;
    }
    .graf-grid > .graf-full {
      grid-column: 1 / -1;
    }
  }
  .graf-grid > .panel {
    margin: 0;
    padding-bottom: 22px;
  }
  .graf-grid > .panel.fechada {
    align-self: start;
    padding-bottom: 6px;
  }
  .graf-kpis {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 10px;
    margin-top: 10px;
  }
  /* Em duas colunas, o que sobra ocupa a linha */
  .graf-kpis > :last-child:nth-child(odd) {
    grid-column: 1 / -1;
  }
  /* Todos os números numa linha, quantos forem (o --k, como os .g-kpis do ResolvIA) */
  @media (min-width: 640px) {
    .graf-kpis {
      grid-template-columns: repeat(var(--k, 4), minmax(0, 1fr));
    }
    .graf-kpis > :last-child:nth-child(odd) {
      grid-column: auto;
    }
  }
  /* O ícone e o nome em cima, o número embaixo (o nome quebra a linha, nunca cortado) */
  .graf-kpi {
    container: kpi / inline-size;
    min-width: 0;
    padding: 12px 14px;
    border-radius: 14px;
    background: color-mix(in srgb, var(--rv-text) 4%, transparent);
    border: 1px solid var(--rv-line);
    display: grid;
    grid-template-columns: 30px minmax(0, 1fr);
    align-items: center;
    align-content: start;
    column-gap: 10px;
    row-gap: 6px;
  }
  .graf-kpi-ic {
    grid-column: 1;
    grid-row: 1;
    width: 30px;
    height: 30px;
    border-radius: 9px;
    display: grid;
    place-items: center;
    background: var(--rv-accent-soft);
    color: var(--rv-accent-ink);
  }
  .graf-kpi-ic .i {
    width: 18px;
    height: 18px;
  }
  .graf-kpi > .graf-kpi-t {
    grid-column: 2 / -1;
    grid-row: 1;
    min-width: 0;
    font-size: 14px;
    font-weight: 600;
    line-height: 1.2;
    color: var(--rv-text);
  }
  .graf-kpi > b {
    grid-column: 1 / 3;
    grid-row: 2;
    min-width: 0;
    font-family: var(--rv-display);
    font-size: 28px;
    line-height: 1.05;
    font-variant-numeric: tabular-nums;
  }
  .graf-kpi > small {
    grid-column: 1 / -1;
    grid-row: 3;
    margin-top: -4px;
    font-size: 12px;
    color: var(--rv-text-2);
    opacity: 0.85;
  }
  /* Onde o nome não cabe ao lado do ícone, ele vai para a linha de baixo, como no ResolvIA (em 320 px, a palavra quebrava no meio: «Parado», «s») */
  @container kpi (max-width: 115.98px) {
    .graf-kpi > .graf-kpi-t {
      grid-column: 1 / -1;
      grid-row: 2;
    }
    .graf-kpi > b {
      grid-row: 3;
    }
    .graf-kpi > small {
      grid-row: 4;
    }
  }
  .graf-bars {
    display: grid;
    gap: 10px;
    margin-top: 10px;
  }
  .graf-bar-row {
    display: grid;
    gap: 5px;
    width: 100%;
    padding: 4px 2px;
    border: 0;
    background: none;
    color: inherit;
    font: inherit;
    text-align: left;
  }
  .graf-bar-top {
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    gap: 10px;
    font-size: 15px;
  }
  .graf-bar-name {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    min-width: 0;
    font-weight: 600;
  }
  .graf-bar-name > span {
    min-width: 0;
    overflow-wrap: break-word;
  }
  .graf-dot {
    width: 10px;
    height: 10px;
    border-radius: 50%;
    flex: none;
  }
  .graf-bar-val {
    flex: none;
    font-size: 13.5px;
    color: var(--rv-text-2);
    font-variant-numeric: tabular-nums;
  }
  .graf-bar-val b {
    color: var(--rv-text);
    font-weight: 700;
  }
  .graf-track {
    height: 8px;
    border-radius: 999px;
    background: color-mix(in srgb, var(--rv-text) 8%, transparent);
    overflow: hidden;
  }
  .graf-fill {
    display: block;
    height: 100%;
    border-radius: 999px;
    min-width: 4px;
  }
  .graf-cols {
    display: grid;
    grid-template-columns: repeat(6, minmax(0, 1fr));
    gap: 8px;
    align-items: end;
    height: 132px;
    margin-top: 12px;
    padding-top: 8px;
  }
  .graf-col {
    display: grid;
    grid-template-rows: auto 1fr auto;
    align-items: end;
    justify-items: center;
    gap: 6px;
    height: 100%;
  }
  .graf-col b {
    font-size: 13px;
    font-weight: 700;
    color: var(--rv-text);
    font-variant-numeric: tabular-nums;
  }
  .graf-col-track {
    width: 100%;
    max-width: 34px;
    height: 100%;
    border-radius: 10px;
    background: color-mix(in srgb, var(--rv-text) 6%, transparent);
    display: flex;
    align-items: flex-end;
    overflow: hidden;
  }
  .graf-col-bar {
    width: 100%;
    border-radius: 10px;
    background: var(--rv-accent-ink);
    transition: height 0.2s;
  }
  /* O mês embaixo da coluna sem maiúsculas, como o .g-col small do ResolvIA */
  .graf-col span {
    font-size: 13px;
    color: var(--rv-text-2);
  }
  .graf-empty {
    margin: 10px 0 0;
    font-size: 14px;
    color: var(--rv-text-2);
  }
  /* O ruim em vermelho (o número, o ícone dele, a linha de baixo do gráfico e o valor da linha) */
  .graf-kpi.ruim > b {
    color: var(--rv-late);
  }
  .graf-kpi.ruim .graf-kpi-ic {
    background: color-mix(in srgb, var(--rv-late) 16%, transparent);
    color: var(--rv-late-ink);
  }
  .graf-page .panel-lead.ruim,
  .graf-bar-val.ruim,
  .graf-bar-val.ruim b {
    color: var(--rv-late);
    font-weight: 600;
  }
  .graf-bar-det {
    font-size: 13px;
    color: var(--rv-text-2);
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .graf-cal {
    display: grid;
    grid-template-rows: repeat(7, auto);
    grid-auto-flow: column;
    grid-auto-columns: minmax(0, 1fr);
    gap: 3px;
    max-width: 420px;
    margin-top: 12px;
  }
  .graf-cal i {
    display: block;
    aspect-ratio: 1;
    border-radius: 3px;
  }
  .graf-cal .n0,
  .graf-legenda .n0 {
    background: color-mix(in srgb, var(--rv-text) 8%, transparent);
  }
  .graf-cal .n1,
  .graf-legenda .n1 {
    background: color-mix(in srgb, var(--rv-accent-ink) 30%, transparent);
  }
  .graf-cal .n2,
  .graf-legenda .n2 {
    background: color-mix(in srgb, var(--rv-accent-ink) 55%, transparent);
  }
  .graf-cal .n3,
  .graf-legenda .n3 {
    background: color-mix(in srgb, var(--rv-accent-ink) 80%, transparent);
  }
  .graf-cal .n4,
  .graf-legenda .n4 {
    background: var(--rv-accent-ink);
  }
  .graf-legenda {
    display: flex;
    align-items: center;
    justify-content: flex-end;
    gap: 3px;
    max-width: 420px;
    margin-top: 8px;
    font-size: 12px;
    color: var(--rv-text-2);
  }
  .graf-legenda i {
    display: block;
    width: 11px;
    height: 11px;
    border-radius: 3px;
  }
  .graf-legenda span {
    margin: 0 4px;
  }
`;

/**
 * O alto dos Gráficos (igual ao de Blocos e de Folhas): o Filtros com o De quem é (as pessoas com algum bloco, quem usa primeiro, o Da casa e o
 * Todos) e o Incluir arquivados, só com o que há para filtrar. As escolhas valem até sair do app, como antes. muda(o que mudou) guarda e desenha de
 * novo.
 */
function chartFilters(host, owners, hasFile, who, file, change) {
  if (!owners.length && !hasFile) return nothing;
  const name = { "*": "Todos", [OF_HOME]: "Da casa" }[who] || who;
  const val = [owners.length ? name : "", file ? "Com arquivados" : ""].filter(Boolean).join(", ") || "Todos os blocos";
  const options = [...owners.map((n) => [n, n, "user-round", host._personColor(n)]), [OF_HOME, "Da casa", "house", ""], ["*", "Todos", "users", ""]];
  return html`<div class="panel alto-lista">${host._renderFilters(
    "filtros",
    FILTERS_KEY,
    val,
    html`${owners.length ? host._whoField(options, who, (v) => change({ _grafWho: v })) : nothing}
      ${hasFile ? host._renderArchivedToggle(file, () => change({ _grafArq: !file })) : nothing}`,
  )}</div>`;
}

export function renderMemoryCharts(host, icon) {
  const blocks = (host._data && host._data.blocks) || [];
  const head = host._renderHead("Gráficos", null, !host._sideOn());
  // Sem folha nenhuma, um cartão só, com o próximo passo (eram seis, cada um dizendo que não tinha nada)
  if (host._dataFailedToOpen() || !hasSheet(host._data))
    return html`<section class="page graf-page">
      ${head}${host._blank("chart-column", "Nenhuma folha", html`<p>Os gráficos aparecem quando houver folhas escritas.</p>`, !blocks.length, true)}
    </section>`;
  const ownersOn = host._ownersOn();
  const me = host._me();
  const owners = ownersOn ? [...new Set(blocks.map((b) => b.owner).filter(Boolean))].sort((a, b) => sameName(b, me) - sameName(a, me) || a.localeCompare(b, "pt-BR")) : [];
  const hasFile = blocks.some((b) => b.archived);
  // a pessoa que não tem mais bloco nenhum e o Incluir arquivados sem nenhum arquivado não ficam valendo escondidos
  const who = owners.length && [...owners, OF_HOME].includes(host._grafWho) ? host._grafWho : "*";
  const includeArchived = hasFile && !!host._grafArq;
  const st = memoriaChartStats(host._data, { now: host._now || Date.now(), ownersOn, who, includeArchived, hist: host._hist || null });
  const r = st.resumo;
  const hexColor = (id) => (colorById(id) || {}).fill || "var(--rv-accent-ink)";
  const change = (x) => {
    host._haptic("light");
    Object.assign(host, x);
    host.requestUpdate();
  };

  const lead = (c) => (c.sub ? html`<p class="panel-lead ${c.sinal === "ruim" ? "ruim" : ""}">${c.sub}</p>` : nothing);
  const value = (l) => html`<span class="graf-bar-val ${l.ruim ? "ruim" : ""}"><b>${l.valor}</b> ${l.texto.replace(/^\d+\s*/, "")}</span>`;
  const bars = (c) => {
    if (!c.linhas.length) return html`<p class="graf-empty">${c.vazio}</p>`;
    const max = Math.max(1, ...c.linhas.map((l) => l.valor));
    const body = (l) => html`<div class="graf-bar-top">
        <span class="graf-bar-name">${l.cor ? html`<i class="graf-dot" style=${`background:${hexColor(l.cor)}`}></i>` : nothing}<span>${l.nome}</span></span>
        ${value(l)}
      </div>
      ${l.detalhe ? html`<span class="graf-bar-det">${l.detalhe}</span>` : nothing}
      <div class="graf-track"><span class="graf-fill" style=${`width:${Math.max(2, Math.round((l.valor / max) * 100))}%;background:${l.ruim ? "var(--rv-late)" : l.cor && c.id === "pessoas" ? hexColor(l.cor) : "var(--rv-accent-ink)"}`}></span></div>`; // a cor do bloco fica na bolinha: um bloco vermelho não é um alerta
    return html`<div class="graf-bars">
      ${c.linhas.map((l) => html`<div class="graf-bar-row">${body(l)}</div>`)}
      ${c.mais ? html`<p class="graf-empty">e mais ${c.mais}</p>` : nothing}
    </div>`;
  };
  const bodyOf = (c) => {
    if (c.tipo === "calendario")
      return html`<div class="graf-cal" role="img" aria-label=${`${c.titulo}: ${c.sub}`}>
          ${c.semanas.flat().map((d) => (d ? html`<i class=${`n${dayLevel(d.n)}`} title=${`${d.dia.slice(8, 10)}/${d.dia.slice(5, 7)}: ${plural(d.n, "folha", "folhas")}`}></i>` : html`<i></i>`))}
        </div>
        <div class="graf-legenda" aria-hidden="true"><span>Menos</span><i class="n0"></i><i class="n1"></i><i class="n2"></i><i class="n3"></i><i class="n4"></i><span>Mais</span></div>`;
    if (c.tipo === "colunas") {
      const max = Math.max(1, ...c.colunas.map((m) => m.n));
      return html`<div class="graf-cols" role="img" aria-label=${`${c.titulo}: ${c.colunas.map((m) => `${m.label} ${m.n}`).join(", ")}`}>
        ${c.colunas.map(
          (m) => html`<div class="graf-col">
            <b>${m.n || ""}</b>
            <div class="graf-col-track"><span class="graf-col-bar" style=${`height:${m.n ? Math.max(8, Math.round((m.n / max) * 100)) : 0}%`}></span></div>
            <span>${m.label}</span>
          </div>`,
        )}
      </div>`;
    }
    return bars(c);
  };

  // Na ordem e sem os escondidos da Ordem dos cartões (o botão no fim dos Gráficos)
  const hiddenItems = new Set(host._app("charts_hidden", null) || []);
  const cardList = new Map(memoryCards(st, { ownersOn }).map((c) => [c.id, c]));
  const visible = chartsSortOrder(host._app("charts_order", null)).filter((id) => !hiddenItems.has(id) && (id === "resumo" || cardList.has(id)));
  const summary = () => memorySummary(host, icon, st, r);
  const card = (c) => html`<div class="panel" id=${`mg-${c.id}`}>
    ${host._secHead(c.ic, c.titulo)}
    ${lead(c)}
    ${bodyOf(c)}
  </div>`;
  const topEdge = html`${head}
      <div class="dobrar-linha"><button type="button" class="dobrar-tudo" data-cabecas=".panel > .mais-head" data-escopo=".graf-page" hidden></button></div>
      ${chartFilters(host, owners, hasFile, who, includeArchived, change)}`;
  // Os filtros que não deixam folha nenhuma: a frase e o botão, como em Blocos e em Folhas
  if (!r.folhas)
    return html`<section class="page graf-page">
      ${topEdge}
      ${who === "*" && !includeArchived
        ? host._noBlocks("As folhas escritas estão em blocos arquivados.", "Incluir arquivados", "archive", () => change({ _grafArq: true }))
        : host._noBlocks("Nenhuma folha com esses filtros.", "Limpar filtros", "x", () => change({ _grafWho: "*", _grafArq: false }))}
    </section>`;
  return html`
    <section class="page graf-page">
      ${topEdge}
      ${/* Com tudo escondido, a frase dos outros apps (ficava só o botão) */ visible.length ? html`<div class="graf-grid">${visible.map((id) => (id === "resumo" ? summary() : card(cardList.get(id))))}</div>` : html`<p class="graf-empty">${ALL_HIDDEN}</p>`}
      ${/* No fim da aba, como no Agora do ResolvIA */ ""}
      <button type="button" class="now-order" @click=${() => host._openSheet("graficos")}>${icon("sliders-horizontal")}Ordem dos cartões</button>
    </section>
  `;
}

/** Os cartões dos Gráficos, cada um no seu painel; o Resumo à parte (a linha toda). */
function memorySummary(host, icon, st, r) {
  return html`<div class="panel graf-full" id="mg-resumo">
          ${host._secHead("chart-column", "Resumo", `${plural(r.blocos, "bloco", "blocos")} · ${plural(r.folhas, "folha", "folhas")}`)}
          <div class="graf-kpis" style=${`--k:${memoryNumbers(st).length}`}>
            ${memoryNumbers(st).map(
              (n) => html`<div class="graf-kpi ${n.ruim ? "ruim" : ""}" data-n=${n.id}><span class="graf-kpi-ic">${icon(n.ic)}</span><b>${n.valor}</b><span class="graf-kpi-t">${n.titulo}</span><small>${n.nota}</small></div>`,
            )}
          </div>
        </div>`;
}
