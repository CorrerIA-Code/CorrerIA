// O histórico do mês, fechado de hora em hora, para os Gráficos e o Relatório.
import { cronologiaReportData } from "../reports/report.js";
import { homeYear } from "./year.js";
import { daysSummary, sumDays, indicators, silentCalendars, MARK_DAYS } from "../data/history.js";
import { log } from "../shared/http.js";
import { store, calStates, historyLog } from "./context.js";
import { home } from "./wiring.js";
import { fetchEvents, nameOfCal } from "./calendars.js";
import { howCounts } from "./swap-data.js";
import { toIsoDay } from "../shared/dates.js";

/**
 * Fecha no histórico os dias que faltam (ontem; na primeira vez, os 90 de antes), pelos eventos e as marcações. Roda sozinho (30 s depois de começar
 * e a cada hora), nunca dentro de um pedido; um calendário que não respondeu deixa para a próxima vez, para não contar como esquecido o que não foi
 * lido, e os Gráficos dizem qual (historyStopped). Ao fechar um dia, relê os que ainda têm as marcações e acerta os já fechados (a rotina de anteontem marcada ontem).
 */
let closing = null;
let silent = []; // os calendários que não responderam na última vez
export function closeHistory() {
  if (closing) return closing;
  closing = (async () => {
    try {
      const today = toIsoDay(new Date());
      const missing = historyLog.falta(today);
      const ids = [...calStates.keys()];
      if (!missing || !ids.length) return;
      const [since, until] = missing;
      const brands = sumDays(today, 1 - MARK_DAYS);
      const start = new Date(`${brands}T00:00:00`).toISOString();
      const end = new Date(`${sumDays(until, 1)}T00:00:00`).toISOString();
      const calendars = [];
      const failed = [];
      for (const id of ids) {
        try {
          calendars.push({ entity_id: id, events: await fetchEvents(id, start, end) });
        } catch (err) {
          log.warn(`Histórico dos gráficos: ${id}: ${err.message}`);
          failed.push(id);
        }
      }
      silent = failed;
      if (failed.length) return log.warn(`Histórico dos gráficos: ${failed.join(", ")} sem resposta, nenhum dia fechado (tento de novo daqui a uma hora)`);
      const days = daysSummary({ calendars, checks: store.data.checks || {}, desde: brands, ate: until, copias: (home.index || {}).copias, ...howCounts() });
      historyLog.fechar(days, since, until);
      const matched = historyLog.acertar(days);
      log.info(`Histórico dos gráficos: ${since === until ? `o dia ${since}` : `de ${since} a ${until}`} fechado${matched ? `; dias acertados: ${matched}` : ""}`);
    } catch (err) {
      log.warn(`Histórico dos gráficos: ${err.message} (tento de novo daqui a uma hora)`);
    } finally {
      closing = null;
    }
  })();
  return closing;
}

/** Quem segura o fechamento dos dias, numa frase («o calendário Escola não respondeu»), ou "" quando ninguém. */
export const historyStopped = () => (silent.length ? silentCalendars(silent.map(nameOfCal)) : "");

/**
 * A ferramenta indicadores: o histórico dos 30 dias até ontem, o índice de agora e, com o placar, os pontos; Os compromissos dos 7 dias, que a
 * ferramenta lê na hora.
 */
export function indicatorsNow({ graficos: charts = false, compromissos: appointments = null, semResposta: noResponse = [], ano: year = 0 } = {}) {
  if (year) return homeYear({ h: historyLog.ler(), fora: new Set(Object.entries(store.data.calendars || {}).filter(([, p]) => p && p.hidden).map(([id]) => id)), ano: year, parado: historyStopped() });
  const today = toIsoDay(new Date());
  const scoreOn = !!(store.data.app && store.data.app.score && store.data.app.score.enabled);
  const pointList = scoreOn ? cronologiaReportData({ score: store.data.score || null, scoreOn, startYmd: sumDays(today, -29), endYmd: today }) : null;
  return indicators({ hoje: today, h: historyLog.ler(), ix: home.index || {}, pontos: pointList, comGraficos: charts, compromissos: appointments, semResposta: noResponse, parado: historyStopped() });
}
