/* As bibliotecas e as categorias. */
import { stashes } from "../components/fields.js";
import { FOLD_CARDS, capaAbre, capaSo, card, lbl, top } from "../components/header.js";
import { ic } from "../components/icons.js";
import { searchField } from "../components/search.js";
import { brDate } from "../components/title-row.js";
import { newRev } from "../core/changes.js";
import { render } from "../core/render.js";
import { NAMES, S, STATUS, KIND, api, statusN } from "../core/state.js";
import { colorStyle, pickCat } from "../core/theme.js";
import { day, todayISO, enabled, pickPerson, plural, leavesIn } from "../helpers/format.js";
import { attrs, html, doMerge, chunks, valorVivo } from "../shared/lit.js";
import { PALETTE } from "../shared/palette.js";
import { NAME, TEXT } from "../shared/text-sizes.js";
import { toast } from "../shared/toast.js";
import { again, seeMore } from "./home.js";
import { LIBRARY_STATUS, STORE_NAME, untilTxt, loadLibrary, loadPre, cutoffTxt, prefilledCredit, money, hoursTxt, storesL, preOn, shortPrice, priceOf, priceHtml } from "./prices.js";
import { SKEL } from "./research.js";
import { uniqueOnes } from "./search.js";
import { HOLE, TAG } from "./settings-options.js";
import { watchedField } from "./title-sheet.js";

