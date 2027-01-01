// Telas Gráficos e Relatório (com Baixar PDF) do CronologIA — padronizadas com ResolvIA, MemorIA e InventarIA.
import { html, nothing } from "../../../vendor/lit-all.min.js";
import { accountOf, restOf, oneMany, reportCards } from "../../../../rootfs/app/reports/report-texts.js";
import { again } from "../../shared/search.js";
import { appIcon } from "../../components/app-icon.js";
import {
  gSummary, gSeen, gNone, gCards, periodName, dateRangeField, graphFiltersClosed, closeGraphFilters, gWhoCard, gDosesCard,
  gMonthlyCard, gPointsCard, gDemeritsCard, gOverdue,
} from "./charts.js";

/** O relatório leva sempre tudo; fica o período, só na hora. É sempre da casa toda. */
export function reportInitialFilter() {
  return { periodo: "mes", inicio: "", fim: "" };
}
// o aparelho (o Filtros dos Gráficos fechado, graphFiltersClosed)
export function device() {
  try {
    return globalThis.localStorage || null;
  } catch {
    return null;
  }
}

const pad2 = (n) => String(n).padStart(2, "0");
const whenNow = (d) => `${pad2(d.getDate())}/${pad2(d.getMonth() + 1)}/${d.getFullYear()} às ${pad2(d.getHours())}:${pad2(d.getMinutes())}`;

