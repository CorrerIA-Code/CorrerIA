/* A Conversa. */
import { MAX_ANEXOS } from "../api/chat.js";
import { linhasModelos } from "../components/ai-card.js";
import { $, ABAS, guardada, guardar, ic } from "../components/icons.js";
import { FALTOU, cardDeNovo, junto, nomeNovas, novasB } from "../components/news-badge.js";
import { linhaGoogle } from "../components/quota.js";
import { VOZ, chaveDaVoz } from "../components/voice.js";
import { nAtras, nAtrasB } from "../core/navigation.js";
import { fixa } from "../core/panel-messages.js";
import { render } from "../core/render.js";
import { S, lateral } from "../core/state.js";
import { cab, dobrarTudoBt, setSemDobra } from "../core/theme.js";
import { site } from "../shared/ai-usage.js";
import { html, intercalar, live, nothing, pedacos, valorVivo } from "../shared/lit.js";
import { botaoAdicionar, botaoProcurar, cabPainel } from "./add-menu.js";
import { YT, botaoFalar2, botaoPri, semQuemResponda } from "./full-screen.js";
import { botoesGov } from "./gov-emails.js";
import { icApp } from "./home.js";
import { eyebrowApp, tituloTela } from "./more.js";
import { progConversa } from "./program.js";
import { RADIO_PANEL, hasRadio, isRadioOpen, radioNotice } from "./radio.js";
import { faixaRonda, rondasOn } from "./rounds-ask.js";
import { avisoDados, pendentes } from "./settings.js";
import { SPOTIFY_PANEL, isSpotifyOpen, spotifyReady } from "./spotify-place.js";
import { ytPode } from "./youtube.js";

