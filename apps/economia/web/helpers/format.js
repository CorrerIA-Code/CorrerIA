/* Escrever dinheiro, datas, nomes e plurais. */
import { TZ } from "../core/boot.js";
import { G } from "../core/state.js";
import { BUSCAS_SITE } from "../screens/benefits.js";
import { chaveLoja } from "../screens/stores.js";
import { linkCompra, linkDoMkt } from "./price-math.js";

// o nome para comparar: sem acento, sem maiúsculas e só com letras e números. O que é só emoji ou noutro alfabeto (japonês, russo) ficava vazio,
// igual a qualquer outro assim: é ele mesmo, em minúsculas (a mesma conta do servidor)
var FORA_AZ = /[^\x00-\xbf\u2000-\u206f\u3000-\u303f\ufe00-\ufe0f]/;
var NORMS = new Map(), CHAVES = new Map();  // o nome → ele pronto: com milhares de ofertas, a mesma conta se repetia a cada pintura
export function norm(s){
  s = String(s);
  var r = NORMS.get(s);
  if (r !== undefined) return r;
  var t = s.toLowerCase();
  r = t.normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/[^a-z0-9]+/g, ' ').trim() || (FORA_AZ.test(t) ? t.replace(/\s+/g, ' ').trim() : '');
  if (NORMS.size >= 20000) NORMS.clear();
  NORMS.set(s, r);
  return r;
}
// Corta um texto por letra inteira. O slice parte ao meio o emoji que cai bem no corte, e a metade não se grava
export function corta(t, n){ t = String(t === null || t === undefined ? '' : t); return t.length > n ? Array.from(t).slice(0, n).join('') : t; }
export function chave(s){
  var r = CHAVES.get(s);
  if (r !== undefined) return r;
  r = norm(s).split(' ').slice(0, 3).join(' ');
  if (CHAVES.size >= 20000) CHAVES.clear();
  CHAVES.set(s, r);
  return r;
}

// ---------- datas (fuso de São Paulo) ----------
var DIA_SP = null;
export function hojeSP(){ return (DIA_SP = DIA_SP || new Intl.DateTimeFormat('en-CA', {timeZone:TZ, year:'numeric', month:'2-digit', day:'2-digit'})).format(new Date()); }
export function utc(iso){ var a = iso.split('-').map(Number); return Date.UTC(a[0], a[1]-1, a[2]); }
export function soma(iso, n){ return new Date(utc(iso) + n*86400000).toISOString().slice(0, 10); }
export function diasAte(iso){ return Math.round((utc(iso) - utc(hojeSP())) / 86400000); }
export function dataBR(iso){ var p = iso.split('-'); return p[2] + '/' + p[1]; }
export function dataAno(iso){ return dataBR(iso) + '/' + iso.slice(0, 4); }
var fmtDia = new Intl.DateTimeFormat('pt-BR', {timeZone:'UTC', weekday:'long', day:'2-digit', month:'2-digit'});
export function diaLongo(iso){ return fmtDia.format(new Date(utc(iso))); }
export function quando(iso){ return new Intl.DateTimeFormat('pt-BR', {timeZone:TZ, weekday:'long', day:'2-digit', month:'2-digit', hour:'2-digit', minute:'2-digit'}).format(new Date(iso)); }
export function validade(c){
  if (!c.valido_ate) return c.status === 'testar' ? {t:'Não confirmado', k:'warn'} : {t:'Sem data de validade', k:''};
  var n = diasAte(c.valido_ate);
  if (n < 0) return {t:'Vencido', k:'deal'};
  if (n === 0) return {t:'Vence hoje', k:'deal'};
  if (n <= 3) return {t:'Vence em ' + n + (n > 1 ? ' dias' : ' dia'), k:'deal'};
  if (n <= 31) return {t:'Vence em ' + n + ' dias', k:'warn'};
  return {t:'Até ' + dataAno(c.valido_ate), k:''};
}
export function pct(o){ return o.preco_normal ? Math.round((1 - o.preco_oferta / o.preco_normal) * 100) : 0; }
export function km(v){ return v == null || !isFinite(v) ? '—' : v.toFixed(1).replace('.', ',') + ' km'; }
// O Abrir na loja da oferta: o link dela; do Mercado Livre, só o de um anúncio (MLB...), senão a busca do produto lá
export function linkOferta(o){
  var u = /^https?:\/\//.test(o.fonte || '') ? o.fonte : '';
  if (u && !linkDoMkt(o.rede, u)) u = '';  // O link da IA para um marketplace: a busca dele
  if (u && paginaGeral(u)){
    // A página onde a oferta foi vista (o início, o encarte), não a do produto: procura o produto no site da loja 1.36.3: na busca do próprio site,
    // quando ela funcionou no teste da loja; só sem ela, no Google
    var q = String(o.produto || '').split(' · ')[0].trim(), tpl = BUSCAS_SITE[chaveLoja((G[o.rede] || {}).nome || '')];
    if (tpl) return {url:tpl.split('{}').join(encodeURIComponent(q)), achado:false};
    var l = linkCompra(o.rede, o.produto, '');
    var host = ''; try { host = new URL(u).hostname.replace(/^www\./, ''); } catch {}
    if (host && /^https:\/\/www\.google\.com\//.test(l.url)) l.url = 'https://www.google.com/search?q=' + encodeURIComponent('site:' + host + ' ' + String(o.produto || '').split(' · ')[0].trim());
    return l;
  }
  return linkCompra(o.rede, o.produto, u);
}
function paginaGeral(u){
  var p;
  try { p = new URL(u).pathname.replace(/\/+$/, ''); } catch { return true; }
  var partes = p.split('/').filter(Boolean);
  return (partes.length <= 1 && !/\d/.test(p)) || /(^|\/)(ofertas?|encartes?|promocao|promocoes|folhetos?|tabloides?)$/i.test(p);
}
