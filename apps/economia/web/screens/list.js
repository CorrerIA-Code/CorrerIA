/* A Lista. */
import { copia, juntaTres } from "../api/server.js";
import { IC_PICK } from "../components/icons.js";
import { itBuscaTxt, itBuscando, itErro, itNada } from "../components/nav.js";
import { pintaSel, saiSel } from "../components/selection.js";
import { aoAbrir, bIc } from "../components/title-icons.js";
import { $, arr, brl, esc } from "../core/boot.js";
import { tudo } from "../core/navigation.js";
import { salvar } from "../core/save.js";
import { D, G, MODO, SETORES, estado, setToastT, toastT, ui } from "../core/state.js";
import { salvarUI } from "../core/theme.js";
import { hojeSP, norm } from "../helpers/format.js";
import { abreLink, blocoAParte, blocoProcurado, botaoEscolher, ehEscolha, escolhaDe, igualQ, linkCompra, medidaTxt, pctTxt, precosDe, ritmo, setaLink, setorDe, vistoHtml } from "../helpers/price-math.js";
import { AMADOS, ICO_AMADO, blocoAmado, chipGratis, gratisDe, linhaGratis } from "./benefits.js";
import { noComputador } from "./chat.js";
import { CMP, baseDe, blocoSimilares, cmpAttr, dicaClube, melhorTamanho, pintaCmp, pintaSetorAdd, plural, q0De, qtdDe, saiComparar, seletorQtd, seletorSetor, setCMP_REG, setoresLigados, vezesDe } from "./compare.js";
import { pintaHero } from "./home.js";
import { DET_ABERTO, blocoHistorico, caixaEscolha, chipBaixa, detalhesCompra, linhaBaixa, quandoPrecos } from "./list-item.js";
import { comprado, iconeItem, listaAtual, listaObj, listasOn, naListaAtual, nomeLista, pintaListas } from "./lists.js";
import { IC_ACOES } from "./offers.js";
import { desfazPago } from "./paid-price.js";
import { REP_F, REP_FOTO_FALHOU, REP_F_PEDINDO, carregaRepFontes, pintaRepComprou, pintaReposicao, repComprou, repDesfazInventario, repFotos, setREP_COMP } from "./restock.js";
import { ICO_ESTRELA } from "./review.js";
import { pintaRoteiro } from "./route.js";
import { ALERG_ESPERA, CASA_ESPERA, FOTOS_ESPERA, GEN_ESPERA, acimaCls, botaoFoto, casaDe, chipAlergia, fotoDe, linhaAlergia, linhaCasa, linhaGenerico, pedeAlergia, pedeCasa, pedeFotos, pedeGenericos, verFoto } from "./settings-extras.js";
import { pintaSync } from "./settings-house.js";
import { iaOn } from "./settings-options.js";
import { temParaMandar } from "./shopping.js";

