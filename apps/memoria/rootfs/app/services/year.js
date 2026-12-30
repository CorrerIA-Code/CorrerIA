// O que a casa escreveu num ano, para a página do CorrerIA. Só os nomes dos blocos e os números: nada do texto das folhas, e nada dos blocos Só eu
// vejo (o CorrerIA recebe os dados já sem eles, pelo fromOutside). O formato é o mesmo nos 8 apps: {app, ano, desde, ate, feito: {n, um, muitos},
// pessoas: {nome: n}, meses: {"2026-07": n}, mais: [frase]}.
import { itemKey, histOk, itemsOf } from "./chart-data.js";
import { toIsoDay } from "../shared/dates.js";

const plural = (n, one, many) => `${n} ${n === 1 ? one : many}`;

export function homeYear(data, hist, { ano: year, now = Date.now() }) {
  const today = toIsoDay(now);
  const src = `${year}-01-01`;
  const names = new Map(((data && data.blocks) || []).map((b) => [b.id, b.name]));
  const months = {};
  const blocks = new Map();
  let n = 0;
  let start = today;
  for (const p of (data && data.pages) || []) {
    const day = toIsoDay(Number(p.created) || Number(p.updated) || now);
    if (day < start) start = day;
    if (day.slice(0, 4) !== String(year)) continue;
    n++;
    months[day.slice(0, 7)] = (months[day.slice(0, 7)] || 0) + 1;
    blocks.set(p.block, (blocks.get(p.block) || 0) + 1);
  }
  const more = [];
  const [block] = [...blocks].filter(([id]) => names.get(id)).sort((a, b) => b[1] - a[1] || names.get(a[0]).localeCompare(names.get(b[0]), "pt-BR"));
  if (block && blocks.size > 1) more.push(`O bloco que mais cresceu foi ${names.get(block[0])}, com ${plural(block[1], "folha", "folhas")}.`);
  // pelas folhas que vieram, e não pelo histórico inteiro: os itens dos blocos Só eu vejo ficam de fora
  const checks = histOk(hist).checks;
  const keys = new Set(((data && data.pages) || []).flatMap((p) => itemsOf(p.text).filter((x) => x.feito).map((x) => itemKey(p.id, x.texto))));
  const markedItems = [...keys].filter((k) => Array.isArray(checks[k]) && typeof checks[k][1] === "string" && checks[k][1].slice(0, 4) === String(year)).length;
  if (markedItems) more.push(`${plural(markedItems, "item marcado", "itens marcados")} nas listas.`);
  return {
    app: "memoria",
    ano: year,
    desde: start > src ? start : src,
    ate: today.slice(0, 4) === String(year) ? today : `${year}-12-31`,
    feito: { n, um: "folha nova", muitos: "folhas novas" },
    pessoas: {},
    meses: months,
    mais: more,
  };
}
