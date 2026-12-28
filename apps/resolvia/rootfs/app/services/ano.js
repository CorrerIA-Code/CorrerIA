// O que as listas fizeram num ano, para a página do CorrerIA. Tudo sai das conclusões que o histórico guarda (data/historico.js: 400 dias), só das
// listas que aparecem. O formato é o mesmo nos 8 apps: {app, ano, desde, ate, feito: {n, um, muitos}, pessoas: {nome: n}, meses: {"2026-07": n},
// mais: [frase]}.
import { ymd } from "../data/historico.js";

const vezes = (n) => `${n} ${n === 1 ? "vez" : "vezes"}`;
const tarefas = (n) => `${n} ${n === 1 ? "tarefa" : "tarefas"}`;
/** O maior de um Map {chave: n}; no empate, o primeiro pela ordem do alfabeto. */
const maior = (m) => [...m].sort((a, b) => b[1] - a[1] || String(a[0]).localeCompare(String(b[0]), "pt-BR"))[0] || null;
const mais1 = (m, k) => m.set(k, (m.get(k) || 0) + 1);

/** hist: {inicio, feitas}; ids: as listas que aparecem; nomes: {todo.x: "Casa"}. */
export function anoDaCasa({ hist, ids = [], nomes = {}, ano, now = Date.now() }) {
  const so = new Set(ids);
  const hoje = ymd(now);
  const de = `${ano}-01-01`;
  const inicio = (hist && hist.inicio) || hoje;
  const meses = {};
  const pessoas = new Map();
  const listas = new Map();
  const repetidas = new Map();
  let n = 0;
  for (const e of (hist && hist.feitas) || []) {
    const dia = ymd(e.em);
    if (!so.has(e.l) || dia.slice(0, 4) !== String(ano)) continue;
    n++;
    meses[dia.slice(0, 7)] = (meses[dia.slice(0, 7)] || 0) + 1;
    if (e.q) mais1(pessoas, e.q);
    mais1(listas, e.l);
    if (e.r && e.n) mais1(repetidas, e.n);
  }
  const mais = [];
  const lista = listas.size > 1 ? maior(listas) : null;
  if (lista && nomes[lista[0]]) mais.push(`A lista que mais andou foi ${nomes[lista[0]]}, com ${tarefas(lista[1])}.`);
  const volta = maior(repetidas);
  if (volta && volta[1] > 1) mais.push(`A que mais voltou foi ${volta[0]}: ${vezes(volta[1])}.`);
  return {
    app: "resolvia",
    ano,
    desde: inicio > de ? inicio : de,
    ate: hoje.slice(0, 4) === String(ano) ? hoje : `${ano}-12-31`,
    feito: { n, um: "tarefa feita", muitos: "tarefas feitas" },
    pessoas: Object.fromEntries(pessoas),
    meses,
    mais,
  };
}