const subBib = j => [j.lojas.map(k => STORE_NAME[k]).join(', '), hoursTxt(j.min), j.ult ? 'jogou ' + day(j.ult) : '', j.conq ? `${j.conq[0]} de ${j.conq[1]} conquistas` : ''].filter(Boolean).join(' · ');
const subWish = j => { const p = priceOf(j.k); return p ? shortPrice(p) : j.preco ? money(j.preco.valor, j.preco.moeda) + ' na Steam' + cutoffTxt(j.preco) : j.gratis ? 'Grátis' : 'Sem preço'; };
export function libraryScreen() {
  loadLibrary();
  if (preOn()) loadPre();
  const h = top('Biblioteca de jogos', 'Mais'), B = S.bib, stores = storesL().filter(x => x.ligada);
  const status = chunks(stores.map(x => (x.atualizando ? html`<p class="status manual" role="status">Lendo a ${x.nome}…</p>` : x.erro ? html`<p class="status error" role="status">${x.nome}: ${x.erro}</p>` : '')));
  if (!stores.some(x => x.conectada || x.jogos)) {
    return chunks([h, status, card('bib-vazia', 'library', 'Biblioteca de jogos', html`<p class="lead">Os jogos das lojas conectadas aparecem aqui. Você escolhe o que vai para Quero jogar ou Jogando.</p>
        <div class="actions"><button class="btn pri" data-a="ir-config" data-v="integracoes">${ic('key', 'ic-s')}Conectar uma loja</button></div>`)]);
  }
  if (!B) return chunks([h, status, card('bib-jogos', 'library', 'Na biblioteca', S.bibErro ? again(S.bibErro, 'bib-de-novo') : SKEL)]);
  const with_ = [...new Set(B.jogos.flatMap(j => j.lojas))], filterSel = with_.includes(S.bibLoja) ? S.bibLoja : '';
  const chips = with_.length > 1 ? html`<div class="choices library-stores" role="group" aria-label="Loja">${[['', 'Todas'], ...with_.map(k => [k, STORE_NAME[k]])].map(([k, n]) => html`<button class="choice${filterSel === k ? ' on' : ''}" data-a="bib-loja" data-v="${k}" aria-pressed="${filterSel === k}">${ic(k ? 'gamepad' : 'library', 'ic-s')}${n}</button>`)}</div>` : '';
  const js = B.jogos.filter(j => !filterSel || j.lojas.includes(filterSel));
  const row = (j, sub) => html`<li class="line-heading"><button class="heading" data-a="bib-abrir" data-v="${j.k}"><span class="t-txt"><span class="t-l1"><b>${j.nome}</b>${j.sit ? html`<span class="library-status">${LIBRARY_STATUS[j.sit]}</span>` : ''}</span><small>${sub(j)}</small></span></button></li>`;
  return chunks([h, status, searchField('bib', 'Procurar na biblioteca', FOLD_CARDS), chips, card('bib-jogos', 'library', html`Na biblioteca <span class="cont">${js.length}</span>`, js.length ? html`<ul class="headings library-list">${js.map(j => row(j, subBib))}</ul>` : html`<p class="empty-text">Nenhum jogo nas lojas conectadas.</p>`, 'Na biblioteca'), B.desejos.length ? card('bib-desejos', 'star', html`Lista de desejos da Steam <span class="cont">${B.desejos.length}</span>`, html`<ul class="headings library-list">${B.desejos.map(j => row(j, subWish))}</ul>`, 'Lista de desejos da Steam') : '']);
}
// um jogo da Biblioteca: as lojas (as horas, quando jogou, as conquistas), o preço e Pôr na lista (ou o que já está nela)
export function librarySheet(f) {
  const B = S.bib, j = B && [...B.jogos, ...B.desejos].find(x => x.k === f.id);
  if (!j) return null;
  let h = '';
  if (j.por) {
    h = doMerge(h, html`<div class="form-field" data-resumo="${j.lojas.map(k => STORE_NAME[k]).join(', ')}">${lbl('library', 'Nas lojas')}<dl class="where-to">${j.lojas.map(k => { const p = j.por[k]; return html`<div><dt>${STORE_NAME[k]}</dt><dd>${[hoursTxt(p.min), p.ult ? 'jogou ' + day(p.ult) : '', p.conq ? `${p.conq[0]} de ${p.conq[1]} conquistas` : ''].filter(Boolean).join(' · ') || 'Sem as horas'}</dd></div>`; })}</dl></div>`);
  } else {
    const p = priceOf(j.k);
    h = doMerge(h, html`<div class="form-field" data-resumo="${p ? shortPrice(p) : subWish(j)}">${lbl('percent', 'Preço')}${p ? html`${priceHtml(p)}<p class="credit">${prefilledCredit()}.</p>` : html`<p class="synopsis">${subWish(j)}</p>`}</div>`);
  }
  if (j.tid) {
    h = doMerge(h, html`<div class="form-field" data-resumo="${LIBRARY_STATUS[j.sit]}">${lbl('layers', 'Na lista')}<p class="synopsis">${LIBRARY_STATUS[j.sit]}</p><div class="actions"><button class="btn out" data-a="abrir" data-id="${j.tid}">${ic('external-link', 'ic-s')}Abrir na lista</button></div></div>`);
  } else {
    const statusList = [['quero', 'Quero jogar', 'bookmark'], ['jogando', 'Jogando', 'play'], ['visto', 'Jogado', 'visto']].filter(([k]) => k !== 'visto' || stashes());
    h = doMerge(h, html`<div class="form-field" data-resumo="">${lbl('plus', 'Pôr na lista')}<div class="choices">${statusList.map(([k, n, i]) => html`<button class="choice" data-a="bib-mover" data-k="${j.k}" data-v="${k}" ?disabled=${S.bibMovendo}>${ic(i, 'ic-s')}${n}</button>`)}</div></div>`);
  }
  return { titulo: j.nome, icone: 'gamepad', corpo: h };
}
/* A parte nova de uma saga que a casa já viu. O toque abre a coleção, onde se para de acompanhar; o Quero ver põe na lista, e a linha sai daqui */
export const sagasOn = () => !!(S.e && S.e.ajustes.sagas && stashes() && enabled().some(k => k === 'filme' || k === 'jogo'));
const refSaga = x => ({ 'data-t': x.tipo, 'data-id': x.id });
const srcSaga = x => !x.capa ? '' : x.tipo === 'jogo' ? `api/img/t_cover_big/${x.capa}.jpg` : `api/img/w185${x.capa}`;
const sagaCover = x => capaAbre(srcSaga(x)) ? html`<img class="front-cover" src="${srcSaga(x)}" data-ic="${KIND[x.tipo][1]}" alt="" width="46" height="69" loading="lazy" decoding="async">` : capaSo({ tipo: x.tipo });
export function sagasNow() {
  const xs = S.e.sagas || [], v = S.abertos.has('sagas') ? xs : xs.slice(0, 6);
  return !xs.length ? '' : card('sagas', 'layers', html`Continuações <span class="cont">${xs.length}</span>`, html`<ul class="headings">${v.map(x => html`<li class="line-heading"><button class="heading" data-a="saga-abrir" ${attrs(refSaga(x))}>${sagaCover(x)}<span class="t-txt"><span class="t-l1"><b>${x.nome}</b></span><small class="dest">${whenSaga(x)}</small><small>${x.saga}</small></span></button><button class="plus-one" data-a="saga-quero" ${attrs(refSaga(x))} aria-label="${x.tipo === 'jogo' ? 'Quero jogar' : 'Quero ver'}: ${x.nome}">${ic('bookmark', 'ic-s')}Quero</button></li>`)}</ul>${seeMore('sagas', xs.length - v.length)}`, 'Continuações');
}
const whenSaga = x => (x.data < todayISO() ? 'saiu em ' + brDate(x.data) : 'sai ' + leavesIn(x.data));
// no Agora: o Grátis na Epic (o link abre a página da loja) e o Em promoção (os que a casa quer, perto do menor de todos)
export function freeNow() {
  loadPre();
  const g = S.pre ? S.pre.gratis.itens : [];
  return !g.length ? '' : card('gratis-epic', 'gift', html`Grátis na Epic <span class="cont">${g.length}</span>`, html`<ul class="headings">${g.map(x => html`<li class="line-heading"><a class="heading" href="${x.link}" target="_blank" rel="noopener noreferrer"><span class="t-txt"><span class="t-l1"><b>${x.nome}</b></span><small class="dest">${untilTxt(x.ate)}</small></span>${ic('external-link', 'ic-s')}</a></li>`)}</ul>`, 'Grátis na Epic');
}
// Uma lista por tipo ligado, como no MemorIA: cada categoria com o ícone na cor dela; o toque abre o nome e a cor
const SAMPLE_CAT = { filme: 'Ex.: Para ver em família', serie: 'Ex.: Para ver a dois', jogo: 'Ex.: Para jogar junto', livro: 'Ex.: Para ler nas férias' };
// O Procurar no alto, com o Abrir tudo e o Fechar tudo dos cartões de cada tipo à direita do campo: no pé de uma janela, o Apagar é só a lixeira
// (vermelha, o nome no aria-label), um botão pequeno; o Salvar (ou o Atualizar) fica com o resto da largura
export const deleteFooter = v => html`<button class="btn risk only-ic" data-a="conf" data-v="${v}" aria-label="Apagar" title="Apagar">${ic('trash', 'ic-s')}</button>`;
export function categoriesScreen() {
  let h = doMerge(top('Categorias', 'Mais'), searchField('cat', 'Procurar nas categorias', FOLD_CARDS));
  // A Nova categoria só com a lista vazia
  if (uniqueOnes()) {  // uma lista só, de todos os tipos
    const k = enabled()[0], cs = S.e.categorias[k] || [];
    const rows = chunks(cs.map(c => {
      const n = S.e.titulos.filter(t => t.categoria === c.id).length;
      return html`<button class="line cat-line" data-a="cat-abrir" data-k="${k}" data-id="${c.id}"><span class="rot-ic cat-tile" style="${colorStyle(c.cor)}">${ic('tag')}</span>
          <span class="line-t"><b>${c.nome}</b><small>${n ? plural(n, 'título', 'títulos') : 'Nenhum título'}</small></span>${ic('chev', 'ic-s chev')}</button>`;
    }));
    return doMerge(h, card('cat-todas', 'tag', html`Todos os tipos <span class="cont">${cs.length}</span>`, html`<div class="cats-list">${rows}
</div>
        ${cs.length ? '' : html`<div class="new-end"><button class="btn new-button" data-a="cat-abrir" data-k="${k}">${ic('plus', 'ic-s')}Nova categoria</button></div>`}`, 'Categorias de todos os tipos'));
  }
  for (const [k, name, iconName] of [['filme', 'Filmes', 'film'], ['serie', 'Séries', 'tv'], ['jogo', 'Jogos', 'gamepad'], ['livro', 'Livros', 'book-open']].filter(([k]) => enabled().includes(k))) {
    const cs = S.e.categorias[k] || [];
    const rows = chunks(cs.map(c => {
      const n = S.e.titulos.filter(t => t.tipo === k && t.categoria === c.id).length;
      return html`<button class="line cat-line" data-a="cat-abrir" data-k="${k}" data-id="${c.id}"><span class="rot-ic cat-tile" style="${colorStyle(c.cor)}">${ic('tag')}</span>
          <span class="line-t"><b>${c.nome}</b><small>${n ? plural(n, 'título', 'títulos') : 'Nenhum título'}</small></span>${ic('chev', 'ic-s chev')}</button>`;
    }));
    h = doMerge(h, card('cat-' + k, iconName, html`${name} <span class="cont">${cs.length}</span>`, html`<div class="cats-list">${rows}
</div>
        ${cs.length ? '' : html`<div class="new-end"><button class="btn new-button" data-a="cat-abrir" data-k="${k}">${ic('plus', 'ic-s')}Nova categoria</button></div>`}`, 'Categorias de ' + name));
  }
  return h;
}
export const KIND_ICON = { serie: 'tv', filme: 'film', jogo: 'gamepad', livro: 'book-open' };
/* O título escrito pela casa, sem TMDB, IGDB nem fonte de livros: só o Nome é obrigatório. O Editar da ficha dele abre esta janela de novo. S.mao
   guarda o que está escrito (o input do teclado põe pelo data-mao) */
