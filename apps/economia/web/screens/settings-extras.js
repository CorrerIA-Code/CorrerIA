/* Configurações › Opções: as receitas, o limite, as fotos, a alergia e os genéricos. */
import { buscaPreco } from "../api/search.js";
import { erroMsg, semHA, toast, toastSozinho } from "../api/server.js";
import { icPick } from "../components/icons.js";
import { ICO_AVISO, abreMarcas } from "../components/nav.js";
import { mudaLista } from "../components/selection.js";
import { T_IC } from "../components/title-icons.js";
import { JN } from "../components/window.js";
import { $, arr, brl } from "../core/boot.js";
import { ofDe } from "../core/navigation.js";
import { depoisDeGravar, salvar } from "../core/save.js";
import { D, MODO, estado } from "../core/state.js";
import { dataAno, hojeSP, norm } from "../helpers/format.js";
import { desenhar, emTexto, html, juntar, pedacos, travar } from "../shared/lit.js";
import { reduz } from "./list-photo.js";
import { pintaLista } from "./list.js";
import { juntaE } from "./lists.js";
import { REP_FOTO_FALHOU } from "./restock.js";
import { COMPRA, pintaRoteiro } from "./route.js";
import { renderPurchaseRows } from "./shopping.js";

// Opções › Lista de compras › Receitas do MemorIA: os ingredientes de uma folha de lá vêm para a lista
$('opReceitas').addEventListener('change', function(){
  estado.repor.memoria = this.checked;
  salvar('Receitas do MemorIA' + (this.checked ? ': ligado' : ': desligado'));
});
/* =====: o Limite por mês da categoria do mercado, que o GerencIA diz por /api/limite. A chave e a categoria ficam em Opções › Lista de
   compras; no Roteiro, embaixo do total, quanto sobra e se a compra cabe. Não cabe: o que dá para deixar para depois, a começar pelo que
   ainda dura mais. ===== */
var LIM = null, LIM_T = 0, LIM_PEDINDO = false;
export function limiteDe(){
  if (MODO === 'addon') return LIM;
  var h = hojeSP().split('-').map(Number), cs = [{nome:'Mercado', gasto:520, limite:800}, {nome:'Restaurante', gasto:180, limite:300}];  // o exemplo
  return Object.assign({tem:true, ligado:true, aviso:'', ate:new Date(Date.UTC(h[0], h[1], 0)).toISOString().slice(0, 10), categorias:cs.map(function(c){ return c.nome; })},
    cs.filter(function(c){ return c.nome === estado.repor.limite_cat; })[0] || cs[0]);
}
export function pedeLimite(ja){
  if (MODO !== 'addon' || LIM_PEDINDO || !ja && LIM && Date.now() - LIM_T < 60000) return;
  LIM_PEDINDO = true;
  fetch('api/limite', {cache:'no-store', priority:'low'}).then(function(r){ return r.json(); }).then(function(j){
    var antes = JSON.stringify(LIM);
    LIM_PEDINDO = false; LIM_T = Date.now(); LIM = j && typeof j === 'object' ? j : {};
    if (JSON.stringify(LIM) !== antes){ pintaLimiteOp(); if (!JN) pintaRoteiro(); }
  }).catch(function(){ LIM_PEDINDO = false; LIM_T = Date.now(); LIM = LIM || {}; });
}
export function pintaLimiteOp(){
  var on = estado.repor.limite, l = on && limiteDe() || {}, cs = arr(l.categorias), bom = on && l.limite > 0;
  $('opLimite').checked = on;
  $('opLimiteSt').textContent = !on ? 'O Roteiro diz se a compra cabe no Limite por mês do GerencIA.' : l.aviso ? l.aviso
    : bom ? l.nome + ': ' + brl.format(l.gasto) + ' de ' + brl.format(l.limite) + ' neste mês.' : '';
  $('opLimiteSt').className = 'ia-st' + (bom ? ' ok' : on && l.aviso ? ' erro' : '');
  $('opLimiteG').hidden = !on || !cs.length;
  desenhar(pedacos(cs.map(function(c){ return html`<button type="button" class="pick" data-v="${c}" aria-pressed="${c === l.nome}">${icPick(T_IC.tag)}<span>${c}</span></button>`; })), $('opLimiteCat'));
}
$('opLimite').addEventListener('change', function(){
  estado.repor.limite = this.checked; LIM = null;
  var p = salvar('Limite do mercado' + (this.checked ? ': ligado' : ': desligado'));
  pintaLimiteOp(); pintaRoteiro();
  if (this.checked && p && p.then) p.then(function(){ pedeLimite(true); });  // o servidor só lê o GerencIA com a chave já gravada
});
$('opLimiteCat').addEventListener('click', function(e){
  var b = e.target.closest('.pick'); if (!b || b.dataset.v === (limiteDe() || {}).nome) return;
  estado.repor.limite_cat = b.dataset.v;
  var p = salvar();
  if (MODO !== 'addon'){ pintaLimiteOp(); pintaRoteiro(); } else if (p && p.then) p.then(function(){ pedeLimite(true); });
});
/* =====: cada item da lista que já existe no InventarIA diz quantos há e em que cômodo, com o Tirar da lista. O servidor compara os nomes
   (at_home_rules.py) e guarda a resposta de lá por 5 minutos. ===== */
