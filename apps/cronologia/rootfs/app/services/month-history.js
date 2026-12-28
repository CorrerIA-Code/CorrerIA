// O histórico do mês, fechado de hora em hora, para os Gráficos e o Relatório.
import { cronologiaReportData } from "../reports/relatorio.js";
import { anoDaCasa } from "./ano.js";
import { resumoDosDias, somaDias, ymdDe, indicadores, DIAS_MARCAS } from "../data/historico.js";
import { log } from "../shared/http.js";
import { store, calStates, historico } from "./context.js";
import { home } from "./wiring.js";
import { fetchEvents } from "./calendars.js";
import { comoConta } from "./swap-data.js";

/**
 * Fecha no histórico os dias que faltam (ontem; na primeira vez, os 90 de antes), pelos eventos e as marcações. Roda sozinho (30 s depois de começar
 * e a cada hora), nunca dentro de um pedido; um calendário que não respondeu deixa para a próxima vez, para não contar como esquecido o que não foi
 * lido. Ao fechar um dia, relê os que ainda têm as marcações e acerta os já fechados (a rotina de anteontem marcada ontem).
 */
let fechando = null;
export function fecharHistorico() {
  if (fechando) return fechando;
  fechando = (async () => {
    try {
      const hoje = ymdDe(new Date());
      const falta = historico.falta(hoje);
      const ids = [...calStates.keys()];
      if (!falta || !ids.length) return;
      const [desde, ate] = falta;
      const marcas = somaDias(hoje, 1 - DIAS_MARCAS);
      const inicio = new Date(`${marcas}T00:00:00`).toISOString();
      const fim = new Date(`${somaDias(ate, 1)}T00:00:00`).toISOString();
      const calendars = [];
      for (const id of ids) calendars.push({ entity_id: id, events: await fetchEvents(id, inicio, fim) });
      const dias = resumoDosDias({ calendars, checks: store.data.checks || {}, desde: marcas, ate, copias: (home.index || {}).copias, ...comoConta() });
      historico.fechar(dias, desde, ate);
      const acertados = historico.acertar(dias);
      log.info(`Histórico dos gráficos: ${desde === ate ? `o dia ${desde}` : `de ${desde} a ${ate}`} fechado${acertados ? `; dias acertados: ${acertados}` : ""}`);
    } catch (err) {
      log.warn(`Histórico dos gráficos: ${err.message} (tento de novo daqui a uma hora)`);
    } finally {
      fechando = null;
    }
  })();
  return fechando;
}

/**
 * A ferramenta indicadores: o histórico dos 30 dias até ontem, o índice de agora e, com o placar, os pontos; Os compromissos dos 7 dias, que a
 * ferramenta lê na hora.
 */
export function indicadoresAgora({ graficos = false, compromissos = null, semResposta = [], ano = 0 } = {}) {
  if (ano) return anoDaCasa({ h: historico.ler(), fora: new Set(Object.entries(store.data.calendars || {}).filter(([, p]) => p && p.hidden).map(([id]) => id)), ano });
  const hoje = ymdDe(new Date());
  const scoreOn = !!(store.data.app && store.data.app.score && store.data.app.score.enabled);
  const pontos = scoreOn ? cronologiaReportData({ score: store.data.score || null, scoreOn, startYmd: somaDias(hoje, -29), endYmd: hoje }) : null;
  return indicadores({ hoje, h: historico.ler(), ix: home.index || {}, pontos, comGraficos: graficos, compromissos, semResposta });
}