export function pintaLista(){
  if (!CASA_ESPERA) pedeCasa();
  if (!FOTOS_ESPERA) pedeFotos();
  if (!ALERG_ESPERA) pedeAlergia();
  if (!GEN_ESPERA) pedeGenericos();
  pintaListas(); pintaReposicao();  // O Hora de repor diz o que já está na lista
  var aberta = listaAtual();
  var todos = estado.lista.map(function(it, i){ var r = ritmo(it.compras); return {it:it, i:i, r:r}; }).filter(function(x){ return naListaAtual(x.it); });
  var jaComprados = todos.filter(function(x){ return comprado(x.it, aberta); });
  pintaComprados(jaComprados, aberta);
  var itens = todos.filter(function(x){ return !comprado(x.it, aberta); })
    .sort(function(a, b){
      var x = a.r.dias == null ? 9999 : a.r.dias, y = b.r.dias == null ? 9999 : b.r.dias;
      return x - y || a.i - b.i;
    });
  pintaSetorAdd();
  if (D) pintaSync();  // A última busca some com a lista vazia
  setCMP_REG({});
  $('cmpBtn').hidden = !iaOn() || !itens.some(function(x){ return precosDe(x.it.produto).length; });
  if (CMP && $('cmpBtn').hidden) saiComparar();
  $('selBtn').hidden = !!CMP || !itens.length;
  $('listaN').textContent = itens.length ? itens.length + (itens.length > 1 ? ' itens' : ' item') : ''; $('listaN').hidden = !itens.length;  // A linha da contagem
  if (SELL && !SELL.rep && (!itens.length || SELL.lista !== aberta)) saiSel();  // outra lista aberta: acaba a seleção
  if (!itens.length || aberta) $('limparConf').hidden = true;
  $('mandarLista').hidden = listasOn() || !temParaMandar('');  // Com as Listas ligadas, no cartão delas
  $('limparLinha').hidden = !itens.length || !!aberta || !$('limparConf').hidden;  // numa lista pronta, nada de limpar: ela é para usar de novo (em Nenhuma, limpa só os dela)
  pintaRoteiro();
  var resumida = ui.lista === 'resumida' && itens.length >= 2;
  pintaAgrupar(itens);  // Antes da lista vazia também (o cartão do alto some; antes ficava o da última vez)
  pintaVerComo(itens, resumida);
  if (MODO === 'addon' && estado.repor.inventario && !REP_F && !REP_F_PEDINDO) carregaRepFontes();
  if (!itens.length && jaComprados.length){ pintaHero(); $('wish').innerHTML = '<li class="empty">Tudo comprado.</li>'; return; }
  if (!itens.length){ pintaHero(); $('wish').innerHTML = '<li class="empty">' + (aberta ? 'Nada em ' + esc(nomeLista(aberta)) + '. Adicione o que falta comprar.'
    : listasOn() ? 'Nenhuma lista. Crie a primeira em Nova lista.' : 'Sua lista está vazia. Adicione o que você compra sempre.') + '</li>'; return; }
  pintaHero();
  // o que vale para vários itens é dito uma vez só, aqui em cima, e não em cada cartão: sem a dica em cima da lista (a aba Documentação explica)
  if (SELL && !SELL.rep){
    var vis = itens.map(function(x){ return norm(x.it.produto); });
    Object.keys(SELL.sel).forEach(function(k){ if (vis.indexOf(k) < 0) delete SELL.sel[k]; });  // só o que está na lista
    SELL.vis = vis;
    $('wish').innerHTML = itens.map(linhaSel).join('');
    pintaSel();
    return;
  }
  var fotosLista = repFotos();
  var fotoItemHtml = function(prod){
    if (estado.repor.fotos){
      var f = fotoDe(estado.lista.filter(function(i){ return i.produto === prod; })[0]);
      return f ? '<button type="button" class="i-foto-btn"' + verFoto(f) + '><img class="i-foto" src="' + esc(f.src) + '" alt="" width="48" height="48" loading="lazy" decoding="async" data-foto="' + esc(f.id) + '"></button>' : '';
    }
    var ft = fotosLista[norm(prod)] || '';
    if (!ft) return '';
    var src = 'api/reposicao/foto?id=' + encodeURIComponent(ft);
    return '<button type="button" class="i-foto-btn" data-ver-foto="' + esc(src) + '" data-ver-tit="' + esc(prod) + '" aria-label="Ver foto de ' + esc(prod) + '" title="Ver foto maior"><img class="i-foto" src="' + src + '" alt="" width="48" height="48" loading="lazy" decoding="async" data-foto="' + esc(ft) + '"></button>';
  };
  var cartao = function(x){
    var p = precosDe(x.it.produto), soon = x.r.dias != null && x.r.dias <= 3;
    if (resumida && !RES_ABERTO[norm(x.it.produto)]) return linhaResumida(x, p, soon);
    var N = qtdDe(x.it);
    var comprei = '<button type="button" class="btn i-comprei" data-comprei="' + x.i + '"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 8h14l-1.2 12H6.2z"/><path d="M9 8V6a3 3 0 0 1 6 0v2"/><path d="M9.3 14.2l2 2 3.6-3.7"/></svg>Comprei hoje</button>';
    // Só a quantidade e o Comprei hoje
    var acoes = '<div class="i-actions">' + seletorQtd(x) + comprei + '</div>';
    // Buscar de novo, os similares, o setor e o tirar desta lista (ou remover) são botões como os outros do app, dois por linha na largura do cartão
    // (antes, links no pé); o item sem preço tem só o setor e o tirar
    var tirar = '<button type="button" class="ghost big ic-btn rm" data-rm="' + x.i + '"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12h14"/></svg>' + (aberta ? 'Tirar desta lista' : 'Tirar da lista') + '</button>';
    // O Avaliar (a estrela), com a IA ligada; o Tirar da lista fica sozinho na linha de baixo quando sobra
    var avaliar = iaOn() ? '<button type="button" class="ghost big ic-btn i-avaliar so-ia" data-avaliar="' + esc(x.it.produto) + '">' + ICO_ESTRELA + 'Avaliar</button>' : '';
    var botoes = function(mais){ return seletorSetor(x) + '<div class="i-botoes" data-sc-grade>' + mais + avaliar + botaoFoto(x) + tirar + '</div>'; };
    var kIt = norm(x.it.produto);
    var blocoAcoes = function(mais){
      var kAc = kIt + '|acoes';
      return '<details class="i-det i-acoes-det" data-det="' + esc(kAc) + '"' + (DET_ABERTO[kAc] ? ' open' : '') + '><summary>'
        + IC_ACOES + 'Ações</summary>'
        + '<div class="i-tam">' + acoes + botoes(mais) + '</div></details>';
    };
    if (!p.length){
      var procurou = arr((D.relatorio || {}).sem_preco).map(norm).indexOf(norm(x.it.produto)) >= 0;
      var buscando = itBuscando(x.it.produto), erroB = itErro(x.it.produto), sug = ((D.relatorio || {}).sugestoes || {})[x.it.produto];
      return '<li class="item wait" data-k="' + esc(norm(x.it.produto)) + '"><div class="i-head"' + fechaRes(x, resumida) + '>' + iconeItem(x.it.produto) + '<p class="i-prod">' + esc(x.it.produto) + '</p>' + fotoItemHtml(x.it.produto) + '</div>'
        + (x.r.txt ? '<p class="rhythm' + (soon ? ' soon' : '') + '">' + esc(x.r.txt) + '</p>' : '')
        + linhaAlergia(x) + linhaGratis(x.it.produto) + linhaGenerico(x) + linhaCasa(x, aberta) + linhaBaixa(x) + blocoAmado(x, [])
        // O quadro só com o aviso e a sugestão numa linha dela; embaixo, as ações retraídas
        + '<div class="i-best"><span class="lbl">Sem preço</span>'
        + (erroB ? '<span class="i-wait i-erro" role="status">' + esc(erroB) + '</span>' : itNada(x.it.produto) ? '<span class="i-wait">' + esc(itNada(x.it.produto)) + '</span>' : procurou ? '<span class="i-wait">A última busca não achou.</span>' + (sug ? '<span class="i-quis">Quis dizer <button type="button" class="link corr-btn" data-de="' + esc(x.it.produto) + '" data-para="' + esc(sug) + '">' + esc(sug) + '</button>? Toque no nome para trocar.</span>' : '') : '')
        + '</div>'
        + blocoAParte(x) + blocoProcurado(x.it.produto, '')
        + blocoAcoes('<button type="button" class="ghost big ic-btn i-busca" data-buscapreco="' + x.i + '"' + (buscando ? ' aria-busy="true"' : '') + '><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 12V4h8l10 10-8 8z"/><circle cx="7.5" cy="7.5" r="1.5"/></svg>' + (buscando ? itBuscaTxt(x.it.produto) : 'Buscar preço') + '</button>'
          + '<button type="button" class="ghost big ic-btn i-marca" data-buscaitem="' + x.i + '"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/></svg>Buscar item</button>') + '</li>';
    }
    var best = p[0], conta = {}, mt = melhorTamanho(x.it, x.r, p), dc = mt && mt.principal ? mt.dica : null;
    // economia: o que se deixa de pagar em relação à segunda opção mais barata; com o tamanho que compensa, por quilo ou litro em relação ao avulso
    // mais barato (antes era pelo tamanho de sempre, 400 g ou 30 ml)
    var ecoUn = dc ? Math.round(((dc.prox ? dc.prox.porUn : dc.comum || best.v / dc.q0) - dc.porUn) * 100) / 100 : 0;  // Contra o próximo mais barato
    var eco = dc ? ecoUn : (p.length > 1 && !p[1].parecido ? p[1].v - best.v : 0) * N;  // Nunca contra um parecido
    var es = escolhaDe(x.it, p);
    p.forEach(function(y){ conta[G[y.id].cat] = (conta[G[y.id].cat] || 0) + 1; });
    var onde = D.categorias.filter(function(c){ return conta[c.id]; }).map(function(c){ return plural(conta[c.id], c.id); }).join(' e ');
    // O próximo mais barato da Melhor compra vai para dentro das Outras opções (que aparecem também só com ele)
    var proxLinha = !es && dc && dc.prox ? '<p class="i-avulso num">O próximo mais barato: <b>' + brl.format(dc.prox.porUn) + '</b> por ' + esc(dc.un) + ' · ' + esc(dc.prox.rot) + ' por ' + brl.format(dc.prox.total)
      + ' (' + abreLink(linkCompra(dc.prox.id, dc.prox.obs || x.it.produto, dc.prox.link), 'i-txtlink', esc(G[dc.prox.id].nome)) + vistoHtml(x.it.produto, dc.prox.id, ', ') + ')</p>' : '';
    var outrasChips = p.length > 1 && !(dc && dc.comum && !es);
    var limpaBtn = '<button type="button" class="i-limpa-preco" data-limpar-preco="' + x.i + '" aria-label="Limpar preços de ' + esc(x.it.produto) + '" title="Limpar preços"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg></button>';
    return '<li class="item" data-k="' + esc(norm(x.it.produto)) + '"><div class="i-head"' + fechaRes(x, resumida) + '>' + iconeItem(x.it.produto, G[best.id].cat) + '<p class="i-prod">' + esc(x.it.produto) + '</p>' + fotoItemHtml(x.it.produto) + '</div>'
      + (x.r.txt ? '<p class="rhythm' + (soon ? ' soon' : '') + '">' + esc(x.r.txt) + '</p>' : '')
      + linhaAlergia(x) + linhaGratis(x.it.produto) + linhaGenerico(x) + linhaCasa(x, aberta) + linhaBaixa(x) + blocoAmado(x, p)
      + (x.it.escolha && !es ? '<p class="i-esc-nota">Sua escolha (' + esc(G[x.it.escolha.rede] ? G[x.it.escolha.rede].nome : 'a loja') + ') não veio na última busca. <button type="button" class="link" data-desescolher="' + x.i + '">Desfazer escolha</button></p>' : '')
      + (es ? caixaEscolha(x, es, best, dc, limpaBtn) : dc
        ? '<div class="i-best-wrap">' + abreLink(linkCompra(dc.id, x.it.produto + ' ' + dc.como, dc.link), 'i-best i-link', '<span class="lbl">Melhor compra</span><span class="por num">' + brl.format(dc.porUn) + '<span class="un">por ' + esc(dc.un) + '</span></span><span class="i-store">' + esc(dc.como) + ' por ' + brl.format(dc.total) + ' · ' + esc(G[dc.id].nome) + ' <span class="chip">' + esc(G[dc.id].singular) + '</span>' + vistoHtml(x.it.produto, dc.id) + '</span>' + setaLink(linkCompra(dc.id, '', dc.link)), cmpAttr(x.it.produto, dc.como, G[dc.id].nome, dc.total, dc.Q, dc.b)) + limpaBtn + '</div>'
          + (dc.prox ? ''
            : dc.comum ? '<p class="i-avulso num">O comum é <b>' + brl.format(dc.comum) + '</b> por ' + esc(dc.un) + ', em ' + dc.n + ' opções.</p>'
            : '<p class="i-avulso num">Avulso, o mais barato: <b>' + brl.format(best.v / dc.q0) + '</b> por ' + esc(dc.un) + (igualQ(dc.q0, 1) ? '' : ' · ' + esc(medidaTxt(dc.q0, dc.b)) + ' por ' + brl.format(best.v))
              + ' (' + abreLink(linkCompra(best.id, best.obs || x.it.produto, best.link), 'i-txtlink', esc(G[best.id].nome)) + vistoHtml(x.it.produto, best.id, ', ') + ')</p>')
        : '<div class="i-best-wrap">' + abreLink(linkCompra(best.id, best.obs || x.it.produto, best.link), 'i-best i-link', '<span class="lbl">' + (best.parecido ? 'Parecido' : 'Mais barato') + '</span><span class="por num' + acimaCls(x, best.id) + '">' + brl.format(best.v * N) + (N > 1 ? '<span class="un">' + N + ' × ' + brl.format(best.v) + '</span>' : '') + '</span><span class="i-store">' + esc(G[best.id].nome) + ' <span class="chip">' + esc(G[best.id].singular) + '</span>' + (best.clube ? ' <span class="chip selo">Clube</span>' : '') + (best.desc ? ' <span class="chip selo">−' + pctTxt(best.desc) + '%</span>' : '') + vistoHtml(x.it.produto, best.id) + '</span>' + setaLink(linkCompra(best.id, '', best.link)), cmpAttr(x.it.produto, best.obs || x.it.produto, G[best.id].nome, best.v, q0De(x.it.produto), baseDe(x.it.produto))) + limpaBtn + '</div>'
          )
      + (outrasChips || proxLinha ? '<details class="i-det i-outras" data-det="' + esc(kIt + '|outras') + '"' + (DET_ABERTO[kIt + '|outras'] || CMP ? ' open' : '') + '><summary><svg class="det-ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M20.6 13.4l-7.2 7.2a2 2 0 0 1-2.8 0L2 12V2h10l8.6 8.6a2 2 0 0 1 0 2.8z"/><circle cx="7" cy="7" r="1.5"/></svg>Outras opções (' + (outrasChips ? p.length - 1 : 1) + ')</summary><div class="i-tam">' + proxLinha + (!outrasChips ? '' : '<ul class="i-others num">' + p.slice(1).map(function(y){ return '<li' + (ehEscolha(x.it, y.id, null, y.obs) ? ' class="escolhida"' : '') + cmpAttr(x.it.produto, y.obs || x.it.produto, G[y.id].nome, y.v, q0De(x.it.produto), baseDe(x.it.produto)) + '>' + abreLink(linkCompra(y.id, y.obs || x.it.produto, y.link), 'i-chip', '<span class="ic-n">' + esc(G[y.id].curto) + '</span><b class="num' + acimaCls(x, y.id) + '">' + brl.format(y.v) + '</b>' + (y.online && y.carrinho ? '<small>+ frete</small>' : y.online && y.frete ? '<small>c/ frete</small>' : '') + (y.clube ? '<small>clube</small>' : '') + (y.desc ? '<small>−' + pctTxt(y.desc) + '%</small>' : '') + vistoHtml(x.it.produto, y.id)) + '' + botaoEscolher(x.it, y.id, null, y.obs, G[y.id].nome + ' por ' + brl.format(y.v)) + '</li>'; }).join('') + '</ul>') + '</div></details>' : '')
      + blocoAParte(x)
      + dicaClube(p, best)
      + detalhesCompra(x, p, dc, mt)
      + blocoHistorico(x)
      + blocoSimilares(x, p)
      + blocoProcurado(x.it.produto, 'Em ' + onde + quandoPrecos(p))  // Recolhido, logo embaixo dos Similares
      + blocoAcoes('<button type="button" class="ghost big ic-btn i-rebusca" data-buscapreco="' + x.i + '"' + (itBuscando(x.it.produto) ? ' aria-busy="true"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M20 11a8 8 0 1 0-2.3 5.7"/><path d="M20 5v6h-6"/></svg>' + itBuscaTxt(x.it.produto) : '><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M20 11a8 8 0 1 0-2.3 5.7"/><path d="M20 5v6h-6"/></svg>Buscar de novo') + '</button>'
        // Os similares (a mesma seção da loja) só vêm da busca direta; ligados, o mesmo lugar os esconde
        + (estado.opcoes.lojas_diretas || x.it.similares ? '<button type="button" class="ghost big ic-btn i-sim" data-sim="' + x.i + '" aria-pressed="' + !!x.it.similares + '" aria-label="' + (x.it.similares ? 'Esconder os similares' : 'Buscar similares') + '"' + (itBuscando(x.it.produto) ? ' disabled' : '') + '>' + (x.it.similares ? '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3.5" y="3.5" width="17" height="17" rx="4"/><path d="M8 12.5l3 3 5.5-6"/></svg>' : '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3.5" y="3.5" width="17" height="17" rx="4"/></svg>') + 'Similares</button>' : ''))
      + (itErro(x.it.produto) ? '<p class="i-erro" role="status">' + esc(itErro(x.it.produto)) + '</p>' : '')  // O erro da busca deste item, só nele
      + '</li>';
  };
  var como = agruparLista(itens), fech = ui.gruposLista || {};
  // No Nenhum, a lista num cartão só, Itens, que fecha como um grupo (nenhum:todos), e o Abrir tudo aparece
  var gs = como ? gruposLista(itens, como) : [{k:'todos', nome:'Itens', ic:'list', itens:itens}];
  $('wish').innerHTML = gs.map(function(g){
    var id = (como || 'nenhum') + ':' + g.k, off = !!fech[id];
    // O grupo é um cartão com o título e os itens dele numa lista de dentro (.grp-itens), separados pela linha fina
    return '<li class="wish-grp' + (off ? ' fechado' : '') + '"><button type="button" class="grp-h" tabindex="-1" data-grupo="' + esc(id) + '" aria-expanded="' + !off + '"><span class="grp-ic">' + icAg(g.ic) + '</span><b>' + esc(g.nome) + '</b><span class="grp-n">' + (g.itens.length === 1 ? '1 item' : g.itens.length + ' itens') + '</span></button>'
      + (off ? '' : '<ul class="grp-itens">' + g.itens.map(cartao).join('') + '</ul>') + '</li>';
  }).join('');
  pintaCmp();
  requestAnimationFrame(alinhaMelhorLista);
}
export function alinhaMelhorLista(){
  [].forEach.call(document.querySelectorAll('#wish .grp-itens'), function(ul){
    var cards = [].slice.call(ul.querySelectorAll(':scope > .item'));
    cards.forEach(function(li){ var b = li.querySelector('.i-best'); if (b) b.style.minHeight = ''; });
    if (cards.length < 2) return;
    var rows = [];
    cards.forEach(function(li){
      var top = Math.round(li.getBoundingClientRect().top);
      var row = rows.filter(function(r){ return Math.abs(r.top - top) <= 6; })[0];
      if (!row){ row = {top: top, bests: []}; rows.push(row); }
      var b = li.querySelector('.i-best');
      if (b && !li.classList.contains('wait')) row.bests.push(b);
    });
    rows.forEach(function(row){
      if (row.bests.length < 2) return;
      var maxH = 0;
      row.bests.forEach(function(b){ maxH = Math.max(maxH, Math.ceil(b.getBoundingClientRect().height)); });
      if (maxH > 0) row.bests.forEach(function(b){ b.style.minHeight = maxH + 'px'; });
    });
  });
}
var alinhaListaT;
window.addEventListener('resize', function(){ clearTimeout(alinhaListaT); alinhaListaT = setTimeout(alinhaMelhorLista, 80); });
// ----- Minha lista › Agrupar por Nenhum (a ordem de sempre), Onde comprar (o setor de cada item, com mais de um setor ligado) e Loja (onde está o
// preço escolhido: a sua escolha, a melhor compra ou o mais barato; sem preço no fim). O título fecha o bloco (fechado, o escolhido ao lado); cada
// grupo fecha pelo nome; o aparelho lembra (ui.agrupar, ui.agruparFechado, ui.gruposLista).
var IC_AG = {
  layers: '<path d="m12 3 9 5-9 5-9-5z"/><path d="m3 13 9 5 9-5"/>', list: '<path d="M9 6h11M9 12h11M9 18h11"/><path d="M4 6h.01M4 12h.01M4 18h.01"/>',
  tag: '<path d="M3 12V4h8l10 10-8 8z"/><circle cx="7.5" cy="7.5" r="1.5"/>', store: '<path d="M3 9l1.5-5h15L21 9M3 9h18v2a3 3 0 0 1-6 0 3 3 0 0 1-6 0 3 3 0 0 1-6 0zM5 13v7h14v-7"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>', globe: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18"/>',
  grid: '<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>',
  cards: '<rect x="3.5" y="4" width="17" height="7" rx="1.5"/><rect x="3.5" y="13" width="17" height="7" rx="1.5"/>',
  ordenar: '<path d="m21 16-4 4-4-4"/><path d="M17 20V4"/><path d="m3 8 4-4 4 4"/><path d="M7 4v16"/>'
};
export function icAg(k){ return '<svg viewBox="0 0 24 24" aria-hidden="true">' + (IC_AG[k] || k) + '</svg>'; }  // Ou o desenho, direto (o do setor)
// Na primeira vez, o Agrupar por, o Ver como e o Filtros das Lojas nascem fechados no celular (a lista aparece logo, com o escolhido ao lado do
// nome) e abertos no computador; depois, vale o que o aparelho lembra
export function altoFechado(k){ return typeof ui[k] === 'boolean' ? ui[k] : !noComputador(); }
// 1.57.0 (PADROES.md): de início, a que mais ajuda (a primeira); o Nenhum por último
function opcoesAgrupar(){
  return (setoresLigados().length > 1 ? [['setor', 'Onde comprar', 'tag']] : []).concat([['loja', 'Loja', 'store'], ['nenhum', 'Nenhum', 'list']]);
}
export function agruparLista(itens){
  if (itens.length < 2) return '';
  var v = ui.agrupar || '', ops = opcoesAgrupar();
  var k = ops.some(function(o){ return o[0] === v; }) ? v : ops[0][0];
  return k === 'nenhum' ? '' : k;
}
function lojaDe(x, p){
  var es = escolhaDe(x.it, p); if (es) return es.y.id;
  var mt = melhorTamanho(x.it, x.r, p), dc = mt && mt.principal ? mt.dica : null;
  return dc ? dc.id : p[0].id;
}
export function gruposLista(itens, como){
  var by = {}, ordem = [];
  var put = function(k, nome, ic, x){ if (!by[k]){ by[k] = {k:k, nome:nome, ic:ic, itens:[]}; ordem.push(k); } by[k].itens.push(x); };
  itens.forEach(function(x){
    if (como === 'setor'){ var s = setorDe(x.it.produto); put(s || '_', s ? SETORES[s] : 'Qualquer lugar', s ? IC_PICK[s] : 'globe', x); return; }
    var p = precosDe(x.it.produto);
    if (!p.length){ put('_', 'Sem preço', 'clock', x); return; }
    var id = lojaDe(x, p); put(id, (G[id] || {}).nome || id, 'store', x);
  });
  var setores = Object.keys(SETORES);
  return ordem.map(function(k){ return by[k]; }).sort(function(a, b){
    if ((a.k === '_') !== (b.k === '_')) return a.k === '_' ? 1 : -1;
    if (como === 'setor') return setores.indexOf(a.k) - setores.indexOf(b.k);
    return (b.itens.length - a.itens.length) || a.nome.localeCompare(b.nome, 'pt-BR');
  });
}
function pintaAgrupar(itens){
  var el = $('listaAgrupar'), ok = itens.length >= 1 && !(SELL && !SELL.rep);
  el.hidden = !ok; $('listaAlto').hidden = !ok;  // O cartão do alto da lista (.alto-lista) some junto
  if (!ok){ el.replaceChildren(); return; }
  var ops = opcoesAgrupar(), cur = agruparLista(itens) || 'nenhum', shut = altoFechado('agruparFechado');
  var nome = (ops.filter(function(o){ return o[0] === cur; })[0] || ops[0])[1];
  el.className = 'agrupar' + (shut ? ' fechado' : '');
  el.innerHTML = '<button type="button" class="agrupar-l" id="listaAgruparL" tabindex="-1" data-agrupar-dobra aria-expanded="' + !shut + '">' + icAg('layers') + '<span>Agrupar por</span>' + (shut ? '<span class="agrupar-val">· ' + esc(nome) + '</span>' : '') + '</button>'
    + (shut ? '' : '<div class="seg agrupar-seg" role="group" aria-labelledby="listaAgruparL" data-n="' + ops.length + '" style="--n:' + ops.length + '">' + ops.map(function(o){
      return '<button type="button" data-agrupar="' + o[0] + '" aria-pressed="' + (o[0] === cur) + '">' + icAg(o[2]) + '<span>' + esc(o[1]) + '</span></button>';
    }).join('') + '</div>');
}
function pintaVerComo(itens, resumida){
  var el = $('visLista'), ok = itens.length >= 2 && !(SELL && !SELL.rep);
  el.hidden = !ok;
  if (!ok){ el.replaceChildren(); return; }
  var shut = altoFechado('verFechado'), nome = resumida ? 'Resumida' : 'Completa';
  el.className = 'agrupar' + (shut ? ' fechado' : '');
  el.innerHTML = '<button type="button" class="agrupar-l" id="listaVerL" tabindex="-1" data-ver-dobra aria-expanded="' + !shut + '">' + icAg('grid') + '<span>Ver como</span>' + (shut ? '<span class="agrupar-val">· ' + nome + '</span>' : '') + '</button>'
    + (shut ? '' : '<div class="seg agrupar-seg" role="group" aria-labelledby="listaVerL" data-n="2" style="--n:2">'
      + '<button type="button" data-vis="completa" aria-pressed="' + !resumida + '">' + icAg('cards') + '<span>Completa</span></button>'
      + '<button type="button" data-vis="resumida" aria-pressed="' + resumida + '">' + icAg('list') + '<span>Resumida</span></button>'
      + '</div>');
}
// ----- a lista resumida: o item, o preço escolhido (a sua escolha, a melhor compra ou o mais barato) e onde comprar -----
export var RES_ABERTO = {};
export function setRES_ABERTO(v) { return (RES_ABERTO = v); }
export function precoResumido(x, p){
  var best = p[0], mt = melhorTamanho(x.it, x.r, p), dc = mt && mt.principal ? mt.dica : null, es = escolhaDe(x.it, p);
  var N = qtdDe(x.it), vezes = N > 1 ? N + ' × · ' : '';
  if (es) return {id:es.y.id, v:es.total * vezesDe(x.it, es), onde:(vezesDe(x.it, es) > 1 ? vezes : '') + G[es.y.id].nome + (es.emb ? ' · ' + es.emb : ''), emb:!!(es.sim || es.emb)};
  if (dc) return {id:dc.id, v:dc.total, onde:G[dc.id].nome + ' · ' + dc.como, emb:true};
  return {id:best.id, v:best.v * N, onde:vezes + G[best.id].nome};
}
// os comprados nesta rodada da lista pronta, no fim e recolhidos (como os inativos dos apps da família)
export var COMPRADOS_ABERTO = false;
export function setCOMPRADOS_ABERTO(v) { return (COMPRADOS_ABERTO = v); }
function pintaComprados(xs, aberta){
  var el = $('wishComprados');
  el.innerHTML = !aberta || !xs.length ? '' : '<details class="inativas" data-inat="comprados"' + (COMPRADOS_ABERTO ? ' open' : '') + '><summary>Comprados (' + xs.length + ')</summary><ul class="rows">'
    + xs.map(function(x){ return '<li class="row comprado"><span class="r-name">' + esc(x.it.produto) + '</span><button type="button" class="ghost big" data-descomprar="' + x.i + '">' + bIc('x') + 'Desmarcar</button></li>'; }).join('') + '</ul></details>';
}
function linhaResumida(x, p, soon){
  var r = p.length ? precoResumido(x, p) : null, k = norm(x.it.produto);
  return '<li class="item mini" data-k="' + esc(k) + '"><button type="button" class="i-mini" data-abrir="' + esc(k) + '" aria-expanded="false">' + iconeItem(x.it.produto, p.length ? G[p[0].id].cat : null)
    + '<span class="i-prod">' + esc(x.it.produto) + chipGratis(gratisDe(x.it.produto)) + (casaDe(x.it.produto) ? ' <span class="chip selo">Tem em casa</span>' : '') + chipBaixa(x) + chipAlergia(x.it.produto) + '</span>' + (AMADOS[x.it.produto] ? '<span class="i-mini-amado" title="Vocês amam">' + ICO_AMADO + '</span>' : '') + (soon ? '<span class="soon-dot" title="' + esc(x.r.txt || '') + '"></span>' : '')
    + (r ? '<span class="i-mini-v num"><b class="num' + acimaCls(x, r.emb ? '' : r.id) + '">' + brl.format(r.v) + '</b><small>' + esc(r.onde) + '</small>' + vistoHtml(x.it.produto, r.id) + '</span>'
      : '<span class="i-mini-v sem"><b>' + (itBuscando(x.it.produto) ? itBuscaTxt(x.it.produto) : 'Sem preço') + '</b></span>') + '</button></li>';
}
// ----- Selecionar, como no InventarIA, no ResolvIA e no GerencIA: Selecionar (ou segurar o dedo num item), marcar vários (ou Todos) e, de uma vez,
// Comprei hoje ou Alterar (onde comprar e, com as listas prontas, para qual lista), ou Tirar da lista; depois, o Desfazer. A seleção vale só para o
// que está na lista aberta; o Voltar do celular sai.
export var SELL = null, SELL_VOLTA = null, SELL_DESFAZ = null, SELL_DEPOIS = {}, SELL_JUNTO = null, TOAST_MAIS = null, PAGO_FEITO = null, SELL_INV = [], INV_ANTES = [];
export function setSELL_JUNTO(v) { return (SELL_JUNTO = v); }
export function setPAGO_FEITO(v) { return (PAGO_FEITO = v); }
export function setSELL_INV(v) { return (SELL_INV = v); }
export function setINV_ANTES(v) { return (INV_ANTES = v); }
export function setSELL_VOLTA(v) { return (SELL_VOLTA = v); }
export function setSELL_DESFAZ(v) { return (SELL_DESFAZ = v); }
export function setSELL(v) { return (SELL = v); }
export var CHECK = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg>';
export var IC_SEL = {
  comprei: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 8h14l-1.2 12H6.2z"/><path d="M9 8V6a3 3 0 0 1 6 0v2"/><path d="M9.3 14.2l2 2 3.6-3.7"/></svg>',
  alterar: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 20h4L19 9l-4-4L4 16z"/><path d="m13.5 6.5 4 4"/></svg>',
  apagar: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3"/></svg>',
  salvar: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m5 12.5 4.5 4.5L19 7"/></svg>',
  todos: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M13 5h8M13 12h8M13 19h8"/><path d="m3 17 2 2 4-4M3 7l2 2 4-4"/></svg>'
};
export function histSel(){ try { return !!(history.state && history.state.sell); } catch { return false; } }
function linhaSel(x){
  var k = norm(x.it.produto), on = !!SELL.sel[k], p = precosDe(x.it.produto), r = p.length ? precoResumido(x, p) : null;
  return '<li class="item mini sel' + (on ? ' on' : '') + '" data-k="' + esc(k) + '"><button type="button" class="i-mini" data-selit="' + esc(k) + '" aria-pressed="' + on + '">'
    + '<span class="sel-marca" aria-hidden="true">' + CHECK + '</span>' + iconeItem(x.it.produto, p.length ? G[p[0].id].cat : null)
    + '<span class="i-prod">' + esc(x.it.produto) + (qtdDe(x.it) > 1 ? ' · ' + qtdDe(x.it) : '') + chipGratis(gratisDe(x.it.produto)) + '</span>'
    + (r ? '<span class="i-mini-v num"><b>' + brl.format(r.v) + '</b><small>' + esc(r.onde) + '</small>' + vistoHtml(x.it.produto, r.id) + '</span>' : '') + '</button></li>';
}
// o Comprei hoje de um item, dos marcados no Selecionar e do Comprar agora: a compra de hoje, o comprado da lista pronta (lo; sem ela, como na
// Conversa, as listas prontas do item) e a Reposição, que recomeça de hoje (o InventarIA fica sabendo e a tela pergunta quanto dura)
export function compraHoje(its, lo){
  var hoje = hojeSP();
  its.forEach(function(it){
    if (arr(it.compras).indexOf(hoje) < 0) it.compras = arr(it.compras).concat([hoje]);
    (lo !== undefined ? [lo] : listasOn() ? arr(it.listas).map(listaObj) : []).forEach(function(l){
      if (l && arr(l.comprados).indexOf(norm(it.produto)) < 0) l.comprados = arr(l.comprados).concat([norm(it.produto)]);
    });
    repComprou(it.produto);
  });
}
export function toastDesfazer(msg, mais){
  // como ficou: o Desfazer desfaz só esta mudança (o que entrou depois dela, daqui ou de outro aparelho, fica)
  SELL_DEPOIS = {}; PAGO_FEITO = null; SELL_JUNTO = null; SELL_INV = [];
  Object.keys(JSON.parse(SELL_DESFAZ || '{}')).forEach(function(k){ if (estado[k] !== undefined) SELL_DEPOIS[k] = copia(estado[k]); });
  mostraDesfazer(msg, mais);
}
export function mostraDesfazer(msg, mais){
  var t = $('toast');
  TOAST_MAIS = mais || null;
  t.innerHTML = '<span class="toast-m">' + esc(msg) + '</span> <span class="toast-as">'
    + (mais ? '<button type="button" class="link toast-a" id="toastMais">' + mais.ic + esc(mais.rot) + '</button> ' : '')
    + '<button type="button" class="link toast-a" id="selDesfazer"><svg class="toast-ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M9 14 4 9l5-5"/><path d="M4 9h11a5 5 0 0 1 0 10h-3"/></svg>Desfazer</button></span>';
  t.hidden = false; t.classList.add('com-acao');
  clearTimeout(toastT); setToastT(setTimeout(function(){ t.hidden = true; t.classList.remove('com-acao'); }, 7000));
}
// O aviso com o Desfazer do que não mora no config (o de cima devolve o config)
export function toastFaz(msg, rot, faz){
  mostraDesfazer(msg, {ic:'<svg class="toast-ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M9 14 4 9l5-5"/><path d="M4 9h11a5 5 0 0 1 0 10h-3"/></svg>', rot:rot, faz:faz});
  $('selDesfazer').remove();
}
$('toast').addEventListener('click', function(e){
  if (e.target.closest('#toastMais') && TOAST_MAIS){
    var mais = TOAST_MAIS; TOAST_MAIS = null;
    this.hidden = true; this.classList.remove('com-acao'); clearTimeout(toastT);
    mais.faz(); return;
  }
  if (!e.target.closest('#selDesfazer') || !SELL_DESFAZ) return;
  var v = JSON.parse(SELL_DESFAZ); SELL_DESFAZ = null;
  Object.keys(v).forEach(function(k){ estado[k] = estado[k] === undefined ? v[k] : juntaTres(SELL_DEPOIS[k], v[k], copia(estado[k]), k); });
  if (v.reposicao){ setREP_COMP(null); pintaRepComprou(); }  // a pergunta de quanto dura era da compra desfeita
  if (SELL_JUNTO){ SELL_JUNTO(); SELL_JUNTO = null; }  // O que ficou marcado no Comprar agora volta
  if (PAGO_FEITO){ desfazPago(PAGO_FEITO); PAGO_FEITO = null; }  // e o preço pago sai junto
  SELL_INV.forEach(repDesfazInventario); SELL_INV = [];  // Lá também
  this.hidden = true; this.classList.remove('com-acao');
  salvar('Desfeito'); tudo();
});
/* =====: o Quanto pagou?, do aviso do Comprei hoje e do fim do Comprar agora. O preço vai à parte da lista (POST api/pago): entra no Histórico de
   preços do item e no Gasto por mês e por loja dos Gráficos. Sem conexão, fica neste aparelho (KEY_PAGO) e vai quando ela volta, como as mudanças da
   lista. */