export function handSheet(f) {
  const m = S.mao, l = enabled();
  const one = (k, i, n, ph = '', extra = null) => html`<div class="form-field">${lbl(i, n, 'mao-' + k)}<textarea class="inp one-line" rows="1" id="mao-${k}" data-mao="${k}" maxlength="${NAME}" placeholder="${ph}" ${attrs(extra)} .value=${valorVivo(m[k])}></textarea></div>`;
  const num = (k, i, n, max) => html`<div class="form-field">${lbl(i, n, 'mao-' + k)}<input class="inp" id="mao-${k}" data-mao="${k}" type="text" inputmode="numeric" pattern="[0-9]*" maxlength="${max}" autocomplete="off" .value=${valorVivo(m[k])}></div>`;
  const kind = !f.id && l.length > 1 ? html`<div class="form-field">${lbl('layers', 'Tipo')}<div class="choices">${l.map(k => html`<button class="choice${m.tipo === k ? ' on' : ''}" data-a="mao-tipo" data-v="${k}">${ic(KIND[k][1], 'ic-s')}${KIND[k][0]}</button>`)}</div></div>` : '';
  const dele = { filme: () => num('duracao', 'clock', 'Duração em minutos', 4), serie: () => chunks([num('temporadas', 'tv', 'Temporadas', 2), num('episodios', 'list', 'Episódios em cada temporada', 3)]),
    jogo: () => one('plataformas', 'gamepad', 'Plataformas', 'Ex.: PC, PlayStation 5'), livro: () => chunks([one('autores', 'user', 'Autor'), num('paginas', 'book-open', 'Páginas', 5)]) }[m.tipo]();
  const body = html`${one('nome', 'pencil', 'Nome', '', { 'aria-required': 'true', enterkeyhint: 'done' })}${kind}${num('ano', 'calendar', 'Ano', 4)}${dele}${one('generos', 'tag', 'Gêneros', 'Ex.: Aventura, Comédia')}<div class="form-field">${lbl('texto', 'Sinopse', 'mao-sinopse')}<textarea class="inp" rows="3" id="mao-sinopse" data-mao="sinopse" maxlength="${TEXT}" .value=${valorVivo(m.sinopse)}></textarea></div>`;
  // A foto da capa, que não é obrigatória
  const photo = m.foto ? 'data:image/jpeg;base64,' + m.foto : m.sem_foto ? '' : m.capa;
  const handCover = html`<div class="form-field" data-resumo="${photo ? 'com a foto' : 'sem a foto'}">${lbl('image', 'Foto da capa')}${photo ? html`<div class="manual-cover"><img class="front-cover g" src="${photo}" alt="A foto da capa" width="108" height="162"></div>` : ''}<div class="actions${photo ? ' two-cols' : ''}">${photo ? html`<button class="btn risk" data-a="mao-sem-foto">${ic('trash', 'ic-s')}Tirar a foto</button>` : ''}<button class="btn out" data-a="mao-foto">${ic('image', 'ic-s')}${photo ? 'Trocar a foto' : 'Escolher a foto'}</button></div></div>`;
  return { titulo: f.id ? 'Editar' : 'Escrever à mão', icone: 'pencil', corpo: chunks([body, handCover]), pe: html`<button class="btn pri" data-a="mao-salvar">${ic(f.id ? 'check' : 'plus', 'ic-s')}${f.id ? 'Salvar' : 'Adicionar'}</button>` };
}
export function categorySheet(f) {
  const c = f.id ? (S.e.categorias[f.k] || []).find(x => x.id === f.id) : null, F = S.catf;
  const n = c ? S.e.titulos.filter(t => t.categoria === c.id).length : 0;
  // Pelo + da tela Categorias, com mais de um tipo (sem as categorias únicas), o tipo da categoria nova
  const kind = f.escolher ? html`<div class="form-field">${lbl('layers', 'Tipo')}<div class="choices">${enabled()
    .map(k => html`<button class="choice${F.k === k ? ' on' : ''}" data-a="cat-tipo" data-v="${k}">${ic(F.k === k ? 'check' : KIND_ICON[k], 'ic-s')}${NAMES[k]}</button>`)}</div></div>` : '';
  // O Nome é o primeiro campo e não fecha (o FIELD_NAME, no renderDialogWindow)
  const body = html`<div class="form-field">${lbl('pencil', 'Nome', 'cat-nome')}<textarea class="inp one-line" rows="1" id="cat-nome" maxlength="${NAME}" aria-required="true" placeholder="${uniqueOnes() ? 'Ex.: Favoritos' : SAMPLE_CAT[F.k || f.k]}" enterkeyhint="done" .value=${valorVivo(F.nome)}></textarea></div>${kind}
      <div class="form-field">${lbl('palette', 'Cor')}<div class="colors" role="radiogroup" aria-label="Cor da categoria">${PALETTE.map(x => html`<button class="tsw${x.id === F.cor ? ' on' : ''}" role="radio" aria-checked="${x.id === F.cor}" style="--a:${x.fill}" data-a="cat-cor" data-v="${x.id}">
        <svg viewBox="-5 -5 40 30" aria-hidden="true"><path class="sw-ring" d="${TAG}"/><path class="sw-gap" d="${TAG}"/><path class="sw-fill" d="${TAG + HOLE}"/><path class="sw-check" d="m14.6 10.3 3.2 3.2 6.5-6.9"/></svg><span>${x.nome}</span></button>`)}</div></div>`;
  const foot = c && S.conf === 'cat:' + c.id ? html`<p class="confirm">Apagar «${c.nome}»?${n ? ` ${n === 1 ? 'O título dela fica' : `Os ${n} títulos dela ficam`} sem categoria.` : ''}</p><button class="btn out" data-a="conf-nao">${ic('x', 'ic-s')}Cancelar</button><button class="btn risk" data-a="cat-apagar" data-id="${c.id}">${ic('trash', 'ic-s')}Apagar</button>`
    : c ? html`${deleteFooter('cat:' + c.id)}<button class="btn pri" data-a="cat-salvar">${ic('check', 'ic-s')}Salvar</button>`
      : html`<button class="btn out other" data-a="cat-outro">${ic('plus', 'ic-s')}Adicionar e abrir outro</button><button class="btn pri" data-a="cat-salvar">${ic('plus', 'ic-s')}Adicionar</button>`;
  return { titulo: c ? 'Categoria' : 'Nova categoria', icone: 'tag', corpo: body, pe: foot };
}
// Alterar N títulos (o Selecionar): cada campo começa em Manter, como no InventarIA e no ResolvIA
export const KEEP = '__manter__';
export function batchSheet() {
  const ts = S.e.titulos.filter(t => S.sel && S.sel.has(t.id)), L = S.lote, e = S.e;
  if (!ts.length || !L) return null;
  const cats = e.categorias[ts[0].tipo] || [];
  const esc = (a, v, name, iconName, on) => html`<button class="choice${on ? ' on' : ''}" data-a="${a}" data-v="${v}">${on ? ic('check', 'ic-s') : iconName}${name}</button>`;
  // A Situação de todos; no Visto, a data (a de hoje, enquanto ninguém escolhe outra)
  const kind = ts[0].tipo;
  let h = !stashes() ? '' : html`<div class="form-field">${lbl('bookmark', 'Situação')}<div class="choices">${esc('lote-sit', KEEP, 'Manter', ic('igual', 'ic-s'), L.sit === KEEP)}${['quero', 'visto'].map(k => esc('lote-sit', k, statusN(kind, k), ic(STATUS[k][1], 'ic-s'), L.sit === k))}</div></div>${L.sit === 'visto' ? watchedField(kind, L.data || todayISO()) : ''}`;
  h = doMerge(h, html`<div class="form-field">${lbl('tag', 'Categoria')}<div class="choices">${esc('lote-cat', KEEP, 'Manter', ic('igual', 'ic-s'), L.cat === KEEP)}
      ${cats.map(c => pickCat('lote-cat', c, L.cat === c.id))}${esc('lote-cat', '', 'Sem categoria', ic('x', 'ic-s'), L.cat === '')}</div></div>`);
  if (e.ajustes.quem && e.pessoas.length) {
    const q = L.quem, allItems = q && e.pessoas.every(p => q.includes(p.id));
    h = doMerge(h, html`<div class="form-field">${lbl('users', 'Quem')}<div class="choices">${esc('lote-quem', KEEP, 'Manter', ic('igual', 'ic-s'), !q)}${esc('lote-quem', '__ninguem__', 'Ninguém', ic('x', 'ic-s'), !!q && !q.length)}
        ${e.pessoas.length > 1 ? esc('lote-quem', '__todos__', 'Todos', ic('users', 'ic-s'), allItems) : ''}${e.pessoas.map(p => pickPerson('lote-quem', p, !!q && q.includes(p.id)))}</div></div>`);
  }
  const change = L.cat !== KEEP || L.quem || L.sit !== KEEP;
  const foot = html`<button class="btn pri" data-a="lote-aplicar" ?disabled=${!change}>${ic('check', 'ic-s')}Aplicar</button>`;
  return { titulo: 'Alterar ' + plural(ts.length, 'título', 'títulos'), icone: 'pencil', corpo: h, pe: foot };
}
export async function categories(body) {
  try { const r = await api.post('categorias', body); S.e.categorias = r.categorias; newRev(r.rev); S.conf = ''; render(); return true; } catch (err) { toast(err.message); return false; }
}
