/* As Ofertas. */
import { acompanhaBusca, mostraBusca, recarrega } from "../api/search.js";
import { semHA, toast } from "../api/server.js";
import { fmtDiaSP } from "../components/ai-usage.js";
import { marcaAbas } from "../components/folds.js";
import { IC_PICK, icPick } from "../components/icons.js";
import { aoAbrir, bIc, iconesGrupos, svgT } from "../components/title-icons.js";
import { JN, abreJanela, corpoJanela } from "../components/window.js";
import { $, arr, brl, esc, tira } from "../core/boot.js";
import { abrirMais, chipNovo, daListaLendo, gravaCor, naLista, nota, pedeDaLista, porQue } from "../core/navigation.js";
import { acompanha, salvar } from "../core/save.js";
import { CAT, D, G, LOJA, MODO, NUNCA, ROTULO_TAG, estado, exemplo, filtro, fonteLink, menuAberto, petsTotal, setCAT, setFiltro, setMenuAberto, setTermoAberto, termoAberto, ui } from "../core/state.js";
import { aplicaCor, corAtual, corDaPaleta, salvarUI } from "../core/theme.js";
import { dataAno, dataBR, diasAte, hojeSP, km, linkOferta, norm, pct, validade } from "../helpers/format.js";
import { SEM_ONLINE, escondida, idOf, nuncaProduto, palavraDe, tiraNunca } from "../helpers/offers.js";
import { ICO_ABRIR, abreLink, medidaTxt, porUn } from "../helpers/price-math.js";
import { blocoPrecoBom } from "./ai-settings.js";
import { linhaGratis } from "./benefits.js";
import { avaliaOferta } from "./chat.js";
import { pintaCupons } from "./coupons.js";
import { INTEG, PB_ON, PB_PEDE, precoBom } from "./integrations.js";
import { altoFechado, icAg } from "./list.js";
import { ICO_ESTRELA, notaBR, qtdBR } from "./review.js";
import { ROTAS } from "./route.js";
import { pintaCores, pintaPerfil } from "./settings-look.js";
import { iaOn } from "./settings-options.js";
import { semPrecos } from "./stores.js";

export function corDaCasa(){
  if (!estado) return;
  if (estado.cor === null && estado.cor_dia === null){
    estado.cor = corDaPaleta(ui.cor) || null; estado.cor_dia = ui.corDia !== false;
    gravaCor();
  }
  var cor = corDaPaleta(estado.cor) || undefined, dia = estado.cor_dia !== false;
  if (ui.cor !== cor || ui.corDia !== dia){ ui.cor = cor; ui.corDia = dia; salvarUI(); }
  aplicaCor(corAtual());
  if ($('cores')) pintaCores();
}

// ===== Ofertas =====
export function pintaOfertasTela(){
  var ativas = D.categorias.filter(function(c){ return estado.categorias.indexOf(c.id) >= 0; });
  if (!ativas.some(function(c){ return c.id === ui.aba; })) ui.aba = ativas[0].id;
  setCAT(ativas.filter(function(c){ return c.id === ui.aba; })[0]);
  $('cats').innerHTML = ativas.map(function(c){ var p = IC_PICK[c.id]; return '<button type="button" role="tab" data-cat="' + c.id + '" aria-selected="' + (c.id === CAT.id) + '">' + (p ? '<svg viewBox="0 0 24 24" aria-hidden="true">' + p + '</svg>' : '') + '<span>' + esc(c.nome) + '</span></button>'; }).join('');
  $('cats').hidden = ativas.length < 2; marcaAbas();
  var sp = semPrecos(CAT);
  $('semPrecos').hidden = !sp.length;
  $('semPrecos').innerHTML = sp.length ? '<details class="rot-aviso"><summary>'
    + '<svg class="ra-ic" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 8v5M12 16.5h.01"/></svg>'
    + '<span class="ra-t">Sem preços</span>'
    + '<span class="ra-n num">' + sp.length + (sp.length === 1 ? ' loja' : ' lojas') + '</span>'
    + '<svg class="ra-ch" viewBox="0 0 24 24" aria-hidden="true"><path d="M6 9l6 6 6-6"/></svg>'
    + '</summary><ul class="rot-aviso-lista">'
    + sp.map(function(l){ return '<li>' + esc(G[l.rede].nome) + '</li>'; }).join('')
    + '</ul><div class="i-botoes rot-aviso-acoes">'
    + '<button type="button" class="ghost big so-ia" data-enc="' + esc(sp.length === 1 ? G[sp[0].rede].nome : '') + '">' + bIc('image') + 'Mandar encarte</button>'
    + '<button type="button" class="ghost big" data-ir="lojasSec">' + bIc('plus') + 'Adicionar site</button>'
    + '</div></details>' : '';
  $('catNote').textContent = CAT.id === 'petshops' && !petsTotal() ? 'Sem pets no seu perfil, as ofertas daqui ficam escondidas. Ajuste em Configurações › Casa.' : (exemplo && CAT.aviso ? CAT.aviso : '');
  $('ofertasMeta').textContent = CAT.id === 'farmacias'
    ? ''
    : CAT.id === 'online'
    ? 'Preço com frete para o seu CEP.'
    : CAT.id === 'petshops'
    ? 'Só para os pets do seu perfil.'
    : '';
  if (filtro !== 'todas' && (!acompanha(filtro) || !comOferta()[filtro])) setFiltro('todas');
  pintaResumo(); pintaFiltros(); pintaDeals(); pintaCupons(); pedeDaLista();
}
$('cats').addEventListener('click', function(e){
  var b = e.target.closest('button'); if (!b) return;
  ui.aba = b.dataset.cat; salvarUI(); setFiltro('todas'); setMenuAberto(null);
  pintaOfertasTela();
});