export var KEY_PAGO = 'ofertas-bairro:pago-por-salvar', PAGO = null, PAGO_VAI = false, pagoT = null;
export function setPAGO_VAI(v) { return (PAGO_VAI = v); }
export function setPagoT(v) { return (pagoT = v); }
export function setPAGO(v) { return (PAGO = v); }
export var IC_PAGO = '<rect width="20" height="12" x="2" y="6" rx="2"/><circle cx="12" cy="12" r="2"/><path d="M6 12h.01M18 12h.01"/>';
export function compradosTxt(n){ return (n === 1 ? '1 item comprado' : n + ' itens comprados') + ' hoje'; }
// «1.299,90», «12,5» e «12.50» → o número (0 sem um)
export function lerReais(t){
  t = String(t || '').replace(/[^\d.,]/g, '');
  if (t.indexOf(',') >= 0 || /^\d{1,3}(\.\d{3})+$/.test(t)) t = t.replace(/\./g, '').replace(',', '.');
  var n = Math.round(Number(t) * 100) / 100;
  return n > 0 && n < 1000000 ? n : 0;
}
function fechaRes(x, resumida){
  return resumida ? ' data-fechar="' + esc(norm(x.it.produto)) + '" role="button" tabindex="0" aria-expanded="true" title="Resumir"' : '';
}
$('visLista').addEventListener('click', function(e){
  var b = e.target.closest('button'); if (!b) return;
  if (b.hasAttribute('data-ver-dobra')){ ui.verFechado = !altoFechado('verFechado'); salvarUI(); pintaLista(); return; }
  ui.lista = b.dataset.vis; salvarUI(); RES_ABERTO = {}; pintaLista();
});
$('wishComprados').addEventListener('click', function(e){
  var b = e.target.closest('[data-descomprar]'); if (!b) return;
  var it = estado.lista[Number(b.dataset.descomprar)], lo = listaObj(listaAtual()); if (!it || !lo) return;
  lo.comprados = arr(lo.comprados).filter(function(k){ return k !== norm(it.produto); });
  salvar('Desmarcado: ' + it.produto); tudo();
});
aoAbrir($('wishComprados'), function(d, abriu){ if (d.dataset.inat === 'comprados') COMPRADOS_ABERTO = abriu; });
$('listaAgrupar').addEventListener('click', function(e){
  var b = e.target.closest('button'); if (!b) return;
  if (b.hasAttribute('data-agrupar-dobra')) ui.agruparFechado = !altoFechado('agruparFechado');
  else ui.agrupar = b.dataset.agrupar || '';
  salvarUI(); pintaLista();
});
$('wish').addEventListener('click', function(e){
  var gh = e.target.closest('[data-grupo]');
  if (gh){ var f = ui.gruposLista || {}; if (f[gh.dataset.grupo]) delete f[gh.dataset.grupo]; else f[gh.dataset.grupo] = true; ui.gruposLista = f; salvarUI(); pintaLista(); return; }
  var a = e.target.closest('[data-abrir]');
  if (a){ RES_ABERTO[a.dataset.abrir] = true; pintaLista(); return; }
  // o nome do cartão aberto (na resumida) fecha; os botões e os links dele, não
  var f = e.target.closest('.i-head[data-fechar]');
  if (f && !e.target.closest('a, button')){ delete RES_ABERTO[f.dataset.fechar]; pintaLista(); }
});
$('wish').addEventListener('error', function(e){
  var im = e.target;
  if (im && im.classList && im.classList.contains('i-foto')){
    REP_FOTO_FALHOU[im.dataset.foto] = true;
    var bt = im.closest('.i-foto-btn'); if (bt) bt.remove(); else im.remove();
  }
}, true);
$('wish').addEventListener('keydown', function(e){
  var f = e.target.closest && e.target.closest('.i-head[data-fechar]');
  if (f && (e.key === 'Enter' || e.key === ' ')){ e.preventDefault(); delete RES_ABERTO[f.dataset.fechar]; pintaLista(); }
});
