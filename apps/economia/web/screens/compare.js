/* Trocar por similar, tamanho e comparar. */
import { priceTimes } from "../helpers/how-much.js";
import { dueDateTxt } from "../components/custom-field.js";
import { IC_PICK, icPick } from "../components/icons.js";
import { itSearching } from "../components/nav.js";
import { T_IC, svgT } from "../components/title-icons.js";
import { $, arr, brl } from "../core/boot.js";
import { newChip, histScreen, putEntry } from "../core/navigation.js";
import { renderAddFields } from "../core/new-from-correria.js";
import { isTracking } from "../core/save.js";
import { D, G, DEPARTMENTS, state, FAIR } from "../core/state.js";
import { brDate, norm } from "../helpers/format.js";
import { activeCategory } from "../helpers/offers.js";
import { notBoughtAt } from "../helpers/store-parts.js";
import { gramsADay, isDogFood } from "../helpers/dog-food.js";
import { keepKindOf, keepsFor, spoiledSize } from "../helpers/keeping.js";
import { byYield, inYields, yieldUnit } from "../helpers/yield-price.js";
import { ICON_SIMILAR, SVG_ESC, openLink, chooseButton, costOf, ownPrice, withDiscount, isChoice, isYes, stockOf, stockDays, shippingTxt, sameQ, itemOf, purchaseLink, measurementTxt, unitName, perUnit, whoConsumes, yesSavedAt, similarTo, timeTxt, watchedHtml } from "../helpers/price-math.js";
import * as icons from "../shared/icon-set.js";
import { attrs, draw, desenhoSvg, html, live, nothing, chunks } from "../shared/lit.js";
import { YES_NAME } from "./benefits.js";
import { itemFromList } from "./chat.js";
import { DET_OPEN } from "./list-item.js";
import { renderList } from "./list.js";
import { ICO_STAR, rateButton } from "./review.js";
import { iaOn } from "./settings-options.js";

