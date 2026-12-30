/* O cartão do Uso da IA. */
import { S } from "../core/state.js";
import { hdr } from "../core/theme.js";
import { joinAnd } from "../screens/boards.js";
import { shortWhen } from "../screens/settings-house.js";
import { usageBody, usageCost, aiNotes, site, chosenUsage, usageSeconds } from "../shared/ai-usage.js";
import { html, chunks } from "../shared/lit.js";
import { CH } from "./ai-card.js";
import { stored, ic } from "./icons.js";

/* ---------- Configurações › Integrações › Uso da IA: as chamadas da IA do WhatsApp e da conversa da tela (tokens estimados), no padrão dos outros
   apps: Hoje, 7 dias e Este mês; uma barra por dia (tocar mostra o dia); os tipos; Últimas chamadas recolhidas */
// O WhatsApp é o responder no WhatsApp; o Resumo, o do dia e o da semana no celular. Um nome por tipo; quando o pedido foi por uma chave
// daqui, a IA vem no fim («conversa:claude»: Conversa por chat (Claude API))
const USAGE_KIND = { whatsapp: 'Responder no WhatsApp', telegram: 'Responder no Telegram', conversa: 'Conversa por chat', pesquisa: 'Pesquisa na internet', resumo: 'Resumo do dia e da semana', quadro: 'Foto da NASA em português',
  arquivo: 'Ler fotos e PDFs', teste: 'Testar o modelo escolhido', golpe: 'Procurar sinais de golpe numa mensagem', encomenda: 'Ler e-mail de encomenda', mudanca: 'Dizer o que mudou numa página', assunto: 'Assuntos acompanhados',
  compromisso: 'Procurar compromisso nos e-mails', email: 'Resumir os e-mails do governo', 'ferramentas:sentido': 'Entender de qual módulo é cada pergunta (Gemini API)' };
// Os apps que usam a central daqui (nas palavras de quem usa): «EconomIA: achar parecidos», «InventarIA: pesquisa na internet», «GerencIA: perguntas
// à IA (Claude)»
export const APP_NAME = { cronologia: 'CronologIA', economia: 'EconomIA', gerencia: 'GerencIA', inventario: 'InventarIA', memoria: 'MemorIA', odisseia: 'OdisseIA', resolvia: 'ResolvIA', correria: 'CorrerIA' };
// O que é do próprio CorrerIA também com o nome do app na frente, como as linhas dos outros apps
function usageName(k) {
  if (USAGE_KIND[k]) return `CorrerIA: ${USAGE_KIND[k]}`;
  const [kind, prov] = String(k || '').split(':');
  if (USAGE_KIND[kind] && CH[prov]) return `CorrerIA: ${USAGE_KIND[kind]} (${CH[prov].nome} API)`;
  const m = /^(sentido|busca|direta|fala):([a-z0-9]+)(?::(claude|gemini|chatgpt|openrouter))?(?::(.+))?$/.exec(String(k || ''));
  if (!m) return String(k || '');
  const a = APP_NAME[m[2]] || m[2], q = (CH[m[3]] || CH[m[1] === 'fala' ? 'gemini' : 'claude']).nome;
  // O que o app pediu («GerencIA: Ler holerite (Gemini)»); sem o nome do pedido (os de antes), «pedidos sem descrição». O achar parecidos do
  // EconomIA diz o que é, «reconhecer o mesmo produto nas lojas e ofertas»
  if (m[1] === 'fala' && m[4]) return `${a}: ${m[4]} (${q})`;  // Escrever a conversa gravada, do MemorIA
  if (m[1] === 'fala') return `${a}: ${m[2] === 'correria' ? 'Passar' : 'passar'} a fala para texto (${q}${m[2] === 'correria' ? ' API' : ''})`;
  return m[1] === 'sentido' ? `${a}: ${m[2] === 'economia' ? 'reconhecer o mesmo produto nas lojas e ofertas' : 'comparar textos pelo sentido'}` : m[1] === 'busca' ? `${a}: pesquisa na internet${m[3] ? ` (${q})` : ''}` : `${a}: ${m[4] ? capitalize(m[4]) : 'pedidos antigos sem descrição'} (${q})`;
}
// O custo do mês por app e tipo (uma linha cada, como antes), só por app (quem gasta), por IA ou só pelo tipo (o que gasta)
const GROUP_USAGE = [['linha', 'Módulo e tipo', 'list-checks'], ['app', 'Módulo', 'package'], ['ia', 'IA', 'sparkles'], ['tipo', 'Tipo', 'layers']];
const GROUP_KIND = { conversa: 'Conversa por chat', whatsapp: 'Responder no WhatsApp', telegram: 'Responder no Telegram', pesquisa: 'Pesquisa na internet', busca: 'Pesquisa na internet', resumo: 'Resumo do dia e da semana', quadro: 'Foto da NASA em português',
  arquivo: 'Ler fotos e PDFs', teste: 'Testar o modelo escolhido', ferramentas: 'Entender de qual módulo é cada pergunta', sentido: 'Reconhecer o mesmo produto', fala: 'Passar a fala para texto', direta: 'Pedidos antigos sem descrição', email: 'Resumir os e-mails do governo', golpe: 'Procurar sinais de golpe numa mensagem', compromisso: 'Procurar compromisso nos e-mails', encomenda: 'Ler e-mail de encomenda', mudanca: 'Dizer o que mudou numa página', assunto: 'Assuntos acompanhados' };