/* ---------- Conversar com a IA: a mesma ponte do WhatsApp, pela tela (texto, foto ou PDF; vai para o app do assunto) */
// quatro sinais que ninguém digita, no lugar das marcas do *negrito* e do _itálico_, e o endereço de uma planilha ou de um documento da casa
const [BOLD, BOLD_END, ITALIC, ITALIC_END] = '\uE000\uE001\uE002\uE003';
const MARKS_OR_DOC = /([\uE000-\uE003]|https:\/\/docs\.google\.com\/(?:spreadsheets|document)\/d\/[\w-]+\/edit(?:#gid=\d+)?)/;
function formatLine(text) {  // um dentro do outro: *o total _de hoje_ é 10*
  const marked = junto(text).replace(/[\uE000-\uE003]/g, '').replace(/\*([^*\n]+)\*/g, `${BOLD}$1${BOLD_END}`).replace(/(^|\s)_([^_\n]+)_(?=\s|$|[.,!?])/g, `$1${ITALIC}$2${ITALIC_END}`);
  const levels = [{ parts: [] }], open = mark => levels.push({ mark, parts: [] });
  const close = () => { const { mark, parts } = levels.pop(); levels.at(-1).parts.push(mark === BOLD ? html`<b>${parts}</b>` : html`<i>${parts}</i>`); return mark; };
  marked.split(MARKS_OR_DOC).forEach((piece, i) => {
    if (piece === BOLD || piece === ITALIC) open(piece);
    else if (piece === BOLD_END || piece === ITALIC_END) {
      const ends = piece === BOLD_END ? BOLD : ITALIC, inside = [];
      for (let mark = close(); mark !== ends; mark = close()) inside.unshift(mark);  // o que abriu dentro e só fecha depois: segue aberto
      inside.forEach(open);
    } else if (piece) levels.at(-1).parts.push(i % 2 ? site(piece, 'Abrir no Google') : piece);  // com o nome no lugar do endereço
  });
  return levels[0].parts;
}
export function formatar(t) {  // o jeito do WhatsApp (*negrito*, _itálico_, listas com "- ") em HTML
  return pedacos(String(t || '').split(/\n{2,}/).map(par => {
    const ls = par.split('\n');
    if (ls.every(l => /^\s*[-•]\s+/.test(l))) return html`<ul>${ls.map(l => html`<li>${formatLine(l.replace(/^\s*[-•]\s+/, ''))}</li>`)}</ul>`;
    return html`<p>${intercalar(ls.map(formatLine), html`<br>`)}</p>`;
  }));
}
// As perguntas de cada app; à vista ficam 6, uma de cada app por vez, e em Editar perguntas mais 20 modelos: só perguntas que valem em qualquer
// casa, sem valores, compromissos, itens ou cômodos inventados
const SUGESTOES = {
  gerencia: ['Quanto gastei este mês?', 'O que vence esta semana?', 'Qual é o meu patrimônio hoje?', 'Quais contas faltam pagar este mês?', 'Quanto sobrou este mês?', 'Quanto rende a carteira por mês?'],
  cronologia: ['O que tem na agenda amanhã?', 'Quais remédios faltam hoje?', 'Quem está ganhando o placar?', 'O que tenho esta semana?', 'Quais rotinas estão atrasadas?'],
  resolvia: ['Quais tarefas vencem hoje?', 'Por onde eu começo hoje?', 'Quais tarefas estão sem prazo?', 'O que está atrasado?', 'Quantas tarefas eu tenho?'],
  inventario: ['Quanto valem os itens de cada cômodo?', 'Quais itens estão sem foto?', 'Quais cômodos valem mais?', 'Quantos itens tem cada categoria?', 'Quanto vale a casa toda?'],
  odisseia: ['O que a casa está vendo?', 'Que episódios saem esta semana?', 'O que está em alta para ver?', 'Onde assistir o que está na lista?'],
  memoria: ['O que eu anotei esta semana?', 'O que abre agora?', 'Qual foi a última coisa que eu anotei?', 'Quais blocos são meus?'],
  economia: ['Onde a compra fica mais barata?', 'Tem cupom bom agora?', 'O que está acabando?', 'Quanto vai dar a compra da lista?'],
  casa: ['Quais luzes estão acesas?', 'O que ficou ligado?', 'Tem alguma porta ou janela aberta?', 'Qual é a temperatura da casa?'],
};
const GERAIS = ['Resume o meu dia', 'O que eu tenho para fazer hoje?', 'O que vence nos próximos dias, em todos os módulos?',
  'Faz uma análise da casa: como estamos?', 'O que piorou neste mês?'];  // As análises (os indicadores da casa)
function perguntasDosApps(e) {
  const ids = e.apps.map(a => a.app).concat(e.casa && e.casa.ligado && e.casa.disponivel ? ['casa'] : []);
  const filas = ids.map(id => (SUGESTOES[id] || []).slice()).filter(f => f.length), out = [];
  while (filas.some(f => f.length)) for (const f of filas) if (f.length) out.push(f.shift());  // uma de cada app por vez
  return ids.length ? [...new Set(out.concat(GERAIS))] : [];
}
/* Perguntas prontas: as dos apps ligados até a pessoa editar (Editar perguntas, guardadas no aparelho em correria-perguntas); na conversa vazia
   ficam à vista, e o ✨ ao lado da caixa abre as mesmas a qualquer momento */
const PERG = 'correria-perguntas', GOLPE = 'É golpe?';  // A de conferir uma mensagem suspeita
const COMO = 'Como faço para receber os avisos no celular?';  // «Como faço para…?», pelo manual
export function perguntas(e) {
  const todas = perguntasDosApps(e), g = todas.length ? [GOLPE] : [], pad = todas.slice(0, 6).concat(g), modelos = g.concat(todas.length ? [COMO] : [], todas.slice(6, 26));
  try {
    const v = JSON.parse(localStorage.getItem(PERG) || 'null');
    if (Array.isArray(v)) return { lista: v.filter(x => typeof x === 'string' && x.trim()), pad, modelos };
  } catch { /* sem o armazenamento do aparelho: as dos apps */ }
  return { lista: pad, pad, modelos };
}
export function guardarPerguntas(lista) {
  try { if (lista == null) localStorage.removeItem(PERG); else localStorage.setItem(PERG, JSON.stringify(lista)); } catch { /* modo privado */ }
}
export function perguntaNova() {
  const ed = S.ch.editando, t = ed && (ed.rascunho || '').trim();
  if (!t) return;
  ed.lista.push(t); ed.rascunho = ''; render();
  const inp = $('#ch-ed-txt'); if (inp) inp.focus();
}
// Em Editar perguntas, Perguntas prontas e Mais perguntas fecham num toque no título, com a seta no canto (o aparelho lembra, em
// correria-perguntas); de início, as duas abertas
function edFechadas() {
  try { const o = JSON.parse(guardada('correria-perguntas') || '{}'); return o && typeof o === 'object' ? o : {}; } catch { return {}; }
}
export function edDobrar(k) {
  const o = edFechadas();
  o[k] = !o[k];
  guardar('correria-perguntas', JSON.stringify(o));
}
const edCab = (k, icone, titulo, fechada) => html`<button type="button" class="ch-ed-h ch-ed-dobra${k === 'mais' ? ' ch-ed-mais' : ''}" data-a="ch-ed-dobra" tabindex="-1" data-v="${k}" aria-expanded="${!fechada}">${ic(icone, 'ic-s')}<span>${titulo}</span><span class="dobra-ic" aria-hidden="true">${ic('chev', 'ic-s')}</span></button>`;
function blocoPerguntas(e) {
  const ed = S.ch.editando;
  const F = edFechadas();
  if (ed) return html`<div class="ch-ed">${dobrarTudoBt('.ch-ed-dobra', '.ch-ed')}${edCab('prontas', 'pencil', `Perguntas prontas (${ed.lista.length})`, F.prontas)}
        ${F.prontas ? '' : html`${ed.lista.map((q, i) => html`<div class="ch-ed-lin"><textarea id="ch-ed-q-${i}" class="ch-ed-txt" data-ed-i="${i}" rows="${Math.min(4, Math.max(1, Math.ceil(q.length / 32)))}" maxlength="120" enterkeyhint="done" data-size="off" aria-label="Mudar “${q}”" .value=${valorVivo(q)}></textarea><button class="ch-ed-x" data-a="ch-ed-tirar" data-v="${i}" aria-label="Tirar “${q}”" title="Tirar">${ic('x', 'ic-s')}</button></div>`)}
        <div class="ch-ed-nova"><input id="ch-ed-txt" class="inp" maxlength="120" placeholder="Nova pergunta" aria-label="Nova pergunta" enterkeyhint="done" .value=${valorVivo(ed.rascunho || '')}>
          <button class="btn nova" data-a="ch-ed-add">${ic('plus', 'ic-s')}Adicionar</button></div>`}
        ${((mais) => mais.length ? html`${edCab('mais', 'sparkles', `Mais perguntas (${mais.length})`, F.mais)}
          ${F.mais ? '' : mais.map(q => html`<button class="ch-ed-lin ch-ed-modelo" data-a="ch-ed-por" data-v="${q}" aria-label="Pôr “${q}”"><span>${q}</span><span class="ch-ed-mais-ic">${ic('plus', 'ic-s')}</span></button>`)}` : '')(
        perguntas(e).modelos.filter(q => !ed.lista.includes(q)))}
        <div class="ch-ed-bts"><button class="btn out" data-a="ch-ed-padrao">${ic('rotate-ccw', 'ic-s')}Padrão</button><button class="btn pri" data-a="ch-ed-pronto">${ic('check', 'ic-s')}Pronto</button></div></div>`;
  const { lista } = perguntas(e);
  return html`${lista.length ? html`<div class="ch-sug">${lista.map(t => html`<button class="chip" data-a="ch-sug" data-v="${t}">${ic('sparkles', 'ic-s')}${t}</button>`)}</div>` : ''}
      <button class="ch-ed-abrir" data-a="ch-ed-abrir">${ic('pencil', 'ic-s')}Editar perguntas</button>`;
}
// a casa nova. O passo certo é a IA, que sem ela ninguém responde; depois, o primeiro app
const semNenhumaIA = e => !((e.ias || {}).lista || []).length && !(e.ia || {}).simulada;
/* As telas que a resposta diz, cada uma com o Abrir. A do CorrerIA abre aqui mesmo (o open-path.js, igual em todos os apps, abre a tela, a aba e o
   cartão e mostra o lugar); a de outro app, pelo /ir/… dele */
export const tocar = (a, v) => {
  const b = document.createElement('button');
  b.hidden = true; b.dataset.a = a;
  if (v != null) b.dataset.v = v;
  document.body.appendChild(b); b.click(); b.remove();
};
const TELAS_ABRE = [['tela-agora', 'Gráficos'], ['tela-rondas', 'Rondas'], ['tela-encomendas', 'Encomendas'], ['pw-open', 'Páginas vigiadas'], ['tp-open', 'Assuntos acompanhados'], ['tela-alexa', 'Alexa'], ['tela-radio', 'Rádio'], ['tela-programar', 'Programar'], ['tela-celular', 'Do celular'], ['tela-relatorio', 'Relatório'],
  ['tela-ano', 'O ano da casa'], ['tela-quadros', 'Quadros'], ['opcoes', 'Configurações'], ['sobre', 'Sobre']];
export const mapaTelas = () => ({
  telas: TELAS_ABRE, abas: ABAS.map(([k, n]) => [k, n]), config: 'opcoes',
  abre: async (tela, aba) => {
    if (aba) { S.aba = aba; guardar('correria-aba', aba); }
    if (tela === 'opcoes' && S.tela === 'opcoes') { S.busca = {}; render(); } else tocar(tela);  // a busca de antes esconderia o lugar
  },
  raiz: () => document, fora: '#lado, #nav, #toast, .abas-wrap, .barra, .ch-msg', cor: 'var(--accent)',
});
window.abreCaminho.mapa = mapaTelas;  // o teste abre cada caminho do manual
export const caminhoDe = t => { try { return t.split('/').map(decodeURIComponent).filter(Boolean).slice(0, 8); } catch { return []; } };  // um endereço quebrado
function telasDaResposta(m) {
  return pedacos((m.telas || []).filter(t => Array.isArray(t.caminho) && (t.href ? /^\/app\/[a-z0-9_]+\/ir\/[^"<>\s]+$/.test(t.href) : window.abreCaminho.sabe(t.caminho, mapaTelas()))).map(t => {
    const cam = t.caminho.map(String), bt = html`${ic('chev', 'ic-s')}Abrir`;
    return html`<div class="ch-tela"><span class="rot-ic">${ic(icApp(t.app))}</span><span class="ch-tela-t"><b>${cam[cam.length - 1]}</b><small>${[t.nome, ...cam.slice(0, -1)].join(' › ')}</small></span>${t.href
      ? html`<a class="btn out" data-a="abrir-app" href="${t.href}" target="_top">${bt}</a>` : html`<button class="btn out" data-a="abre-caminho" data-v="${cam.map(encodeURIComponent).join('/')}">${bt}</button>`}</div>`;
  }));
}
function comeco(e) {
  const passos = html`<ol class="passos"><li>Abra o módulo.</li><li>Vá em <b>Mais › Configurações › Integrações</b>.</li><li>Ligue o <b>CorrerIA</b>.</li></ol>`;
  setSemDobra(true);
  try {
    return html`<section class="card comeco" id="comeco">${cab('flag', 'Vamos começar')}${semNenhumaIA(e)
      ? html`<p class="lead">Escolha a IA que vai responder aqui.</p><div class="comeco-acts"><button class="btn pri" data-a="ir-ia">${ic('sparkles', 'ic-s')}Escolher a IA</button></div>`
      : html`<p class="lead">Ligue um módulo para perguntar e pedir por aqui:</p>${passos}`}</section>`;
  } finally { setSemDobra(false); }
}
export function conversa(e) {
  const c = S.ch, M = c.msgs;
  let corpo;
  if (M === null) corpo = html`<p class="vazio">Abrindo…</p>`;
  else if (!M.length && !c.enviando && FALTOU.conversa) corpo = cardDeNovo('conversa');
  else if (!M.length && !c.enviando) {
    // Os passos para ligar um app (o botão Configurações abria as do próprio CorrerIA, onde não há o que ligar). Sem IA ou sem app, o
    // «Vamos começar»
    if (!e.apps.length || semNenhumaIA(e)) corpo = comeco(e);
    else {
      corpo = html`<div class="ch-vazio"><p>Pergunte ou peça algo aos módulos${e.apps.some(a => (a.anexos || []).length) ? ', ou mande uma foto ou um PDF' : e.apps.some(a => (a.guarda || []).length) ? ', ou mande uma foto' : ''}.</p>
          ${blocoPerguntas(e)}</div>`;
    }
  } else {
    // Uma etapa de ronda leva o link do app dela (m.abrir: {texto, href}, sempre /app/<slug>…)
    const abrirApp = m => m.abrir && /^\/app\/[a-z0-9_]+([/?][^"<>\s]*)?$/.test(m.abrir.href || '')
      ? html`<a class="btn out ch-abrir" data-a="abrir-app" href="${m.abrir.href}" target="_top">${ic('link', 'ic-s')}${m.abrir.texto || 'Abrir'}</a>` : '';
    // A última, para o que vem embaixo dela: o e-mail do governo que chega depois não esconde o Sim de uma mudança que espera
    const fim = M.map(m => !m.gov).lastIndexOf(true);
    // A mudança que espera o sim (a última mensagem): o Sim e o Não para tocar, embaixo. O app que leu o arquivo pode não ser o do assunto:
    // embaixo da resposta, um toque manda o mesmo arquivo a outro
    const outrosApps = (m, k) => k === fim && (m.outros || []).length && !c.enviando
      ? html`<div class="ch-outros"><span>${ic('link', 'ic-s')}Era para outro módulo?</span>${m.outros.map(o => html`<button class="btn out" data-a="ch-para" data-app="${o.app}" data-nome="${o.nome}">${ic('chev', 'ic-s')}${o.nome}</button>`)}</div>` : '';
    // A resposta que veio da leitura de um arquivo diz qual (a miniatura, quando a tela a fez)
    const leuArquivo = (m, k) => {
      if (!m.arquivo) return '';
      const de = M.slice(0, k).reverse().find(x => x.papel !== 'ia' && x.anexo === m.arquivo);
      return html`<small class="ch-leu">${de && de.mini ? html`<img class="ch-mini" src="${de.mini}" alt="" width="28" height="28" loading="lazy" decoding="async">` : ic('clip', 'ic-s')}${m.arquivo}</small>`;
    };
    // O Desfazer embaixo do «Feito!», por 10 minutos
    const desfazer = (m, k) => k === fim && m.desfazer && !c.enviando && Date.now() - new Date(m.em).getTime() < 10 * 60 * 1000
      ? html`<div class="ch-desfazer"><button class="btn out" data-a="ch-desfazer">${ic('voltar', 'ic-s')}Desfazer</button></div>` : '';
    const ouvir = (m, k) => k === fim && m.papel === 'ia' && m.texto && !m.falso && !c.enviando && VOZ.tem()
      ? html`<div class="ch-ouvir"><button class="btn out" data-a="ch-ouvir">${VOZ.qual() === chaveDaVoz(m) ? html`${ic('x', 'ic-s')}Parar` : html`${ic('speaker', 'ic-s')}Ouvir`}</button></div>` : '';
    const sim = k => k === fim && M[k].confirmar && !c.enviando
      ? html`<div class="ch-sim"><button class="btn out" data-a="ch-resp" data-v="Não">${ic('x', 'ic-s')}Não</button><button class="btn pri" data-a="ch-resp" data-v="Sim">${ic('check', 'ic-s')}Sim</button></div>` : '';
    // As fontes da busca na web do Claude direto: o nome de cada site, num link que abre fora
    const fontes = m => {
      const L = (m.fontes || []).filter(x => /^https?:\/\//.test(String(x.url || '')));
      return L.length ? html`<div class="ch-fontes">${L.map(x => html`<span>${ic('globe', 'ic-s')}${site(x.url, x.titulo || x.url)}</span>`)}</div>` : '';  // Uma por linha
    };
    // As miniaturas de todas as fotos da mensagem
    const minis = m => pedacos((m.minis || (m.mini ? [m.mini] : [])).map(x => html`<img class="ch-mini" src="${x}" alt="" width="40" height="40" loading="lazy" decoding="async">`));
    corpo = pedacos([M.map((m, k) => html`<div class="ch-msg ${m.papel === 'ia' ? 'ia' : 'eu'}${m.ronda ? ' ronda' : ''}" data-gov=${m.gov || nothing}><div class="ch-bolha${m.falso ? ' falso' : ''}">${m.falso ? ic('alert', 'ic-s') : ''}${m.anexo ? html`<span class="ch-anexo">${minis(m) || ic('clip', 'ic-s')}${m.anexo}</span>` : ''}${m.texto ? (m.papel === 'ia' ? formatar(m.texto) : html`<p>${m.texto}</p>`) : ''}</div>${telasDaResposta(m)}${fontes(m)}${m.gov ? botoesGov(m.gov) : ''}${sim(k)}${desfazer(m, k)}${ouvir(m, k)}${outrosApps(m, k)}${abrirApp(m)}${leuArquivo(m, k)}${m.app ? html`<small class="ch-app">${m.app}</small>` : ''}</div>`), c.enviando ? html`<div class="ch-msg ia"><div class="ch-bolha ch-pensando" aria-label="Pensando"><span></span><span></span><span></span><em id="ch-passo" .textContent=${live(c.passo || '')}></em></div></div>` : '']);
  }
  const le = e.apps.some(a => (a.anexos || []).length || (a.guarda || []).length), f = c.fala, ouvindo = f === 'ouvindo' || f === 'abrindo';
  const mudo = semQuemResponda(e), lugar = f === 'ouvindo' ? 'Ouvindo…' : f === 'abrindo' ? 'Abrindo o microfone…' : f === 'entendendo' ? 'Entendendo…' : mudo ? 'Ligue um módulo para perguntar' : 'Sua pergunta';
  // Um botão só para o anexo (Tirar foto, Escolher fotos, Escolher arquivo), e o ✨ das perguntas prontas
  const esquerda = ouvindo ? html`<button class="ch-bt" data-a="ch-falar-x" aria-label="Cancelar" title="Cancelar">${ic('x')}<span class="ch-bt-n">Cancelar</span></button>`
    : le ? html`<button class="ch-bt${c.menu ? ' on' : ''}" data-a="ch-menu" aria-label="Anexar" title="Anexar" aria-expanded="${c.menu ? 'true' : 'false'}" ?disabled=${f}>${ic('clip')}<span class="ch-bt-n">Anexar</span></button>` : '';
  const rap = !ouvindo && M && M.length && e.apps.length && !c.anexos.length;  // Com um anexo, o Falar no lugar do ✨
  const aberto = rap && (c.rapidas || c.editando);
  const menu = le && c.menu && !ouvindo ? html`<div class="ch-menu" role="menu">
        <button class="ch-op" role="menuitem" data-a="ch-camera">${ic('camera', 'ic-s')}Tirar foto</button>
        <button class="ch-op" role="menuitem" data-a="ch-galeria">${ic('image', 'ic-s')}Escolher fotos</button>
        <button class="ch-op" role="menuitem" data-a="ch-anexar">${ic('file-text', 'ic-s')}Escolher arquivo</button></div>` : '';
  const temMsgs = !!(M && M.length) || c.enviando, aviso = pedacos([S.cheia ? '' : pedacos([linhaGoogle(e), linhasModelos(e)]), avisoDados(e)]);
  return html`<header class="cab"><div class="cab-l">${eyebrowApp()}<h1>${tituloTela('Conversa')}</h1></div>
        <div class="cab-bts">${lateral() ? '' : html`<button class="bt-icone aviso" data-a="conversas" data-novas-nome="Conversas" aria-label=${live(nomeNovas('Conversas'))} title="Conversas">${ic('conversas')}${novasB()}</button>
          ${M && M.length ? html`<button class="bt-icone" data-a="ch-nova" aria-label="Nova conversa" title="Nova conversa">${ic('plus')}</button>` : ''}`}
          ${e.apps.length && rondasOn(e) && !lateral() ? html`<button class="bt-icone${c.rondas || c.ronda ? ' on' : ''}${nAtras(e) ? ' aviso' : ''}" data-a="rondas" aria-label="${nAtras(e) ? `Roteiros: ${nAtras(e)} ${nAtras(e) === 1 ? 'ronda atrasada' : 'rondas atrasadas'}` : 'Roteiros'}" title="Roteiros" aria-expanded="${c.rondas ? 'true' : 'false'}">${ic('ronda')}${nAtrasB(nAtras(e))}</button>` : ''}
          ${botaoProcurar(e)}${botaoCheia(e)}${botaoAdicionar(e)}${lateral() || S.cheia ? '' : html`<button class="bt-icone" data-a="mais" aria-label="Mais" title="Mais">${ic('mais')}</button>`}</div></header>
      ${temMsgs ? '' : pedacos([radioNotice(), pendentes(e), progConversa(e), aviso])}
      <div class="ch-lista" id="ch-lista" data-rolagem=${temMsgs ? 'fim' : nothing}>${corpo}${temMsgs ? pedacos([progConversa(e), aviso, radioNotice(), pendentes(e)]) : ''}</div>
      <div class="ch-pe" data-rolagem-pe>
        ${faixaRonda()}
        ${aberto ? html`<div class="ch-rapidas">${blocoPerguntas(e)}</div>` : ''}${menu}
        ${c.anexos.length ? html`<div class="ch-prevs">${c.anexos.map((x, i) => html`<div class="ch-prev">${/^data:image\//.test(x.b64 || '') ? html`<img src="${x.b64}" alt="" width="40" height="40" decoding="async">` : ic('clip', 'ic-s')}<span>${x.nome}</span><button data-a="ch-anexo-rm" data-i="${i}" aria-label="Tirar ${x.nome}">${ic('x', 'ic-s')}</button></div>`)}${c.anexos.length < MAX_ANEXOS && !f ? html`<button class="ch-mais" data-a="ch-mais">${ic('plus', 'ic-s')}<span>Adicionar mais</span></button>` : ''}</div>` : ''}
        <div class="ch-barra${ouvindo ? ' ouvindo' : ''}">${esquerda}
          <textarea id="ch-txt" class="inp" data-main-field rows="1" data-size="off" aria-label="Sua pergunta" placeholder="${lugar}" enterkeyhint="${matchMedia('(hover: none) and (pointer: coarse)').matches ? 'enter' : 'send'}" ?disabled=${f || mudo} .value=${valorVivo(c.texto)}></textarea>
          ${rap ? html`<button class="ch-bt ch-qbt${aberto ? ' on' : ''}" data-a="ch-rapidas" aria-label="Perguntas prontas" title="Perguntas prontas" aria-expanded="${aberto ? 'true' : 'false'}">${ic('sparkles')}<span class="ch-bt-n">Perguntas prontas</span></button>` : ''}
          ${botaoFalar2(e)}${botaoPri(e)}</div>
      </div>`;
}
/* ---------- Tela cheia: numa tela grande (1100 px ou mais, como nos outros apps), o painel da CronologIA (o A seguir, as Tarefas do dia, o placar,
   a folha do MemorIA) toma a tela e a Conversa fica à direita, sempre à mão, para pedir qualquer coisa aos apps. O painel é a própria CronologIA
   (?painel=1), num quadro que não é redesenhado com a conversa. Sai pelo mesmo botão, pelo Esc, pelo Voltar do celular ou quando a tela fica
   estreita. */
export const LARGA = window.matchMedia ? matchMedia('(min-width: 1100px)') : null;
export const podeCheia = e => !!(e && e.painel && e.cheia && LARGA && LARGA.matches);
export function botaoCheia(e) {
  if (!podeCheia(e)) return '';
  // O nome ao lado do ícone (o botão só aparece com 1100 px ou mais), como o Conversar e o Falar dos outros apps no computador
  if (!S.cheia) return html`<button class="bt-icone bt-nome" data-a="cheia" aria-label="Tela cheia" title="Tela cheia">${ic('maximize')}<span>Tela cheia</span></button>`;
  // Fixar (a Conversa não recolhe mais) e Recolher (só solta)
  const f = fixa(), tf = f ? 'Soltar a Conversa' : 'Fixar a Conversa aberta';
  // O YouTube no alto da Conversa, enquanto a CronologIA não tem o botão dele no alto do painel
  return html`${ytPode(e) && !YT.botaoPainel ? html`<button class="bt-icone${YT.aberto ? ' on' : ''}" data-a="yt-abrir" aria-pressed="${YT.aberto}" aria-label="YouTube" title="YouTube">${ic('youtube')}</button>` : ''}${spotifyReady(e) && !SPOTIFY_PANEL.button ? html`<button class="bt-icone" data-a="spotify-toggle" aria-pressed="${isSpotifyOpen()}" aria-label="Spotify" title="Spotify">${ic('music')}</button>` : ''}${hasRadio(e) && !RADIO_PANEL.button ? html`<button class="bt-icone" data-a="radio-panel" aria-pressed="${isRadioOpen()}" aria-label="Rádio" title="Rádio">${ic('radio')}</button>` : ''}<button class="bt-icone${f ? ' on' : ''}" data-a="conversa-fixar" aria-pressed="${f}" aria-label="${tf}" title="${tf}">${ic('pin')}</button>${f ? '' : html`<button class="bt-icone" data-a="conversa-recolher" aria-label="Recolher a Conversa" title="Recolher a Conversa">${ic('recolher')}</button>`}${cabPainel() ? '' : html`<button class="bt-icone on" data-a="cheia" aria-label="Sair da tela cheia" title="Sair da tela cheia">${ic('minimize')}</button>`}`;
}
