/* O Mais, o Sobre e as Novidades da versão. */
import { pedir } from "../api/server.js";
import { ic } from "../components/icons.js";
import { novasB } from "../components/news-badge.js";
import { render } from "../core/render.js";
import { S, lateral } from "../core/state.js";
import { cab, dobrarTudoBt, tituloLinha } from "../core/theme.js";
import { GITHUB, SOBRE_PORQUE, problemUrl, sobreApps, versoesHtml } from "../shared/about.js";
import { daCasa } from "../shared/house.js";
import { html, pedacos, trechos } from "../shared/lit.js";
import { botaoAdicionar, botaoProcurar } from "./add-menu.js";
import { botaoCheia } from "./chat.js";
import { comAlexa } from "./external-mcps.js";
import { quadrosOn } from "./find-things.js";
import { comEncomendas } from "./gov-emails.js";
import { comProg } from "./program.js";
import { hasRadio } from "./radio.js";
import { iaOn, rondasOn } from "./rounds-ask.js";
import { comCelular } from "./settings-house.js";
import { hasTopics } from "./followed-topics.js";
import { hasWatchedPages } from "./watched-pages.js";

export function telaMais() {
  const linha = (a, icone, titulo, txt) => html`<button class="linha" data-a="${a}"><span class="rot-ic">${ic(icone)}</span><span class="linha-t"><b>${titulo}</b><small>${txt}</small></span>${ic('chev', 'ic-s chev')}</button>`;
  // Com a IA ligada, o Agora é a primeira linha; sem ela, é onde o app abre (o ‹ volta para ele): com a barra lateral à vista (lateral, que o DESK
  // desenha de novo), os Gráficos ficam só nela. A linha da barra lateral é a escolha da ronda (Roteiros; Antes Minhas rondas); as Rondas do Mais (a
  // configuração) ficam também no computador
  const lado = lateral(), comIA = iaOn(S.e), rondas = S.e && S.e.apps.length && rondasOn(S.e);
  return html`${topoTela('Mais', lado ? '' : comIA ? 'Conversa' : 'Gráficos')}
      <section class="card linha-card mais-menu">${comIA && !lado ? linha('tela-agora', 'chart', 'Gráficos', 'Os módulos, o tempo, a energia e os sensores.') : ''}${rondas ? linha('tela-rondas', 'ronda', 'Rondas', 'Os roteiros pelos módulos e o aviso de cada um.') : ''}${comEncomendas(S.e) ? linha('tela-encomendas', 'package', 'Encomendas', 'O que chega hoje e o que está a caminho.') : ''}${hasWatchedPages(S.e) ? linha('pw-open', 'eye', 'Páginas vigiadas', 'O que mudou nas páginas que você escolheu.') : ''}${hasTopics(S.e) ? linha('tp-open', 'newspaper', 'Assuntos acompanhados', 'O que saiu de novo no que você gosta.') : ''}${comAlexa(S.e) ? linha('tela-alexa', 'speaker', 'Alexa', 'Mandar recado ou áudio, e os alarmes.') : ''}${hasRadio(S.e) ? linha('tela-radio', 'radio', 'Rádio', 'As favoritas da casa, nesta tela ou nas caixas de som.') : ''}${comProg(S.e) ? linha('tela-programar', 'code', 'Programar', 'O Claude Code, o Antigravity e o Codex do seu computador.') : ''}${comCelular(S.e) ? linha('tela-celular', 'inbox', 'Do celular', 'O que você compartilhou e falta guardar.') : ''}${rondas && !lado ? linha('tela-relatorio', 'relatorio', 'Relatório', 'Histórico das rondas, atrasos e PDF.') : ''}${S.e && S.e.apps.length ? linha('tela-ano', 'calendar', 'O ano da casa', 'O que a casa fez no ano, módulo por módulo.') : ''}${quadrosOn(S.e) ? linha('tela-quadros', 'gauge', 'Quadros', 'Os sensores, o tempo e o placar dos Gráficos.') : ''}${linha('opcoes', 'gear', 'Configurações', 'Integrações, WhatsApp, MCP, dados e aparência.')}
        ${linha('sobre', 'info', 'Sobre', 'CorrerIA Code, os módulos e o GitHub.')}</section>
      <p class="mais-ver"><b>Correr<span class="ia">IA</span></b><small>v${(S.e && S.e.versao) || ''} · Pergunte e peça a qualquer módulo, aqui ou no WhatsApp.</small></p>`;  // O nome, a versão e o que o app é
}

