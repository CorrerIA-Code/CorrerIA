/* A janela de um item. */
import { sugFechar } from "../components/suggestions.js";
import { JN, abreJanela, fotoJn } from "../components/window.js";
import { $, arr } from "../core/boot.js";
import { pintaCamposAdd } from "../core/new-from-correria.js";
import { MODO, estado } from "../core/state.js";
import { norm } from "../helpers/format.js";
import { desenhar } from "../shared/lit.js";
import { escolhasHtml, pintaSetorAdd } from "./compare.js";
import { pintaHist } from "./history.js";
import { fechaPaineis } from "./list-photo.js";
import { icLista, listaAtual, listaPadrao, listasOn } from "./lists.js";
import { setADD_OUTRO } from "./restock-form.js";
import { dicaGosto, lerGostosPg } from "./review.js";
import { NOVA_FOTO, pintaNovaFoto, setNOVA_FOTO } from "./settings-extras.js";

/* ----- o Adicionar do CorrerIA (?novo=<tipo>&janela=1). A janela de cadastro sozinha (a página é a janela) e os avisos à página em
   volta, só para o window.parent e com a origem desta: {novo: 'pronto', tipo} quando a janela está desenhada, {novo: 'salvo', tipo,
   nome} depois de gravar e {novo: 'fechou', tipo} quando fecha sem salvar (um tipo que o app não tem: {novo: 'fechou', tipo, erro:
   'tipo'}). A ordem {novo: 'fechar'} da página em volta é o X (com a pergunta já aberta, fecha sem salvar, como o Voltar). Cada tipo
   abre a janela e devolve a função que diz o que entrou desde então (os nomes). ----- */
export var ADD_LISTA = null, ADD_FALA = false;
export function setADD_LISTA(v) { return (ADD_LISTA = v); }
export function setADD_FALA(v) { return (ADD_FALA = v); }
export function listaDoAdd(){ return JN && JN.add && ADD_LISTA != null ? ADD_LISTA : listaAtual(); }
function itensPorLista(){  // produto em cada lista (ou sem lista): o que entrou desde que a janela abriu
  var o = {};
  estado.lista.forEach(function(i){ (listasOn() && arr(i.listas).length ? i.listas : ['']).forEach(function(l){ o[norm(i.produto) + '|' + l] = i.produto; }); });
  return o;
}
export function abreItemJn(){  // o Adicionar item (os quadrinhos, o Item, o Onde comprar e a Lista) na janela Novo item
  var antes = itensPorLista();
  var pad = listaPadrao();
  ADD_LISTA = listaAtual() || (listasOn() && pad ? pad.id : '');
  abreJanela('Novo item', 'h-lista', $('addArea'), null, true);
  JN.add = true;
  $('addMsg').textContent = ''; $('addMsg').className = 'hint';
  lerGostosPg(); dicaGosto();  // A dica do amado e do odiado
  if (ADD_FALA) ADD_FALA = false; else fechaPaineis();  // Tudo fechado, menos o que o Falar trouxe para conferir
  pintaSetorAdd(); pintaListaAdd(); pintaHist(); pintaNovaFoto();
  $('addFoto').hidden = !estado.repor.fotos || MODO !== 'addon';
  JN.aoFechar = function(){
    sugFechar(); setADD_OUTRO(false);
    fechaPaineis();
    $('addCasa').appendChild($('addArea')); ADD_LISTA = null;
    setNOVA_FOTO(''); pintaNovaFoto();
    $('novoItem').value = ''; $('novoSetor').value = '';  // O Descartar descarta (o texto voltava na próxima vez)
  };
  JN.fotoDe = function(){ return [$('novoItem').value, $('novoSetor').value, $('novoLista').value, NOVA_FOTO].join('|'); };
  JN.foto = fotoJn(); JN.salvar = function(){ $('addForm').requestSubmit(); };
  return function(){ var agora = itensPorLista(), n = []; Object.keys(agora).forEach(function(k){ if (!antes[k] && n.indexOf(agora[k]) < 0) n.push(agora[k]); }); return n; };
}
// a Lista da janela: com as listas ligadas e mais de uma; fechado, «· o nome» ao lado do título
export function pintaListaAdd(){
  var ls = listasOn() ? estado.listas : [];
  $('addLista').hidden = ls.length < 2;
  $('novoLista').value = ls.some(function(l){ return l.id === ADD_LISTA; }) ? ADD_LISTA : '';
  desenhar(escolhasHtml(ls.map(function(l){ return [l.id, l.nome, icLista(l.id)]; }), ADD_LISTA), $('novoListaEsc'));
  pintaCamposAdd();
}