export const capitalize = t => String(t).charAt(0).toUpperCase() + String(t).slice(1);
export function usageGroup(k, by, ia) {
  const s = String(k || ''), m = /^(sentido|busca|direta|fala):([a-z0-9]+)(?::(?:claude|gemini|chatgpt|openrouter))?(?::(.+))?$/.exec(s);
  if (by === 'app') return m ? (APP_NAME[m[2]] || m[2]) : 'CorrerIA';
  // O pedido do app pelo que ele pediu (a conversa do GerencIA junto da Conversa): o pedido antigo, de antes de o CorrerIA guardar o nome, diz de
  // qual app é
  if (by === 'tipo') return m && m[1] === 'direta' ? (m[3] ? capitalize(m[3]) : `Pedidos antigos sem descrição (${APP_NAME[m[2]] || m[2]})`) : GROUP_KIND[s.split(':')[0]] || usageName(s);
  if (by === 'ia') {
    const p = ia || (/:(claude|gemini|chatgpt|openrouter)(?::|$)/.exec(s) || [])[1] || (/^(sentido:|ferramentas:sentido$)/.test(s) ? 'gemini' : '');
    return CH[p] ? `${CH[p].nome} API` : 'Pedidos antigos, sem o nome da IA';
  }
  return usageName(s);
}
// De quando são os preços da conta: a última leitura do dia ou, antes da primeira, a tabela que veio com o app
const MONTHS = ['janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho', 'julho', 'agosto', 'setembro', 'outubro', 'novembro', 'dezembro'];
const pricesFrom = c => { const [year, month, day] = String(c.precos_em || c.precos_de || '').split('-'); return !year ? '' : day ? `Preços lidos em ${day}/${month}/${year}.` : `Preços de ${MONTHS[month - 1]} de ${year}.`; };
// o custo estimado das chamadas diretas (os tokens de verdade, pelos preços do dia)
function monthCost(c) {
  if (!c || !(c.tipos || []).length) return '';
  // : um cartão, a linha que fecha e abre (fechado, o escolhido ao lado) e as escolhas numa barra só
  const by = GROUP_USAGE.some(([k]) => k === S.usoPor) ? S.usoPor : 'linha', groups = {}, agF = stored('correria-uso-por-fechado') === '1';
  for (const t of c.tipos) {
    const g = usageGroup(t.tipo, by, t.ia), x = groups[g] || (groups[g] = { nome: g, usd: 0, tokens: 0, chamadas: 0, buscas: 0 });
    x.usd += +t.usd || 0;
    x.tokens += (t.entrada || 0) + (t.cache_lida || 0) + (t.cache_gravada || 0) + (t.saida || 0);
    x.chamadas += t.chamadas || 0;
    x.buscas += t.buscas || 0;
  }
  const rows = Object.values(groups).sort((a, b) => b.usd - a.usd);
  // Um modelo novo pode chegar antes de o app saber quanto ele custa: os tokens contam, e o custo diz o que falta
  const sp = c.sem_preco || [], missing = sp.length ? html`<p class="usage-remark">Sem preço na tabela: ${sp.length > 1 ? `${sp.slice(0, -1).join(', ')} e ${sp[sp.length - 1]}` : sp[0]}. O custo ${sp.length > 1 ? 'deles' : 'dele'} não está somado.</p>` : '';
  // Só as que têm chave ou gastaram neste mês
  const owners = ['claude', 'gemini', 'chatgpt', 'openrouter'].filter(p => ((S.e.central || {})[p] || {}).chave || c.tipos.some(t => usageGroup(t.tipo, 'ia', t.ia) === `${CH[p].nome} API`)).map(p => `do ${CH[p].nome} API`);
  return html`${usageCost([c.hoje, c.semana, c.mes], rows, { titulo: html`<div class="how-to"><b>${ic('wallet', 'ic-s')}${['Custo do mês', joinAnd(owners)].filter(Boolean).join(' ')}</b></div>`,
    meio: html`${missing}
      <div class="upper-card usage-grouping"><div class="grouping${agF ? ' is-closed' : ''}"><button class="grouping-l" id="usage-by-l" data-a="uso-por-dobra" aria-expanded="${!agF}">${ic('layers', 'ic-s')}<span>Agrupar por</span>${agF ? html`<span class="grouping-val">· ${GROUP_USAGE.find(([k]) => k === by)[1]}</span>` : ''}${ic('chev', 'ic-s arrow')}</button>
      <div class="chips-time four-cols usage-by" role="radiogroup" aria-labelledby="usage-by-l" ?hidden=${agF}>${GROUP_USAGE.map(([k, n, i]) => html`<button role="radio" aria-checked="${by === k}" class="chip${by === k ? ' on' : ''}" data-a="uso-por" data-v="${k}">${ic(i, 'ic-s')}${n}</button>`)}</div></div></div>` })}<p class="usage-remark" id="usage-prices">${pricesFrom(c)}</p>`;
}
const RES_USAGE = { cota: 'recusado pelo limite', formato: 'resposta que não deu para ler', erro: 'erro' };
const thousandTokens = n => n >= 1000 ? `${String(Math.round(n / 100) / 10).replace('.', ',')} mil` : String(Math.round(n || 0));
export const USAGE_APP = { grade: 'usage-ts', quadro: 'usage-t', rotulo: 'k', valor: v => html`<b>${v}</b>`, nota: 'usage-remark', mil: thousandTokens, toque: d => ({ 'data-a': 'uso-dia', 'data-v': d }),
  ic: n => ic({ seta: 'chev', relogio: 'clock', info: 'info' }[n], 'ic-s'),
  openai: () => html`ChatGPT: veja o consumo e o custo na ${site('https://platform.openai.com/usage', 'OpenAI Platform')}. O saldo fica em ${site('https://platform.openai.com/settings/organization/billing', 'Billing')}.` };
