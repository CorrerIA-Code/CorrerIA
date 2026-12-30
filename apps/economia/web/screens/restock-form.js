/* A janela de uma reposição. */
import { toast } from "../api/server.js";
import { REP_UN } from "../components/custom-field.js";
import { IC_PICK } from "../components/icons.js";
import { SUG_FONTES, sugFechar } from "../components/suggestions.js";
import { bIc } from "../components/title-icons.js";
import { JN, abreJanela, fechaJanela, fotoJn } from "../components/window.js";
import { $ } from "../core/boot.js";
import { aoGravar } from "../core/new-from-correria.js";
import { salvar } from "../core/save.js";
import { cap, estado, ui } from "../core/state.js";
import { salvarUI } from "../core/theme.js";
import { corta, hojeSP, norm } from "../helpers/format.js";
import * as icons from "../shared/icon-set.js";
import { desenhar, desenhoSvg, html, pedacos } from "../shared/lit.js";
import { recusar } from "../shared/refuse-field.js";
import { gratisDe, htmlGratis } from "./benefits.js";
import { escolhasHtml } from "./compare.js";
import { ordemHist } from "./history.js";
import { altoFechado, setSELL_DESFAZ, toastDesfazer } from "./list.js";
import { REP_EDIT, REP_ORIGEM, pintaReposicao, repDe, repDeDias, repFontes, repQuandoTxt, setREP_EDIT, setREP_ORIGEM, setREP_Q } from "./restock.js";

