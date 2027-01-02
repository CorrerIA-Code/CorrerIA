/* O que vale numa oferta: a distância, a loja e a validade. */
import { $, arr, strip } from "../core/boot.js";
import { SITE_SEARCHES } from "../core/server-data.js";
import { G, STORE, RESTR, LABEL_TAG, state, petsTotal } from "../core/state.js";
import { cuts, norm, storeKey } from "./format.js";
import { NAME } from "../shared/text-sizes.js";
import { marketLink, purchaseLink } from "./price-math.js";
import { mktOf, regional, radiusOf } from "./stores.js";

// O porquê de não haver preço online com todas desmarcadas (o NO_ONLINE_STORE do servidor). Marcada uma, o erro da busca sai
export var NO_ONLINE = 'Nenhuma loja online está marcada. Marque as que quiser em Mais › Lojas › Online.';
export function validityError(e){ return e === NO_ONLINE && state.online.marketplaces.length ? '' : e || ''; }
// Marca ou desmarca uma loja online na busca. Marcada, as linhas dela saem das escondidas: desmarcada pela linha da última busca, a loja fica nos
// dois lugares, e marcar de novo nas Integrações, ou aqui depois de outra busca, não trazia os preços
export function marketBrand(mk, on){
  strip(state.online.marketplaces, mk);
  if (!on) return;
  state.online.marketplaces.push(mk);
  if ($('search-msg').textContent === NO_ONLINE) $('search-msg').hidden = true;
  state.lojas.ignorar = state.lojas.ignorar.filter(function(id){
    var n = /^onli-/.test(id) ? norm(id.slice(5)) : '';
    return mktOf(n) !== mk || /^(ifood|rappi) /.test(n);  // a loja desmarcada dentro do iFood ou do Rappi continua escondida
  });
}
export function setFollows(id, on){
  strip(state.lojas.ignorar, id); strip(state.lojas.manter, id);
  var mk = G[id] && G[id].cat === 'online' ? mktOf(G[id].nome) : '';
  if (mk) marketBrand(mk, on);  // marketplace: liga e desliga também na busca
  if (on && regional(id)) state.online.mercados_entrega = true;
  var l = STORE[id], auto = !l || l.distancia_km == null || l.distancia_km <= radiusOf(id);
  if (on !== auto) (on ? state.lojas.manter : state.lojas.ignorar).push(id);
}
export function idOf(o){ return o.id || (o.rede + '|' + o.produto); }
// As palavras que a pessoa nunca quer ver ("energético"): em qualquer loja e em qualquer tamanho, no começo de uma palavra do produto (sem acento,
// maiúscula ou minúscula). A mesma regra do nunca_produto do servidor.
function neverTerm(o){
  var n = ' ' + norm(o.produto || '') + ' ', ts = state.perfil.nunca_produtos;
  for (var i = 0; i < ts.length; i++){ var t = norm(ts[i]); if (t && n.indexOf(' ' + t) >= 0) return ts[i]; }
  return null;
}
// a palavra que o Nunca mostrar sugere: a primeira do produto com três letras ou mais e sem números (Energético 473 ml → energético)
export function wordOf(prod){
  var ws = String(prod || '').split(/\s+/);
  for (var i = 0; i < ws.length; i++){ var w = ws[i].replace(/[.,;:!?()]/g, ''); if (w.length >= 3 && !/\d/.test(w)) return w.toLowerCase(); }
  return (norm(prod).split(' ')[0] || '').slice(0, 40);
}
export function neverProduct(t){
  t = cuts(String(t || '').trim(), NAME);
  if (!norm(t)) return false;
  if (!state.perfil.nunca_produtos.some(function(x){ return norm(x) === norm(t); })) state.perfil.nunca_produtos.push(t);
  return true;
}
export function removeNever(t){ state.perfil.nunca_produtos = state.perfil.nunca_produtos.filter(function(x){ return norm(x) !== norm(t); }); }

// por que uma oferta fica escondida (null = aparece)
export function hidden(o){
  var t = arr(o.tags), p = state.perfil;
  if (state.ocultas.indexOf(idOf(o)) >= 0) return {txt:'Você escondeu esta oferta', tipo:'oferta'};
  var tn = neverTerm(o);
  if (tn) return {txt:'Você pediu para nunca mostrar “' + tn + '”', tipo:'termo', termo:tn};
  for (var i = 0; i < p.nunca.length; i++) if (t.indexOf(p.nunca[i]) >= 0) return {txt:'Você pediu para não mostrar ' + LABEL_TAG[p.nunca[i]], tipo:'nunca', tag:p.nunca[i]};
  if (t.indexOf('bebe') >= 0 && p.criancas + p.bebes === 0) return {txt:'Não há crianças no seu perfil', tipo:'perfil'};
  if (t.indexOf('pet') >= 0){
    if (!petsTotal()) return {txt:'Não há pets no seu perfil', tipo:'perfil'};
    var critters = t.filter(function(x){ return x === 'gato' || x === 'cachorro'; });
    if (critters.length && !critters.some(function(b){ return p.pets[b] > 0; })) return {txt:'Não é para o seu pet', tipo:'perfil'};
  }
  for (var j = 0; j < RESTR.length; j++) if (p.restricoes.indexOf(RESTR[j].id) >= 0 && t.indexOf(RESTR[j].tag) >= 0) return {txt:'Você marcou ' + RESTR[j].nome.toLowerCase(), tipo:'perfil'};
  return null;
}
// O Abrir na loja da oferta: o link dela; do Mercado Livre, só o de um anúncio (MLB...), senão a busca do produto lá
export function offerLink(o){
  var u = /^https?:\/\//.test(o.fonte || '') ? o.fonte : '';
  if (u && !marketLink(o.rede, u)) u = '';  // O link da IA para um marketplace: a busca dele
  if (u && generalPage(u)){
    // A página onde a oferta foi vista (o início, o encarte), não a do produto: procura o produto no site da loja. Na busca do próprio
    // site, quando ela funcionou no teste da loja; só sem ela, no Google
    var q = String(o.produto || '').split(' · ')[0].trim(), tpl = SITE_SEARCHES[storeKey((G[o.rede] || {}).nome || '')];
    if (tpl) return {url:tpl.split('{}').join(encodeURIComponent(q)), achado:false};
    var l = purchaseLink(o.rede, o.produto, '');
    var host = ''; try { host = new URL(u).hostname.replace(/^www\./, ''); } catch {}
    if (host && /^https:\/\/www\.google\.com\//.test(l.url)) l.url = 'https://www.google.com/search?q=' + encodeURIComponent('site:' + host + ' ' + String(o.produto || '').split(' · ')[0].trim());
    return l;
  }
  return purchaseLink(o.rede, o.produto, u);
}
export function generalPage(u){
  var p;
  try { p = new URL(u).pathname.replace(/\/+$/, ''); } catch { return true; }
  var parts = p.split('/').filter(Boolean);
  return (parts.length <= 1 && !/\d/.test(p)) || /(^|\/)(ofertas?|encartes?|promocao|promocoes|folhetos?|tabloides?)$/i.test(p);
}
