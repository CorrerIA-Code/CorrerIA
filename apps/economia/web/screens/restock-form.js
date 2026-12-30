/* A janela de uma reposição. */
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
import { cuts, todaySP, norm } from "../helpers/format.js";
import * as icons from "../shared/icon-set.js";
import { draw, desenhoSvg, html, chunks } from "../shared/lit.js";
import { refuse } from "../shared/refuse-field.js";
import { freeOf, htmlFree } from "./benefits.js";
import { choicesHtml } from "./compare.js";
import { historyOrder } from "./history.js";
import { closedTop, setSELLUNDO, toastUndo } from "./list.js";
import { RESTOCK_EDIT, RESTOCK_SOURCE, renderRestock, restockOf, restockOfDays, restockSources, restockWhenTxt, setREPEDIT, setREPSOURCE, setREPQ } from "./restock.js";

export function restockEdit(r){
  setREPEDIT(r ? r.id : null); setREPSOURCE(r && r.origem ? r.origem : '');
  RESTOCK_SEVERAL = []; renderSeveral();
  $('repNome').value = r ? r.nome : ''; $('repCada').value = r ? r.cada : 30; putRestockUnit(r ? r.unidade : 'dia');
  // A Nova reposição com o Adicionar; a que já existe, com o Salvar
  draw(chunks([bIc(r ? 'check' : 'plus'), r ? 'Salvar' : 'Adicionar']), $('repSalvar'));
  $('repApagar').hidden = !r;
  $('repOutro').hidden = !!r;  // Só na nova
  var g = r && freeOf(r.nome);
  $('repGratis').hidden = !g; draw(g ? htmlFree(g, 'ghost big') : '', $('repGratis'));
  renderRestock(); renderEvery();
}
// A Nova reposição e o toque num item abrem o formulário na janela da família; o formulário é sempre o mesmo, que volta para o lugar dele (fechado)
// quando a janela fecha
var RESTOCK_FORM = $('repForm');
export function openRepeat(r){
  restockEdit(r);
  openDialog(r ? 'Editar reposição' : 'Nova reposição', 'menu-reposicao', RESTOCK_FORM, null, true);
  DLG.aoFechar = function(){ sugClosing(); $('repFormCasa').appendChild(RESTOCK_FORM); restockEdit(null); };
  DLG.foto = photoJn(); DLG.salvar = function(){ RESTOCK_FORM.requestSubmit ? RESTOCK_FORM.requestSubmit() : $('repSalvar').click(); };
  if (!r) $('repNome').focus({preventScroll:true});
}
// Dias, semanas ou meses; o escolhido fica no campo escondido
function putRestockUnit(u){
  $('repUn').value = u;
  draw(choicesHtml(Object.keys(RESTOCK_UNIT).map(function(k){ return [k, cap(RESTOCK_UNIT[k][1]), IC_PICK.cal]; }), $('repUn').value), $('repUnEsc'));
}
// o A cada fecha pelo título (o aparelho lembra); fechado, «· 30 dias» ao lado
export var FIELDS_KEY = 'economia.campos';
export function closedFields(){ try { return JSON.parse(localStorage.getItem(FIELDS_KEY) || '[]'); } catch { return []; } }
function renderEvery(){
  var f = closedFields().indexOf('cada') >= 0, n = String($('repCada').value).trim();
  $('repCadaTit').parentNode.classList.toggle('fechado', f);
  $('repCadaTit').setAttribute('aria-expanded', f ? 'false' : 'true');
  $('repCadaVal').textContent = '· ' + (n ? n + ' ' + RESTOCK_UNIT[$('repUn').value][1] : 'Nenhum');
}
function toggleEach(){
  var l = closedFields().filter(function(k){ return k !== 'cada'; });
  if (!$('repCadaTit').parentNode.classList.contains('fechado')) l.push('cada');
  try { localStorage.setItem(FIELDS_KEY, JSON.stringify(l)); } catch { /* sem localStorage */ }
  renderEvery();
}
$('repCadaTit').addEventListener('click', toggleEach);
$('repCadaTit').addEventListener('keydown', function(e){ if (e.key === 'Enter' || e.key === ' '){ e.preventDefault(); toggleEach(); } });
$('repCada').addEventListener('input', renderEvery);
$('repUnEsc').addEventListener('click', function(e){ var b = e.target.closest('button[data-v]'); if (b){ putRestockUnit(b.dataset.v); renderEvery(); } });
$('repBusca').addEventListener('input', function(){ setREPQ(this.value); renderRestock(); });
$('repAgrupar').addEventListener('click', function(e){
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
$('repApagar').addEventListener('click', function(){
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
  var box = $('repVarios');
  box.hidden = !RESTOCK_SEVERAL.length;
  box.dataset.sujo = RESTOCK_SEVERAL.map(function(x){ return x.nome; }).join('|');
  draw(chunks(RESTOCK_SEVERAL.map(function(x, i){
    return html`<div class="field rep-vario"><span class="rep-vario-n">${x.nome}</span><button type="button" class="hist-mais hist-tirar" data-rep-tira="${i}"
      aria-label="Tirar ${x.nome}" title="Tirar"><svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.X)}</svg></button></div>`;
  })), box);
  $('repNome').placeholder = RESTOCK_SEVERAL.length ? 'Mais um item (opcional)' : 'Ex.: Filtro de água, Ração 15 kg';
}
$('repVarios').addEventListener('click', function(e){
  var b = e.target.closest('[data-rep-tira]');
  if (!b) return;
  RESTOCK_SEVERAL.splice(Number(b.dataset.repTira), 1); renderSeveral();
  $('repNome').focus({preventScroll:true});
});
$('repFonte').addEventListener('change', function(){
  var v = this.value, i = v.indexOf('|'); if (i < 0) return;
  if (!RESTOCK_EDIT){
    var nomeV = v.slice(i + 1), sourceV = v.slice(0, i), before = RESTOCK_SEVERAL.length;
    var isListed = state.reposicao.some(function(r){ return norm(r.nome) === norm(nomeV); });
    if (isListed) toast('"' + nomeV + '" já está na reposição');
    else if (RESTOCK_SEVERAL.some(function(x){ return norm(x.nome) === norm(nomeV); })) toast('"' + nomeV + '" já está aqui');
    else { RESTOCK_SEVERAL.push({nome: cuts(nomeV, 120), origem: sourceV}); renderSeveral(); }
    if (before || isListed){ this.value = ''; return; }  // o A cada vem do primeiro escolhido; os outros vão com ele
    setREPSOURCE(sourceV);
  } else { $('repNome').value = v.slice(i + 1); setREPSOURCE(v.slice(0, i)); }
  if (RESTOCK_SOURCE === 'cronologia' && !RESTOCK_EDIT){ $('repCada').value = 30; putRestockUnit('dia'); }
  // Um consumível do InventarIA com a duração estimada: o A cada já vem com ela (7 dias = 1 semana, 30 = 1 mês)
  var nameF = v.slice(i + 1), src = RESTOCK_SOURCE === 'inventario' && !RESTOCK_EDIT ? restockSources().inventario.itens.filter(function(x){ return x.nome === nameF; })[0] : null;
  var d = src ? Math.round(Number(src.dias)) : 0;
  if (d > 0){
    var c = restockOfDays(d);
    $('repCada').value = c[0]; putRestockUnit(c[1]);
  }
  this.value = ''; renderEvery();
});
$('repNome').addEventListener('input', function(){  // o nome mudado à mão deixa de ser o do outro app
  var k = norm(this.value), f = restockSources();
  if (RESTOCK_SOURCE && !f[RESTOCK_SOURCE].itens.some(function(i){ return norm(i.nome) === k; })) setREPSOURCE('');
});
// Grava e deixa a janela aberta, limpa, com o A cada de antes; na janela do CorrerIA, avisa o adicionado
export var RESTOCK_OTHER = false, ADD_OTHER = false, OTHER_NOTICE = false;
export function setOTHERNOTICE(v) { return (OTHER_NOTICE = v); }
export function setADDOTHER(v) { return (ADD_OTHER = v); }
$('repOutro').addEventListener('click', function(){ RESTOCK_OTHER = true; if (RESTOCK_FORM.requestSubmit) RESTOCK_FORM.requestSubmit(); else $('repSalvar').click(); });
$('addOutro').addEventListener('click', function(){ ADD_OTHER = true; $('addForm').requestSubmit(); });
$('repForm').addEventListener('submit', function(e){
  e.preventDefault();
  var other = RESTOCK_OTHER && !RESTOCK_EDIT; RESTOCK_OTHER = false;
  var name = cuts($('repNome').value.replace(/\s+/g, ' ').trim(), 120), n = Math.round(Number(String($('repCada').value).replace(',', '.'))), unit = RESTOCK_UNIT[$('repUn').value] ? $('repUn').value : 'dia';
  if (!RESTOCK_EDIT && RESTOCK_SEVERAL.length){ saveSeveral(name, n, unit, other); return; }
  if (!name){ toast('Escreva o item.'); refuse($('repNome')); return; }
  if (!(n >= 1 && n <= 365)){ toast('A cada quanto? De 1 a 365.'); refuse($('repCada')); return; }
  var isEqual = state.reposicao.filter(function(r){ return norm(r.nome) === norm(name) && r.id !== RESTOCK_EDIT; })[0];
  if (isEqual){ toast('"' + isEqual.nome + '" já está na reposição'); return; }
  var r = RESTOCK_EDIT ? restockOf(RESTOCK_EDIT) : null;
  // O consumível do InventarIA com foto guarda o id dele (o `foto`), e a linha mostra a foto por ele, sem depender do nome
  var fi = RESTOCK_SOURCE === 'inventario' ? restockSources().inventario.itens.filter(function(i){ return i && i.foto && norm(i.nome) === norm(name); })[0] : null;
  if (r){ r.nome = name; r.cada = n; r.unidade = unit; if (RESTOCK_SOURCE) r.origem = RESTOCK_SOURCE; else delete r.origem; }
  else {
    if (state.reposicao.length >= 200){ toast('A reposição chegou a 200 itens.'); return; }
    r = {id:'r' + Date.now().toString(36) + Math.floor(Math.random() * 1296).toString(36), nome:name, cada:n, unidade:unit, desde:todaySP()};
    if (RESTOCK_SOURCE) r.origem = RESTOCK_SOURCE;
    state.reposicao.push(r);
  }
  if (fi) r.foto = String(fi.foto); else if (r.origem !== 'inventario') delete r.foto;
  var newItem = !RESTOCK_EDIT;
  if (other && DLG){
    restockOther(unit);
    save('Adicionado. Pode adicionar o próximo.');
    return;
  }
  onWrite(closeDialog);
  save(newItem ? '"' + name + '" volta ' + restockWhenTxt(r) : 'Salvo');
});
// Os vários da Nova reposição de uma vez (os que já estão na reposição ficam de fora, com o aviso)
function saveSeveral(writtenText, n, unit, other){
  if (!(n >= 1 && n <= 365)){ toast('A cada quanto? De 1 a 365.'); refuse($('repCada')); return; }
  var allItems = RESTOCK_SEVERAL.slice();
  if (writtenText && !allItems.some(function(x){ return norm(x.nome) === norm(writtenText); })) allItems.push({nome: writtenText, origem: ''});
  var newOnes = [], repeatedItems = [], f = restockSources();
  allItems.forEach(function(x){
    if (state.reposicao.some(function(r){ return norm(r.nome) === norm(x.nome); })){ repeatedItems.push(x.nome); return; }
    if (state.reposicao.length >= 200) return;
    var r = {id:'r' + Date.now().toString(36) + Math.floor(Math.random() * 1296).toString(36) + newOnes.length, nome:x.nome, cada:n, unidade:unit, desde:todaySP()};
    if (x.origem) r.origem = x.origem;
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
    var each = $('repCada').value;
    restockEdit(null); setREPSOURCE('');
    $('repCada').value = each; putRestockUnit(unit); renderEvery();
    if (DLG) DLG.foto = photoJn();
  });
}