export function repEditar(r){
  setREP_EDIT(r ? r.id : null); setREP_ORIGEM(r && r.origem ? r.origem : '');
  REP_VARIOS = []; pintaVarios();
  $('repNome').value = r ? r.nome : ''; $('repCada').value = r ? r.cada : 30; poeRepUn(r ? r.unidade : 'dia');
  // A Nova reposição com o Adicionar; a que já existe, com o Salvar
  desenhar(pedacos([bIc(r ? 'check' : 'plus'), r ? 'Salvar' : 'Adicionar']), $('repSalvar'));
  $('repApagar').hidden = !r;
  $('repOutro').hidden = !!r;  // Só na nova
  var g = r && gratisDe(r.nome);
  $('repGratis').hidden = !g; desenhar(g ? htmlGratis(g, 'ghost big') : '', $('repGratis'));
  pintaReposicao(); pintaCada();
}
// A Nova reposição e o toque num item abrem o formulário na janela da família; o formulário é sempre o mesmo, que volta para o lugar dele (fechado)
// quando a janela fecha
var REP_FORM = $('repForm');
export function abreRep(r){
  repEditar(r);
  abreJanela(r ? 'Editar reposição' : 'Nova reposição', 'menu-reposicao', REP_FORM, null, true);
  JN.aoFechar = function(){ sugFechar(); $('repFormCasa').appendChild(REP_FORM); repEditar(null); };
  JN.foto = fotoJn(); JN.salvar = function(){ REP_FORM.requestSubmit ? REP_FORM.requestSubmit() : $('repSalvar').click(); };
  if (!r) $('repNome').focus({preventScroll:true});
}
// Dias, semanas ou meses; o escolhido fica no campo escondido
function poeRepUn(u){
  $('repUn').value = u;
  desenhar(escolhasHtml(Object.keys(REP_UN).map(function(k){ return [k, cap(REP_UN[k][1]), IC_PICK.cal]; }), $('repUn').value), $('repUnEsc'));
}
// o A cada fecha pelo título (o aparelho lembra); fechado, «· 30 dias» ao lado
export var CAMPOS_KEY = 'economia.campos';
export function camposFechados(){ try { return JSON.parse(localStorage.getItem(CAMPOS_KEY) || '[]'); } catch { return []; } }
function pintaCada(){
  var f = camposFechados().indexOf('cada') >= 0, n = String($('repCada').value).trim();
  $('repCadaTit').parentNode.classList.toggle('fechado', f);
  $('repCadaTit').setAttribute('aria-expanded', f ? 'false' : 'true');
  $('repCadaVal').textContent = '· ' + (n ? n + ' ' + REP_UN[$('repUn').value][1] : 'Nenhum');
}
function alternaCada(){
  var l = camposFechados().filter(function(k){ return k !== 'cada'; });
  if (!$('repCadaTit').parentNode.classList.contains('fechado')) l.push('cada');
  try { localStorage.setItem(CAMPOS_KEY, JSON.stringify(l)); } catch { /* sem localStorage */ }
  pintaCada();
}
$('repCadaTit').addEventListener('click', alternaCada);
$('repCadaTit').addEventListener('keydown', function(e){ if (e.key === 'Enter' || e.key === ' '){ e.preventDefault(); alternaCada(); } });
$('repCada').addEventListener('input', pintaCada);
$('repUnEsc').addEventListener('click', function(e){ var b = e.target.closest('button[data-v]'); if (b){ poeRepUn(b.dataset.v); pintaCada(); } });
$('repBusca').addEventListener('input', function(){ setREP_Q(this.value); pintaReposicao(); });
$('repAgrupar').addEventListener('click', function(e){
  var b = e.target.closest('[data-rep-agrupar]');
  if (e.target.closest('[data-rep-agrupar-dobra]')) ui.repAgruparFechado = !altoFechado('repAgruparFechado');
  else if (b) ui.repAgrupar = b.dataset.repAgrupar;
  else return;
  salvarUI(); pintaReposicao();
});
// o Apagar da janela e o de cada linha: sai na hora, com o Desfazer
export function repApaga(x){
  if (!x) return;
  setSELL_DESFAZ(JSON.stringify({lista:estado.lista, historico:estado.historico, listas:estado.listas, reposicao:estado.reposicao}));
  estado.reposicao = estado.reposicao.filter(function(r){ return r !== x; });
  salvar(false); pintaReposicao();
  toastDesfazer('"' + x.nome + '" saiu da reposição');
}
$('repApagar').addEventListener('click', function(){
  var x = REP_EDIT ? repDe(REP_EDIT) : null; if (!x) return;
  fechaJanela(); repApaga(x);
});
SUG_FONTES.repor = function(inp){  // o que já passou pela lista e o que os outros apps têm, menos o que já está na Reposição
  var q = norm(inp.value), tem = {}, f = repFontes();
  if (q.length < 2) return [];
  estado.reposicao.forEach(function(r){ tem[norm(r.nome)] = true; });
  return estado.lista.map(function(i){ return i.produto; }).concat(ordemHist().map(function(x){ return x.produto; }))
    .concat(f.cronologia.itens.concat(f.inventario.itens).map(function(i){ return i.nome; })).filter(function(v){ return v && !tem[norm(v)]; });
};
// Na Nova reposição, cada escolhido vira uma linha em cima do campo (o X tira); o Adicionar grava todos, e o que estiver escrito, com o mesmo A cada
var REP_VARIOS = [];
function pintaVarios(){
  var box = $('repVarios');
  box.hidden = !REP_VARIOS.length;
  box.dataset.sujo = REP_VARIOS.map(function(x){ return x.nome; }).join('|');
  desenhar(pedacos(REP_VARIOS.map(function(x, i){
    return html`<div class="field rep-vario"><span class="rep-vario-n">${x.nome}</span><button type="button" class="hist-mais hist-tirar" data-rep-tira="${i}"
      aria-label="Tirar ${x.nome}" title="Tirar"><svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.X)}</svg></button></div>`;
  })), box);
  $('repNome').placeholder = REP_VARIOS.length ? 'Mais um item (opcional)' : 'Ex.: Filtro de água, Ração 15 kg';
}
$('repVarios').addEventListener('click', function(e){
  var b = e.target.closest('[data-rep-tira]');
  if (!b) return;
  REP_VARIOS.splice(Number(b.dataset.repTira), 1); pintaVarios();
  $('repNome').focus({preventScroll:true});
});
$('repFonte').addEventListener('change', function(){
  var v = this.value, i = v.indexOf('|'); if (i < 0) return;
  if (!REP_EDIT){
    var nomeV = v.slice(i + 1), origemV = v.slice(0, i), antes = REP_VARIOS.length;
    var jaNa = estado.reposicao.some(function(r){ return norm(r.nome) === norm(nomeV); });
    if (jaNa) toast('"' + nomeV + '" já está na reposição');
    else if (REP_VARIOS.some(function(x){ return norm(x.nome) === norm(nomeV); })) toast('"' + nomeV + '" já está aqui');
    else { REP_VARIOS.push({nome: corta(nomeV, 120), origem: origemV}); pintaVarios(); }
    if (antes || jaNa){ this.value = ''; return; }  // o A cada vem do primeiro escolhido; os outros vão com ele
    setREP_ORIGEM(origemV);
  } else { $('repNome').value = v.slice(i + 1); setREP_ORIGEM(v.slice(0, i)); }
  if (REP_ORIGEM === 'cronologia' && !REP_EDIT){ $('repCada').value = 30; poeRepUn('dia'); }
  // Um consumível do InventarIA com a duração estimada: o A cada já vem com ela (7 dias = 1 semana, 30 = 1 mês)
  var nomeF = v.slice(i + 1), src = REP_ORIGEM === 'inventario' && !REP_EDIT ? repFontes().inventario.itens.filter(function(x){ return x.nome === nomeF; })[0] : null;
  var d = src ? Math.round(Number(src.dias)) : 0;
  if (d > 0){
    var c = repDeDias(d);
    $('repCada').value = c[0]; poeRepUn(c[1]);
  }
  this.value = ''; pintaCada();
});
$('repNome').addEventListener('input', function(){  // o nome mudado à mão deixa de ser o do outro app
  var k = norm(this.value), f = repFontes();
  if (REP_ORIGEM && !f[REP_ORIGEM].itens.some(function(i){ return norm(i.nome) === k; })) setREP_ORIGEM('');
});
// Grava e deixa a janela aberta, limpa, com o A cada de antes; na janela do CorrerIA, avisa o adicionado
export var REP_OUTRO = false, ADD_OUTRO = false, OUTRO_AVISO = false;
export function setOUTRO_AVISO(v) { return (OUTRO_AVISO = v); }
export function setADD_OUTRO(v) { return (ADD_OUTRO = v); }
$('repOutro').addEventListener('click', function(){ REP_OUTRO = true; if (REP_FORM.requestSubmit) REP_FORM.requestSubmit(); else $('repSalvar').click(); });
$('addOutro').addEventListener('click', function(){ ADD_OUTRO = true; $('addForm').requestSubmit(); });
$('repForm').addEventListener('submit', function(e){
  e.preventDefault();
  var outro = REP_OUTRO && !REP_EDIT; REP_OUTRO = false;
  var nome = corta($('repNome').value.replace(/\s+/g, ' ').trim(), 120), n = Math.round(Number(String($('repCada').value).replace(',', '.'))), un = REP_UN[$('repUn').value] ? $('repUn').value : 'dia';
  if (!REP_EDIT && REP_VARIOS.length){ salvarVarios(nome, n, un, outro); return; }
  if (!nome){ toast('Escreva o item.'); recusar($('repNome')); return; }
  if (!(n >= 1 && n <= 365)){ toast('A cada quanto? De 1 a 365.'); recusar($('repCada')); return; }
  var igual = estado.reposicao.filter(function(r){ return norm(r.nome) === norm(nome) && r.id !== REP_EDIT; })[0];
  if (igual){ toast('"' + igual.nome + '" já está na reposição'); return; }
  var r = REP_EDIT ? repDe(REP_EDIT) : null;
  // O consumível do InventarIA com foto guarda o id dele (o `foto`), e a linha mostra a foto por ele, sem depender do nome
  var fi = REP_ORIGEM === 'inventario' ? repFontes().inventario.itens.filter(function(i){ return i && i.foto && norm(i.nome) === norm(nome); })[0] : null;
  if (r){ r.nome = nome; r.cada = n; r.unidade = un; if (REP_ORIGEM) r.origem = REP_ORIGEM; else delete r.origem; }
  else {
    if (estado.reposicao.length >= 200){ toast('A reposição chegou a 200 itens.'); return; }
    r = {id:'r' + Date.now().toString(36) + Math.floor(Math.random() * 1296).toString(36), nome:nome, cada:n, unidade:un, desde:hojeSP()};
    if (REP_ORIGEM) r.origem = REP_ORIGEM;
    estado.reposicao.push(r);
  }
  if (fi) r.foto = String(fi.foto); else if (r.origem !== 'inventario') delete r.foto;
  var novo = !REP_EDIT;
  if (outro && JN){
    repOutro(un);
    salvar('Adicionado. Pode adicionar o próximo.');
    return;
  }
  aoGravar(fechaJanela);
  salvar(novo ? '"' + nome + '" volta ' + repQuandoTxt(r) : 'Salvo');
});
// Os vários da Nova reposição de uma vez (os que já estão na reposição ficam de fora, com o aviso)
function salvarVarios(escrito, n, un, outro){
  if (!(n >= 1 && n <= 365)){ toast('A cada quanto? De 1 a 365.'); recusar($('repCada')); return; }
  var todos = REP_VARIOS.slice();
  if (escrito && !todos.some(function(x){ return norm(x.nome) === norm(escrito); })) todos.push({nome: escrito, origem: ''});
  var novos = [], repetidos = [], f = repFontes();
  todos.forEach(function(x){
    if (estado.reposicao.some(function(r){ return norm(r.nome) === norm(x.nome); })){ repetidos.push(x.nome); return; }
    if (estado.reposicao.length >= 200) return;
    var r = {id:'r' + Date.now().toString(36) + Math.floor(Math.random() * 1296).toString(36) + novos.length, nome:x.nome, cada:n, unidade:un, desde:hojeSP()};
    if (x.origem) r.origem = x.origem;
    var fi = x.origem === 'inventario' ? f.inventario.itens.filter(function(i){ return i && i.foto && norm(i.nome) === norm(x.nome); })[0] : null;
    if (fi) r.foto = String(fi.foto);
    estado.reposicao.push(r); novos.push(r);
  });
  if (!novos.length){ toast(repetidos.length ? 'Esses itens já estão na reposição.' : 'A reposição chegou a 200 itens.'); return; }
  var msg = novos.length === 1 ? '"' + novos[0].nome + '" volta ' + repQuandoTxt(novos[0]) : novos.length + ' itens adicionados';
  if (repetidos.length) msg += ' (' + repetidos.length + (repetidos.length === 1 ? ' já estava' : ' já estavam') + ' na reposição)';
  if (outro && JN){
    repOutro(un);
    salvar(msg + '. Pode adicionar o próximo.');
    return;
  }
  aoGravar(fechaJanela);
  salvar(msg);
}
function repOutro(un){  // a janela limpa para o próximo, com o A cada de antes
  OUTRO_AVISO = true;
  aoGravar(function(){
    var cada = $('repCada').value;
    repEditar(null); setREP_ORIGEM('');
    $('repCada').value = cada; poeRepUn(un); pintaCada();
    if (JN) JN.foto = fotoJn();
  });
}
