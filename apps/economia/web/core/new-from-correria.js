/* O Adicionar aberto pelo CorrerIA. */
import { BASE, GRAVANDO, copia } from "../api/server.js";
import { JN, fechaJanela, pedeFechar, sairAberto } from "../components/window.js";
import { poeSetorAdd } from "../screens/compare.js";
import { abreItemJn, pintaListaAdd, setADD_LISTA } from "../screens/item-window.js";
import { CAMPOS_KEY, OUTRO_AVISO, abreRep, camposFechados, setOUTRO_AVISO } from "../screens/restock-form.js";
import { $, NOVO } from "./boot.js";
import { tudo } from "./navigation.js";
import { estado, setEstado } from "./state.js";

$('novoListaEsc').addEventListener('click', function(e){ var b = e.target.closest('button[data-v]'); if (b){ setADD_LISTA(b.dataset.v); pintaListaAdd(); } });
$('novoSetorEsc').addEventListener('click', function(e){ var b = e.target.closest('button[data-v]'); if (b) poeSetorAdd(b.dataset.v); });
// os campos da janela que fecham pelo título (o aparelho lembra os fechados, como o A cada da Reposição)
export function pintaCamposAdd(){
  var f = camposFechados();
  Array.prototype.forEach.call($('addArea').querySelectorAll('[data-acampo]'), function(c){
    var k = c.dataset.acampo, fe = f.indexOf('add-' + k) >= 0, tt = c.querySelector('[data-adobra]'), v = tt.querySelector('.fl-val'), s = c.querySelector('.escolhas');
    c.classList.toggle('fechado', fe); tt.setAttribute('aria-expanded', String(!fe));
    if (v && s) v.textContent = '· ' + ((s.querySelector('[aria-pressed="true"]') || {}).textContent || 'Nenhuma');
  });
}
export function abreCampoAdd(k){ var c = $('addArea').querySelector('[data-acampo="' + k + '"]'); if (c){ c.classList.remove('fechado'); c.querySelector('[data-adobra]').setAttribute('aria-expanded', 'true'); } }
function dobraCampoAdd(tt){
  var k = 'add-' + tt.dataset.adobra, l = camposFechados().filter(function(x){ return x !== k; });
  if (tt.getAttribute('aria-expanded') === 'true') l.push(k);
  try { localStorage.setItem(CAMPOS_KEY, JSON.stringify(l)); } catch { /* sem localStorage */ }
  pintaCamposAdd();
}
$('addArea').addEventListener('click', function(e){ var tt = e.target.closest('[data-adobra]'); if (tt) dobraCampoAdd(tt); });
$('addArea').addEventListener('keydown', function(e){ var tt = e.target.closest('[data-adobra]'); if (tt && (e.key === 'Enter' || e.key === ' ')){ e.preventDefault(); dobraCampoAdd(tt); } });
// dois por linha; com um número ímpar à vista (sem a IA, sem o Falar, sem o Histórico), o último ocupa a linha
export function arrumaTiles(){
  var ts = [].filter.call(document.querySelectorAll('.ler-tiles > .ler-tile'), function(x){ x.style.gridColumn = ''; return !x.hidden && getComputedStyle(x).display !== 'none'; });
  if (ts.length % 2) ts[ts.length - 1].style.gridColumn = '1 / -1';
}
function abreRepJn(){
  var antes = estado.reposicao.map(function(r){ return r.id; });
  abreRep(null);
  return function(){ return estado.reposicao.filter(function(r){ return antes.indexOf(r.id) < 0; }).map(function(r){ return r.nome; }); };
}
var NOVO_ABRE = {item:abreItemJn, reposicao:abreRepJn};
function avisaNovo(o){ if (window.parent !== window) window.parent.postMessage(o, location.origin); }
/* 1.153.9 (achado com os apps ligados entre si: sem conexão, o item se perdia calado, e o Adicionar e abrir outro deixava a janela em
   branco, presa sobre o CorrerIA): nessa janela, o que limpa ou fecha espera gravar (aoGravar). Sem gravar, ela fica com o que a
   pessoa escreveu e com o aviso, como nos outros apps; fechada no meio, vai o erro 'salvar', e o CorrerIA avisa */
export function aoGravar(fn){ if (NOVO) NOVO.aoGravar = fn; else fn(); }
if (NOVO) ['click', 'submit'].forEach(function(ev){  // gravando, o segundo toque não vale; o X, sim
  $('jnCorpo').addEventListener(ev, function(e){ if (GRAVANDO){ e.stopPropagation(); e.preventDefault(); } }, true);
});
function fimNovo(ev, nomes, erro){
  if (NOVO.fim) return;
  NOVO.fim = true;
  var o = {novo:ev, tipo:NOVO.tipo};
  if (erro) o.erro = erro;
  if (nomes) o.nome = nomes.length === 1 ? nomes[0] : nomes.length + ' itens';
  avisaNovo(o);
  fechaJanela();
}
export function abreNovo(){
  if (!NOVO_ABRE.hasOwnProperty(NOVO.tipo)){ NOVO.fim = true; avisaNovo({novo:'fechou', tipo:NOVO.tipo, erro:'tipo'}); return; }
  NOVO.novos = NOVO_ABRE[NOVO.tipo]();
  var depois = JN.aoFechar;
  // fechou sem nada novo: o X, o Cancelar, o Descartar, o Esc; com algo ainda gravando, quem avisa é o novoGravou,
  // e em 3 s sem resposta vai o erro: a janela em branco não fica por cima do CorrerIA
  JN.aoFechar = function(){
    depois();
    if (!novosNaoVistos().length) fimNovo('fechou');
    else setTimeout(function(){ fimNovo('fechou', null, 'salvar'); }, 3000);
  };
  avisaNovo({novo:'pronto', tipo:NOVO.tipo});
}
// depois de cada gravação (o salvar): o que entrou desde que a janela abriu foi salvo; sem gravar, nada entrou
// 1.105.0: o que entrou e ainda não foi avisado (o Adicionar e abrir outro avisa o adicionado e deixa a janela aberta)
function novosNaoVistos(){
  var v = NOVO.vistos || (NOVO.vistos = {});
  return NOVO.novos().filter(function(x){ return !v[x]; });
}
export function novoGravou(ok){
  var outro = OUTRO_AVISO; setOUTRO_AVISO(false);
  if (!NOVO || !NOVO.novos || NOVO.fim) return;
  var gravado = NOVO.aoGravar; NOVO.aoGravar = null;
  if (!ok){
    setEstado(copia(BASE)); $('addMsg').textContent = ''; tudo();
    if (!JN) fimNovo('fechou', null, 'salvar');
    return;
  }
  if (gravado) gravado();
  var n = novosNaoVistos();
  if (n.length && outro && JN){
    n.forEach(function(x){ NOVO.vistos[x] = true; });
    avisaNovo({novo:'adicionado', tipo:NOVO.tipo, nome:n.length === 1 ? n[0] : n.length + ' itens'});
    return;
  }
  if (n.length) fimNovo('salvo', n);
  else if (!JN) fimNovo('fechou');
}
window.addEventListener('message', function(e){
  if (!NOVO || e.source !== window.parent || e.origin !== location.origin || !e.data || e.data.novo !== 'fechar') return;
  if (sairAberto()){ $('sairJn').hidden = true; JN.foto = null; fechaJanela(); }
  else if (JN) pedeFechar();
  else if (NOVO.novos) fimNovo('fechou', null, 'salvar');  // fechada, e a gravação sem resposta
});