function yesButton(it, s){
  var on = isYes(it, s), i = state.lista.indexOf(it);
  return html`<button type="button" class="choice-btn" data-esc-sim="${i}" data-esc-rede="${s.rede}" data-esc-q="${Number(s.quantidade)}" data-esc-obs="${s.nome}" aria-pressed="${on}" aria-label="${(on ? 'Escolhido: ' : 'Escolher: ') + s.nome + ' no ' + G[s.rede].nome + ' por ' + brl.format(Number(s.preco))}" title="${on ? 'Sua escolha' : 'Escolher esse'}">${SVG_ESC}</button>`;
}
// Tudo o que a busca achou na mesma seção da loja, num grupo recolhido como o Comparar tamanhos (Similares (n)): primeiro os da mesma medida do
// item, do mais barato por quilo/litro; os que saem mais em conta ficam marcados
export function similarBlock(x, p){
  if (!x.it.similares) return '';
  var info = itemOf(x.it.produto), b = info && info.base, best = p[0], k = 'sim|' + norm(x.it.produto);
  var allItems = similarTo(x.it);
  // os similares só vêm da busca direta nas lojas: desligada em Mais › Configurações › Opções, não há busca que os traga
  if (!allItems.length && !state.opcoes.lojas_diretas) return html`<p class="i-sub yes-empty">Os similares vêm da busca direta nas lojas, desligada em Mais › Configurações › Opções.</p>`;
  if (!allItems.length) return html`<p class="i-sub yes-empty">${itSearching(x.it.produto) ? 'Buscando similares…' : 'Nenhum similar na última busca. Eles vêm da mesma seção das lojas com busca no próprio site.'}</p>`;
  var ref = best && b ? best.v / Number(b.quantidade) : null;
  var pu = function(s){ return withDiscount(s.rede, Number(s.preco)) / Number(s.quantidade); };
  var identical = function(s){ return !b || s.unidade === b.unidade; };
  // os dois dizem quanto rendem: vale o preço por lavagem, e não o por litro
  var byWash = function(s){ return s.rende && best && best.rende && s.rende[1] === best.rende[1]; };
  var account = function(s){ return !!ref && identical(s) && !s.site_novo && (byWash(s) ? withDiscount(s.rede, Number(s.preco)) / s.rende[0] < best.v / best.rende[0] * 0.98 : pu(s) < ref * 0.98); };
  var ss = allItems.toSorted(function(a, c){ return !!a.site_novo - !!c.site_novo || (Number(identical(c)) - Number(identical(a))) || pu(a) - pu(c); });
  var nAccount = ss.filter(account).length;
  var unit = unitName(ss[0]);
  var lis = chunks(firstOf(k, ss, 6).map(function(s){
    var q = Number(s.quantidade), pr = withDiscount(s.rede, Number(s.preco)), bu = {unidade:s.unidade}, cls = [isYes(x.it, s) ? 'chosen' : '', account(s) ? 'account' : ''].join(' ').trim();
    // Embaixo de cada um, pôr na lista como item novo ou trocar o item por ele. O similar que já entrou na lista (como outro item, não
    // este) diz Tirar da lista
    var npS = YES_NAME[norm(s.nome)], iS = npS ? itemFromList(npS) : -1, naL = iS >= 0 && iS !== x.i;
    // O Pôr na lista, o Trocar por este e o Avaliar viram botões com ícone, lado a lado e do mesmo tamanho (o Escolher fica ao lado do nome, para a
    // linha dos três caber)
    return html`<li class=${cls || nothing} ${attrs(cmpAttr(x.it.produto, s.nome, G[s.rede].nome, pr, q, bu))}>${openLink(purchaseLink(s.rede, s.nome, s.fonte), 'size-a', html`<b>${s.nome}</b><span>${G[s.rede].nome} · ${measurementTxt(q, bu)}</span><span>${brl.format(pr)}</span><span class="pu">${s.rende ? perUnit(pr, s.rende[0], yieldUnit(s.rende[1])) : perUnit(pr, q, bu)}</span>${s.site_novo ? newChip(s.site_novo) : ''}`)}${yesButton(x.it, s)}<div
      class="i-buttons yes-actions"><button type="button" class="ghost big yes-b" data-simpor="${x.i}" data-sim-nome="${s.nome}" aria-pressed="${naL}"><svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(naL ? icons.MINUS : icons.PLUS)}</svg>${naL ? 'Tirar da lista' : 'Pôr na lista'}</button><button
      type="button" class="ghost big yes-b" data-simtroca="${x.i}" data-sim-nome="${s.nome}"><svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.ARROW_RIGHT_LEFT)}</svg>Trocar por este</button>${
      iaOn() ? html`<button type="button" class="ghost big yes-b only-ai" data-avaliar="${s.nome}" data-avaliar-atual="${x.it.produto}">${ICO_STAR}Avaliar</button>` : ''}</div></li>`;
  }));
  var note = ref && b && ss[0].unidade === b.unidade ? 'O item pedido sai ' + perUnit(best.v, Number(b.quantidade), b) + ' (' + G[best.id].nome + ').' : '';
  var howMany = !ref ? '' : nAccount ? (nAccount === 1 ? '1 sai' : nAccount + ' saem') + ' mais em conta que o item. ' : 'Nenhum sai mais em conta que o item agora. ';
  var wasSaved = yesSavedAt(x.it);
  return html`<details class="i-detail" data-det="${k}" ?open=${live(!!(DET_OPEN[k]))}><summary><svg class="detail-ic" viewBox="0 0 24 24" aria-hidden="true">${ICON_SIMILAR}</svg>Similares (${ss.length})</summary><div
    class="i-size"><p class="i-sub">${wasSaved ? 'Da busca de ' + brDate(wasSaved) + '. ' : ''}${howMany}Mesma seção da loja, do mais barato por ${unit} para o mais caro. ${note}</p><ul class="size-list yes-list num">${lis}</ul>${moreOf(k, ss, 6)}</div></details>`;
}
// as listas compridas (os similares e os tamanhos de um item) abrem com as primeiras; o Mostrar mais traz todas
var MORE_OPEN = {};
function firstOf(k, l, n){ return MORE_OPEN[k] ? l : l.slice(0, n); }
function moreOf(k, l, n){ return !MORE_OPEN[k] && l.length > n ? html`<button type="button" class="ghost big" data-mais-de="${k}">Mostrar mais</button>` : ''; }
$('wish').addEventListener('click', function(e){
  var b = e.target.closest('[data-mais-de]'); if (!b) return;
  MORE_OPEN[b.dataset.maisDe] = true; renderList();
});
export function sizeOptions(info, p, withNew){  // comNovos: os de um site novo, só para a escolha que a pessoa já fez
  var q0 = Number(info.base.quantidade), ops = [];
  p.forEach(function(y){ ops.push({y:y, id:y.id, q:q0, total:y.v, preco:y.online ? y.preco : y.v, frete:y.online ? y.frete : 0, carrinho:!!y.carrinho, online:!!y.online, prazo:y.prazo, emb:'', link:y.link || '', obs:y.obs || '', parecido:y.parecido, pago:y.pago, rende:y.rende}); });
  arr(info.tamanhos).forEach(function(t){
    var q = Number(t.quantidade), y = ownPrice({id:t.rede, v:Math.round((withDiscount(t.rede, Number(t.preco)) + (Number(t.frete) || 0)) * 100) / 100, frete:Number(t.frete) || 0, online:'frete' in t}, info.produto, {obs:t.embalagem}, 1, false), fr = y.frete, pr = Math.round((y.v - fr) * 100) / 100;
    if (!(q > 0 && pr > 0) || !G[t.rede] || !activeCategory(t.rede) || !isTracking(t.rede) || ((t.site_novo || notBoughtAt(t.rede, info.produto)) && !withNew)) return;
    ops.push({y:y, id:t.rede, q:q, total:y.v, preco:pr, frete:fr, carrinho:t.frete === null || !!t.carrinho, online:'frete' in t, prazo:t.prazo_dias == null ? null : Number(t.prazo_dias), emb:t.embalagem || '', link:t.fonte || '', novo:t.site_novo, rende:t.rende});
  });
  var seenItems = {};  // a mesma loja, o mesmo tamanho e o mesmo preço contam uma vez só
  return ops.filter(function(o){ var k = o.id + '|' + o.q + '|' + o.total; if (seenItems[k]) return false; seenItems[k] = 1; return true; });
}
// jeito mais barato de levar a quantidade Q: um pacote de Q ou vários iguais menores, na mesma loja
function wayFor(Q, ops){
  var m = null;
  ops.forEach(function(o){
    var n = Q / o.q, ni = Math.round(n);
    if (ni < 1 || ni > 24 || Math.abs(n - ni) > 0.02) return;
    var total = costOf(o.y, ni);
    if (!m || total < m.total - 0.004) m = {Q:Q, n:ni, o:o, total:total};
  });
  return m;
}
function howTxt(j, b){ return j.n === 1 ? (j.o.emb || measurementTxt(j.o.q, b)) : j.n + ' × ' + (j.o.qr && j.o.emb || measurementTxt(j.o.q, b)); }
function whereText(o){ return G[o.id].nome + (o.online ? ',' + shippingTxt(o, true) : ''); }
// quantas unidades do item: o − e o + do cartão (1 de começo, até 99); multiplica o total, a economia e o roteiro
export function qtyOf(it){ var n = Math.round(Number(it && it.qtd)); return n >= 2 && n <= 99 ? n : 1; }
export function timesOf(it, es){ return es && (es.q || es.sim) ? 1 : priceTimes(it); }
// o − e o + (de 1 a 99), no começo dos botões do cartão
export function qtySelector(x){
  var n = qtyOf(x.it);
  return html`<span class="quantity" role="group" aria-label="Quantidade de ${x.it.produto}"><button type="button" class="ghost quantity-b" data-qtd="${x.i}" data-d="-1" aria-label="Menos" ?disabled=${n <= 1}>−</button><b
    class="num" aria-live="polite">${n}</b><button type="button" class="ghost quantity-b" data-qtd="${x.i}" data-d="1" aria-label="Mais" ?disabled=${n >= 99}>+</button></span>`;
}
// O setor do item no pé do cartão (só com mais de um setor ligado): automático, mercado, farmácia ou pet shop
export function enabledDepartments(){ return Object.keys(DEPARTMENTS).filter(function(c){ return state.categorias.indexOf(c) >= 0; }); }
/* O Onde comprar e a Lista do Novo item são botões com a borda, do mesmo tamanho, numa grade até a borda do campo (no computador, numa linha quando
   cabem, pelo no-clipping.js); o escolhido fica cheio na cor do app. O valor fica num campo escondido (#new-aisle, #new-list), como o da caixa de
   antes. O Onde comprar tem no máximo 4 (Qualquer e os 3 setores); a Lista, uma por lista. */
