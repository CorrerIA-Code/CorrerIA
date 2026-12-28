/* A tela Agora. */
import { aplicaDobras } from "../components/folds.js";
import { PROCURADOS } from "../components/nav.js";
import { abreAdd } from "../components/window.js";
import { $, arr, brl, esc } from "../core/boot.js";
import { abrirMais, irPara, porQue } from "../core/navigation.js";
import { DADOS, acompanha } from "../core/save.js";
import { D, G, ROTULO_TAG, estado, exemplo, setFiltro, ui } from "../core/state.js";
import { salvarUI } from "../core/theme.js";
import { dataBR, diasAte, hojeSP, norm } from "../helpers/format.js";
import { escondida } from "../helpers/offers.js";
import { itemDe, precosDe, ritmo } from "../helpers/price-math.js";
import { melhorTamanho, nomeCurto, qtdDe } from "./compare.js";
import { meusCupons } from "./coupons.js";
import { paraComprar } from "./lists.js";
import { pintaOfertasTela } from "./offers.js";
import { calculaRoteiro, economiaPlano, paradasTxt } from "./route.js";
import { abreSecao } from "./speak.js";

// ===== Abertura: oportunidades de economia =====
function oportunidades(){
  var o = {total:0, itens:[], acabando:0, acabandoNomes:[], paraVoce:0, cupom:null, tam:[], rot:null};
  estado.lista.filter(paraComprar).forEach(function(it){  // a lista aberta (com as listas ligadas), sem o já comprado
    var p = precosDe(it.produto), r = ritmo(it.compras), mt = p.length ? melhorTamanho(it, r, p) : null;
    var n = qtdDe(it);
    // Como no cartão do item, nunca contra um parecido
    if (p.length > 1 && !p[1].parecido && p[1].v - p[0].v > 0.004){ o.total += (p[1].v - p[0].v) * n; o.itens.push({nome:nomeCurto(it.produto), e:(p[1].v - p[0].v) * n}); }  // em relação à segunda opção
    if (r.dias != null && r.dias <= 3){ o.acabando++; o.acabandoNomes.push(nomeCurto(it.produto)); }
    if (mt && mt.economia > 0) o.tam.push({nome:nomeCurto(it.produto), e:mt.economia});
  });
  var c = estado.lista.filter(paraComprar).length ? calculaRoteiro(true) : {};
  if (c.rec && c.rec.pl.ids.length) o.rot = {n:c.rec.pl.ids.length, ids:c.rec.pl.ids, online:c.rec.pl.online.length > 0, eco:economiaPlano(c.rec.pl), total:c.rec.pl.custo};
  D.categorias.forEach(function(c){
    if (estado.categorias.indexOf(c.id) < 0) return;
    arr(c.ofertas).forEach(function(of){ if (acompanha(of.rede) && !escondida(of) && !of.site_novo && porQue(of)) o.paraVoce++; });
    meusCupons(c.id).concat(arr(c.cupons)).forEach(function(k){
      if ((!k.meu && (!acompanha(k.rede) || !k.codigo || k.status !== 'confirmado')) || !k.valido_ate) return;
      var n = diasAte(k.valido_ate);
      if (n >= 0 && n <= 10 && (!o.cupom || n < o.cupom.n)) o.cupom = {c:k, n:n, cat:c.id};
    });
  });
  return o;
}
var SVG = function(d){ return '<svg viewBox="0 0 24 24" aria-hidden="true">' + d + '</svg>'; };
var ICONE = {
  rota:SVG('<circle cx="6" cy="19" r="2.5"/><circle cx="18" cy="5" r="2.5"/><path d="M8.5 19H16a3.5 3.5 0 0 0 0-7H8a3.5 3.5 0 0 1 0-7h7.5"/>'),
  caixa:SVG('<path d="M21 8l-9-5-9 5v8l9 5 9-5z"/><path d="M3 8l9 5 9-5M12 13v8"/>'),
  relogio:SVG('<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>'),
  etiqueta:SVG('<path d="M20.6 13.4l-7.2 7.2a2 2 0 0 1-2.8 0L3 13V3h10l7.6 7.6a2 2 0 0 1 0 2.8z"/><circle cx="7.5" cy="7.5" r="1.5"/>'),
  cupom:SVG('<path d="M3 7h18v3a2 2 0 0 0 0 4v3H3v-3a2 2 0 0 0 0-4z"/><path d="M14 7v10" stroke-dasharray="2 2.2"/>')
};
function linhaOpp(tipo, ir, cat, icone, titulo, sub, valor, rotulo){
  return '<button type="button" class="opp' + (tipo ? ' ' + tipo : '') + '" data-ir="' + ir + '"' + (cat ? ' data-cat="' + esc(cat) + '"' : '') + '>'
    + '<span class="opp-ic">' + icone + '</span>'
    + '<span class="opp-txt"><b>' + esc(titulo) + '</b>' + (sub ? '<small>' + esc(sub) + '</small>' : '') + '</span>'
    + '<span class="opp-val num"><strong>' + esc(valor) + '</strong><small>' + esc(rotulo) + '</small></span>'
    + '<svg class="opp-seta" viewBox="0 0 24 24" aria-hidden="true"><path d="M9 6l6 6-6 6"/></svg></button>';
}
// nada em nenhuma lista, no Histórico nem na Reposição, nada marcado nas listas e o perfil como veio (1 adulto, nada mais)
function novoDeVerdade(){
  var p = estado.perfil || {}, pets = p.pets || {};
  return !estado.lista.length && !arr(estado.historico).length && !arr(estado.reposicao).length
    && !estado.listas.some(function(l){ return arr(l.comprados).length; })
    && (Number(p.adultos) || 0) <= 1 && !Number(p.criancas) && !Number(p.bebes)
    && !Object.keys(pets).some(function(k){ return Number(pets[k]) > 0; })
    && !['restricoes', 'interesses', 'nunca', 'nunca_produtos'].some(function(k){ return arr(p[k]).length; });
}
// O cupom sem economia para somar diz por quê. O «Toque em Buscar…» saía também depois da busca, com um preço só em cada item
function cupomSemValor(){
  var l = estado.lista.filter(paraComprar);
  if (!l.length) return 'Farmácias, mercados e pet shops perto de casa';
  var semP = arr((D.relatorio || {}).sem_preco).map(norm);
  var buscou = !exemplo && l.some(function(it){ var k = norm(it.produto); return itemDe(it.produto) || PROCURADOS[k] || semP.indexOf(k) >= 0; });
  if (!buscou) return 'Toque em Buscar para descobrir quanto dá para economizar na sua lista';
  var mais = Math.max.apply(null, l.map(function(it){ return precosDe(it.produto).filter(function(x){ return !x.parecido; }).length; }));
  return !mais ? 'Nenhum item da sua lista tem preço nas lojas que você acompanha' : mais === 1 ? 'Nenhum item da sua lista tem preço em mais de uma loja'
    : 'Os itens da sua lista custam o mesmo nas lojas';
}
export function pintaHero(){
  var o = oportunidades();
  $('heroData').textContent = dataBR(hojeSP());
  // O Vamos começar é só para quem começa: lista vazia e nada no Histórico (limpar a lista leva tudo para lá). Só na instalação nova de verdade (o
  // novoDeVerdade)
  $('comecar').hidden = !!DADOS.nao_abriu || !novoDeVerdade();
  // 1.147.0 (o começo igual nos 8 apps): o passo certo primeiro. Com o CEP salvo, é o primeiro item, e o do CEP vira o resto do
  // perfil (as pessoas e os pets)
  var temCep = !!estado.cep, cepB = $('comecarCep'), itemB = $('comecarItem');
  $('comecarTxt').textContent = temCep ? 'Adicione o que vocês compram sempre, como café ou sabão.' : 'Salve o CEP: é com ele que o app acha as lojas perto de casa.';
  $('comecarCepTxt').textContent = temCep ? 'Preencher o perfil' : 'Salvar o CEP';
  cepB.className = temCep ? 'ghost big' : 'btn'; itemB.className = temCep ? 'btn nova' : 'ghost big';
  cepB.parentNode.insertBefore(temCep ? itemB : cepB, cepB.parentNode.firstChild);
  $('heroItens').hidden = true;
  $('heroItens').innerHTML = '';
  if (o.total > 0){
    $('heroK').textContent = 'Economia possível';
    $('heroValor').textContent = brl.format(o.total);
    $('heroSub').textContent = '';
    $('heroSub').hidden = true;
  } else {
    $('heroK').textContent = 'Bem-vindo ao';
    $('heroValor').textContent = 'EconomIA';
    $('heroSub').textContent = cupomSemValor();
    $('heroSub').hidden = false;
  }
  $('heroValor').style.setProperty('--letras', $('heroValor').textContent.length);
  var chips = [], somaTam = o.tam.reduce(function(s_, t){ return s_ + t.e; }, 0);
  var nomes = function(l){ return l.length > 2 ? l.slice(0, 2).join(', ') + ' e mais ' + (l.length - 2) : l.join(' e '); };
  if (o.rot) chips.push(linhaOpp('', 'roteiro', '', ICONE.rota, 'Roteiro em ' + paradasTxt(o.rot.n), nomes(o.rot.ids.map(function(id){ return G[id].nome; })) + (o.rot.online ? ' + online' : ''), o.rot.eco > 0 ? brl.format(o.rot.eco) : brl.format(o.rot.total), o.rot.eco > 0 ? 'economia' : 'total'));
  if (o.tam.length) chips.push(linhaOpp('', 'itens', '', ICONE.caixa, 'Melhor tamanho', 'Compensa em ' + nomes(o.tam.map(function(t){ return t.nome; })), brl.format(somaTam), 'economia'));
  if (o.acabando) chips.push(linhaOpp('warn', 'itens', '', ICONE.relogio, o.acabando > 1 ? 'Itens acabando' : 'Item acabando', nomes(o.acabandoNomes), String(o.acabando), o.acabando > 1 ? 'itens' : 'item'));
  if (o.paraVoce) chips.push(linhaOpp('neutro', 'ofertas', '', ICONE.etiqueta, 'Ofertas para você', estado.perfil.interesses.length ? 'Combinam com ' + nomes(estado.perfil.interesses.map(function(t){ return ROTULO_TAG[t] || t; })) : 'Combinam com o perfil da casa', String(o.paraVoce), o.paraVoce > 1 ? 'ofertas' : 'oferta'));
  if (o.cupom) chips.push(linhaOpp('deal', 'ofertas', o.cupom.cat, ICONE.cupom, o.cupom.c.codigo ? 'Cupom ' + o.cupom.c.codigo : 'Seu cupom', G[o.cupom.c.rede].nome + ' · ' + o.cupom.c.beneficio, o.cupom.n === 0 ? 'Hoje' : o.cupom.n + (o.cupom.n > 1 ? ' dias' : ' dia'), o.cupom.n === 0 ? 'vence' : 'para vencer'));
  // O cabeçalho das Oportunidades
  $('heroChips').innerHTML = chips.length ? '<div class="sec-head opps-h"><h2 id="h-opps"><span class="h-ic" aria-hidden="true"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="10"/><circle cx="12" cy="12" r="6"/><circle cx="12" cy="12" r="2"/></svg></span>Oportunidades</h2></div>' + chips.join('') : '';
  $('heroChips').hidden = !chips.length;
  aplicaDobras();  // As Oportunidades fecham pelo título, como os outros cartões
}
document.addEventListener('click', function(e){
  var b = e.target.closest('[data-ir]'); if (!b) return;
  var ir = b.dataset.ir;
  if (ir === 'itens'){ $('wish').scrollIntoView({behavior:'smooth', block:'start'}); return; }
  if (ir === 'lojasSec'){ abrirMais('lojas'); return; }
  if (ir === 'cupons'){ abreSecao($('cupMeus')); abrirMais('lojas', null, 'h-contas'); return; }  // O Mandar print
  if (ir === 'importar'){ abrirMais('config', 'dados', 'h-imp'); return; }
  if (ir === 'mais'){ abrirMais('config', 'casa'); return; }  // Salvar o CEP, Preencher o perfil
  if (ir === 'item'){ abreAdd(); return; }
  if (b.dataset.cat){ ui.aba = b.dataset.cat; salvarUI(); setFiltro('todas'); pintaOfertasTela(); }
  irPara(ir); window.scrollTo(0, 0);
});
