/* As contas do preço de um item: escolher a oferta, comparar a unidade e o ritmo. */
import { toast } from "../api/server.js";
import { fmtDiaSP } from "../components/ai-usage.js";
import { PRAZO_MAX } from "../components/custom-field.js";
import { IC_PICK } from "../components/icons.js";
import { PARECIDOS, PROCURADOS } from "../components/nav.js";
import { TZ, arr, brl, esc } from "../core/boot.js";
import { chipNovo, tudo } from "../core/navigation.js";
import { acompanha, salvar } from "../core/save.js";
import { D, G, MODO, SETORES, estado, exemplo, petsTotal } from "../core/state.js";
import { SIM_SALVOS } from "../screens/benefits.js";
import { itemDaLista } from "../screens/chat.js";
import { opcoesTamanho } from "../screens/compare.js";
import { pintaHist, vaiProHistorico } from "../screens/history.js";
import { DET_ABERTO } from "../screens/list-item.js";
import { juntaE } from "../screens/lists.js";
import { regional } from "../screens/offers.js";
import { repDias } from "../screens/restock.js";
import { mktDe } from "../screens/stores.js";
import { dataAno, dataBR, diaLongo, diasAte, hojeSP, norm, soma, utc } from "./format.js";
import { catAtiva } from "./offers.js";

