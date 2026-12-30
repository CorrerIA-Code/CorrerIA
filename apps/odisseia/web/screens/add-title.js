/* A janela de adicionar. */
import { loadList } from "../api/lists.js";
import { camCan } from "../components/barcode.js";
import { stored, ic } from "../components/icons.js";
import { tabBar } from "../components/list-blocks.js";
import { poster, allLists } from "../components/title-row.js";
import { speakAdd, screenKind } from "../components/voice.js";
import { openSheet } from "../core/navigation.js";
import { render } from "../core/render.js";
import { NAMES, S, KIND, api, isTV } from "../core/state.js";
import { enabled, searchFor, hasSource } from "../helpers/format.js";
import { site } from "../shared/ai-usage.js";
import { html, doMerge, live, chunks, valorVivo } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { iaOn } from "./chat.js";
import { again } from "./home.js";

// data-resultados: a seta para baixo na busca vai para as capas (o keyboard-keys.js)
export const grid = (rs, o) => html`<ul class="cartazes" ?data-resultados=${o === 'busca'}>${rs.map((r, i) => poster(r, i, o))}</ul>`;
// Uma fonte não respondeu e as outras sim: o que falta, em vez de um «Nada com esse nome» que não é verdade
const addFailures = fs => !(fs || []).length ? '' : html`<div class="add-msg">${fs.map(f => html`<p class="lead">${f}</p>`)}<div class="acoes"><button class="btn out" data-a="add-de-novo">${ic('refresh', 'ic-s')}Tentar de novo</button></div></div>`;
export function addSheet() {
  const a = S.add, l = enabled();
  if (a.tipo && !l.includes(a.tipo)) a.tipo = '';
  const noKey = !hasSource(a.tipo), search = a.q.trim().length >= 2;
  // O tipo do Adicionar em abas, as mesmas das Configurações e do Concluídos
  const sec = l.length > 1 ? tabBar(chunks([['', 'Tudo', 'layers'], ...l.map(k => [k, NAMES[k], (KIND[k] && KIND[k][1]) || 'layers'])].map(([v, n, i]) => html`<button role="tab" aria-selected="${a.tipo === v}" class="${a.tipo === v ? 'on' : ''}" data-a="add-tipo" data-v="${v}">${ic(i, 'ic-s')}<span>${n}</span></button>`)), 'add-abas', 'O que adicionar') : '';
  let res = '';
  // Com a IA ligada, o Colar mensagem e o Ler com IA (a foto) em cima das listas; o que a IA achou aparece em capas, como a busca
  const withAI = iaOn() && !noKey && !search;
  /* O Escrever à mão, ao lado dos dois da IA, embaixo do que a busca achou e quando falta a conta */
  const byHand = html`<button class="btn out" data-a="add-mao">${ic('pencil', 'ic-s')}Escrever à mão</button>`;
  const aiButtons = withAI ? html`<div class="acoes add-ia tres"><button class="btn out" data-a="add-colar" ?disabled=${a.lendo}>${ic('clipboard-paste', 'ic-s')}Colar mensagem</button><button class="btn out" data-a="add-ler" ?disabled=${a.lendo}>${ic('sparkles', 'ic-s')}Ler com IA</button>${byHand}</div><input type="file" id="add-ler-foto" accept="image/*" hidden>` : html`<div class="acoes add-ia">${byHand}</div>`;
  const missingGame = a.tipo === 'jogo' || (!a.tipo && !l.some(isTV));
  // Sem a chave do TMDB e a conta do IGDB, em Tudo só os livros têm de onde vir
  const bookOnly = a.tipo === 'livro' || (l.length === 1 && l[0] === 'livro') || (!a.tipo && l.includes('livro') && !l.some(k => k !== 'livro' && hasSource(k)));
  if (noKey) res = html`<p class="lead add-msg">${missingGame ? 'Falta a conta do IGDB.' : 'Falta a chave do TMDB.'}</p><div class="acoes"><button class="btn pri" data-a="ir-config" data-v="integracoes">${ic('key', 'ic-s')}${missingGame ? 'Conectar a conta' : 'Pôr a chave'}</button>${byHand}</div>`;
  else if (search) {
    if (a.erro) res = html`<div class="add-msg">${again(a.erro, 'add-de-novo')}</div>`;
    else if (!a.res) res = html`<p class="vazio add-msg">Procurando…</p>`;
    else {
      res = a.res.length ? html`${grid(a.res, 'busca')}<div class="acoes mais-pe">${byHand}</div>` : (a.falhas || []).length ? '' : html`<div class="add-msg"><p class="lead">Nada com esse nome. ${bookOnly ? 'Tente outra palavra' : 'Tente o nome original'}.</p><div class="acoes dois"><button class="btn out" data-a="add-limpar">${ic('x', 'ic-s')}Limpar</button>${byHand}</div></div>`;
      res = doMerge(res, addFailures(a.falhas));
    }
  } else if (withAI && (a.lendo || a.lidos)) {
    const L = a.lidos;
    res = chunks([aiButtons, a.lendo ? html`<p class="vazio add-msg">${a.lendo === 'foto' ? 'Lendo a foto…' : 'Lendo a mensagem…'}</p>`
      : html`<p class="${L.res.length ? 'lead' : 'vazio'} add-msg add-lidos">${L.res.length ? `Achei ${L.res.length === 1 ? '1 título' : L.res.length + ' títulos'}` : 'Nenhum título achado'} ${L.de === 'foto' ? 'na foto' : 'na mensagem'}.</p>${L.res.length ? grid(L.res, 'lidos') : ''}
          ${L.nao.length ? html`<p class="lead add-msg">Não achei: ${L.nao.join(', ')}. Procure pelo nome.</p>` : ''}
          <div class="acoes mais-pe"><button class="btn out" data-a="add-lidos-x">${ic('list', 'ic-s')}Ver as listas prontas</button></div>`]);
  } else if (bookOnly) {
    // os livros não têm listas prontas: o nome, o autor ou o código de barras (o ISBN). Sem https não há câmera ao vivo: a foto do código
    // (a câmera do celular abre do mesmo jeito) ou o número. Sem o texto da câmera
    const live = camCan();
    res = html`${aiButtons}
        <div class="acoes add-cod${live ? ' dois' : ''}">${live ? html`<button class="btn out" data-a="add-foto">${ic('image', 'ic-s')}Foto do código</button><button class="btn pri" data-a="add-codigo">${ic('scan-barcode', 'ic-s')}Ler código de barras</button>` : html`<button class="btn pri" data-a="add-foto">${ic('camera', 'ic-s')}Foto do código</button>`}</div>
        <input type="file" id="cod-foto" accept="image/*" capture="environment" hidden>
        <p class="credito">Dados do ${site('https://books.google.com', 'Google Books')}, da ${site('https://brasilapi.com.br', 'BrasilAPI')} e da ${site('https://openlibrary.org', 'Open Library')}.</p>`;
  } else {
    const L = a.listas[a.lista + ':' + a.tipo];
    if (!allLists().some(([k]) => k === a.lista)) a.lista = 'alta';
    // a auditoria UX de 9/12: as listas prontas são uma escolha, botões com a borda de 50 px numa grade que quebra a linha (eram pílulas
    // pretas de 40 px cortadas na borda), a marcada na cor do app. Os botões de escolha dos filtros (o .fg-ops), até a borda também na
    // última linha
    res = html`${aiButtons}<div class="fg"><div class="fg-ops listas-prontas" role="radiogroup" aria-label="Listas prontas">${allLists().map(([k, n, i]) => html`<button class="f-chip${a.lista === k ? ' on' : ''}" role="radio" aria-checked="${a.lista === k}" data-a="add-lista" data-v="${k}">${ic(i, 'ic-s')}<span>${n}</span></button>`)}</div></div>`;
    if (!L || (!L.itens.length && L.carregando)) res = doMerge(res, html`<p class="vazio add-msg">Abrindo…</p>`);
    else if (L.erro && !L.itens.length) res = doMerge(res, html`<div class="add-msg">${again(L.erro, 'add-de-novo')}</div>`);
    else res = doMerge(res, grid(L.itens, 'lista'), addFailures(L.falhas), L.erro ? html`<p class="lead add-msg">${L.erro}</p>` : '', L.mais ? html`<div class="acoes mais-pe"><button class="btn out" data-a="add-mais" ?disabled=${L.carregando}>${ic('plus', 'ic-s')}Mostrar mais</button></div>` : '');
    if (!L) loadList();
  }
  return { titulo: 'Adicionar', icone: 'plus', alta: true, corpo: html`<label class="busca add-busca">${ic('search')}<input id="add-q" type="search" placeholder="Procurar" aria-label="${searchFor(a.tipo)}" .value=${valorVivo(a.q)} enterkeyhint="search" autocomplete="off" ?disabled=${noKey}>${a.q ? html`<button class="limpar" data-a="add-limpar" aria-label="Limpar">${ic('x', 'ic-s')}</button>` : ''}</label>
      ${sec}${res}` };
}
// O Colar mensagem abre por cima do Adicionar (o Voltar volta a ele); o Ler com IA manda o texto
export function pasteSheet() {
  return { titulo: 'Colar mensagem', icone: 'clipboard-paste', corpo: html`<p class="lead">Cole uma mensagem com filmes, séries, jogos ou livros. A IA acha os títulos.</p>
      <textarea id="add-colar-txt" class="inp" rows="7" placeholder="Cole aqui a mensagem" aria-label="Mensagem" .value=${valorVivo(S.add.colar || '')}></textarea>`,
    pe: html`<button class="btn pri" data-a="add-colar-ler">${ic('sparkles', 'ic-s')}Ler com IA</button>` };
}
export async function readWithAI(body, src) {
  const a = S.add;
  a.lendo = src; a.lidos = null; render();
  try {
    const r = await api.post('ia/ler', body);
    if (S.add !== a) return;
    a.lidos = { de: src, res: r.resultados || [], nao: r.nao_achei || [] };
    if (src === 'mensagem' && a.lidos.res.length) a.colar = '';  // Sem achar nada, o texto fica para tentar de novo
  } catch (err) { toast(err.message); }
  if (S.add === a) { a.lendo = ''; render(); }
}
// O Falar abre a janela Falar, como nos outros apps: o microfone com o nível, o tempo e só o Pronto embaixo; o X, o fundo e o Voltar fecham
// (gravando, o Voltar só para de gravar). O que se falou abre no Adicionar, na busca, para conferir
export const speechTime = () => { const s = Math.max(0, Math.floor((Date.now() - S.add.falaIni) / 1000)); return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`; };
export function speakSheet() {
  const fa = S.add.fala, isListening = fa === 'ouvindo';
  const state = fa === 'abrindo' ? 'Abrindo o microfone…' : isListening ? 'Ouvindo…' : fa === 'entendendo' ? 'Entendendo…' : 'Toque no microfone e fale';
  const hint = isListening ? 'Diga o nome do filme, da série, do jogo ou do livro e toque em Pronto.' : fa === 'entendendo' ? 'O que você falou abre no Adicionar, para conferir.' : '';
  return { titulo: 'Falar', icone: 'mic', corpo: html`<div class="voz${isListening ? ' on' : ''}"><button type="button" class="voz-mic" id="voz-mic" data-a="voz-mic" aria-label="${isListening ? 'Pronto: buscar o que falei' : 'Começar a falar'}" ?disabled=${fa === 'abrindo' || fa === 'entendendo'}><span class="voz-anel" aria-hidden="true"></span>${ic('mic')}</button>
      <p class="voz-estado" aria-live="polite">${state}</p><p class="voz-tempo" id="voz-tempo" .textContent=${live(isListening ? speechTime() : '')}></p>${hint ? html`<p class="voz-dica">${hint}</p>` : ''}</div>`,
    pe: html`<button class="btn pri" id="voz-pronto" data-a="voz-pronto" ?disabled=${!isListening}>${ic('check', 'ic-s')}Pronto</button>` };
}
export function openSpeak() {
  S.add = { q: '', tipo: screenKind(), res: null, erro: '', buscando: false, lista: stored('odisseia-lista') || 'alta', listas: {}, fala: '' };
  openSheet({ tipo: 'falar' });
  speakAdd();
}
// Onde a casa joga ou assiste, uma das do título (os Gráficos contam por ela, nunca por todas onde ele saiu; sem escolher, a única que houver);
// tocar de novo tira
export function whereChoices(t) {
  const jg = t.tipo === 'jogo', o = t.onde || {};
  const ops = jg ? (t.plataformas || []) : [...new Set([...(o.assinatura || []), ...(o.gratis || [])])];
  if (ops.length < 2) return '';
  return html`<p class="onde-dica">${jg ? 'Onde a casa joga' : 'Onde a casa assiste'}: toque para marcar.</p><div class="escolhas">${ops.map(p => html`<button class="escolha${t.plataforma === p ? ' on' : ''}" data-a="plataforma" data-v="${p}" aria-pressed="${t.plataforma === p}">${ic(t.plataforma === p ? 'check' : jg ? 'gamepad' : 'tv', 'ic-s')}${p}</button>`)}</div>`;
}
