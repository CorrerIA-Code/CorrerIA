// O sinal (bom, ruim ou neutro) e a frase do alto de Por lista, Por cômodo, Por bens (ou Por equipamento), Por prazo e Quem faz. Os mesmos na tela
// (frontend/src/screens/charts.js), no Relatório (reports/report.js: a página e o PDF) e na ferramenta indicadores (services/trends.js). Só
// conta: puro.

const oneTwo = (n, one, many) => `${n} ${n === 1 ? one : many}`;

/** "Cozinha · 2 atrasados · 3 a mais em 7 dias" (ao lado do nome, em Por lista e nos lugares; antes: o cômodo do equipamento). */
export const subPlace = (late, d7, before = "") =>
  [before, late ? oneTwo(late, "atrasado", "atrasados") : "", d7 ? `${Math.abs(d7)} a ${d7 > 0 ? "mais" : "menos"} em 7 dias` : ""].filter(Boolean).join(" · ");

/**
 * As partes de um todo em %, que juntas dão 100 (93% e 8% davam 101): cada uma sem a fração, e o que falta vai para as de maior fração. O que existe
 * nunca é 0%.
 */
export function percents(ns) {
  const todo = ns.reduce((s, n) => s + n, 0);
  if (!todo) return ns.map(() => 0);
  const hundred = ns.map((n) => (n / todo) * 100);
  const out = hundred.map((p) => (p ? Math.max(1, Math.floor(p)) : 0));
  const missing = 100 - out.reduce((s, p) => s + p, 0);
  const order = hundred.map((p, i) => [p - out[i], i]).filter(([, i]) => out[i]).sort((a, b) => b[0] - a[0]);
  if (missing > 0) for (const [, i] of order.slice(0, missing)) out[i]++;
  else out[out.indexOf(Math.max(...out))] += missing; // muitas partes de 1%: elas saem da maior
  return out;
}

/** Quanto o todo mudou em 7 dias: a soma de um mapa {id: d7}; null sem o retrato de lá (sem tendência). */
export const sumD7 = (mapData) => (mapData && Object.keys(mapData).length ? Object.values(mapData).reduce((n, d) => n + (Number(d) || 0), 0) : null);

/** "Cozinha +2, Sala +1, Banheiro +1 e mais 2": os primeiros 3, do maior, com o número de cada um (uma tarefa em dois cômodos conta nos dois, por isso nada de somar). */
const whichOnes = (rows) => {
  const rs = [...rows].sort((a, b) => Math.abs(b.d7) - Math.abs(a.d7));
  return rs.slice(0, 3).map((r) => `${r.name} ${r.d7 > 0 ? `+${r.d7}` : `−${-r.d7}`}`).join(", ") + (rs.length > 3 ? ` e mais ${rs.length - 3}` : "");
};

/**
 * Por lista e os lugares: rows [{name, d7?}] e d7, quanto o todo mudou em 7 dias (null sem o retrato de lá). Cresceu: ruim,
 * com onde cresceu; diminuiu: bom, com onde diminuiu; igual: neutro; sem histórico, sem frase (as atrasadas já ficam em
 * vermelho em cada linha, no Resumo e em Por prazo).
 */
export function signalPlaces(rows, d7) {
  // (o retrato de hoje pode ser de uns minutos antes: cresceu só onde ainda há pendência)
  const more = rows.filter((r) => r.d7 > 0);
  if (d7 > 0 && more.length) return { sinal: "ruim", frase: `Crescendo em 7 dias: ${whichOnes(more)}` };
  if (d7 < 0) {
    const less = rows.filter((r) => r.d7 < 0);
    return { sinal: "bom", frase: `Diminuindo em 7 dias${less.length ? `: ${whichOnes(less)}` : ""}` };
  }
  if (d7 === 0) return { sinal: "neutro", frase: "Igual a 7 dias atrás" };
  return { sinal: "neutro", frase: "" };
}

/** Por prazo: parts [{key, n}] (late, today, week, later, none). Alguma atrasada: ruim, com a parte das que têm prazo; nenhuma: bom. */
export function dueDateSignal(parts) {
  const n = (k) => (parts.find((p) => p.key === k) || { n: 0 }).n;
  const late = n("late");
  if (late) {
    const withDueDate = parts.reduce((s, p) => s + (p.key === "none" ? 0 : p.n), 0);
    return { sinal: "ruim", frase: `${oneTwo(late, "atrasado", "atrasados")}: ${Math.max(1, Math.round((late / withDueDate) * 100))}% dos que têm prazo` };
  }
  const logo = n("today") + n("week");
  return { sinal: "bom", frase: logo ? `Nada atrasado; ${logo} ${logo === 1 ? "vence" : "vencem"} nos próximos 7 dias` : "Nada atrasado" };
}

/** Quem faz: late, os serviços externos atrasados; prazos, o Controlar prazos (sem ele, não há atrasado: sem frase). */
export function whoDoesSignal(late, dueDates = true) {
  if (late) return { sinal: "ruim", frase: oneTwo(late, "serviço externo atrasado", "serviços externos atrasados") };
  if (dueDates) return { sinal: "bom", frase: "Nenhum serviço externo atrasado" };
  return { sinal: "neutro", frase: "" };
}
