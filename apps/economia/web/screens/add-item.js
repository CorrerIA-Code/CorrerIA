/* Adicionar um item e corrigir o nome. */
import { toast } from "../api/server.js";
import { sugFechar } from "../components/suggestions.js";
import { GRAV } from "../components/voice.js";
import { JN, fechaJanela, fotoJn } from "../components/window.js";
import { $, arr, esc } from "../core/boot.js";
import { aoGravar, pintaCamposAdd } from "../core/new-from-correria.js";
import { salvar } from "../core/save.js";
import { MODO, estado, setToastT, toastT } from "../core/state.js";
import { corta, norm } from "../helpers/format.js";
import { marcaDesde } from "../helpers/price-math.js";
import { recusar } from "../shared/refuse-field.js";
import { GRAV_VOLTA, histGrav, paraVozChat, setGRAV_VOLTA } from "./chat.js";
import { poeSetorAdd } from "./compare.js";
import { entraNaLista, pintaHist } from "./history.js";
import { listaDoAdd } from "./item-window.js";
import { abreFoto } from "./list-photo.js";
import { pintaLista } from "./list.js";
import { emLista, listasOn, nomeLista, podePor, porBloqueado } from "./lists.js";
import { pintaOfertasTela } from "./offers.js";
import { ADD_OUTRO, setADD_OUTRO, setOUTRO_AVISO } from "./restock-form.js";
import { FOTO_VAI, NOVA_FOTO, pintaNovaFoto, setNOVA_FOTO } from "./settings-extras.js";
import { CHAT, pararFala, pintaGrav } from "./speak.js";

window.addEventListener('popstate', function(){
  if (GRAV_VOLTA){ setGRAV_VOLTA(false); return; }
  if (histGrav()) return;
  if (CHAT.grav) paraVozChat(true);
  if (GRAV){ pararFala(true); pintaGrav(); }
});

$('fotoAdd').addEventListener('click', function(){
  var novos = 0;
  if (!podePor()){ $('fotoMsg').className = 'hint err'; $('fotoMsg').textContent = porBloqueado(); return; }
  [].forEach.call($('fotoItens').querySelectorAll('li'), function(li){
    var c = li.querySelector('input[type=checkbox]'), nome = corta(li.querySelector('textarea').value.trim(), 120);
    if (!c.checked || c.disabled || nome.length < 2 || estado.lista.some(function(x){ return norm(x.produto) === norm(nome); })) return;
    entraNaLista(nome, '', Number(li.querySelector('.qtd b').textContent)); novos++;
  });
  if (!novos){ $('fotoMsg').className = 'hint err'; $('fotoMsg').textContent = 'Marque pelo menos um item.'; return; }
  var entraram = (novos > 1 ? novos + ' itens entraram' : '1 item entrou') + ' na lista. Os preços aparecem depois da próxima busca.';
  addPronto(false, entraram, function(){ abreFoto(false); $('addMsg').className = 'hint ok'; $('addMsg').textContent = entraram; }); pintaOfertasTela();
});

