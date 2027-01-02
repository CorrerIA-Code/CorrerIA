/* As marcas. */
import { bIc } from "../components/title-icons.js";
import { reloads, searchPrice } from "../api/search.js";
import { errorMsg, toast } from "../api/server.js";
import { shortWhen } from "../components/ai-usage.js";
import { TASTE_UNDO, ICO_LOVE, ICO_HATE, BRANDS_DLG, setTASTEUNDO } from "../components/nav.js";
import { DLG, openPhotoLb, dialogBody, closeDialog } from "../components/window.js";
import { $, arr, brl, paintLater } from "../core/boot.js";
import { everything } from "../core/navigation.js";
import { save } from "../core/save.js";
import { state, setToastT, toastT } from "../core/state.js";
import { norm } from "../helpers/format.js";
import { ofHistory, markSince, measurementTxt, unitName } from "../helpers/price-math.js";
import * as icons from "../shared/icon-set.js";
import { draw, desenhoSvg, asText, html, doMerge, keyed, keyedRow, keyedRows, travar, valorVivo } from "../shared/lit.js";
import { foldTxt, hasAll } from "./ai-memory.js";
import { ICO_LOVED } from "./benefits.js";
import { itemFromList } from "./chat.js";
import { renderHist, goesToHistory } from "./history.js";
import { setSELLUNDO, toastUndo } from "./list.js";
import { nothingFound } from "./offers.js";
import { renderRating, setTASTESAT, setTASTESPG } from "./review.js";
import { GEN_RECIPE } from "./settings-extras.js";
import { didNotReply } from "./lists.js";

