// As contas dos Gráficos e do Relatório em palavras, as mesmas na tela e no PDF. A tela também importa este arquivo: nada do Node aqui.
import { thousands } from "../services/kinds.js";

const num = (v) => thousands(Number(v || 0));
const monthDay = (ymd) => `${ymd.slice(8, 10)}/${ymd.slice(5, 7)}`;
/** «1 dose», «1.456 doses». */
export const oneMany = (n, one, many) => `${num(n)} ${n === 1 ? one : many}`;

/** A conta de uma linha: «8/9 (89%)»; sem nada vencido até agora, «3 por vir» (uma vez só, «por vir»). */
export const accountOf = (done, src, pct, upcoming = 0, whichOnes = "feitas") => (src || !upcoming ? `${done} de ${src} ${whichOnes} (${pct}%)` : upcoming === 1 ? "por vir" : `${num(upcoming)} por vir`);

/** O que falta dela no período: «mais 8 até o dia 31» (ate: o periodo.ate); sem nada vencido, a conta já diz. */
export const restOf = (src, upcoming, until) => (src && upcoming ? `mais ${num(upcoming)} ${until}` : "");

/**
 * Os quatro cartões do Resumo, iguais nos Gráficos, no Relatório e no PDF: [{id, ic, nome, valor, anel, linhas}]. anel:
 * [feitos, de quantos] ou null; as porcentagens contam até agora, e o que falta do período vai na linha de baixo.
 */
export function summaryCards(r, { ate: until = "" } = {}) {
  const account = (id, ic, name, done, src, upcoming, pct, one, many, nothingVal) => ({
    id,
    ic,
    nome: name,
    valor: src ? `${pct}%` : "—",
    anel: src ? [done, src] : null,
    linhas: src ? [`${num(done)} de ${oneMany(src, one, many)}`, restOf(src, upcoming, until)].filter(Boolean) : [upcoming ? `${num(upcoming)} por vir ${until}` : nothingVal],
  });
  const nothingVal = (t) => (r.semMarcas ? "Sem registro" : t);
  return [
    { id: "total", ic: "calendar-range", nome: "Tudo na agenda", valor: num(r.total), anel: null, linhas: [`${String(r.mediaDia).replace(".", ",")} por dia`] },
    account("compromissos", "calendar-days", "Compromissos", r.eventosRealizados, r.eventosRealizados, r.eventosPorVir, r.eventosPct, "realizado", "realizados", "Nenhum"),
    account("rotinas", "spray-can", "Rotinas", r.rotinasFeitas, r.rotinasTotal, r.rotinasPorVir, r.rotinasPct, "feita", "feitas", nothingVal("Nenhuma")),
    account("remedios", "pill", "Remédios", r.remediosTomados, r.remediosTotal, r.remediosPorVir, r.remediosPct, "tomado", "tomados", nothingVal("Nenhum")),
  ];
}

// ------------------------------------------------------------------ os cartões, na ordem da casa

/**
 * Os cartões do Relatório, na ordem de sempre, com o ícone e o nome da linha da Ordem dos cartões. A ordem e os escondidos da casa ficam nos ajustes
 * do app (relatorio_ordem, relatorio_ocultos), à parte dos Gráficos; a tela e o PDF saem iguais.
 */
export const REPORT_CARDS = [
  { id: "resumo", ic: "chart-column", titulo: "Resumo" },
  { id: "quem", ic: "users", titulo: "Quem faz o quê" },
  { id: "doses", ic: "pill", titulo: "Doses de remédio" },
  { id: "mensal", ic: "chart-column", titulo: "Feito × esperado por mês" },
  { id: "pontos", ic: "trophy", titulo: "Pontos por pessoa" },
  { id: "demeritos", ic: "thumbs-down", titulo: "Deméritos" },
  { id: "atrasadas", ic: "door-open", titulo: "Rotinas atrasadas por cômodo" },
  { id: "eventos", ic: "calendar-days", titulo: "Compromissos" },
  { id: "rotinas", ic: "repeat", titulo: "Rotinas e manutenções" },
  { id: "remedios", ic: "pill", titulo: "Remédios" },
];