export var CASA = null, CASA_T = 0, CASA_PEDINDO = false, CASA_NOMES = '', CASA_ESPERA = false, CASA_DITOS = {};
export function casaDe(nome){
  if (!estado.repor.casa) return null;
  if (MODO !== 'addon') return norm(nome) === 'detergente 500 ml' ? {txt:'Tem 2, na Lavanderia', quais:''} : null;  // o exemplo
  return CASA && CASA.itens[nome] || null;
}
export function pedeCasa(ja){
  if (MODO !== 'addon' || !estado.repor.casa || CASA_PEDINDO) return;
  var nomes = estado.lista.map(function(i){ return i.produto; }), k = JSON.stringify(nomes);
  if (!ja && CASA && k === CASA_NOMES && Date.now() - CASA_T < 300000) return;
  CASA_PEDINDO = true;
  fetch('api/em-casa', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({nomes:nomes})}).then(function(r){ return r.json(); }).then(function(j){
    var antes = CASA && CASA.itens, velhos = CASA_NOMES ? JSON.parse(CASA_NOMES) : [];
    CASA_PEDINDO = false; CASA_T = Date.now(); CASA_NOMES = k;
    CASA = {tem:!!(j && j.tem), aviso:j && j.aviso || '', total:j && j.total || 0, itens:j && j.itens && typeof j.itens === 'object' ? j.itens : {}};
    pintaCasaOp();
    if (JSON.stringify(antes) !== JSON.stringify(CASA.itens)) pintaLista();
    // o que acabou de entrar na lista e já existe em casa: dito na hora
    var novo = antes && nomes.filter(function(n){ return velhos.indexOf(n) < 0 && CASA.itens[n] && !CASA_DITOS[n]; });
    nomes.forEach(function(n){ CASA_DITOS[n] = true; });  // uma vez só: o Desfazer do Tirar da lista não avisa de novo
    if (novo && novo.length === 1) toastSozinho(novo[0] + ': ' + CASA.itens[novo[0]].txt.charAt(0).toLowerCase() + CASA.itens[novo[0]].txt.slice(1) + '.');
    if (JSON.stringify(estado.lista.map(function(i){ return i.produto; })) !== k) pedeCasa();
  }).catch(function(){ CASA_PEDINDO = false; CASA_T = Date.now(); CASA_NOMES = k; CASA = CASA || {tem:true, aviso:'', total:0, itens:{}}; });
}
export function linhaCasa(x, aberta){
  var c = casaDe(x.it.produto);
  return !c ? '' : html`<p class="i-esc-nota i-casa">${c.txt + (c.quais ? ' (' + c.quais + ')' : '')}. <button type="button" class="link" data-rm="${x.i}">${aberta ? 'Tirar desta lista' : 'Tirar da lista'}</button></p>`;
}
export function pintaCasaOp(){
  var on = estado.repor.casa, c = MODO !== 'addon' ? {tem:true, aviso:'', total:128} : CASA, st = $('opCasaSt');
  $('opCasa').checked = on;
  st.textContent = !on ? 'A lista mostra o que a casa já tem, pelo InventarIA.' : !c ? '' : c.aviso || (c.total ? c.total.toLocaleString('pt-BR') + (c.total > 1 ? ' itens' : ' item') + ' no InventarIA.' : 'Nenhum item no InventarIA.');
  st.className = 'ia-st' + (on && c ? (c.aviso ? ' erro' : c.total ? ' ok' : '') : '');
}
$('opCasa').addEventListener('change', function(){
  estado.repor.casa = this.checked; CASA = null; CASA_NOMES = ''; CASA_ESPERA = this.checked;  // a pergunta, só depois de gravar a chave
  var p = salvar('Já tem em casa' + (this.checked ? ': ligado' : ': desligado'));
  pintaCasaOp(); pintaLista();
  if (this.checked && p && p.then) p.then(function(){ CASA_ESPERA = false; pedeCasa(true); });
});
/* =====: na lista e no Comprar agora, a foto do que foi comprado por último (o consumível do InventarIA) com o preço pago; num item novo, a que a
   pessoa põe (fica em /data/fotos-item e ganha da outra) ===== */
