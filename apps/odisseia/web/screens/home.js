/* A tela Agora. */
import { card, topo } from "../components/header.js";
import { comLado, ic } from "../components/icons.js";
import { acompanhandoJogo, emAndamento, jogandoJogo, lendoLivro, linhaTit } from "../components/title-row.js";
import { S, ehTV } from "../core/state.js";
import { dia, ep, epDe, hojeISO, juntos, ligados, plural, queSaem, sai, saiEm, semFechar } from "../helpers/format.js";
import { site } from "../shared/ai-usage.js";
import { administra } from "../shared/home-assistant.js";
import { emTexto, html, juntar, nothing, pedacos } from "../shared/lit.js";
import { agoraGratis, agoraSagas, sagasOn } from "./categories.js";
import { agoraFree, freeOn } from "./free-games.js";
import { botaoOrdem, cartoesDe } from "./charts.js";
import { cardJuntos, estreou } from "./draw-title.js";
import { novOn, novasLer } from "./more.js";
import { agoraPromo, graOn, preOn } from "./prices.js";
import { dataHora } from "./settings-data.js";

// O que não veio (sem conexão, o servidor reiniciando): a frase e o Tentar de novo no mesmo lugar (com o botão embaixo, a frase não repete o «tente
// de novo»)
export const curta = txt => String(txt).replace(/ (Espere um pouco e tente|Tente) de novo\.$/, '');
export const deNovo = (txt, a, v) => html`<p class="lead">${curta(txt)}</p><div class="acoes"><button class="btn out" data-a="${a}" data-v=${v || nothing}>${ic('refresh', 'ic-s')}Tentar de novo</button></div>`;
/* O que um cartão pede sozinho e não chegou fica em FALTA, com a frase: o lugar dele a mostra, com o Tentar de novo. Não pede de novo a
   cada desenho; sem conexão, vem sozinho na volta (o religar) */
export const FALTA = new Map();  // o nome do pedido → { txt, semRede, pedir }
export const faltou = (nome, err, pedir) => FALTA.set(nome, { txt: err.message, semRede: !!err.semRede, pedir });
export const faltaHtml = nome => deNovo(FALTA.get(nome).txt, 'falta-de-novo', nome);
export function pedirDeNovo(nome) { const x = FALTA.get(nome); FALTA.delete(nome); if (x) x.pedir(); }
// O ícone do app ao lado do nome (o mesmo desenho do ícone do add-on), na cor do app
export const ICONE_APP = html`<svg class="app-ic" viewBox="0 0 64 64" aria-hidden="true"><rect x="8" y="8" width="48" height="48" rx="13" transform="rotate(-8 32 32)" fill="var(--accent)"/><path d="M26 21.5v21a2 2 0 0 0 3 1.7l17-10.5a2 2 0 0 0 0-3.4L29 19.8a2 2 0 0 0-3 1.7z" fill="#1a1206"/></svg>`;
const lista = (ts, opts) => html`<ul class="titulos">${ts.map(t => linhaTit(t, opts))}</ul>`;
const ordem = ts => ts.toSorted((a, b) => String(b.atualizado).localeCompare(String(a.atualizado)));

