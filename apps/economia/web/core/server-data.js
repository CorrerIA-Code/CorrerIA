/* O que o servidor sabe e manda no /api/estado, e a página só mostra: chega ao abrir, no fim de cada busca e no teste de uma loja. */
import suggestedNames from "../../app/tables/suggested-names.json";
import { arr } from "./boot.js";
import { useHolidays } from "../helpers/opening-hours.js";
import { useFlyers, useStores } from "./state.js";

export var COMP = {}, BEN_CLUBS = {}, SIMILAR_ONES = {}, SEARCHED_ONES = {}, NO_ANSWER = {}, VIA_THE_API = [], RECLAME_ON = false;
export var CLUBS = suggestedNames.data.clubes, FP = {itens:{}, ofertas:{}};
export var DAY_PRICES = {};  // o menor preço de cada dia, para o gráfico pequeno dentro do item
export var WRITE_OFFS = {};  // a conta das baixas (price_rhythm.py)
export var CART_STORES = [];  // os nomes das lojas com o carrinho no site
export var SITE_SEARCHES = {};  // {loja: a busca do site, com {} no lugar das palavras}, das lojas em que ela funcionou no teste
export var LOVED = {};  // {produto: {nome, porque?, redes}}, os amados do InventarIA (o servidor diz quais lojas têm o amado)
export var SAVED_YES = {};  // {item: {em, itens}}, os similares que uma busca de antes achou (o servidor guarda)
export var INVOICE_PROGRAM = null;  // {uf, nome, volta, pagina}: o que o estado da casa devolve a quem pede o CPF na nota
export var HOUSE_DIAL = '55';  // o código de telefone do país da casa

// O que a casa grava (a configuração, as ofertas) fica com quem abre e com quem busca: aqui, só o que vem pronto
export function storeAnswers(api){
  useStores(api.lojas_online); useFlyers(api.folhetos);
  COMP = api.comparacoes || {}; BEN_CLUBS = api.clubes || {}; SITE_SEARCHES = api.buscas || {}; LOVED = api.amados || {};
  SAVED_YES = api.similares || {}; SIMILAR_ONES = api.parecidos || {}; SEARCHED_ONES = api.procurados || {};
  DAY_PRICES = api.precos_dia || {}; WRITE_OFFS = api.baixas || {};
  NO_ANSWER = api.sem_resposta || {}; VIA_THE_API = arr(api.pela_api); RECLAME_ON = !!api.reclame_aqui; CART_STORES = arr(api.carrinho);
  useHolidays(api.feriados); HOUSE_DIAL = api.ddi || '55';
  INVOICE_PROGRAM = api.cpf_na_nota || null;
  CLUBS = arr(api.nomes_dos_clubes).length ? api.nomes_dos_clubes : suggestedNames.data.clubes;
  FP = api.farmacia_popular && api.farmacia_popular.itens ? api.farmacia_popular : {itens:{}, ofertas:{}};
}