/* ---------- Relatório das rondas (tela + Baixar PDF) */
/* Os nomes da família, na ordem dela, em botões, e no fim o Outro, com o De e o Até (S.rel.de e S.rel.ate, AAAA-MM-DD; o S.rel.cal é o mês aberto de
   um dos dois: {lado, mes, meses}) */
export const REL_PERIODOS = [['7d', 'Últimos 7 dias'], ['mes', 'Este mês'], ['mes-passado', 'Mês passado'], ['30d', 'Últimos 30 dias'], ['90d', 'Últimos 3 meses'], ['tudo', 'Tudo']];
export const isoDia = d => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
export const diaBR = iso => iso.split('-').reverse().join('/');
export const mesMais = (ym, n) => { const [y, m] = ym.split('-').map(Number); return isoDia(new Date(y, m - 1 + n, 1)).slice(0, 7); };

/* ---------- Configurações › Integrações › Sensores no Home Assistant (depois do Uso da IA, como nos outros apps) */
// Só os que valem agora (o do WhatsApp com o WhatsApp ligado; o do certificado com o WhatsApp ou o conector MCP); sem nenhum, o cartão some. Os da
// casa com algum app ligado (o das rondas com as Rondas; o do resumo com o Resumo do dia)
const SENSOR_DIZ = {
  'sensor.correria_certificado': 'os dias até o certificado vencer',
  'binary_sensor.correria_whatsapp': 'se o WhatsApp está conectado',
  // Os da casa
  'sensor.correria_hoje_nos_apps': 'quantas coisas dos módulos pedem atenção hoje',
  'sensor.correria_saude_da_casa': 'a nota da casa, de 0 a 100',
  'sensor.correria_rondas_atrasadas': 'quantas rondas passaram do prazo',
  'sensor.correria_resumo_do_dia': 'a hora do último Resumo do dia',
};
export function cardSensores(e) {
  if (!daCasa().ha) return '';
  const on = !!(e.sensores && e.sensores.ligado);
  const ids = (e.sensores && e.sensores.lista) || Object.keys(SENSOR_DIZ);
  if (!ids.length) return '';
  const lista = ids.filter(id => SENSOR_DIZ[id]).map(id => [id, SENSOR_DIZ[id]]);
  return html`<section class="card" id="sensores">${cab('activity', 'Sensores no Home Assistant')}
      <div class="linha-sw"><div>${tituloLinha('activity', 'Criar sensores')}<span>O que o CorrerIA acompanha aparece no Home Assistant, para usar em painéis e automações.</span></div>
        <button class="sw${on ? ' on' : ''}" data-a="sensores" role="switch" aria-checked="${on}" aria-label="Criar sensores"></button></div>
      ${on ? html`<div class="sub-op"><div class="sub-box sensor-list">${lista.map(([id, o]) => html`<div class="sensor-row"><code>${trechos(id, /_/g, () => html`_<wbr>`)}</code><span>${o}</span></div>`)}</div></div>` : ''}</section>`;
}