// as IAs em uso: a de conversar, a de pesquisar e as dos últimos pedidos (aqui, as chaves são deste app: sem a nota do CorrerIA). O id do OpenRouter
// (google/gemma…) leva o nome da empresa do modelo, mas o consumo fica no OpenRouter
const usageNotes = e => { const I = e.ias || {}; return aiNotes({ emUso: [I.escolhida, I.pesquisa, (e.ia || {}).nome], usadas: ((e.uso_ia || {}).ultimas || []).map(c => (/\//.test(c.ia) ? 'openrouter' : c.ia)), entidades: I.lista || [], daCentral: () => false }); };

export function usageCard(e) {
  const u = e.uso_ia;
  if (!u || !u.hoje || !(u.dias || []).length) return '';
  S.usoDia = chosenUsage(u, S.usoDia);
  return html`<section class="card" id="uso">${hdr('chart', 'Uso da IA')}<p class="lead">Quantas vezes o CorrerIA usou a IA, dia a dia.</p>
      ${usageBody(u, { dia: S.usoDia, aberto: S.usoAberto, custo: chunks([usageRequest(e.uso_pedido), monthCost(e.custo_ia)]), notas: { notas: usageNotes(e), aberta: S.usoOndeAberto },
        ultimos: (u.ultimas || []).map(c => ({ nome: usageName(c.tipo), erro: RES_USAGE[c.resultado], motivo: c.erro, detalhes: [c.ia, usageSeconds(c.segundos), `≈ ${thousandTokens(c.tokens)} tokens`, shortWhen(c.quando)] })) })}
    </section>`;
}
// O tamanho dos últimos pedidos à IA (vão só as ferramentas dos apps da pergunta), desde que o app ligou
function usageRequest(p) {
  if (!p || !p.perguntas) return '';
  // Sem as rodadas e as ferramentas, que são por dentro (o registro mostra)
  return html`<p class="usage-remark usage-request">Cada pergunta gasta, em média, ≈ ${thousandTokens(p.tokens * (p.rodadas || 1))} tokens.</p>`;
}
