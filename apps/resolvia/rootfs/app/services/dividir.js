// Reparte tarefas entre as pessoas, por quantidade, pelos pontos ou pelo tempo, sem dar a ninguém o que essa pessoa não faz. A tela mostra antes de
// valer, e a ferramenta do CorrerIA faz a mesma conta. Não usa nada do Node.

export const POR = ["quantidade", "pontos", "tempo"];
export const SEM_TEMPO = 15; // minutos que conta uma tarefa sem o tempo dito

export const mesmoNome = (s) =>
  String(s || "")
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .trim();

/** Quanto pesa uma tarefa {pontos, m}. */
export const pesoDe = (t, por) => (por === "pontos" ? t.pontos || 1 : por === "tempo" ? t.m || SEM_TEMPO : 1);
const faz = (t, nome) => !(t.nao || []).some((n) => mesmoNome(n) === mesmoNome(nome));

/** Quem tem menos, entre as pessoas que fazem a tarefa: o nome, ou "" (ninguém faz). carga: Map nome → {peso, n}. */
function menosCheia(t, pessoas, carga) {
  let melhor = "";
  for (const p of pessoas) {
    if (!faz(t, p)) continue;
    const a = carga.get(p);
    const b = melhor && carga.get(melhor);
    if (!melhor || a.peso < b.peso || (a.peso === b.peso && a.n < b.n)) melhor = p;
  }
  return melhor;
}

/** Quanto cada pessoa já tem: Map nome → {peso, n, m, pontos}. de: {k: nome}. */
export function cargas(tarefas, pessoas, por, de) {
  const out = new Map(pessoas.map((p) => [p, { peso: 0, n: 0, m: 0, pontos: 0 }]));
  for (const t of tarefas) {
    const c = out.get(de[t.k]);
    if (c) Object.assign(c, { peso: c.peso + pesoDe(t, por), n: c.n + 1, m: c.m + (t.m || 0), pontos: c.pontos + (t.pontos || 0) });
  }
  return out;
}

/** {k: nome} de todas: as que menos gente faz primeiro, e as mais pesadas antes das leves; empatou, a ordem da lista. */
export function divide(tarefas, pessoas, por = "quantidade") {
  const de = {};
  const carga = cargas([], pessoas, por, de);
  const podem = (t) => pessoas.filter((p) => faz(t, p)).length;
  const ordem = tarefas.map((t, i) => ({ t, i, q: podem(t), p: pesoDe(t, por) })).sort((a, b) => a.q - b.q || b.p - a.p || a.i - b.i);
  for (const { t, p } of ordem) {
    const nome = menosCheia(t, pessoas, carga);
    de[t.k] = nome;
    const c = nome && carga.get(nome);
    if (c) Object.assign(c, { peso: c.peso + p, n: c.n + 1 });
  }
  return de;
}

/** Só uma muda de mão (alguém não faz): vai para quem tem menos; as outras ficam como estão. */
export function repassa(tarefas, pessoas, por, de, k) {
  const t = tarefas.find((x) => x.k === k);
  if (!t) return de;
  const outras = tarefas.filter((x) => x.k !== k);
  return { ...de, [k]: menosCheia(t, pessoas, cargas(outras, pessoas, por, de)) };
}
