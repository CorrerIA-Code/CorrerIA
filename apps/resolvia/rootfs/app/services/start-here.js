// Comece por aqui sem a IA: a ordem das pendentes e o porquê de cada uma. A tela e a ferramenta do CorrerIA fazem a mesma conta.
const STILL_MISSING_2 = "Faltam 2 para zerar a lista";
const TOP = 5;
const PER_LIST = 2; // uma lista comprida não ocupa todos os lugares enquanto outra tem o que mostrar

const oneMany = (n, one, many) => `${n} ${n === 1 ? one : many}`;
/** 4 dias · 2 semanas · 3 meses */
export function ageText(days) {
  if (days < 14) return oneMany(days, "dia", "dias");
  if (days < 60) return oneMany(Math.floor(days / 7), "semana", "semanas");
  if (days < 730) return oneMany(Math.floor(days / 30), "mês", "meses");
  return oneMany(Math.floor(days / 365), "ano", "anos");
}

/**
 * Quanto uma pendente pede para ser feita, e por quê: {score, why: [os motivos], rest: o que dizer sem nenhum}.
 * age: há quantos dias espera (null: não se sabe); since: age vem da data da própria tarefa; place: o lugar dela na lista, do 0; count: as pendentes da
 * lista; days: os dias até o prazo (null: sem prazo, ou ele não vale); from: «Rotina» ou «Manutenção», quando ela é do CronologIA.
 */
export function startScore({ age = null, since = false, place = 0, count = 0, points = 0, repeats = false, days = null, from = "" }) {
  const why = [];
  let score = 0;
  if (age != null && age >= 3) {
    score += Math.min(age, 60) / 3;
    why.push(`${since ? "Assim" : "Na lista"} há ${ageText(age)}`);
  }
  if (count === 1) {
    score += 8;
    why.push("É o último da lista");
  } else if (count === 2) {
    score += 4;
    why.push(STILL_MISSING_2);
  }
  if (points) score += 3 + Math.min(points, 50) / 10;
  if (repeats) {
    score += 4;
    why.push("Voltou para fazer");
  }
  if (days != null && days <= 0) {
    score += days < 0 ? 6 : 5;
    why.push(from ? `${from} do CronologIA ${days < 0 ? "atrasada" : "para hoje"}` : days < 0 ? "A data já passou" : "Tem data para hoje");
  }
  if (place === 0) score += 1.5; // o alto da lista é o que a família pôs primeiro
  return { score, why, rest: points ? "Vale pontos" : place === 0 ? "Primeiro da lista" : `${place + 1}º da lista` };
}

/** As pendentes da que mais pede para a que menos pede; sem motivo, a ordem da lista. rows: [{score, place, …}]. */
export const strongestFirst = (rows) => rows.sort((a, b) => b.score - a.score || a.place - b.place);

/** As cinco do cartão, com o motivo numa frase. rows: o strongestFirst, cada uma com list, o id da lista dela. */
export function pickStart(rows) {
  const top = [];
  const per = new Map();
  for (const r of rows) {
    if (r.score <= 0) continue;
    const n = per.get(r.list) || 0;
    if (n >= PER_LIST) continue;
    per.set(r.list, n + 1);
    top.push(r);
    if (top.length >= TOP) break;
  }
  // As novas (que ninguém sabe há quanto tempo esperam) ou uma lista só, comprida: o resto entra na ordem das listas
  for (const r of rows) {
    if (top.length >= TOP) break;
    if (!top.includes(r)) top.push(r);
  }
  const said = top.find((r) => r.why.includes(STILL_MISSING_2)); // só na primeira: repetido em todas, não dizia nada
  return top.map(({ rest, ...r }, k) => ({ ...r, why: r.why.filter((x) => x !== STILL_MISSING_2 || top[k] === said).join(" · ") || rest }));
}