/** A ordem guardada primeiro (sem repetir e sem os que não existem mais); um cartão que ela não tem, um novo, no fim. */
export function orderOfCards(stored, allItems) {
  const stays = (Array.isArray(stored) ? stored : []).filter((id, i, a) => allItems.includes(id) && a.indexOf(id) === i);
  return [...stays, ...allItems.filter((id) => !stays.includes(id))];
}

/** Com todos os cartões escondidos (o Agora, os Gráficos, o Relatório e o PDF): a frase dos outros apps. */
export const NO_CARDS = "Todos os cartões estão escondidos. Mostre algum em Ordem dos cartões.";
/** Os ids dos cartões do Relatório à vista, na ordem da casa (os ajustes relatorio_ordem e relatorio_ocultos). */
export function reportCards(order, hiddenItems) {
  return orderOfCards(order, REPORT_CARDS.map((c) => c.id)).filter((id) => !(hiddenItems || []).includes(id));
}

// ------------------------------------------------------------------ o calendário das doses

const LETTERS = ["D", "S", "T", "Q", "Q", "S", "S"];
/** As letras dos dias, na ordem da opção Semana (0: de domingo; 1: de segunda). */
export const weekLetters = (week = 1) => LETTERS.map((_, i) => LETTERS[(i + week) % 7]);

/** Os dias das doses em semanas de 7 (null: fora do período), na ordem da opção Semana. */
export function doseWeeks(days, week = 1) {
  const before = (new Date(`${days[0].dia}T12:00:00`).getDay() - week + 7) % 7;
  const cel = [...Array(before).fill(null), ...days];
  while (cel.length % 7) cel.push(null);
  return Array.from({ length: cel.length / 7 }, (_, i) => cel.slice(i * 7, i * 7 + 7));
}

/** As datas em cima de um pedaço do calendário: a do primeiro dia na primeira semana e a do último na última; com menos de
 *  três semanas não cabem duas, e a primeira diz as duas. */
export function topDates(weekList) {
  const days = weekList.flat().filter(Boolean);
  const [src, until] = [monthDay(days[0].dia), monthDay(days[days.length - 1].dia)];
  return weekList.map((_, i) => (weekList.length < 3 ? (i ? "" : src === until ? src : `${src} a ${until}`) : i === 0 ? src : i === weekList.length - 1 ? until : ""));
}

/** A cor do quadrado de um dia: esquecida, atraso, ok, nada (sem dose) ou sem (sem registro). */
export const dayState = (c) => (c.sem ? "sem" : c.p ? "esquecida" : c.a ? "atraso" : c.t ? "ok" : "nada");

/** Um dia em palavras: «16/12: 1 esquecida, 2 no horário». */
export function dayText(c) {
  const parts = c.sem ? ["sem registro"] : [c.p ? oneMany(c.p, "esquecida", "esquecidas") : "", c.a ? `${c.a} com atraso` : "", c.t ? `${c.t} no horário` : ""].filter(Boolean);
  return `${monthDay(c.dia)}: ${parts.join(", ") || "nenhuma dose"}`;
}

/** Os dias com dose esquecida: «Esquecidas em 16/12 e 18/12.»; com mais de `max`, «… e mais 3 dias.»; sem nenhum, "". */
export function forgottenDays(days, max = 40) {
  const ds = days.filter((c) => c.p).map((c) => monthDay(c.dia));
  if (!ds.length) return "";
  const rest = ds.length - max;
  const end = rest > 0 ? `mais ${oneMany(rest, "dia", "dias")}` : ds.pop();
  const before = rest > 0 ? ds.slice(0, max) : ds;
  return `Esquecidas em ${before.length ? `${before.join(", ")} e ` : ""}${end}.`;
}