export const SOBRE = { este: 'correria', versao: () => (S.e && S.e.versao) || '', ic: k => html`<span class="rot-ic" aria-hidden="true">${ic(k)}</span>`, fora: ic('external-link', 'sb-ext') };
const linkFora = (href, corpo, cls) => html`<a class="${cls}" href="${href}" target="_blank" rel="noopener">${corpo}</a>`;
const ICONE_TELA = { Procurar: 'busca', Alexa: 'speaker', 'Rádio': 'radio', Programar: 'code', Encomendas: 'package', 'Páginas vigiadas': 'eye', 'Assuntos acompanhados': 'newspaper', 'Do celular': 'inbox', Quadros: 'gauge', Rondas: 'ronda', 'Editar ronda': 'pencil', 'Nova ronda': 'plus', 'Configurações': 'gear', Mais: 'mais', Sobre: 'info', Conversas: 'conversas', Conversa: 'chat', 'Gráficos': 'chart', Roteiros: 'ronda', 'Relatório': 'relatorio', 'O ano da casa': 'calendar' };
// O ícone do app ao lado do nome (o raio no quadrado inclinado), na cor do app
export const ICONE_APP = html`<svg class="app-ic" viewBox="0 0 64 64" aria-hidden="true"><rect x="8" y="8" width="48" height="48" rx="13" transform="rotate(-8 32 32)" fill="var(--accent)"/><path d="M35 14 19 35h12l-2 15 16-21H33l2-15z" fill="#1a1206" stroke="#1a1206" stroke-width="2" stroke-linejoin="round"/></svg>`;
export const tituloTela = titulo => pedacos([ICONE_TELA[titulo] ? html`<span class="rot-ic tela-ic" aria-hidden="true">${ic(ICONE_TELA[titulo])}</span>` : '', titulo]);
/* Toda tela tem o alto do app, como a Conversa e os Gráficos: o ícone e o nome (no computador, na barra lateral) com o «Olá», o ‹ de voltar, o
   título com o ícone e, à direita, o Tela cheia e o Adicionar. */
export const eyebrowApp = () => html`<p class="eyebrow"><button type="button" class="brand ir-inicio" data-a="lado-ir" data-v="" tabindex="-1" aria-label="CorrerIA: ir para o início" title="Início">${ICONE_APP}Correr<span>IA</span></button>${S.ch.ola ? html`<span class="ola"><span class="ola-sep"> · </span>Olá, ${S.ch.ola}</span>` : ''}</p>`;
export const topoTela = (titulo, volta) => html`<header class="cab cab-sub" data-busca-fora><div class="cab-l">${eyebrowApp()}<div class="cab-tela">${volta ? html`<button class="voltar" data-a="voltar">${ic('back', 'ic-s')}${volta}${volta === 'Conversa' && !lateral() ? novasB() : ''}</button>` : ''}<h1>${tituloTela(titulo)}</h1></div></div>
        <div class="cab-bts">${S.e ? pedacos([S.tela === 'procurar' ? '' : botaoProcurar(S.e), botaoCheia(S.e), botaoAdicionar(S.e)]) : ''}</div></header>`;
/* O que mudou na versão que está rodando e, na linha que dobra, nas cinco de antes. O texto vem do CHANGELOG.md da imagem (o release_notes.py) */
function carregarNovidades() {
  S.novidades = [];
  pedir('novidades').then(r => { S.novidades = r.versoes || []; if (S.tela === 'sobre') render(); }).catch(() => { S.novidades = undefined; });
}
function cardNovidades() {
  if (S.novidades === undefined) carregarNovidades();
  const V = S.novidades;
  return !V.length ? '' : html`<section class="card" id="novidades">${cab('megaphone', 'Novidades da versão')}${versoesHtml(V, { aberta: S.novAntes, botao: { id: 'nov-antes', 'data-a': 'nov-antes' }, icone: ic('archive-restore', 'ic-s'), seta: ic('chev', 'ic-s seta') })}</section>`;
}
export function sobre() {
  return html`${topoTela('Sobre', 'Mais')}
      ${dobrarTudoBt('.card > .rot')}
      <div class="sobre-topo"><span class="sb-raio" aria-hidden="true">${ic('zap')}</span>
        <h2 class="sb-nome">Correr<span>IA</span> Code</h2><p class="sb-oque">desenvolvimento de softwares</p><p class="sb-lema">Feito na correria, rodado pela IA.</p></div>
      ${cardNovidades()}
      <section class="card">${cab('hourglass', 'Por que CorrerIA?')}
        <p class="sb-txt">${SOBRE_PORQUE}</p></section>
      <section class="card">${cab('layers', 'Os módulos')}
        ${sobreApps()}</section>
      ${linkFora(problemUrl(), html`${ic('external-link', 'ic-s')}Relatar problema`, 'btn larga sb-report')}
      ${linkFora(GITHUB, html`${ic('external-link', 'ic-s')}Meu GitHub`, 'btn pri larga sb-github')}`;
}