function ofertasDaAba(){ return arr(CAT.ofertas).filter(function(o){ return acompanha(o.rede); }); }
function pintaResumo(){
  var cup = arr(CAT.cupons).filter(function(c){ return acompanha(c.rede) && c.status === 'confirmado' && c.codigo && (!c.valido_ate || diasAte(c.valido_ate) >= 0); })
    .sort(function(a, b){ return (b.valor || 0) - (a.valor || 0); })[0];
  $('sumCupom').textContent = cup ? cup.codigo : '—';
  $('sumCupomS').textContent = cup ? G[cup.rede].nome + ' · ' + (/^R\$/.test(cup.beneficio) ? cup.beneficio : cup.beneficio.charAt(0).toLowerCase() + cup.beneficio.slice(1)) + ' · ' + validade(cup).t.toLowerCase() : 'Os cupons do app da loja entram pelo print, em Mais › Lojas';
  var lista = ofertasDaAba(), vis = lista.filter(function(o){ return !escondida(o); }).sort(function(a, b){ return nota(b) - nota(a); });
  var top = vis.filter(function(o){ return !o.site_novo; })[0];
  TOP_ID = top ? idOf(top) : null;
  $('sumTop').textContent = top ? (top.preco_normal ? '−' + pct(top) + '%' : brl.format(top.preco_oferta)) : '—';
  $('sumTopS').textContent = top ? top.produto.split(' · ')[0] + ' · ' + G[top.rede].nome + (porQue(top) ? ' · ' + porQue(top).toLowerCase() : '') : 'Nada por enquanto';
  // quadro vazio não ocupa espaço: sem cupom ou sem destaque, ele some (as escondidas ficam no fim das ofertas)
  $('factCupom').hidden = !cup; $('factTop').hidden = !top;
  mostraResumo();
}
// Procurando, só o que é achado
function mostraResumo(){ $('resumo').hidden = !!OF_BUSCA || ($('factCupom').hidden && $('factTop').hidden); }
var TOP_ID = null;
// tocar no Destaque leva à oferta: Todas as lojas, a linha no meio da tela, piscando
$('factTop').addEventListener('click', function(){
  if (!TOP_ID) return;
  if (ui.ofSoLista && !ofertasDaAba().some(function(o){ return idOf(o) === TOP_ID && naLista(o); })) soLista(false);
  if (filtro !== 'todas' || OF_BUSCA){ setFiltro('todas'); OF_BUSCA = ''; $('ofBusca').value = ''; mostraResumo(); pintaFiltros(); pintaCupons(); }
  setMenuAberto(null); pintaDeals();
  var li = [].filter.call($('deals').children, function(x){ return x.dataset.oferta === TOP_ID; })[0];
  if (!li) return;
  var calmo = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  li.scrollIntoView({block:'center', behavior:calmo ? 'auto' : 'smooth'});
  li.classList.remove('achada'); void li.offsetWidth; li.classList.add('achada');
  setTimeout(function(){ li.classList.remove('achada'); }, 2600);
});

export function regional(id){ return !!(LOJA[id] && LOJA[id].regional); }
function comOferta(){  // as lojas que têm oferta para mostrar (as escondidas não contam)
  var tem = {};
  ofertasDaAba().forEach(function(o){ if (!escondida(o)) tem[o.rede] = true; });
  return tem;
}
function pintaFiltros(){
  var tem = comOferta(), redes = arr(CAT.redes).filter(function(r){ return acompanha(r.id) && tem[r.id]; });
  // A loja em botões, todas à vista, no Filtros (era uma caixa de seleção desde a 1.36.0). Com uma loja só, o Filtros fica com o Só o que está na
  // lista
  $('ofAlto').hidden = $('ofFiltros').hidden = !redes.length;
  if (filtro !== 'todas' && !redes.some(function(r){ return r.id === filtro; })) setFiltro('todas');
  var bt = function(r){ return '<button type="button" class="pick" data-loja="' + esc(r.id) + '" aria-pressed="' + (r.id === filtro) + '">'
    + (r.id === 'todas' ? svgT('store').replace('t-ic', 'pick-ic') : icPick(IC_PICK[CAT.id])) + '<span>' + esc(r.nome) + '</span></button>'; };
  var grupo = function(titulo, l){ return '<div class="group"><h3>' + titulo + '</h3><div class="picks" role="group" aria-label="' + titulo + '">' + l.map(bt).join('') + '</div></div>'; };
  var reg = CAT.id === 'online' ? redes.filter(function(r){ return regional(r.id); }) : [];
  var mkt = redes.filter(function(r){ return reg.indexOf(r) < 0; });
  $('filters').innerHTML = '<label class="ghost big rel-itens"><span class="rel-itens-l">' + icPick(IC_PICK.lista) + '<span>Só o que está na lista</span></span><input type="checkbox" class="switch" role="switch" id="ofSoLista"></label>'
    + (redes.length > 1 ? grupo('Loja', [{id:'todas', nome:'Todas'}].concat(mkt)) + (reg.length ? grupo('Mercados da região que entregam', reg) : '') : '');
  iconesGrupos($('filters'));
  marcaFiltro(); pintaOfOrdem();
}
function marcaFiltro(){  // a escolhida nos botões e, com o Filtros fechado, ao lado do nome
  var shut = altoFechado('ofFiltrosFechado');
  $('ofFiltros').classList.toggle('fechado', shut);
  $('ofFiltrosL').setAttribute('aria-expanded', String(!shut));
  $('filters').hidden = shut;
  $('ofFiltrosVal').hidden = !shut;
  var loja = filtro === 'todas' ? '' : (G[filtro] || {}).nome || '';  // o nome é o da rede: a loja (LOJA) só tem o endereço
  $('ofFiltrosVal').textContent = '· ' + (!ui.ofSoLista ? loja || 'Todas as lojas' : loja ? loja + ', só o que está na lista' : 'Só o que está na lista');
  $('ofSoLista').checked = !!ui.ofSoLista;
  Array.prototype.forEach.call($('filters').querySelectorAll('.pick'), function(b){ b.setAttribute('aria-pressed', String(b.dataset.loja === filtro)); });
}
$('ofFiltrosL').addEventListener('click', function(){ ui.ofFiltrosFechado = !altoFechado('ofFiltrosFechado'); salvarUI(); marcaFiltro(); });
$('filters').addEventListener('click', function(ev){
  var b = ev.target.closest('.pick');
  if (!b) return;
  setFiltro(b.dataset.loja); setMenuAberto(null); marcaFiltro(); pintaDeals();
});
function soLista(on){ ui.ofSoLista = on || undefined; salvarUI(); setMenuAberto(null); marcaFiltro(); pintaDeals(); }
$('filters').addEventListener('change', function(ev){ if (ev.target.id === 'ofSoLista') soLista(ev.target.checked); });
// O Ordenar por. O Para você é a ordem de sempre (o que está na lista, os interesses, o desconto)
var OF_ORDENS = [['voce', 'Para você', '<path d="m12 3 2.7 5.5 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.8 1-6.1L3.2 9.4l6.1-.9z"/>'],
  ['desconto', 'Maior desconto', '<path d="M19 5 5 19"/><circle cx="6.5" cy="6.5" r="2.5"/><circle cx="17.5" cy="17.5" r="2.5"/>'],
  ['preco', 'Menor preço', '<path d="M12 5v14"/><path d="m19 12-7 7-7-7"/>']];
