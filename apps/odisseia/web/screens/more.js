/* O Mais, o Sobre e as Novidades da versão. */
import { cardFalar, cardIA, cardMemoria } from "../components/ai-card.js";
import { cardUso } from "../components/ai-usage.js";
import { navItens } from "../components/fields.js";
import { DOBRAR_TUDO, card, topo } from "../components/header.js";
import { esc, ic } from "../components/icons.js";
import { barraAbas } from "../components/list-blocks.js";
import { comLado, telasDoLado } from "../components/nav.js";
import { bq, campoBusca } from "../components/search.js";
import { render } from "../core/render.js";
import { ABAS, S, api, ehTV } from "../core/state.js";
import { dia, ligados, semAcento } from "../helpers/format.js";
import { GITHUB, SOBRE_PORQUE, sobreApps, versoesHtml } from "../shared/about.js";
import { juntosPede1 } from "./draw-title.js";
import { bibOn, cardsLojas } from "./prices.js";
import { abaDados } from "./settings-data.js";
import { cardCorrerIA, cardGB, cardIGDB, cardKindle, cardSaidas, cardSensores, cardTMDB } from "./settings-integrations.js";
import { abaAparencia, abaOpcoes } from "./settings-options.js";

// Primeiro as telas do app, depois os Gráficos e o Relatório, como nos outros apps
export const MAIS = [['pesquisas', 'ir-pesquisas', 'sparkles', 'Pesquisas da IA', 'Novidades dos jogos, pela internet.'],  // Só com as Novidades dos jogos
  ['biblioteca', 'ir-biblioteca', 'library', 'Biblioteca de jogos', 'Os jogos das lojas, as horas e os preços.'],  // Só com uma loja ligada
  ['categorias', 'ir-categorias', 'tag', 'Categorias', 'Para agrupar os títulos, cada uma com a sua cor.'],
  ['graficos', 'ir-graficos', 'chart', 'Gráficos', 'O que está parado, o que espera há muito tempo e quem vê mais.'],
  ['relatorio', 'ir-relatorio', 'relatorio', 'Relatório', 'Os gráficos, os gêneros, as plataformas e os títulos, em PDF.'],
  ['config', 'ir-config', 'ajustes', 'Configurações', 'Integrações, dados, aparência e opções.'], ['sobre', 'sobre', 'info', 'Sobre', 'CorrerIA Code, os apps e o GitHub.']];
export function telaMais() {
  const linha = ([k, a, icone, titulo, txt]) => `<button class="linha" data-a="${a}" data-tela="${k}"><span class="rot-ic">${ic(icone)}</span><span class="linha-t"><b>${titulo}</b><small>${txt}</small></span>${ic('chev', 'ic-s chev')}</button>`;
  const lado = comLado() ? telasDoLado() : new Set(navItens().map(([k]) => k));
  return topo('Mais') + `<section class="card linha-card">${MAIS.filter(([k]) => !lado.has(k) && (k !== 'pesquisas' || novOn()) && (k !== 'biblioteca' || bibOn())).map(linha).join('')}</section>
      <p class="mais-ver"><b>Odisse<span class="ia">IA</span></b><small>v${esc(S.e.versao)} · ${O_QUE_E}</small></p>`;  // O nome, a versão e o que o app é (a linha dele no Sobre)
}
/* ----------: Mais › Pesquisas da IA › Novidades, a seção Novidades na ficha do jogo e, em Opções, as Novidades dos jogos ("E na tela de config
   poder definir a cada x tempo receber alerta as novidades e quem recebe"). O modelo é o das Novidades do InventarIA: o que a IA achou fica no
   servidor, e a lista e a ficha leem dali, sem chamar a IA */
export const novOn = () => !!(S.e && S.e.ajustes.ia && S.e.ajustes.novidades && S.e.ajustes.tipos.jogo);
export const NOV_TIPO = { atualizacao: 'Atualização', temporada: 'Temporada', expansao: 'Expansão', evento: 'Evento', servidores: 'Fim dos servidores', anuncio: 'Anúncio', outro: 'Novidade' };
export const NOV_GRANDES = ['temporada', 'expansao', 'servidores'];
export const NOV_HORAS = Array.from({ length: 48 }, (_, k) => `${String(k >> 1).padStart(2, '0')}:${k % 2 ? '30' : '00'}`);
const MES = ['jan.', 'fev.', 'mar.', 'abr.', 'maio', 'jun.', 'jul.', 'ago.', 'set.', 'out.', 'nov.', 'dez.'];
export const novData = d => { const [y, m, dd] = String(d).split('-'); return dd ? `${+dd} ${MES[+m - 1]} ${y}` : m ? `${MES[+m - 1]} ${y}` : y; };
export const novDe = id => (S.nov && S.nov.jogos.find(j => j.id === id)) || null;
export const novNovas = r => ((r && r.novidades) || []).filter(x => x.nova).length;
export const novTotal = r => ((r && r.novidades) || []).length;
export const quandoNov = iso => (iso ? dia(iso.slice(0, 10)) : '');
/* As novidades por ler dos jogos acompanhados ({id: quantas}, que o servidor manda no estado, no /api/rev e nas rotas das novidades) são as linhas
   do cartão Novidades para ler, e quantas linhas ele tem é o número ao lado do Agora (nada mais do Agora daqui pede uma ação). O cartão escondido na
   Ordem dos cartões não conta. porNovas: devolve se mudou; as da ficha que acabou de abrir já não contam, com o servidor ainda gravando */
