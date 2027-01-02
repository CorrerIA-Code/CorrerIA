/* A janela de uma reposição. */
import { pace } from "../helpers/price-math.js";
import { itemFromList } from "./chat.js";
import { measuredDays, houseRhythm, itemOfRestock } from "./restock-rhythm.js";
import { leaveSel } from "../components/selection.js";
import { toast } from "../api/server.js";
import { RESTOCK_UNIT } from "../components/custom-field.js";
import { IC_PICK } from "../components/icons.js";
import { SUG_SOURCES, sugClosing } from "../components/suggestions.js";
import { bIc } from "../components/title-icons.js";
import { DLG, openDialog, closeDialog, photoJn } from "../components/window.js";
import { $ } from "../core/boot.js";
import { onWrite } from "../core/new-from-correria.js";
import { save } from "../core/save.js";
import { cap, state, ui } from "../core/state.js";
import { saveUI } from "../core/theme.js";
import { cuts, todayISO, norm, brDate, yearDate } from "../helpers/format.js";
import * as icons from "../shared/icon-set.js";
import { draw, desenhoSvg, html, chunks } from "../shared/lit.js";
import { refuse } from "../shared/refuse-field.js";
import { freeOf, htmlFree } from "./benefits.js";
import { choicesHtml } from "./compare.js";
import { historyOrder } from "./history.js";
import { closedTop, setSELLUNDO, toastUndo, renderList } from "./list.js";
import { RESTOCK_EDIT, RESTOCK_SOURCE, renderRestock, restockOf, restockOfDays, restockSources, restockWhenTxt, setREPEDIT, setREPSOURCE, setREPQ, restartRestock, restockUpcoming } from "./restock.js";
import { NAME } from "../shared/text-sizes.js";

