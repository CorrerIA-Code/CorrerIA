// Os Gráficos, o Relatório e a Folha para o médico, na tela e em PDF.
import { DID_NOT_OPEN } from "../shared/data-notice.js";
import { HA_DOWN } from "../shared/ha.js";
import { foldText } from "../services/kinds.js";
import { rangeFromKey, cronologiaReportData, cronologiaReportPdf } from "../reports/report.js";
import { reportCards } from "../reports/report-texts.js";
import { keyOf } from "../services/measure-rules.js";
import { MAX_SHEET_DAYS, SHEET_DAYS, beginnings, dosesOf, sheetPeople, sheetData, pdfSheet } from "../reports/doctor-sheet.js";
import { repeatText } from "../ai/tool-values.js";
import { download, log, sendJson } from "../shared/http.js";
import { store, ha, say, calStates, files, historyLog, coded } from "../services/context.js";
import { home } from "../services/wiring.js";
import { fetchEvents, inTime, nameOfCal } from "../services/calendars.js";
import { noPath } from "../services/attachments.js";
import { howCounts } from "../services/swap-data.js";
import { historyStopped } from "../services/month-history.js";
import { toIsoDay } from "../shared/dates.js";
import { NAME } from "../shared/text-sizes.js";

const YEAR = 366;
/** Os eventos do período, um ano por vez: dez anos de um calendário cheio não vêm numa resposta só. O de vários dias, na virada, vem nas duas. */
async function readByYear(id, { startYmd: from, endIso: until, dias: days }) {
  const [year, month, day] = from.split("-").map(Number);
  const start = (n) => `${toIsoDay(new Date(year, month - 1, day + n))}T00:00:00`;
  const all = new Map();
  for (let n = 0; n < days; n += YEAR) for (const e of await fetchEvents(id, start(n), n + YEAR < days ? start(n + YEAR) : until)) all.set(`${e.uid || e.summary}|${e.recurrence_id || ""}|${e.start}`, e);
  return [...all.values()];
}
/** O placar com os pontos do período que já foram para o arquivo (data/old-records.js). */
function withOldPoints({ data: { score }, antigas: old }, { startIso: from }) {
  return score ? { ...score, entries: [...old.pointsFrom(Date.parse(from)), ...score.entries] } : null;
}

export async function handleReport(url, res, pdfMode) {
  try {
    // sem os dados guardados, os números não são verdade
    if (store.arquivo.naoAbriu) return sendJson(res, 502, { error: DID_NOT_OPEN });
    await ha.whenReady();
    const dateRange = url.searchParams.get("periodo") || "30d";
    const start = url.searchParams.get("inicio") || "";
    const end = url.searchParams.get("fim") || "";
    const calId = url.searchParams.get("cal") || "";
    const week = store.data.app && store.data.app.week_start === 0 ? 0 : 1;
    const r = rangeFromKey(dateRange, new Date(), { inicio: start, fim: end, semana: week });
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
        evs = await readByYear(id, r);
      } catch (e) {
        log.warn(`Relatório: não li ${id}: ${e.message}`);
      }
      calendars.push({ entity_id: id, name, color: p.color || "", events: evs || [], semResposta: !evs });
    }
    // Nenhum calendário respondeu: o erro com o Tentar de novo, e não um relatório vazio
    if (calendars.length && calendars.every((c) => c.semResposta)) throw coded("ha_error", HA_DOWN);
    const scoreOn = !!(store.data.app && store.data.app.score && store.data.app.score.enabled);
    const data = cronologiaReportData({
      calendars,
      checks: store.data.checks || {},
      score: withOldPoints(store, r),
      scoreOn,
      startYmd: r.startYmd,
      endYmd: r.endYmd,
      dias: r.dias,
      calId,
      historico: historyLog.ler(),
      parado: historyStopped(),
      ix: home.index || null, // As Rotinas atrasadas por cômodo, do índice de agora
      ...howCounts(),
      ocultos: Object.keys(prefs).filter((id) => prefs[id] && prefs[id].hidden),
      pessoas: (home.index && home.index.people) || [],
      semana: week,
    });
    if (!pdfMode) return sendJson(res, 200, { ...data, periodoLabel: r.label });
    // O PDF é da casa toda; só com o cal ele diz de qual
    const calLabel = calId ? (calendars[0] && calendars[0].name) || calId : "";
    const accent = url.searchParams.get("cor") || "#62B5FF";
    const { relatorio_ordem: reportOrder, relatorio_ocultos: reportHidden } = store.data.app; // A Ordem dos cartões, a mesma da tela
    const body = cronologiaReportPdf(data, { periodLabel: r.label, calLabel, accent, cartoes: reportCards(reportOrder, reportHidden) });
    download(res, body, "application/pdf", `cronologia-relatorio-${r.startYmd}.pdf`);
  } catch (err) {
    sendJson(res, 500, { error: say(err) });
  }
}

