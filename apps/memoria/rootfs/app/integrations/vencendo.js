// O que está para vencer nos consumíveis do InventarIA e as receitas do bloco que levam aquilo, para o Cardápio da semana. Sem IA: os nomes dos
// ingredientes da folha (ingredientes.js) contra os nomes de lá. Serve ao servidor e à tela.
import { diaOk, noDia, nomeDaFolha, semana, ymdDe } from "../services/cardapio.js";
import { dobra, itensDaFolha } from "../services/ingredientes.js";

/** Até quantos dias daqui a validade conta. */
export const VENCE_DIAS = 14;
const MAX_RECEITAS = 8;
const MAX_USA = 4;

// a embalagem ou o corte no começo do nome: «Peito de frango» é frango, e «Lata de milho», milho
const CORTE = /^(?:lata|caixa|caixinha|pacote|pote|saco|bandeja|garrafa|vidro|peito|file|coxa|sobrecoxa|asa|polpa)s?\s+d[eoa]s?\s+/;
const LIGA = new Set(["de", "do", "da", "dos", "das", "e", "com", "em", "para", "a", "o", "ao"]);
// a palavra que faz do produto outro: leite condensado não é o leite da receita
const MUDA = new Set(["condensado", "fermentado", "po", "palha", "essencial", "corporal", "capilar", "vegetal", "desidratado"]);

const singular = (p) => (p.length < 4 ? p : p.replace(/(?:oes|aes|aos)$/, "ao").replace(/ns$/, "m").replace(/([rz])es$/, "$1").replace(/([aeiou])s$/, "$1"));
const palavras = (nome) => dobra(nome).replace(CORTE, "").replace(/[^a-z0-9 ]+/g, " ").split(" ").filter(Boolean);

/** O ingrediente da receita é este produto? («Creme de leite» e «Creme de leite Lume 200 g», sim; «Leite» e «Leite de coco», não.) */
export function eEste(ingrediente, produto) {
  const i = palavras(ingrediente).map(singular);
  const p = palavras(produto).map(singular);
  const quer = i.filter((x) => !LIGA.has(x));
  if (!quer.length || quer[0] !== p[0]) return false;
  if (!quer.every((x) => p.includes(x))) return false;
  if (p.some((x) => MUDA.has(x) && !quer.includes(x))) return false;
  // com uma palavra só, «de alguma coisa» depois dela é outro produto: leite de coco, óleo de massagem, pão de queijo
  return quer.length > 1 || !["de", "do", "da"].includes(p[1]);
}

/** O que o InventarIA contou, só com o que vence de hoje a 14 dias: [{nome, tambem, vence}], o que vence antes primeiro. */
export function vencendoIn(consumiveis, hoje) {
  const de = ymdDe(hoje);
  const ate = ymdDe(new Date(hoje.getFullYear(), hoje.getMonth(), hoje.getDate() + VENCE_DIAS, 12));
  return (Array.isArray(consumiveis) ? consumiveis : [])
    .filter((x) => x && typeof x.nome === "string" && x.nome.trim() && diaOk(x.validade) && x.validade >= de && x.validade <= ate)
    .map((x) => ({ nome: x.nome.trim().slice(0, 120), tambem: (Array.isArray(x.tambem) ? x.tambem : []).filter((n) => typeof n === "string").slice(0, 20), vence: x.validade }))
    .sort((a, b) => (a.vence < b.vence ? -1 : a.vence > b.vence ? 1 : a.nome.localeCompare(b.nome, "pt-BR")));
}

/**
 * O Usar antes de vencer de um bloco, por receita: [{page, nome, vence (o que vence antes), usa: [{nome, vence}]}]. O que já vai numa
 * receita da semana, até o dia em que vence, não conta.
 */
export function usarAntes(data, bloco, folhas, vencendo, hoje) {
  const receitas = folhas.map((p) => ({ page: p.id, nome: nomeDaFolha(p), itens: itensDaFolha(p.text), usa: [] })).filter((r) => r.nome && r.itens.length);
  for (const x of vencendo.filter((v) => v.vence >= ymdDe(hoje))) {
    const nomes = [x.nome, ...x.tambem];
    const servem = receitas.filter((r) => r.itens.some((i) => nomes.some((n) => eEste(i.nome, n))));
    const dias = semana(hoje).filter(({ dia }) => dia <= x.vence);
    if (dias.some(({ dia }) => servem.some((r) => r.page === (noDia(data, bloco, dia) || {}).page))) continue;
    for (const r of servem) r.usa.push({ nome: x.nome, vence: x.vence });
  }
  return receitas
    .filter((r) => r.usa.length)
    .map(({ page, nome, usa }) => ({ page, nome, vence: usa[0].vence, usa: usa.slice(0, MAX_USA) }))
    .sort((a, b) => (a.vence < b.vence ? -1 : a.vence > b.vence ? 1 : b.usa.length - a.usa.length || a.nome.localeCompare(b.nome, "pt-BR")))
    .slice(0, MAX_RECEITAS);
}

/** O primeiro dia sem nada, de hoje até o dia em que vence: {dia, nome}; null com todos ocupados. */
export const diaLivre = (data, bloco, vence, hoje) => semana(hoje).find(({ dia }) => dia <= vence && !noDia(data, bloco, dia)) || null;

/** «hoje», «amanhã» ou «quinta, 31/12» (na semana), senão «05/01». */
export function quando(vence, hoje) {
  const d = semana(hoje).find((x) => x.dia === vence);
  return d ? d.nome.toLowerCase() : vence.slice(5).split("-").reverse().join("/");
}
