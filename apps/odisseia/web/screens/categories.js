/* As bibliotecas e as categorias. */
import { guarda } from "../components/fields.js";
import { DOBRAR_CARTOES, capaSo, card, lbl, topo } from "../components/header.js";
import { esc, ic } from "../components/icons.js";
import { campoBusca } from "../components/search.js";
import { dataBR } from "../components/title-row.js";
import { novaRev } from "../core/changes.js";
import { render } from "../core/render.js";
import { NOMES, S, SIT, TIPO, api, sitN } from "../core/state.js";
import { estiloCor, pickCat } from "../core/theme.js";
import { dia, hojeISO, ligados, pickPessoa, plural, saiEm } from "../helpers/format.js";
import { PALETA } from "../shared/palette.js";
import { toast } from "../shared/toast.js";
import { deNovo, verMais } from "./home.js";
import { BIB_SIT, NOME_LOJA, ateTxt, carregarBib, carregarPre, corteTxt, creditoPre, dinheiro, horasTxt, lojasL, preOn, precoCurto, precoDe, precoHtml } from "./prices.js";
import { SKEL } from "./research.js";
import { unicas } from "./search.js";
import { FURO, TAG } from "./settings-options.js";
import { campoVisto } from "./title-sheet.js";

const subBib = j => [j.lojas.map(k => NOME_LOJA[k]).join(', '), horasTxt(j.min), j.ult ? 'jogou ' + dia(j.ult) : '', j.conq ? `${j.conq[0]} de ${j.conq[1]} conquistas` : ''].filter(Boolean).join(' · ');
const subDesejo = j => { const p = precoDe(j.k); return p ? precoCurto(p) : j.preco ? dinheiro(j.preco.valor, j.preco.moeda) + ' na Steam' + corteTxt(j.preco) : j.gratis ? 'Grátis' : 'Sem preço'; };
export function telaBiblioteca() {
  carregarBib();
  if (preOn()) carregarPre();
  const h = topo('Biblioteca de jogos', 'Mais'), B = S.bib, lojas = lojasL().filter(x => x.ligada);
  const status = lojas.map(x => (x.atualizando ? `<p class="status manual" role="status">Lendo a ${esc(x.nome)}…</p>` : x.erro ? `<p class="status erro" role="status">${esc(x.nome)}: ${esc(x.erro)}</p>` : '')).join('');
  if (!lojas.some(x => x.conectada || x.jogos)) {
    return h + status + card('bib-vazia', 'library', 'Biblioteca de jogos', `<p class="lead">Os jogos das lojas conectadas aparecem aqui. Você escolhe o que vai para Quero jogar ou Jogando.</p>
        <div class="acoes"><button class="btn pri" data-a="ir-config" data-v="integracoes">${ic('key', 'ic-s')}Conectar uma loja</button></div>`);
  }
  if (!B) return h + status + card('bib-jogos', 'library', 'Na biblioteca', S.bibErro ? deNovo(S.bibErro, 'bib-de-novo') : SKEL);
  const com = [...new Set(B.jogos.flatMap(j => j.lojas))], filtro = com.includes(S.bibLoja) ? S.bibLoja : '';
  const chips = com.length > 1 ? `<div class="escolhas bib-lojas" role="group" aria-label="Loja">${[['', 'Todas'], ...com.map(k => [k, NOME_LOJA[k]])].map(([k, n]) => `<button class="escolha${filtro === k ? ' on' : ''}" data-a="bib-loja" data-v="${k}" aria-pressed="${filtro === k}">${ic(k ? 'gamepad' : 'library', 'ic-s')}${n}</button>`).join('')}</div>` : '';
  const js = B.jogos.filter(j => !filtro || j.lojas.includes(filtro));
  const linha = (j, sub) => `<li class="linha-tit"><button class="tit" data-a="bib-abrir" data-v="${esc(j.k)}"><span class="t-txt"><span class="t-l1"><b>${esc(j.nome)}</b>${j.sit ? `<span class="bib-sit">${BIB_SIT[j.sit]}</span>` : ''}</span><small>${esc(sub(j))}</small></span></button></li>`;
  return h + status + campoBusca('bib', 'Procurar na biblioteca', DOBRAR_CARTOES) + chips
    + card('bib-jogos', 'library', `Na biblioteca <span class="cont">${js.length}</span>`, js.length ? `<ul class="titulos bib-lista">${js.map(j => linha(j, subBib)).join('')}</ul>` : '<p class="vazio">Nenhum jogo nas lojas conectadas.</p>', 'Na biblioteca')
    + (B.desejos.length ? card('bib-desejos', 'star', `Lista de desejos da Steam <span class="cont">${B.desejos.length}</span>`, `<ul class="titulos bib-lista">${B.desejos.map(j => linha(j, subDesejo)).join('')}</ul>`, 'Lista de desejos da Steam') : '');
}
// um jogo da Biblioteca: as lojas (as horas, quando jogou, as conquistas), o preço e Pôr na lista (ou o que já está nela)
export function folhaBib(f) {
  const B = S.bib, j = B && [...B.jogos, ...B.desejos].find(x => x.k === f.id);
  if (!j) return null;
  let h = '';
  if (j.por) {
    h += `<div class="campo" data-resumo="${esc(j.lojas.map(k => NOME_LOJA[k]).join(', '))}">${lbl('library', 'Nas lojas')}<dl class="onde">${j.lojas.map(k => { const p = j.por[k]; return `<div><dt>${NOME_LOJA[k]}</dt><dd>${esc([horasTxt(p.min), p.ult ? 'jogou ' + dia(p.ult) : '', p.conq ? `${p.conq[0]} de ${p.conq[1]} conquistas` : ''].filter(Boolean).join(' · ') || 'Sem as horas')}</dd></div>`; }).join('')}</dl></div>`;
  } else {
    const p = precoDe(j.k);
    h += `<div class="campo" data-resumo="${esc(p ? precoCurto(p) : subDesejo(j))}">${lbl('percent', 'Preço')}${p ? precoHtml(p) + `<p class="credito">${creditoPre()}.</p>` : `<p class="sinopse">${esc(subDesejo(j))}</p>`}</div>`;
  }
  if (j.tid) {
    h += `<div class="campo" data-resumo="${BIB_SIT[j.sit]}">${lbl('layers', 'Na lista')}<p class="sinopse">${BIB_SIT[j.sit]}</p><div class="acoes"><button class="btn out" data-a="abrir" data-id="${j.tid}">${ic('external-link', 'ic-s')}Abrir na lista</button></div></div>`;
  } else {
    const sits = [['quero', 'Quero jogar', 'bookmark'], ['jogando', 'Jogando', 'play'], ['visto', 'Jogado', 'visto']].filter(([k]) => k !== 'visto' || guarda());
    h += `<div class="campo" data-resumo="">${lbl('plus', 'Pôr na lista')}<div class="escolhas">${sits.map(([k, n, i]) => `<button class="escolha" data-a="bib-mover" data-k="${esc(j.k)}" data-v="${k}"${S.bibMovendo ? ' disabled' : ''}>${ic(i, 'ic-s')}${n}</button>`).join('')}</div></div>`;
  }
  return { titulo: j.nome, icone: 'gamepad', corpo: h };
}
/* A parte nova de uma saga que a casa já viu. O toque abre a coleção, onde se para de acompanhar; o Quero ver põe na lista, e a linha sai daqui */
export const sagasOn = () => !!(S.e && S.e.ajustes.sagas && guarda() && ligados().some(k => k === 'filme' || k === 'jogo'));
const refSaga = x => `data-t="${x.tipo}" data-id="${x.id}"`;
const capaSaga = x => x.capa ? `<img class="capa" src="api/img/${x.tipo === 'jogo' ? `t_cover_big/${esc(x.capa)}.jpg` : 'w185' + esc(x.capa)}" data-ic="${TIPO[x.tipo][1]}" alt="" width="46" height="69" loading="lazy" decoding="async">` : capaSo({ tipo: x.tipo });
export function agoraSagas() {
  const xs = S.e.sagas || [], v = S.abertos.has('sagas') ? xs : xs.slice(0, 6);
  return !xs.length ? '' : card('sagas', 'layers', `Continuações <span class="cont">${xs.length}</span>`, `<ul class="titulos">${v.map(x => `<li class="linha-tit"><button class="tit" data-a="saga-abrir" ${refSaga(x)}>${capaSaga(x)}<span class="t-txt"><span class="t-l1"><b>${esc(x.nome)}</b></span><small class="dest">${esc(quandoSaga(x))}</small><small>${esc(x.saga)}</small></span></button><button class="mais1" data-a="saga-quero" ${refSaga(x)} aria-label="${x.tipo === 'jogo' ? 'Quero jogar' : 'Quero ver'}: ${esc(x.nome)}">${ic('bookmark', 'ic-s')}Quero</button></li>`).join('')}</ul>${verMais('sagas', xs.length - v.length)}`, 'Continuações');
}
const quandoSaga = x => (x.data < hojeISO() ? 'saiu em ' + dataBR(x.data) : 'sai ' + saiEm(x.data));
// no Agora: o Grátis na Epic (o link abre a página da loja) e o Em promoção (os que a casa quer, perto do menor de todos)
export function agoraGratis() {
  carregarPre();
  const g = S.pre ? S.pre.gratis.itens : [];
  return !g.length ? '' : card('gratis-epic', 'gift', `Grátis na Epic <span class="cont">${g.length}</span>`, `<ul class="titulos">${g.map(x => `<li class="linha-tit"><a class="tit" href="${esc(x.link)}" target="_blank" rel="noopener noreferrer"><span class="t-txt"><span class="t-l1"><b>${esc(x.nome)}</b></span><small class="dest">${esc(ateTxt(x.ate))}</small></span>${ic('external-link', 'ic-s')}</a></li>`).join('')}</ul>`, 'Grátis na Epic');
}
// Uma lista por tipo ligado, como no MemorIA: cada categoria com o ícone na cor dela; o toque abre o nome e a cor
const EXEMPLO_CAT = { filme: 'Ex.: Para ver em família', serie: 'Ex.: Para ver a dois', jogo: 'Ex.: Para jogar junto', livro: 'Ex.: Para ler nas férias' };
// O Procurar no alto, com o Abrir tudo e o Fechar tudo dos cartões de cada tipo à direita do campo: no pé de uma janela, o Apagar é só a lixeira
// (vermelha, o nome no aria-label), um botão pequeno; o Salvar (ou o Atualizar) fica com o resto da largura
export const apagarPe = v => `<button class="btn perigo so-ic" data-a="conf" data-v="${esc(v)}" aria-label="Apagar" title="Apagar">${ic('trash', 'ic-s')}</button>`;
export function telaCategorias() {
  let h = topo('Categorias', 'Mais') + campoBusca('cat', 'Procurar nas categorias', DOBRAR_CARTOES);
  // A Nova categoria só com a lista vazia
  if (unicas()) {  // uma lista só, de todos os tipos
    const k = ligados()[0], cs = S.e.categorias[k] || [];
    const linhas = cs.map(c => {
      const n = S.e.titulos.filter(t => t.categoria === c.id).length;
      return `<button class="linha cat-linha" data-a="cat-abrir" data-k="${k}" data-id="${c.id}"><span class="rot-ic cat-tile" style="${estiloCor(c.cor)}">${ic('tag')}</span>
          <span class="linha-t"><b>${esc(c.nome)}</b><small>${n ? plural(n, 'título', 'títulos') : 'Nenhum título'}</small></span>${ic('chev', 'ic-s chev')}</button>`;
    }).join('');
    return h + card('cat-todas', 'tag', `Todos os tipos <span class="cont">${cs.length}</span>`, `<div class="cats-lista">${linhas}
</div>
        ${cs.length ? '' : `<div class="nova-fim"><button class="btn nova" data-a="cat-abrir" data-k="${k}">${ic('plus', 'ic-s')}Nova categoria</button></div>`}`, 'Categorias de todos os tipos');
  }
  for (const [k, nome, icone] of [['filme', 'Filmes', 'film'], ['serie', 'Séries', 'tv'], ['jogo', 'Jogos', 'gamepad'], ['livro', 'Livros', 'book-open']].filter(([k]) => ligados().includes(k))) {
    const cs = S.e.categorias[k] || [];
    const linhas = cs.map(c => {
      const n = S.e.titulos.filter(t => t.tipo === k && t.categoria === c.id).length;
      return `<button class="linha cat-linha" data-a="cat-abrir" data-k="${k}" data-id="${c.id}"><span class="rot-ic cat-tile" style="${estiloCor(c.cor)}">${ic('tag')}</span>
          <span class="linha-t"><b>${esc(c.nome)}</b><small>${n ? plural(n, 'título', 'títulos') : 'Nenhum título'}</small></span>${ic('chev', 'ic-s chev')}</button>`;
    }).join('');
    h += card('cat-' + k, icone, `${nome} <span class="cont">${cs.length}</span>`, `<div class="cats-lista">${linhas}
</div>
        ${cs.length ? '' : `<div class="nova-fim"><button class="btn nova" data-a="cat-abrir" data-k="${k}">${ic('plus', 'ic-s')}Nova categoria</button></div>`}`, 'Categorias de ' + nome);
  }
  return h;
}
export const ICONE_TIPO = { serie: 'tv', filme: 'film', jogo: 'gamepad', livro: 'book-open' };
/* O título escrito pela casa, sem TMDB, IGDB nem fonte de livros: só o Nome é obrigatório. O Editar da ficha dele abre esta janela de novo. S.mao
   guarda o que está escrito (o input do teclado põe pelo data-mao) */
