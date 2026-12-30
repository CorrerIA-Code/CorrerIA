/* Os benefícios, as milhas e as metas da demonstração. */
import { noAccent } from "../components/photos.js";
import { moneyNum } from "../helpers/format.js";

// as milhas na prévia: a IA simulada, como a do servidor (milhas.simulados); o print e a página são exemplos inventados
export const SAMPLE_MILES = 'Programa Voa Mais\nSaldo: 12.300 milhas\nNível: Prata\nMilhas qualificáveis: 3.200\n2.000 milhas vencem em 30/06/2027';
export const MILES_PAGE = 'Ouro: 25.000 milhas qualificáveis\nBagagem extra de 23 kg\nEmbarque com prioridade\nCidade A – Cidade B: 7.500 milhas\nCidade A – Cidade C: 12.500 milhas\nCidade A – Cidade D: 30.000 milhas\nResgate no site ou no app, em Usar milhas';
export function simulateMiles(text) {
  const out = {}, advantage = [], res = [], how = [], dueD = [];
  for (let ln of String(text || '').split(/[\n;•]+/)) {
    ln = ln.trim();
    const n = noAccent(ln).replace(/[^a-z0-9: ]+/g, ' ').replace(/\s+/g, ' ').trim(), num = ln.match(/(\d{1,3}(?:\.\d{3})+|\d+)/), v = num ? +num[1].replace(/\./g, '') : 0;
    if (!n) continue;
    if (n.startsWith('programa ')) out.programa = ln.split(' ').slice(1).join(' ').trim();
    else if (n.startsWith('saldo') && v) out.saldo = v;
    else if (n.startsWith('nivel')) out.nivel = ln.split(':').pop().trim();
    else if (n.startsWith('milhas qualificav') && ln.includes(':') && v) out.qualificaveis = v;
    else if (n.includes('vencem') && v) { const d = ln.match(/(\d{2})\/(\d{2})\/(\d{4})/); if (d) dueD.push({ qtd: v, data: `${d[3]}-${d[2]}-${d[1]}` }); }
    else if (n.includes('qualificav') && ln.includes(':') && v) out.proximo = { nivel: ln.split(':')[0].trim(), pede: v, unidade: n.includes('trecho') ? 'trechos' : 'milhas', trecho: ln.slice(0, 120) };
    else if (/\bmilhas\b/.test(n) && ln.includes(':') && v) res.push({ nome: ln.split(':')[0].trim(), milhas: v, trecho: ln.slice(0, 120) });
    else if (/^(resgate|troque|para trocar)/.test(n)) how.push(ln);
    else if (/bagagem|prioridade|sala vip|upgrade|assento|embarque/.test(n)) advantage.push({ nome: ln.slice(0, 60), trecho: ln.slice(0, 120) });
  }
  if (dueD.length) out.vencem = dueD;
  if (advantage.length) out.vantagens = advantage;
  if (res.length) out.resgates = res.sort((a, b) => a.milhas - b.milhas);
  if (how.length) out.como = how;
  return out;
}
// a IA simulada da prévia: uma linha por benefício, como a do servidor (beneficios.simulados)
// o que a IA simulada "sabe" de um banco (o mesmo exemplo inventado do servidor, beneficios.SAMPLE_MEMORY)
export const BEN_MEMORY = 'Cashback de 1% nas compras no cartão\n2 acessos à sala VIP por ano\nSeguro viagem internacional\nPróximo nível: Ouro, a partir de R$ 250 mil investidos';
export const BEN_SAMPLE = '6 acessos à sala VIP por ano, com 1 acompanhante\nUS$ 100 em créditos de uso por mês\nSeguro viagem internacional\nAnuidade grátis com R$ 50 mil investidos';
// a linha que é uma condição para ganhar mais (investindo, gastando no cartão, um plano mais caro): oportunidade, não benefício o próximo nível da
// conta: "Próximo nível: Ouro, a partir de R$ 250 mil investidos" (beneficios.simulados)
const PROX_RE = /^pr[oó]ximo n[ií]vel:\s*([^,]+)/i;
export function simulateNext(text) {
  for (let ln of String(text || '').split(/[\n;•]+/)) {
    ln = ln.trim();
    const p = ln.match(PROX_RE), din = ln.match(/R\$\s?([\d.,]+)(\s*mil\b)?/);
    if (p && din) return { nivel: p[1].trim(), valor: moneyNum(din[1]) * (din[2] ? 1000 : 1), trecho: ln.slice(0, 100) };
  }
  return null;
}
const isGoalRow = (ln, n) => !PROX_RE.test(ln) && /R\$\s?[\d.,]+/.test(ln) && /\binvestid|\baplicad|\bgastando\b|\bgastar\b|^plano\b/.test(n);
export function simulateGoals(text) {
  const out = [];
  for (let ln of String(text || '').split(/[\n;•]+/)) {
    ln = ln.trim();
    const n = noAccent(ln).replace(/[^a-z0-9]+/g, ' ').trim();
    if (!isGoalRow(ln, n)) continue;
    const din = ln.match(/R\$\s?([\d.,]+)(\s*mil\b)?/), v = moneyNum(din[1]) * (din[2] ? 1000 : 1);
    const kind = /\binvestid|\baplicad/.test(n) ? 'investido' : /\bgast/.test(n) ? 'gasto' : 'plano';
    const wins = /anuidade/.test(n) ? 'Sem anuidade' : /sala vip/.test(n) ? 'Sala VIP' : ln.replace(/\s*(por|com|gastando|gastar|a partir de)\s+R\$.*$/i, '').trim() || 'Benefício';
    const m = { tipo: kind, valor: v, ganha: wins.slice(0, 40), trecho: ln.slice(0, 100) };
    if (kind !== 'investido') m.periodo = /\bpor ano\b|\bao ano\b/.test(n) ? 'ano' : 'mes';
    if (kind === 'plano') m.plano = ln.replace(/\s+por\s+R\$.*$/i, '').trim().slice(0, 40);
    out.push(m);
  }
  return out;
}
export function simulateBenefits(text) {
  const out = [];
  for (let ln of String(text || '').split(/[\n;•]+/)) {
    ln = ln.trim();
    const n = noAccent(ln).replace(/[^a-z0-9]+/g, ' ').trim();
    if (isGoalRow(ln, n) || PROX_RE.test(ln)) continue;  // a condição para ganhar mais é uma oportunidade (simulateGoals); o próximo nível, simulateNext
    if (!n || /\b(anuidade|tarifa|mensalidade|preco)\b/.test(n)) continue;  // preço não é benefício
    const renews = /\bpor ano\b|\bao ano\b|\banua/.test(n) ? 'ano' : /\bpor mes\b|\bao mes\b|\bmensa/.test(n) ? 'mes' : 'nunca';
    const cond = ln.match(/com \d+ acompanhantes?/), qtyCount = n.match(/\b(\d+)\s+(acessos?|entradas?|usos?|visitas?)\b/), din = ln.match(/(US\$|R\$)\s?([\d.,]+)/);
    let b;
    if (/sala vip|lounge/.test(n)) b = qtyCount ? { nome: 'Sala VIP', tipo: 'contagem', total: +qtyCount[1], renova: renews } : { nome: 'Sala VIP', tipo: 'vantagem', renova: 'nunca' };
    else if (din) b = { nome: /credito/.test(n) ? 'Créditos de uso' : 'Saldo', tipo: 'saldo', total: moneyNum(din[2]), moeda: din[1] === 'US$' ? 'USD' : 'BRL', renova: renews };
    else if (/seguro/.test(n)) b = { nome: /viagem/.test(n) ? 'Seguro viagem' : 'Seguro', tipo: 'vantagem', renova: 'nunca' };
    else if (/cashback/.test(n)) b = { nome: 'Cashback', tipo: 'vantagem', renova: 'nunca' };
    else if (/frete/.test(n)) b = { nome: 'Frete grátis', tipo: 'vantagem', renova: 'nunca' };
    else continue;
    if (cond) b.obs = cond[0];
    b.trecho = ln.slice(0, 100);
    out.push(b);
  }
  return out;
}
