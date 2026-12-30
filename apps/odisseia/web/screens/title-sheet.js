/* A ficha de um título. */
import { stashes } from "../components/fields.js";
import { capa, lbl, badge } from "../components/header.js";
import { $, withSide, stash, ic } from "../components/icons.js";
import { followingGame, brDate, bookSource, playingGame, readingBook, nameOf, pageTxt, leaveTxt } from "../components/title-row.js";
import { newRev, replace } from "../core/changes.js";
import { render } from "../core/render.js";
import { S, STATUS, KIND, api, isTV, readJSON, ref, statusN } from "../core/state.js";
import { pickCat } from "../core/theme.js";
import { eachOne, day, durationLen, ep, stillMissing, todayISO, hasStopped, pickPerson, plural, canNext, leavesIn, playTime, timeTxt } from "../helpers/format.js";
import { site } from "../shared/ai-usage.js";
import { attrs, asText, html, live, nothing, chunks, valorVivo } from "../shared/lit.js";
import { TEXT } from "../shared/text-sizes.js";
import { toast } from "../shared/toast.js";
import { whereChoices, grid } from "./add-title.js";
import { KIND_ICON, KEEP, deleteFooter, sagasOn } from "./categories.js";
import { ring, monthG } from "./charts.js";
import { categoryField } from "./draw-title.js";
import { isShort, again } from "./home.js";
import { priceField } from "./prices.js";
import { newsField } from "./research.js";
import { ratingsField } from "./title-ratings.js";

// A página em que parou, com o anel do «quantos de quantos» (o quanto já foi lido). O total também se muda (a fonte diz o de outra edição)
function pageField(t) {
  const p = t.pagina || 0, tot = t.paginas || 0;
  const a = tot ? ring({ valor: p, de: tot, parte: Math.round(100 * p / tot) + '%' }) : '';
  const end = stashes() ? 'Chegou ao fim: marque como Lido.' : 'Chegou ao fim? A lixeira embaixo tira da lista.';  // Sem o Lido
  const txt = p ? html`<b>${pageTxt(t)}</b>${tot ? html`<small>${p >= tot ? end : `Faltam ${plural(tot - p, 'página', 'páginas')}.`}</small>` : ''}${paceTxt(t) ? html`<small>${paceTxt(t)}</small>` : ''}` : html`<b>Ainda não começou</b><small>Marque a página para ficar em Lendo.</small>`;
  const num = (id, v, labelText) => html`<input class="inp" id="${id}" type="text" inputmode="numeric" pattern="[0-9]*" maxlength="5" autocomplete="off" .value=${valorVivo(v || '')} placeholder="0" aria-label="${labelText}">`;
  return html`<div class="form-field" data-resumo="${p ? pageTxt(t) : 'ainda não começou'}">${lbl('book-open', 'Página', 'f-page')}<div class="page-box">${a}<div class="page-txt">${txt}</div></div>
      <div class="page-sel">${num('f-page', p, 'Página em que parou')}<span>de</span>${num('f-pages', tot, 'Quantas páginas tem o livro')}
      <button class="btn pri" data-a="pagina">${ic('check', 'ic-s')}Marcar a página</button></div></div>`;
}
/* A nota só vale como salva depois da resposta do servidor. Até lá, o que se escreveu fica em NOTAS (e no aparelho): volta ao campo quando a ficha
   abre, e vai ao sair do campo, ao fechar a ficha e quando a conexão volta. antes: a nota como estava quando a pessoa começou (duas pessoas
   escrevendo ao mesmo tempo: o servidor fica com os dois textos) */