// ===== Minha lista =====
export function ritmo(compras){
  var c = arr(compras).toSorted();
  if (!c.length) return {txt:'', dias:null};  // a explicação aparece uma vez só, acima da lista
  if (c.length < 2) return {txt:'Última compra em ' + dataBR(c[0]) + '.', dias:null};
  var soma_ = 0; for (var i = 1; i < c.length; i++) soma_ += (utc(c[i]) - utc(c[i-1])) / 86400000;
  var media = Math.max(1, Math.round(soma_ / (c.length - 1)));
  var dias = diasAte(soma(c[c.length - 1], media));
  var fim = dias < 0 ? 'já deve ter acabado' : dias === 0 ? 'deve acabar hoje' : dias === 1 ? 'deve acabar amanhã' : 'deve acabar em ' + dias + ' dias';
  return {txt:'Você compra a cada ~' + media + (media === 1 ? ' dia · ' : ' dias · ') + fim, dias:dias, media:media};
}
// Nada se compara entre setores (álcool de 30 ml da farmácia e galão de 5 L do atacado são compras diferentes). Cada item fica num setor: o
// escolhido (mercado, farmácia ou pet shop) ou, sem escolha, o das lojas físicas em que ele mais aparece; as lojas online valem com qualquer um
function setorEscolhido(produto){
  var k = norm(produto), it = estado.lista.filter(function(i){ return norm(i.produto) === k; })[0];
  return it && SETORES[it.setor] ? it.setor : '';
}
function setorAuto(cru){
  var conta = {}, base = {};
  var soma = function(id, b){ var c = catDe(id); if (!SETORES[c] || !catAtiva(id) || !acompanha(id)) return; conta[c] = (conta[c] || 0) + 1; base[c] = (base[c] || 0) + b; };
  Object.keys((cru && cru.precos) || {}).forEach(function(id){ soma(id, 1); });
  arr(cru && cru.tamanhos).forEach(function(t){ soma(t.rede, 0); });
  return Object.keys(SETORES).filter(function(c){ return conta[c]; }).sort(function(a, b){ return (conta[b] - conta[a]) || (base[b] - base[a]); })[0] || '';
}
export function setorDe(produto){ return setorEscolhido(produto) || setorAuto(itemCru(produto)); }
export function catDe(id){ return (G[id] || {}).cat || ''; }
export function noSetor(s){ return function(id){ var c = catDe(id); return !s || c === s || c === 'online'; }; }
// O item que entrou na lista (novo ou de volta do Histórico) só mostra o preço visto depois disso: um preço de antes daria a falsa ideia de que é o
// de agora. A marca é a hora do servidor dos dados de agora (sem depender do relógio do celular): só vale o preço visto por uma busca depois dela
export function marcaDesde(){ return String((D && !exemplo && (D.atualizado_em || D.gerado_em)) || new Date().toISOString()); }
function desdeDe(produto){
  var k = norm(produto), it = estado.lista.filter(function(i){ return norm(i.produto) === k; })[0];
  return it && it.desde ? Date.parse(it.desde) || 0 : 0;
}
function itemCru(produto){
  var k = norm(produto), cru = arr(D.lista).filter(function(i){ return norm(i.produto) === k; })[0], d = desdeDe(produto);
  if (!cru || !d) return cru;
  var vistos = cru.vistos || {}, precos = {};
  Object.keys(cru.precos || {}).forEach(function(id){ if (vistos[id] && Date.parse(vistos[id].em) > d) precos[id] = cru.precos[id]; });
  return Object.keys(precos).length ? Object.assign({}, cru, {precos:precos}) : null;
}
export function itemDe(produto){
  var cru = itemCru(produto), s = setorDe(produto);
  if (!cru || !s) return cru;
  var ok = noSetor(s), dele = function(id){ return catDe(id) === s; };
  var precos = {}, links = Object.assign({}, cru.links || {});
  Object.keys(cru.precos || {}).forEach(function(id){ if (ok(id)) precos[id] = cru.precos[id]; });
  var tams = arr(cru.tamanhos).filter(function(t){ return ok(t.rede); });
  var out = Object.assign({}, cru, {precos:precos, tamanhos:tams, similares:arr(cru.similares).filter(function(x){ return ok(x.rede); })});
  // nenhuma loja do setor no tamanho de sempre, mas em outros tamanhos: o mais comum deles vira o de sempre
  var outros = tams.filter(function(t){ return dele(t.rede) && Number(t.quantidade) > 0; });
  if (!cru.base || Object.keys(precos).some(dele) || !outros.length) return out;
  var conta = {};
  outros.forEach(function(t){ conta[Number(t.quantidade)] = (conta[Number(t.quantidade)] || 0) + 1; });
  var q = Object.keys(conta).map(Number).sort(function(a, b){ return (conta[b] - conta[a]) || a - b; })[0];
  var novosP = {}, novosT = [], q0 = Number(cru.base.quantidade);
  var sn = cru.sites_novos || {};
  Object.keys(precos).forEach(function(id){  // os do tamanho de antes (online) viram outro tamanho
    var v = precos[id], t = {rede:id, quantidade:q0, preco:Number(v && typeof v === 'object' ? v.preco : v)};
    if (v && typeof v === 'object' && 'frete' in v){ t.frete = v.frete; if (v.prazo_dias != null) t.prazo_dias = v.prazo_dias; }
    if (v && v.obs) t.embalagem = v.obs;
    if (links[id]) t.fonte = links[id];
    if (sn[id]) t.site_novo = sn[id];
    novosT.push(t);
  });
  tams.forEach(function(t){
    if (t.site_novo || !igualQ(Number(t.quantidade), q)){ novosT.push(t); return; }  // O de um site novo nunca é o de sempre
    novosP[t.rede] = 'frete' in t ? {preco:t.preco, frete:t.frete, prazo_dias:t.prazo_dias} : {preco:t.preco, obs:t.embalagem || ''};
    if (t.fonte) links[t.rede] = t.fonte; else delete links[t.rede];
  });
  return Object.assign(out, {base:Object.assign({}, cru.base, {quantidade:q}), precos:novosP, tamanhos:novosT, links:links});
}
// onde comprar: o link que a busca trouxe ou, sem ele, a busca do produto na própria loja
// 1.36.12: o link que a IA dá para um marketplace (Americanas, Amazon, Magalu…) muitas vezes não abre o produto (um
// anúncio inventado ou fora do ar: "nenhum resultado encontrado"). Nele, só o de um anúncio do Mercado Livre (MLB…) ou
// da Shopee vale; o resto vira Procurar, na busca do próprio marketplace
export function linkDoMkt(id, u){
  var m = mktDe((G[id] || {}).nome || '');  // o id do marketplace pelo nome da loja ('' numa loja que não é marketplace)
  return !m || (m === 'mercadolivre' && /MLB-?\d{6,}/i.test(u)) || (m === 'shopee' && /-i\.\d+\.\d+/.test(u)) || (m === 'aliexpress' && /\/item\/\d{6,}\.html/.test(u)) || (m === 'amazon' && /\/dp\/[A-Z0-9]{10}/i.test(u));
}
export function linkCompra(id, produto, link){
  if (/^https?:\/\//.test(link || '')) return {url:link, achado:true};
  var nome = (G[id] || {}).nome || '', n = norm(nome), q = String(produto || '').split(' · ')[0].trim();
  var base = n.indexOf('mercado livre') >= 0 ? 'https://lista.mercadolivre.com.br/' + norm(q).replace(/ /g, '-')
    : n.indexOf('amazon') >= 0 ? 'https://www.amazon.com.br/s?k=' + encodeURIComponent(q)
    : n.indexOf('shopee') >= 0 ? 'https://shopee.com.br/search?keyword=' + encodeURIComponent(q)
    : n.indexOf('aliexpress') >= 0 ? 'https://pt.aliexpress.com/wholesale?SearchText=' + encodeURIComponent(q)
    : n.indexOf('magalu') >= 0 || n.indexOf('magazine') >= 0 ? 'https://www.magazineluiza.com.br/busca/' + encodeURIComponent(q) + '/'
    : n.indexOf('americanas') === 0 ? 'https://www.americanas.com.br/busca/' + norm(q).replace(/ /g, '-')
    : n.indexOf('casas bahia') === 0 ? 'https://www.casasbahia.com.br/' + norm(q).replace(/ /g, '-') + '/b'
    : n.indexOf('carrefour') === 0 ? 'https://mercado.carrefour.com.br/s?q=' + encodeURIComponent(q)
    : n.indexOf('sam') === 0 && n.indexOf('club') > 0 ? 'https://www.samsclub.com.br/s?q=' + encodeURIComponent(q)
    : 'https://www.google.com/search?q=' + encodeURIComponent(nome.replace(/^(iFood|Rappi) · /, '') + ' ' + q);
  return {url:base, achado:false};
}
export function abreLink(l, cls, dentro, mais){
  return '<a class="' + cls + '" href="' + esc(l.url) + '" target="_blank" rel="noopener"' + (mais || '') + '>' + dentro + '</a>';
}
export var ICO_ABRIR = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M14 4h6v6M20 4l-9 9M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5"/></svg>';
export var IC_REMEDIO = '<svg viewBox="0 0 24 24" aria-hidden="true">' + IC_PICK.farmacias + '</svg>', IC_LEVAR = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 2h8l5 5v13a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2z"/><path d="M14 2v5h5M8 13h7M8 17h5"/></svg>';
export function setaLink(l){ return '<span class="i-abrir">' + (l.achado ? 'Abrir' : 'Procurar') + ' <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M14 4h6v6M20 4l-9 9M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5"/></svg></span>'; }
// O preço que não veio na última busca diz o dia em que foi visto. A última é a de todos (gerado_em) ou a só do item (o preço mais novo dele); a que
// passa da meia-noite é uma só: 1 hora de folga. O servidor faz a mesma conta para o CorrerIA (vistos_antes)
export function vistoEm(produto, id){
  var vs = (itemDe(produto) || {}).vistos || {}, t = vs[id] ? +new Date(vs[id].em) : 0;
  if (!t) return '';
  var ult = Math.max.apply(null, Object.keys(vs).map(function(r){ return +new Date(vs[r].em) || 0; }).concat(+new Date(D.gerado_em) || 0));
  var dia = ult - t > 36e5 ? fmtDiaSP.format(new Date(t)) : '';
  return dia && dia < fmtDiaSP.format(new Date(ult)) ? 'visto em ' + dataBR(dia) : '';
}
export function vistoHtml(produto, id, antes){ var d = vistoEm(produto, id); return d ? (antes || '') + '<small class="i-visto">' + d + '</small>' : ''; }
export function precosDe(produto){
  var item = itemDe(produto);
  if (!item || !item.precos) return [];
  // O preço à parte (sem tamanho, ou fora do comum: um kit) não entra; o parecido (a busca solta) vem depois dos achados pelo nome e nunca é o mais
  // barato deles. Tudo o que o cartão diz (o mais barato, a economia, o por litro do item nos Similares e no Comparar tamanhos) sai desta lista
  var links = item.links || {}, vistos = item.vistos || {}, ap = item.a_parte || {}, par = arr(PARECIDOS[norm(produto)]);
  return Object.keys(item.precos).filter(function(id){ return catAtiva(id) && acompanha(id) && !ap[id]; })
    .map(function(id){
      var x = precoDe(id, item.precos[id]);
      x.link = links[id] || '';
      if (vistos[id]){ x.via = vistos[id].via; x.em = vistos[id].em; }
      if (x.link && x.via === 'web' && !linkDoMkt(id, x.link)) x.link = '';  // Preço da IA num marketplace: Procurar nele
      if (G[id] && par.indexOf(G[id].nome) >= 0) x.parecido = true;
      return x;
    }).filter(function(x){ return x.v > 0; }).sort(function(a, b){ return (a.parecido ? 1 : 0) - (b.parecido ? 1 : 0) || a.v - b.v; });
}
// O preço que veio sem tamanho, ou com o preço por litro mais de 3 vezes o dos outros (um kit), aparece numa linha à parte, com o porquê, fora das
// contas 1.144.0: e o preço baixo demais (o erro da loja) e o muito diferente do único outro, que pede para conferir
var PQ_A_PARTE = {kit:'preço fora do comum: pode ser um kit', baixo:'preço baixo demais: confira na loja', confira:'os preços estão muito diferentes: confira'};
// E o de um site com menos de 6 meses (o servidor diz: a_parte «novo» e o dia em sites_novos), com os outros tamanhos dele
function aParteDe(produto){
  var item = itemDe(produto), ap = (item && item.a_parte) || {}, links = (item && item.links) || {}, sn = (item && item.sites_novos) || {};
  var serve = function(id){ return catAtiva(id) && acompanha(id) && G[id]; };
  return Object.keys(ap).filter(function(id){ return item.precos[id] != null && serve(id); })
    .map(function(id){ var x = precoDe(id, item.precos[id]); x.link = links[id] || ''; x.motivo = ap[id]; x.novo = sn[id]; return x; })
    .concat(arr(item && item.tamanhos).filter(function(t){ return t.site_novo && serve(t.rede); }).map(function(t){
      var x = precoDe(t.rede, t); x.link = t.fonte || ''; x.obs = t.embalagem || ''; x.novo = t.site_novo; x.tam = item.base ? medidaTxt(Number(t.quantidade), item.base) : ''; return x; }))
    .filter(function(x){ return x.v > 0; });
}
export function blocoAParte(x){
  var a = aParteDe(x.it.produto);
  return a.map(function(y){
    return '<p class="i-sub i-aparte num">' + abreLink(linkCompra(y.id, y.obs || x.it.produto, y.link), 'i-txtlink', esc(G[y.id].nome)) + (y.tam ? ' · ' + esc(y.tam) : '') + ' · ' + brl.format(y.v)
      + (y.online ? esc(freteTxt(y, true)) : '') + (y.novo ? ' ' + chipNovo(y.novo) + ' <span class="i-aparte-por">existe desde ' + dataAno(y.novo) + ': confira a loja antes de comprar</span>'
        : ' · <span class="i-aparte-por">' + (PQ_A_PARTE[y.motivo] || 'tamanho não informado') + '</span>') + vistoHtml(x.it.produto, y.id, ' · ') + '</p>';
  }).join('');
}
// Onde o Buscar item procurou, as lojas que não acharam nada, as que não responderam e a IA no online
function procuradoTxt(produto){
  var d = PROCURADOS[norm(produto)];
  if (!d) return '';
  var ls = arr(d.achou).concat(arr(d.nada).map(function(n){ return n + ' (nada)'; }), arr(d.falhou).map(function(n){ return n + ' (sem resposta)'; }));
  var ia = d.ia || {}, mk = arr(ia.mkts), mkTxt = juntaE(mk);
  // Com todas as lojas online pela API, os nomes delas já estão na lista; com nenhuma marcada, isso, e não «a IA»
  var iaTxt = ia.estado === 'ok' ? mkTxt + ' pela IA' : ia.estado === 'falhou' ? 'a IA não respondeu' : ia.estado === 'desligada' ? 'online pela IA: a IA está desligada'
    : ia.estado === 'pela_api' ? '' : ia.estado === 'nenhuma' ? 'nenhuma loja online marcada (Mais › Lojas)' : 'online pela IA: desligado (Mais › Lojas)';
  var txt = [ls.join(', '), iaTxt].filter(Boolean).join(' · ');
  return txt ? '<p class="i-sub i-procurado">' + esc(txt) + '</p>' : '';
}
// Os dois num grupo recolhido, como os Similares
export function blocoProcurado(produto, pe){
  var t = procuradoTxt(produto);
  if (!t && !pe) return '';
  var k = norm(produto) + '|proc';
  return '<details class="i-det i-proc" data-det="' + esc(k) + '"' + (DET_ABERTO[k] ? ' open' : '') + '><summary>'
    + '<svg class="det-ic" viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/></svg>Procurado em</summary>'
    + '<div class="i-tam">' + t + (pe ? '<p class="i-sub i-foot">' + pe + '</p>' : '') + '</div></details>';
}
// O desconto fixo da loja (Mais › Lojas › Desconto: o cartão da loja, o cashback): sai do preço, não do frete, e vale em tudo (o mais barato, o
// tamanho que compensa, o roteiro): sem um desconto pela rede, o do nome da loja (descChave), o da loja que ainda não tem a rede: o marketplace que
// a busca não trouxe e a loja posta à mão
export var DESC_NOME = {};
export function descChave(nome){ return 'nome:' + norm(nome); }
export function descNome(id){ return G[id] ? G[id].nome : DESC_NOME[id] || ''; }
export function descDe(id){
  var ds = estado.descontos || {}, d = ds[id], n = descNome(id);
  if (!(d && d.pct > 0) && n) d = ds[descChave(n)];
  return d && d.pct > 0 ? d : null;
}
export function comDesc(id, v){ var d = descDe(id); return d && v ? Math.round(v * (1 - d.pct / 100) * 100) / 100 : v; }
export function pctTxt(n){ return String(n).replace('.', ','); }
function precoDe(id, v){
  var d = descDe(id), x;
  if (v && typeof v === 'object' && 'frete' in v){
    var pr = comDesc(id, Number(v.preco) || 0), fr = Number(v.frete) || 0;
    x = {id:id, v:Math.round((pr + fr) * 100) / 100, preco:pr, frete:fr, carrinho:v.frete == null, prazo:v.prazo_dias == null ? null : Number(v.prazo_dias), obs:v.obs || '', online:true};
  } else if (v && typeof v === 'object'){  // loja com preço de clube: vale só para quem é do clube
    var pn = Number(v.preco) || 0, cl = Number(v.clube) || 0, socio = estado.clubes.indexOf(id) >= 0, temClube = cl > 0 && (!pn || cl < pn);
    x = {id:id, v:comDesc(id, socio && temClube ? cl : pn), clube:socio && temClube, precoClube:temClube ? comDesc(id, cl) : 0, socio:socio, obs:v.obs || ''};
  } else x = {id:id, v:comDesc(id, Number(v))};
  if (d) x.desc = d.pct;
  return x;
}
// frete de um preço online: "(frete R$ 9,90)", "(frete grátis)" ou "(frete no carrinho)"
export function freteTxt(o, curto){
  if (o.carrinho) return curto ? ' + frete' : ' (frete no carrinho)';
  return o.frete ? (curto ? ' com frete' : ' (frete ' + brl.format(o.frete) + ')') : (curto ? ' frete grátis' : ' (frete grátis)');
}
// compensa pedir online ou comprar na loja?
export function decisaoOnline(r, p, dc){
  var avulso = !!dc;
  var loja = p.filter(function(y){ return !y.online; })[0], net = p.filter(function(y){ return y.online; })[0];
  if (!net) return '';
  if (dc && !dc.online && dc.porBase < net.v - 0.004){
    return '<div class="i-online"><span class="dchip">Compra na loja</span><p>' + esc('Avulso online: ' + brl.format(net.v) + ' na ' + G[net.id].nome + freteTxt(net)) + '</p>'
      + '<p class="i-nota">' + esc(dc.como + ' na ' + G[dc.id].nome + ' sai ' + brl.format(dc.porUn) + ' por ' + dc.un + '; o avulso online, ' + brl.format(net.v / dc.q0) + ' por ' + dc.un + '.') + '</p></div>';
  }
  var dia = function(n){ return n + (n > 1 ? ' dias' : ' dia'); };
  var linha = (avulso ? 'Avulso online: ' : 'Online: ') + brl.format(net.v) + ' na ' + G[net.id].nome + freteTxt(net)
    + (net.prazo != null ? (net.prazo === 0 ? ', chega hoje' : ', chega em ' + dia(net.prazo)) : '') + (net.obs ? ' · ' + net.obs : '');  // Sem "preço visto … pela busca na web": o pé do cartão já diz de quando são os preços
  var chip, nota = '';
  // data limite para o pedido chegar antes de acabar (um dia de folga)
  var pedirAte = r.dias != null && net.prazo != null ? soma(hojeSP(), r.dias - net.prazo - 1) : null;
  if (!loja){ chip = '<span class="dchip on">Só online</span>'; }
  else if (net.v < loja.v){
    var dif = brl.format(loja.v - net.v);
    if (r.dias != null && net.prazo != null && net.prazo > r.dias){
      chip = '<span class="dchip warn">Compra na loja agora</span>';
      var prox = r.media ? soma(hojeSP(), r.media - net.prazo - 1) : null;
      nota = 'Online sai ' + dif + ' mais barato, mas chega depois de acabar.' + (prox ? ' Na próxima, peça até ' + diaLongo(prox) + '.' : '');
    } else if (net.carrinho){
      chip = '<span class="dchip">Confira o frete</span>';
      nota = 'Online sai ' + dif + ' mais barato antes do frete, que só aparece no carrinho' + (regional(net.id) ? ' (no mercado, costuma ser grátis acima de um valor de compra)' : '') + '.';
    } else {
      chip = '<span class="dchip on">Compensa pedir</span>';
      nota = 'Economiza ' + dif + ' pedindo online.' + (pedirAte && diasAte(pedirAte) >= 0 ? ' Peça até ' + diaLongo(pedirAte) + ' para chegar antes de acabar.' : '');
    }
  } else {
    chip = '<span class="dchip">Compra na loja</span>';
    nota = net.carrinho ? 'Mesmo antes do frete, o online sai ' + brl.format(net.v - loja.v) + ' mais caro que na loja.'
      : net.frete ? 'Com o frete de ' + brl.format(net.frete) + ', o online sai ' + brl.format(net.v - loja.v) + ' mais caro.'
      : 'Mesmo com frete grátis, o online sai ' + brl.format(net.v - loja.v) + ' mais caro que na loja.';
  }
  return '<div class="i-online">' + chip + '<p>' + esc(linha) + '</p>' + (nota ? '<p class="i-nota">' + esc(nota) + '</p>' : '') + '</div>';
}
// ===== Melhor tamanho: 1 L, 5 L ou 5 × 1 L? ===== 1.36.9: mes, para quem compra só para o mês. O do Outro fica como o número e a unidade («45dia»,
// «3mes»)
export var ESTOQUE_ID = [{id:'mes', n:1, un:'mes'}, {id:'pouco', n:2, un:'mes'}, {id:'normal', n:6, un:'mes'}, {id:'bastante', n:12, un:'mes'}];
export function outroEstoque(v){ var m = /^([1-9]\d{0,2})(dia|semana|mes)$/.exec(String(v || '')); return m && Number(m[1]) <= PRAZO_MAX[m[2]] ? {n:Number(m[1]), un:m[2]} : null; }
export function estoqueDe(v){ return ESTOQUE_ID.filter(function(p){ return p.id === v; })[0] || outroEstoque(v) || ESTOQUE_ID[2]; }
export function estoqueDias(v){ var p = estoqueDe(v); return p.id === 'bastante' ? 365 : repDias({cada:p.n, unidade:p.un}); }
function fmtQ(q){ return String(Math.round(q * 1000) / 1000).replace('.', ','); }
export function medidaTxt(q, b){
  if (b.unidade === 'L' && q < 1) return fmtQ(q * 1000) + ' ml';
  if (b.unidade === 'kg' && q < 1) return fmtQ(q * 1000) + ' g';
  if (b.unidade === 'un') return fmtQ(q) + ' ' + (b.rotulo ? b.rotulo + (q > 1 ? 's' : '') : (q > 1 ? 'unidades' : 'unidade'));
  return fmtQ(q) + ' ' + b.unidade;
}
export function porUn(total, q, b){ return brl.format(total / q) + (b.unidade === 'un' ? ' por ' + (b.rotulo || 'unidade') : '/' + b.unidade); }
// A medida de comparar é sempre a de costume (quilo, litro, metro ou unidade), nunca o tamanho de sempre do item (400 g, 30 ml)
export function nomeUn(b){ return b.unidade === 'un' ? (b.rotulo || 'unidade') : b.unidade === 'L' ? 'litro' : b.unidade === 'kg' ? 'quilo' : 'metro'; }
export function tempoTxt(d){ return d <= 1 ? 'um dia' : 'uns ' + (d < 45 ? d + ' dias' : Math.round(d / 30) + ' meses'); }
// Quem consome o item, de Configurações › Casa: as pessoas (bebê conta meia) ou, num item de pet shop, os pets
export function quemConsome(it){
  var p = estado.perfil, pet = setorDe(it.produto) === 'petshops';
  var n = pet ? petsTotal() : (Number(p.adultos) || 0) + (Number(p.criancas) || 0) + (Number(p.bebes) || 0) * 0.5;
  n = Math.max(1, n);
  var k = Math.round(n);
  return {n:n, txt:pet ? (k > 1 ? k + ' pets' : '1 pet') : (k > 1 ? k + ' pessoas' : '1 pessoa')};
}
export function igualQ(a, b){ return Math.abs(a - b) <= b * 0.01; }
// "Escolher esse": a pessoa fixa uma loja (e um tamanho) para o item, mesmo que não seja o mais barato
export var SVG_ESC = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg>';
export function ehEscolha(it, id, q, obs){
  var e = it.escolha, info = itemDe(it.produto), q0 = info && info.base ? Number(info.base.quantidade) : null;
  if (!e || e.rede !== id || e.sim) return false;
  var qq = q && q0 && !igualQ(q, q0) ? q : null;
  return (e.q || null) === null ? qq === null : !!(qq && igualQ(qq, e.q) && (!e.obs || !obs || norm(e.obs) === norm(obs)));
}
export function botaoEscolher(it, id, q, obs, rotulo){
  var on = ehEscolha(it, id, q, obs), i = estado.lista.indexOf(it);
  return '<button type="button" class="esc-btn" data-esc-i="' + i + '" data-esc-rede="' + esc(id) + '" data-esc-q="' + (q || '') + '" data-esc-obs="' + esc(obs || '') + '" aria-pressed="' + on + '" aria-label="' + esc((on ? 'Escolhido: ' : 'Escolher: ') + rotulo) + '" title="' + (on ? 'Sua escolha' : 'Escolher esse') + '">' + SVG_ESC + '</button>';
}
export function escolhaDe(it, p){  // a escolha guardada, com o preço da última busca (null se a loja não trouxe)
  var e = it.escolha; if (!e || !G[e.rede] || !acompanha(e.rede)) return null;
  if (e.sim){  // um similar da mesma seção da loja ("sobrecoxa" no lugar da "coxinha da asa")
    var s = similaresDe(it).filter(function(z){ return ehSim(it, z); })[0];
    return s ? {y:{id:s.rede, v:Number(s.preco), preco:Number(s.preco), frete:0, online:false, obs:s.nome, link:s.fonte || '', novo:s.site_novo}, emb:s.nome, total:Number(s.preco), q:Number(s.quantidade), sim:true} : null;
  }
  if (!e.q){  // A escolha da pessoa vale também num site novo, com a etiqueta
    var y = p.concat(aParteDe(it.produto).filter(function(z){ return z.novo && !z.tam; })).filter(function(z){ return z.id === e.rede; })[0];
    return y ? {y:y, emb:'', total:y.v} : null;
  }
  var info = itemDe(it.produto); if (!info || !info.base) return null;
  var ops = opcoesTamanho(info, p, true).filter(function(o){ return o.id === e.rede && igualQ(o.q, e.q); });
  var o = ops.filter(function(o){ return !e.obs || norm(o.obs || o.emb) === norm(e.obs); })[0] || ops[0];
  return o ? {y:{id:o.id, v:o.total, preco:o.preco, frete:o.frete, carrinho:o.carrinho, online:o.online, obs:o.obs || o.emb, link:o.link, novo:o.novo}, emb:o.emb || medidaTxt(o.q, info.base), total:o.total, q:o.q} : null;
}
// Similares: produtos da mesma seção da loja (Açougue › Aves) mais em conta pelo preço do quilo ou litro, só para o item que pediu
export var SVG_SIM = '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3.5" y="7" width="10" height="10" rx="2"/><path d="M10.5 4h8a2 2 0 0 1 2 2v8"/><path d="M6.5 12h4"/></svg>';
// os da última busca; sem eles, os guardados de uma busca de antes (simSalvoEm diz de quando)
export function simSalvoEm(it){
  var info = itemDe(it.produto), sv = SIM_SALVOS[it.produto], d = desdeDe(it.produto);
  // Os guardados de antes de o item entrar na lista ficam de fora (preço antigo)
  var antigo = d && sv && String(sv.em || '') <= new Intl.DateTimeFormat('en-CA', {timeZone:TZ, year:'numeric', month:'2-digit', day:'2-digit'}).format(new Date(d));
  return !arr(info && info.similares).length && sv && arr(sv.itens).length && !antigo ? String(sv.em || '') : '';
}
export function similaresDe(it){
  var info = itemDe(it.produto), lst = arr(info && info.similares);
  if (simSalvoEm(it)) lst = arr(SIM_SALVOS[it.produto].itens);
  var ok = noSetor(setorDe(it.produto));
  return lst.filter(function(s){ return s && G[s.rede] && catAtiva(s.rede) && acompanha(s.rede) && ok(s.rede) && Number(s.preco) > 0 && Number(s.quantidade) > 0 && s.nome; });
}
// O nome do item, sem a marca, o tamanho e a embalagem ("Frango a Passarinho Congelado IQF Pratinho Pacote 1kg" → "Frango a passarinho congelado");
// quem sabe as marcas é o servidor. Na prévia, só sai o tamanho.
export function nomeDoItem(nome){
  var local = function(){ var t = String(nome || '').replace(/\d+(?:[.,]\d+)?\s*(?:ml|l|lt|kg|g|gr|un|und|unid)\b/gi, ' ').replace(/\s+/g, ' ').trim(); return t || nome; };
  if (MODO !== 'addon') return Promise.resolve(local());
  return fetch('api/nome-item?nome=' + encodeURIComponent(nome), {cache:'no-store'}).then(function(r){ return r.json(); })
    .then(function(j){ return (j && j.nome) || local(); }).catch(local);
}
// O item leva as compras que o histórico tem com o nome dele, e elas saem de lá. Antes, no nome trocado, elas se perdiam. No servidor: do_historico
export function doHistorico(it_, nome){
  var k = norm(nome), suas = arr(it_.compras);
  estado.historico = estado.historico.filter(function(h){
    if (norm(h.produto) !== k) return true;
    suas = suas.concat(arr(h.compras).filter(function(d){ return suas.indexOf(d) < 0; })).sort();
    return false;
  });
  it_.compras = suas;
}
export function trocaPorSimilar(it_, nt){
  if (itemDaLista(nt) >= 0){ toast('"' + nt + '" já está na lista'); return; }
  var velho = it_.produto;
  vaiProHistorico([{produto:velho, compras:arr(it_.compras).slice(), ean:it_.ean, foto:it_.foto}]);
  doHistorico(it_, nt);
  estado.listas.forEach(function(l){ l.comprados = arr(l.comprados).map(function(k){ return k === norm(velho) ? norm(nt) : k; }); });
  it_.produto = nt; it_.desde = marcaDesde(); delete it_.escolha; delete it_.similares; delete it_.ean; delete it_.foto;
  salvar('"' + velho + '" trocado por "' + nt + '"'); tudo(); pintaHist();
}
export function ehSim(it, s){ var e = it.escolha; return !!(e && e.sim && e.rede === s.rede && norm(e.obs) === norm(s.nome)); }
