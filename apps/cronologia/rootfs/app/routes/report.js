// Os Gráficos, o Relatório e a Folha para o médico, na tela e em PDF.
import { NAO_ABRIU } from "../shared/dados-aviso.js";
import { HA_FORA } from "../shared/ha.js";
import { foldText } from "../services/kinds.js";
import { rangeFromKey, cronologiaReportData, cronologiaReportPdf } from "../reports/relatorio.js";
import { cartoesDoRelatorio } from "../reports/relatorio-textos.js";
import { chaveDe } from "../services/medidas-regras.js";
import { FOLHA_DIAS, comecos, dosesDe, pessoasDaFolha, dadosDaFolha, folhaPdf } from "../reports/folha-medica.js";
import { repeteTexto } from "../ai/ferramentas.js";
import { download, log, sendJson } from "../shared/http.js";
import { store, ha, dizer, calStates, arquivos, historico, coded } from "../services/context.js";
import { home } from "../services/wiring.js";
import { fetchEvents, daquiA, nomeDoCal } from "../services/calendars.js";
import { semCaminho } from "../services/attachments.js";
import { comoConta } from "../services/swap-data.js";

export async function handleRelatorio(url, res, pdfMode) {
  try {
    // sem os dados guardados, os números não são verdade
    if (store.arquivo.naoAbriu) return sendJson(res, 502, { error: NAO_ABRIU });
    await ha.whenReady();
    const periodo = url.searchParams.get("periodo") || "30d";
    const inicio = url.searchParams.get("inicio") || "";
    const fim = url.searchParams.get("fim") || "";
    const calId = url.searchParams.get("cal") || "";
    const semana = store.data.app && store.data.app.week_start === 0 ? 0 : 1;
    const r = rangeFromKey(periodo, new Date(), { inicio, fim, semana });
    const prefs = store.data.calendars || {};
    const ids = [...calStates.keys()].filter((id) => {
      if (calId && id !== calId) return false;
      const p = prefs[id];
      return !(p && p.hidden);
    });
    const calendars = [];
    for (const id of ids) {
      const st = calStates.get(id);
      const p = prefs[id] || {};
      const name = p.name || (st && st.attributes && st.attributes.friendly_name) || id;
      let evs = null;
      try {
        evs = await fetchEvents(id, r.startIso, r.endIso);
      } catch (e) {
        log.warn(`Relatório: não li ${id}: ${e.message}`);
      }
      calendars.push({ entity_id: id, name, color: p.color || "", events: evs || [], semResposta: !evs });
    }
    // Nenhum calendário respondeu: o erro com o Tentar de novo, e não um relatório vazio
    if (calendars.length && calendars.every((c) => c.semResposta)) throw coded("ha_error", HA_FORA);
    const scoreOn = !!(store.data.app && store.data.app.score && store.data.app.score.enabled);
    const data = cronologiaReportData({
      calendars,
      checks: store.data.checks || {},
      score: store.data.score || null,
      scoreOn,
      startYmd: r.startYmd,
      endYmd: r.endYmd,
      dias: r.dias,
      calId,
      historico: historico.ler(),
      ix: home.index || null, // As Rotinas atrasadas por cômodo, do índice de agora
      ...comoConta(),
      ocultos: Object.keys(prefs).filter((id) => prefs[id] && prefs[id].hidden),
      pessoas: (home.index && home.index.people) || [],
      semana,
    });
    if (!pdfMode) return sendJson(res, 200, { ...data, periodoLabel: r.label });
    // O PDF é da casa toda; só com o cal ele diz de qual
    const calLabel = calId ? (calendars[0] && calendars[0].name) || calId : "";
    const accent = url.searchParams.get("cor") || "#62B5FF";
    const { relatorio_ordem, relatorio_ocultos } = store.data.app; // A Ordem dos cartões, a mesma da tela
    const body = cronologiaReportPdf(data, { periodLabel: r.label, calLabel, accent, cartoes: cartoesDoRelatorio(relatorio_ordem, relatorio_ocultos) });
    download(res, body, "application/pdf", `cronologia-relatorio-${r.startYmd}.pdf`);
  } catch (err) {
    sendJson(res, 500, { error: dizer(err) });
  }
}

/**
 * Levar para o médico, só pela tela: GET /api/folha-medica (quem tem remédio ou medida, as receitas dos Anexos e quando cada remédio começou);
 * /api/folha-medica.pdf?quem=&dias=&cor=, a folha. Um calendário que não responde não some calado: a tela e a folha dizem.
 */
export async function handleFolha(url, res, pdf) {
  try {
    const de = daquiA(-FOLHA_DIAS);
    const cals = [...home.tracked.keys()].filter((id) => calStates.has(id));
    const lidos = await Promise.all(cals.map((id) => fetchEvents(id, de.toISOString(), daquiA(400).toISOString()).then((evs) => dosesDe(id, evs), () => null)));
    // o que não respondeu só faz falta se tem remédio nele
    const tem = new Set([...home.occurrences()].filter((o) => o.k.kind === "remedio").map((o) => o.cal));
    const fora = cals.filter((id, i) => !lidos[i] && (tem.has(id) || !home.leu(id))).map(nomeDoCal);
    const ocorrencias = lidos.flatMap((x) => x || []);
    const medidas = home.medidas.opcoes().on ? home.medidas.todas : {};
    if (fora.length && !ocorrencias.length && !Object.keys(medidas).length) throw coded("ha_error", HA_FORA);
    if (!pdf) {
      const receitas = (itens) => itens.flatMap((c) => arquivos.lista(c)).filter((a) => a.rotulo === "receita").sort((a, b) => b.em.localeCompare(a.em)).map(semCaminho);
      const pessoas = pessoasDaFolha({ ocorrencias, nomeDoCal, medidas });
      return sendJson(res, 200, { pessoas: pessoas.map((p) => ({ nome: p.nome, receitas: receitas(p.itens), remedios: comecos({ ocorrencias, nomeDoCal, quem: p.nome, lido: +de }) })), fora });
    }
    const q = url.searchParams;
    const quem = String(q.get("quem") || "").slice(0, 60);
    const folha = dadosDaFolha({ ocorrencias, checks: store.data.checks || {}, nomeDoCal, quem, medidas: medidas[chaveDe(medidas, quem)] || [], dias: q.get("dias"), late: home.settings().atraso, lido: +de, repete: repeteTexto, fora });
    if (!folha.emUso.length && !folha.parou.length && !folha.medidas.length) return sendJson(res, 404, { error: "Nenhum remédio nem medida dessa pessoa no período." });
    download(res, folhaPdf(folha, { accent: q.get("cor") || "" }), "application/pdf", `remedios-${foldText(folha.quem).replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "") || "pessoa"}-${folha.ate}.pdf`);
  } catch (err) {
    sendJson(res, 502, { error: dizer(err) });
  }
}
