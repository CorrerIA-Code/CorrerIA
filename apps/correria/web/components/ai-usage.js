/* O cartão do Uso da IA. */
import { S } from "../core/state.js";
import { cab } from "../core/theme.js";
import { juntarE } from "../screens/boards.js";
import { quandoCurto } from "../screens/settings-house.js";
import { corpoUso, custoUso, notasIA, site, usoEscolhido, usoSegundos } from "../shared/ai-usage.js";
import { html, pedacos } from "../shared/lit.js";
import { CH } from "./ai-card.js";
import { guardada, ic } from "./icons.js";

/* ---------- Configurações › Integrações › Uso da IA: as chamadas da IA do WhatsApp e da conversa da tela (tokens estimados), no padrão dos outros
   apps: Hoje, 7 dias e Este mês; uma barra por dia (tocar mostra o dia); os tipos; Últimas chamadas recolhidas */
// O WhatsApp é o responder no WhatsApp; o Resumo, o do dia e o da semana no celular. Um nome por tipo; quando o pedido foi por uma chave
// daqui, a IA vem no fim («conversa:claude»: Conversa por chat (Claude API))
const TIPO_USO = { whatsapp: 'Responder no WhatsApp', telegram: 'Responder no Telegram', conversa: 'Conversa por chat', pesquisa: 'Pesquisa na internet', resumo: 'Resumo do dia e da semana', quadro: 'Foto da NASA em português',
  arquivo: 'Ler fotos e PDFs', teste: 'Testar o modelo escolhido', golpe: 'Procurar sinais de golpe numa mensagem', encomenda: 'Ler e-mail de encomenda', mudanca: 'Dizer o que mudou numa página', assunto: 'Assuntos acompanhados',
  compromisso: 'Procurar compromisso nos e-mails', email: 'Resumir os e-mails do governo', 'ferramentas:sentido': 'Entender de qual módulo é cada pergunta (Gemini API)' };
// Os apps que usam a central daqui (nas palavras de quem usa): «EconomIA: achar parecidos», «InventarIA: pesquisa na internet», «GerencIA: perguntas
// à IA (Claude)»
export const APP_NOME = { cronologia: 'CronologIA', economia: 'EconomIA', gerencia: 'GerencIA', inventario: 'InventarIA', memoria: 'MemorIA', odisseia: 'OdisseIA', resolvia: 'ResolvIA', correria: 'CorrerIA' };
// O que é do próprio CorrerIA também com o nome do app na frente, como as linhas dos outros apps
function nomeUso(k) {
  if (TIPO_USO[k]) return `CorrerIA: ${TIPO_USO[k]}`;
  const [tipo, prov] = String(k || '').split(':');
  if (TIPO_USO[tipo] && CH[prov]) return `CorrerIA: ${TIPO_USO[tipo]} (${CH[prov].nome} API)`;
  const m = /^(sentido|busca|direta|fala):([a-z0-9]+)(?::(claude|gemini|chatgpt|openrouter))?(?::(.+))?$/.exec(String(k || ''));
  if (!m) return String(k || '');
  const a = APP_NOME[m[2]] || m[2], q = (CH[m[3]] || CH[m[1] === 'fala' ? 'gemini' : 'claude']).nome;
  // O que o app pediu («GerencIA: Ler holerite (Gemini)»); sem o nome do pedido (os de antes), «pedidos sem descrição». O achar parecidos do
  // EconomIA diz o que é, «reconhecer o mesmo produto nas lojas e ofertas»
  if (m[1] === 'fala' && m[4]) return `${a}: ${m[4]} (${q})`;  // Escrever a conversa gravada, do MemorIA
  if (m[1] === 'fala') return `${a}: ${m[2] === 'correria' ? 'Passar' : 'passar'} a fala para texto (${q}${m[2] === 'correria' ? ' API' : ''})`;
  return m[1] === 'sentido' ? `${a}: ${m[2] === 'economia' ? 'reconhecer o mesmo produto nas lojas e ofertas' : 'comparar textos pelo sentido'}` : m[1] === 'busca' ? `${a}: pesquisa na internet${m[3] ? ` (${q})` : ''}` : `${a}: ${m[4] ? maiuscula(m[4]) : 'pedidos antigos sem descrição'} (${q})`;
}
// O custo do mês por app e tipo (uma linha cada, como antes), só por app (quem gasta), por IA ou só pelo tipo (o que gasta)
const AGRUPAR_USO = [['linha', 'Módulo e tipo', 'list-checks'], ['app', 'Módulo', 'package'], ['ia', 'IA', 'sparkles'], ['tipo', 'Tipo', 'layers']];
const TIPO_GRUPO = { conversa: 'Conversa por chat', whatsapp: 'Responder no WhatsApp', telegram: 'Responder no Telegram', pesquisa: 'Pesquisa na internet', busca: 'Pesquisa na internet', resumo: 'Resumo do dia e da semana', quadro: 'Foto da NASA em português',
  arquivo: 'Ler fotos e PDFs', teste: 'Testar o modelo escolhido', ferramentas: 'Entender de qual módulo é cada pergunta', sentido: 'Reconhecer o mesmo produto', fala: 'Passar a fala para texto', direta: 'Pedidos antigos sem descrição', email: 'Resumir os e-mails do governo', golpe: 'Procurar sinais de golpe numa mensagem', compromisso: 'Procurar compromisso nos e-mails', encomenda: 'Ler e-mail de encomenda', mudanca: 'Dizer o que mudou numa página', assunto: 'Assuntos acompanhados' };