/* ---------- Agora */
/* O que não cabe num cartão abre nele mesmo, com o Ver mais (N); aberto, fica até recarregar */
export const verMais = (k, n) => n < 1 || S.abertos.has(k) ? '' : html`<div class="acoes ver-todos"><button class="btn out" data-a="ver-mais" data-v="${k}">${ic('chev', 'ic-s abaixo')}Ver mais (${n})</button></div>`;
// os cartões do Agora, cada um com o id da ordem guardada (agora_ordem), o ícone, o nome e o que mostra (nada, sem títulos);
// só os dos tipos que a casa controla
export const quieto = t => t.situacao === 'quero' && !emAndamento(t) && !lendoLivro(t) && !jogandoJogo(t) && !acompanhandoJogo(t);
export function listaAgora() {
  const ts = S.e.titulos, l = ligados(), c = [];
  const cartao = (id, icone, nome, mostra) => c.push({ id, icone, nome, html: mostra });
  const deTitulos = (id, icone, nome, quais, opts) => cartao(id, icone, nome, () => { const x = ordem(ts.filter(quais)); return x.length ? card(id, icone, html`${nome} <span class="cont">${x.length}</span>`, lista(x, opts), nome) : ''; });
  if (l.includes('serie')) deTitulos('vendo', 'play', 'Continuar vendo', emAndamento, { mais1: true });
  if (l.includes('livro')) deTitulos('lendo', 'book-open', 'Continuar lendo', lendoLivro);
  if (l.includes('jogo')) {
    deTitulos('jogando', 'gamepad', 'Continuar jogando', jogandoJogo);  // Os jogos em Jogando
    deTitulos('acompanhando', 'sparkles', 'Acompanhando', acompanhandoJogo);  // Jogos zerados em acompanhamento de atualizações/expansões
  }
  if (novOn()) cartao('novidades', 'sparkles', 'Novidades para ler', () => {  // Uma linha por jogo; a ficha dele marca como lidas
    const x = ordem(novasLer());
    return x.length ? card('para-ler', 'sparkles', html`Novidades para ler <span class="cont">${x.length}</span>`, html`<ul class="titulos">${x.map(t => linhaTit(t, { dest: true, sub: plural(S.novas[t.id], 'nova', 'novas') }))}</ul>`, 'Novidades para ler') : '';
  });
  if (l.includes('serie')) cartao('episodios', 'calendar', 'Novos episódios', () => {
    const ate = new Date(hojeISO() + 'T12:00:00'); ate.setDate(ate.getDate() + 30);
    const ateISO = ate.toISOString().slice(0, 10);
    const novos = queSaem(ts.filter(t => t.tipo === 'serie')).filter(t => sai(t) <= ateISO);
    return novos.length ? card('episodios', 'calendar', html`Novos episódios <span class="cont">${novos.length}</span>`, html`<ul class="titulos">${novos.map(t => linhaTit(t, { dest: true, sub: `${ep(epDe(t).temp, epDe(t).ep)} · ${emTexto(dia(sai(t)))}` }))}</ul>`, 'Novos episódios') : '';
  });
  if (l.includes('filme') || l.includes('jogo')) cartao('saem', 'ticket', 'Vão sair', () => {  // O que sai hoje também; Os filmes, com os jogos
    const saem = queSaem(ts.filter(t => t.tipo !== 'serie'));
    const v = S.abertos.has('saem') ? saem : saem.slice(0, 6);
    return saem.length ? card('saem', 'ticket', html`Vão sair <span class="cont">${saem.length}</span>`, html`<ul class="titulos">${v.map(t => linhaTit(t, { dest: true, sub: 'sai ' + emTexto(saiEm(t.data)) }))}</ul>${verMais('saem', saem.length - v.length)}`, 'Vão sair') : '';
  });
  if (sagasOn()) cartao('sagas', 'layers', 'Continuações', agoraSagas);
  if (graOn()) cartao('gratis', 'gift', 'Grátis na Epic', agoraGratis);
  if (freeOn()) cartao('free', 'gift', 'Jogos grátis', agoraFree);
  if (preOn()) cartao('promo', 'zap', 'Em promoção', agoraPromo);
  // No computador, estes três na largura toda, com os títulos em duas colunas (o .largo do styles.css)
  for (const [id, dom, nome, icone, so, vt] of [['quero', 'quero', 'Quero ver', 'bookmark', t => ehTV(t.tipo), ''], ['quero_jogar', 'quero-jogar', 'Quero jogar', 'gamepad', t => t.tipo === 'jogo', 'jogo'], ['quero_ler', 'quero-ler', 'Quero ler', 'book-open', t => t.tipo === 'livro', 'livro']]) {
    if (vt ? !l.includes(vt) : !l.some(ehTV)) continue;
    cartao(id, icone, nome, () => {
      const quero = ordem(ts.filter(t => quieto(t) && so(t)));
      const bts = [!vt && quero.filter(estreou).length > 1 && html`<button class="btn out" data-a="sorteio">${ic('dices', 'ic-s')}O que ver hoje</button>`,
        quero.length > 6 && html`<button class="btn out" data-a="ver-quero" data-v="${vt}">${ic('list', 'ic-s')}Ver todos</button>`].filter(Boolean);
      return quero.length ? card(dom, icone, html`${nome} <span class="cont">${quero.length}</span>`, pedacos([lista(quero.slice(0, 6), { mais1: true }), bts.length ? html`<div class="acoes ver-todos${bts.length > 1 ? ' dois' : ''}">${bts}</div>` : '']), nome, ' largo') : '';
    });
  }
  return c;
}
/* O desenho de abertura do Agora, como o caderno do ResolvIA e a etiqueta do InventarIA: um ingresso de cinema na cor do app. O número grande é o
   que sai hoje, os episódios, os filmes e os jogos (a mesma conta do sensor sai_hoje); sem nada hoje, o próximo, com o dia; sem nada com data, os
   títulos da lista. Embaixo, quantos estão na lista e em andamento (as contas dos Gráficos). Sem nenhum título, só o convite */