export function porNovas(m) {
  const n = Object.fromEntries(Object.entries(m || {}).filter(([id]) => !S.novLidas.has(id))), mudou = JSON.stringify(n) !== JSON.stringify(S.novas);
  S.novas = n;
  return mudou;
}
export const porNov = r => { S.nov = r; porNovas(r.novas); };
export const novasLer = () => (novOn() ? S.e.titulos.filter(t => S.novas[t.id]) : []);
export const numeroAgora = () => (S.e.nao_abriu ? 0 : ((S.e.ajustes.agora_ocultos || []).includes('novidades') ? 0 : novasLer().length) + juntosPede1());  // E a escolha que espera a sua resposta
export function telaConfig() {
  const abas = barraAbas(ABAS.map(([k, n, i]) => `<button role="tab" aria-selected="${S.aba === k}" class="${S.aba === k ? 'on' : ''}" data-a="aba" data-v="${k}">${ic(i, 'ic-s')}${n}</button>`).join(''), 'cfg');
  const l = ligados();
  const corpo = S.aba === 'dados' ? abaDados() : S.aba === 'aparencia' ? abaAparencia() : S.aba === 'opcoes' ? abaOpcoes()
    // CorrerIA › IA › Memória da IA › Falar › Uso da IA › as integrações próprias do app (o TMDB e o IGDB) › Sensores
    : cardCorrerIA() + cardIA() + (S.e.ajustes.ia ? cardMemoria() + cardFalar() + cardUso() : '')
      + (l.some(ehTV) ? cardTMDB() + cardSaidas() : '') + (l.includes('jogo') ? cardIGDB() : '') + (l.includes('livro') ? cardGB() + cardKindle() : '') + cardsLojas() + cardSensores();
  if (semAcento(bq('config')) || S.cfgTodas) {  // Procurando, os cartões de todas as abas (e no Abrir tudo e no Fechar tudo)
    const tudo = cardCorrerIA() + cardIA() + (S.e.ajustes.ia ? cardMemoria() + cardFalar() + cardUso() : '') + (l.some(ehTV) ? cardTMDB() + cardSaidas() : '')
      + (l.includes('jogo') ? cardIGDB() : '') + (l.includes('livro') ? cardGB() + cardKindle() : '') + cardsLojas() + cardSensores() + abaDados() + abaAparencia() + abaOpcoes();
    return topo('Configurações', 'Mais') + campoBusca('config', 'Procurar nas configurações', DOBRAR_TUDO) + `<div class="cfg-grade">${tudo}</div>`;
  }
  return topo('Configurações', 'Mais') + campoBusca('config', 'Procurar nas configurações', DOBRAR_TUDO) + abas + `<div class="cfg-grade">${corpo}</div>`;
}
const O_QUE_E = 'Filmes, séries, jogos e livros, e onde assistir.';  // A mesma linha no Mais e no Sobre
export const SOBRE = { este: 'odisseia', versao: () => S.e.versao, icones: { clapperboard: 'play' }, ic: k => `<span class="rot-ic" aria-hidden="true">${ic(k)}</span>`, fora: ic('external-link', 'sb-ext') };
/* O Novidades da versão, logo abaixo do cartão da CorrerIA Code: o que o CHANGELOG.md diz da que está rodando (o novidades.py) e, numa linha que
   dobra, das de antes */
function carregarVersoes() {
  if (S.versoes) return;
  S.versoes = [];
  api.get('novidades/versao').then(r => { S.versoes = r.versoes; render(); }, () => { S.versoes = null; });
}
function cardVersao() {
  carregarVersoes();
  const V = S.versoes || [];
  return !V.length ? '' : card('versao', 'megaphone', 'Novidades da versão', versoesHtml(V, { aberta: S.versoesAbertas, botao: 'id="versoes-l" data-a="versoes-dobra"', icone: ic('archive-restore', 'ic-s'), seta: ic('chev', 'ic-s seta') }));
}
export function telaSobre() {
  return topo('Sobre', 'Mais') + `<div class="dobrar-linha"><button type="button" class="dobrar-tudo" data-cabecas=".card > .rot" data-escopo="#app" data-min="1" hidden></button></div>
      <div class="sobre-topo"><span class="sb-raio" aria-hidden="true">${ic('zap')}</span>
        <h2 class="sb-nome">Correr<span>IA</span> Code</h2><p class="sb-oque">desenvolvimento de softwares</p><p class="sb-lema">Feito na correria, rodado pela IA.</p></div>
      ${cardVersao()}
      ${card('porque', 'hourglass', 'Por que CorrerIA?', `<p class="sb-txt">${SOBRE_PORQUE}</p>`)}
      ${card('apps', 'layers', 'Os apps', sobreApps())}
      <a class="btn pri sb-github" href="${GITHUB}" target="_blank" rel="noopener">${ic('external-link', 'ic-s')}Meu GitHub</a>`;
}