/* name: o item da lista de onde a janela abriu, quando ele ainda não volta sozinho */
var FROM_ITEM = '';
export function restockEdit(r, name){
  FROM_ITEM = name || '';
  setREPEDIT(r ? r.id : null); setREPSOURCE(r && r.origem ? r.origem : '');
  RESTOCK_SEVERAL = []; renderSeveral();
  $('restock-name').value = r ? r.nome : FROM_ITEM; $('restock-every').value = r ? r.cada : usualDays(FROM_ITEM);
  $('restock-name-g').hidden = !!FROM_ITEM; putRestockUnit(r ? r.unidade : 'dia');
  // A Nova reposição com o Adicionar; a que já existe, com o Salvar
  draw(chunks([bIc(r ? 'check' : 'plus'), r ? 'Salvar' : 'Adicionar']), $('restock-save'));
  $('restock-delete').hidden = !r;
  $('restock-other').hidden = !!r || !!FROM_ITEM;  // Só na nova
  var g = r && freeOf(r.nome);
  $('restock-free').hidden = !g; draw(g ? htmlFree(g, 'ghost big') : '', $('restock-free'));
  $('restock-rhythm').checked = r ? r.ritmo === true : true;
  $('restock-enters').checked = !!(r && r.entra);
  var of = FROM_ITEM && state.lista[itemFromList(FROM_ITEM)];
  LAST = r ? r.desde : of && of.compras.length ? of.compras.toSorted().pop() : todayISO(); LAST_OPEN = false;
  var others = FROM_ITEM && !r ? state.reposicao.filter(function(x){ return !itemOfRestock(x); }) : [];
  $('restock-same-g').hidden = !others.length;
  draw(html`<option value="">Não, é novo</option>${others.map(function(x){ return html`<option value="${x.id}">${x.nome}</option>`; })}`, $('restock-same'));
  $('restock-same').value = '';
  renderRestock(); renderEvery(); renderLast();
}
// o intervalo de começo: o ritmo das compras do item ou, sem ele, 30 dias
function usualDays(name){ var it = name && state.lista[itemFromList(name)]; return it && (measuredDays(it) || pace(it).media) || 30; }
// Última vez: de quando o intervalo conta. Quem não sabe deixa em Hoje
var LAST = '', LAST_OPEN = false;
function monthsAgo(n){
  var a = todayISO().split('-').map(Number), d = new Date(Date.UTC(a[0], a[1] - 1 - n, 1));
  d.setUTCDate(Math.min(a[2], new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth() + 1, 0)).getUTCDate()));
  return d.toISOString().slice(0, 10);
}
function lastChoices(){ return [['hoje', 'Hoje', todayISO()], ['mes', 'Há 1 mês', monthsAgo(1)], ['meses', 'Há 3 meses', monthsAgo(3)]]; }
function renderLast(){
  var ops = lastChoices(), cur = LAST_OPEN ? 'outra' : (ops.filter(function(o){ return o[2] === LAST; })[0] || ['outra'])[0];
  draw(choicesHtml(ops.map(function(o){ return [o[0], o[1], IC_PICK.cal]; }).concat([['outra', 'Outra data', IC_PICK.cal]]), cur), $('restock-last-choice'));
  $('restock-last').hidden = cur !== 'outra';
  if (cur === 'outra' && document.activeElement !== $('restock-last')) $('restock-last').value = LAST ? yearDate(LAST) : '';
  var draft = draftEntry();
  $('restock-next-txt').textContent = draft ? 'A próxima fica para ' + brDate(restockUpcoming(draft, draft.desde)) + '.' : 'Escreva a data, como 05/12/2026.';
  var measured = measuredDays(itemOfRestock(draft && draft.item ? draft : {nome:$('restock-name').value}));
  $('restock-rhythm-st').textContent = measured ? 'Pelas últimas compras, a cada ' + measured + (measured > 1 ? ' dias.' : ' dia.') : 'Depois de três compras, vale o tempo que ele dura de verdade.';
}
function draftEntry(){
  var n = Math.round(Number(String($('restock-every').value).replace(',', '.')));
  if (!LAST || !(n >= 1 && n <= 365)) return null;
  var d = {nome:$('restock-name').value, item:FROM_ITEM || undefined, cada:n, unidade:$('restock-unit').value || 'dia', desde:LAST, ritmo:$('restock-rhythm').checked};
  houseRhythm(d);
  return d;
}
export function readDate(t){  // «5/12/2026», «05/12» → 2026-12-05; '' sem uma data até hoje
  var m = /^(\d{1,2})\/(\d{1,2})(?:\/(\d{4}))?$/.exec(String(t).trim()); if (!m) return '';
  var y = m[3] ? Number(m[3]) : Number(todayISO().slice(0, 4)), iso = function(){ return y + '-' + m[2].padStart(2, '0') + '-' + m[1].padStart(2, '0'); };
  if (!m[3] && iso() > todayISO()) y--;
  var d = new Date(iso() + 'T00:00:00Z');
  return !isNaN(d) && d.toISOString().slice(0, 10) === iso() && iso() <= todayISO() ? iso() : '';
}
$('restock-last-choice').addEventListener('click', function(e){
  var b = e.target.closest('button[data-v]'); if (!b) return;
  LAST_OPEN = b.dataset.v === 'outra';
  if (!LAST_OPEN) LAST = lastChoices().filter(function(o){ return o[0] === b.dataset.v; })[0][2];
  renderLast();
  if (LAST_OPEN){ $('restock-last').focus({preventScroll:true}); $('restock-last').select(); }
});
$('restock-last').addEventListener('input', function(){ LAST = readDate(this.value); renderLast(); });
$('restock-rhythm').addEventListener('change', renderLast);
// A Nova reposição e o toque num item abrem o formulário na janela da família; o formulário é sempre o mesmo, que volta para o lugar dele (fechado)
// quando a janela fecha
var RESTOCK_FORM = $('restock-form');
export function openRepeat(r, name){
  restockEdit(r, name);
  openDialog(name ? 'Volta a cada' : r ? 'Editar reposição' : 'Nova reposição', 'menu-restock', RESTOCK_FORM, null, true);
  DLG.aoFechar = function(){ sugClosing(); $('restock-form-house').appendChild(RESTOCK_FORM); restockEdit(null); };
  DLG.foto = photoJn(); DLG.salvar = function(){ RESTOCK_FORM.requestSubmit ? RESTOCK_FORM.requestSubmit() : $('restock-save').click(); };
  if (!r && !name) $('restock-name').focus({preventScroll:true});
}
// Dias, semanas ou meses; o escolhido fica no campo escondido
function putRestockUnit(u){
  $('restock-unit').value = u;
  draw(choicesHtml(Object.keys(RESTOCK_UNIT).map(function(k){ return [k, cap(RESTOCK_UNIT[k][1]), IC_PICK.cal]; }), $('restock-unit').value), $('restock-unit-choice'));
}
// o A cada fecha pelo título (o aparelho lembra); fechado, «· 30 dias» ao lado
export var FIELDS_KEY = 'economia.campos';
export function closedFields(){ try { return JSON.parse(localStorage.getItem(FIELDS_KEY) || '[]'); } catch { return []; } }
function renderEvery(){
  var f = closedFields().indexOf('cada') >= 0, n = String($('restock-every').value).trim();
  $('restock-every-heading').parentNode.classList.toggle('is-closed', f);
  $('restock-every-heading').setAttribute('aria-expanded', f ? 'false' : 'true');
  $('restock-every-val').textContent = '· ' + (n ? n + ' ' + RESTOCK_UNIT[$('restock-unit').value][1] : 'Nenhum');
  renderLast();
}
function toggleEach(){
  var l = closedFields().filter(function(k){ return k !== 'cada'; });
  if (!$('restock-every-heading').parentNode.classList.contains('is-closed')) l.push('cada');
  try { localStorage.setItem(FIELDS_KEY, JSON.stringify(l)); } catch { /* sem localStorage */ }
  renderEvery();
}
$('restock-every-heading').addEventListener('click', toggleEach);
$('restock-every-heading').addEventListener('keydown', function(e){ if (e.key === 'Enter' || e.key === ' '){ e.preventDefault(); toggleEach(); } });
$('restock-every').addEventListener('input', renderEvery);
$('restock-unit-choice').addEventListener('click', function(e){ var b = e.target.closest('button[data-v]'); if (b){ putRestockUnit(b.dataset.v); renderEvery(); } });
$('restock-search').addEventListener('input', function(){ setREPQ(this.value); renderRestock(); });
$('restock-grouping').addEventListener('click', function(e){
  var b = e.target.closest('[data-rep-agrupar]');
  if (e.target.closest('[data-rep-agrupar-dobra]')) ui.repAgruparFechado = !closedTop('repAgruparFechado');
  else if (b) ui.repAgrupar = b.dataset.repAgrupar;
  else return;
  saveUI(); renderRestock();
});
// o Apagar da janela e o de cada linha: sai na hora, com o Desfazer
export function restockDelete(x){
  if (!x) return;
  setSELLUNDO(JSON.stringify({lista:state.lista, historico:state.historico, listas:state.listas, reposicao:state.reposicao}));
  state.reposicao = state.reposicao.filter(function(r){ return r !== x; });
  save(false); renderRestock();
  toastUndo('"' + x.nome + '" saiu da reposição');
}
$('restock-delete').addEventListener('click', function(){
  var x = RESTOCK_EDIT ? restockOf(RESTOCK_EDIT) : null; if (!x) return;
  closeDialog(); restockDelete(x);
});
SUG_SOURCES.repor = function(inp){  // o que já passou pela lista e o que os outros apps têm, menos o que já está na Reposição
  var q = norm(inp.value), has = {}, f = restockSources();
  if (q.length < 2) return [];
  state.reposicao.forEach(function(r){ has[norm(r.nome)] = true; });
  return state.lista.map(function(i){ return i.produto; }).concat(historyOrder().map(function(x){ return x.produto; }))
    .concat(f.cronologia.itens.concat(f.inventario.itens).map(function(i){ return i.nome; })).filter(function(v){ return v && !has[norm(v)]; });
};
// Na Nova reposição, cada escolhido vira uma linha em cima do campo (o X tira); o Adicionar grava todos, e o que estiver escrito, com o mesmo A cada
var RESTOCK_SEVERAL = [];
function renderSeveral(){
  var box = $('restock-several');
  box.hidden = !RESTOCK_SEVERAL.length;
  box.dataset.sujo = RESTOCK_SEVERAL.map(function(x){ return x.nome; }).join('|');
  draw(chunks(RESTOCK_SEVERAL.map(function(x, i){
    return html`<div class="field restock-varies"><span class="restock-several-n">${x.nome}</span><button type="button" class="hist-more hist-remove" data-rep-tira="${i}"
      aria-label="Tirar ${x.nome}" title="Tirar"><svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.X)}</svg></button></div>`;
  })), box);
  $('restock-name').placeholder = RESTOCK_SEVERAL.length ? 'Mais um item (opcional)' : 'Ex.: Filtro de água, Ração 15 kg';
}
$('restock-several').addEventListener('click', function(e){
  var b = e.target.closest('[data-rep-tira]');
  if (!b) return;
  RESTOCK_SEVERAL.splice(Number(b.dataset.repTira), 1); renderSeveral();
  $('restock-name').focus({preventScroll:true});
});
$('restock-source').addEventListener('change', function(){
  var v = this.value, i = v.indexOf('|'); if (i < 0) return;
  if (!RESTOCK_EDIT){
    var nomeV = v.slice(i + 1), sourceV = v.slice(0, i), before = RESTOCK_SEVERAL.length;
    var isListed = state.reposicao.some(function(r){ return norm(r.nome) === norm(nomeV); });
    if (isListed) toast('"' + nomeV + '" já está na reposição');
    else if (RESTOCK_SEVERAL.some(function(x){ return norm(x.nome) === norm(nomeV); })) toast('"' + nomeV + '" já está aqui');
    else { RESTOCK_SEVERAL.push({nome: cuts(nomeV, NAME), origem: sourceV}); renderSeveral(); }
    if (before || isListed){ this.value = ''; return; }  // o A cada vem do primeiro escolhido; os outros vão com ele
    setREPSOURCE(sourceV);
  } else { $('restock-name').value = v.slice(i + 1); setREPSOURCE(v.slice(0, i)); }
  if (RESTOCK_SOURCE === 'cronologia' && !RESTOCK_EDIT){ $('restock-every').value = 30; putRestockUnit('dia'); }
  // Um consumível do InventarIA com a duração estimada: o A cada já vem com ela (7 dias = 1 semana, 30 = 1 mês)
  var nameF = v.slice(i + 1), src = RESTOCK_SOURCE === 'inventario' && !RESTOCK_EDIT ? restockSources().inventario.itens.filter(function(x){ return x.nome === nameF; })[0] : null;
  var d = src ? Math.round(Number(src.dias)) : 0;
  if (d > 0){
    var c = restockOfDays(d);
    $('restock-every').value = c[0]; putRestockUnit(c[1]);
  }
  this.value = ''; renderEvery();
});
$('restock-name').addEventListener('input', function(){  // o nome mudado à mão deixa de ser o do outro app
  var k = norm(this.value), f = restockSources();
  if (RESTOCK_SOURCE && !f[RESTOCK_SOURCE].itens.some(function(i){ return norm(i.nome) === k; })) setREPSOURCE('');
});
// Grava e deixa a janela aberta, limpa, com o A cada de antes; na janela do CorrerIA, avisa o adicionado
export var RESTOCK_OTHER = false, ADD_OTHER = false, OTHER_NOTICE = false;
export function setOTHERNOTICE(v) { return (OTHER_NOTICE = v); }
export function setADDOTHER(v) { return (ADD_OTHER = v); }
$('restock-other').addEventListener('click', function(){ RESTOCK_OTHER = true; if (RESTOCK_FORM.requestSubmit) RESTOCK_FORM.requestSubmit(); else $('restock-save').click(); });
$('add-other').addEventListener('click', function(){ ADD_OTHER = true; $('addForm').requestSubmit(); });
$('restock-form').addEventListener('submit', function(e){
  e.preventDefault();
  var other = RESTOCK_OTHER && !RESTOCK_EDIT; RESTOCK_OTHER = false;
  var name = cuts($('restock-name').value.replace(/\s+/g, ' ').trim(), NAME), n = Math.round(Number(String($('restock-every').value).replace(',', '.'))), unit = RESTOCK_UNIT[$('restock-unit').value] ? $('restock-unit').value : 'dia';
  if (!RESTOCK_EDIT && RESTOCK_SEVERAL.length){ saveSeveral(name, n, unit, other); return; }
  if (!name){ toast('Escreva o item.'); refuse($('restock-name')); return; }
  if (!(n >= 1 && n <= 365)){ toast('A cada quanto? De 1 a 365.'); refuse($('restock-every')); return; }
  var isEqual = state.reposicao.filter(function(r){ return norm(r.nome) === norm(name) && r.id !== RESTOCK_EDIT; })[0];
  if (isEqual){ toast('"' + isEqual.nome + '" já está na reposição'); return; }
  if (!LAST){ toast('Quando foi a última vez? Escreva a data, como 05/12/2026.'); refuse($('restock-last')); return; }
  var r = RESTOCK_EDIT ? restockOf(RESTOCK_EDIT) : null;
  // O consumível do InventarIA com foto guarda o id dele (o `foto`), e a linha mostra a foto por ele, sem depender do nome
  var fi = RESTOCK_SOURCE === 'inventario' ? restockSources().inventario.itens.filter(function(i){ return i && i.foto && norm(i.nome) === norm(name); })[0] : null;
  if (r && (r.cada !== n || r.unidade !== unit)) delete r.medido;
  if (r){ r.nome = name; r.cada = n; r.unidade = unit; if (RESTOCK_SOURCE) r.origem = RESTOCK_SOURCE; else delete r.origem; }
  else {
    r = {id:'r' + Date.now().toString(36) + Math.floor(Math.random() * 1296).toString(36), nome:name, cada:n, unidade:unit, desde:LAST};
    if (FROM_ITEM) r.item = FROM_ITEM;
    if (RESTOCK_SOURCE) r.origem = RESTOCK_SOURCE;
    state.reposicao.push(r);
  }
  if (fi) r.foto = String(fi.foto); else if (r.origem !== 'inventario') delete r.foto;
  var newItem = !RESTOCK_EDIT;
  keepsOptions(r);
  if (other && DLG){
    restockOther(unit);
    save('Adicionado. Pode adicionar o próximo.');
    return;
  }
  onWrite(closeDialog);
  save(newItem ? '"' + name + '" volta ' + restockWhenTxt(r) : 'Salvo');
});
// O ritmo da casa, a última vez e o Entra sozinho. O remédio tem prazo certo: fica com o número escrito
function keepsOptions(r){
  r.ritmo = $('restock-rhythm').checked && r.origem !== 'cronologia';
  r.entra = $('restock-enters').checked || undefined;
  if (LAST && LAST !== r.desde) restartRestock(r, LAST);
  houseRhythm(r);
}
$('restock-same').addEventListener('change', function(){  // o item da lista passa a ser esta reposição, com os dias dela
  var r = restockOf(this.value), name = FROM_ITEM; if (!r || !name) return;
  r.item = name; closeDialog();
  save('"' + name + '" ' + restockWhenTxt(r).toLowerCase()); renderRestock(); renderList();
});
/* O Mudar os dias do Selecionar: o mesmo intervalo para todos os marcados */
export function openDaysOf(rows){
  if (!rows.length) return;
  var unit = 'dia', body = function(){
    return html`<form class="window-form" id="days-form" novalidate><p class="hint">${rows.length > 1 ? rows.length + ' itens' : rows[0].nome}</p><div class="restock-every"><input class="field num" id="days-in" type="text" inputmode="numeric" maxlength="3" aria-label="A cada quanto" autocomplete="off"><div
      class="seg choices" id="days-unit" role="group" aria-label="Dias, semanas ou meses">${choicesHtml(Object.keys(RESTOCK_UNIT).map(function(k){ return [k, cap(RESTOCK_UNIT[k][1]), IC_PICK.cal]; }), unit)}</div></div><div
      class="row-form window-actions"><button type="submit" class="btn">${bIc('check')}Salvar</button></div></form>`; };
  openDialog('Mudar os dias', 'menu-restock', body(), function(e){
    var b = e.target.closest('#days-unit button'); if (!b) return;
    unit = b.dataset.v;
    [].forEach.call(b.parentNode.children, function(x){ x.setAttribute('aria-pressed', String(x === b)); });
  });
  $('days-in').focus({preventScroll:true});
  $('days-form').addEventListener('submit', function(e){
    e.preventDefault();
    var n = Math.round(Number($('days-in').value));
    if (!(n >= 1 && n <= 365)){ toast('A cada quanto? De 1 a 365.'); refuse($('days-in')); return; }
    setSELLUNDO(JSON.stringify({lista:state.lista, historico:state.historico, listas:state.listas, reposicao:state.reposicao}));
    rows.forEach(function(r){ r.cada = n; r.unidade = unit; r.ritmo = false; delete r.medido; });
    closeDialog(); leaveSel(); save(false); renderRestock();
    toastUndo((rows.length > 1 ? rows.length + ' itens voltam' : '"' + rows[0].nome + '" volta') + ' a cada ' + n + ' ' + RESTOCK_UNIT[unit][n > 1 ? 1 : 0]);
  });
}
// Os vários da Nova reposição de uma vez (os que já estão na reposição ficam de fora, com o aviso)
function saveSeveral(writtenText, n, unit, other){
  if (!(n >= 1 && n <= 365)){ toast('A cada quanto? De 1 a 365.'); refuse($('restock-every')); return; }
  var allItems = RESTOCK_SEVERAL.slice();
  if (writtenText && !allItems.some(function(x){ return norm(x.nome) === norm(writtenText); })) allItems.push({nome: writtenText, origem: ''});
  var newOnes = [], repeatedItems = [], f = restockSources();
  allItems.forEach(function(x){
    if (state.reposicao.some(function(r){ return norm(r.nome) === norm(x.nome); })){ repeatedItems.push(x.nome); return; }
    var r = {id:'r' + Date.now().toString(36) + Math.floor(Math.random() * 1296).toString(36) + newOnes.length, nome:x.nome, cada:n, unidade:unit, desde:LAST || todayISO()};
    if (x.origem) r.origem = x.origem;
    keepsOptions(r);
    var fi = x.origem === 'inventario' ? f.inventario.itens.filter(function(i){ return i && i.foto && norm(i.nome) === norm(x.nome); })[0] : null;
    if (fi) r.foto = String(fi.foto);
    state.reposicao.push(r); newOnes.push(r);
  });
  if (!newOnes.length){ toast(repeatedItems.length ? 'Esses itens já estão na reposição.' : 'A reposição chegou a 200 itens.'); return; }
  var msg = newOnes.length === 1 ? '"' + newOnes[0].nome + '" volta ' + restockWhenTxt(newOnes[0]) : newOnes.length + ' itens adicionados';
  if (repeatedItems.length) msg += ' (' + repeatedItems.length + (repeatedItems.length === 1 ? ' já estava' : ' já estavam') + ' na reposição)';
  if (other && DLG){
    restockOther(unit);
    save(msg + '. Pode adicionar o próximo.');
    return;
  }
  onWrite(closeDialog);
  save(msg);
}
function restockOther(unit){  // a janela limpa para o próximo, com o A cada de antes
  OTHER_NOTICE = true;
  onWrite(function(){
    var each = $('restock-every').value;
    restockEdit(null); setREPSOURCE('');
    $('restock-every').value = each; putRestockUnit(unit); renderEvery();
    if (DLG) DLG.foto = photoJn();
  });
}