const NOTES = readJSON('odisseia-notas', {});
const storeNotes = () => stash('odisseia-notas', JSON.stringify(Object.fromEntries(Object.entries(NOTES).map(([k, n]) => [k, { txt: n.txt, antes: n.antes, erro: n.erro }]))));
const notesFit = n => { const r = TEXT - n; return r > 200 ? '' : r > 0 ? `${r === 1 ? 'Cabe' : 'Cabem'} mais ${plural(r, 'letra', 'letras')}.` : 'A nota chegou ao limite de ' + TEXT.toLocaleString('pt-BR') + ' letras.'; };
export function writeNote(t, txt) {
  const n = NOTES[t.id] || (NOTES[t.id] = { txt: '', antes: t.notas, erro: '' });
  n.txt = txt;
  storeNotes();
  const c = $('#f-notes-account');
  if (c) { c.textContent = notesFit(txt.length); c.hidden = !c.textContent; }
}
export async function saveNote(id) {
  const n = NOTES[id], t = S.e.titulos.find(x => x.id === id);
  if (!n || n.indo) return;
  if (!t || n.txt === n.antes) { delete NOTES[id]; storeNotes(); return; }
  const txt = n.txt;
  n.indo = true;
  try {
    const r = await api.post('titulo', { acao: 'mudar', id, campos: { notas: txt, notas_antes: n.antes } }), stayed = r.titulo.notas;
    replace(r.titulo);
    newRev(r.rev);
    if (n.txt === txt) delete NOTES[id];
    else Object.assign(n, { txt: n.txt.startsWith(txt) ? stayed + n.txt.slice(txt.length) : n.txt, antes: stayed, erro: '' });  // escreveu mais enquanto ia
    if (stayed !== txt) toast('Outra pessoa também escreveu nesta nota. Ficaram os dois textos.');
  } catch (err) { n.erro = err.message; }
  n.indo = false;
  storeNotes();
  render();
}
// as que ficaram por salvar, menos a do campo em que a pessoa escreve agora
export function saveNotes() {
  const a = document.activeElement, now = a && a.id === 'f-notas' && S.folha ? S.folha.id : '';
  Object.keys(NOTES).filter(id => id !== now).forEach(saveNote);
}
function notesField(t) {
  const n = NOTES[t.id], txt = n ? n.txt : t.notas, account = notesFit(txt.length);
  return html`<div class="form-field">${lbl('pencil', 'Notas', 'f-notas')}<textarea class="inp" id="f-notas" rows="3" maxlength="${TEXT}" placeholder="${isTV(t.tipo) ? 'O que a casa achou, quem indicou…' : 'Onde parou, o que achou…'}" .value=${valorVivo(txt)}></textarea>
      <p class="help-text" id="f-notes-account" aria-live="polite" ?hidden=${live(!account)} .textContent=${live(account)}></p>
      ${n && n.erro ? html`<div class="rating-missing" role="status"><p>A nota não foi salva. ${isShort(n.erro)}</p><button class="btn out" data-a="nota-salvar" data-id="${t.id}">${ic('refresh', 'ic-s')}Tentar de novo</button></div>` : ''}</div>`;
}
// Um toque duplo no «Vi o episódio» marcava dois: o botão espera a resposta e mais 0,8 s (o aria-disabled, que não tira o foco do teclado)
export const SEEING = new Set();
export const waits = id => SEEING.has(id) ? { 'aria-disabled': 'true' } : null;
// as situações de um título, na ficha e na linha de Mídias, e a de agora
const statusesOf = t => (t.tipo === 'livro' ? [['quero', 'Quero ler', 'bookmark'], ['lendo', 'Lendo', 'book-open'], ['visto', 'Lido', 'visto']]
  : t.tipo === 'jogo' ? [['quero', 'Quero jogar', 'bookmark'], ['jogando', 'Jogando', 'play'], ['acompanhando', 'Acompanhando', 'sparkles'], ['visto', 'Jogado', 'visto']]
    : Object.entries(STATUS).map(([k, [, i]]) => [k, statusN(t.tipo, k), i])).filter(([k]) => k !== 'visto' || stashes());
const statusNow = t => readingBook(t) ? 'lendo' : playingGame(t) ? 'jogando' : followingGame(t) ? 'acompanhando' : t.situacao;
function statusField(t) {
  const statusList = statusesOf(t), on = statusNow(t);
  return statusList.length < 2 ? '' : html`<div class="form-field">${lbl('bookmark', stashes() ? 'Situação' : 'Andamento')}<div class="choices">${statusList.map(([k, n, i]) => html`<button class="choice${on === k ? ' on' : ''}" data-a="sit" data-v="${k}">${ic(i, 'ic-s')}${n}</button>`)}</div></div>`;
}
/* No fim da linha, a situação de agora num botão, que abre a escolha das outras (a janela da categoria); a série segue com o próximo episódio. No
   celular, só o ícone */
