/* O estado da tela e o que se guarda no aparelho. */
import { STOCK_ID, daysEach, otherStock } from "../helpers/due-dates.js";
import { cardsChart } from "../shared/card-order.js";
import { readPeople } from "../helpers/food.js";
import { checkedHours } from "../helpers/opening-hours.js";
import { qtyOf } from "../helpers/quantity.js";
import { html } from "../shared/lit.js";
import flyers from "../../app/tables/flyer-sites.json";
import stores from "../../app/tables/stores.json";
import { cuts, todayISO, norm, storeKey } from "../helpers/format.js";
import { GAS, readCars, readRefuels } from "../helpers/refuels.js";
import { NAME } from "../shared/text-sizes.js";
import { EX, arr } from "./boot.js";
import { COPY_NUMBERS, FREE_NUMBERS, HISTORY_NUMBERS, VOICE_NUMBERS } from "../shared/number-field.js";

export function sourceLink(u){ return /^https?:\/\//.test(u || '') ? html`<a href="${u}" target="_blank" rel="noopener">fonte</a>` : ''; }

// ---------- vocabulário do perfil ----------
export var LABEL_TAG = {bebe:'bebê e infantil', pet:'pet', alcool:'bebidas alcoólicas', geriatrico:'fraldas geriátricas', maquiagem:'maquiagem', medicamento:'medicamentos',
  skincare:'cuidados com a pele', suplementos:'suplementos', cafe:'café', bucal:'higiene bucal', limpeza:'limpeza da casa', carnes:'carnes', alimentos:'alimentos', higiene:'higiene'};
export var NEVER = ['bebe', 'pet', 'alcool', 'medicamento', 'maquiagem', 'geriatrico'];
export var RESTR = [{id:'lactose', nome:'Sem lactose', tag:'lactose'}, {id:'gluten', nome:'Sem glúten', tag:'gluten'}, {id:'vegetariano', nome:'Vegetariano', tag:'carnes'}, {id:'acucar', nome:'Sem açúcar', tag:'acucar'}];
export var PETS = [{id:'cachorro', campo:'household-dogs', um:'cachorro', varios:'cachorros'}, {id:'gato', campo:'household-cats', um:'gato', varios:'gatos'}, {id:'outros', campo:'household-others', um:'outro pet', varios:'outros pets'}];
function petsOf(v){
  var o = {cachorro:0, gato:0, outros:0};
  if (Array.isArray(v)) v.forEach(function(k){ if (k in o) o[k] = 1; });
  else if (v && typeof v === 'object') Object.keys(o).forEach(function(k){ o[k] = n0(v[k], 0); });
  return o;
}
// o porte de cada cachorro, ou os gramas por dia que a pessoa disse
function dogsIn(l){
  var rows = arr(l).slice(0, 20).map(function(d){ var g = Number(d && d.gramas); return g >= 10 && g <= 3000 ? {gramas:Math.round(g)} : d && /^[a-z]{2,20}$/.test(String(d.porte || '')) ? {porte:String(d.porte)} : {}; });
  return rows.some(function(d){ return d.porte || d.gramas; }) ? rows : undefined;
}
// {tipo: quantos dias dura em casa}, só o que a casa mudou
function keepsIn(o){
  var out = {}; Object.keys(o && typeof o === 'object' ? o : {}).forEach(function(k){ if (/^[a-z]{2,20}$/.test(k) && Number.isInteger(o[k]) && o[k] >= 1 && o[k] <= 365) out[k] = o[k]; });
  return Object.keys(out).length ? out : undefined;
}
export function petsTotal(){ var p = state.perfil.pets; return p.cachorro + p.gato + p.outros; }
export function describePets(p){
  return PETS.filter(function(x){ return p[x.id] > 0; }).map(function(x){ return p[x.id] + ' ' + (p[x.id] > 1 ? x.varios : x.um); }).join(' e ');
}
// As lojas da internet e as assinaturas com frete grátis, da tabela do servidor (stores/store_list.py); na prévia, a que veio com o módulo
export var MKT = stores.data.lojas, SUBS = stores.data.clubes;
// Os sites de folhetos ({nome, site}, da tabela flyer-sites) e desde quando nenhum folheto chega (vazio: está chegando, ou ninguém procura)
export var FLYERS = {sites:flyers.data.sites, sem_desde:''};
export function useFlyers(data){ if (data) FLYERS = data; }
export function useStores(data){ var t = data || stores.data; MKT = t.lojas; SUBS = t.clubes; }
export var DAYS = [{id:'dom', n:'Dom'}, {id:'seg', n:'Seg'}, {id:'ter', n:'Ter'}, {id:'qua', n:'Qua'}, {id:'qui', n:'Qui'}, {id:'sex', n:'Sex'}, {id:'sab', n:'Sáb'}];
export function cap(s){ return s.charAt(0).toUpperCase() + s.slice(1); }

// ---------- estado ----------
export var D, state, G = {}, STORE = {}, TWIN_ONE = {}, MODE = 'exemplo', example = true, user = null;
export function setUser(v) { return (user = v); }
export function setMODE(v) { return (MODE = v); }
// o nome de uma loja; o da que nenhuma busca trouxe ainda para esta casa sai do id («merc-mercado-sol»)
export function nameOfStoreId(id){ return G[id] ? G[id].nome : String(id || '').slice(5).split('-').map(function(w, i){ return i && /^(de|do|da|dos|das|e)$/.test(w) ? w : w.charAt(0).toUpperCase() + w.slice(1); }).join(' '); }
export function setSample(v) { return (example = v); }
export function setD(v) { return (D = withEveryKind(v)); }
// antes da primeira busca: os tipos de loja, sem nada inventado dentro
export function useNothing(){
  setD({versao:EX.versao, gerado_em:null, lista:[], categorias:EX.categorias.map(function(c){ return {id:c.id, nome:c.nome, singular:c.singular, redes:[], lojas:[], cupons:[], ofertas:[], contas:[]}; })}); example = true;
}
// Os tipos de loja que nenhuma busca trouxe entram vazios: a busca só devolve os marcados, e o desmarcado sumia do Onde, sem volta
function withEveryKind(offers){
  var kinds = EX.categorias, list = offers.categorias, at = function(k){ return list.findIndex(function(c){ return c.id === k.id; }); };
  kinds.forEach(function(k, i){
    if (at(k) < 0) list.splice(Math.max(-1, ...kinds.slice(0, i).map(at)) + 1, 0, {id:k.id, nome:k.nome, singular:k.singular, redes:[], lojas:[], cupons:[], ofertas:[], contas:[]});
  });
  return offers;
}
export function setState(v) { return (state = v); }
// o id desta página aberta, no Salvar e na cor (X-Pagina); o servidor sabe que a revisão de antes foi dela e só recusa (409) o Salvar com a
// revisão velha quando outro aparelho gravou no meio
export var PAGE = Math.random().toString(36).slice(2, 10) + Date.now().toString(36);
export var CAT, filterSel = 'todas';
export function setFilter(v) { return (filterSel = v); }
export function setCAT(v) { return (CAT = v); }
export var KEY = 'ofertas-bairro:v3', KEY_UI = 'ofertas-bairro:ui';
export var NONE_OF_THEM = '_nenhuma';  // no roteiro, os itens que não estão em lista pronta nenhuma (Listas prontas)
export var LIST_ICONS = ['🛒', '🥦', '🥩', '🍞', '🥤', '☕', '🧴', '🧹', '💊', '🐾', '👶', '🎉'];  // O ícone de cada lista
export function readLocal(k){ try { return JSON.parse(localStorage.getItem(k)); } catch { return null; } }
export function writeLocal(k, v){ try { localStorage.setItem(k, JSON.stringify(v)); return true; } catch { return false; } }
export var ui = readLocal(KEY_UI) || {};
export var VIEWS = ['lista', 'roteiro', 'ofertas', 'mais'];
// A tela da lista e do que vale agora
export var TITLES = {lista:'Agora', roteiro:'Roteiro', ofertas:'Ofertas', mais:'Mais'};
// Mais é um menu: as telas (ui.maisTela; '' é o menu) e as abas de Configurações (ui.maisAba): a Casa é uma aba das Configurações, depois
// de Integrações (como o WhatsApp e o MCP do CorrerIA); o Combustível virou a tela Combustíveis. Os cartões dos Gráficos e do Relatório, na
// ordem de sempre (o CARTOES do graficos.py; veja o openOrder)
export var CARDS = {graficos:['pago_acima', 'economia', 'gasto', 'inflacao', 'reposicao', 'combustivel'], relatorio:['compras', 'numeros', 'pago_acima', 'economia', 'gasto', 'inflacao', 'reposicao', 'combustivel', 'itens']};
export var MORE_IDS = ['lojas', 'reposicao', 'combustivel', 'graficos', 'relatorio', 'config', 'sobre'];
export var MORE_SCREENS = {lojas:'Lojas', reposicao:'Reposição', combustivel:'Combustíveis', graficos:'Gráficos', relatorio:'Relatório', config:'Configurações', sobre:'Sobre'};
export var CONFIG_TABS = ['integracoes', 'casa', 'dados', 'aparencia', 'opcoes'];
// Até a 1.2, Mais era em abas (maisAba): Casa e Lojas viraram telas e o resto foi para Configurações. Quem abre o app
// atualizado em Mais volta no mesmo lugar, já no caminho novo.
if (!ui.menuMais){
  var staleTab = ui.maisAba;
  if (ui.view === 'mais' && !ui.maisTela && staleTab) ui.maisTela = staleTab === 'lojas' ? staleTab : 'config';
  if (CONFIG_TABS.indexOf(staleTab) < 0) ui.maisAba = 'integracoes';
  ui.menuMais = 1;
}
if (ui.maisTela === 'casa'){ ui.maisTela = 'config'; ui.maisAba = 'casa'; }  // Quem estava em Mais › Casa fica na aba Casa
var hash = (location.hash || '').slice(1);
if (hash === 'lojas' || ui.view === 'lojas'){ hash = ''; ui.view = 'mais'; ui.maisTela = 'lojas'; }  // Lojas fica em Mais › Lojas
if (/^\/?(graficos|relatorio)$/.test(hash)){ ui.view = 'mais'; ui.maisTela = hash.replace('/', ''); hash = ''; }  // #/relatorio abre o Relatório
if (VIEWS.indexOf(hash) >= 0) ui.view = hash;
if (VIEWS.indexOf(ui.view) < 0) ui.view = 'lista';

export function indexes(){
  G = {}; STORE = {}; TWIN_ONE = {};
  D.categorias.forEach(function(c){
    arr(c.redes).forEach(function(r){ G[r.id] = {nome:r.nome, curto:r.curto || r.nome, nota:r.nota, cat:c.id, singular:c.singular || c.nome}; });
    arr(c.lojas).forEach(function(l){ STORE[l.rede] = l; });
  });
  D.categorias.forEach(function(c){
    arr(c.lojas).forEach(function(l){ if (G[l.rede]) TWIN_ONE[c.id + '|' + storeKey(G[l.rede].nome)] = l.rede; });
  });
}
export function n0(v, d){ v = Number(v); return isFinite(v) && v >= 0 ? Math.min(Math.round(v), 20) : d; }
// Os setores de cada item (Minha lista: onde comprar)
export var DEPARTMENTS = {mercados:'Mercado', farmacias:'Farmácia', petshops:'Pet shop'};
// até quantos % da gasolina o etanol compensa no carro da casa; vazio, o ETHANOL_LIMIT do servidor
export var ETHANOL_LIMIT = 70, ETHANOL_RANGE = [50, 100];
export function ethanolLimit(v){ var n = Number(v); return Number.isInteger(n) && n >= ETHANOL_RANGE[0] && n <= ETHANOL_RANGE[1] ? n : null; }
export var COMB_KINDS = [['gasolina', 'Gasolina'], ['gasolina aditivada', 'Gasolina aditivada'], ['etanol', 'Etanol'], ['diesel', 'Diesel'], ['diesel s10', 'Diesel S10'], ['gnv', 'GNV'], [GAS, 'Gás de cozinha']];
// de quanto a pessoa quer saber que um item baixou, em % da média; o de início não fica guardado
export var DROP_PCT = 5;
// quantos folhetos, páginas e encartes a IA lê, de início (0: sem limite); o services/options.py tem os mesmos
export var STORES_EVERY = 30, SEARCH_EVERY = 3;
export var READ_LIMITS = {folheto_paginas:12, folhetos_busca:3, encartes_busca:2};
function readLimit(o, k){ var v = (o || {})[k]; return Number.isInteger(v) && v >= 0 && v <= 200 && v !== READ_LIMITS[k] ? v : undefined; }
// a loja e o tamanho que a pessoa escolheu para o item; q_base: o tamanho de sempre dele quando escolheu
function choiceIn(e){
  return e && e.rede ? {rede:String(e.rede), q:Number(e.q) || null, q_base:Number(e.q_base) || undefined, obs:cuts(e.obs || '', NAME), sim:e.sim ? true : undefined} : undefined;
}
// quantos vieram em cada compra: {dia: {n?, x?}}
function takenOf(l){
  var o = {};
  Object.keys(l && typeof l === 'object' ? l : {}).forEach(function(d){
    var p = l[d] || {}, v = {};
    ['n', 'x'].forEach(function(f){ var n = Number(p[f]); if (n > 0 && n <= 999 && n !== 1) v[f] = n; });
    if (/^\d{4}-\d{2}-\d{2}$/.test(d) && Object.keys(v).length) o[d] = v;
  });
  return Object.keys(o).length ? o : undefined;
}
export var FAIR = 'feira';
// o quanto com medida, o recado, quem pôs e por que o item espera (o item-wait.js)
function waitFields(i){
  var day = function(v){ return /^\d{4}-\d{2}-\d{2}$/.test(String(v || '')) ? String(v) : undefined; }, who = function(w){ return w && typeof w === 'object' ? {por:cuts(w.por, NAME) || undefined, via:cuts(w.via, NAME) || undefined, em:String(w.em || '') || undefined} : undefined; };
  return {quanto:cuts(i.quanto, 40) || undefined, recado:cuts(i.recado, 200) || undefined, a_partir:/^(0[1-9]|1[0-2])$/.test(String(i.a_partir || '')) ? String(i.a_partir) : day(i.a_partir), calma:i.calma === true || undefined,
    falta:day(i.falta), pedido:who(i.pedido), posto:who(i.posto)};
}
// com listas prontas, todo item está numa: o que não está em nenhuma vai para a padrão
export function inSomeList(s){
  var pad = s.listas.filter(function(l){ return l.padrao; })[0];
  s.lista.forEach(function(it){ if (pad && !arr(it.listas).length) it.listas = [pad.id]; });
  return s;
}
// o que só esta casa sabe do preço de um item: os produtos que não são ele, o desconto que é dela e o preço de cada quantidade, anotado na loja
function priceFields(i){
  var d = i.desconto && typeof i.desconto === 'object' ? i.desconto : {}, pct = Number(d.pct), off = Number(d.valor), some = function(l){ return l.length ? l : undefined; };
  var how = {rede:d.rede ? String(d.rede) : undefined, como:cuts(d.como, NAME) || undefined};
  var gone = i.estragou && /^\d{4}-\d{2}-\d{2}$/.test(String(i.estragou.em || '')) ? i.estragou : null, size = gone && Number(gone.q) > 0 && /^(?:kg|L|un|m)$/.test(String(gone.un || ''));
  var byStore = function(o, ok){ var out = {}; Object.keys(o && typeof o === 'object' ? o : {}).forEach(function(id){ if (ok(o[id])) out[id] = o[id]; }); return Object.keys(out).length ? out : undefined; };
  return {prateleira:byStore(i.prateleira, function(p){ return p && Number(p.preco) > 0 && /^\d{4}-\d{2}-\d{2}$/.test(String(p.em || '')); }), faltou:byStore(i.faltou, function(day){ return day === todayISO(); }),
    congela:i.congela === true || undefined, estragou:gone ? {em:String(gone.em), q:size ? Number(gone.q) : undefined, un:size ? gone.un : undefined} : undefined, trocas_nao:some(arr(i.trocas_nao).map(function(n){ return cuts(String(n || '').trim(), NAME); }).filter(Boolean).slice(-30)), recusados:some(arr(i.recusados).filter(function(r){ return r && r.rede; }).map(function(r){ return {rede:String(r.rede), nome:cuts(r.nome, NAME), link:String(r.link || ''), em:String(r.em || '')}; })),
    desconto:pct > 0 && pct <= 95 ? {pct:pct, ...how} : off > 0 && off <= 9999 ? {valor:off, ...how} : undefined,
    faixas:some(arr(i.faixas).filter(function(t){ return t && t.rede && Number.isInteger(t.n) && t.n > 1 && t.n <= 99 && Number(t.preco) > 0; })
      .map(function(t){ return {rede:String(t.rede), n:t.n, preco:Number(t.preco), em:String(t.em || '')}; }))};
}
// {loja: [nomes]}: o que a casa não compra nela, e os vales que ela aceita
// os dias fora: {de, ate, origem?}, na ordem
function awayOf(l){
  var day = /^\d{4}-\d{2}-\d{2}$/;
  return arr(l).filter(function(p){ return p && day.test(p.de) && day.test(p.ate) && p.de < p.ate; }).map(function(p){ return p.origem ? {de:p.de, ate:p.ate, origem:String(p.origem)} : {de:p.de, ate:p.ate}; }).sort(function(a, b){ return a.de.localeCompare(b.de); }).slice(-12);
}
function namesByStore(o){
  var out = {};
  Object.keys(o && typeof o === 'object' ? o : {}).forEach(function(id){ var l = arr(o[id]).map(function(t){ return cuts(String(t || '').trim(), NAME); }).filter(Boolean); if (l.length) out[id] = l; });
  return out;
}
// {loja: {numero, qr?}}, a carteirinha do clube
function cardsOf(o){
  var out = {};
  Object.keys(o && typeof o === 'object' ? o : {}).forEach(function(id){ var c = o[id] || {}, n = cuts(String(c.numero || '').trim(), 80); if (n) out[id] = c.qr === true ? {numero:n, qr:true} : {numero:n}; });
  return out;
}
// {loja: {fone?, zap?, horas?}}, o que a casa escreveu no lugar do que veio do mapa
function contactsOf(o){
  var out = {};
  Object.keys(o && typeof o === 'object' ? o : {}).forEach(function(id){
    var r = o[id] || {}, h = checkedHours(r.horas), row = {};
    ['fone', 'zap'].forEach(function(k){ var t = cuts(String(r[k] || '').trim(), 40); if (t) row[k] = t; });
    if (Object.keys(h).length) row.horas = h;
    if (Object.keys(row).length) out[id] = row;
  });
  return out;
}
export function normalizes(c){
  c = c && typeof c === 'object' ? structuredClone(c) : {};
  var p = c.perfil || {}, r = c.cotidiano || {}, l = c.lojas || {}, sy = c.sync || {}, on = c.online || null, ro = c.roteiro || {};
  // as listas prontas (Compra semanal, Compra mensal…): {id, nome, padrao?}; sempre há uma lista padrão
  var allLists = arr(c.listas).filter(function(x){ return x && /^[a-z0-9-]{1,40}$/.test(String(x.id || '')) && String(x.nome || '').trim(); })
    .map(function(x){
      var l = {id:String(x.id), nome:cuts(String(x.nome).trim(), NAME), comprados:arr(x.comprados).filter(function(k){ return typeof k === 'string' && k; })};
      if (LIST_ICONS.indexOf(x.icone) >= 0) l.icone = x.icone;  // O ícone da lista, um dos de LIST_ICONS
      if (x.padrao === true) l.padrao = true;
      return l;
    }), idsLists = {};
  if (allLists.length){
    var padL = allLists.filter(function(x){ return x.padrao === true; })[0] || allLists[0];
    allLists.forEach(function(x){ if (x === padL) x.padrao = true; else delete x.padrao; });
  }
  allLists.forEach(function(x){ idsLists[x.id] = true; });
  var cats = arr(c.categorias).slice();
  if (!on && cats.length && cats.indexOf('online') < 0) cats.push('online');  // quem já usava ganha a aba Online
  on = on || {};
  return inSomeList({
    rev: Number(c.rev) || 0,
    sync: {ativo: !!sy.ativo && !!sy.entidade, entidade: String(sy.entidade || ''), enviar_novos: sy.enviar_novos !== false, enviar_acabando: sy.enviar_acabando !== false},
    cep: c.cep || null,
    raio_km: Number(c.raio_km) || 2,
    categorias: cats.length ? cats : D.categorias.map(function(x){ return x.id; }),
    // Com todas desmarcadas (a lista vazia), nenhuma; o Mercado Livre e a Amazon são só de quem não escolheu
    online: {marketplaces: Array.isArray(on.marketplaces) ? on.marketplaces : ['mercadolivre', 'amazon'], assinaturas: arr(on.assinaturas), mercados_entrega: on.mercados_entrega !== false,
      entrega_km: Number(on.entrega_km) || null, entrega_sim: arr(on.entrega_sim).filter(function(x){ return typeof x === 'string' && x; })},
    lojas: {nao_compro: namesByStore(l.nao_compro), corredores: namesByStore(l.corredores), contato: contactsOf(l.contato), vales: namesByStore(l.vales), cartoes: cardsOf(l.cartoes), ignorar: arr(l.ignorar), manter: arr(l.manter), adicionar: arr(l.adicionar), folhetos: arr(l.folhetos).filter(function(f){ return f && f.nome; }).map(function(f){ return {nome:String(f.nome), categoria:f.categoria || 'mercados'}; })},
    lista: arr(c.lista).map(function(i){ return typeof i === 'string' ? {produto:i, compras:[]} : {produto:String(i.produto || ''), compras:arr(i.compras), origem:i.origem === 'ha' || i.origem === 'auto' ? i.origem : undefined,
      similares:i.similares ? true : undefined, ean:/^\d{8,14}$/.test(String(i.ean || '')) ? String(i.ean) : undefined, foto:/^[0-9a-f]{16}$/.test(String(i.foto || '')) ? String(i.foto) : undefined, qtd:qtyOf(i) > 1 ? qtyOf(i) : undefined, setor:DEPARTMENTS[i.setor] || i.setor === FAIR ? i.setor : undefined,
      ...waitFields(i), ...priceFields(i),
      desde:/^\d{4}-\d{2}-\d{2}T/.test(String(i.desde || '')) ? String(i.desde) : undefined,
      listas:arr(i.listas).filter(function(id){ return idsLists[id]; }).length ? arr(i.listas).filter(function(id, k, a){ return idsLists[id] && a.indexOf(id) === k; }) : undefined,
      levou:takenOf(i.levou), escolha:choiceIn(i.escolha), parecido_com:cuts(i.parecido_com, NAME) || undefined}; }).filter(function(i){ return i.produto; }),
    // itens que saíram da lista, com as compras, para voltar com um toque
    so_pedem: arr(c.so_pedem).map(function(n){ return cuts(n, NAME); }).filter(Boolean),
    historico: arr(c.historico).filter(function(i){ return i && i.produto; }).map(function(i){ return {produto:cuts(i.produto, NAME), compras:arr(i.compras).filter(function(d){ return /^\d{4}-\d{2}-\d{2}$/.test(d); }), saiu:String(i.saiu || ''), ean:/^\d{8,14}$/.test(String(i.ean || '')) ? String(i.ean) : undefined, foto:/^[0-9a-f]{16}$/.test(String(i.foto || '')) ? String(i.foto) : undefined, similares:i.similares === true ? true : undefined, setor:DEPARTMENTS[i.setor] ? i.setor : undefined,
      qtd:qtyOf(i) > 1 ? qtyOf(i) : undefined, levou:takenOf(i.levou), escolha:choiceIn(i.escolha), ...priceFields(i)}; }),
    perfil: {adultos:n0(p.adultos, 1), criancas:n0(p.criancas, 0), bebes:n0(p.bebes, 0), pets:petsOf(p.pets), caes:dogsIn(p.caes), restricoes:arr(p.restricoes), interesses:arr(p.interesses), nunca:arr(p.nunca),
      nunca_produtos:arr(p.nunca_produtos).map(function(t){ return cuts(String(t).trim(), NAME); }).filter(function(t){ return norm(t); })},
    comida: readPeople(c),  // o que cada pessoa não pode comer e o que evita; o nome vazio é a casa toda
    cotidiano: {mercado:arr(r.mercado), feira:arr(r.feira), avisar:r.avisar || 'vespera', estoque:STOCK_ID.some(function(p){ return p.id === r.estoque; }) || otherStock(r.estoque) ? r.estoque : 'normal', dura:keepsIn(r.dura)},
    ia: {conversa:String((c.ia || {}).conversa || ''), busca:String((c.ia || {}).busca || ''), fotos:String((c.ia || {}).fotos || ''), voz:String((c.ia || {}).voz || '')},
    clubes: arr(c.clubes),
    // Os combustíveis que aparecem (vazio: todos), as chaves do anp.PRODUTOS
    combustiveis: arr(c.combustiveis).filter(function(k, i, a){ return COMB_KINDS.some(function(t){ return t[0] === k; }) && a.indexOf(k) === i; }),
    // Os Postos de combustível ligam no Onde (de início, ligados), com a distância dele; o preço buscado sozinho a cada comb_cada dias
    postos: c.postos !== false,
    comb_cada: daysEach(c.comb_cada), busca_cada: c.busca_cada === undefined || c.busca_cada === null ? SEARCH_EVERY : daysEach(c.busca_cada),
    etanol_ate: ethanolLimit(c.etanol_ate),
    // {id, dia, combustivel, litros, valor, km?, parcial?, posto?, rua?, carro?} e o nome de cada carro, quando a casa tem mais de um
    abastecimentos: readRefuels(c.abastecimentos), carros: readCars(c.carros),
    // O Encontrar lojas a cada e o Procurar os benefícios a cada (dias; 0: Nunca), com o Avisar no celular e o Quem recebe
    // as duas numa chave só, ligada de início: uma vez por mês, ou nos dias que a casa pôs em Mais opções
    lojas_em_dia: c.lojas_em_dia !== false, lojas_cada: daysEach(c.lojas_cada) || STORES_EVERY, lojas_aviso: c.lojas_aviso === true || c.ben_aviso === true, lojas_para: peopleOf(arr(c.lojas_para).length ? c.lojas_para : c.ben_para),
    ben_cada: daysEach(c.ben_cada) || STORES_EVERY, ben_aviso: c.lojas_aviso === true || c.ben_aviso === true, ben_para: peopleOf(arr(c.lojas_para).length ? c.lojas_para : c.ben_para),
    mercado_aviso: c.mercado_aviso === true, mercado_para: peopleOf(c.mercado_para),  // Alguém no mercado
    baixou_aviso: c.baixou_aviso === true, baixou_para: peopleOf(c.baixou_para),  // O Item da lista baixou de preço
    // {rede: {pct de 0,5 a 50, como?}}, o cartão da loja ou o cashback
    descontos: (function(d){ var o = {}; Object.keys(d && typeof d === 'object' ? d : {}).forEach(function(id){ var x = d[id] || {}, n = Math.round(Number(x.pct) * 10) / 10; if (n >= 0.5 && n <= 50) o[id] = {pct:n, como:cuts(String(x.como || '').trim(), 40)}; }); return o; })(c.descontos),
    cupons_meus: arr(c.cupons_meus).filter(function(k){ return k && k.beneficio && k.rede; }),
    roteiro: {paradas:Math.min(4, Math.max(1, Math.round(Number(ro.paradas)) || 2)), escopo:ro.escopo === 'acabando' ? 'acabando' : 'tudo', vale:cuts(String(ro.vale || ''), NAME) || undefined,
      // O Pedir online e o Incluir o que acabou no InventarIA saíram da Preparação; o online entra sempre que o Online está no Onde, e o
      // que acabou no InventarIA vai pelo Agora. O carro, desligado de início; o litro vazio usa a média da ANP. O carro saiu do Roteiro; o
      // guardado fica
      carro:(function(k){ k = k && typeof k === 'object' ? k : {}; var km = Number(k.km_l), li = Number(k.litro); return {ligado:k.ligado === true, km_l:km >= 3 && km <= 40 ? km : 10, combustivel:['gasolina', 'etanol', 'diesel'].indexOf(k.combustivel) >= 0 ? k.combustivel : 'gasolina', litro:li >= 1 && li <= 20 ? li : null}; })(ro.carro),
      listas:arr(ro.listas).filter(function(id, k, a){ return (idsLists[id] || id === NONE_OF_THEM) && a.indexOf(id) === k; }),  // uma ou mais; vazio: a aberta no Agora, ou a primeira
      como:(function(h){ var out = {}; Object.keys(h && typeof h === 'object' ? h : {}).forEach(function(k){ if (['pe', 'bici', 'onibus'].indexOf(h[k]) >= 0) out[k] = h[k]; }); return out; })(ro.como)},  // {pessoa: como ela vai}; de carro não fica guardado
    listas: allLists,
    ocultas: arr(c.ocultas),
    // a cor do app, da casa toda: null até a casa ter uma (a primeira vez adota a do aparelho)
    cor: typeof c.cor === 'string' ? c.cor : null,
    cor_dia: typeof c.cor_dia === 'boolean' ? c.cor_dia : null,
    usar_ia: c.usar_ia !== false,
    sensores: c.sensores === true,
    correria: typeof c.correria === 'boolean' ? c.correria : undefined,  // sem escolha, ligado quando a casa tem o CorrerIA (o servidor diz)
    opcoes: {itens_sem_preco:(c.opcoes || {}).itens_sem_preco !== false, encartes_auto:(c.opcoes || {}).encartes_auto !== false, lojas_diretas:true, folhetos:(c.opcoes || {}).folhetos !== false,
      folheto_paginas:readLimit(c.opcoes, 'folheto_paginas'), folhetos_busca:readLimit(c.opcoes, 'folhetos_busca'), encartes_busca:readLimit(c.opcoes, 'encartes_busca'),
      baixou_pct:(function(v){ return Number.isInteger(v) && v >= 1 && v <= 90 && v !== DROP_PCT ? v : undefined; })((c.opcoes || {}).baixou_pct),
      listas:allLists.length > 0 || undefined, sem_cpf_nota:(c.opcoes || {}).sem_cpf_nota === true || undefined, backup_auto:(c.opcoes || {}).backup_auto === false ? false : undefined,
      ...Object.fromEntries(Object.keys({...COPY_NUMBERS, ...HISTORY_NUMBERS, ...FREE_NUMBERS, ...VOICE_NUMBERS}).map(function(k){ return [k, (c.opcoes || {})[k]]; }))},  // O Criar backup sozinho: só o desligado fica guardado
    // Reposição: o que comprar de novo de tempos em tempos ({id, nome, cada, unidade: dia|semana|mes, desde: o dia em que o tempo começou a contar,
    // origem?: cronologia|inventario}) e as chaves de Opções (repor), desligadas de início
    reposicao: arr(c.reposicao).filter(function(x){ return x && String(x.nome || '').trim(); }).map(function(x, i){
      var n = Math.round(Number(x.cada));
      var r = {id:/^[a-z0-9]{4,20}$/.test(String(x.id || '')) ? String(x.id) : 'r' + i + Date.now().toString(36), nome:cuts(String(x.nome).trim(), NAME),
        cada:n >= 1 && n <= 365 ? n : 30, unidade:x.unidade === 'semana' || x.unidade === 'mes' ? x.unidade : 'dia',
        desde:/^\d{4}-\d{2}-\d{2}$/.test(String(x.desde || '')) ? String(x.desde) : todayISO()};
      if (x.origem === 'cronologia' || x.origem === 'inventario') r.origem = x.origem;
      if (Number(x.vezes) > 0 && Number(x.vezes) <= 999 && Number(x.vezes) !== 1) r.vezes = Number(x.vezes);  // por quantos intervalos a última compra dura
      if (x.item) r.item = cuts(String(x.item).trim(), NAME);  // o item da lista que é este, quando o nome é outro
      if (typeof x.ritmo === 'boolean') r.ritmo = x.ritmo;  // No ritmo da casa; medido: o A cada já é o das últimas compras
      if (x.medido === true) r.medido = true;
      if (x.entra === true) r.entra = true;  // entra na lista sozinho no dia; entrou: o vencimento em que já entrou
      if (/^\d{4}-\d{2}-\d{2}$/.test(String(x.entrou || ''))) r.entrou = String(x.entrou);
      if (/^\d{4}-\d{2}-\d{2}$/.test(String(x.adiado || ''))) r.adiado = String(x.adiado);  // o Já tenho por mais uma semana ou um mês
      if (x.origem === 'inventario' && /^[A-Za-z0-9_-]{1,64}$/.test(String(x.foto || ''))) r.foto = String(x.foto);  // O id do consumível
      return r;
    }),
    repor: {fora:awayOf((c.repor || {}).fora), entra:(c.repor || {}).entra === true, cronologia:(c.repor || {}).cronologia === true, inventario:(c.repor || {}).inventario === true, memoria:(c.repor || {}).memoria === true, sair:(c.repor || {}).sair === true,
      gasto:(c.repor || {}).gasto === true, gasto_cats:(function(o){ var out = {}; ['mercados', 'farmacias', 'petshops', 'online'].forEach(function(k){ if (o && typeof o === 'object' && o[k]) out[k] = String(o[k]).slice(0, 80); }); return out; })((c.repor || {}).gasto_cats),
      limite:(c.repor || {}).limite === true, limite_cat:String((c.repor || {}).limite_cat || '').slice(0, NAME),
      casa:(c.repor || {}).casa === true, sem_casa:(c.repor || {}).sem_casa === true, sem_generico:(c.repor || {}).sem_generico === true, alergia:(c.repor || {}).alergia === true, sem_alergia:(c.repor || {}).sem_alergia === true, generico:(c.repor || {}).generico === true, fotos:(c.repor || {}).fotos === true,
      icms:/^\d{1,2}(\.\d)?$/.test(String((c.repor || {}).icms || '')) ? String(c.repor.icms) : undefined},  // o do remédio, no lugar do da tabela
    // A escolha do Comparar pelo sentido (gravada pelo servidor, em Integrações) vai junto no Salvar (só Pelo CorrerIA ou desligado; a chave própria
    // saiu)
    sentido: ['correria', 'desligado'].indexOf(c.sentido) >= 0 ? c.sentido : undefined,
    preco_bom: ['correria', 'desligado'].indexOf(c.preco_bom) >= 0 ? c.preco_bom : undefined,
    // Mais › Gráficos › Ordem dos cartões (só os cartões que existem; a ordem vazia é a de sempre); A do Relatório
    graficos_ordem: cardsOnly('graficos', c.graficos_ordem), graficos_ocultos: cardsOnly('graficos', c.graficos_ocultos),
    relatorio_ordem: cardsOnly('relatorio', c.relatorio_ordem), relatorio_ocultos: cardsOnly('relatorio', c.relatorio_ocultos)
  });
}

// ---------- salvar ----------
// Opções › Atalho no celular: só dentro do Home Assistant (o servidor diz o caminho do painel); em http não há área de
// transferência, então o Copiar deixa o texto selecionado para tocar e segurar
export function renderShortcut(c){
  var sec = document.getElementById('opAtalho'), inp = document.getElementById('option-shortcut-c');
  if (!sec || !inp) return;
  sec.hidden = !c; inp.value = c || '';
}
export function iaOn(){ return !state || state.usar_ia !== false; }
// os ids guardados que existem, sem repetir (um desconhecido sai)
export function cardsOnly(screen, itemList){ return cardsChart(itemList, CARDS[screen]); }
export function peopleOf(v){ return arr(v).filter(function(x, i, a){ return /^person\.[a-z0-9_]+$/.test(x) && a.indexOf(x) === i; }); }