function ingresso() {
  const ts = S.e.titulos, h = hojeISO();
  if (!ts.length) return '';
  const saem = queSaem(ts), doDia = saem.filter(t => sai(t) === sai(saem[0])), n = doDia.length, anda = ts.filter(t => emAndamento(t) || lendoLivro(t) || jogandoJogo(t)).length;
  const partes = [[ts.length, ts.length === 1 ? 'título na lista' : 'títulos na lista'], [anda, 'em andamento']].filter(p => p[0]);
  let rot, num, un = '', nome = '', dito;
  if (!n) {
    const [q, tit] = partes.shift();
    [rot, num, un, dito] = ['Na lista', q, tit.split(' ')[0], `${q} ${tit}`];
  } else if (sai(saem[0]) === h) {
    const partesH = [['serie', 'episódio', 'episódios'], ['filme', 'filme', 'filmes'], ['jogo', 'jogo', 'jogos']]
      .map(([k, um, varios]) => [doDia.filter(t => t.tipo === k).length, um, varios]).filter(p => p[0]).map(p => plural(...p));
    const tudo = juntos(partesH);
    [rot, num, un] = [n === 1 ? 'Sai hoje' : 'Saem hoje', n, partesH.length > 1 ? tudo : tudo.replace(/^\d+ /, '')];
    dito = `${rot}: ${tudo}`;
  } else {
    const d = new Date(sai(saem[0]) + 'T12:00:00'), outroAno = d.getFullYear() !== Number(h.slice(0, 4));
    const f = o => d.toLocaleDateString('pt-BR', o), semana = f({ weekday: 'long' }).replace('-feira', '');
    rot = 'Próximo a sair';
    [num, un] = dia(sai(saem[0])) === 'amanhã' ? ['Amanhã', ''] : [f({ day: '2-digit', month: '2-digit' }), outroAno ? `de ${d.getFullYear()}` : semana];
    nome = doDia[0].nome + (n > 1 ? ` e mais ${n - 1}` : '');
    dito = `${rot}: ${nome}, ${un === semana ? `${semana}, ${num}` : `${num} ${un}`.trim().toLowerCase()}`;
  }
  return html`<div class="ingresso" role="img" aria-label="${[dito].concat(partes.map(p => p.join(' '))).join('. ')}."><div class="ing-corpo"><div class="ing-t"><p class="ing-rot">${rot}</p>
      <p class="ing-n">${num}${un ? html`<small>${un}</small>` : ''}</p>${nome ? html`<p class="ing-nome">${nome}</p>` : ''}</div>
      ${partes.length ? html`<p class="ing-l">${partes.map(([q, x]) => html`<span><b>${q}</b> ${x}</span>`)}</p>` : ''}</div><div class="ing-canhoto"><span class="ing-play">${ic('play')}</span></div></div>`;
}
// O arquivo dos dados não abriu: a casa sabe, em vez de ver uma lista vazia
export const naoAbriu = () => `Não consegui abrir os dados guardados. Nada foi apagado. ${administra() ? 'Restaure um backup ou importe um arquivo.' : 'Quem administra pode restaurar uma versão.'}`;
export const cardNaoAbriu = () => card('nao-abriu', 'alert', 'Os dados não abriram', html`<p class="lead">${naoAbriu()}</p>
      ${administra() ? html`<div class="acoes"><button class="btn out" data-a="ver-zips" data-v="backups">${ic('archive-restore', 'ic-s')}Ver backups</button></div>` : ''}`);
// e quando o app voltou sozinho à última versão boa, até alguém tocar em Entendi
const cardVoltou = () => S.e.voltou ? card('voltou', 'alert', 'Os dados não abriram', html`<p class="lead">O arquivo dos dados estragou. Voltei à versão de ${dataHora(S.e.voltou)}. O que mudou depois dela se perdeu.</p>
      <div class="acoes${administra() ? ' dois' : ''}"><button class="btn out" data-a="entendi">${ic('check', 'ic-s')}Entendi</button>${administra() ? html`<button class="btn out" data-a="ver-zips" data-v="versoes">${ic('archive-restore', 'ic-s')}Ver versões</button>` : ''}</div>`) : '';