/**
 * Levar para o médico, só pela tela: GET /api/folha-medica (quem tem remédio ou medida, as receitas dos Anexos e quando cada remédio começou);
 * /api/folha-medica.pdf?quem=&dias=&cor=, a folha. Um calendário que não responde não some calado: a tela e a folha dizem.
 */
export async function handleSheet(url, res, pdf) {
  try {
    const days = Math.min(MAX_SHEET_DAYS, Math.round(Number(url.searchParams.get("dias"))) || 0);
    const src = inTime(-Math.max(SHEET_DAYS, days));
    const cals = [...home.tracked.keys()].filter((id) => calStates.has(id));
    const readSet = await Promise.all(cals.map((id) => fetchEvents(id, src.toISOString(), inTime(400).toISOString()).then((evs) => dosesOf(id, evs), () => null)));
    // o que não respondeu só faz falta se tem remédio nele
    const has = new Set([...home.occurrences()].filter((o) => o.k.kind === "remedio").map((o) => o.cal));
    const outside = cals.filter((id, i) => !readSet[i] && (has.has(id) || !home.leu(id))).map(nameOfCal);
    const instances = readSet.flatMap((x) => x || []);
    const measurements = home.medidas.opcoes().on ? home.medidas.todas : {};
    if (outside.length && !instances.length && !Object.keys(measurements).length) throw coded("ha_error", HA_DOWN);
    if (!pdf) {
      const recipes = (items) => items.flatMap((c) => files.lista(c)).filter((a) => a.rotulo === "receita").sort((a, b) => b.em.localeCompare(a.em)).map(noPath);
      const peopleList = sheetPeople({ ocorrencias: instances, nomeDoCal: nameOfCal, medidas: measurements });
      return sendJson(res, 200, { pessoas: peopleList.map((p) => ({ nome: p.nome, receitas: recipes(p.itens), remedios: beginnings({ ocorrencias: instances, nomeDoCal: nameOfCal, quem: p.nome, lido: +src }) })), fora: outside, marcas_desde: store.antigas.desde });
    }
    const q = url.searchParams;
    const who = String(q.get("quem") || "").slice(0, NAME);
    const sheet = sheetData({ ocorrencias: instances, checks: { ...store.antigas.marksFrom(+src), ...store.data.checks }, marcasDesde: store.antigas.desde, nomeDoCal: nameOfCal, quem: who, medidas: measurements[keyOf(measurements, who)] || [], dias: q.get("dias"), late: home.settings().atraso, lido: +src, repete: repeatText, fora: outside });
    if (!sheet.emUso.length && !sheet.parou.length && !sheet.medidas.length) return sendJson(res, 404, { error: "Nenhum remédio nem medida dessa pessoa no período." });
    download(res, pdfSheet(sheet, { accent: q.get("cor") || "" }), "application/pdf", `remedios-${foldText(sheet.quem).replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "") || "pessoa"}-${sheet.ate}.pdf`);
  } catch (err) {
    sendJson(res, 502, { error: say(err) });
  }
}
