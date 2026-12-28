// Telas Gráficos e Relatório (com Baixar PDF) do CronologIA — padronizadas com ResolvIA, MemorIA e InventarIA.
import { html, nothing } from "../../../vendor/lit-all.min.js";
import { contaDe, restoDe, umMuitos, cartoesDoRelatorio } from "../../../../rootfs/app/reports/relatorio-textos.js";
import { deNovo } from "../../shared/busca.js";
import { appIcon } from "../../components/appicon.js";
import {
  gResumo, gVistos, gNenhum, gCartoes, nomePeriodo, periodoField, grafFiltrosFechado, grafFiltrosFechar, gQuemCartao, gDosesCartao,
  gMensalCartao, gPontosCartao, gAtrasadas,
} from "./charts.js";

/** O relatório leva sempre tudo; fica o período, só na hora. É sempre da casa toda. */
export function relFiltroInicial() {
  return { periodo: "mes", inicio: "", fim: "" };
}
// o aparelho (o Filtros dos Gráficos fechado, grafFiltrosFechado)
export function aparelho() {
  try {
    return globalThis.localStorage || null;
  } catch {
    return null;
  }
}

const pad2 = (n) => String(n).padStart(2, "0");
const quandoAgora = (d) => `${pad2(d.getDate())}/${pad2(d.getMonth() + 1)}/${d.getFullYear()} às ${pad2(d.getHours())}:${pad2(d.getMinutes())}`;