export function choicesHtml(ops, v){
  return chunks(ops.map(function(o){ return html`<button type="button" data-v="${o[0]}" aria-pressed="${o[0] === v}">${icPick(o[2])}<span>${o[1]}</span></button>`; }));
}
// Sem escolha, o setor é o das lojas em que o item mais aparece
function sectorOptions(cs){ return [['', 'Automático', T_IC.zap]].concat(cs.map(function(c){ return [c, DEPARTMENTS[c], IC_PICK[c]]; }), [[FAIR, 'Feira', desenhoSvg(icons.LEAF)]]); }
export function renderSectorAdd(){  // antes do Adicionar: Automático, Mercado, Farmácia ou Pet shop (cada item pode ser de um lugar)
  var v = DEPARTMENTS[$('new-aisle').value] || $('new-aisle').value === FAIR ? $('new-aisle').value : '', cs = enabledDepartments();
  $('add-where').hidden = false;  // O campo Onde comprar da janela Novo item
  if (v && v !== FAIR && cs.indexOf(v) < 0) cs.push(v);
  $('new-aisle').value = v;
  draw(choicesHtml(sectorOptions(cs), v), $('new-aisle-choice'));
  renderAddFields();
}
export function putSectorAdd(v){ $('new-aisle').value = v; renderSectorAdd(); }
export function whereChoices(s){ var cs = enabledDepartments(); if (s && s !== FAIR && cs.indexOf(s) < 0) cs.push(s); return choicesHtml(sectorOptions(cs), s); }
export function departmentSelector(x){
  var s = DEPARTMENTS[x.it.setor] || x.it.setor === FAIR ? x.it.setor : '';
  // As mesmas opções do Onde comprar ao adicionar. Os mesmos botões da janela Novo item
  var cs = enabledDepartments(); if (s && s !== FAIR && cs.indexOf(s) < 0) cs.push(s);
  return html`<div class="group i-where"><h3>${svgT('store')}Onde comprar</h3><div class="seg choices" data-setor="${x.i}" role="group" aria-label="Onde comprar ${x.it.produto}">${choicesHtml(sectorOptions(cs), s)}</div></div>`;
}
// ===== Comparar com IA. Em Comparar, as opções dos cartões (a melhor compra, as lojas, os tamanhos, os similares, de um item ou de vários) ficam
// marcáveis; Comparar leva as escolhidas à Conversa, e a IA diz se a marca mais barata é boa e confiável, se o preço menor compensa e quanto custa o
// que se aproveita (osso, pele, água) =====
export var CMP = null, CMP_REG = {}, CMP_RETURN = null;
export function setCMPBACK(v) { return (CMP_RETURN = v); }
export function setCMP_REG(v) { return (CMP_REG = v); }
export function setCMP(v) { return (CMP = v); }
export function baseOf(product){ var info = itemOf(product); return info && info.base ? info.base : null; }
export function q0Of(product){ var b = baseOf(product); return b ? Number(b.quantidade) : null; }
export function cmpAttr(item, product, store, price, q, b){
  if (!(price > 0)) return null;
  var k = [norm(item), norm(product), norm(store), Math.round(price * 100), q || ''].join('|');
  CMP_REG[k] = {item:item, produto:product, loja:store, preco:price, q:q > 0 ? q : null, b:b && b.unidade ? b : null};
  return {'data-cmp':k, 'data-cmp-sel':CMP && CMP.sel[k] ? '' : null};
}
export function cmpRow(o){
  var med = o.q && o.b ? measurementTxt(o.q, o.b) : '';
  var t = o.produto + (med && !/\d/.test(o.produto) ? ', ' + med : '') + ': ' + brl.format(o.preco) + (med ? ' (' + perUnit(o.preco, o.q, o.b) + ')' : '') + ', em ' + o.loja;
  return t + (norm(o.produto).indexOf(norm(o.item)) < 0 ? ' (para "' + o.item + '")' : '');
}
export function histCmp(){ try { return !!(history.state && history.state.cmp); } catch { return false; } }
export function renderCmp(){
  var n = CMP ? Object.keys(CMP.sel).length : 0;
  document.documentElement.classList.toggle('comparing', !!CMP);
  $('cmpBar').hidden = !CMP;
  $('cmpBtn').setAttribute('aria-pressed', String(!!CMP));
  if (CMP){ $('cmpN').textContent = n < 2 ? 'Toque nas opções: duas ou mais.' : n + ' escolhidas'; $('cmpGo').disabled = n < 2; }
  [].forEach.call($('wish').querySelectorAll('[data-cmp]'), function(el){ if (CMP && CMP.sel[el.dataset.cmp]) el.setAttribute('data-cmp-sel', ''); else el.removeAttribute('data-cmp-sel'); });
  // As Outras opções (recolhidas) abrem ao entrar no Comparar, e não só quando a lista se pinta de novo
  if (CMP) [].forEach.call($('wish').querySelectorAll('details.i-more:not([open])'), function(d){ d.open = true; });
  // Ao sair, fecham as que a pessoa não tinha aberto
  else [].forEach.call($('wish').querySelectorAll('details.i-more[open]'), function(d){ if (!DET_OPEN[d.dataset.det]) d.open = false; });
}
export function enterCompare(){
  if (CMP || !iaOn()) return;
  CMP = {sel:{}};
  if (!histCmp()){ var c = CMP; putEntry(function(){ return {tela:histScreen() || undefined, cmp:true}; }, function(){ return CMP === c; }); }
  renderCmp();
}
// sai do Comparar; com a entrada no histórico, ela é desfeita antes (depois roda quando o histórico voltou)
export function leaveCompare(after){
  var end = typeof after === 'function' ? after : null;
  if (!CMP){ if (end) end(); return; }
  CMP = null; renderCmp();
  if (histCmp()){
    CMP_RETURN = end || function(){};
    try { history.back(); } catch { var f = CMP_RETURN; CMP_RETURN = null; f(); }
  } else if (end) end();
}
// só alguns tamanhos dizem quanto rendem: a comparação deles vem à parte, e a dos outros continua por litro ou quilo
function yieldRows(found){
  return found ? html`<p class="i-sub">Por ${found.un}, segundo a embalagem:</p><ul class="size-list num">${found.linhas.slice(0, 6).map(function(o){ return html`<li><b>${o.obs || o.emb}</b> <span>${G[o.id].nome}</span> <span>${brl.format(o.total)}</span> <span class="pu">${perUnit(o.total, o.rende[0], yieldUnit(found.un))}</span></li>`; })}</ul>` : '';
}
export function bestSize(it, r, p){
  var info = itemOf(it.produto);
  if (!info || !info.base || !(arr(info.tamanhos).length || p.some(function(y){ return y.rende; }))) return null;
  var b = info.base, q0 = Number(b.quantidade), ops = sizeOptions(info, p);
  if (!(q0 > 0) || ops.length < 2) return null;
  var rendered = byYield(ops), all = inYields(ops), real = b, sizeTxt = function(o){ return o.emb || (o.qr ? measurementTxt(o.qr, real) + ', ' : '') + measurementTxt(o.q, b); };
  if (all){ ops = all.ops; b = all.un; q0 = ops[0].q; }
  // O parecido aparece nos tamanhos, mas a conta do que compensa é com o produto certo, quando alguma loja o tem
  var right = p.some(function(y){ return !y.parecido; }) ? ops.filter(function(o){ return !o.parecido; }) : ops;
  var sizeList = [q0];
  right.forEach(function(o){ if (!sizeList.some(function(q){ return sameQ(o.q, q); })) sizeList.push(o.q); });
  sizeList.sort(function(x, y){ return x - y; });
  var js = sizeList.map(function(Q){ return wayFor(Q, right); }).filter(Boolean);
  // quem rende o mesmo que o de sempre pode ser o mais barato: o de sempre entra na comparação também
  if (all) js = [{Q:q0, n:1, o:ops[0], total:ops[0].total}].concat(js.filter(function(j){ return j.o !== ops[0]; }));
  if (js.length < 2 && !all) return null;
  // referência: o tamanho de sempre (a base); sem preço nele, o menor acima dela
  var ref = all ? js[0] : js.filter(function(j){ return sameQ(j.Q, q0); })[0] || js.filter(function(j){ return j.Q >= q0 * 0.99; })[0] || js[0];
  // o que estraga tem o prazo dele, quando é menor que o estoque da casa; depois do Estragou, só vale menos do que aquilo
  var stock = stockDays(state.cotidiano.estoque), keeps = keepsFor(it), spoils = !!keeps && keeps < stock, limit = spoils ? keeps : stock, gone = spoiledSize(it, real.unidade);
  var realQ = function(j){ return (j.o.qr || j.o.q) * j.n; }, small = gone ? js.filter(function(j){ return j.n === 1 && realQ(j) < gone * 0.99; }).sort(function(x, y){ return realQ(y) - realQ(x); })[0] : null;
  var tooLong = gone ? 'e da última vez estragou' : spoils ? 'mais do que ' + (keepKindOf(it.produto).nome.toLowerCase()) + ' dura em casa' : 'mais do que você costuma guardar';
  // cada compra leva N do de sempre. Sem o ritmo de compra do item (ainda não aprendido), quanto dura vem do tamanho da casa: por semana, o de
  // sempre por pessoa (bebê conta meia; num item de pet shop, por pet). Basta para não sugerir 18 kg de frango a 2 pessoas que compram para o mês; o
  // ritmo, quando há, continua valendo
  var N = qtyOf(it), estimated = !r.media, dogGrams = estimated && real.unidade === 'kg' && !all && isDogFood(it.produto) ? gramsADay() : 0, count = state.perfil.pets.cachorro;
  var who = dogGrams ? {txt:count > 1 ? count + ' cachorros' : '1 cachorro'} : whoConsumes(it);
  var lasts = function(Q){ return dogGrams ? Math.max(1, Math.round(Q * 1000 / dogGrams)) : r.media ? Math.round(Q / (q0 * N) * r.media) : Math.round(Q / (q0 * Math.max(N, who.n)) * 7); };
  var durationTxt = function(Q){ return (estimated ? 'Para ' + who.txt + ', dura ' : 'No seu ritmo, dura ') + timeTxt(lasts(Q)); };
  var pu = function(j){ return j.total / j.Q; };
  var byPu = function(x, y){ return pu(x) - pu(y); };
  var best = js.filter(function(j){ var d = lasts(j.Q); return j === ref || ((d == null || d <= limit) && !(gone && realQ(j) >= gone * 0.99)); }).sort(byPu)[0];
  var bestAll = js.toSorted(byPu)[0];
  // quanto custaria a mesma quantidade comprando no tamanho de sempre
  var noRef = function(Q){
    var j = wayFor(Q, right.filter(function(o){ return all ? o === ref.o : sameQ(o.q, ref.Q); }));
    return j ? {n:j.n, total:j.total, o:j.o} : {n:null, total:Math.round(pu(ref) * Q * 100) / 100};
  };
  var economia = function(j){ return Math.round((noRef(j.Q).total - j.total) * 100) / 100; };
  var isValid = function(j){ return j !== ref && economia(j) >= Math.max(2, noRef(j.Q).total * 0.05); };
  // Sem tamanho no nome do item ("Peito de frango"), o tamanho de sempre é um palpite da busca; quando ele sai bem acima do comum (400 g a R$ 46/kg,
  // com o quilo em geral a R$ 17), a referência passa a ser o preço comum por quilo ou litro (a mediana das opções), e não esse pacote
  var common = median(right.map(function(o){ return o.total / o.q; }));
  var guess = (b.da_loja || !hasSize(it.produto)) && pu(ref) > common * 1.3 && best !== ref && pu(best) < common;
  // O que se mostra compara com o próximo mais barato por quilo ou litro, não com o tamanho de sempre (18 kg contra 45 pacotes de 400 g não diz
  // nada); a economia em reais é a da quantidade comprada, a esse preço por quilo
  var nextOf = function(j){
    // o próximo depois dele: um mais barato que ficou de fora (dura demais) não conta
    var o = right.filter(function(x){ return x !== j.o && x.total / x.q >= pu(j) - 0.0001; }).sort(function(x, y){ return x.total / x.q - y.total / y.q; })[0];
    return o ? {o:o, pu:o.total / o.q, rot:o.emb || measurementTxt(o.q, b)} : null;
  };
  var contra = function(j){ var px = nextOf(j); return px ? ', contra ' + perUnit(px.o.total, px.o.q, b) + ' no próximo mais barato (' + px.rot + ', ' + whereText(px.o) + ')' : ''; };
  var nextEcho = function(j){ var px = nextOf(j); return px ? Math.max(0, Math.round((px.pu - pu(j)) * j.Q * 100) / 100) : 0; };
  var nextTip = function(j){ var px = nextOf(j); return px ? {porUn:Math.round(px.pu * 100) / 100, rot:px.rot, total:px.o.total, id:px.o.id, link:px.o.link, obs:px.o.obs || ''} : null; };
  // O que duraria mais que o estoque sai do Comparar tamanhos e fica em Desconsiderados (n), recolhido logo abaixo: dá para ver e até escolher (deu
  // vontade de levar a caixa), sem estar em evidência
  var outsideOf = function(o){ return !sameQ(o.q, q0) && (lasts(o.q) > limit || gone && (o.qr || o.q) >= gone * 0.99) && !isChoice(it, o.id, o.qr || o.q, o.obs || o.emb); };
  var order = ops.toSorted(function(x, y){ return x.total / x.q - y.total / y.q; });
  var theyFit = order.filter(function(o){ return !outsideOf(o); }), outside = order.filter(outsideOf);
  var sizeRow = function(o, i){
    var chosen = isChoice(it, o.id, o.qr || o.q, o.obs || o.emb);
    return html`<li class=${i === 0 || chosen ? (i === 0 ? 'top' : '') + (chosen ? ' chosen' : '') : nothing} ${attrs(cmpAttr(it.produto, o.obs || o.emb || it.produto, G[o.id].nome, o.total, o.q, b))}>${openLink(purchaseLink(o.id, o.obs || (it.produto + (o.emb ? ' ' + o.emb : '')), o.link), 'size-a', html`<b>${sizeTxt(o)}</b><span>${G[o.id].nome}</span><span>${brl.format(o.total)}${o.online ? shippingTxt(o, true) : ''}</span>${watchedHtml(it.produto, o.id)}<span class="pu">${perUnit(o.total, o.q, b)}</span>`)}${
      rateButton(o.obs || (o.emb ? it.produto + ' ' + o.emb : sameQ(o.q, q0) ? it.produto : it.produto + ' (' + measurementTxt(o.q, b) + ')'), it.produto)}${
      // O produto desse tamanho
      chooseButton(it, o.id, o.qr || o.q, o.obs || o.emb, (o.emb || measurementTxt(o.q, b)) + ' no ' + G[o.id].nome + ' por ' + brl.format(o.total))}</li>`;
  };
  var key = 'tam|' + norm(it.produto);
  var det = chunks(firstOf(key, theyFit, 8).map(sizeRow));
  var detOutside = chunks(firstOf(key + '|fora', outside, 8).map(function(o){ return sizeRow(o, -1); }));
  var chip, row, note = [], echo = 0, hint = null, main = false;
  // O que a dica leva: o tamanho escolhido, onde, quanto sai e por quanto de cada medida
  var hintOf = function(x, more){
    echo = nextEcho(x);
    hint = Object.assign({prox:nextTip(x), id:x.o.id, packs:x.n, q:x.o.qr || x.o.q, obs:x.o.obs || x.o.emb, link:x.o.link, txt:howTxt(x, b) + ' por ' + brl.format(x.total), como:howTxt(x, b), total:x.total, online:x.o.online, frete:x.o.frete,
      porBase:Math.round(x.total / (x.Q / q0) * 100) / 100, base:measurementTxt(q0, b), porUn:Math.round(x.total / x.Q * 100) / 100, un:unitName(b), q0:q0, b:b, Q:x.Q}, more);
    main = !afternoon(x);
    row = howTxt(x, b) + ' por ' + brl.format(x.total) + ' (' + whereText(x.o) + ') · ' + perUnit(x.total, x.Q, b);
    note.push('Sai ' + perUnit(x.total, x.Q, b) + contra(x) + '.');
    note.push(durationTxt(x.Q) + '.');
  };
  var afternoon = function(x){ return x.o.online && x.o.prazo != null && r.dias != null && x.o.prazo > r.dias; };  // chega depois de acabar
  if (guess){
    hintOf(best, {comum:Math.round(common * 100) / 100, n:ops.length});
    chip = html`<span class="dchip on">Mais barato por ${unitName(b)}</span>`;
    if (bestAll !== best && pu(bestAll) < pu(best)) note.push(howTxt(bestAll, b) + ' sai mais barato, mas duraria ' + timeTxt(lasts(bestAll.Q)) + (estimated ? ' para ' + who.txt : '') + ', ' + tooLong + '.');
    if (!main) note.push('Chega em ' + best.o.prazo + (best.o.prazo > 1 ? ' dias' : ' dia') + ', depois de acabar.');
  } else if (best !== ref && isValid(best)){
    hintOf(best);
    var smaller = best.Q < ref.Q;
    chip = html`<span class="dchip on">${all ? 'Mais barato por ' + unitName(b) : smaller ? 'Compensa o menor' : 'Compensa o maior'}</span>`;
    if (!main) note.push('Chega em ' + best.o.prazo + (best.o.prazo > 1 ? ' dias' : ' dia') + ', depois de acabar: compre o de sempre agora e peça este para a próxima.');
    if (bestAll !== best && isValid(bestAll)) note.push(howTxt(bestAll, b) + ' sai mais barato, mas duraria ' + timeTxt(lasts(bestAll.Q)) + (estimated ? ' para ' + who.txt : '') + ', ' + tooLong + '.');
  } else if (bestAll !== ref && isValid(bestAll)){
    chip = html`<span class="dchip warn">${bestAll.Q < ref.Q ? 'Compensa o menor' : 'Compensa, mas dura muito'}</span>`;
    row = howTxt(bestAll, b) + ' por ' + brl.format(bestAll.total) + ' (' + whereText(bestAll.o) + ') · ' + perUnit(bestAll.total, bestAll.Q, b);
    note.push('Sai ' + perUnit(bestAll.total, bestAll.Q, b) + contra(bestAll) + (bestAll.Q < ref.Q ? '.'
      : ', mas ' + durationTxt(bestAll.Q).replace(/^P/, 'p').replace(/^N/, 'n') + ', ' + tooLong + '. Fique no de ' + measurementTxt(ref.Q, b) + (spoils ? '.' : ' ou mude o espaço para estoque em Configurações › Casa.')));
  } else {
    chip = html`<span class="dchip">Tamanho de sempre</span>`;
    row = measurementTxt(ref.Q, b) + ' sai ' + perUnit(ref.total, ref.Q, b) + ' (' + whereText(ref.o) + ')';
    var larger = js[js.length - 1];
    if (larger.Q <= ref.Q) larger = null;
    var unique = larger && ops.filter(function(o){ return sameQ(o.q, larger.Q); }).sort(function(x, y){ return x.total - y.total; })[0];
    if (unique){
      var nm = noRef(larger.Q), label = unique.emb || measurementTxt(unique.q, b);
      if (nm.n && nm.total <= unique.total) note.push(nm.n + ' × ' + measurementTxt(ref.Q, b) + ' sai ' + brl.format(nm.total) + ' (' + whereText(nm.o) + '), menos que ' + label + ' por ' + brl.format(unique.total) + ' (' + whereText(unique) + ').');
      else if (nm.total > unique.total) note.push(label + ' economiza só ' + brl.format(nm.total - unique.total) + ': não vale o estoque.');
      else note.push(label + ' sai ' + perUnit(unique.total, unique.q, b) + ', mais caro que o de ' + measurementTxt(ref.Q, b) + '.');
    }
  }
  return {economia:echo, dica:hint, principal:main, n:theyFit.length, lista:det, mais:moreOf(key, theyFit, 8), foraMais:moreOf(key + '|fora', outside, 8), un:unitName(b), fora:detOutside, nFora:outside.length,
    menor:small && {como:howTxt(small, b), id:small.o.id, total:small.total, q:small.o.qr || small.o.q, obs:small.o.obs || small.o.emb},
    foraTxt:spoils || gone ? 'Estragam antes de acabar: ' + (gone ? 'da última vez estragou.' : 'em casa, ' + keepKindOf(it.produto).nome.toLowerCase() + ' dura uns ' + keeps + ' dias.') : 'Duram mais que o seu estoque (até ' + dueDateTxt(stockOf(state.cotidiano.estoque).n, stockOf(state.cotidiano.estoque).un) + (estimated ? ', para ' + who.txt : ', no seu ritmo') + ').',
    html:html`<div class="i-size">${chip}${main ? '' : html`<p>${row}</p>`}${note.length ? html`<p class="i-note">${note.join(' ')}</p>` : ''}${all ? html`<p class="i-note">Por ${b.rotulo}, segundo a embalagem.</p>` : yieldRows(rendered)}</div>`};
}
function median(xs){
  var v = xs.filter(function(x){ return x > 0; }).sort(function(a, c){ return a - c; }), n = v.length;
  return !n ? 0 : n % 2 ? v[(n - 1) / 2] : (v[n / 2 - 1] + v[n / 2]) / 2;
}
// O tamanho escrito no nome do item («Café 500 g», «Ovos 1 dúzia»), como o stated do servidor: o test_size.py compara os dois
var SIZE_IN_NAME = new RegExp('\\d\\s*(?:mls?|lts?|l|litros?|kgs?|kilos?|quilos?|g|grs?|gramas?|m|mts?|metros?|un|und|unid|unidades?|latas?|latinhas?|garrafas?|garrafinhas?|caixas?'
  + '|cxs?|caixinhas?|pacotes?|pacotinhos?|frascos?|saches?|comp(?:rimidos?|rs?|s)?|cprs?|cps?|capsulas?|caps?|drageas?|rolos?)\\b|\\bduzias?\\b|\\b(?:c|com)/? *\\d+$'
  + '|\\b(?:bandeja|cartela|caixa|cx|pacote|pct|estojo|blister|tubo|frasco|pote|embalagem|kit|fardo|pack) *(?:com|c/?)? *\\d+\\b');
export function hasSize(name){ return SIZE_IN_NAME.test(norm(name)); }
// loja com preço de clube melhor, mas você não marcou que é do clube
export function clubHint(p, best){
  var c = p.filter(function(y){ return !y.socio && y.precoClube && y.precoClube < best.v - 0.004; }).sort(function(a, b){ return a.precoClube - b.precoClube; })[0];
  return c ? html`<p class="i-loose num"><b>${G[c.id].nome}</b> tem preço de clube: <b>${brl.format(c.precoClube)}</b>. Se você for do clube, marque em Mais › Lojas.</p>` : '';
}
export function shortName(prod){ return String(prod).split(' · ')[0]; }  // sem o tamanho (inteiro; antes, cortado com «…»)

export function plural(n, cat){ var c = D.categorias.filter(function(x){ return x.id === cat; })[0]; return n + ' ' + (n > 1 ? c.nome : c.singular).toLowerCase(); }