function ofOrdem(){ return OF_ORDENS.filter(function(x){ return x[0] === ui.ofOrdem; })[0] || OF_ORDENS[0]; }
function ordenaOf(l){
  var k = ofOrdem()[0], n = k === 'voce' ? nota : k === 'desconto' ? pct : function(o){ return -o.preco_oferta; };
  return l.map(function(o){ return {o:o, n:n(o)}; }).sort(function(a, b){ return !!a.o.site_novo - !!b.o.site_novo || b.n - a.n || (k === 'desconto' ? a.o.preco_oferta - b.o.preco_oferta : 0); }).map(function(x){ return x.o; });
}
function pintaOfOrdem(){
  var el = $('ofOrdem'), shut = altoFechado('ofOrdemFechado'), k = ofOrdem();
  el.className = 'agrupar' + (shut ? ' fechado' : '');
  el.innerHTML = '<button type="button" class="agrupar-l" id="ofOrdemL" tabindex="-1" aria-expanded="' + !shut + '">' + icAg('ordenar') + '<span>Ordenar por</span>' + (shut ? '<span class="agrupar-val">· ' + k[1] + '</span>' : '') + '</button>'
    + (shut ? '' : '<div class="seg agrupar-seg" role="group" aria-labelledby="ofOrdemL" data-n="3">' + OF_ORDENS.map(function(x){
      return '<button type="button" data-ord="' + x[0] + '" aria-pressed="' + (x === k) + '">' + icAg(x[2]) + '<span>' + x[1] + '</span></button>'; }).join('') + '</div>');
}
$('ofOrdem').addEventListener('click', function(ev){
  var b = ev.target.closest('button'), v = b && b.dataset.ord; if (!b) return;
  if (v) ui.ofOrdem = v; else ui.ofOrdemFechado = !altoFechado('ofOrdemFechado');
  salvarUI(); pintaOfOrdem();
  var f = $('ofOrdem').querySelector(v ? '[data-ord="' + v + '"]' : '#ofOrdemL'); if (f) f.focus({preventScroll:true});
  if (v){ setMenuAberto(null); pintaDeals(); }
});
// A busca que não acha nada: a mesma frase em toda tela e o Limpar, que é o X do campo (o nosso ou o do navegador). Onde o campo está logo em cima
// (a barra lateral), só a frase
export var NADA_ACHADO = 'Nada com esse nome. Tente outra palavra.';
export function nadaAchado(campo){ return '<p>' + NADA_ACHADO + '</p><button type="button" class="ghost big" data-limpa-busca="' + campo + '">' + bIc('x') + 'Limpar</button>'; }
document.addEventListener('click', function(e){
  var b = e.target.closest && e.target.closest('[data-limpa-busca]'), i = b && $(b.dataset.limpaBusca), x = i && i.parentNode.querySelector('.busca-x');
  if (!i) return;
  if (x) x.click(); else { i.value = ''; i.dispatchEvent(new Event('input', {bubbles:true})); }
  i.focus({preventScroll:true});
});
export var OF_BUSCA = '';
$('ofBusca').addEventListener('input', function(){ OF_BUSCA = norm(this.value); setMenuAberto(null); mostraResumo(); pintaDeals(); pintaCupons(); });
function casaBusca(t){ return OF_BUSCA.split(' ').every(function(w){ return !w || t.indexOf(w) >= 0; }); }
// O Procurar do alto vale também para os cupons (a loja, o benefício, a condição e o código)
export function achaCupom(c){ return !OF_BUSCA || casaBusca(norm([(G[c.rede] || {}).nome, c.beneficio, c.condicao, c.codigo].join(' '))); }
function achaOferta(o){
  if (!OF_BUSCA) return true;
  return casaBusca(norm(o.produto + ' ' + ((G[o.rede] || {}).nome || '')));
}