export var FOTOS = null, FOTOS_T = 0, FOTOS_PEDINDO = false, FOTOS_K = '', FOTOS_ESPERA = false, FOTO_PARA = null, NOVA_FOTO = '', FOTO_VAI = null;
export function setNOVA_FOTO(v) { return (NOVA_FOTO = v); }
var IC_CAMERA = html`<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M23 19a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4l2-3h6l2 3h4a2 2 0 0 1 2 2z"/><circle cx="12" cy="13" r="4"/></svg>`;
// {id, src, tit, sub} do item, ou null
export function fotoDe(it){
  if (!it || !estado.repor.fotos) return null;
  var f = FOTOS && FOTOS.itens[it.produto] || {}, minha = it.foto && !REP_FOTO_FALHOU['i:' + it.foto];
  if (!minha && (!f.foto || REP_FOTO_FALHOU[f.foto])) return null;
  return {id:minha ? 'i:' + it.foto : f.foto, src:minha ? 'api/foto-item?id=' + it.foto : 'api/reposicao/foto?id=' + encodeURIComponent(f.foto), tit:minha ? it.produto : f.nome || it.produto,
    sub:f.preco ? 'Última compra: ' + [brl.format(f.preco), f.loja, dataAno(f.dia)].filter(Boolean).join(' · ') : ''};
}
export function verFoto(f){ return {'data-ver-foto':f.src, 'data-ver-tit':f.tit, 'data-ver-sub':f.sub || '', 'aria-label':'Ver foto de ' + f.tit, title:'Ver foto maior'}; }
export function pedeFotos(ja){
  if (MODO !== 'addon' || !estado.repor.fotos || FOTOS_PEDINDO) return;
  var nomes = estado.lista.map(function(i){ return i.produto; }), k = JSON.stringify(nomes);
  if (!ja && FOTOS && k === FOTOS_K && Date.now() - FOTOS_T < 300000) return;
  FOTOS_PEDINDO = true;
  fetch('api/fotos-da-lista', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({nomes:nomes})}).then(function(r){ if (!r.ok) throw r; return r.json(); }).then(function(j){
    var antes = JSON.stringify(FOTOS && FOTOS.itens);
    FOTOS_PEDINDO = false; FOTOS_T = Date.now(); FOTOS_K = k; FOTOS = Object.assign({itens:{}}, j);
    pintaFotosOp();
    if (antes !== JSON.stringify(FOTOS.itens)) pintaLista();
    if (JSON.stringify(estado.lista.map(function(i){ return i.produto; })) !== k) pedeFotos();
  }).catch(function(){ FOTOS_PEDINDO = false; FOTOS_T = Date.now(); FOTOS_K = k; FOTOS = FOTOS || {tem:true, aviso:'', total:0, itens:{}}; });
}
export function pintaFotosOp(){
  var on = estado.repor.fotos, c = MODO !== 'addon' ? {tem:true, aviso:'', total:14} : FOTOS, st = $('opFotosSt');
  $('opFotos').checked = on;
  st.textContent = !on ? 'A lista e o Comprar agora mostram a foto e o preço da última compra.' : !c ? '' : c.aviso || (c.total ? c.total.toLocaleString('pt-BR') + (c.total > 1 ? ' consumíveis' : ' consumível') + ' com foto no InventarIA. ' : '') + 'Num item sem foto, ponha a sua nas Ações.';
  st.className = 'ia-st' + (on && c ? (c.aviso ? ' erro' : ' ok') : '');
  $('addFoto').hidden = !on || MODO !== 'addon';
}
$('opFotos').addEventListener('change', function(){
  estado.repor.fotos = this.checked; FOTOS = null; FOTOS_K = ''; FOTOS_ESPERA = this.checked;  // a pergunta, só depois de gravar a chave
  var p = salvar('Foto do que vocês compram' + (this.checked ? ': ligado' : ': desligado'));
  pintaFotosOp(); pintaLista();
  if (this.checked && p && p.then) p.then(function(){ FOTOS_ESPERA = false; pedeFotos(true); });
});
document.addEventListener('error', function(e){  // a foto do Comprar agora que não abre: fica o desenho do item
  var im = e.target, b = im && im.closest && im.closest('.cp-foto'); if (!b || !COMPRA) return;
  REP_FOTO_FALHOU[im.dataset.foto] = true;
  delete COMPRA.fotos[b.parentNode.querySelector('.cp-l').dataset.cp]; renderPurchaseRows();
}, true);
// o botão que põe também tira
export function botaoFoto(x){
  return !estado.repor.fotos ? '' : x.it.foto ? html`<button type="button" class="ghost big ic-btn" data-tira-foto="${x.i}">${IC_CAMERA}Tirar a foto</button>`
    : html`<button type="button" class="ghost big ic-btn" data-por-foto="${x.it.produto}">${IC_CAMERA}Pôr foto</button>`;
}
function mandaFoto(f){  // a página manda pequena: 900 px no lado maior
  return reduz(f, 900, 0.78).catch(function(){ throw Error('Não consegui abrir essa foto. Tente outra.'); }).then(function(d){
    return fetch('api/foto-item', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({foto:d})}).catch(function(){ throw Error(semHA()); });
  }).then(function(r){ return r.json().catch(function(){ return {}; }); }).then(function(j){ if (!j.id) throw Error(j.erro || semHA()); return j.id; });
}
document.addEventListener('click', function(e){
  var b = e.target.closest('[data-por-foto], [data-tira-foto]'); if (!b) return;
  if (b.dataset.tiraFoto != null){
    var it = estado.lista[+b.dataset.tiraFoto]; if (!it) return;
    mudaLista(function(){ delete it.foto; return 'Foto tirada de ' + it.produto; }); return;
  }
  if (MODO !== 'addon'){ toast('No Home Assistant, a foto do item entra por aqui.'); return; }
  FOTO_PARA = b.dataset.porFoto; $('itemFotoArq').value = ''; $('itemFotoArq').click();
});
$('itemFotoArq').addEventListener('change', function(){
  var f = this.files && this.files[0], para = FOTO_PARA; if (!f || para == null) return;
  if (!para){  // a janela Novo item
    travar($('novaFotoBt'));
    FOTO_VAI = mandaFoto(f).then(function(id){ NOVA_FOTO = id; }, function(er){ toast(er.message); }).then(function(){ FOTO_VAI = null; $('novaFotoBt').disabled = false; pintaNovaFoto(); });
    return;
  }
  mandaFoto(f).then(function(id){
    var it = estado.lista.filter(function(i){ return i.produto === para; })[0];
    if (it) mudaLista(function(){ it.foto = id; return 'Foto em ' + it.produto; });
  }).catch(function(er){ toast(er.message); });
});
export function pintaNovaFoto(){
  var v = $('novaFotoVe');
  v.hidden = !NOVA_FOTO;
  desenhar(NOVA_FOTO ? html`<div class="foto-th"><img src="api/foto-item?id=${NOVA_FOTO}" alt="A foto do item"><button type="button" class="foto-rm" aria-label="Tirar a foto">×</button></div>` : '', v);
  $('novaFotoBt').querySelector('span').textContent = NOVA_FOTO ? 'Trocar a foto' : 'Escolher foto';
  $('addFoto').querySelector('.fl-val').textContent = NOVA_FOTO ? '· 1 foto' : '· Nenhuma';
}
$('novaFotoVe').addEventListener('click', function(e){ if (e.target.closest('.foto-rm')){ NOVA_FOTO = ''; pintaNovaFoto(); } });
/* =====: cada item que alguém da casa não pode comer, pelas Alergias da pessoa no CronologIA. O nome diz o que é («Leite»), e o código de barras, o
   que a base aberta sabe (allergy_rules.py). Sem saber: «Leia o rótulo». ===== */