export function statusTap(t, onCover) {
  const s = t.tipo === 'serie' ? [] : statusesOf(t), on = s.find(([k]) => k === statusNow(t));
  return s.length < 2 || !on ? '' : html`<button class="${onCover ? 'poster-bt' : 'plus-one status-tap'}" data-a="sit-rapida" data-id="${t.id}" aria-haspopup="dialog" aria-label="${on[1]}: ${t.nome}. Mudar" title="${on[1]}">${ic(on[2], 'ic-s')}${onCover ? '' : html`<span>${on[1]}</span>`}</button>`;
}
// A data em que viu, jogou ou leu: o botão com ela abre o mês embaixo
export const watchedField = (kind, v) => html`<div class="form-field" data-resumo="${v ? brDate(v) : 'sem a data'}">${lbl('calendar', statusN(kind, 'visto') + ' em')}<div class="choices"><button type="button" class="choice" id="watched-date" data-a="visto-data" data-v="${String(v || todayISO()).slice(0, 10)}" aria-expanded="${!!S.cal}">${ic('calendar', 'ic-s')}${v ? brDate(v) : 'Escolher a data'}</button></div>${S.cal ? monthG(S.cal) : ''}</div>`;
/* No seu ritmo, acaba em 9 dias: o que falta (as páginas do livro em Lendo, os episódios que já saíram da série) pelo que o título anda por dia (o
   ritmo do estado, a conta do pace.py). Com um dia para terminar, quanto por dia */