$('addForm').addEventListener('submit', function(e){
  e.preventDefault();
  if (FOTO_VAI){ FOTO_VAI.then(function(){ $('addForm').requestSubmit(); }); return; }  // A foto a caminho
  var outro = ADD_OUTRO; setADD_OUTRO(false);
  var nome = $('novoItem').value.trim(), msg = $('addMsg'), alvo = listaDoAdd();
  if (nome.length < 3){ msg.className = 'hint err'; msg.textContent = 'Escreva o nome do produto, com tamanho ou dosagem se tiver.'; recusar($('novoItem')); return; }
  if (!podePor()){ msg.className = 'hint err'; msg.textContent = porBloqueado(); return; }
  var jaTem = estado.lista.filter(function(i){ return norm(i.produto) === norm(nome); })[0];
  if (jaTem && alvo && !emLista(jaTem, alvo)){  // já está em outra lista ou em Nenhuma: entra na lista escolhida
    jaTem.listas = arr(jaTem.listas).concat([alvo]);
    if (NOVA_FOTO) jaTem.foto = NOVA_FOTO;
    addPronto(outro, outro ? 'Adicionado. Pode adicionar o próximo.' : 'Adicionado a ' + nomeLista(alvo), function(){
      $('novoItem').value = ''; sugFechar();
      msg.className = 'hint ok'; msg.textContent = '"' + jaTem.produto + '" entrou em ' + nomeLista(alvo) + '.';
    });
    return;
  }
  if (jaTem){ msg.className = 'hint err'; msg.textContent = listasOn() && arr(jaTem.listas).length ? 'Esse produto já está em ' + jaTem.listas.map(nomeLista).join(', ') + '.' : 'Esse produto já está na lista.'; return; }
  var voltou = entraNaLista(nome, $('novoSetor').value);
  if (NOVA_FOTO) estado.lista[estado.lista.length - 1].foto = NOVA_FOTO;
  var gravou = addPronto(outro, outro ? 'Adicionado. Pode adicionar o próximo.' : voltou ? '"' + nome + '" voltou para a lista' : alvo ? 'Adicionado a ' + nomeLista(alvo) : 'Adicionado à lista', function(){
    $('novoItem').value = ''; poeSetorAdd(''); sugFechar();
    msg.className = 'hint ok'; msg.textContent = '"' + nome + '" ' + (voltou ? 'voltou para a lista, com as compras de antes.' : 'entrou na lista.'); pintaHist();
  });
  pintaOfertasTela();
  // o «Quis dizer…?» depois do aviso do salvo (com a janela fechada, ele vem no mesmo lugar e não pode ser coberto)
  if (!voltou) gravou.then(function(){ perguntaCorrecao(nome); });
});
// O Adicionar (e o Pôr na lista do código e o Adicionar à lista da foto) fecha a janela Novo item antes de gravar; o Adicionar e abrir outro deixa a
// janela aberta, limpa (o aviso por cima dela). No CorrerIA, o novoGravou avisa o salvo limpa: tira da janela o que já entrou
export function addPronto(outro, aviso, limpa){
  if (outro) setOUTRO_AVISO(true);
  aoGravar(function(){
    limpa(); setNOVA_FOTO(''); pintaNovaFoto();
    if (outro){ pintaCamposAdd(); if (JN) JN.foto = fotoJn(); }
    else if (JN && JN.add){ JN.foto = null; fechaJanela(); }
  });
  var p = salvar(aviso); pintaLista();
  return Promise.resolve(p);
}
// ===== "Quis dizer…?": palavra que nenhum produto das lojas usa, trocada pela mais parecida do vocabulário aprendido =====
function perguntaCorrecao(nome){
  if (MODO !== 'addon') return;
  fetch('api/corrigir?texto=' + encodeURIComponent(nome), {cache:'no-store'}).then(function(r){ return r.json(); }).then(function(j){
    if (!j || !j.texto || norm(j.texto) === norm(nome) || !estado.lista.some(function(i){ return i.produto === nome; })) return;
    var bt = '<button type="button" class="link corr-btn" data-de="' + esc(nome) + '" data-para="' + esc(j.texto) + '">' + esc(j.texto) + '</button>';
    if (!(JN && JN.add)){
      var tt = $('toast'); tt.innerHTML = '<span>"' + esc(nome) + '" entrou na lista. Quis dizer ' + bt.replace('link corr-btn', 'link toast-a corr-btn') + '?</span>';  // Numa linha só, com o aviso em flex
      tt.hidden = false; tt.classList.add('com-acao'); clearTimeout(toastT); setToastT(setTimeout(function(){ tt.hidden = true; tt.classList.remove('com-acao'); }, 9000));
      return;
    }
    var msg = $('addMsg');
    msg.className = 'hint';
    msg.innerHTML = '"' + esc(nome) + '" entrou na lista. Quis dizer <button type="button" class="link corr-btn" data-de="' + esc(nome) + '" data-para="' + esc(j.texto) + '">' + esc(j.texto) + '</button>?';
  }).catch(function(){});
}
export function trocaNome(de, para){
  var it = estado.lista.filter(function(i){ return i.produto === de; })[0];
  if (!it) return false;
  if (estado.lista.some(function(i){ return i !== it && norm(i.produto) === norm(para); })){ toast('"' + para + '" já está na lista'); return false; }
  it.produto = para; it.desde = marcaDesde();
  salvar('Trocado para "' + para + '"'); pintaLista(); pintaOfertasTela();
  return true;
}
$('toast').addEventListener('click', function(e){
  var b = e.target.closest('.corr-btn'); if (!b) return;
  this.hidden = true; this.classList.remove('com-acao'); trocaNome(b.dataset.de, b.dataset.para);
});
$('addMsg').addEventListener('click', function(e){
  var b = e.target.closest('.corr-btn'); if (!b) return;
  if (trocaNome(b.dataset.de, b.dataset.para)){ $('addMsg').className = 'hint ok'; $('addMsg').textContent = 'Trocado para "' + b.dataset.para + '".'; }
});