export const maiuscula = t => String(t).charAt(0).toUpperCase() + String(t).slice(1);
export function grupoUso(k, por, ia) {
  const s = String(k || ''), m = /^(sentido|busca|direta|fala):([a-z0-9]+)(?::(?:claude|gemini|chatgpt|openrouter))?(?::(.+))?$/.exec(s);
  if (por === 'app') return m ? (APP_NOME[m[2]] || m[2]) : 'CorrerIA';
  // O pedido do app pelo que ele pediu (a conversa do GerencIA junto da Conversa): o pedido antigo, de antes de o CorrerIA guardar o nome, diz de
  // qual app é
  if (por === 'tipo') return m && m[1] === 'direta' ? (m[3] ? maiuscula(m[3]) : `Pedidos antigos sem descrição (${APP_NOME[m[2]] || m[2]})`) : TIPO_GRUPO[s.split(':')[0]] || nomeUso(s);
  if (por === 'ia') {
    const p = ia || (/:(claude|gemini|chatgpt|openrouter)(?::|$)/.exec(s) || [])[1] || (/^(sentido:|ferramentas:sentido$)/.test(s) ? 'gemini' : '');
    return CH[p] ? `${CH[p].nome} API` : 'Pedidos antigos, sem o nome da IA';
  }
  return nomeUso(s);
}
// De quando são os preços da conta: a última leitura do dia ou, antes da primeira, a tabela que veio com o app
const MONTHS = ['janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho', 'julho', 'agosto', 'setembro', 'outubro', 'novembro', 'dezembro'];
const pricesFrom = c => { const [year, month, day] = String(c.precos_em || c.precos_de || '').split('-'); return !year ? '' : day ? `Preços lidos em ${day}/${month}/${year}.` : `Preços de ${MONTHS[month - 1]} de ${year}.`; };
// o custo estimado das chamadas diretas (os tokens de verdade, pelos preços do dia)
function custoDoMes(c) {
  if (!c || !(c.tipos || []).length) return '';
  // : um cartão, a linha que fecha e abre (fechado, o escolhido ao lado) e as escolhas numa barra só
  const por = AGRUPAR_USO.some(([k]) => k === S.usoPor) ? S.usoPor : 'linha', grupos = {}, agF = guardada('correria-uso-por-fechado') === '1';
  for (const t of c.tipos) {
    const g = grupoUso(t.tipo, por, t.ia), x = grupos[g] || (grupos[g] = { nome: g, usd: 0, tokens: 0, chamadas: 0, buscas: 0 });
    x.usd += +t.usd || 0;
    x.tokens += (t.entrada || 0) + (t.cache_lida || 0) + (t.cache_gravada || 0) + (t.saida || 0);
    x.chamadas += t.chamadas || 0;
    x.buscas += t.buscas || 0;
  }
  const linhas = Object.values(grupos).sort((a, b) => b.usd - a.usd);
  // Um modelo novo pode chegar antes de o app saber quanto ele custa: os tokens contam, e o custo diz o que falta
  const sp = c.sem_preco || [], falta = sp.length ? html`<p class="uso-nota">Sem preço na tabela: ${sp.length > 1 ? `${sp.slice(0, -1).join(', ')} e ${sp[sp.length - 1]}` : sp[0]}. O custo ${sp.length > 1 ? 'deles' : 'dele'} não está somado.</p>` : '';
  // Só as que têm chave ou gastaram neste mês
  const donos = ['claude', 'gemini', 'chatgpt', 'openrouter'].filter(p => ((S.e.central || {})[p] || {}).chave || c.tipos.some(t => grupoUso(t.tipo, 'ia', t.ia) === `${CH[p].nome} API`)).map(p => `do ${CH[p].nome} API`);
  return html`${custoUso([c.hoje, c.semana, c.mes], linhas, { titulo: html`<div class="como"><b>${ic('wallet', 'ic-s')}${['Custo do mês', juntarE(donos)].filter(Boolean).join(' ')}</b></div>`,
    meio: html`${falta}
      <div class="alto-card uso-agrupar"><div class="agrupar${agF ? ' fechado' : ''}"><button class="agrupar-l" id="uso-por-l" data-a="uso-por-dobra" aria-expanded="${!agF}">${ic('layers', 'ic-s')}<span>Agrupar por</span>${agF ? html`<span class="agrupar-val">· ${AGRUPAR_USO.find(([k]) => k === por)[1]}</span>` : ''}${ic('chev', 'ic-s seta')}</button>
      <div class="chips-tempo quatro uso-por" role="radiogroup" aria-labelledby="uso-por-l" ?hidden=${agF}>${AGRUPAR_USO.map(([k, n, i]) => html`<button role="radio" aria-checked="${por === k}" class="chip${por === k ? ' on' : ''}" data-a="uso-por" data-v="${k}">${ic(i, 'ic-s')}${n}</button>`)}</div></div></div>` })}<p class="uso-nota" id="uso-precos">${pricesFrom(c)}</p>`;
}
const RES_USO = { cota: 'recusado pelo limite', formato: 'resposta que não deu para ler', erro: 'erro' };
const milTokens = n => n >= 1000 ? `${String(Math.round(n / 100) / 10).replace('.', ',')} mil` : String(Math.round(n || 0));
export const USO_APP = { grade: 'uso-ts', quadro: 'uso-t', rotulo: 'k', valor: v => html`<b>${v}</b>`, nota: 'uso-nota', mil: milTokens, toque: d => ({ 'data-a': 'uso-dia', 'data-v': d }),
  ic: n => ic({ seta: 'chev', relogio: 'clock', info: 'info' }[n], 'ic-s'),
  openai: () => html`ChatGPT: veja o consumo e o custo na ${site('https://platform.openai.com/usage', 'OpenAI Platform')}. O saldo fica em ${site('https://platform.openai.com/settings/organization/billing', 'Billing')}.` };
