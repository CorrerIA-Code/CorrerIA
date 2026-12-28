/* O que vale numa oferta: a distância, a loja e a validade. */
import { $, arr, tira } from "../core/boot.js";
import { G, LOJA, RESTR, ROTULO_TAG, estado, petsTotal } from "../core/state.js";
import { regional } from "../screens/offers.js";
import { kmEntrega } from "../screens/settings-options.js";
import { mktDe } from "../screens/stores.js";
import { corta, norm } from "./format.js";

// o raio que vale para a loja: o da casa; para o mercado da região que entrega (em Online), o de entrega
export function raioDe(id){ return G[id] && G[id].cat === 'online' ? (kmEntrega() || estado.raio_km) : estado.raio_km; }
// O porquê de não haver preço online com todas desmarcadas (o SEM_LOJA_ONLINE do servidor). Marcada uma, o erro da busca sai
export var SEM_ONLINE = 'Nenhuma loja online está marcada. Marque as que quiser em Mais › Lojas › Online.';
export function erroVale(e){ return e === SEM_ONLINE && estado.online.marketplaces.length ? '' : e || ''; }
// Marca ou desmarca uma loja online na busca. Marcada, as linhas dela saem das escondidas: desmarcada pela linha da última busca, a loja fica nos
// dois lugares, e marcar de novo nas Integrações, ou aqui depois de outra busca, não trazia os preços
export function marcaMkt(mk, on){
  tira(estado.online.marketplaces, mk);
  if (!on) return;
  estado.online.marketplaces.push(mk);
  if ($('buscaMsg').textContent === SEM_ONLINE) $('buscaMsg').hidden = true;
  estado.lojas.ignorar = estado.lojas.ignorar.filter(function(id){
    var n = /^onli-/.test(id) ? norm(id.slice(5)) : '';
    return mktDe(n) !== mk || /^(ifood|rappi) /.test(n);  // a loja desmarcada dentro do iFood ou do Rappi continua escondida
  });
}
export function setAcompanha(id, on){
  tira(estado.lojas.ignorar, id); tira(estado.lojas.manter, id);
  var mk = G[id] && G[id].cat === 'online' ? mktDe(G[id].nome) : '';
  if (mk) marcaMkt(mk, on);  // marketplace: liga e desliga também na busca
  if (on && regional(id)) estado.online.mercados_entrega = true;
  var l = LOJA[id], auto = !l || l.distancia_km == null || l.distancia_km <= raioDe(id);
  if (on !== auto) (on ? estado.lojas.manter : estado.lojas.ignorar).push(id);
}
export function catAtiva(id){ return G[id] && estado.categorias.indexOf(G[id].cat) >= 0; }
export function idOf(o){ return o.id || (o.rede + '|' + o.produto); }
// As palavras que a pessoa nunca quer ver ("energético"): em qualquer loja e em qualquer tamanho, no começo de uma palavra do produto (sem acento,
// maiúscula ou minúscula). A mesma regra do nunca_produto do servidor.
function termoNunca(o){
  var n = ' ' + norm(o.produto || '') + ' ', ts = estado.perfil.nunca_produtos;
  for (var i = 0; i < ts.length; i++){ var t = norm(ts[i]); if (t && n.indexOf(' ' + t) >= 0) return ts[i]; }
  return null;
}
// a palavra que o Nunca mostrar sugere: a primeira do produto com três letras ou mais e sem números (Energético 473 ml → energético)
export function palavraDe(prod){
  var ws = String(prod || '').split(/\s+/);
  for (var i = 0; i < ws.length; i++){ var w = ws[i].replace(/[.,;:!?()]/g, ''); if (w.length >= 3 && !/\d/.test(w)) return w.toLowerCase(); }
  return (norm(prod).split(' ')[0] || '').slice(0, 40);
}
export function nuncaProduto(t){
  t = corta(String(t || '').trim(), 40);
  if (!norm(t)) return false;
  if (!estado.perfil.nunca_produtos.some(function(x){ return norm(x) === norm(t); })) estado.perfil.nunca_produtos.push(t);
  return true;
}
export function tiraNunca(t){ estado.perfil.nunca_produtos = estado.perfil.nunca_produtos.filter(function(x){ return norm(x) !== norm(t); }); }

// por que uma oferta fica escondida (null = aparece)
export function escondida(o){
  var t = arr(o.tags), p = estado.perfil;
  if (estado.ocultas.indexOf(idOf(o)) >= 0) return {txt:'Você escondeu esta oferta', tipo:'oferta'};
  var tn = termoNunca(o);
  if (tn) return {txt:'Você pediu para nunca mostrar “' + tn + '”', tipo:'termo', termo:tn};
  for (var i = 0; i < p.nunca.length; i++) if (t.indexOf(p.nunca[i]) >= 0) return {txt:'Você pediu para não mostrar ' + ROTULO_TAG[p.nunca[i]], tipo:'nunca', tag:p.nunca[i]};
  if (t.indexOf('bebe') >= 0 && p.criancas + p.bebes === 0) return {txt:'Não há crianças no seu perfil', tipo:'perfil'};
  if (t.indexOf('pet') >= 0){
    if (!petsTotal()) return {txt:'Não há pets no seu perfil', tipo:'perfil'};
    var bichos = t.filter(function(x){ return x === 'gato' || x === 'cachorro'; });
    if (bichos.length && !bichos.some(function(b){ return p.pets[b] > 0; })) return {txt:'Não é para o seu pet', tipo:'perfil'};
  }
  for (var j = 0; j < RESTR.length; j++) if (p.restricoes.indexOf(RESTR[j].id) >= 0 && t.indexOf(RESTR[j].tag) >= 0) return {txt:'Você marcou ' + RESTR[j].nome.toLowerCase(), tipo:'perfil'};
  return null;
}
