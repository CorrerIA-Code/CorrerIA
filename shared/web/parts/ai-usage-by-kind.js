/* O custo da IA por tipo e por IA, e o cartão Uso da IA dos Gráficos. */
import { IA_CENTRAL, quadroUso, usdCurto, usoPedidos } from "./ai-usage.js";
import { html, trechos } from "./lit.js";
// o servidor manda o uso com os nomes em inglês: os do cartão
export const usoLido = u => {
  const t = x => ({ chamadas: x.calls, erros: x.errors, cota: x.quota, tokens: x.tokens });
  return { hoje: t(u.today), semana: t(u.week), mes: t(u.month), dias: u.days.map(d => ({ dia: d.day, ...t(d) })) };
};
export const milTokens = n => { n = +n || 0; return n >= 1e6 ? `${(n / 1e6).toLocaleString('pt-BR', { maximumFractionDigits: 1 })} mi` : n >= 1000 ? `${Math.round(n / 1000)} mil` : String(Math.round(n)); };
/* As linhas do mês. uma por tipo e IA, por tipo ou por IA. Os pedidos de antes, sem a IA, ficam como «IA não anotada» */
export const USO_IA_NOME = { claude: 'Claude', gemini: 'Gemini', chatgpt: 'ChatGPT', openrouter: 'OpenRouter' };
export function linhasCustoUso(tipos, nomeTipo, por) {
  const g = {};
  const somar = (k, ia, usd, tokens, chamadas) => {
    const nome = por === 'ia' ? (USO_IA_NOME[ia] ? `${USO_IA_NOME[ia]} pelo CorrerIA` : 'IA não anotada')
      : por === 'tipo' || !ia ? nomeTipo(k) : `${nomeTipo(k)} (${USO_IA_NOME[ia] || ia})`;
    const x = g[nome] || (g[nome] = { nome, usd: 0, tokens: 0, chamadas: 0 });
    x.usd += usd; x.tokens += tokens; x.chamadas += chamadas;
  };
  for (const [k, t] of tipos) {
    let u = +t.usd || 0, tk = +t.tokens || 0, ch = +t.chamadas || 0;
    for (const [ia, x] of Object.entries(t.ias || {})) {
      somar(k, ia, +x.usd || 0, +x.tokens || 0, +x.chamadas || 0);
      u -= +x.usd || 0; tk -= +x.tokens || 0; ch -= +x.chamadas || 0;
    }
    if (u > 0.0000005 || tk > 0) somar(k, '', Math.max(0, u), Math.max(0, tk), Math.max(0, ch));
  }
  return Object.values(g).sort((a, b) => b.usd - a.usd);
}
/* O cartão dos Gráficos. Em cima, o custo do mês (com a previsão até o fim do mês), os tokens com os pedidos ao CorrerIA e o de hoje (com os 7
   dias); embaixo, meio a meio, o Custo por tipo e o Custo por IA; o Tokens por tipo sozinho, na largura do cartão, com o nome inteiro. As cores são
   só as do tema. Sem custo neste mês, sem o cartão. bloco(parte, titulo, corpo, classe): um pedaço, com o ícone do app */
export function graficoUsoIA(u, nomeTipo, bloco) {
  const m = u && u.month, tipos = Object.entries((m && m.custo_tipos) || {});
  if (!m || !(+m.custo_usd > 0) || !tipos.length) return '';
  const agora = new Date(), nDias = new Date(agora.getFullYear(), agora.getMonth() + 1, 0).getDate(), mes = +m.custo_usd || 0;
  const tokens = tipos.reduce((s, [, t]) => s + (+t.tokens || 0), 0), usd = t => +(t && t.custo_usd) || 0;
  // os pedidos ao CorrerIA neste mês (as entidades dele, também pelo nome, como as do Manual e recall)
  const central = e => !!IA_CENTRAL[e] || Object.values(IA_CENTRAL).includes(e);
  const pedidos = Object.entries(m.entities || {}).reduce((s, [e, n]) => s + (central(e) ? +n || 0 : 0), 0);
  const quadro = (k, v, s) => quadroUso(k, v, s, ' din');
  const soma = val => Object.entries(tipos.reduce((g, [k, t]) => { const n = nomeTipo(k); g[n] = (g[n] || 0) + val(t); return g; }, {})).filter(([, v]) => v > 0).sort((a, b) => b[1] - a[1]);
  const barra = (n, max) => html`<span class="iag-bar" aria-hidden="true"><i style="width:${max > 0 ? Math.max(n > 0 ? 3 : 0, Math.round(n / max * 100)) : 0}%"></i></span>`;
  const inteiro = k => trechos(k, /\S*-\S*/g, ([w]) => html`<span class="iag-nq">${w}</span>`);  // o que tem hífen fica inteiro
  const barras = (rot, lin, fmt) => html`<ul class="iag-barras" aria-label="${rot}">${lin.map(([k, v]) => html`<li><span class="iag-n">${inteiro(k)}</span>${barra(v, lin[0][1])}<span class="iag-v">${fmt(v)}</span></li>`)}</ul>`;
  const porIA = linhasCustoUso(tipos, k => k, 'ia').filter(x => x.usd > 0), total = porIA.reduce((s, x) => s + x.usd, 0) || 1;
  const cor = n => (n.startsWith('Claude') ? 'iag-c' : n.startsWith('Gemini') ? 'iag-gem' : n.startsWith('ChatGPT') ? 'iag-gpt' : 'iag-o');
  return html`<div class="uso-tiles iag-ts">${quadro('Custo do mês', usdCurto(mes), `previsão: ${usdCurto(mes / agora.getDate() * nDias)}`)}${quadro('Tokens do mês', milTokens(tokens), usoPedidos(pedidos))}${quadro('Hoje', usdCurto(usd(u.today)), `7 dias: ${usdCurto(usd(u.week))}`)}</div>
    <div class="iag-graf">
      ${bloco('custo', 'Custo por tipo', barras('Custo por tipo', soma(t => +t.usd || 0), usdCurto))}
      ${bloco('ia', 'Custo por IA', html`<div class="iag-div" aria-hidden="true">${porIA.map(x => html`<i class="${cor(x.nome)}" style="flex:${Math.max(1, Math.round(x.usd / total * 100))}"></i>`)}</div>
        <ul class="iag-leg">${porIA.map(x => html`<li><i class="${cor(x.nome)}" aria-hidden="true"></i><span>${x.nome} · ${usdCurto(x.usd)} (${Math.round(x.usd / total * 100)}%)</span></li>`)}</ul>`)}
      ${bloco('tokens', 'Tokens por tipo', barras('Tokens por tipo', soma(t => +t.tokens || 0), milTokens), ' iag-larga')}
    </div>`;
}
