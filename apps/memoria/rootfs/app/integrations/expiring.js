// O que está para vencer nos consumíveis do InventarIA e as receitas do bloco que levam aquilo, para o Cardápio da semana. Sem IA: os nomes dos
// ingredientes da folha (ingredients.js) contra os nomes de lá. Serve ao servidor e à tela.
import { dayOk, onDay, sheetName, week } from "../services/week-menu.js";
import { sheetItems } from "../services/ingredients.js";
import { fold } from "../shared/text.js";
import { toIsoDay } from "../shared/dates.js";
import { DUE_RANGE, dueOf } from "../services/block-days.js";


// a embalagem ou o corte no começo do nome: «Peito de frango» é frango, e «Lata de milho», milho
const CUTOFF = /^(?:lata|caixa|caixinha|pacote|pote|saco|bandeja|garrafa|vidro|peito|file|coxa|sobrecoxa|asa|polpa)s?\s+d[eoa]s?\s+/;
const ENABLE = new Set(["de", "do", "da", "dos", "das", "e", "com", "em", "para", "a", "o", "ao"]);
// a palavra que faz do produto outro: leite condensado não é o leite da receita
const CHANGES = new Set(["condensado", "fermentado", "po", "palha", "essencial", "corporal", "capilar", "vegetal", "desidratado"]);

const singular = (p) => (p.length < 4 ? p : p.replace(/(?:oes|aes|aos)$/, "ao").replace(/ns$/, "m").replace(/([rz])es$/, "$1").replace(/([aeiou])s$/, "$1"));
const words = (name) => fold(name).replace(CUTOFF, "").replace(/[^a-z0-9 ]+/g, " ").split(" ").filter(Boolean);

/** O ingrediente da receita é este produto? («Creme de leite» e «Creme de leite Lume 200 g», sim; «Leite» e «Leite de coco», não.) */
export function isThisOne(ingredient, product) {
  const i = words(ingredient).map(singular);
  const p = words(product).map(singular);
  const wants = i.filter((x) => !ENABLE.has(x));
  if (!wants.length || wants[0] !== p[0]) return false;
  if (!wants.every((x) => p.includes(x))) return false;
  if (p.some((x) => CHANGES.has(x) && !wants.includes(x))) return false;
  // com uma palavra só, «de alguma coisa» depois dela é outro produto: leite de coco, óleo de banho, pão de queijo
  return wants.length > 1 || !["de", "do", "da"].includes(p[1]);
}

/** O que o InventarIA contou, só com o que ainda vai vencer, até o maior prazo que um bloco pode ter: [{nome, tambem, vence}], o que vence antes primeiro. */
export function expiringIn(consumables, today) {
  const src = toIsoDay(today);
  const until = toIsoDay(new Date(today.getFullYear(), today.getMonth(), today.getDate() + DUE_RANGE[1], 12));
  return (Array.isArray(consumables) ? consumables : [])
    .filter((x) => x && typeof x.nome === "string" && x.nome.trim() && dayOk(x.validade) && x.validade >= src && x.validade <= until)
    .map((x) => ({ nome: x.nome.trim(), tambem: (Array.isArray(x.tambem) ? x.tambem : []).filter((n) => typeof n === "string"), vence: x.validade }))
    .sort((a, b) => (a.vence < b.vence ? -1 : a.vence > b.vence ? 1 : a.nome.localeCompare(b.nome, "pt-BR")));
}

/**
 * O Usar antes de vencer de um bloco (o que vence no prazo dele, o do Ajustes), por receita: [{page, nome, vence (o que vence antes), usa: [{nome, vence}]}]. O que já vai numa
 * receita da semana, até o dia em que vence, não conta.
 */
export function useBefore(data, block, sheets, expiring, today) {
  const recipes = sheets.map((p) => ({ page: p.id, nome: sheetName(p), itens: sheetItems(p.text), usa: [] })).filter((r) => r.nome && r.itens.length);
  const until = toIsoDay(new Date(today.getFullYear(), today.getMonth(), today.getDate() + dueOf(data.blocks.find((b) => b.id === (block.id || block)) || block), 12));
  for (const x of expiring.filter((v) => v.vence >= toIsoDay(today) && v.vence <= until)) {
    const names = [x.nome, ...x.tambem];
    const fit = recipes.filter((r) => r.itens.some((i) => names.some((n) => isThisOne(i.nome, n))));
    const days = week(today).filter(({ dia: day }) => day <= x.vence);
    if (days.some(({ dia: day }) => fit.some((r) => r.page === (onDay(data, block, day) || {}).page))) continue;
    for (const r of fit) r.usa.push({ nome: x.nome, vence: x.vence });
  }
  return recipes
    .filter((r) => r.usa.length)
    .map(({ page, nome: name, usa: uses }) => ({ page, nome: name, vence: uses[0].vence, usa: uses }))
    .sort((a, b) => (a.vence < b.vence ? -1 : a.vence > b.vence ? 1 : b.usa.length - a.usa.length || a.nome.localeCompare(b.nome, "pt-BR")));
}

/** O primeiro dia sem nada, de hoje até o dia em que vence: {dia, nome}; null com todos ocupados. */
export const freeDay = (data, block, due, today) => week(today).find(({ dia: day }) => day <= due && !onDay(data, block, day)) || null;

/** «hoje», «amanhã» ou «quinta, 31/12» (na semana), senão «05/01». */
export function when(due, today) {
  const d = week(today).find((x) => x.dia === due);
  return d ? d.nome.toLowerCase() : due.slice(5).split("-").reverse().join("/");
}