export var ALERG = null, ALERG_T = 0, ALERG_PEDINDO = false, ALERG_K = '', ALERG_ESPERA = false, ALERG_DITOS = {};
function alergiaDe(nome){
  if (!estado.repor.alergia) return null;
  if (MODO !== 'addon') return /^(leite|iogurte|queijo)/.test(norm(nome)) ? {txt:'Tem leite: Davi não pode.', curto:'Tem leite', tipo:'tem'} : null;  // o exemplo
  return ALERG && ALERG.itens[nome] || null;
}
function alergiaItens(){ return estado.lista.map(function(i){ return {produto:i.produto, ean:i.ean, setor:i.setor}; }); }
export function pedeAlergia(ja){
  if (MODO !== 'addon' || !estado.repor.alergia || ALERG_PEDINDO) return;
  var itens = alergiaItens(), k = JSON.stringify(itens);
  if (!ja && ALERG && k === ALERG_K && Date.now() - ALERG_T < 300000) return;
  ALERG_PEDINDO = true;
  fetch('api/alergias', {method:'POST', headers:{'Content-Type':'application/json'}, body:k.length > 2 ? '{"itens":' + k + '}' : '{"itens":[]}'}).then(function(r){ return r.json(); }).then(function(j){
    var antes = ALERG && ALERG.itens, velhos = ALERG_K ? JSON.parse(ALERG_K).map(function(i){ return i.produto; }) : [];
    ALERG_PEDINDO = false; ALERG_T = Date.now(); ALERG_K = k;
    ALERG = {aviso:j && j.aviso || '', pessoas:arr(j && j.pessoas), itens:j && j.itens && typeof j.itens === 'object' ? j.itens : {}};
    pintaAlergiaOp();
    if (JSON.stringify(antes) !== JSON.stringify(ALERG.itens)) pintaLista();
    // o que acabou de entrar na lista: dito na hora, uma vez só
    var nomes = itens.map(function(i){ return i.produto; });
    var novo = antes && nomes.filter(function(n){ return velhos.indexOf(n) < 0 && ALERG.itens[n] && ALERG.itens[n].tipo !== 'rotulo' && !ALERG_DITOS[n]; });
    nomes.forEach(function(n){ ALERG_DITOS[n] = true; });
    if (novo && novo.length === 1){ var dito = ALERG.itens[novo[0]].txt; depoisDeGravar(function(){ toastSozinho(novo[0] + ': ' + dito.charAt(0).toLowerCase() + dito.slice(1)); }); }
    if (j && j.falta > 0 || JSON.stringify(alergiaItens()) !== k) pedeAlergia(true);
  }).catch(function(){ ALERG_PEDINDO = false; ALERG_T = Date.now(); ALERG_K = k; ALERG = ALERG || {aviso:'', pessoas:[], itens:{}}; });
}
export function linhaAlergia(x){
  var a = alergiaDe(x.it.produto);
  return a ? html`<p class="i-esc-nota i-alergia${a.tipo === 'tem' ? ' tem' : ''}">${ICO_AVISO}<span>${a.txt}</span></p>` : '';
}
export function chipAlergia(nome){
  var a = alergiaDe(nome);
  return a ? html` <span class="chip alerg${a.tipo === 'tem' ? ' tem' : ''}">${a.curto}</span>` : '';
}
export function pintaAlergiaOp(){
  var on = estado.repor.alergia, c = MODO !== 'addon' ? {aviso:'', pessoas:['Davi']} : ALERG, st = $('opAlergiaSt');
  $('opAlergia').checked = on;
  st.textContent = !on ? 'A lista avisa quando alguém não pode comer o produto.' : !c ? '' : c.aviso || (c.pessoas.length ? 'De ' + juntaE(c.pessoas) + '. Um item sem aviso não está liberado: leia o rótulo.' : '');
  st.className = 'ia-st' + (on && c ? (c.aviso ? ' erro' : c.pessoas.length ? ' ok' : '') : '');
}
$('opAlergia').addEventListener('change', function(){
  estado.repor.alergia = this.checked; ALERG = null; ALERG_K = ''; ALERG_ESPERA = this.checked;  // a pergunta, só depois de gravar a chave
  var p = salvar('Alergias da família' + (this.checked ? ': ligado' : ': desligado'));
  pintaAlergiaOp(); pintaLista();
  if (this.checked && p && p.then) p.then(function(){ ALERG_ESPERA = false; pedeAlergia(true); });
});
/* =====: embaixo do remédio, quantos genéricos há com a mesma substância e dose, o mais barato que as farmácias já mostraram e o preço máximo por
   lei do estado da casa. A conta é do servidor (cmed.py, a tabela da Anvisa); o preço acima do máximo fica vermelho. Trocar é da pessoa: o Procurar
   genéricos abre a janela das marcas com o nome do genérico. ===== */
