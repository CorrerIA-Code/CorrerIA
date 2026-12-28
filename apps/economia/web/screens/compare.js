/* Trocar por similar, tamanho e comparar. */
import { prazoTxt } from "../components/custom-field.js";
import { IC_PICK, icPick } from "../components/icons.js";
import { itBuscando } from "../components/nav.js";
import { T_IC, svgT } from "../components/title-icons.js";
import { $, arr, brl, esc } from "../core/boot.js";
import { chipNovo, histTela, poeEntrada } from "../core/navigation.js";
import { pintaCamposAdd } from "../core/new-from-correria.js";
import { acompanha } from "../core/save.js";
import { D, G, SETORES, estado } from "../core/state.js";
import { dataBR, norm } from "../helpers/format.js";
import { catAtiva } from "../helpers/offers.js";
import { SVG_ESC, SVG_SIM, abreLink, botaoEscolher, comDesc, ehEscolha, ehSim, estoqueDe, estoqueDias, freteTxt, igualQ, itemDe, linkCompra, medidaTxt, nomeUn, porUn, quemConsome, simSalvoEm, similaresDe, tempoTxt, vistoHtml } from "../helpers/price-math.js";
import { SIM_NOME } from "./benefits.js";
import { itemDaLista } from "./chat.js";
import { DET_ABERTO } from "./list-item.js";
import { ICO_ESTRELA, botaoAvaliar } from "./review.js";
import { iaOn } from "./settings-options.js";

