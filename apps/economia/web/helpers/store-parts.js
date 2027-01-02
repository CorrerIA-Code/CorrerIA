/* De que parte do mercado é um item, para o «Aqui eu não compro» de uma loja. A mesma tabela do app/matching/store_parts.py: mudou uma, mude a outra (o
   tests/test_store_parts.py compara as duas). */
import { arr } from "../core/boot.js";
import { state } from "../core/state.js";
import { compareNames, SAME, singular, wordsOf } from "./same-item.js";

export var PART_NAMES = {carne:'carne', hortifruti:'hortifrúti', padaria:'padaria', remedio:'remédio'};
// vale a primeira palavra do nome: o Molho de carne não é carne
var FIRST_OF = {
  carne:setOfWords('carne patinho alcatra picanha acem bife costela costelinha linguica frango galinha peito coxa sobrecoxa asa coxinha peixe file tilapia salmao camarao'
    + ' pernil lombo cupim maminha fraldinha contrafile contra musculo figado moela bisteca lagarto paleta bacalhau pescada merluza suino cordeiro'),
  hortifruti:setOfWords('alface tomate cebola batata cenoura alho banana maca laranja limao mamao manga melancia melao abacaxi abacate uva morango pera pessego ameixa kiwi'
    + ' tangerina mexerica bergamota ponkan goiaba maracuja abobrinha abobora berinjela pepino pimentao brocolis couve repolho rucula espinafre agriao chuchu'
    + ' beterraba mandioca aipim macaxeira inhame vagem quiabo jilo rabanete gengibre salsinha cebolinha coentro manjericao hortela fruta verdura legume'
    + ' salada cogumelo coco cheiro'),
  padaria:setOfWords('pao baguete croissant broa sonho bolo rosca ciabatta brioche'),
  remedio:setOfWords('remedio medicamento comprimido pomada dipirona paracetamol ibuprofeno losartana atorvastatina sinvastatina omeprazol amoxicilina metformina enalapril'
    + ' loratadina nimesulida')
};
// a palavra a mais que leva o item para outra parte: o Tomate pelado e a Batata palha são da mercearia
var ELSEWHERE = setOfWords('molho extrato pelado po lata enlatado conserva palha frita chips congelado congelada seco seca desidratado polpa suco hamburguer forma hot peru'
  + ' industrializado bisnaguinha pipoca ralado vitamina agua leite oleo');
function setOfWords(t){ return new Set(t.split(' ').map(singular)); }
/* A parte do mercado do item, ou '' quando não se sabe */
export function partOfMarket(name){
  if (/\d ?(?:mg|mcg|ui)\b/i.test(String(name || ''))) return 'remedio';
  var ws = wordsOf(name || ''); if (!ws.length || ws.slice(1).some(function(w){ return ELSEWHERE.has(w); })) return '';
  return Object.keys(FIRST_OF).filter(function(p){ return FIRST_OF[p].has(ws[0]); })[0] || '';
}
/* O que a casa não compra nesta loja e este item é: «carne», ou o que a pessoa escreveu; '' quando ele vale ali */
export function notBoughtAt(id, name){
  var said = arr((state.lojas.nao_compro || {})[id]); if (!said.length) return '';
  var part = partOfMarket(name), s = said.filter(function(x){ return x === part || !PART_NAMES[x] && compareNames(x, name) === SAME; })[0];
  return s ? PART_NAMES[s] || s : '';
}