const leftToFinish = t => t.situacao !== 'quero' || t.cada ? 0 : t.tipo === 'livro' ? (t.pagina && t.paginas ? Math.max(0, t.paginas - t.pagina) : 0) : t.tipo === 'serie' && t.temp ? stillMissing(t) || 0 : 0;
function paceTxt(t) {
  const r = (S.e.ritmo || {})[t.id], d = r ? Math.ceil(leftToFinish(t) / r) : 0;
  return d > 0 && d <= 365 ? `No seu ritmo, ${t.tipo === 'livro' || t.fim ? 'acaba' : 'fica em dia'} em ${plural(d, 'dia', 'dias')}.` : '';
}
function finishField(t) {
  const n = leftToFinish(t), v = t.terminar || '', hj = todayISO(), unit = t.tipo === 'livro' ? ['página', 'páginas'] : ['episódio', 'episódios'];
  if (!n) return '';
  const days = v >= hj ? Math.round((new Date(v + 'T12:00') - new Date(hj + 'T12:00')) / 864e5) + 1 : 0, k = Math.ceil(n / days);
  const txt = !v ? '' : days ? `${k === 1 ? 'É' : 'São'} ${plural(k, ...unit)} por dia.` : `O dia passou, e ${n === 1 ? 'falta' : 'faltam'} ${plural(n, ...unit)}.`;
  return html`<div class="form-field" data-resumo="${v ? brDate(v) : 'sem dia'}">${lbl('calendar-days', 'Terminar até')}<div class="choices"><button type="button" class="choice${v ? ' on' : ''}" id="finish-date" data-a="terminar-data" data-v="${v >= hj ? v : hj}" aria-expanded="${!!S.cal}">${ic('calendar', 'ic-s')}${v ? brDate(v) : 'Escolher o dia'}</button>${v ? html`<button type="button" class="choice" data-a="terminar-tirar">${ic('x', 'ic-s')}Tirar</button>` : ''}</div>${S.cal && S.cal.futuro ? monthG(S.cal) : ''}${txt ? html`<p class="ep-info">${txt}</p>` : ''}</div>`;
}
// O trailer no YouTube, que veio com os detalhes do título
const trailerButton = t => t.trailer ? html`<div class="actions trailer"><a class="btn out" href="https://www.youtube.com/watch?v=${t.trailer}" target="_blank" rel="noopener noreferrer">${ic('play', 'ic-s')}Trailer</a></div>` : '';
export const sheetStatusTitle = t => ({ titulo: t.nome, icone: KIND_ICON[t.tipo], corpo: statusField(t) });
// De quem é o Parou em da ficha: a pessoa tocada, a que está na tela ou a primeira de Quem
export const whose = t => { const c = eachOne(t); return [S.folha.p, S.e.eu].find(p => c.includes(p)) || c[0]; };
/* Quanto tempo leva, na ficha do jogo; com as horas das lojas da Biblioteca, quanto falta para a história acabar */
function timeField(t) {
  const v = t.tempo || {}, already = (S.e.jogado || {})[t.id], wants = playTime(t);
  if (!wants) return '';
  const l = [['h', 'Só a história'], ['n', 'Com extras'], ['c', 'Com tudo']].filter(([k]) => v[k]).map(([k, n]) => [n, 'Cerca de ' + timeTxt(v[k])]);
  const missing = t.situacao !== 'visto' && already < wants ? timeTxt(wants - already) : '';
  if (already) l.push(['Já jogado', timeTxt(already) + (missing ? ` · ${missing === '1 hora' ? 'falta' : 'faltam'} cerca de ${missing}` : '')]);
  return html`<div class="form-field" data-resumo="cerca de ${timeTxt(wants)}">${lbl('hourglass', 'Quanto tempo leva')}<dl class="where-to">${l.map(([n, x]) => html`<div><dt>${n}</dt><dd>${x}</dd></div>`)}</dl></div>`;
}
export function titleSheet(t) {
  const e = S.e, each = eachOne(t), src = whose(t), at = hasStopped(t, src), can = canNext(t, src), side = withSide();
  const jg = t.tipo === 'jogo', lv = t.tipo === 'livro';
  const info = [t.ano, KIND[t.tipo][0], lv && t.paginas ? plural(t.paginas, 'página', 'páginas') : t.tipo === 'filme' ? durationLen(t.duracao) : t.tipo === 'serie' ? (t.temporadas.length ? plural(t.temporadas.length, 'temporada', 'temporadas') : '') : '',
    t.tipo === 'serie' && t.fim ? 'terminou' : '', t.tipo !== 'serie' && t.data && t.data >= todayISO() ? 'sai ' + leavesIn(t.data) : ''].filter(Boolean).join(' · ');
  const h = html`<div class="top-heading">${capa(t, true)}<div class="info">${t.original && t.original !== t.nome ? html`<span class="original">${t.original}</span>` : ''}<span class="meta">${badge(t)}${info}</span>${t.idade === '' ? html`<span class="meta">Sem idade indicada no Brasil</span>` : ''}${leaveTxt(t, true)}
      ${t.generos.length ? html`<span class="gens">${t.generos.map(g => html`<span class="tag">${g}</span>`)}</span>` : ''}${side && t.sinopse ? html`<p class="synopsis">${t.sinopse}</p>` : ''}${side ? trailerButton(t) : ''}</div></div>${side ? '' : trailerButton(t)}`;
  const C = {};  // os campos, pelo nome
  // Num livro, Quero ler, Lendo e Lido. Sem guardar o que foi concluído, nada de Visto, Jogado ou Lido; o título só está na lista. O que
  // anda continua: a série pelo Parou em; o livro pelo Andamento (Quero ler ou Lendo, que põe a página e leva ao Lendo do Agora). No filme
  // e no jogo só sobraria o Quero: a seção sai. Terminou: a lixeira tira da lista. Num jogo, Quero jogar, Jogando e Jogado (sem guardar o
  // que foi concluído, o Andamento: Quero jogar e Jogando)
  C.sit = statusField(t);
  if (t.situacao === 'visto') C.visto = watchedField(t.tipo, t.visto_em);
  if (lv && t.situacao === 'quero') C.anda = pageField(t);
  if (t.tipo === 'serie' && t.temporadas.length) {
    const tempSel = S.tempEsc[t.id] != null ? S.tempEsc[t.id] : at.temp;
    const temp = t.temporadas.find(s => s.n === tempSel);
    const f = stillMissing(t, src);
    const rows = [];
    if (at.temp) rows.push(f ? `Faltam ${plural(f, 'episódio', 'episódios')} que já saíram.` : 'Em dia com o que já saiu.');
    if (paceTxt(t)) rows.push(paceTxt(t));
    if (t.proximo) rows.push(`Próximo: ${ep(t.proximo.temp, t.proximo.ep)}, ${day(t.proximo.data)}.`);
    C.anda = html`<div class="form-field">${lbl('play', 'Parou em')}<div class="ep-box">${each.length ? html`<div class="choices c1">${each.map(p => { const x = hasStopped(t, p); return pickPerson('cada-p', { id: p, nome: nameOf(p) }, p === src, null, ` · ${x.temp ? ep(x.temp, x.ep) : 'nenhum episódio'}`); })}</div>` : ''}<div class="ep-sel">
        <select class="inp select" id="f-temp" data-ic="tv" aria-label="Temporada"><option value="0" .selected=${live(!tempSel)}>Nenhum ainda</option>${t.temporadas.map(s => html`<option value="${s.n}" .selected=${live(s.n === tempSel)}>Temporada ${s.n}</option>`)}</select>
        <select class="inp select" id="f-ep" data-ic="list" aria-label="Episódio" ?disabled=${!temp}>${temp ? chunks([tempSel !== at.temp ? html`<option value="" selected>Episódio…</option>` : '', Array.from({ length: temp.episodios }, (_, i) => html`<option value="${i + 1}" .selected=${live(!!(tempSel === at.temp && at.ep === i + 1))}>Episódio ${i + 1}</option>`)]) : html`<option>Episódio</option>`}</select></div>
        ${rows.length ? html`<p class="ep-info">${rows.join(' ')}</p>` : ''}
        ${can ? html`<div class="actions"><button class="btn pri" data-a="proximo" data-id="${t.id}" data-t="${can[0]}" data-e="${can[1]}" data-p="${src || ''}" ${attrs(waits(t.id))}>${ic('check', 'ic-s')}${src && src !== e.eu ? `${asText(nameOf(src).split(' ')[0])} viu o` : 'Vi o'} ${ep(can[0], can[1])}</button></div>` : ''}
        ${e.ajustes.quem && t.quem.length > 1 ? html`<div class="line-sw"><div><b>${ic('users', 'ic-s')}Cada um no seu</b><span>Cada pessoa marca onde parou.</span></div>
          <button class="sw${t.cada ? ' on' : ''}" data-a="cada-um" role="switch" aria-checked="${!!t.cada}" aria-label="Cada um no seu"></button></div>` : ''}</div></div>`;
  }
  if ((t.tipo === 'filme' || jg) && t.colecao) {
    C.col = html`<div class="form-field" data-resumo="${t.colecao.nome}">${lbl('layers', 'Coleção')}<div class="actions"><button class="btn out" data-a="abrir-colecao" data-id="${t.colecao.id}" data-j=${jg ? '1' : nothing}>${ic('layers', 'ic-s')}${t.colecao.nome}</button></div></div>`;
  }
  C.fim = finishField(t);
  C.cat = categoryField(t);
  if (e.ajustes.quem && e.pessoas.length) {
    const allItems = e.pessoas.every(p => t.quem.includes(p.id));
    C.quem = html`<div class="form-field">${lbl('users', 'Quem')}<div class="choices">${e.pessoas.length > 1 ? html`<button class="choice${allItems ? ' on' : ''}" data-a="quem-todos">${ic(allItems ? 'check' : 'users', 'ic-s')}Todos</button>` : ''}${e.pessoas.map(p => pickPerson('quem', p, t.quem.includes(p.id)))}</div></div>`;
  }
  const fromSource = !!ref(t), credit = h => fromSource ? html`
        <p class="credit">${h}</p>` : '';  // O escrito à mão não tem fonte
  if (lv) {
    const fl = bookSource(t), authors = (t.autores || []).join(', ');
    C.onde = html`<div class="form-field" data-resumo="${authors || 'sem o autor'}">${lbl('user', (t.autores || []).length > 1 ? 'Autores' : 'Autor')}${authors ? html`<p class="synopsis">${authors}</p>` : html`<p class="empty-text">${fromSource ? 'A fonte não diz o autor.' : 'Sem o autor.'}</p>`}${credit(html`${t.editora ? `${asText(t.editora)} · ` : ''}${t.isbn ? `ISBN ${asText(t.isbn)} · ` : ''}Dados ${fl[0]} ${t.link ? site(t.link, fl[1]) : fl[1]}${t.ol_em ? `, de ${asText(day(t.ol_em.slice(0, 10)))}` : ''}.`)}</div>`;
  } else if (jg) {
    C.onde = html`<div class="form-field" data-resumo="${t.plataforma || (t.plataformas || []).join(', ') || 'sem as plataformas'}">${lbl('gamepad', 'Onde jogar')}${whereChoices(t) || ((t.plataformas || []).length ? html`<dl class="where-to"><div><dt>Plataformas</dt><dd>${t.plataformas.join(', ')}</dd></div></dl>` : html`<p class="empty-text">O IGDB não diz as plataformas.</p>`)}${credit(html`Dados do ${t.link ? site(t.link, 'IGDB') : 'IGDB'}${t.igdb_em ? `, de ${asText(day(t.igdb_em.slice(0, 10)))}` : ''}.`)}</div>`;
  } else if (fromSource) {
    const o = t.onde || {}, parts = [['assinatura', 'Assinatura'], ['gratis', 'Grátis'], ['alugar', 'Alugar'], ['comprar', 'Comprar']].filter(([k]) => (o[k] || []).length);
    C.onde = html`<div class="form-field" data-resumo="${t.plataforma || [...new Set(parts.flatMap(([k]) => o[k]))].join(', ') || 'nada no Brasil'}">${lbl('tv', 'Onde assistir')}${parts.length ? html`<dl class="where-to">${parts.map(([k, n]) => html`<div><dt>${n}</dt><dd>${o[k].join(', ')}</dd></div>`)}</dl>` : html`<p class="empty-text">Nada no Brasil, pelo que a JustWatch sabe.</p>`}${whereChoices(t)}${credit(html`Dados da ${o.link ? site(o.link, 'JustWatch') : 'JustWatch'}${t.tmdb_em ? `, de ${asText(day(t.tmdb_em.slice(0, 10)))}` : ''}.`)}</div>`;
  }
  if (jg) C.tempo = timeField(t);
  C.rate = ratingsField(t);
  C.nov = newsField(t);  // No jogo, com as Novidades dos jogos ligadas
  C.preco = priceField(t);  // O Menor preço, num jogo em Quero jogar
  if (t.sinopse && !side) C.sin = html`<div class="form-field" data-resumo="${t.sinopse.slice(0, 60)}">${lbl('texto', 'Sinopse')}<p class="synopsis">${t.sinopse}</p></div>`;
  C.notas = notesField(t);
  // No computador, a sinopse ao lado da capa e os campos em pares, lado a lado; no celular, um embaixo do outro, como sempre
  const pairs = side ? [...(C.visto ? [['sit', 'visto'], ['anda']] : [['sit', 'anda']]), ['fim'], ['cat'], ['quem'], ['tempo'], ['col', 'onde'], ['rate'], ['preco', 'nov'], ['notas']] : [['sit'], ['visto'], ['anda'], ['fim'], ['tempo'], ['col'], ['cat'], ['quem'], ['onde'], ['rate'], ['nov'], ['preco'], ['sin'], ['notas']];
  const body = chunks(pairs.map(p => p.map(k => C[k]).filter(Boolean)).map(p => p.length > 1 ? html`<div class="fields-pair">${p}</div>` : p));
  const foot = S.conf === 'apagar:' + t.id ? html`<p class="confirm">${stashes() ? `Apagar «${asText(t.nome)}» da lista?` : `Terminou «${asText(t.nome)}»? Sai da lista.`}</p><button class="btn out" data-a="conf-nao">${ic('x', 'ic-s')}Cancelar</button><button class="btn risk" data-a="apagar" data-id="${t.id}">${ic('trash', 'ic-s')}Apagar</button>`
    : chunks([deleteFooter('apagar:' + t.id), ref(t) ? html`<button class="btn out" data-a="atualizar" data-id="${t.id}">${ic('refresh', 'ic-s')}Atualizar</button>` : html`<button class="btn out" data-a="mao-editar" data-id="${t.id}">${ic('pencil', 'ic-s')}Editar</button>`]);
  return { titulo: t.nome, icone: KIND[t.tipo][1], corpo: chunks([h, body]), pe: foot };
}
export function collectionSheet(f) {
  const jg = !!f.jogo, name = jg ? 'Coleção de jogos' : 'Coleção de filmes';
  const c = S.col && S.col.id === f.id && S.col.jogo === jg ? S.col : null;
  if (!c) {
    S.col = { id: f.id, jogo: jg, dados: null, erro: '' };
    api.get(`colecao?id=${f.id}${jg ? '&tipo=jogo' : ''}`).then(r => { if (S.col && S.col.id === f.id) { S.col.dados = r.colecao; render(); } })
      .catch(err => { if (S.col && S.col.id === f.id) { S.col.erro = err.message; render(); } });
    return { titulo: name, icone: 'layers', corpo: html`<p class="empty-text">Abrindo…</p>` };
  }
  if (c.erro) return { titulo: name, icone: 'layers', corpo: again(c.erro, 'col-de-novo') };
  if (!c.dados) return { titulo: name, icone: 'layers', corpo: html`<p class="empty-text">Abrindo…</p>` };
  const d = c.dados, hasLeft = d.itens.filter(x => x.saiu), cats = S.e.categorias[jg ? 'jogo' : 'filme'] || [];
  // A categoria de todos vale no Quero ver todos e no Já vi todos; a de cada um, na etiqueta embaixo da capa
  const cc = S.colCat || KEEP;
  const catField = cats.length ? html`<div class="form-field">${lbl('tag', jg ? 'Categoria de todos os jogos' : 'Categoria de todos os filmes')}<div class="choices">
      <button class="choice${cc === KEEP ? ' on' : ''}" data-a="col-cat" data-v="${KEEP}">${ic(cc === KEEP ? 'check' : 'igual', 'ic-s')}Manter</button>${cats.map(x => pickCat('col-cat', x, cc === x.id))}</div></div>` : '';
  // A chave das Continuações desta saga, com um título visto dela
  const follows = !(S.e.ajustes.sagas_fora || []).some(x => x.tipo === (jg ? 'jogo' : 'filme') && x.id === f.id);
  const isTracking = !sagasOn() || !d.itens.some(x => x.situacao === 'visto') ? '' : html`<div class="line-sw"><div><b>${ic('layers', 'ic-s')}Continuações</b><span>${jg ? 'O jogo novo desta série' : 'O filme novo desta coleção'} aparece no Agora.</span></div>
      <button class="sw${follows ? ' on' : ''}" data-a="${follows ? 'saga-parar' : 'saga-voltar'}" data-t="${jg ? 'jogo' : 'filme'}" data-id="${f.id}" role="switch" aria-checked="${follows}" aria-label="Continuações"></button></div>`;
  // Sem guardar o que foi concluído, só o Quero ver todos (cheio: o botão principal da janela)
  const foot = html`<button class="btn ${stashes() ? 'out' : 'pri'}" data-a="col-todos" data-v="quero" ?disabled=${d.itens.every(x => x.ja)}>${ic('bookmark', 'ic-s')}${jg ? 'Quero jogar todos' : 'Quero ver todos'}</button>
      ${!stashes() ? '' : html`<button class="btn pri" data-a="col-todos" data-v="visto" ?disabled=${hasLeft.every(x => x.situacao === 'visto')}>${ic('visto', 'ic-s')}${jg ? 'Já joguei todos' : 'Já vi todos'}</button>`}`;
  return { titulo: d.nome, icone: 'layers', alta: true, pe: foot, corpo: html`${d.sinopse ? html`<p class="synopsis">${d.sinopse}</p>` : ''}
      <div class="form-field col-items" data-resumo="">${lbl(jg ? 'gamepad' : 'film', jg ? plural(d.itens.length, 'jogo', 'jogos') : plural(d.itens.length, 'filme', 'filmes'))}${grid(d.itens, 'col')}</div>${catField}${isTracking}` };
}