function botaoSim(it, s){
  var on = ehSim(it, s), i = estado.lista.indexOf(it);
  return '<button type="button" class="esc-btn" data-esc-sim="' + i + '" data-esc-rede="' + esc(s.rede) + '" data-esc-q="' + Number(s.quantidade) + '" data-esc-obs="' + esc(s.nome) + '" aria-pressed="' + on + '" aria-label="' + esc((on ? 'Escolhido: ' : 'Escolher: ') + s.nome + ' no ' + G[s.rede].nome + ' por ' + brl.format(Number(s.preco))) + '" title="' + (on ? 'Sua escolha' : 'Escolher esse') + '">' + SVG_ESC + '</button>';
}
// Tudo o que a busca achou na mesma seção da loja, num grupo recolhido como o Comparar tamanhos (Similares (n)): primeiro os da mesma medida do
// item, do mais barato por quilo/litro; os que saem mais em conta ficam marcados
export function blocoSimilares(x, p){
  if (!x.it.similares) return '';
  var info = itemDe(x.it.produto), b = info && info.base, best = p[0], k = 'sim|' + norm(x.it.produto);
  var todos = similaresDe(x.it);
  // os similares só vêm da busca direta nas lojas: desligada em Mais › Configurações › Opções, não há busca que os traga
  if (!todos.length && !estado.opcoes.lojas_diretas) return '<p class="i-sub sim-vazio">Os similares vêm da busca direta nas lojas, desligada em Mais › Configurações › Opções.</p>';
  if (!todos.length) return '<p class="i-sub sim-vazio">' + (itBuscando(x.it.produto) ? 'Buscando similares…' : 'Nenhum similar na última busca. Eles vêm da mesma seção das lojas com busca no próprio site.') + '</p>';
  var ref = best && b ? best.v / Number(b.quantidade) : null;
  var pu = function(s){ return Number(s.preco) / Number(s.quantidade); };
  var mesma = function(s){ return !b || s.unidade === b.unidade; };
  var conta = function(s){ return !!ref && mesma(s) && !s.site_novo && pu(s) < ref * 0.98; };
  var ss = todos.toSorted(function(a, c){ return !!a.site_novo - !!c.site_novo || (Number(mesma(c)) - Number(mesma(a))) || pu(a) - pu(c); }).slice(0, 6);
  var nConta = ss.filter(conta).length;
  var un = ss[0].unidade === 'L' ? 'litro' : ss[0].unidade === 'kg' ? 'quilo' : ss[0].unidade === 'm' ? 'metro' : 'unidade';
  var lis = ss.map(function(s){
    var q = Number(s.quantidade), pr = Number(s.preco), bu = {unidade:s.unidade}, cls = [ehSim(x.it, s) ? 'escolhida' : '', conta(s) ? 'conta' : ''].join(' ').trim();
    // Embaixo de cada um, pôr na lista como item novo ou trocar o item por ele 1.95.0: o similar que já entrou na lista (como outro item, não este)
    // diz Tirar da lista
    var npS = SIM_NOME[norm(s.nome)], iS = npS ? itemDaLista(npS) : -1, naL = iS >= 0 && iS !== x.i;
    return '<li' + (cls ? ' class="' + cls + '"' : '') + cmpAttr(x.it.produto, s.nome, G[s.rede].nome, pr, q, bu) + '>' + abreLink(linkCompra(s.rede, s.nome, s.fonte), 'tam-a', '<b>' + esc(s.nome) + '</b><span>' + esc(G[s.rede].curto) + ' · ' + esc(medidaTxt(q, bu)) + '</span><span>' + brl.format(pr) + '</span><span class="pu">' + esc(porUn(pr, q, bu)) + '</span>' + (s.site_novo ? chipNovo(s.site_novo) : '')) + botaoSim(x.it, s)
      // O Pôr na lista, o Trocar por este e o Avaliar viram botões com ícone, lado a lado e do mesmo tamanho (o Escolher fica ao lado do nome, para
      // a linha dos três caber)
      + '<div class="i-botoes sim-acoes"><button type="button" class="ghost big sim-b" data-simpor="' + x.i + '" data-sim-nome="' + esc(s.nome) + '" aria-pressed="' + naL + '"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="' + (naL ? 'M5 12h14' : 'M12 5v14M5 12h14') + '"/></svg>' + (naL ? 'Tirar da lista' : 'Pôr na lista') + '</button>'
      + '<button type="button" class="ghost big sim-b" data-simtroca="' + x.i + '" data-sim-nome="' + esc(s.nome) + '"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 4 3 8l4 4M3 8h14M17 20l4-4-4-4M21 16H7"/></svg>Trocar por este</button>'
      + (iaOn() ? '<button type="button" class="ghost big sim-b so-ia" data-avaliar="' + esc(s.nome) + '" data-avaliar-atual="' + esc(x.it.produto) + '">' + ICO_ESTRELA + 'Avaliar</button>' : '') + '</div></li>';
  }).join('');
  var nota = ref && b && ss[0].unidade === b.unidade ? 'O item pedido sai ' + porUn(best.v, Number(b.quantidade), b) + ' (' + G[best.id].nome + ').' : '';
  var quantos = !ref ? '' : nConta ? (nConta === 1 ? '1 sai' : nConta + ' saem') + ' mais em conta que o item. ' : 'Nenhum sai mais em conta que o item agora. ';
  var salvo = simSalvoEm(x.it);
  return '<details class="i-det" data-det="' + esc(k) + '"' + (DET_ABERTO[k] ? ' open' : '') + '><summary>' + SVG_SIM.replace('<svg ', '<svg class="det-ic" ') + 'Similares (' + ss.length + ')</summary>'
    + '<div class="i-tam"><p class="i-sub">' + (salvo ? 'Da busca de ' + dataBR(salvo) + '. ' : '') + quantos + 'Mesma seção da loja, do mais barato por ' + un + ' para o mais caro. ' + esc(nota) + '</p><ul class="tam-list sim-list num">' + lis + '</ul></div></details>';
}
export function opcoesTamanho(info, p, comNovos){  // comNovos: os de um site novo, só para a escolha que a pessoa já fez
  var q0 = Number(info.base.quantidade), ops = [];
  p.forEach(function(y){ ops.push({id:y.id, q:q0, total:y.v, preco:y.online ? y.preco : y.v, frete:y.online ? y.frete : 0, carrinho:!!y.carrinho, online:!!y.online, prazo:y.prazo, emb:'', link:y.link || '', obs:y.obs || ''}); });
  arr(info.tamanhos).forEach(function(t){
    var q = Number(t.quantidade), pr = comDesc(t.rede, Number(t.preco)), fr = Number(t.frete) || 0;
    if (!(q > 0 && pr > 0) || !G[t.rede] || !catAtiva(t.rede) || !acompanha(t.rede) || (t.site_novo && !comNovos)) return;
    ops.push({id:t.rede, q:q, total:Math.round((pr + fr) * 100) / 100, preco:pr, frete:fr, carrinho:t.frete === null || !!t.carrinho, online:'frete' in t, prazo:t.prazo_dias == null ? null : Number(t.prazo_dias), emb:t.embalagem || '', link:t.fonte || '', novo:t.site_novo});
  });
  var vistos = {};  // a mesma loja, o mesmo tamanho e o mesmo preço contam uma vez só
  return ops.filter(function(o){ var k = o.id + '|' + o.q + '|' + o.total; if (vistos[k]) return false; vistos[k] = 1; return true; });
}
// jeito mais barato de levar a quantidade Q: um pacote de Q ou vários iguais menores, na mesma loja
function jeitoPara(Q, ops){
  var m = null;
  ops.forEach(function(o){
    var n = Q / o.q, ni = Math.round(n);
    if (ni < 1 || ni > 24 || Math.abs(n - ni) > 0.02) return;
    var total = Math.round((ni * o.preco + o.frete) * 100) / 100;
    if (!m || total < m.total - 0.004) m = {Q:Q, n:ni, o:o, total:total};
  });
  return m;
}
function comoTxt(j, b){ return j.n === 1 ? (j.o.emb || medidaTxt(j.o.q, b)) : j.n + ' × ' + medidaTxt(j.o.q, b); }
function ondeTxt(o){ return G[o.id].nome + (o.online ? ',' + freteTxt(o, true) : ''); }
// quantas unidades do item: o − e o + do cartão (1 de começo, até 99); multiplica o total, a economia e o roteiro
export function qtdDe(it){ var n = Math.round(Number(it && it.qtd)); return n >= 2 && n <= 99 ? n : 1; }
export function vezesDe(it, es){ return es && (es.q || es.sim) ? 1 : qtdDe(it); }
// o − e o + (de 1 a 99), no começo dos botões do cartão
export function seletorQtd(x){
  var n = qtdDe(x.it);
  return '<span class="qtd" role="group" aria-label="Quantidade de ' + esc(x.it.produto) + '"><button type="button" class="ghost qtd-b" data-qtd="' + x.i + '" data-d="-1" aria-label="Menos"' + (n <= 1 ? ' disabled' : '') + '>−</button>'
    + '<b class="num" aria-live="polite">' + n + '</b><button type="button" class="ghost qtd-b" data-qtd="' + x.i + '" data-d="1" aria-label="Mais"' + (n >= 99 ? ' disabled' : '') + '>+</button></span>';
}
// O setor do item no pé do cartão (só com mais de um setor ligado): automático, mercado, farmácia ou pet shop
export function setoresLigados(){ return Object.keys(SETORES).filter(function(c){ return estado.categorias.indexOf(c) >= 0; }); }
/* O Onde comprar e a Lista do Novo item são botões com a borda, do mesmo tamanho, numa grade até a borda do campo (no computador, numa linha quando
   cabem, pelo semcorte.js); o escolhido fica cheio na cor do app. O valor fica num campo escondido (#novoSetor, #novoLista), como o da caixa de
   antes. O Onde comprar tem no máximo 4 (Qualquer e os 3 setores); a Lista, uma por lista. */
