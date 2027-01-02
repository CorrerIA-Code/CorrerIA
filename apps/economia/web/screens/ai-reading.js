/* Opções › Busca de preços: quanto a IA lê em cada busca, numa pergunta só. */
import { renderFlyers } from "./stores.js";
import { icPick } from "../components/icons.js";
import { $ } from "../core/boot.js";
import { save } from "../core/save.js";
import { READ_LIMITS, state } from "../core/state.js";
import * as icons from "../shared/icon-set.js";
import { desenhoSvg, draw, html } from "../shared/lit.js";
import { renderStages } from "./settings-options.js";

// os mesmos do READ_LEVELS do services/options.py (o tests/test_ai_reading.py compara): folhetos, encartes do site e procurar de novo o que ficou sem preço
export var READ_LEVELS = {
  nada:{folhetos:false, encartes_auto:false, itens_sem_preco:false},
  pouco:{folhetos:true, encartes_auto:true, itens_sem_preco:false, folheto_paginas:12, folhetos_busca:3, encartes_busca:2},
  normal:{folhetos:true, encartes_auto:true, itens_sem_preco:true, folheto_paginas:12, folhetos_busca:3, encartes_busca:2},
  tudo:{folhetos:true, encartes_auto:true, itens_sem_preco:true, folheto_paginas:0, folhetos_busca:0, encartes_busca:0}
};
var NAMES = [['nada', 'Nada', icons.BAN], ['pouco', 'Pouco', icons.MINUS], ['normal', 'Normal', icons.EQUAL], ['tudo', 'Tudo', icons.PLUS]];
var TELLS = {nada:'Só o preço do site das lojas e dos catálogos. Nenhum encarte é lido.',
  pouco:'Até 3 folhetos e 2 encartes por busca, com até 12 páginas cada.',
  normal:'Até 3 folhetos e 2 encartes por busca, e procura de novo o que ficou sem preço.',
  tudo:'Todos os folhetos e encartes, com todas as páginas, e procura de novo o que ficou sem preço. Gasta mais.',
  seu:'Do jeito que vocês escolheram antes.'};
// o nível das escolhas guardadas; «seu» quando elas não são de nenhum (o que a casa escolheu antes, número por número)
export function readingLevel(o){
  return Object.keys(READ_LEVELS).filter(function(k){ return Object.keys(READ_LEVELS[k]).every(function(f){ var v = o[f] === undefined ? READ_LIMITS[f] : o[f]; return v === READ_LEVELS[k][f]; }); })[0] || 'seu';
}
export function renderReadLevel(){
  var level = readingLevel(state.opcoes);
  draw(NAMES.map(function(n){ return html`<button type="button" data-v="${n[0]}" aria-pressed="${level === n[0]}">${icPick(desenhoSvg(n[2]))}<span>${n[1]}</span></button>`; }), $('option-reading'));
  $('option-reading-txt').textContent = TELLS[level];
}
$('option-reading').addEventListener('click', function(e){
  var b = e.target.closest('[data-v]'); if (!b) return;
  var want = READ_LEVELS[b.dataset.v];
  Object.keys(want).forEach(function(f){ state.opcoes[f] = want[f] === READ_LIMITS[f] ? undefined : want[f]; });
  save('Opção salva'); renderReadLevel(); renderStages(); renderFlyers();
});