var ROT_PRECO = {promo:'De', clube:'Sem clube', atacado:'Unitário'};
function tagPrincipal(o){ return arr(o.tags).filter(function(t){ return NUNCA.indexOf(t) >= 0; })[0] || arr(o.tags).filter(function(t){ return ROTULO_TAG[t] && t !== 'alimentos'; })[0]; }
export function pintaDeals(){
  var todas = ofertasDaAba().filter(function(o){ return (filtro === 'todas' || o.rede === filtro) && achaOferta(o); }), base = ui.ofSoLista ? todas.filter(naLista) : todas;
  var vis = ordenaOf(base.filter(function(o){ return !escondida(o); }));
  $('ofOrdem').hidden = vis.length < 2;  // sem o que ordenar, sai: procurando o que não há, a resposta fica à vista
  // as escondidas (pelo perfil, por Nunca mostrar ou só esta oferta) no fim, em Escondidas (N), recolhidas até um toque
  var ocu = base.filter(function(o){ return escondida(o); });
  $('dealsInat').innerHTML = ocu.length ? '<details class="inativas" data-inat="ofertas"' + (OCULTAS_ABERTO ? ' open' : '') + '><summary>Escondidas (' + ocu.length + ')</summary><ul class="deals">'
    + ocu.map(function(o){ return linhaOferta(o, escondida(o)); }).join('') + '</ul></details>' : '';
  if (!vis.length && ui.ofSoLista && todas.some(function(o){ return !escondida(o); })){
    // Há ofertas, e nenhuma é de um item da lista
    var lendo = estado.lista.length && daListaLendo(), onde = filtro !== 'todas' ? 'nesta loja' : ({farmacias:'nas farmácias', petshops:'nos pet shops', online:'nas lojas online'})[CAT.id] || 'nos mercados';
    $('deals').innerHTML = '<li class="busca-nada" role="status"><p>' + (!estado.lista.length ? 'Sua lista está vazia. Adicione os itens no Agora.' : lendo ? 'Procurando os itens da sua lista…'
      : OF_BUSCA ? 'Nada com esse nome na sua lista.' : 'Nenhum item da sua lista está em oferta ' + onde + '.') + '</p>' + (lendo ? '' : '<button type="button" class="ghost big" data-todas-ofertas>' + bIc('tag') + 'Ver todas as ofertas</button>') + '</li>';
    return;
  }
  if (!vis.length){
    var n = filtro !== 'todas' && G[filtro] ? G[filtro].nota : '';
    $('deals').innerHTML = OF_BUSCA ? '<li class="busca-nada" role="status">' + nadaAchado('ofBusca') + '</li>' : '<li class="empty">' + esc(n || (base.length ? 'Todas as ofertas daqui foram escondidas pelo seu perfil.'
      : CAT.id === 'online' && !estado.online.marketplaces.length ? SEM_ONLINE
      : 'Nenhuma oferta nas lojas que você acompanha. Toque em Buscar ofertas.')) + '</li>';
    return;
  }
  $('deals').innerHTML = vis.map(function(o){ return linhaOferta(o, null); }).join('');
}
export var OCULTAS_ABERTO = false, VENCIDOS_ABERTO = false, OF_ACOES = {};
export function setVENCIDOS_ABERTO(v) { return (VENCIDOS_ABERTO = v); }  // abertas só até sair do app
export var IC_ACOES = '<svg class="det-ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M4 6h16M4 12h16M4 18h16"/><circle cx="9" cy="6" r="2" fill="var(--surface)"/><circle cx="15" cy="12" r="2" fill="var(--surface)"/><circle cx="11" cy="18" r="2" fill="var(--surface)"/></svg>';  // o das Ações, no item do Agora e na oferta
// As Ações da oferta e da loja: um botão que mostra o resto embaixo (no item do Agora, a linha que dobra)
export function botaoAcoes(cls, id, aberta){
  return '<button type="button" class="ghost big ic-btn ' + cls + ' abre-acoes" data-acoes="' + esc(id) + '" aria-expanded="' + !!aberta + '">' + IC_ACOES + 'Ações</button>';
}
function linhaOferta(o, oc){
  var tipo = o.tipo || 'promo', id = idOf(o);
  var rec = o.receita === 'tarja' ? '<span class="tarja">Tarja vermelha · com receita</span>' : o.receita === 'mip' ? '<span class="tarja mip">Sem receita</span>' : '';
  var cond = o.condicao ? '<span>' + esc(o.condicao) + '</span>' : '';
  if (typeof o.frete === 'number') cond += '<span>' + (o.frete ? 'Frete ' + brl.format(o.frete) : 'Frete grátis') + '</span>';
  else if (o.frete_carrinho) cond += '<span>Frete no carrinho</span>';
  if (regional(o.rede)) cond += '<span>Mercado da região</span>';
  if (o.prazo_dias != null) cond += '<span>' + (o.prazo_dias === 0 ? 'Chega hoje' : 'Chega em ' + o.prazo_dias + (o.prazo_dias > 1 ? ' dias' : ' dia')) + '</span>';
  if (o.valido_ate) cond += '<span>Até ' + dataBR(o.valido_ate) + '</span>';
  if (o.vendedor) cond += '<span>' + (o.oficial ? 'Loja oficial' : 'Vendido por ' + esc(o.vendedor)) + '</span>';
  if (o.importado) cond += '<span class="chip warn">Importado</span>';
  if (o.site_novo) cond = chipNovo(o.site_novo) + cond;
  var selo = tipo === 'clube' ? (estado.clubes.indexOf(o.rede) >= 0 ? '<span class="chip selo">Seu clube</span>' : '<span class="chip">Preço de clube</span>') : tipo === 'atacado' ? '<span class="chip selo">Atacado</span>' : '';
  var un = o.unidade ? '<span class="un">/' + esc(o.unidade) + '</span>' : '';
  var why = oc ? '<p class="why off-why">' + esc(oc.txt) + '</p>' : (porQue(o) ? '<p class="why">' + esc(porQue(o)) + '</p>' : '');
  var acao, resto = '';
  if (oc){
    // Os botões da oferta no padrão do app (dois por linha na largura do cartão)
    acao = oc.tipo === 'perfil'
      ? '<button type="button" class="ghost big ic-btn d-btn" data-act="perfil">Ajustar no perfil</button>'
      : '<button type="button" class="ghost big ic-btn d-btn" data-act="mostrar" data-id="' + esc(id) + '"' + (oc.tag ? ' data-tag="' + oc.tag + '"' : '') + (oc.termo ? ' data-termo="' + esc(oc.termo) + '"' : '') + '>Mostrar de novo</button>';
  } else {
    acao = abreLink(linkOferta(o), 'ghost big ic-btn d-btn d-abrir', '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M14 4h6v6M20 4l-9 9M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5"/></svg>Abrir na loja')
      + botaoAcoes('d-btn', id, OF_ACOES[id]);
    // O que não é ir à loja fica nas Ações, com o nome e o ícone das Ações do item do Agora; abrem embaixo
    if (OF_ACOES[id]) resto = '<button type="button" class="ghost big ic-btn d-btn" data-act="comparar" data-id="' + esc(id) + '"' + (COMPARANDO[id] ? ' disabled' : '') + '><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/></svg>' + (COMPARANDO[id] ? (COMPARANDO[id] === 'fila' ? 'Na fila' : 'Comparando…') : 'Comparar preço') + '</button>'
      + (iaOn() ? '<button type="button" class="ghost big ic-btn d-btn so-ia" data-act="avaliar" data-id="' + esc(id) + '"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/></svg>Vale a pena?</button>' : '')
      + (PB_ON ? '<button type="button" class="ghost big ic-btn d-btn" data-act="precobom" data-id="' + esc(id) + '"' + (PB_PEDE[id] ? ' disabled' : '') + '><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M20.5 12.5l-8 8a1.5 1.5 0 0 1-2.1 0l-6.9-6.9V4h9.6l7.4 7.4a.8.8 0 0 1 0 1.1z"/><circle cx="8" cy="8" r="1.5"/></svg>Esse preço está bom?</button>' : '')
      + '<button type="button" class="ghost big ic-btn d-btn" data-act="menu" data-id="' + esc(id) + '" aria-expanded="' + (menuAberto === id) + '"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 3l18 18"/><path d="M10.6 5.1A10 10 0 0 1 12 5c5 0 9 4.5 10 7a13 13 0 0 1-3.3 4.4M6.5 6.6A13 13 0 0 0 2 12c1 2.5 5 7 10 7a9.7 9.7 0 0 0 4.5-1.1"/><path d="M9.9 9.9a3 3 0 0 0 4.2 4.2"/></svg>Não mostrar</button>';
  }
  var menu = '';
  if (!oc && menuAberto === id && termoAberto === id){
    // Nunca mostrar uma palavra: dá para trocar a palavra antes de esconder
    menu = '<form class="hide-menu termo-form" data-id="' + esc(id) + '"><label for="termoIn">Nunca mostrar ofertas com</label>'
      + '<input class="field" id="termoIn" value="' + esc(palavraDe(o.produto)) + '" maxlength="40" autocomplete="off" enterkeyhint="done">'
      + '<button type="submit" class="btn">Esconder</button><button type="button" class="ghost big" data-act="fechar">Cancelar</button></form>';
  } else if (!oc && menuAberto === id){
    var tp = tagPrincipal(o), pal = palavraDe(o.produto);
    menu = '<div class="hide-menu"><span>Esconder</span>'
      + '<button type="button" class="ghost big" data-act="esconder" data-id="' + esc(id) + '">Só esta oferta</button>'
      + (pal ? '<button type="button" class="ghost big" data-act="termo" data-id="' + esc(id) + '">Nunca “' + esc(pal) + '”</button>' : '')
      + (tp ? '<button type="button" class="ghost big" data-act="nunca" data-tag="' + tp + '">Nada de ' + esc(ROTULO_TAG[tp]) + '</button>' : '')
      + '<button type="button" class="ghost big" data-act="fechar">Cancelar</button></div>';
  }
  return '<li class="deal' + (oc ? ' muted' : '') + '" data-oferta="' + esc(id) + '">'
    + '<div class="d-txt"><p class="d-prod">' + esc(o.produto) + '</p>' + why
    + '<p class="d-meta"><span>' + esc(G[o.rede].nome) + '</span>' + selo + cond + rec + (oc ? fonteLink(o.fonte) : '') + '</p>' + (oc ? '' : linhaGratis(o.produto, true)) + '</div>'
    + '<div class="price num' + (o.preco_normal ? '' : ' so-preco') + '"><span class="de">' + (o.preco_normal ? ROT_PRECO[tipo] + ' <s>' + brl.format(o.preco_normal) + '</s>' : o.encarte || tipo === 'encarte' ? 'Encarte' : 'Preço atual') + '</span><span class="por">' + brl.format(o.preco_oferta) + un + '</span>' + (o.tamanho && Number(o.tamanho.quantidade) > 0 && !o.unidade ? '<span class="de">' + porUn(o.preco_oferta, Number(o.tamanho.quantidade), o.tamanho) + '</span>' : o.unidades > 1 ? '<span class="de">' + brl.format(o.preco_oferta / o.unidades) + ' cada</span>' : '') + '</div>'
    + (o.preco_normal ? '<span class="off num">−' + pct(o) + '%</span>' : '')
    + '<div class="d-acts" data-sc-grade>' + acao + '</div>' + (resto ? '<div class="d-acts d-resto" data-sc-grade>' + resto + '</div>' : '') + menu + (oc ? '' : blocoComparar(o, id) + blocoPrecoBom(id)) + '</li>';
}
// Comparar preço: o mesmo produto nas outras lojas (o servidor procura como no Buscar item, sem pôr na lista). O preço de cada loja vale no tamanho
// da oferta ("equivale"); outro tamanho aparece com o tamanho dela. O Comparar de cada oferta tem o seu estado (id -> 'fila' ou 'buscando'), do
// /api/busca; antes, um comparando só
export var COMP = {}, COMPARANDO = {};
export function setCOMPARANDO(v) { return (COMPARANDO = v); }
export function setCOMP(v) { return (COMP = v); }
function precoDaOferta(o){ return Number(o.preco_oferta) + (typeof o.frete === 'number' ? o.frete : 0); }
function blocoComparar(o, id){
  var c = COMP[id];
  if (!c || COMPARANDO[id]) return '';
  var ps = arr(c.precos), alvo = precoDaOferta(o);
  if (!ps.length) return '';  // Sem o «Não achei em outras lojas»
  // O preço de um site novo aparece depois dos outros, com a etiqueta, e não é o menor de nenhum
  var certos = ps.filter(function(p){ return !p.site_novo; }), novos = ps.filter(function(p){ return p.site_novo; });
  var baratos = certos.filter(function(p){ return p.equivale < alvo - 0.005; });
  var dia = c.em ? fmtDiaSP.format(new Date(c.em)) : '';
  var quando = dia && dia !== hojeSP() ? ' · ' + dataBR(dia) : '';
  var tit = baratos.length ? (baratos.length > 1 ? 'Mais barato em ' + baratos.length + ' lojas' : 'Mais barato em outra loja')
    : !certos.length ? 'Preço só em site novo' : o.site_novo ? 'Preço em ' + (certos.length > 1 ? 'outras ' + certos.length + ' lojas' : 'outra loja') : 'Menor preço entre ' + (certos.length + 1) + ' lojas';
  var chip = function(p){
    var dentro = '<span class="ic-n">' + esc(p.loja) + '</span><b>' + brl.format(p.preco) + '</b>'
      + (p.quantidade ? '<small>' + esc(medidaTxt(p.quantidade, {unidade:p.unidade})) + '</small>' : '') + (p.carrinho ? '<small>+ frete</small>' : '') + (p.site_novo ? chipNovo(p.site_novo) : '');
    return '<li' + (baratos.indexOf(p) >= 0 ? ' class="barato"' : '') + (p.obs ? ' title="' + esc(p.obs) + '"' : '') + '>'
      + (p.online ? '<button type="button" class="i-chip" data-act="reclame" data-id="' + esc(id) + '" data-loja="' + esc(p.loja) + '" title="Conferir a loja">' + ICO_ESCUDO + dentro + '</button>'
        : p.fonte ? abreLink({url:p.fonte}, 'i-chip', dentro) : '<span class="i-chip">' + dentro + '</span>') + '</li>';
  };
  // Na mais barata, o que economiza e os km a mais de carro (ida e volta), pelo Routes
  var longe = '', b0 = baratos[0], a = ROTAS[o.rede], idB = b0 ? Object.keys(G).filter(function(k){ return G[k].nome === b0.loja; })[0] : null;
  if (a && idB && ROTAS[idB] && ROTAS[idB].km > a.km + 0.05){
    longe = '<p class="hint cmp-km">' + esc(b0.loja) + ': economiza ' + brl.format(alvo - b0.equivale) + ', mas são ' + km(Math.round((ROTAS[idB].km - a.km) * 20) / 10) + ' a mais (ida e volta).</p>';
  }
  // Recolhido, como o Comparar tamanhos da Minha lista (aberto logo depois de comparar)
  return '<details class="i-det cmp' + (baratos.length ? ' caro' : certos.length && !o.site_novo ? ' ok' : '') + '" data-cmpdet="' + esc(id) + '"' + (CMP_ABERTO[id] ? ' open' : '') + '><summary class="cmp-t">' + tit + quando + '</summary>'
    + '<ul class="i-others num">' + certos.slice(0, 4).concat(novos).map(chip).join('') + '</ul>' + longe + '</details>';
}
var CMP_ABERTO = {};
function comparar(id){
  if (MODO !== 'addon'){ toast('No Home Assistant, este botão procura o mesmo produto nas outras lojas.'); return; }
  if (!estado.cep){ abrirMais('config', 'casa'); toast('Salve o CEP antes de buscar.'); return; }
  if (COMPARANDO[id]){ toast(COMPARANDO[id] === 'fila' ? 'Na fila: começa quando a busca de agora terminar.' : 'Procurando nas outras lojas…'); return; }
  COMPARANDO[id] = 'pede'; CMP_ABERTO[id] = true;  // pede: o servidor ainda não respondeu
  setMenuAberto(null); pintaDeals();  // O Buscar ofertas não gira com o Comparar de uma oferta (o botão dela diz)
  var solta = function(){ delete COMPARANDO[id]; pintaDeals(); };
  fetch('api/comparar', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({id:id})})
    .then(function(r){ return r.json().then(function(j){ return {ok:r.ok, j:j}; }); })
    .then(function(x){
      if (!x.ok){ solta(); mostraBusca({erro:x.j.erro || 'Não consegui começar a busca. Tente de novo.'}); toast(x.j.erro || 'Não consegui começar a busca. Tente de novo.'); return; }
      COMPARANDO[id] = x.j.fila ? 'fila' : 'buscando'; pintaDeals();
      toast(x.j.fila ? 'Na fila: começa quando a busca de agora terminar.' : 'Procurando nas outras lojas. Leva cerca de 1 minuto.'); acompanhaBusca(false);
    })
    .catch(function(){ solta(); mostraBusca({erro:semHA()}); });
}
// A loja da internet do Comparar preço abre a janela dela: o preço, a nota no Reclame Aqui (o servidor pergunta ao SerpApi e guarda por 30 dias) e o
// Abrir na loja. E, primeiro, desde quando o site existe, que não pede chave: sem a do SerpApi, só ele
export var RECLAME_ON = false, RA = null, RA_COR = {RA1000:'selo', 'Ótima':'selo', Boa:'selo', Ruim:'warn', 'Não recomendada':'warn', Suspensa:'warn'};
export function setRECLAME_ON(v) { return (RECLAME_ON = v); }
var ICO_ESCUDO = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z"/><path d="m9 12 2 2 4-4"/></svg>';
function reclameOn(){ return INTEG && INTEG.serpapi ? !!INTEG.serpapi.tem_chave : RECLAME_ON; }  // a chave que entrou ou saiu agora já vale
function abreReclame(id, loja){
  var c = COMP[id] || {}, p = arr(c.precos).filter(function(x){ return x.loja === loja; })[0], o = ofertasDaAba().filter(function(x){ return idOf(x) === id; })[0];
  if (!p) return;
  RA = {loja:loja, produto:(o && o.produto) || c.produto || '', p:p, nota:reclameOn(), site:null, dado:null};
  abreJanela(loja, 'h-lojas', htmlReclame(RA), function(e){ if (e.target.closest('[data-ra="de-novo"]')) pedeReclame(); });
  JN.aoFechar = function(){ RA = null; };
  pedeReclame();
}
function pintaReclame(){  // a resposta que chega não tira o foco do Abrir na loja
  var f = document.activeElement, abrir = f && f.matches && f.matches('#jnCorpo a.btn');
  corpoJanela(htmlReclame(RA));
  if (abrir) document.querySelector('#jnCorpo a.btn').focus({preventScroll:true});
}
function pedeReclame(){  // o que ainda falta (no Tentar de novo, só o que não veio)
  var a = RA, pede = function(k, rota, falha){
    if (a[k] && !a[k].msg) return;
    a[k] = null;
    var fim = function(j){ a[k] = j; if (RA === a) pintaReclame(); };
    fetch(rota, {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({loja:a.loja, link:a.p.fonte || ''})})
      .then(function(r){ return r.json(); })
      .then(function(j){
        fim(j.ok ? j : {msg:j.msg || j.erro || falha});
        if (j.novo && !a.p.site_novo){ a.p.site_novo = j.desde; recarrega(false, true); }  // soube agora: a etiqueta em todo lugar
      })
      .catch(function(){ fim({msg:semHA()}); });
  };
  pede('site', 'api/site-da-loja', 'Não consegui saber agora desde quando o site existe. Tente de novo.');
  if (a.nota) pede('dado', 'api/reclame-aqui', 'Não consegui ler o Reclame Aqui. Tente de novo.');
  pintaReclame();
}
function raAnda(t){ return '<p class="hint marca-anda" role="status"><svg class="marca-gira" viewBox="0 0 24 24" aria-hidden="true"><path d="M21 12a9 9 0 1 1-3-6.7"/><path d="M21 4v5h-5"/></svg><span>' + t + '</span></p>'; }
function siteDaLoja(s){
  if (!s) return raAnda('Vendo desde quando o site existe…');
  if (s.msg) return '<p class="hint err" role="alert">' + esc(s.msg) + '</p>';
  if (!s.desde) return '<p class="hint" role="status">Não consegui saber desde quando o site dessa loja existe.</p>';
  return '<div class="jn-campo" role="status"><span class="jn-tit">' + icAg('globe') + 'Site da loja</span>'
    + '<p class="av-prod num"><b>Existe desde ' + dataAno(s.desde) + (s.novo ? ' ' + chipNovo(s.desde) : '') + '</b><small>' + esc(s.site) + '</small></p>'
    + (s.novo ? '<p class="hint err">Tem menos de 6 meses. Confira bem a loja antes de comprar.</p>' : '') + '</div>';
}
function htmlReclame(a){
  var j = a.dado, e = j && j.empresa, p = a.p, h = '<div class="marca-corpo"><p class="av-prod"><b>' + esc(a.produto) + '</b><small>' + brl.format(p.preco)
    + (p.quantidade ? ' · ' + esc(medidaTxt(p.quantidade, {unidade:p.unidade})) : '') + (p.carrinho ? ' + frete' : '') + '</small></p>' + siteDaLoja(a.site);
  if (!a.nota) j = null;
  else if (!j) h += raAnda('Procurando a loja no Reclame Aqui…');
  else if (j.msg) h += '<p class="hint err" role="alert">' + esc(j.msg) + '</p>';
  else if (!e) h += '<p class="hint" role="status">Não achei essa loja no Reclame Aqui.</p>';
  else {
    var n = e.reclamacoes, dia = j.em ? fmtDiaSP.format(new Date(j.em)) : '';
    h += '<div class="jn-campo" role="status"><span class="jn-tit">' + ICO_ESCUDO + 'Reclame Aqui</span><p class="av-media num">'
      + (e.nota != null ? ICO_ESTRELA + '<b>' + notaBR(e.nota) + '</b><span>de 10</span>' : '') + '<span class="chip ' + (RA_COR[e.reputacao] || '') + '">' + esc(e.reputacao) + '</span></p>'
      + '<p class="av-prod num"><small>' + [n == null ? '' : n ? qtdBR(n) + (n === 1 ? ' reclamação' : ' reclamações') : 'Nenhuma reclamação', e.resolve != null && n !== 0 ? 'resolve ' + notaBR(e.resolve) + '%' : '',
        dia && dia !== hojeSP() ? 'visto em ' + dataBR(dia) : ''].filter(Boolean).join(' · ') + '</small>'
      + '<small>' + esc(e.nome) + (e.site ? ' · ' + esc(e.site) : '') + '</small></p></div>';
  }
  var pe = (e ? abreLink({url:e.link}, 'ghost big ic-btn', ICO_ESCUDO + 'Ver reclamações') : (j && j.msg) || (a.site && a.site.msg) ? '<button type="button" class="ghost big" data-ra="de-novo">Tentar de novo</button>' : '')
    + (p.fonte ? abreLink({url:p.fonte}, 'btn ic-btn', ICO_ABRIR + 'Abrir na loja') : '');
  return h + (pe ? '<div class="row-form jn-acoes">' + pe + '</div>' : '') + '</div>';
}
function acaoOferta(e){
  var ac = e.target.closest('[data-acoes]');
  if (ac){
    var qual = ac.dataset.acoes;
    OF_ACOES[qual] = !OF_ACOES[qual];
    if (menuAberto === qual) setMenuAberto(setTermoAberto(null));  // o Não mostrar fecha junto
    pintaDeals(); return;
  }
  var b = e.target.closest('button[data-act]'); if (!b) return;
  var act = b.dataset.act;
  if (act === 'comparar'){ comparar(b.dataset.id); return; }
  if (act === 'reclame'){ abreReclame(b.dataset.id, b.dataset.loja); return; }
  if (act === 'menu'){ setMenuAberto(menuAberto === b.dataset.id ? null : b.dataset.id); setTermoAberto(null); pintaDeals(); return; }
  if (act === 'fechar'){ setMenuAberto(setTermoAberto(null)); pintaDeals(); return; }
  if (act === 'termo'){ setTermoAberto(b.dataset.id); pintaDeals(); var ti = $('termoIn'); if (ti){ ti.focus(); ti.select(); } return; }
  if (act === 'perfil'){ abrirMais('config', 'casa'); return; }
  if (act === 'precobom'){ precoBom(b.dataset.id); return; }
  if (act === 'avaliar'){ var oa = ofertasDaAba().filter(function(o){ return idOf(o) === b.dataset.id; })[0]; if (oa) avaliaOferta(oa); return; }
  if (act === 'esconder'){ estado.ocultas.push(b.dataset.id); setMenuAberto(null); salvar('Oferta escondida'); }
  if (act === 'nunca'){ if (estado.perfil.nunca.indexOf(b.dataset.tag) < 0) estado.perfil.nunca.push(b.dataset.tag); setMenuAberto(null); salvar('Você não vai mais ver ' + ROTULO_TAG[b.dataset.tag]); }
  if (act === 'mostrar'){ if (b.dataset.termo) tiraNunca(b.dataset.termo); else if (b.dataset.tag) tira(estado.perfil.nunca, b.dataset.tag); else tira(estado.ocultas, b.dataset.id); salvar('Volta a aparecer'); }
  pintaOfertasTela(); pintaPerfil();
}
$('deals').addEventListener('click', acaoOferta);
$('deals').addEventListener('click', function(e){ if (e.target.closest('[data-todas-ofertas]')) soLista(false); });
aoAbrir($('deals'), function(d, abriu){ if (d.dataset.cmpdet) CMP_ABERTO[d.dataset.cmpdet] = abriu; });
$('deals').addEventListener('submit', function(e){
  var f = e.target.closest('.termo-form'); if (!f) return;
  e.preventDefault();
  var t = $('termoIn').value.trim();
  if (!nuncaProduto(t)){ toast('Escreva uma palavra do produto.'); return; }
  setMenuAberto(setTermoAberto(null));
  salvar('Você não vai mais ver ofertas com “' + t + '”');
  pintaOfertasTela(); pintaPerfil();
});
$('dealsInat').addEventListener('click', acaoOferta);
aoAbrir($('dealsInat'), function(d, abriu){ if (d.dataset.inat === 'ofertas') OCULTAS_ABERTO = abriu; });