export function escolhasHtml(ops, v){
  return ops.map(function(o){ return '<button type="button" data-v="' + esc(o[0]) + '" aria-pressed="' + (o[0] === v) + '">' + icPick(o[2]) + '<span>' + esc(o[1]) + '</span></button>'; }).join('');
}
// Sem escolha, o setor é o das lojas em que o item mais aparece
function opcoesSetor(cs){ return [['', 'Automático', T_IC.zap]].concat(cs.map(function(c){ return [c, SETORES[c], IC_PICK[c]]; })); }
export function pintaSetorAdd(){  // antes do Adicionar: Automático, Mercado, Farmácia ou Pet shop (cada item pode ser de um lugar)
  var v = SETORES[$('novoSetor').value] ? $('novoSetor').value : '', cs = setoresLigados();
  $('addOnde').hidden = cs.length < 2;  // O campo Onde comprar da janela Novo item
  if (v && cs.indexOf(v) < 0) cs.push(v);
  $('novoSetor').value = v;
  $('novoSetorEsc').innerHTML = escolhasHtml(opcoesSetor(cs), v);
  pintaCamposAdd();
}
export function poeSetorAdd(v){ $('novoSetor').value = v; pintaSetorAdd(); }
export function seletorSetor(x){
  var s = SETORES[x.it.setor] ? x.it.setor : '';
  if (!s && setoresLigados().length < 2) return '';
  // As mesmas opções do Onde comprar ao adicionar. Os mesmos botões da janela Novo item
  var cs = setoresLigados(); if (s && cs.indexOf(s) < 0) cs.push(s);
  return '<div class="group i-onde"><h3>' + svgT('store') + 'Onde comprar</h3><div class="seg escolhas" data-setor="' + x.i + '" role="group" aria-label="Onde comprar ' + esc(x.it.produto) + '">' + escolhasHtml(opcoesSetor(cs), s) + '</div></div>';
}
// ===== Comparar com IA. Em Comparar, as opções dos cartões (a melhor compra, as lojas, os tamanhos, os similares, de um item ou de vários) ficam
// marcáveis; Comparar leva as escolhidas à Conversa, e a IA diz se a marca mais barata é boa e confiável, se o preço menor compensa e quanto custa o
// que se aproveita (osso, pele, água) =====
export var CMP = null, CMP_REG = {}, CMP_VOLTA = null, MAX_CMP = 6;
export function setCMP_VOLTA(v) { return (CMP_VOLTA = v); }
export function setCMP_REG(v) { return (CMP_REG = v); }
export function setCMP(v) { return (CMP = v); }
export function baseDe(produto){ var info = itemDe(produto); return info && info.base ? info.base : null; }
export function q0De(produto){ var b = baseDe(produto); return b ? Number(b.quantidade) : null; }
export function cmpAttr(item, produto, loja, preco, q, b){
  if (!(preco > 0)) return '';
  var k = [norm(item), norm(produto), norm(loja), Math.round(preco * 100), q || ''].join('|');
  CMP_REG[k] = {item:item, produto:produto, loja:loja, preco:preco, q:q > 0 ? q : null, b:b && b.unidade ? b : null};
  return ' data-cmp="' + esc(k) + '"' + (CMP && CMP.sel[k] ? ' data-cmp-sel' : '');
}
export function linhaCmp(o){
  var med = o.q && o.b ? medidaTxt(o.q, o.b) : '';
  var t = o.produto + (med && !/\d/.test(o.produto) ? ', ' + med : '') + ': ' + brl.format(o.preco) + (med ? ' (' + porUn(o.preco, o.q, o.b) + ')' : '') + ', em ' + o.loja;
  return t + (norm(o.produto).indexOf(norm(o.item)) < 0 ? ' (para "' + o.item + '")' : '');
}
export function histCmp(){ try { return !!(history.state && history.state.cmp); } catch { return false; } }
export function pintaCmp(){
  var n = CMP ? Object.keys(CMP.sel).length : 0;
  document.documentElement.classList.toggle('comparando', !!CMP);
  $('cmpBar').hidden = !CMP;
  $('cmpBtn').setAttribute('aria-pressed', String(!!CMP));
  if (CMP){ $('cmpN').textContent = n < 2 ? 'Toque nas opções: de 2 a ' + MAX_CMP + '.' : n + ' escolhidas'; $('cmpGo').disabled = n < 2; }
  [].forEach.call($('wish').querySelectorAll('[data-cmp]'), function(el){ if (CMP && CMP.sel[el.dataset.cmp]) el.setAttribute('data-cmp-sel', ''); else el.removeAttribute('data-cmp-sel'); });
  // As Outras opções (recolhidas desde a 1.131.1) abrem ao entrar no Comparar, e não só quando a lista se pinta de novo
  if (CMP) [].forEach.call($('wish').querySelectorAll('details.i-outras:not([open])'), function(d){ d.open = true; });
  // Ao sair, fecham as que a pessoa não tinha aberto
  else [].forEach.call($('wish').querySelectorAll('details.i-outras[open]'), function(d){ if (!DET_ABERTO[d.dataset.det]) d.open = false; });
}
export function entraComparar(){
  if (CMP || !iaOn()) return;
  CMP = {sel:{}};
  if (!histCmp()){ var c = CMP; poeEntrada(function(){ return {tela:histTela() || undefined, cmp:true}; }, function(){ return CMP === c; }); }
  pintaCmp();
}
// sai do Comparar; com a entrada no histórico, ela é desfeita antes (depois roda quando o histórico voltou)
export function saiComparar(depois){
  var fim = typeof depois === 'function' ? depois : null;
  if (!CMP){ if (fim) fim(); return; }
  CMP = null; pintaCmp();
  if (histCmp()){
    CMP_VOLTA = fim || function(){};
    try { history.back(); } catch { var f = CMP_VOLTA; CMP_VOLTA = null; f(); }
  } else if (fim) fim();
}
export function melhorTamanho(it, r, p){
  var info = itemDe(it.produto);
  if (!info || !info.base || !arr(info.tamanhos).length) return null;
  var b = info.base, q0 = Number(b.quantidade), ops = opcoesTamanho(info, p);
  if (!(q0 > 0) || ops.length < 2) return null;
  var tams = [q0];
  ops.forEach(function(o){ if (!tams.some(function(q){ return igualQ(o.q, q); })) tams.push(o.q); });
  tams.sort(function(x, y){ return x - y; });
  var js = tams.map(function(Q){ return jeitoPara(Q, ops); }).filter(Boolean);
  if (js.length < 2) return null;
  // referência: o tamanho de sempre (a base); sem preço nele, o menor acima dela
  var ref = js.filter(function(j){ return igualQ(j.Q, q0); })[0] || js.filter(function(j){ return j.Q >= q0 * 0.99; })[0] || js[0];
  var limite = estoqueDias(estado.cotidiano.estoque);
  // cada compra leva N do de sempre. Sem o ritmo de compra do item (ainda não aprendido), quanto dura vem do tamanho da casa: por semana, o de
  // sempre por pessoa (bebê conta meia; num item de pet shop, por pet). Basta para não sugerir 18 kg de frango a 2 pessoas que compram para o mês; o
  // ritmo, quando há, continua valendo
  var N = qtdDe(it), quem = quemConsome(it), estimado = !r.media;
  var dura = function(Q){ return r.media ? Math.round(Q / (q0 * N) * r.media) : Math.round(Q / (q0 * Math.max(N, quem.n)) * 7); };
  var duraTxt = function(Q){ return (estimado ? 'Para ' + quem.txt + ', dura ' : 'No seu ritmo, dura ') + tempoTxt(dura(Q)); };
  var pu = function(j){ return j.total / j.Q; };
  var porPu = function(x, y){ return pu(x) - pu(y); };
  var best = js.filter(function(j){ var d = dura(j.Q); return j === ref || d == null || d <= limite; }).sort(porPu)[0];
  var bestAll = js.toSorted(porPu)[0];
  // quanto custaria a mesma quantidade comprando no tamanho de sempre
  var noRef = function(Q){
    var j = jeitoPara(Q, ops.filter(function(o){ return igualQ(o.q, ref.Q); }));
    return j ? {n:j.n, total:j.total, o:j.o} : {n:null, total:Math.round(pu(ref) * Q * 100) / 100};
  };
  var economia = function(j){ return Math.round((noRef(j.Q).total - j.total) * 100) / 100; };
  var vale = function(j){ return j !== ref && economia(j) >= Math.max(2, noRef(j.Q).total * 0.05); };
  // Sem tamanho no nome do item ("Peito de frango"), o tamanho de sempre é um palpite da busca; quando ele sai bem acima do comum (400 g a R$ 46/kg,
  // com o quilo em geral a R$ 17), a referência passa a ser o preço comum por quilo ou litro (a mediana das opções), e não esse pacote
  var comum = mediana(ops.map(function(o){ return o.total / o.q; }));
  var palpite = !temTamanho(it.produto) && pu(ref) > comum * 1.3 && best !== ref && pu(best) < comum;
  // O que se mostra compara com o próximo mais barato por quilo ou litro, não com o tamanho de sempre (18 kg contra 45 pacotes de 400 g não diz
  // nada); a economia em reais é a da quantidade comprada, a esse preço por quilo
  var proxDe = function(j){
    // o próximo depois dele: um mais barato que ficou de fora (dura demais) não conta
    var o = ops.filter(function(x){ return x !== j.o && x.total / x.q >= pu(j) - 0.0001; }).sort(function(x, y){ return x.total / x.q - y.total / y.q; })[0];
    return o ? {o:o, pu:o.total / o.q, rot:o.emb || medidaTxt(o.q, b)} : null;
  };
  var contra = function(j){ var px = proxDe(j); return px ? ', contra ' + porUn(px.o.total, px.o.q, b) + ' no próximo mais barato (' + px.rot + ', ' + ondeTxt(px.o) + ')' : ''; };
  var ecoProx = function(j){ var px = proxDe(j); return px ? Math.max(0, Math.round((px.pu - pu(j)) * j.Q * 100) / 100) : 0; };
  var proxDica = function(j){ var px = proxDe(j); return px ? {porUn:Math.round(px.pu * 100) / 100, rot:px.rot, total:px.o.total, id:px.o.id, link:px.o.link, obs:px.o.obs || ''} : null; };
  // O que duraria mais que o estoque sai do Comparar tamanhos e fica em Desconsiderados (n), recolhido logo abaixo: dá para ver e até escolher (deu
  // vontade de levar a caixa), sem estar em evidência
  var foraDe = function(o){ return !igualQ(o.q, q0) && dura(o.q) > limite && !ehEscolha(it, o.id, o.q, o.obs || o.emb); };
  var ordem = ops.toSorted(function(x, y){ return x.total / x.q - y.total / y.q; });
  var cabem = ordem.filter(function(o){ return !foraDe(o); }), fora = ordem.filter(foraDe);
  var linhaTam = function(o, i){
    var escolhida = ehEscolha(it, o.id, o.q, o.obs || o.emb);
    return '<li' + (i === 0 || escolhida ? ' class="' + (i === 0 ? 'top' : '') + (escolhida ? ' escolhida' : '') + '"' : '') + cmpAttr(it.produto, o.obs || o.emb || it.produto, G[o.id].nome, o.total, o.q, b) + '>' + abreLink(linkCompra(o.id, o.obs || (it.produto + (o.emb ? ' ' + o.emb : '')), o.link), 'tam-a', '<b>' + esc(o.emb || medidaTxt(o.q, b)) + '</b><span>' + esc(G[o.id].curto) + '</span><span>' + brl.format(o.total) + (o.online ? freteTxt(o, true) : '') + '</span>' + vistoHtml(it.produto, o.id) + '<span class="pu">' + esc(porUn(o.total, o.q, b)) + '</span>')
      + botaoAvaliar(o.obs || (o.emb ? it.produto + ' ' + o.emb : igualQ(o.q, q0) ? it.produto : it.produto + ' (' + medidaTxt(o.q, b) + ')'), it.produto)  // O produto desse tamanho
      + botaoEscolher(it, o.id, o.q, o.obs || o.emb, (o.emb || medidaTxt(o.q, b)) + ' no ' + G[o.id].nome + ' por ' + brl.format(o.total)) + '</li>';
  };
  var det = cabem.slice(0, 8).map(linhaTam).join('');
  var detFora = fora.slice(0, 8).map(function(o){ return linhaTam(o, -1); }).join('');
  var chip, linha, nota = [], eco = 0, dica = null, principal = false;
  // O que a dica leva: o tamanho escolhido, onde, quanto sai e por quanto de cada medida
  var dicaDe = function(x, mais){
    eco = ecoProx(x);
    dica = Object.assign({prox:proxDica(x), id:x.o.id, link:x.o.link, txt:comoTxt(x, b) + ' por ' + brl.format(x.total), como:comoTxt(x, b), total:x.total, online:x.o.online, frete:x.o.frete,
      porBase:Math.round(x.total / (x.Q / q0) * 100) / 100, base:medidaTxt(q0, b), porUn:Math.round(x.total / x.Q * 100) / 100, un:nomeUn(b), q0:q0, b:b, Q:x.Q}, mais);
    principal = !tarde(x);
    linha = comoTxt(x, b) + ' por ' + brl.format(x.total) + ' (' + ondeTxt(x.o) + ') · ' + porUn(x.total, x.Q, b);
    nota.push('Sai ' + porUn(x.total, x.Q, b) + contra(x) + '.');
    nota.push(duraTxt(x.Q) + '.');
  };
  var tarde = function(x){ return x.o.online && x.o.prazo != null && r.dias != null && x.o.prazo > r.dias; };  // chega depois de acabar
  if (palpite){
    dicaDe(best, {comum:Math.round(comum * 100) / 100, n:ops.length});
    chip = '<span class="dchip on">Mais barato por ' + esc(nomeUn(b)) + '</span>';
    if (bestAll !== best && pu(bestAll) < pu(best)) nota.push(comoTxt(bestAll, b) + ' sai mais barato, mas duraria ' + tempoTxt(dura(bestAll.Q)) + (estimado ? ' para ' + quem.txt : '') + ', mais do que você costuma guardar.');
    if (!principal) nota.push('Chega em ' + best.o.prazo + (best.o.prazo > 1 ? ' dias' : ' dia') + ', depois de acabar.');
  } else if (best !== ref && vale(best)){
    dicaDe(best);
    var menor = best.Q < ref.Q;
    chip = '<span class="dchip on">' + (menor ? 'Compensa o menor' : 'Compensa o maior') + '</span>';
    if (!principal) nota.push('Chega em ' + best.o.prazo + (best.o.prazo > 1 ? ' dias' : ' dia') + ', depois de acabar: compre o de sempre agora e peça este para a próxima.');
    if (bestAll !== best && vale(bestAll)) nota.push(comoTxt(bestAll, b) + ' sai mais barato, mas duraria ' + tempoTxt(dura(bestAll.Q)) + (estimado ? ' para ' + quem.txt : '') + ', mais do que você costuma guardar.');
  } else if (bestAll !== ref && vale(bestAll)){
    chip = '<span class="dchip warn">' + (bestAll.Q < ref.Q ? 'Compensa o menor' : 'Compensa, mas dura muito') + '</span>';
    linha = comoTxt(bestAll, b) + ' por ' + brl.format(bestAll.total) + ' (' + ondeTxt(bestAll.o) + ') · ' + porUn(bestAll.total, bestAll.Q, b);
    nota.push('Sai ' + porUn(bestAll.total, bestAll.Q, b) + contra(bestAll) + (bestAll.Q < ref.Q ? '.'
      : ', mas ' + duraTxt(bestAll.Q).replace(/^P/, 'p').replace(/^N/, 'n') + ', mais do que você costuma guardar. Fique no de ' + medidaTxt(ref.Q, b) + ' ou mude o espaço para estoque em Configurações › Casa.'));
  } else {
    chip = '<span class="dchip">Tamanho de sempre</span>';
    linha = medidaTxt(ref.Q, b) + ' sai ' + porUn(ref.total, ref.Q, b) + ' (' + ondeTxt(ref.o) + ')';
    var maior = js[js.length - 1];
    if (maior.Q <= ref.Q) maior = null;
    var unico = maior && ops.filter(function(o){ return igualQ(o.q, maior.Q); }).sort(function(x, y){ return x.total - y.total; })[0];
    if (unico){
      var nm = noRef(maior.Q), rotulo = unico.emb || medidaTxt(unico.q, b);
      if (nm.n && nm.total <= unico.total) nota.push(nm.n + ' × ' + medidaTxt(ref.Q, b) + ' sai ' + brl.format(nm.total) + ' (' + ondeTxt(nm.o) + '), menos que ' + rotulo + ' por ' + brl.format(unico.total) + ' (' + ondeTxt(unico) + ').');
      else if (nm.total > unico.total) nota.push(rotulo + ' economiza só ' + brl.format(nm.total - unico.total) + ': não vale o estoque.');
      else nota.push(rotulo + ' sai ' + porUn(unico.total, unico.q, b) + ', mais caro que o de ' + medidaTxt(ref.Q, b) + '.');
    }
  }
  return {economia:eco, dica:dica, principal:principal, n:cabem.length, lista:det, un:nomeUn(b), fora:detFora, nFora:fora.length,
    foraTxt:'Duram mais que o seu estoque (até ' + prazoTxt(estoqueDe(estado.cotidiano.estoque).n, estoqueDe(estado.cotidiano.estoque).un) + (estimado ? ', para ' + quem.txt : ', no seu ritmo') + ').',
    html:'<div class="i-tam">' + chip + (principal ? '' : '<p>' + esc(linha) + '</p>') + (nota.length ? '<p class="i-nota">' + esc(nota.join(' ')) + '</p>' : '') + '</div>'};
}
function mediana(xs){
  var v = xs.filter(function(x){ return x > 0; }).sort(function(a, c){ return a - c; }), n = v.length;
  return !n ? 0 : n % 2 ? v[(n - 1) / 2] : (v[n / 2 - 1] + v[n / 2]) / 2;
}
// o tamanho escrito no nome do item ("Café 500 g", "Leite 1 L"), como o tamanho_nome do servidor
function temTamanho(nome){ return /\d+(?:[.,]\d+)?\s*(?:ml|l|lt|litros?|kg|g|gr|un|und|unid|unidades?|m|metros?)\b/i.test(String(nome || '')); }
// loja com preço de clube melhor, mas você não marcou que é do clube
export function dicaClube(p, best){
  var c = p.filter(function(y){ return !y.socio && y.precoClube && y.precoClube < best.v - 0.004; }).sort(function(a, b){ return a.precoClube - b.precoClube; })[0];
  return c ? '<p class="i-avulso num"><b>' + esc(G[c.id].nome) + '</b> tem preço de clube: <b>' + brl.format(c.precoClube) + '</b>. Se você for do clube, marque em Mais › Lojas.</p>' : '';
}
export function nomeCurto(prod){ return String(prod).split(' · ')[0]; }  // sem o tamanho (inteiro; antes, cortado com «…»)

export function plural(n, cat){ var c = D.categorias.filter(function(x){ return x.id === cat; })[0]; return n + ' ' + (n > 1 ? c.nome : c.singular).toLowerCase(); }