export function followsBrands(){
  var m = BRANDS_DLG;
  if (!m) return;
  clearTimeout(m.t);
  if (m.dado.estado === 'fila' || m.dado.estado === 'buscando') m.t = setTimeout(readBrands, 2000);
}
function readBrands(){
  var m = BRANDS_DLG;
  if (!m) return;
  fetch('api/marcas?item=' + encodeURIComponent(m.item) + (m.troca ? '&genericos_de=' + encodeURIComponent(m.troca.produto) : ''), {cache:'no-store'}).then(function(r){ return r.json(); }).then(function(j){
    if (BRANDS_DLG !== m || !j || j.erro) return;
    m.dado = whileWaitingBrands(j); renderBrands(); followsBrands();
  }).catch(function(){ followsBrands(); });
}
// Quem esperava a busca e ouve que não há nenhuma: o módulo reiniciou no meio
function whileWaitingBrands(j){ return j.estado ? j : Object.assign({}, j, {estado:'erro', msg:'A busca parou no meio, porque o EconomIA reiniciou. Toque em Buscar de novo.'}); }
function renderBrands(){  // o foco fica onde estava: o botão (o Amar e o Odiar redesenham a lista) ou o Procurar, com o que se escreve
  var m = BRANDS_DLG;
  if (!m || !DLG || DLG.marcas !== m) return;
  var a = document.activeElement, src = a && a.closest && a.closest('#window-body') ? (a.dataset.gosto ? '[data-gosto="' + a.dataset.gosto + '"][data-chave="' + a.dataset.chave + '"]' : a.dataset.marcas ? '[data-marcas="' + a.dataset.marcas + '"]' : '') : '';
  var cursor = a && a.id === 'brand-search-in' ? a.selectionStart : null;
  dialogBody(htmlBrands(m)); filterBrands();
  var b = src && document.querySelector('#window-body ' + src), inp = cursor === null ? null : $('brand-search-in');
  if (inp){ inp.focus({preventScroll:true}); inp.setSelectionRange(cursor, cursor); }
  if (b) b.focus({preventScroll:true});
}
var brokenPhotos = {};  // as fotos que não abriram: fica o quadro vazio
export function markBrokenPhoto(im){ brokenPhotos[im.getAttribute('src')] = true; paintLater(renderBrands); }
function puBrand(l){ return l.por_unidade ? brl.format(l.por_unidade) + '/' + (l.unidade === 'un' ? 'un.' : l.unidade) : ''; }
export function tasteButton(l, g){
  var on = g === 'amei' ? !!l.amado : !!l.odiado;
  var lbl = g === 'amei' ? (on ? 'Tirar dos amados' : 'Amar') : (on ? 'Tirar dos odiados' : 'Odiar');
  return html`<button type="button" class="taste-btn ${g === 'amei' ? 'love' : 'hate'}" data-gosto="${g}" data-chave="${l.chave}" aria-pressed="${on}"
    aria-label="${lbl + ': ' + l.nome}" title="${lbl}">${g === 'amei' ? ICO_LOVE : ICO_HATE}</button>`;
}
function brandRow(l, tastes){
  var am = !!l.amado, od = !l.amado && !!l.odiado;
  // O tamanho, a loja e, no preço, quanto a mais por litro
  var sub = [l.quantidade ? measurementTxt(l.quantidade, {unidade:l.unidade}) : '', l.marca && norm(l.nome).indexOf(norm(l.marca)) < 0 ? l.marca : '', l.loja + (l.lojas > 1 ? ' e mais ' + (l.lojas - 1) : '')].filter(Boolean).join(' · ');
  var unN = unitName(l);
  var contra = l.contra == null ? '' : l.contra === 0 ? 'o menor por ' + unN : '+' + l.contra + '% por ' + unN;
  var photo = l.foto && !brokenPhotos['api/marcas/foto?id=' + l.foto] ? html`<img class="brand-photo" src="api/marcas/foto?id=${l.foto}" data-ver-foto="api/marcas/foto?id=${l.foto}&amp;grande=1" data-ver-tit="${l.nome}" alt="" loading="lazy" title="Ver foto maior">` : html`<span class="brand-photo is-empty" aria-hidden="true"></span>`;
  var tag = am ? html`<span class="brand-tag">${ICO_LOVED}Vocês amam</span>` : od ? html`<span class="brand-tag hated">Vocês não gostam</span>` : '';
  return html`<li class="brand-l${am ? ' loved' : od ? ' hated' : ''}" data-marca-q="${foldTxt([l.nome, l.marca, l.loja, sub].filter(Boolean).join(' '))}"><button type="button" class="brand-choice" data-marca-esc="${l.chave}" aria-label="${
    'Escolher ' + l.nome + ', ' + brl.format(l.preco) + ' no ' + l.loja + (am ? '. Vocês amam' : od ? '. Vocês não gostam' : '')}">${photo}<span
    class="brand-txt"><b>${l.nome}</b><small>${sub}</small>${tag}${l.alergia ? html`<span class="brand-tag allergy${l.alergia.tipo === 'tem' ? ' has' : ''}">${l.alergia.txt}</span>` : ''}</span><span
    class="brand-price num"><b>${brl.format(l.preco)}</b>${puBrand(l) ? html`<small>${puBrand(l)}</small>` : ''}${contra ? html`<small class="brand-against">${contra}</small>` : ''}</span></button>${
    tastes ? html`<span class="brand-tastes">${tasteButton(l, 'amei')}${tasteButton(l, 'odiei')}</span>` : ''}</li>`;
}
export function filterBrands(){
  var q = foldTxt((BRANDS_DLG && BRANDS_DLG.q) || ''), x = $('brand-search-x'), ul = $('brand-list'), nothingVal = $('brand-nothing');
  if (x) x.hidden = !q;
  if (!ul) return;
  var vis = 0;
  [].forEach.call(ul.children, function(li){
    var ok = !q || hasAll(li.dataset.marcaQ || '', q);
    li.hidden = !ok;
    if (ok) vis++;
  });
  if (nothingVal) nothingVal.hidden = !q || vis > 0;
}
export function htmlBrands(m){
  var j = m.dado || {}, name = m.item, ls = arr(j.linhas), advances = j.estado === 'fila' || j.estado === 'buscando', q = m.q || '', h = '';
  if (ls.length){
    h = doMerge(h, html`<div class="search-quick"><svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.SEARCH)}</svg><input
      type="search" id="brand-search-in" class="field" placeholder="Procurar" aria-label="Procurar nas opções" autocomplete="off" enterkeyhint="search" .value=${valorVivo(q)}><button
      type="button" class="search-x" id="brand-search-x" data-marca-bx aria-label="Limpar a busca" ?hidden=${!q}><svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.X)}</svg></button></div>`);
  }
  if (advances) h = doMerge(h, html`<p class="hint brand-moving" role="status"><svg class="brand-rotate" viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.ROTATE_CW)}</svg><span>${
    j.estado === 'fila' ? 'Na fila: a busca das marcas de ' + asText(name) + ' começa quando a de agora terminar.' : 'Buscando ' + asText(name.toLowerCase()) + ' nas lojas com busca no site. Leva cerca de 1 minuto.'}</span></p>`);
  else h = doMerge(h, (j.estado === 'erro') ? html`<p class="hint err" role="alert">${j.msg || 'A busca falhou. Tente de novo.'}</p>` : '');
  h = doMerge(h, j.aviso_gostos ? html`<p class="hint">${j.aviso_gostos}</p>` : '');  // Os amados e os odiados não vêm: diz por quê
  if (ls.length){
    h = doMerge(h, html`<p class="hint">Toque no produto para ele entrar na lista no lugar de «${m.troca ? m.troca.produto : name}».${m.troca && m.troca.receita ? ' ' + GEN_RECIPE : ''}</p>`);
    h = doMerge(h, html`<ul class="brand-list" id="brand-list" data-results>${keyedRows(ls.map(function(l){ return keyedRow(l.chave, brandRow(l, j.gostos)); }))}</ul>`);
    h = doMerge(h, html`<div class="search-nothing" id="brand-nothing" role="status" hidden>${nothingFound('brand-search-in')}</div>`);
  } else if (j.em && !advances && j.estado !== 'erro'){
    h = doMerge(h, html`<p class="hint">Não achei ${m.troca ? 'um genérico igual' : name} nas lojas com busca no site${arr(j.lojas).length ? ' (' + asText(j.lojas.join(', ')) + ')' : ''}.${m.troca ? '' : ' Tente com outro nome.'} ${didNotReply(j.sem_resposta)}</p>`);
  }
  h = doMerge(h, (j.em && (ls.length || !advances)) ? html`<p class="hint brand-info"><svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.INFO)}</svg><span>${arr(j.lojas).length ? 'Em ' + asText(j.lojas.join(', ')) + ' · ' : ''}busca de ${shortWhen(j.em)}.${ls.length ? ' ' + didNotReply(j.sem_resposta) : ''}</span></p>` : '');
  return html`<div class="brand-body">${h}<div class="row-form window-actions"><button type="button" class="ghost big" data-marcas="de-novo" ?disabled=${advances}>${bIc('refresh')}Buscar de novo</button>${
    m.troca ? '' : html`<button type="button" class="btn" data-marcas="qualquer">${bIc('check')}Qualquer marca serve</button>`}</div></div>`;
}
function rowOf(m, key){ return arr(m.dado.linhas).filter(function(l){ return l.chave === key; })[0]; }
export function marksClick(e){
  var m = BRANDS_DLG, b;
  if (!m) return;
  if (e.target.closest('[data-marca-bx]')){ m.q = ''; var inp = $('brand-search-in'); if (inp){ inp.value = ''; inp.focus(); } filterBrands(); return; }
  var vf = e.target.closest('[data-ver-foto]');
  if (vf){ e.preventDefault(); e.stopPropagation(); openPhotoLb(vf.dataset.verFoto, vf.dataset.verTit || ''); return; }
  if ((b = e.target.closest('[data-gosto]'))){ brandTaste(rowOf(m, b.dataset.chave), b.dataset.gosto, b); return; }
  if ((b = e.target.closest('[data-marca-esc]'))){ chooseBrand(m, rowOf(m, b.dataset.marcaEsc), b); return; }
  if (!(b = e.target.closest('[data-marcas]')) || b.disabled) return;
  if (b.dataset.marcas === 'qualquer'){ closeDialog(); searchPrice(m.item); return; }
  travar(b);
  fetch('api/marcas', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({item:m.item, de_novo:true, genericos_de:m.troca ? m.troca.produto : ''})})
    .then(function(r){ return r.json().then(function(j){ if (!r.ok) throw new Error(j.erro || 'Não consegui começar a busca. Tente de novo.'); return j; }); })
    .then(function(j){ if (BRANDS_DLG === m){ m.dado = j; renderBrands(); followsBrands(); } })
    .catch(function(err){ b.disabled = false; toast(errorMsg(err)); });
}
// escolher: o servidor põe os preços da linha com o nome do produto; aqui, o item da lista troca de nome (como o similar)
function chooseBrand(m, l, b){
  if (!l || b.disabled) return;
  var leaves = m.troca ? m.troca.produto : m.item;
  if (itemFromList(leaves) < 0){ toast('"' + leaves + '" não está mais na lista.'); return; }
  if (norm(l.nome) !== norm(leaves) && itemFromList(l.nome) >= 0){ toast('"' + l.nome + '" já está na lista'); return; }
  travar(b);
  fetch('api/marcas/escolher', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({item:m.item, chave:l.chave})})
    .then(function(r){ return r.json().then(function(j){ if (!r.ok) throw new Error(j.erro || 'Não consegui guardar a escolha. Tente de novo.'); return j; }); })
    .then(function(j){
      var i = itemFromList(leaves);
      if (i < 0) return;
      var it = state.lista[i], stale = it.produto;
      setSELLUNDO(JSON.stringify({lista:state.lista, historico:state.historico, listas:state.listas, reposicao:state.reposicao}));
      goesToHistory([Object.assign({}, it, {produto:stale})]);
      ofHistory(it, j.produto);
      state.listas.forEach(function(x){ x.comprados = arr(x.comprados).map(function(k){ return k === norm(stale) ? norm(j.produto) : k; }); });
      it.produto = j.produto; it.desde = markSince(); delete it.escolha; delete it.similares; delete it.ean; delete it.foto;
      if (j.ean) it.ean = j.ean;
      closeDialog();
      save(false).then(function(){ reloads(true); });
      toastUndo('"' + stale + '" trocado por "' + j.produto + '"'); everything(); renderHist();
    })
    .catch(function(e){ b.disabled = false; toast(errorMsg(e)); });
}
// o Amar e o Odiar: gravam no InventarIA (pelo servidor); a lista se reordena na hora; o Desfazer manda o de antes
function postTaste(body){
  return fetch('api/gostos', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(body)})
    .then(function(r){ return r.json().then(function(j){ if (!r.ok) throw new Error(j.erro || 'O InventarIA não respondeu. Tente de novo.'); return j; }); })
    .then(function(j){ setTASTESPG(Object.assign({}, j.gostos, {ligados:true})); setTASTESAT(Date.now()); readBrands(); renderRating(); reloads(true); return j; });
}
export function brandTaste(l, g, b){
  if (!l || b.disabled) return;
  var on = b.getAttribute('aria-pressed') === 'true', current = g === 'amei' ? l.amado : l.odiado;
  var body = on ? {nome:current.nome, tipo:current.tipo || 'produto', gosto:''} : {nome:l.nome, tipo:'produto', gosto:g};
  var where = g === 'amei' ? 'amados' : 'odiados';
  travar(b);
  postTaste(body).then(function(j){
    var before = Object.assign({nome:body.nome, tipo:body.tipo}, j.antes || {gosto:''});
    toastTaste('"' + body.nome + '" ' + (on ? 'saiu dos ' : 'entrou nos ') + where, function(){ postTaste(before).then(function(){ toast('Desfeito'); }).catch(function(e){ toast(errorMsg(e)); }); });
  }).catch(function(e){ b.disabled = false; toast(errorMsg(e)); });
}
function toastTaste(msg, undo){
  var t = $('toast');
  draw(keyed({}, html`${msg} <button type="button" class="link toast-a" id="taste-undo"><svg class="toast-ic" viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.UNDO_2)}</svg>Desfazer</button>`), t);
  t.hidden = false; t.classList.add('with-action'); setTASTEUNDO(undo);
  clearTimeout(toastT); setToastT(setTimeout(function(){ t.hidden = true; t.classList.remove('with-action'); }, 7000));
}
$('toast').addEventListener('click', function(e){
  if (!e.target.closest('#taste-undo') || !TASTE_UNDO) return;
  var f = TASTE_UNDO; setTASTEUNDO(null);
  this.hidden = true; this.classList.remove('with-action');
  f();
});
