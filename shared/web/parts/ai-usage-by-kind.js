/* O custo da IA por tipo e por IA, e o cartão Uso da IA dos Gráficos. */
import { IA_CENTRAL, boardUsage, shortUsd, usageRequests } from "./ai-usage.js";
import { html, excerpts } from "./lit.js";
// o servidor manda o uso com os nomes em inglês: os do cartão
export const readUsage = u => {
  const t = x => ({ chamadas: x.calls, erros: x.errors, cota: x.quota, tokens: x.tokens });
  return { hoje: t(u.today), semana: t(u.week), mes: t(u.month), dias: u.days.map(d => ({ dia: d.day, ...t(d) })) };
};
export const thousandTokens = n => { n = +n || 0; return n >= 1e6 ? `${(n / 1e6).toLocaleString('pt-BR', { maximumFractionDigits: 1 })} mi` : n >= 1000 ? `${Math.round(n / 1000)} mil` : String(Math.round(n)); };
/* As linhas do mês. uma por tipo e IA, por tipo ou por IA. Os pedidos de antes, sem a IA, ficam como «IA não anotada» */
export const AI_USAGE_NAME = { claude: 'Claude', gemini: 'Gemini', chatgpt: 'ChatGPT', openrouter: 'OpenRouter' };
export function usageCostRows(kinds, kindName, by) {
  const g = {};
  const sum = (k, ia, usd, tokens, calls) => {
    const name = by === 'ia' ? (AI_USAGE_NAME[ia] ? `${AI_USAGE_NAME[ia]} pelo CorrerIA` : 'IA não anotada')
      : by === 'tipo' || !ia ? kindName(k) : `${kindName(k)} (${AI_USAGE_NAME[ia] || ia})`;
    const x = g[name] || (g[name] = { nome: name, usd: 0, tokens: 0, chamadas: 0 });
    x.usd += usd; x.tokens += tokens; x.chamadas += calls;
  };
  for (const [k, t] of kinds) {
    let u = +t.usd || 0, tk = +t.tokens || 0, ch = +t.chamadas || 0;
    for (const [ia, x] of Object.entries(t.ias || {})) {
      sum(k, ia, +x.usd || 0, +x.tokens || 0, +x.chamadas || 0);
      u -= +x.usd || 0; tk -= +x.tokens || 0; ch -= +x.chamadas || 0;
    }
    if (u > 0.0000005 || tk > 0) sum(k, '', Math.max(0, u), Math.max(0, tk), Math.max(0, ch));
  }
  return Object.values(g).sort((a, b) => b.usd - a.usd);
}
/* O cartão dos Gráficos. Em cima, o custo do mês (com a previsão até o fim do mês), os tokens com os pedidos ao CorrerIA e o de hoje (com os 7
   dias); embaixo, meio a meio, o Custo por tipo e o Custo por IA; o Tokens por tipo sozinho, na largura do cartão, com o nome inteiro. As cores são
   só as do tema. Sem custo neste mês, sem o cartão. bloco(parte, titulo, corpo, classe): um pedaço, com o ícone do app */
export function aiUsageChart(u, kindName, block) {
  const m = u && u.month, kinds = Object.entries((m && m.custo_tipos) || {});
  if (!m || !(+m.custo_usd > 0) || !kinds.length) return '';
  const now = new Date(), nDays = new Date(now.getFullYear(), now.getMonth() + 1, 0).getDate(), month = +m.custo_usd || 0;
  const tokens = kinds.reduce((s, [, t]) => s + (+t.tokens || 0), 0), usd = t => +(t && t.custo_usd) || 0;
  // os pedidos ao CorrerIA neste mês (as entidades dele, também pelo nome, como as do Manual e recall)
  const central = e => !!IA_CENTRAL[e] || Object.values(IA_CENTRAL).includes(e);
  const requests = Object.entries(m.entities || {}).reduce((s, [e, n]) => s + (central(e) ? +n || 0 : 0), 0);
  const board = (k, v, s) => boardUsage(k, v, s, ' money-tile');
  const grandTotal = val => Object.entries(kinds.reduce((g, [k, t]) => { const n = kindName(k); g[n] = (g[n] || 0) + val(t); return g; }, {})).filter(([, v]) => v > 0).sort((a, b) => b[1] - a[1]);
  const bar = (n, max) => html`<span class="ai-chart-bar" aria-hidden="true"><i style="width:${max > 0 ? Math.max(n > 0 ? 3 : 0, Math.round(n / max * 100)) : 0}%"></i></span>`;
  const integer = k => excerpts(k, /\S*-\S*/g, ([w]) => html`<span class="ai-chart-nq">${w}</span>`);  // o que tem hífen fica inteiro
  const bars = (labelText, lin, fmt) => html`<ul class="ai-chart-bars" aria-label="${labelText}">${lin.map(([k, v]) => html`<li><span class="ai-chart-n">${integer(k)}</span>${bar(v, lin[0][1])}<span class="ai-chart-v">${fmt(v)}</span></li>`)}</ul>`;
  const byAI = usageCostRows(kinds, k => k, 'ia').filter(x => x.usd > 0), total = byAI.reduce((s, x) => s + x.usd, 0) || 1;
  const color = n => (n.startsWith('Claude') ? 'iag-c' : n.startsWith('Gemini') ? 'ai-chart-gem' : n.startsWith('ChatGPT') ? 'ai-chart-gpt' : 'ai-chart-o');
  return html`<div class="usage-tiles ai-chart-ts">${board('Custo do mês', shortUsd(month), `previsão: ${shortUsd(month / now.getDate() * nDays)}`)}${board('Tokens do mês', thousandTokens(tokens), usageRequests(requests))}${board('Hoje', shortUsd(usd(u.today)), `7 dias: ${shortUsd(usd(u.week))}`)}</div>
    <div class="ai-chart-figure">
      ${block('custo', 'Custo por tipo', bars('Custo por tipo', grandTotal(t => +t.usd || 0), shortUsd))}
      ${block('ia', 'Custo por IA', html`<div class="ai-chart-div" aria-hidden="true">${byAI.map(x => html`<i class="${color(x.nome)}" style="flex:${Math.max(1, Math.round(x.usd / total * 100))}"></i>`)}</div>
        <ul class="ai-chart-leg">${byAI.map(x => html`<li><i class="${color(x.nome)}" aria-hidden="true"></i><span>${x.nome} · ${shortUsd(x.usd)} (${Math.round(x.usd / total * 100)}%)</span></li>`)}</ul>`)}
      ${block('tokens', 'Tokens por tipo', bars('Tokens por tipo', grandTotal(t => +t.tokens || 0), thousandTokens), ' ai-chart-wide')}
    </div>`;
}