// as IAs em uso: a de conversar, a de pesquisar e as dos últimos pedidos (aqui, as chaves são deste app: sem a nota do CorrerIA). O id do OpenRouter
// (google/gemma…) leva o nome da empresa do modelo, mas o consumo fica no OpenRouter
const notasDoUso = e => { const I = e.ias || {}; return notasIA({ emUso: [I.escolhida, I.pesquisa, (e.ia || {}).nome], usadas: ((e.uso_ia || {}).ultimas || []).map(c => (/\//.test(c.ia) ? 'openrouter' : c.ia)), entidades: I.lista || [], daCentral: () => false }); };

export function cardUso(e) {
  const u = e.uso_ia;
  if (!u || !u.hoje || !(u.dias || []).length) return '';
  S.usoDia = usoEscolhido(u, S.usoDia);
  return html`<section class="card" id="uso">${cab('chart', 'Uso da IA')}<p class="lead">Quantas vezes o CorrerIA usou a IA, dia a dia.</p>
      ${corpoUso(u, { dia: S.usoDia, aberto: S.usoAberto, custo: pedacos([pedidoUso(e.uso_pedido), custoDoMes(e.custo_ia)]), notas: { notas: notasDoUso(e), aberta: S.usoOndeAberto },
        ultimos: (u.ultimas || []).map(c => ({ nome: nomeUso(c.tipo), erro: RES_USO[c.resultado], motivo: c.erro, detalhes: [c.ia, usoSegundos(c.segundos), `≈ ${milTokens(c.tokens)} tokens`, quandoCurto(c.quando)] })) })}
    </section>`;
}
// O tamanho dos últimos pedidos à IA (vão só as ferramentas dos apps da pergunta), desde que o app ligou
function pedidoUso(p) {
  if (!p || !p.perguntas) return '';
  // Sem as rodadas e as ferramentas, que são por dentro (o registro mostra)
  return html`<p class="uso-nota uso-pedido">Cada pergunta gasta, em média, ≈ ${milTokens(p.tokens * (p.rodadas || 1))} tokens.</p>`;
}