export var GEN = null, GEN_T = 0, GEN_PEDINDO = false, GEN_K = '', GEN_ESPERA = false, GEN_RELOGIO = null;
export var GEN_RECEITA = 'Com receita, a troca é com o farmacêutico ou o médico.';
function genericoDe(nome){
  if (!estado.repor.generico) return null;
  if (MODO !== 'addon') return /\d ?mg\b/.test(nome) ? {genericos:6, receita:true, maximo:38.2, quantos:'', acima:[], acima_nomes:[], mais_barato:null, busca:nome} : null;  // o exemplo
  return GEN && GEN.itens[nome] || null;
}
function genChave(){ return JSON.stringify([alergiaItens(), D ? ofDe() : '']); }
export function pedeGenericos(ja, deNovo){
  if (MODO !== 'addon' || !estado.repor.generico || GEN_PEDINDO) return;
  var k = genChave();
  if (!ja && GEN && k === GEN_K && Date.now() - GEN_T < 300000) return;
  GEN_PEDINDO = true; clearTimeout(GEN_RELOGIO);
  fetch('api/genericos', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({itens:alergiaItens(), de_novo:!!deNovo})}).then(function(r){ return r.json(); }).then(function(j){
    var antes = GEN && JSON.stringify(GEN.itens);
    GEN_PEDINDO = false; GEN_T = Date.now(); GEN_K = k;
    GEN = {aviso:j && j.aviso || '', buscando:!!(j && j.buscando), tabela:j && j.tabela || '', velha:!!(j && j.velha), pagina:j && j.pagina || '', uf:j && j.uf || '', icms:j && j.icms || null, itens:j && j.itens && typeof j.itens === 'object' ? j.itens : {}};
    pintaGenericoOp();
    if (antes !== JSON.stringify(GEN.itens)) pintaLista();
    if (GEN.buscando) GEN_RELOGIO = setTimeout(function(){ if (document.hidden) GEN_T = 0; else pedeGenericos(true); }, 4000);  // a tabela está baixando
    else if (genChave() !== k) pedeGenericos(true);
  }).catch(function(){ GEN_PEDINDO = false; GEN_T = Date.now(); GEN_K = k; GEN = GEN || {aviso:'', itens:{}}; });
}
export function acimaCls(x, rede){
  var g = rede && genericoDe(x.it.produto);
  return g && g.acima.indexOf(rede) >= 0 ? ' acima' : '';
}
export function linhaGenerico(x){
  var g = genericoDe(x.it.produto), h = '';
  if (!g) return '';
  h = juntar(h, g.genericos ? html`<p class="i-esc-nota i-gen num">Há ${g.genericos === 1 ? '1 genérico' : g.genericos + ' genéricos'} com a mesma substância e dose.${
    g.mais_barato ? html` O mais barato, <b>${brl.format(g.mais_barato.preco)}</b> (${g.mais_barato.loja}).` : ''} <button
    type="button" class="link" data-generico="${x.i}" aria-label="Procurar genéricos de ${x.it.produto}">Procurar genéricos</button>${g.receita ? html`<br>${GEN_RECEITA}` : ''}</p>` : '');
  h = juntar(h, g.maximo ? html`<p class="i-esc-nota i-max num">Preço máximo por lei${g.tabela_velha ? ' (tabela de ' + g.tabela_velha + ')' : ''}: <b>${brl.format(g.maximo)}</b>${g.quantos ? ' (' + emTexto(g.quantos) + ')' : ''}.${
    g.acima_nomes.length ? html` <span class="i-acima">Acima dele: ${juntaE(g.acima_nomes)}.</span>${g.conferir ? ' Confira se é o mesmo laboratório.' : ''}` : ''}</p>` : '');
  return h;
}
function rateText(rate){ return rate.replace('.', ',') + '%'; }
// o ICMS do estado da casa: o da tabela ou um dos que a planilha da Anvisa tem
function renderRate(rate){
  var own = rate && rate.opcoes.indexOf(estado.repor.icms) >= 0 ? estado.repor.icms : '';
  $('opIcmsG').hidden = !rate;
  if (!rate) return;
  desenhar(html`<option value="">O da tabela</option>${rate.opcoes.map(function(r){ return html`<option value=${r}>${rateText(r)}</option>`; })}`, $('opIcms'));
  $('opIcms').value = own;
  $('opIcmsSt').textContent = 'Muda o preço máximo por lei. Na tabela de ' + dataAno(rate.conferida) + ', é ' + rateText(rate.tabela) + '.';
}
$('opIcms').addEventListener('change', function(){
  estado.repor.icms = this.value || undefined;
  var p = salvar('ICMS do remédio: ' + (this.value ? rateText(this.value) : 'o da tabela'));
  if (p && p.then) p.then(function(){ pedeGenericos(true); });
});
export function pintaGenericoOp(){
  var on = estado.repor.generico, c = MODO !== 'addon' ? {tabela:'2026-12-24', uf:'ES', icms:{tabela:'17', conferida:'2026-12-29', opcoes:['12', '17', '17.5', '18', '19', '19.5', '20', '20.5', '21', '22', '22.5', '23']}} : GEN, st = $('opGenericoSt');
  renderRate(on && c && c.icms);
  $('opGenerico').checked = on;
  var old = on && c && c.tabela && c.velha;
  st.textContent = !on ? 'Os genéricos do remédio da lista e o preço máximo por lei, pela tabela da Anvisa.' : !c ? ''
    : !c.tabela ? (c.buscando ? 'Baixando a tabela da Anvisa…' : c.aviso || '')
    : !c.uf ? 'Salve o CEP em Configurações › Casa para ver o preço máximo do seu estado.' : 'Tabela da Anvisa de ' + dataAno(c.tabela) + ', com o preço máximo de ' + c.uf + '.'
      + (old ? ' Ela tem mais de 60 dias, e um preço pode ter mudado.' : '');
  $('opGenericoOld').hidden = !old;
  if (old) $('opGenericoOld').href = c.pagina;
  st.className = 'ia-st' + (on && c ? (c.tabela && c.uf && !old ? ' ok' : c.tabela || c.aviso && !c.buscando ? ' erro' : '') : '');
}
$('opGenerico').addEventListener('change', function(){
  estado.repor.generico = this.checked; GEN = null; GEN_K = ''; GEN_ESPERA = this.checked;  // a pergunta, só depois de gravar a chave
  clearTimeout(GEN_RELOGIO);
  var p = salvar('O mesmo remédio, mais barato' + (this.checked ? ': ligado' : ': desligado'));
  pintaGenericoOp(); pintaLista();
  if (this.checked && p && p.then) p.then(function(){ GEN_ESPERA = false; pedeGenericos(true, true); });
});
document.addEventListener('click', function(e){
  var b = e.target.closest('[data-generico]'), it = b && estado.lista[+b.dataset.generico], g = it && genericoDe(it.produto);
  if (!g) return;
  if (MODO !== 'addon'){ buscaPreco(it.produto); return; }
  if (!estado.cep){ toast('Salve o CEP em Configurações › Casa antes de buscar.'); return; }
  travar(b);
  fetch('api/marcas', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({item:g.busca, genericos_de:it.produto})})
    .then(function(r){ return r.json().then(function(j){ if (!r.ok) throw new Error(j.erro || 'Não consegui começar a busca. Tente de novo.'); return j; }); })
    .then(function(j){ b.disabled = false; abreMarcas(g.busca, j, {produto:it.produto, receita:g.receita}); })
    .catch(function(err){ b.disabled = false; toast(erroMsg(err)); });
});
