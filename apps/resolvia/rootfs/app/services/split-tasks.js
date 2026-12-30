// Reparte tarefas entre as pessoas, por quantidade, pelos pontos ou pelo tempo, sem dar a ninguém o que essa pessoa não faz. A tela mostra antes de
// valer, e a ferramenta do CorrerIA faz a mesma conta. Não usa nada do Node.

export const BY = ["quantidade", "pontos", "tempo"];
export const NO_TIME = 15; // minutos que conta uma tarefa sem o tempo dito

export const sameName = (s) =>
  String(s || "")
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .trim();

/** Quanto pesa uma tarefa {pontos, m}. */
export const weightOf = (t, by) => (by === "pontos" ? t.pontos || 1 : by === "tempo" ? t.m || NO_TIME : 1);
const does = (t, name) => !(t.nao || []).some((n) => sameName(n) === sameName(name));

/** Quem tem menos, entre as pessoas que fazem a tarefa: o nome, ou "" (ninguém faz). carga: Map nome → {peso, n}. */
function leastFull(t, peopleList, workload) {
  let best = "";
  for (const p of peopleList) {
    if (!does(t, p)) continue;
    const a = workload.get(p);
    const b = best && workload.get(best);
    if (!best || a.peso < b.peso || (a.peso === b.peso && a.n < b.n)) best = p;
  }
  return best;
}

/** Quanto cada pessoa já tem: Map nome → {peso, n, m, pontos}. de: {k: nome}. */
export function loads(tasks, peopleList, by, src) {
  const out = new Map(peopleList.map((p) => [p, { peso: 0, n: 0, m: 0, pontos: 0 }]));
  for (const t of tasks) {
    const c = out.get(src[t.k]);
    if (c) Object.assign(c, { peso: c.peso + weightOf(t, by), n: c.n + 1, m: c.m + (t.m || 0), pontos: c.pontos + (t.pontos || 0) });
  }
  return out;
}

/** {k: nome} de todas: as que menos gente faz primeiro, e as mais pesadas antes das leves; empatou, a ordem da lista. */
export function divide(tasks, peopleList, by = "quantidade") {
  const src = {};
  const workload = loads([], peopleList, by, src);
  const theyCan = (t) => peopleList.filter((p) => does(t, p)).length;
  const order = tasks.map((t, i) => ({ t, i, q: theyCan(t), p: weightOf(t, by) })).sort((a, b) => a.q - b.q || b.p - a.p || a.i - b.i);
  for (const { t, p } of order) {
    const name = leastFull(t, peopleList, workload);
    src[t.k] = name;
    const c = name && workload.get(name);
    if (c) Object.assign(c, { peso: c.peso + p, n: c.n + 1 });
  }
  return src;
}

/** Só uma muda de mão (alguém não faz): vai para quem tem menos; as outras ficam como estão. */
export function passesOn(tasks, peopleList, by, src, k) {
  const t = tasks.find((x) => x.k === k);
  if (!t) return src;
  const otherOnes = tasks.filter((x) => x.k !== k);
  return { ...src, [k]: leastFull(t, peopleList, loads(otherOnes, peopleList, by, src)) };
}