// a casa nova. Uma frase, o passo certo (as contas, que sem elas nada é achado; depois, o primeiro título) e até três opções embaixo
function comeco(faltaTV, faltaJG) {
  const l = ligados(), quer = [l.some(ehTV) && 'ver', l.includes('jogo') && 'jogar', l.includes('livro') && 'ler'].filter(Boolean);
  const casa = quer.length > 1 ? `${quer.slice(0, -1).join(', ')} ou ${quer[quer.length - 1]}` : quer[0] || 'ver';
  const frase = faltaTV && faltaJG ? 'Conecte as contas grátis do TMDB e da Twitch para o OdisseIA achar os filmes, as séries e os jogos.'
    : faltaTV ? 'Ponha a chave grátis do TMDB para o OdisseIA achar os filmes e as séries.'
      : faltaJG ? 'Conecte a conta grátis da Twitch para o OdisseIA achar os jogos.' : `Adicione o que a casa quer ${casa}.`;
  const contas = html`<button class="btn pri" data-a="ir-config" data-v="integracoes">${ic('key', 'ic-s')}${faltaTV && faltaJG ? 'Conectar as contas' : faltaTV ? 'Pôr a chave' : 'Conectar a conta'}</button>`;
  const add = classe => html`<button class="btn ${classe}" data-a="adicionar">${ic('plus', 'ic-s')}Adicionar</button>`;
  return semFechar(() => card('comeco', 'flag', 'Vamos começar', html`<p class="lead">${frase}</p>
      <div class="comeco-acts">${faltaTV || faltaJG ? pedacos([contas, add('out')]) : add('nova')}${l.includes('livro') ? '' : html`<button class="btn out" data-a="aj-tipo" data-k="livro">${ic('book-open', 'ic-s')}Ligar os livros</button>`}${administra() ? html`<button class="btn out" data-a="ir-config" data-v="dados">${ic('subir', 'ic-s')}Importar backup</button>` : ''}</div>`));
}
export function telaAgora() {
  const e = S.e, ts = e.titulos;
  let h = juntar(topo('Agora'));
  if (e.nao_abriu) return juntar(h, cardNaoAbriu());
  // No celular, o ingresso logo embaixo do título; no computador, o primeiro do mosaico, com um cartão ao lado
  const ing = ingresso(), lado = comLado();
  h = juntar(h, cardVoltou(), cardJuntos(), lado ? '' : ing);
  const l = ligados(), faltaTV = !e.tmdb.chave && l.some(ehTV), faltaJG = !e.igdb.chave && l.includes('jogo');
  if (!ts.length) return juntar(h, comeco(faltaTV, faltaJG));
  if (faltaTV || faltaJG) {
    const txt = faltaTV && faltaJG ? html`Para procurar filmes e séries, crie a chave grátis no ${site('https://www.themoviedb.org/settings/api', 'TMDB')}. Para os jogos, crie um app grátis no ${site('https://dev.twitch.tv/console', 'Twitch Developers')}. Depois, cole tudo em Configurações.`
      : faltaTV ? html`Para procurar os filmes e as séries, crie a sua chave grátis no ${site('https://www.themoviedb.org/settings/api', 'TMDB')} e cole em Configurações.`
        : html`Para procurar os jogos, crie um app grátis no ${site('https://dev.twitch.tv/console', 'Twitch Developers')}. Cole o Client ID e o Client Secret em Configurações.`;
    h = juntar(h, card('comeco', 'key', 'Comece aqui', html`<p class="lead">${txt}</p><p class="lead">Os livros não pedem conta.</p>
        <div class="acoes${l.includes('livro') ? '' : ' dois'}">${l.includes('livro') ? '' : html`<button class="btn out" data-a="aj-tipo" data-k="livro">${ic('book-open', 'ic-s')}Ligar os livros</button>`}<button class="btn pri" data-a="ir-config" data-v="integracoes">${ic('key', 'ic-s')}${faltaTV && faltaJG ? 'Conectar as contas' : faltaTV ? 'Pôr a chave' : 'Conectar a conta'}</button></div>`));
  }
  // O Abrir tudo e o Fechar tudo dos cartões, sem busca: no fim da linha fina, à direita, antes deles: no computador, o mosaicoG. A Ordem
  // dos cartões, como nos Gráficos e no Agora dos outros apps, no fim da aba
  const cs = cartoesDe('agora'), cartoes = pedacos(cs.filter(r => !r.off).map(r => r.html())), corpo = pedacos([lado ? ing : '', cartoes]);
  h = juntar(h, html`<div class="dobrar-linha agora-dobrar"><button type="button" class="dobrar-tudo" data-cabecas=".card > .rot" data-escopo="#app" data-min="1" hidden></button></div>`);
  if (cartoes) h = juntar(h, html`<div class="g-mosaico">${corpo}</div>`);
  else if (cs.some(r => r.off && r.html())) h = juntar(h, html`${corpo}<p class="vazio gr-todos-off">Todos os cartões estão escondidos. Mostre algum em Ordem dos cartões.</p>`);
  else h = juntar(h, corpo, card('nada-agora', 'film', 'Nada esperando', html`<p class="lead">Tudo o que está na lista já foi concluído.</p>
        <div class="acoes"><button class="btn nova" data-a="adicionar">${ic('plus', 'ic-s')}Adicionar</button></div>`));
  return juntar(h, botaoOrdem('agora'));
}