export function renderCronologiaRelatorio(host, icon) {
  const f = host._relFiltro || relFiltroInicial();
  const st = host._relData;
  const busy = !!host._relBusy;
  const err = host._relErr || "";

  const upd = (patch) => {
    host._relFiltro = { ...f, ...patch };
    host._loadGrafRel("rel", true);
    host.requestUpdate();
  };

  const pdfUrl = host.api && host.api.reportPdfUrl ? host.api.reportPdfUrl(host._relQuery ? host._relQuery() : "") : "#";

  let body;
  let semPdf = false; // Com todos os cartões escondidos não há o que baixar (como no ResolvIA)
  if (err) {
    body = deNovo(err, () => host._loadGrafRel("rel", true));
  } else if (!st) {
    // Como nos Gráficos, o esqueleto só na primeira vez; ao filtrar, o relatório de antes fica (.lendo)
    body = html`<p class="sr-only">Montando relatório…</p>
      <div class="panel skeleton" aria-busy="true" aria-hidden="true">
        <div class="skel-bar" style="width:38%"></div>
        <div class="g-kpis"><div class="skel-kpi"></div><div class="skel-kpi"></div><div class="skel-kpi"></div><div class="skel-kpi"></div></div>
        <div class="skel-bar" style="width:86%"></div>
        <div class="skel-bar" style="width:68%"></div>
      </div>`;
  } else {
    const { ate, listas } = st.periodo;
    const meta = [st.periodoLabel || `${st.periodo.startBr} a ${st.periodo.endBr}`, umMuitos(st.resumo.total, "registro", "registros"), quandoAgora(new Date(host._now || Date.now()))];
    const lendo = busy ? " lendo" : "";
    // uma linha das três listas: o nome e a conta (até agora; o que falta do período vai embaixo, com os detalhes)
    const linhaDe = (nome, detalhes, conta) => html`<li>
      <span class="rep-main"><b>${nome}</b><small>${detalhes.filter(Boolean).join(" · ")}</small></span>
      <span class="rep-right">${conta}</span>
    </li>`;
    const quantos = (n, um, muitos) => `${umMuitos(n, um, muitos)}${listas ? `, desde ${listas}` : ""}.`;
    const lista = (id, ic, titulo, sub, linhas) =>
      linhas.length
        ? html`<div class="panel" id="cr-${id}">
            ${host._secHead(ic, titulo, sub)}
            <ul class="rep-list">
              ${linhas}
            </ul>
          </div>`
        : nothing;
    // Na ordem e sem os escondidos da Ordem dos cartões, como o PDF (reports/relatorio.js)
    const cartao = {
      resumo: () => html`<div class="panel g-panel g-full" id="cr-resumo">
        ${host._secHead("chart-column", "Resumo", (st.notas || []).join(" "))}
        ${gResumo(icon, st)}
      </div>`,
      quem: () => gQuemCartao(host, icon, st, "cr"),
      doses: () => gDosesCartao(host, icon, st, "cr"),
      mensal: () => gMensalCartao(host, icon, st, "cr"),
      pontos: () => gPontosCartao(host, icon, st, "cr"),
      atrasadas: () => gAtrasadas(host, icon, st, "cr"),
      eventos: () =>
        lista("eventos", "calendar-days", "Compromissos", `${umMuitos(st.compromissosTotal, "compromisso", "compromissos")}.`, st.compromissos.map((c) => linhaDe(c.nome, [c.calendario, c.quando, c.local, restoDe(c.realizados, c.porVir, ate)], contaDe(c.realizados, c.realizados, c.pct, c.porVir, "realizados")))),
      rotinas: () =>
        lista("rotinas", "repeat", "Rotinas e manutenções", quantos(st.rotinas.length, "item", "itens"), st.rotinas.map((rt) => linhaDe(rt.nome, [rt.tipo === "manutencao" ? "Manutenção" : "Rotina", rt.quem, rt.comodos.join(", "), restoDe(rt.previstas, rt.porVir, ate)], contaDe(rt.feitas, rt.previstas, rt.pct, rt.porVir)))),
      remedios: () =>
        lista("remedios", "pill", "Remédios", quantos(st.remedios.length, "remédio", "remédios"), st.remedios.map((m) => linhaDe(m.nome, [m.quem, m.dose, m.horarios.join(", "), restoDe(m.previstas, m.porVir, ate)], contaDe(m.tomadas, m.previstas, m.pct, m.porVir, "tomadas")))),
    };
    const ajuste = (k) => (host._app ? host._app(k, null) : null);
    const ids = cartoesDoRelatorio(ajuste("relatorio_ordem"), ajuste("relatorio_ocultos"));
    const vistos = gVistos(ids, cartao);
    semPdf = gNenhum(st, vistos);

    body = html`
      <header class="rep-cab${lendo}">
        ${appIcon()}
        <div class="rep-cab-t">
          <p class="rep-app"><span class="rep-wm">Cronolog<b>IA</b></span> · agenda da família</p>
          <h2 class="rep-tit">Relatório</h2>
          <p class="rep-meta">${meta.join(" · ")}</p>
        </div>
      </header>

      ${gCartoes(st, ids, vistos, (v) => html`<div class="rep-grade${lendo}">${v}</div>`)}

      <footer class="rep-marca${lendo}">
        <span class="rep-raio" aria-hidden="true">${icon("zap")}</span>
        <span><b class="rep-marca-nome">Correr<i>IA</i> Code</b><small>desenvolvimento de softwares</small></span>
      </footer>
    `;
  }

  // Sem a .dobrar-linha
  const shut = grafFiltrosFechado();
  return html`<section class="page relatorio-tela" aria-busy=${st && busy ? "true" : "false"}>
    ${host._renderHead("Relatório", null, nothing, !host._desk)}
    ${/* O Período no Filtros (o dos Gráficos), e só o Baixar PDF fora */ ""}
    <div class="rep-tools">
      <div class="panel alto-lista g-filtros"><div class="agrupar ${shut ? "fechado" : ""}">
      <button type="button" class="agrupar-l filtros-l" id="cr-filtros-l" tabindex="-1" aria-expanded=${shut ? "false" : "true"} @click=${() => grafFiltrosFechar(!shut, host)}>${icon("sliders-horizontal", "lbl-ic")}<span>Filtros</span>${shut ? html`<span class="agrupar-val">· ${nomePeriodo(f, new Date(host._now || Date.now()))}</span>` : nothing}${icon("chevron-down", "seta")}</button>
      ${/* O Período em botões, no lugar da caixa de seleção */ ""}
      ${shut ? nothing : periodoField(host, icon, f, st, upd)}
      </div></div>
      ${semPdf
        ? html`<button type="button" class="btn primary rep-pdf" disabled>${icon("download")}Baixar PDF</button>`
        : html`<a class="btn primary rep-pdf" href=${pdfUrl} download=${`cronologia-relatorio-${(st && st.periodo && st.periodo.startYmd) || "periodo"}.pdf`}>${icon("download")}Baixar PDF</a>`}
    </div>
    ${body}
    ${st && !err ? html`<button class="add-line now-order" @click=${() => host._openSheet("relatorio")}>${icon("sliders-horizontal")}Ordem dos cartões</button>` : nothing}
  </section>`;
}