export function folhaMao(f) {
  const m = S.mao, l = ligados();
  const um = (k, i, n, ph = '', extra = '') => `<div class="campo">${lbl(i, n, 'mao-' + k)}<textarea class="inp umalinha" rows="1" id="mao-${k}" data-mao="${k}" maxlength="160" placeholder="${ph}" ${extra}>${esc(m[k])}</textarea></div>`;
  const num = (k, i, n, max) => `<div class="campo">${lbl(i, n, 'mao-' + k)}<input class="inp" id="mao-${k}" data-mao="${k}" type="text" inputmode="numeric" pattern="[0-9]*" maxlength="${max}" autocomplete="off" value="${esc(m[k])}"></div>`;
  const tipo = !f.id && l.length > 1 ? `<div class="campo">${lbl('film', 'Tipo')}<div class="escolhas">${l.map(k => `<button class="escolha${m.tipo === k ? ' on' : ''}" data-a="mao-tipo" data-v="${k}">${ic(TIPO[k][1], 'ic-s')}${TIPO[k][0]}</button>`).join('')}</div></div>` : '';
  const dele = { filme: () => num('duracao', 'clock', 'Duração em minutos', 4), serie: () => num('temporadas', 'tv', 'Temporadas', 2) + num('episodios', 'list', 'Episódios em cada temporada', 3),
    jogo: () => um('plataformas', 'gamepad', 'Plataformas', 'Ex.: PC, PlayStation 5'), livro: () => um('autores', 'user', 'Autor') + num('paginas', 'book-open', 'Páginas', 5) }[m.tipo]();
  const corpo = um('nome', 'nota', 'Nome', '', 'aria-required="true" enterkeyhint="done"') + tipo + num('ano', 'calendar', 'Ano', 4) + dele + um('generos', 'tag', 'Gêneros', 'Ex.: Aventura, Comédia')
    + `<div class="campo">${lbl('texto', 'Sinopse', 'mao-sinopse')}<textarea class="inp" rows="3" id="mao-sinopse" data-mao="sinopse" maxlength="1200">${esc(m.sinopse)}</textarea></div>`;
  // A foto da capa, que não é obrigatória
  const foto = m.foto ? 'data:image/jpeg;base64,' + m.foto : m.sem_foto ? '' : m.capa;
  const capaMao = `<div class="campo" data-resumo="${foto ? 'com a foto' : 'sem a foto'}">${lbl('image', 'Foto da capa')}${foto ? `<div class="mao-capa"><img class="capa g" src="${foto}" alt="A foto da capa" width="108" height="162"></div>` : ''}<div class="acoes${foto ? ' dois' : ''}">${foto ? `<button class="btn perigo" data-a="mao-sem-foto">${ic('trash', 'ic-s')}Tirar a foto</button>` : ''}<button class="btn out" data-a="mao-foto">${ic('image', 'ic-s')}${foto ? 'Trocar a foto' : 'Escolher a foto'}</button></div></div>`;
  return { titulo: f.id ? 'Editar' : 'Escrever à mão', icone: 'nota', corpo: corpo + capaMao, pe: `<button class="btn pri" data-a="mao-salvar">${ic(f.id ? 'check' : 'plus', 'ic-s')}${f.id ? 'Salvar' : 'Adicionar'}</button>` };
}
export function folhaCategoria(f) {
  const c = f.id ? (S.e.categorias[f.k] || []).find(x => x.id === f.id) : null, F = S.catf;
  const n = c ? S.e.titulos.filter(t => t.categoria === c.id).length : 0;
  // Pelo + da tela Categorias, com mais de um tipo (sem as categorias únicas), o tipo da categoria nova
  const tipo = f.escolher ? `<div class="campo">${lbl('film', 'Tipo')}<div class="escolhas">${ligados()
    .map(k => `<button class="escolha${F.k === k ? ' on' : ''}" data-a="cat-tipo" data-v="${k}">${ic(F.k === k ? 'check' : ICONE_TIPO[k], 'ic-s')}${NOMES[k]}</button>`).join('')}</div></div>` : '';
  // O Nome é o primeiro campo e não fecha (o NOME_CAMPO, no pintarJanela)
  const corpo = `<div class="campo">${lbl('nota', 'Nome', 'cat-nome')}<textarea class="inp umalinha" rows="1" id="cat-nome" maxlength="40" aria-required="true" placeholder="${unicas() ? 'Ex.: Favoritos' : EXEMPLO_CAT[F.k || f.k]}" enterkeyhint="done">${esc(F.nome)}</textarea></div>${tipo}
      <div class="campo">${lbl('palette', 'Cor')}<div class="cores" role="radiogroup" aria-label="Cor da categoria">${PALETA.map(x => `<button class="tsw${x.id === F.cor ? ' on' : ''}" role="radio" aria-checked="${x.id === F.cor}" style="--a:${x.fill}" data-a="cat-cor" data-v="${x.id}">
        <svg viewBox="-5 -5 40 30" aria-hidden="true"><path class="sw-ring" d="${TAG}"/><path class="sw-gap" d="${TAG}"/><path class="sw-fill" d="${TAG + FURO}"/><path class="sw-check" d="m14.6 10.3 3.2 3.2 6.5-6.9"/></svg><span>${x.nome}</span></button>`).join('')}</div></div>`;
  const pe = c && S.conf === 'cat:' + c.id ? `<p class="conf">Apagar «${esc(c.nome)}»?${n ? ` ${n === 1 ? 'O título dela fica' : `Os ${n} títulos dela ficam`} sem categoria.` : ''}</p><button class="btn out" data-a="conf-nao">${ic('x', 'ic-s')}Cancelar</button><button class="btn perigo" data-a="cat-apagar" data-id="${c.id}">${ic('trash', 'ic-s')}Apagar</button>`
    : c ? `${apagarPe('cat:' + c.id)}<button class="btn pri" data-a="cat-salvar">${ic('check', 'ic-s')}Salvar</button>`
      : `<button class="btn out outro" data-a="cat-outro">${ic('plus', 'ic-s')}Adicionar e abrir outro</button><button class="btn pri" data-a="cat-salvar">${ic('plus', 'ic-s')}Adicionar</button>`;
  return { titulo: c ? 'Categoria' : 'Nova categoria', icone: 'tag', corpo, pe };
}
// Alterar N títulos (o Selecionar): cada campo começa em Manter, como no InventarIA e no ResolvIA
export const MANTER = '__manter__';
export function folhaLote() {
  const ts = S.e.titulos.filter(t => S.sel && S.sel.has(t.id)), L = S.lote, e = S.e;
  if (!ts.length || !L) return null;
  const cats = e.categorias[ts[0].tipo] || [];
  const esc_ = (a, v, nome, icone, on) => `<button class="escolha${on ? ' on' : ''}" data-a="${a}" data-v="${esc(v)}">${on ? ic('check', 'ic-s') : icone}${esc(nome)}</button>`;
  // A Situação de todos; no Visto, a data (a de hoje, enquanto ninguém escolhe outra)
  const tipo = ts[0].tipo;
  let h = !guarda() ? '' : `<div class="campo">${lbl('bookmark', 'Situação')}<div class="escolhas">${esc_('lote-sit', MANTER, 'Manter', ic('igual', 'ic-s'), L.sit === MANTER)}${['quero', 'visto'].map(k => esc_('lote-sit', k, sitN(tipo, k), ic(SIT[k][1], 'ic-s'), L.sit === k)).join('')}</div></div>${L.sit === 'visto' ? campoVisto(tipo, L.data || hojeISO()) : ''}`;
  h += `<div class="campo">${lbl('tag', 'Categoria')}<div class="escolhas">${esc_('lote-cat', MANTER, 'Manter', ic('igual', 'ic-s'), L.cat === MANTER)}
      ${cats.map(c => pickCat('lote-cat', c, L.cat === c.id)).join('')}${esc_('lote-cat', '', 'Sem categoria', ic('x', 'ic-s'), L.cat === '')}</div></div>`;
  if (e.ajustes.quem && e.pessoas.length) {
    const q = L.quem, todos = q && e.pessoas.every(p => q.includes(p.id));
    h += `<div class="campo">${lbl('users', 'Quem')}<div class="escolhas">${esc_('lote-quem', MANTER, 'Manter', ic('igual', 'ic-s'), !q)}${esc_('lote-quem', '__ninguem__', 'Ninguém', ic('x', 'ic-s'), !!q && !q.length)}
        ${e.pessoas.length > 1 ? esc_('lote-quem', '__todos__', 'Todos', ic('users', 'ic-s'), todos) : ''}${e.pessoas.map(p => pickPessoa('lote-quem', p, !!q && q.includes(p.id))).join('')}</div></div>`;
  }
  const muda = L.cat !== MANTER || L.quem || L.sit !== MANTER;
  const pe = `<button class="btn pri" data-a="lote-aplicar"${muda ? '' : ' disabled'}>${ic('check', 'ic-s')}Aplicar</button>`;
  return { titulo: 'Alterar ' + plural(ts.length, 'título', 'títulos'), icone: 'nota', corpo: h, pe };
}
export async function categorias(corpo) {
  try { const r = await api.post('categorias', corpo); S.e.categorias = r.categorias; novaRev(r.rev); S.conf = ''; render(); return true; } catch (err) { toast(err.message); return false; }
}
