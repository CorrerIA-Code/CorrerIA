// O que as listas fizeram num ano, para a página do CorrerIA. Tudo sai das conclusões que o histórico guarda (data/history.js: 400 dias), só das
// listas que aparecem. O formato é o mesmo nos 8 apps: {app, ano, desde, ate, feito: {n, um, muitos}, pessoas: {nome: n}, meses: {"2026-07": n},
// mais: [frase]}.
import { toIsoDay } from "../shared/dates.js";

const times = (n) => `${n} ${n === 1 ? "vez" : "vezes"}`;
const tasks = (n) => `${n} ${n === 1 ? "tarefa" : "tarefas"}`;
/** O maior de um Map {chave: n}; no empate, o primeiro pela ordem do alfabeto. */
const larger = (m) => [...m].sort((a, b) => b[1] - a[1] || String(a[0]).localeCompare(String(b[0]), "pt-BR"))[0] || null;
const more1 = (m, k) => m.set(k, (m.get(k) || 0) + 1);

/** hist: {inicio, feitas}; ids: as listas que aparecem; nomes: {todo.x: "Casa"}. */
export function homeYear({ hist, ids = [], nomes: names = {}, ano: year, now = Date.now() }) {
  const so = new Set(ids);
  const today = toIsoDay(now);
  const src = `${year}-01-01`;
  const start = (hist && hist.inicio) || today;
  const months = {};
  const peopleList = new Map();
  const allLists = new Map();
  const repeated = new Map();
  let n = 0;
  for (const e of (hist && hist.feitas) || []) {
    const day = toIsoDay(e.em);
    if (!so.has(e.l) || day.slice(0, 4) !== String(year)) continue;
    n++;
    months[day.slice(0, 7)] = (months[day.slice(0, 7)] || 0) + 1;
    if (e.q) more1(peopleList, e.q);
    more1(allLists, e.l);
    if (e.r && e.n) more1(repeated, e.n);
  }
  const more = [];
  const itemList = allLists.size > 1 ? larger(allLists) : null;
  if (itemList && names[itemList[0]]) more.push(`A lista que mais andou foi ${names[itemList[0]]}, com ${tasks(itemList[1])}.`);
  const back = larger(repeated);
  if (back && back[1] > 1) more.push(`A que mais voltou foi ${back[0]}: ${times(back[1])}.`);
  return {
    app: "resolvia",
    ano: year,
    desde: start > src ? start : src,
    ate: today.slice(0, 4) === String(year) ? today : `${year}-12-31`,
    feito: { n, um: "tarefa feita", muitos: "tarefas feitas" },
    pessoas: Object.fromEntries(peopleList),
    meses: months,
    mais: more,
  };
}