export function renderCronologiaReport(host, icon) {
  const f = host._relFiltro || reportInitialFilter();
  const st = host._relData;
  const busy = !!host._relBusy;
  const err = host._relErr || "";

  const upd = (patch) => {
    host._relFiltro = { ...f, ...patch };
    host._loadReportChart("rel", true);
    host.requestUpdate();
  };

  const pdfUrl = host.api && host.api.reportPdfUrl ? host.api.reportPdfUrl(host._relQuery ? host._relQuery() : "") : "#";

  let body;
  let noPdf = false; // Com todos os cartões escondidos não há o que baixar (como no ResolvIA)
  if (err) {
    body = again(err, () => host._loadReportChart("rel", true));
  } else if (!st) {
    // Como nos Gráficos, o esqueleto só na primeira vez; ao filtrar, o relatório de antes fica (.reading)
    body = html`<p class="sr-only">Montando relatório…</p>
      <div class="panel skeleton" aria-busy="true" aria-hidden="true">
        <div class="skel-bar" style="width:38%"></div>
        <div class="g-kpis"><div class="skel-kpi"></div><div class="skel-kpi"></div><div class="skel-kpi"></div><div class="skel-kpi"></div></div>
        <div class="skel-bar" style="width:86%"></div>
        <div class="skel-bar" style="width:68%"></div>
      </div>`;
  } else {
    const { ate: until, listas: allLists } = st.periodo;
    const meta = [st.periodoLabel || `${st.periodo.startBr} a ${st.periodo.endBr}`, oneMany(st.resumo.total, "registro", "registros"), whenNow(new Date(host._relAt || host._now || Date.now()))];
    const isReading = busy ? " reading" : "";
    // uma linha das três listas: o nome e a conta (até agora; o que falta do período vai embaixo, com os detalhes)
    const rowOf = (name, details, account) => html`<li>
      <span class="rep-main"><b>${name}</b><small>${details.filter(Boolean).join(" · ")}</small></span>
      <span class="rep-right">${account}</span>
    </li>`;
    const howMany = (n, one, many) => `${oneMany(n, one, many)}${allLists ? `, desde ${allLists}` : ""}.`;
    const itemList = (id, ic, title, sub, rows) =>
      rows.length
        ? html`<div class="panel" id="cr-${id}">
            ${host._secHead(ic, title, sub)}
            <ul class="rep-list">
              ${rows}
            </ul>
          </div>`
        : nothing;
    // Na ordem e sem os escondidos da Ordem dos cartões, como o PDF (reports/report.js)
    const card = {
      resumo: () => html`<div class="panel g-panel g-full" id="cr-resumo">
        ${host._secHead("chart-column", "Resumo", (st.notas || []).join(" "))}
        ${gSummary(icon, st)}
      </div>`,
      quem: () => gWhoCard(host, icon, st, "cr"),
      doses: () => gDosesCard(host, icon, st, "cr"),
      mensal: () => gMonthlyCard(host, icon, st, "cr"),
      pontos: () => gPointsCard(host, icon, st, "cr"),
      demeritos: () => gDemeritsCard(host, icon, st),
      atrasadas: () => gOverdue(host, icon, st, "cr"),
      eventos: () =>
        itemList("eventos", "calendar-days", "Compromissos", `${oneMany(st.compromissosTotal, "compromisso", "compromissos")}.`, st.compromissos.map((c) => rowOf(c.nome, [c.calendario, c.quando, c.local, restOf(c.realizados, c.porVir, until)], accountOf(c.realizados, c.realizados, c.pct, c.porVir, "realizados")))),
      rotinas: () =>
        itemList("rotinas", "repeat", "Rotinas e manutenções", howMany(st.rotinas.length, "item", "itens"), st.rotinas.map((rt) => rowOf(rt.nome, [rt.tipo === "manutencao" ? "Manutenção" : "Rotina", rt.quem, rt.comodos.join(", "), restOf(rt.previstas, rt.porVir, until)], accountOf(rt.feitas, rt.previstas, rt.pct, rt.porVir)))),
      remedios: () =>
        itemList("remedios", "pill", "Remédios", howMany(st.remedios.length, "remédio", "remédios"), st.remedios.map((m) => rowOf(m.nome, [m.quem, m.dose, m.horarios.join(", "), restOf(m.previstas, m.porVir, until)], accountOf(m.tomadas, m.previstas, m.pct, m.porVir, "tomadas")))),
    };
    const setting = (k) => (host._app ? host._app(k, null) : null);
    const ids = reportCards(setting("relatorio_ordem"), setting("relatorio_ocultos"));
    const seenItems = gSeen(ids, card);
    noPdf = gNone(st, seenItems);

    body = html`
      <header class="rep-header${isReading}">
        ${appIcon()}
        <div class="rep-header-t">
          <p class="rep-app"><span class="rep-wm">Cronolog<b>IA</b></span> · agenda da família</p>
          <h2 class="rep-heading">Relatório</h2>
          <p class="rep-meta">${meta.join(" · ")}</p>
        </div>
      </header>

      ${gCards(st, ids, seenItems, (v) => html`<div class="rep-grid${isReading}">${v}</div>`)}

      <footer class="rep-brand${isReading}">
        <span class="rep-bolt" aria-hidden="true">${icon("zap")}</span>
        <span><b class="rep-brand-name">Correr<i>IA</i> Code</b><small>desenvolvimento de softwares</small></span>
      </footer>
    `;
  }

  // Sem a .fold-all-line
  const shut = graphFiltersClosed();
  return html`<section class="page report-screen" aria-busy=${st && busy ? "true" : "false"}>
    ${host._renderHead("Relatório", null, nothing, !host._desk)}
    ${/* O Período no Filtros (o dos Gráficos), e só o Baixar PDF fora */ ""}
    <div class="rep-tools">
      <div class="panel upper-list g-filters"><div class="grouping ${shut ? "is-closed" : ""}">
      <button type="button" class="grouping-l filters-l" id="cr-filtros-l" tabindex="-1" aria-expanded=${shut ? "false" : "true"} @click=${() => closeGraphFilters(!shut, host)}>${icon("sliders-horizontal", "lbl-ic")}<span>Filtros</span>${shut ? html`<span class="grouping-val">· ${periodName(f, new Date(host._now || Date.now()))}</span>` : nothing}${icon("chevron-down", "arrow")}</button>
      ${/* O Período em botões, no lugar da caixa de seleção */ ""}
      ${shut ? nothing : dateRangeField(host, icon, f, st, upd)}
      </div></div>
      ${noPdf
        ? html`<button type="button" class="btn primary rep-pdf" disabled>${icon("download")}Baixar PDF</button>`
        : html`<a class="btn primary rep-pdf" href=${pdfUrl} download=${`cronologia-relatorio-${(st && st.periodo && st.periodo.startYmd) || "periodo"}.pdf`}>${icon("download")}Baixar PDF</a>`}
    </div>
    ${body}
    ${st && !err ? html`<button class="add-line now-order" @click=${() => host._openSheet("relatorio")}>${icon("sliders-horizontal")}Ordem dos cartões</button>` : nothing}
  </section>`;
}
