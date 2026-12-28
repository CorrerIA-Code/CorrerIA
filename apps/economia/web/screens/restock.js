/* A reposição. */
import { toast } from "../api/server.js";
import { PRAZOS, REP_UN, ligaPrazo, pintaPrazo } from "../components/custom-field.js";
import { aplicaDobras } from "../components/folds.js";
import { IC_PICK } from "../components/icons.js";
import { pintaConta, pintaLado } from "../components/nav.js";
import { entraSel, mudaLista, pintaSel, tiraDaLista } from "../components/selection.js";
import { bIc } from "../components/title-icons.js";
import { JN, abreFotoLb, abreJanela, corpoJanela, depoisDaJanela, fechaJanela } from "../components/window.js";
import { $, arr, brl, esc } from "../core/boot.js";
import { acompanha, salvar } from "../core/save.js";
import { D, G, MODO, NENHUMA, SETORES, estado, gravarLocal, lerLocal, ui } from "../core/state.js";
import { dataBR, diasAte, hojeSP, norm, utc } from "../helpers/format.js";
import { setorDe } from "../helpers/price-math.js";
import { irNoHA } from "../shared/go-to-panel.js";
import { dobraTxt, temTudo } from "./ai-memory.js";
import { chipGratis, gratisDe, linhaGratis } from "./benefits.js";
import { itemDaLista } from "./chat.js";
import { CMP } from "./compare.js";
import { entraNaLista, pintaHist, vaiProHistorico } from "./history.js";
import { CHECK, INV_ANTES, SELL, altoFechado, icAg, pintaLista, setSELL_DESFAZ, toastDesfazer } from "./list.js";
import { IC_L, comprado, emLista, listaAtual, listaObj, listasOn, nomeLista, podePor, porBloqueado } from "./lists.js";
import { pintaOfertasTela } from "./offers.js";
import { abreRep, repApaga } from "./restock-form.js";
import { ROT, listaDaCompra, pintaRoteiro } from "./route.js";
import { pedeAlergia, pedeCasa, pedeFotos, pedeGenericos, pedeLimite, pintaAlergiaOp, pintaCasaOp, pintaFotosOp, pintaGenericoOp, pintaLimiteOp } from "./settings-extras.js";

// ===== Reposição ===== O que se compra de tempos em tempos (Mais › Reposição): cada item com o seu "A cada" (dias, semanas ou meses). O tempo conta
// de `desde`; na hora, o item aparece no cartão Hora de repor, no alto da Minha lista, com Pôr na lista e Já tenho (os dois recomeçam a contagem de
// hoje). Com a chave ligada em Opções, o item pode ser escolhido entre os remédios do CronologIA e os consumíveis do InventarIA
// (api/reposicao/fontes): fica guardado só o nome e de qual app veio.
var REP_APP = {cronologia:'CronologIA', inventario:'InventarIA'}, REP_GRUPO = {cronologia:'Remédios do CronologIA', inventario:'Consumíveis do InventarIA'};
var REP_EX = {cronologia:[{nome:'Vitamina D', detalhe:'1 cápsula'}, {nome:'Antialérgico', detalhe:'1 comprimido'}], inventario:[{nome:'Pilhas AA', detalhe:'Pilhas e eletrônicos', dias:180, dura_ate:'2020-01-01'}, {nome:'Pasta térmica', detalhe:'Manutenção e reparos'}]};
export var REP_F = null, REP_F_PEDINDO = false, REP_F_T = 0, REP_EDIT = null, REP_ORIGEM = '';
export function setREP_ORIGEM(v) { return (REP_ORIGEM = v); }
export function setREP_EDIT(v) { return (REP_EDIT = v); }
function repCadaTxt(r){ return 'A cada ' + r.cada + ' ' + REP_UN[r.unidade][r.cada > 1 ? 1 : 0]; }
// O consumível do InventarIA que é o item deste nome: o de nome igual; o que já teve esse nome ou foi juntado com quem tinha (tambem); ou o
// parecido. A mesma escolha do consumivel_de do servidor
var CONS_DE = {de:null, m:{}};
export function consDe(nome){
  var cs = repFontes().inventario.itens, k = norm(nome), n;
  if (CONS_DE.de !== cs) CONS_DE = {de:cs, m:{}};
  if (k in CONS_DE.m) return CONS_DE.m[k];
  var c = cs.filter(function(c){ return c && norm(c.nome) === k; })[0]
    || cs.filter(function(c){ return c && arr(c.tambem).some(function(t){ return norm(t) === k; }); })[0];
  if (!c && (n = repParecido(nome, cs.map(function(c){ return c.nome; })))) c = cs.filter(function(c){ return c.nome === n; })[0];
  return CONS_DE.m[k] = c || null;
}
// De onde o item conta: o desde dele ou, no que veio do InventarIA, a compra anotada lá depois (o Dura até menos a duração), como o repor_desde do
// servidor. Antes, o que a casa já tinha comprado por lá seguia como Hora de repor
function repDesde(r){
  var c = r.origem === 'inventario' ? consDe(r.nome) : null;
  if (!c || !(c.dias > 0) || !/^\d{4}-\d{2}-\d{2}$/.test(String(c.dura_ate || ''))) return r.desde;
  var conta = new Date(utc(c.dura_ate) - c.dias * 86400000).toISOString().slice(0, 10);
  return conta > r.desde && conta <= hojeSP() ? conta : r.desde;
}
export function repProxima(r, de){  // de: contando deste dia, no lugar do desde do item
  var a = (de || repDesde(r)).split('-').map(Number), d;
  if (r.unidade === 'mes'){  // o mesmo dia do mês (ou o último dele: 31 de janeiro + 1 mês = 28 de fevereiro)
    d = new Date(Date.UTC(a[0], a[1] - 1 + r.cada, 1));
    d.setUTCDate(Math.min(a[2], new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth() + 1, 0)).getUTCDate()));
  } else d = new Date(Date.UTC(a[0], a[1] - 1, a[2] + r.cada * (r.unidade === 'semana' ? 7 : 1)));
  return d.toISOString().slice(0, 10);
}
// No Para repor do Agora, o vencido (de qualquer data), o do dia e o que vence em até 7 dias, como o Acabando no InventarIA; nunca antes de um dia
// da contagem (o de 1 semana entra 6 dias antes, o de 1 dia só no dia), para o Já tenho e o Pôr na lista, que recomeçam de hoje, tirarem o item do
// cartão. A mesma conta do repor_no_agora do servidor (o agora e o por_acabando do CorrerIA)
function repNoAgora(r){
  var prox = repProxima(r);
  return diasAte(prox) <= Math.min(7, diasAte(prox) - diasAte(repDesde(r)) - 1);
}
export function repNoAgoraLista(){
  return estado.reposicao.filter(repNoAgora).toSorted(function(a, b){ return repProxima(a).localeCompare(repProxima(b)) || a.nome.localeCompare(b.nome, 'pt-BR'); });
}
function repAgoraTxt(r){
  var prox = repProxima(r), n = diasAte(prox);
  return n < 0 ? 'Venceu em ' + dataBR(prox) : n === 0 ? 'Hora de repor' : n === 1 ? 'Repor amanhã' : 'Repor em ' + dataBR(prox);
}
/* A mesma frase, sem o negrito: para os avisos. */
export function repQuandoTxt(r){ return repQuando(r).split(/<[^>]+>/).join(''); }
export function repQuando(r){
  var n = diasAte(repProxima(r));
  return n <= 0 ? '<b>Hora de repor</b>' : n === 1 ? 'amanhã' : n <= 60 ? 'em ' + n + ' dias' : 'em ' + dataBR(repProxima(r));
}
export function repFontes(){  // os itens de cada app com a chave ligada (no exemplo, uma casa inventada)
  var f = MODO === 'addon' ? REP_F || {} : {cronologia:{tem:true, itens:REP_EX.cronologia, aviso:''}, inventario:{tem:true, itens:REP_EX.inventario, aviso:''}};
  var out = {};
  ['cronologia', 'inventario'].forEach(function(app){
    var x = f[app] || {};
    out[app] = {tem:!!x.tem, aviso:String(x.aviso || ''), itens:estado.repor[app] ? arr(x.itens) : [], lido:MODO !== 'addon' || !!REP_F};
  });
  return out;
}
export function carregaRepFontes(){
  if (MODO !== 'addon'){ pintaReposicao(); pintaRepOpcoes(); return; }
  REP_F_PEDINDO = true;
  fetch('api/reposicao/fontes', {cache:'no-store', priority:'low'}).then(function(r){ return r.json(); })
    .then(function(j){ REP_F_PEDINDO = false; REP_F_T = Date.now(); REP_F = j && typeof j === 'object' ? j : {}; pintaLista(); pintaRepOpcoes(); })
    .catch(function(){ REP_F_PEDINDO = false; REP_F = REP_F || {}; pintaReposicao(); pintaRepOpcoes(); })
    .then(mandaInv);  // O que esperava a conexão, só depois desta leitura: a resposta dela, de antes da compra, ficava por cima
}
// ao voltar para o app e a cada 10 minutos: o dia de hoje e, 1.153.6, o que mudou nos outros apps. O consumível comprado no InventarIA ficava no
// Acabando até a página abrir de novo
export function repVoltou(){
  if (document.hidden) return;
  if (estado && estado.repor.limite) pedeLimite();
  if (estado){ pedeCasa(); pedeAlergia(); pedeGenericos(); pedeFotos(); }
  pintaReposicao();
  if (MODO !== 'addon' || !REP_F || REP_F_PEDINDO || !(estado.repor.inventario || estado.repor.cronologia) || Date.now() - REP_F_T < 60000 || invNaFila().length) return;
  REP_F_PEDINDO = true;
  fetch('api/reposicao/fontes', {cache:'no-store', priority:'low'}).then(function(r){ return r.json(); }).then(function(j){
    REP_F_PEDINDO = false; REP_F_T = Date.now();
    if (!j || typeof j !== 'object' || JSON.stringify(j) === JSON.stringify(REP_F)) return;
    REP_F = j; pintaReposicao(); pintaRepOpcoes();
  }).catch(function(){ REP_F_PEDINDO = false; });
}
export function pintaRepOpcoes(){
  if (!$('opRepCron')) return;
  $('opReceitas').checked = estado.repor.memoria;
  pintaLimiteOp(); pintaCasaOp(); pintaAlergiaOp(); pintaGenericoOp(); pintaFotosOp();
  var f = repFontes();
  [['cronologia', 'opRepCron', 'remédio', 'remédios', 'O CronologIA não está neste Home Assistant.', 'Os remédios do CronologIA entram na escolha da Reposição.'],
   ['inventario', 'opRepInv', 'consumível', 'consumíveis', 'O InventarIA não está compartilhando: ligue em InventarIA › Opções.', 'Os consumíveis do InventarIA entram na escolha da Reposição.']].forEach(function(x){
    var on = estado.repor[x[0]], a = f[x[0]], n = a.itens.length;
    $(x[1]).checked = on;
    $(x[1] + 'St').textContent = !a.lido ? '' : !a.tem ? x[4] : !on ? x[5] : a.aviso ? a.aviso : n ? n + ' ' + x[n > 1 ? 3 : 2] + '.' : 'Nenhum ' + x[2] + ' cadastrado.';
    $(x[1] + 'St').className = 'ia-st' + (a.lido && a.tem && on ? (a.aviso ? ' erro' : ' ok') : '');  // o ponto: ligado e lendo, ou o que falta no outro app
  });
}
// quantos dias o item ainda dura: o Dura até do InventarIA, a Reposição ou o ritmo das compras; null: não dá para saber
function duraDias(it, r){
  var c = consDe(it.produto), k = norm(it.produto), rep = estado.reposicao.filter(function(x){ return norm(x.nome) === k; })[0];
  return c && /^\d{4}-\d{2}-\d{2}$/.test(String(c.dura_ate || '')) ? diasAte(c.dura_ate) : rep ? diasAte(repProxima(rep)) : r && r.dias != null ? r.dias : null;
}
export function abreDepois(){
  var l = ROT && ROT.limite; if (!l) return;
  var lista = listaDaCompra(), fora = [], cent = function(v){ return Math.round(v * 100) / 100; };
  var peso = function(x){ return x.d == null ? 0 : x.d > 0 ? 1 : -1; };
  var its = l.itens.map(function(z){ return {it:z.x.it, v:cent(z.y.v * z.x.n), q:z.x.n, d:duraDias(z.x.it, z.x.r)}; })
    .sort(function(a, b){ return peso(b) - peso(a) || (peso(a) ? b.d - a.d : 0) || b.v - a.v; });
  var pe = function(){
    var fica = cent(l.soma - fora.reduce(function(s, i){ return s + its[i].v; }, 0)), falta = cent(fica - l.sobra);
    $('cpTot').innerHTML = '<b>' + brl.format(fica) + '</b><span>' + (falta < 0.005 ? 'Cabe no limite' : l.sobra > 0 ? 'Passa ' + brl.format(falta) : 'O limite já ' + (l.sobra < 0 ? 'passou' : 'acabou')) + '</span>';
    $('depFim').disabled = !fora.length;
  };
  abreJanela('Deixar para depois', '', '<div class="cp-lista" id="cpLista" role="group" aria-label="Itens da lista">' + its.map(function(x, i){
    return '<button type="button" class="cp-l" role="checkbox" aria-checked="false" data-dep="' + i + '"><span class="sel-marca" aria-hidden="true">' + CHECK + '</span><span class="cp-t"><b>' + esc(x.it.produto) + '</b>'
      + (x.q > 1 ? '<small class="num">' + x.q + ' unidades</small>' : '') + (x.d == null ? '' : '<small class="r-dica">' + (x.d > 0 ? 'Dura mais ' + x.d + (x.d === 1 ? ' dia' : ' dias') : 'Já acabou') + '</small>')
      + '</span><span class="cp-v num">' + brl.format(x.v) + '</span></button>'; }).join('') + '</div>'
    + '<div class="row-form jn-acoes cp-pe"><p class="cp-tot num" id="cpTot" aria-live="polite"></p><button type="button" class="btn" id="depFim">' + bIc('check') + 'Tirar da lista</button></div>', function(e){
    var b = e.target.closest('[data-dep]');
    if (b){
      var i = Number(b.dataset.dep), j = fora.indexOf(i);
      if (j < 0) fora.push(i); else fora.splice(j, 1);
      b.setAttribute('aria-checked', String(j < 0)); pe(); return;
    }
    if (!e.target.closest('#depFim') || !fora.length) return;
    var saem = fora.map(function(n){ return its[n].it; });
    fechaJanela(); depoisDaJanela(function(){ mudaLista(function(){ tiraDaLista(saem, lista === NENHUMA ? '' : lista); return (saem.length === 1 ? '1 item saiu' : saem.length + ' itens saíram') + ' da lista'; }); pintaRoteiro(); });
  });
  document.querySelector('#janela .janela').classList.add('compra');
  $('jnIc').innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true">' + IC_PICK.relogio + '</svg>';
  pe();
}
[['opRepCron', 'cronologia'], ['opRepInv', 'inventario']].forEach(function(x){
  $(x[0]).addEventListener('change', function(){
    estado.repor[x[1]] = this.checked;
    var p = salvar(REP_GRUPO[x[1]] + (this.checked ? ': ligado' : ': desligado'));
    pintaRepOpcoes(); pintaReposicao();
    if (p && p.then) p.then(carregaRepFontes); else carregaRepFontes();  // o servidor só lê o outro app com a chave já gravada
  });
});
export function pintaReposicao(){
  if (!estado || !$('repLista')) return;
  var todos = estado.reposicao.toSorted(function(a, b){ return utc(repProxima(a)) - utc(repProxima(b)) || a.nome.localeCompare(b.nome, 'pt-BR'); });
  pintaRepLista(todos);
  // escolher de outro app: só com alguma chave ligada e algo para escolher
  var f = repFontes(), tem = {}, grupos = '';
  estado.reposicao.forEach(function(r){ if (!REP_EDIT || r.id !== REP_EDIT) tem[norm(r.nome)] = true; });
  ['cronologia', 'inventario'].forEach(function(app){
    var ops = f[app].itens.filter(function(i){ return i && i.nome && !tem[norm(i.nome)]; });
    if (ops.length) grupos += '<optgroup label="' + REP_GRUPO[app] + '">' + ops.map(function(i){
      // A foto do consumível na opção
      var ft = app === 'inventario' && i.foto && !REP_FOTO_FALHOU[i.foto] ? ' data-foto="api/reposicao/foto?id=' + encodeURIComponent(String(i.foto)) + '"' : '';
      return '<option value="' + app + '|' + esc(i.nome) + '"' + ft + '>' + esc(i.nome) + (i.detalhe ? ' · ' + esc(i.detalhe) : '') + '</option>'; }).join('') + '</optgroup>';
  });
  $('repFonte').hidden = !grupos || !!REP_EDIT;  // Só na nova
  $('repFonte').innerHTML = '<option value="">Escolher de outro app</option>' + grupos;
  // Minha lista: o cartão Hora de repor. «na lista» é na lista aberta (com as listas prontas, a selecionada), e o Pôr na lista do que já está nela
  // vira Tirar da lista
  var vez = repNoAgoraLista(), fotos = repFotos();
  $('repAgora').hidden = !vez.length;
  $('repAgoraN').textContent = vez.length + (vez.length > 1 ? ' itens' : ' item');
  // A linha diz quando (Venceu em, Hora de repor, Repor amanhã, Repor em) e, do InventarIA, tem a foto
  $('repAgoraLista').innerHTML = vez.map(function(r){
    return '<li class="rep-vez">' + repAgoraLinha('', repFotoDe(r, fotos), r.nome, repAgoraTxt(r)) + linhaGratis(r.nome)
      + '<div class="row-form">' + botaoPorSel('data-rep-por="' + r.id + '"', naListaSel(r.nome))
      + '<button type="button" class="ghost big" data-rep-tenho="' + r.id + '"><svg class="b-ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M20 6L9 17l-5-5"/></svg>Já tenho</button></div></li>';
  }).join('');
  $('repAgoraTodos').hidden = vez.filter(function(r){ return !naListaSel(r.nome); }).length < 2;
  pintaInvAgora(vez); pintaConta();
}
// ----- O Pôr na lista dos dois cartões do Agora vai para a lista aberta na tela -----
var IC_POR = '<svg class="b-ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 5v14M5 12h14"/></svg>', IC_TIRA = '<svg class="b-ic" viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12h14"/></svg>';
// De contorno também no Pôr na lista, como o Já tenho; o verde é do botão principal de um cartão, e aqui cada linha tem o seu
function botaoPorSel(attr, na){
  return '<button type="button" class="ghost big" ' + attr + ' aria-pressed="' + na + '">' + (na ? IC_TIRA + 'Tirar da lista' : IC_POR + 'Pôr na lista') + '</button>';
}
// está na lista aberta (com as listas prontas, na selecionada, e o comprado nesta rodada não conta)
function naListaSel(nome){
  var i = itemDaLista(nome); if (i < 0) return false;
  var it = estado.lista[i], a = listaAtual();
  return !listasOn() || (emLista(it, a) && !comprado(it, a));
}
// está em alguma lista para comprar (o nomes_para_comprar do servidor): o comprado nesta rodada em todas as dele, não
export function vaiComprar(nome){
  var it = estado.lista[itemDaLista(nome)], ls = it && listasOn() ? arr(it.listas) : [];
  return !!it && (!ls.length || ls.some(function(l){ return !comprado(it, l); }));
}
// põe na lista aberta: o que já está em outra lista entra também nesta, e o comprado nesta rodada volta a faltar
function poeNaSel(nome){
  var i = itemDaLista(nome), a = listaAtual();
  if (i < 0) return entraNaLista(nome) ? 'voltou' : 'entrou';
  var it = estado.lista[i], lo = listaObj(a);
  if (listasOn() && !emLista(it, a)) it.listas = arr(it.listas).concat([a]);
  if (lo) lo.comprados = arr(lo.comprados).filter(function(k){ return k !== norm(it.produto); });
  return 'entrou';
}
// tira da lista aberta: de uma lista pronta, se ele está em outras também; senão, vai para o histórico
function tiraDaSel(nome){
  var i = itemDaLista(nome), a = listaAtual(), it = estado.lista[i];
  if (listasOn() && a && arr(it.listas).length > 1) it.listas = it.listas.filter(function(id){ return id !== a; });
  else vaiProHistorico(estado.lista.splice(i, 1));
}
// o Pôr na lista ou o Tirar da lista de uma linha, com o Desfazer (que desfaz também o recomeço da Reposição)
function porOuTira(nome, aoPor){
  var na = naListaSel(nome);
  if (!na && !podePor()){ toast(porBloqueado()); return; }
  mudaLista(function(){
    if (na){ tiraDaSel(nome); return '"' + nome + '" saiu ' + (listasOn() ? 'de ' + nomeLista(listaAtual()) : 'da lista'); }
    var como = poeNaSel(nome); if (aoPor) aoPor();
    return '"' + nome + '" ' + (como === 'voltou' && !listasOn() ? 'voltou para a lista' : 'entrou ' + (listasOn() ? 'em ' + nomeLista(listaAtual()) : 'na lista'));
  });
}
// o Pôr todos na lista: só os que faltam na lista aberta
function porTodos(nomes, aoPor){
  var faltam = nomes.filter(function(n){ return !naListaSel(n); });
  if (!faltam.length) return;
  if (!podePor()){ toast(porBloqueado()); return; }
  mudaLista(function(){
    faltam.forEach(function(n){ poeNaSel(n); if (aoPor) aoPor(n); });
    return (faltam.length > 1 ? faltam.length + ' itens entraram ' : '1 item entrou ') + (listasOn() ? 'em ' + nomeLista(listaAtual()) : 'na lista');
  });
}
// os consumíveis do InventarIA que acabaram ou acabam em até 7 dias (o dura_ate), o mais perto primeiro; os que já estão no
// Hora de repor ficam só lá (o consumiveis_acabando do servidor faz a mesma conta, para o agora e o por_acabando do CorrerIA)
export function invAcabando(vez){
  if (!estado.repor.inventario) return [];
  var ate = new Date(utc(hojeSP()) + 7 * 86400000).toISOString().slice(0, 10), ja = {};
  arr(vez).forEach(function(r){  // Também com outro nome lá
    var c = r.origem === 'inventario' ? consDe(r.nome) : null;
    ja[norm(r.nome)] = true; if (c) ja[norm(c.nome)] = true;
  });
  var vistos = {};
  return repFontes().inventario.itens.filter(function(c){
    var k = c && c.nome ? norm(c.nome) : '';
    if (!k || ja[k] || vistos[k] || !/^\d{4}-\d{2}-\d{2}$/.test(String(c.dura_ate || '')) || c.dura_ate > ate) return false;
    vistos[k] = true; return true;
  }).toSorted(function(a, b){ return a.dura_ate.localeCompare(b.dura_ate) || a.nome.localeCompare(b.nome, 'pt-BR'); });
}
function invAcabaTxt(ate){
  var n = diasAte(ate);
  return n < 0 ? 'Acabou em ' + dataBR(ate) : n === 0 ? 'Acaba hoje' : n === 1 ? 'Acaba amanhã' : 'Acaba em ' + dataBR(ate);
}
function pintaInvAgora(vez){
  var cs = invAcabando(vez);
  $('invAgora').hidden = !cs.length;
  $('invAgoraN').textContent = cs.length + (cs.length > 1 ? ' itens' : ' item');
  // A foto do consumível, como na Reposição, e o toque na linha (fora do botão) abre a ficha dele no InventarIA, pelo painel do Home Assistant
  // (<painel>/i/<id>, o InventarIA 1.186.0); fora do Home Assistant (no exemplo), sem o toque
  var painel = MODO === 'addon' && REP_F && REP_F.inventario && /^\/app\/[a-z0-9_]{3,80}$/.test(String(REP_F.inventario.painel || '')) ? REP_F.inventario.painel : '';
  $('invAgoraLista').innerHTML = cs.map(function(c){
    var ab = painel && c.id ? painel + '/i/' + encodeURIComponent(c.id) : '';
    return '<li class="rep-vez">' + repAgoraLinha(ab, c.foto && !REP_FOTO_FALHOU[c.foto] ? String(c.foto) : '', c.nome, invAcabaTxt(c.dura_ate))
      + '<div class="row-form">' + botaoPorSel('data-inv-por="' + esc(c.nome) + '"', naListaSel(c.nome)) + '</div></li>';
  }).join('');
  $('invAgoraTodos').hidden = cs.filter(function(c){ return !naListaSel(c.nome); }).length < 2;
}
// a parte da linha com a foto, o nome e o quando; com `ab`, um link que abre a ficha no outro app (irNoHA)
function repAgoraLinha(ab, ft, nome, txt){
  var dentro = (ft ? '<img class="rep-foto" src="api/reposicao/foto?id=' + encodeURIComponent(ft) + '" alt="" width="56" height="56" loading="lazy" decoding="async" data-foto="' + esc(ft) + '">' : '')
    + '<span class="rep-txt"><b>' + esc(nome) + '</b><small>' + txt + '</small></span>';
  return ab ? '<a class="rep-ln" href="' + esc(ab) + '" target="_top" title="Abrir no InventarIA">' + dentro + '</a>' : '<div class="rep-ln">' + dentro + '</div>';
}
export function repDe(id){ return estado.reposicao.filter(function(r){ return r.id === id; })[0]; }
// Mais › Reposição com o Procurar e o Abrir tudo no alto, o Agrupar por (Categoria, Quando repor, De onde veio, Nenhum por último; ui.repAgrupar) e
// cada grupo num cartão que fecha; o toque na linha abre o Editar, e o Apagar fica dentro dele (o X da linha saiu)
export var REP_Q = '';
export function setREP_Q(v) { return (REP_Q = v); }
var REP_AGRUPAR = [['categoria', 'Categoria', 'tag'], ['quando', 'Quando repor', 'clock'], ['origem', 'De onde veio', 'layers'], ['nenhum', 'Nenhum', 'list']];
function repAgrupar(){ var v = ui.repAgrupar; return REP_AGRUPAR.some(function(o){ return o[0] === v; }) ? v : 'categoria'; }
function repGrupo(r, como){
  if (como === 'categoria'){ var st = setorDe(r.nome) || (r.origem === 'cronologia' ? 'farmacias' : ''); return st ? [st, SETORES[st]] : ['outros', 'Sem categoria']; }
  if (como === 'origem') return r.origem ? [r.origem, REP_APP[r.origem]] : ['voce', 'Você'];
  var d = diasAte(repProxima(r));
  return d <= 0 ? ['hora', 'Hora de repor'] : d <= 7 ? ['semana', 'Nesta semana'] : d <= 31 ? ['mes', 'Neste mês'] : ['depois', 'Mais tarde'];
}
// O ícone de cada grupo (eram todos o da tela)
var REP_IC = {mercados:IC_PICK.mercados, farmacias:IC_PICK.farmacias, petshops:IC_PICK.petshops, outros:'tag', hora:'clock', semana:IC_PICK.cal, mes:IC_PICK.cal, depois:IC_PICK.cal, voce:'<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/>', cronologia:IC_PICK.farmacias, inventario:'<path d="M21 8l-9-5-9 5v8l9 5 9-5z"/><path d="M3 8l9 5 9-5M12 13v8"/>'};
var REP_ORDEM = {mercados:1, farmacias:2, petshops:3, outros:9, hora:1, semana:2, mes:3, depois:4, voce:1, cronologia:2, inventario:3};
function pintaRepAgrupar(){
  var el = $('repAgrupar'), cur = repAgrupar(), shut = altoFechado('repAgruparFechado'), nome = REP_AGRUPAR.filter(function(o){ return o[0] === cur; })[0][1];
  el.className = 'agrupar' + (shut ? ' fechado' : '');
  el.innerHTML = '<button type="button" class="agrupar-l" id="repAgruparL" tabindex="-1" data-rep-agrupar-dobra aria-expanded="' + !shut + '">' + icAg('layers') + '<span>Agrupar por</span>' + (shut ? '<span class="agrupar-val">· ' + esc(nome) + '</span>' : '') + '</button>'
    + (shut ? '' : '<div class="seg agrupar-seg" role="group" aria-labelledby="repAgruparL" data-n="' + REP_AGRUPAR.length + '" style="--n:' + REP_AGRUPAR.length + '">' + REP_AGRUPAR.map(function(o){
      return '<button type="button" data-rep-agrupar="' + o[0] + '" aria-pressed="' + (o[0] === cur) + '">' + icAg(o[2]) + '<span>' + esc(o[1]) + '</span></button>';
    }).join('') + '</div>');
}
// Na linha, fora do toque que abre o Editar, um dia a menos e um a mais no A cada (o item passa a contar em dias; nunca menos de 1 nem mais de 365);
// a linha muda na hora e o app grava uma vez, 900 ms depois do último toque, com o Desfazer. Com menos de 380 px, os dois viram o ⋯, que abre a
// janela com o − e o + grandes
var IC_DIA = {menos:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12h14"/></svg>', mais:'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 5v14M5 12h14"/></svg>',
  tres:'<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="5" cy="12" r="1.6"/><circle cx="12" cy="12" r="1.6"/><circle cx="19" cy="12" r="1.6"/></svg>'};
function repDiasCal(r){ return Math.round((utc(repProxima(r)) - utc(repDesde(r))) / 86400000); }  // o A cada em dias (os meses pelo calendário, como o repor_dias do servidor)
function repBotoes(r, grande){
  var d = repDiasCal(r), nm = esc(r.nome);
  var b = function(n, ic, txt, off){
    return '<button type="button" class="' + (grande ? 'ghost big rep-dg' : 'rep-d') + '" data-rep-dias="' + n + '" data-id="' + esc(r.id) + '" aria-label="' + txt + (grande ? '' : ': ' + nm) + '" title="' + txt + '"' + (off ? ' disabled' : '') + '>' + ic + (grande ? txt : '') + '</button>';
  };
  if (grande) return '<div class="rep-dias-grandes">' + b(-1, IC_DIA.menos, 'Um dia a menos', d <= 1) + b(1, IC_DIA.mais, 'Um dia a mais', d >= 365) + '</div>';
  return '<div class="rep-dias" role="group" aria-label="Dias de ' + nm + '">' + b(-1, IC_DIA.menos, 'Um dia a menos', d <= 1) + b(1, IC_DIA.mais, 'Um dia a mais', d >= 365)
    + '<button type="button" class="rep-d rep-dapaga" data-rep-apaga="' + esc(r.id) + '" aria-label="Apagar: ' + nm + '" title="Apagar">' + IC_L.lixo + '</button>'
    + '<button type="button" class="rep-d rep-dmenu" data-rep-dmenu="' + esc(r.id) + '" aria-label="Mudar os dias: ' + nm + '" title="Mudar os dias">' + IC_DIA.tres + '</button></div>';
}
function repDiasCorpo(r){ return '<div class="jn-form rep-dias-jn"><p class="rep-dias-val"><b>' + repCadaTxt(r) + '</b><small>' + repQuando(r) + '</small></p>' + repBotoes(r, true) + '</div>'; }
function abreRepDias(id){
  var r = repDe(id); if (!r) return;
  abreJanela(r.nome, 'menu-reposicao', repDiasCorpo(r), function(e){ var b = e.target.closest('[data-rep-dias]'); if (b && !b.disabled) repPasso(repDe(b.dataset.id), Number(b.dataset.repDias)); });
  JN.repDias = r.id;
}
var REP_TOQUES = {};
function repPasso(r, n){
  if (!r) return;
  var novo = repDiasCal(r) + n;
  if (novo < 1 || novo > 365) return;
  var t = REP_TOQUES[r.id] || (REP_TOQUES[r.id] = {cada:r.cada, unidade:r.unidade, timer:0});
  r.cada = novo; r.unidade = 'dia';
  clearTimeout(t.timer);
  // a linha muda no lugar (a ordem é pela próxima vez: repintar tudo tiraria a linha de baixo do dedo); a lista se arruma ao gravar
  var ln = $('repLista').querySelector('[data-rep="' + r.id + '"]');
  if (ln){ ln.querySelector('small').innerHTML = repCadaTxt(r) + ' · ' + repQuando(r); ln.parentNode.querySelector('.rep-dias').outerHTML = repBotoes(r); }
  else pintaReposicao();
  if (JN && JN.repDias === r.id) corpoJanela(repDiasCorpo(r));
  t.timer = setTimeout(function(){ repGravaDias(r.id, t); }, 900);
}
function repGravaDias(id, t){
  delete REP_TOQUES[id];
  var x = repDe(id);
  pintaReposicao();
  if (!x || (x.cada === t.cada && x.unidade === t.unidade)) return;
  var v = JSON.parse(JSON.stringify({lista:estado.lista, historico:estado.historico, listas:estado.listas, reposicao:estado.reposicao}));
  v.reposicao.forEach(function(y){ if (y.id === id){ y.cada = t.cada; y.unidade = t.unidade; } });
  setSELL_DESFAZ(JSON.stringify(v));
  salvar(false);
  toastDesfazer(x.nome + ': ' + repCadaTxt(x).toLowerCase() + ', ' + repQuandoTxt(x).replace(/^Hora/, 'hora'));
}
// O consumível do InventarIA com foto (o `foto` da lista é o id dele lá); o servidor pede a miniatura ao InventarIA, guarda e manda (o navegador só
// fala com o EconomIA). Os remédios do CronologIA e os itens da pessoa não têm foto; a que não carrega sai da linha e não é pedida de novo
export var REP_FOTO_FALHOU = {};
export function repFotos(){
  var m = {};
  arr(estado.reposicao).forEach(function(r){ if (r && r.origem === 'inventario' && r.foto && r.nome && !REP_FOTO_FALHOU[r.foto]) m[norm(r.nome)] = String(r.foto); });
  repFontes().inventario.itens.forEach(function(i){ if (i && i.foto && i.nome && !REP_FOTO_FALHOU[i.foto]) m[norm(i.nome)] = String(i.foto); });
  return m;
}
// A foto da linha, pelo id guardado no item (e, sem ele, pelo nome, como antes)
function repFotoDe(r, fotos){
  if (r.origem !== 'inventario') return '';
  return r.foto && !REP_FOTO_FALHOU[r.foto] ? String(r.foto) : fotos[norm(r.nome)] || '';
}
function pintaRepLista(todos){
  var q = dobraTxt(REP_Q), como = repAgrupar(), ic = $('menu-reposicao').querySelector('.h-ic').innerHTML;
  var vis = todos.filter(function(r){ return !q || temTudo(dobraTxt(r.nome + ' ' + (r.origem ? REP_APP[r.origem] : '')), q); });
  var fotos = repFotos(), sel = !!(SELL && SELL.rep);
  if (sel){  // Só o que está à vista fica marcado
    SELL.vis = vis.map(function(r){ return r.id; });
    Object.keys(SELL.sel).forEach(function(k){ if (SELL.vis.indexOf(k) < 0) delete SELL.sel[k]; });
  }
  var linhaSelRep = function(r){
    var on = !!SELL.sel[r.id], ft = repFotoDe(r, fotos);
    return '<li class="hist-row rep-sel' + (on ? ' on' : '') + '"><button type="button" class="rep-selb" data-selrep="' + r.id + '" aria-pressed="' + on + '">'
      + '<span class="sel-marca" aria-hidden="true">' + CHECK + '</span>'
      + (ft ? '<img class="rep-foto" src="api/reposicao/foto?id=' + encodeURIComponent(ft) + '" alt="" width="56" height="56" loading="lazy" decoding="async" data-foto="' + esc(ft) + '">' : '')
      + '<span class="hist-add"><b>' + esc(r.nome) + (r.origem ? '<span class="rep-de">' + REP_APP[r.origem] + '</span>' : '') + chipGratis(gratisDe(r.nome)) + '</b><small>' + repCadaTxt(r) + ' · ' + repQuando(r) + '</small></span></button></li>';
  };
  var linha = function(r){
    if (sel) return linhaSelRep(r);
    var ft = repFotoDe(r, fotos);  // A foto do consumível, quando há
    return '<li class="hist-row">' + (ft ? '<img class="rep-foto" src="api/reposicao/foto?id=' + encodeURIComponent(ft) + '" alt="" width="56" height="56" loading="lazy" decoding="async" data-ver-foto="api/reposicao/foto?id=' + encodeURIComponent(ft) + '" data-ver-tit="' + esc(r.nome) + '" data-foto="' + esc(ft) + '">' : '')
      + '<button type="button" class="hist-add" data-rep="' + r.id + '" aria-label="Editar ' + esc(r.nome) + '"><b>' + esc(r.nome) + (r.origem ? '<span class="rep-de">' + REP_APP[r.origem] + '</span>' : '') + chipGratis(gratisDe(r.nome)) + '</b>'
      + '<small>' + repCadaTxt(r) + ' · ' + repQuando(r) + '</small></button>' + repBotoes(r) + '</li>';
  };
  var cartao = function(id, nome, n, corpo, k){
    return '<section class="panel rep-grp" aria-labelledby="' + id + '"><div class="sec-head"><h2 id="' + id + '"><span class="h-ic" aria-hidden="true">' + (REP_IC[k] ? icAg(REP_IC[k]) : ic) + '</span>' + esc(nome)
      + (n != null ? '<span class="sec-n">' + n + '</span>' : '') + '</h2></div>' + corpo + '</section>';
  };
  var h;
  // O + do meio (e o Adicionar do alto no computador) cria a reposição. Nem com a lista vazia há a Nova reposição no fim; o cartão fica só com a
  // frase
  if (!todos.length) h = cartao('h-rep', 'Itens da reposição', null, '<p class="sec-meta">O que você compra de tempos em tempos. Na hora de comprar, o item aparece no Agora.</p>');
  else if (como === 'nenhum') h = vis.length ? cartao('h-rep', 'Itens da reposição', vis.length, '<ul class="rep-lista">' + vis.map(linha).join('') + '</ul>') : '';
  else {
    var gs = {}, ordem = [];
    vis.forEach(function(r){ var g = repGrupo(r, como); if (!gs[g[0]]){ gs[g[0]] = {nome:g[1], itens:[]}; ordem.push(g[0]); } gs[g[0]].itens.push(r); });
    ordem.sort(function(a, b){ return REP_ORDEM[a] - REP_ORDEM[b]; });
    h = ordem.map(function(k){ return cartao('h-repg-' + como + '-' + k, gs[k].nome, gs[k].itens.length, '<ul class="rep-lista">' + gs[k].itens.map(linha).join('') + '</ul>', k); }).join('');
  }
  $('repLista').innerHTML = h;
  $('repLinha').hidden = !todos.length; $('repAlto').hidden = !todos.length;
  $('repNada').hidden = !todos.length || vis.length > 0;
  $('repBarra').hidden = !todos.length || sel;
  $('repN').textContent = (q && vis.length !== todos.length ? vis.length + ' de ' + todos.length : todos.length) + (todos.length === 1 ? ' item' : ' itens');
  if (sel) pintaSel();
  if (todos.length) pintaRepAgrupar();
  aplicaDobras();
}
// ----- O Comprei hoje e a Reposição (e o consumível do InventarIA) ----- O item comprado que está na Reposição, ou que é um consumível do
// InventarIA (pelo nome igual ou parecido: o mesmo tipo, a primeira palavra, e as palavras de um dentro das do outro), recomeça a contar de hoje; o
// InventarIA é avisado (lá, o Dura até do consumível volta a contar de hoje) e a tela pergunta por quanto tempo vai ter: a resposta vira o A cada da
// Reposição e a Duração estimada do consumível.
var REP_DUR = [[1, 'semana'], [15, 'dia'], [1, 'mes'], [2, 'mes'], [3, 'mes'], [6, 'mes'], [12, 'mes'], [24, 'mes']].map(function(d){ return {id:d[0] + d[1], n:d[0], un:d[1]}; });
var REP_VAZIAS = ['de', 'da', 'do', 'das', 'dos', 'para', 'com', 'e', 'a', 'o', 'em'];
export var REP_COMP = null;
export function setREP_COMP(v) { return (REP_COMP = v); }
function repChave(n){
  return norm(n).split(' ').filter(function(w){ return w && !/^[0-9]/.test(w) && REP_VAZIAS.indexOf(w) < 0 && !/^(g|kg|ml|l|un|und)$/.test(w); })
    .map(function(w){ return w.length > 3 && /s$/.test(w) ? w.slice(0, -1) : w; });
}
function repParecido(nome, nomes){
  var k = norm(nome), i, a = repChave(nome), melhor = null;
  for (i = 0; i < nomes.length; i++) if (norm(nomes[i]) === k) return nomes[i];
  if (!a.length) return null;
  nomes.forEach(function(n){
    var b = repChave(n);
    if (!b.length || b[0] !== a[0]) return;
    var aEmB = a.every(function(w){ return b.indexOf(w) >= 0; }), bEmA = b.every(function(w){ return a.indexOf(w) >= 0; });
    if (!aEmB && !bEmA) return;
    var nota = (aEmB ? 0 : 100) + Math.abs(b.length - a.length);
    if (!melhor || nota < melhor[0]) melhor = [nota, n];
  });
  return melhor ? melhor[1] : null;
}
export function repDias(r){ return r.cada * (r.unidade === 'mes' ? 30 : r.unidade === 'semana' ? 7 : 1); }
// e o contrário, com a conta do servidor (_dias_em_cada): a duração de um consumível do InventarIA, em dias, no número e na
// unidade daqui; mais de um ano, numa conta quebrada (730), os meses mais próximos
export function repDeDias(d){
  var u = d !== 365 && [[30, 'mes'], [7, 'semana'], [1, 'dia']].filter(function(x){ return d % x[0] === 0 && d / x[0] <= 365; })[0];
  return u ? [d / u[0], u[1]] : [Math.round(d / 30), 'mes'];
}
/* 1.153.9 (achado com os apps ligados entre si: o Comprei hoje e o Desfazer tocados sem conexão nunca chegavam ao InventarIA): o
   aviso fica numa fila deste aparelho até o EconomIA responder, e vai na ordem, com o dia da compra (em). O k é o nome dele: o que
   chegou e ficou sem resposta vai de novo, e o servidor não o atende duas vezes */
var KEY_INV = 'ofertas-bairro:inventario-por-avisar', INV_MEM = null, INV_VAI = false, invT = null;
function invNaFila(){ return INV_MEM || arr(lerLocal(KEY_INV)); }
function guardaInv(l){ INV_MEM = gravarLocal(KEY_INV, l) ? null : l; }  // sem o armazenamento, até fechar a página
function avisaInv(rota, corpo){
  corpo.k = Date.now().toString(36) + Math.random().toString(36).slice(2, 10);
  guardaInv(invNaFila().concat([{rota:rota, corpo:corpo}]));
  mandaInv();
}
function mandaInv(){
  var x = invNaFila()[0];
  if (!x || INV_VAI || MODO !== 'addon') return;
  var c = window.AbortController ? new AbortController() : null, t = setTimeout(function(){ if (c) c.abort(); }, 30000);
  INV_VAI = true; clearTimeout(invT);
  fetch('api/reposicao/' + x.rota, {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(x.corpo), signal:c ? c.signal : undefined})
    .then(function(r){ return r.json().then(function(j){ if (!r.ok && !(j && j.erro)) throw new Error('sem o app'); return j || {}; }); })
    .then(function(j){
      guardaInv(invNaFila().filter(function(y){ return y.corpo.k !== x.corpo.k; }));
      inventarioDisse(x, j);
      return true;
    }).catch(function(){}).then(function(foi){
      clearTimeout(t); INV_VAI = false;
      if (foi) mandaInv(); else invT = setTimeout(mandaInv, 5000);
    });
}
window.addEventListener('online', mandaInv);
document.addEventListener('visibilitychange', function(){ if (!document.hidden) mandaInv(); });
// o Dura até novo ou, no Desfazer, o de antes, sem esperar a próxima leitura. Com o aviso, ele vai depois
function inventarioDisse(x, j){
  var volta = x.rota === 'desfeito', ate = volta ? x.corpo.dura_ate : j.dura_ate;
  if (!volta && j.aviso && REP_COMP && REP_COMP.con === x.corpo.nome){ REP_COMP.aviso = j.aviso; repComprouTxt(); }
  if (!REP_F || !REP_F.inventario || !(volta ? j.ok || j.aviso : ate)) return;
  arr(REP_F.inventario.itens).forEach(function(c){ if (c && norm(c.nome) === norm(x.corpo.nome)){ if (ate) c.dura_ate = ate; else delete c.dura_ate; } });
  pintaReposicao();
}
function repAvisaInventario(nome, dias, em){
  if (MODO !== 'addon' || !nome) return;
  avisaInv('comprado', dias ? {nome:nome, dias:dias, em:em} : {nome:nome, em:em});
}
// O Desfazer da compra: lá, o consumível volta a contar de onde estava. Na fila, vai depois do aviso da compra
export function repDesfazInventario(x){ avisaInv('desfeito', x); }
// O item da Reposição do que foi comprado: o de nome igual ou o parecido, nunca o de outro consumível do InventarIA (a compra do Shampoo Kids
// recomeçava a do Shampoo). A mesma escolha do _repor_do_nome do servidor. O que só se parece com o consumível não leva os parecidos dele (o
// Sabonete Dove recomeçava o Sabonete líquido)
export function repDoNome(produto, con){
  var seus = con ? [produto, con.nome].concat(arr(con.tambem)) : [produto], iguais = seus.map(norm), nomes = estado.reposicao.map(function(r){ return r.nome; });
  var n = nomes.filter(function(x){ return norm(x) === iguais[0]; })[0] || nomes.filter(function(x){ return iguais.indexOf(norm(x)) >= 0; })[0];
  if (!n){
    var deLa = repFontes().inventario.itens.map(function(c){ return norm(c.nome); });
    nomes = nomes.filter(function(x){ return deLa.indexOf(norm(x)) < 0; });
    (iguais.indexOf(iguais[0], 1) > 0 ? seus : [produto]).some(function(s){ return (n = repParecido(s, nomes)); });
  }
  return n ? estado.reposicao.filter(function(r){ return r.nome === n; })[0] : null;
}
export function repComprou(produto){
  var con = consDe(produto), rep = repDoNome(produto, con);
  if (!rep && !con){ REP_COMP = null; pintaRepComprou(); return; }
  if (rep) rep.desde = hojeSP();
  if (con){
    if (MODO === 'addon') INV_ANTES.push({nome:con.nome, dura_ate:con.dura_ate || '', em:hojeSP()});  // para o Desfazer; Vazio, não tinha duração
    repAvisaInventario(con.nome, 0, hojeSP());
  }
  var d = !rep && con ? Math.round(Number(con.dias)) || 0 : 0, c = d > 0 ? repDeDias(d) : null;
  REP_COMP = {produto:produto, em:hojeSP(), rep:rep ? rep.id : null, con:con ? con.nome : null, n:rep ? rep.cada : c ? c[0] : 0, un:rep ? rep.unidade : c ? c[1] : 'dia'};
  PRAZOS.repComprouOp.aberto = false;
  pintaRepComprou();
}
export function pintaRepComprou(){
  var c = REP_COMP;
  $('repComprou').hidden = !c;
  if (!c) return;
  repComprouTxt();
  pintaPrazo('repComprouOp');
  $('repComprou').scrollIntoView({block:'nearest'});
}
function repComprouTxt(){
  var c = REP_COMP;
  $('repComprouTxt').innerHTML = 'Você comprou <b>' + esc(c.produto) + '</b>. Volta no Agora até 7 dias antes desse tempo'
    + (c.aviso ? '. ' + esc(c.aviso) : c.con ? ', e o InventarIA mostra até quando dura.' : '.');
}
function repEscolheDur(n, un){
  var c = REP_COMP, dias = un === 'mes' && n % 12 === 0 ? n / 12 * 365 : repDias({cada:n, unidade:un}); if (!c) return;
  var rep = c.rep ? repDe(c.rep) : null;
  if (!rep){
    if (estado.reposicao.length >= 200){ toast('A Reposição chegou a 200 itens.'); return; }
    rep = {id:'r' + Math.random().toString(36).slice(2, 10), nome:c.con || c.produto, cada:n, unidade:un, desde:c.em};  // O dia da compra, também respondendo noutro dia
    if (c.con) rep.origem = 'inventario';
    estado.reposicao.push(rep);
  } else { rep.cada = n; rep.unidade = un; rep.desde = c.em; }
  if (c.con) repAvisaInventario(c.con, dias, c.em);
  REP_COMP = null;
  salvar('"' + rep.nome + '" volta ' + repQuandoTxt(rep));
  pintaRepComprou(); pintaReposicao();
}
ligaPrazo('repComprouOp', {prontos:REP_DUR, un:['dia', 'semana', 'mes'], rot:'Dura quanto tempo', ok:'repComprouOk',
  valor:function(){ return REP_COMP ? {n:REP_COMP.n, un:REP_COMP.un} : {n:0}; }, guarda:function(p){ repEscolheDur(p.n, p.un); }});
$('repComprouNao').addEventListener('click', function(){ REP_COMP = null; pintaRepComprou(); });
$('repLista').addEventListener('error', function(e){
  var im = e.target;
  if (im && im.classList && im.classList.contains('rep-foto')){ REP_FOTO_FALHOU[im.dataset.foto] = true; im.remove(); }
}, true);
$('repLista').addEventListener('click', function(e){
  var sr = e.target.closest('[data-selrep]');
  if (sr && SELL && SELL.rep){  // No Selecionar, o toque marca ou desmarca
    if (SELL.sel[sr.dataset.selrep]) delete SELL.sel[sr.dataset.selrep]; else SELL.sel[sr.dataset.selrep] = true;
    pintaReposicao(); return;
  }
  var vf = e.target.closest('[data-ver-foto]');
  if (vf && !(SELL && SELL.rep)){ abreFotoLb(vf.dataset.verFoto, vf.dataset.verTit || ''); return; }
  var ed = e.target.closest('[data-rep]'), dia = e.target.closest('[data-rep-dias]'), menu = e.target.closest('[data-rep-dmenu]'), apaga = e.target.closest('[data-rep-apaga]');
  if (apaga){ repApaga(repDe(apaga.dataset.repApaga)); return; }
  if (dia){ if (!dia.disabled) repPasso(repDe(dia.dataset.id), Number(dia.dataset.repDias)); return; }
  if (menu){ abreRepDias(menu.dataset.repDmenu); return; }
  if (ed && repDe(ed.dataset.rep)) abreRep(repDe(ed.dataset.rep));
});
// O Selecionar da Reposição, pelo botão ou segurando o dedo num item (no celular, o contextmenu)
$('repSel').addEventListener('click', function(){ entraSel(null, true); });
$('repLista').addEventListener('contextmenu', function(e){
  var b = e.target.closest && e.target.closest('#repLista [data-rep]');
  if (!b || SELL || CMP || !repDe(b.dataset.rep)) return;
  e.preventDefault();
  if (navigator.vibrate) navigator.vibrate(12);
  entraSel(b.dataset.rep, true);
});
$('repAgoraLista').addEventListener('click', function(e){
  var por = e.target.closest('[data-rep-por]'), tenho = e.target.closest('[data-rep-tenho]');
  var r = repDe(por ? por.dataset.repPor : tenho ? tenho.dataset.repTenho : ''); if (!r) return;
  // O Pôr na lista recomeça a contagem (o item sai do cartão); o Tirar da lista, não
  if (por){ porOuTira(r.nome, function(){ r.desde = hojeSP(); }); return; }
  r.desde = hojeSP();
  salvar('"' + r.nome + '" volta ' + repQuandoTxt(r));
  pintaLista(); pintaOfertasTela(); pintaHist(); pintaLado(); pintaReposicao();
});
$('repAgoraTodos').addEventListener('click', function(){
  var vez = repNoAgoraLista();
  porTodos(vez.map(function(r){ return r.nome; }), function(n){ vez.forEach(function(r){ if (r.nome === n) r.desde = hojeSP(); }); });
});
$('invAgoraLista').addEventListener('click', function(e){
  var a = e.target.closest('a.rep-ln');
  if (a){ if (!e.ctrlKey && !e.metaKey && !e.shiftKey && irNoHA(a.getAttribute('href'))) e.preventDefault(); return; }
  var b = e.target.closest('[data-inv-por]'); if (b) porOuTira(b.dataset.invPor);
});
$('invAgoraTodos').addEventListener('click', function(){
  porTodos(invAcabando(repNoAgoraLista()).map(function(c){ return c.nome; }));
});
['repAgoraLista', 'invAgoraLista'].forEach(function(id){  // a foto que não veio sai, como na Reposição
  $(id).addEventListener('error', function(e){
    var im = e.target;
    if (im && im.classList && im.classList.contains('rep-foto')){ REP_FOTO_FALHOU[im.dataset.foto] = true; im.remove(); }
  }, true);
});

// ===== Lojas =====
// loja que a busca achou perto, mas sem nenhum preço (nem oferta, nem item da lista)
// as lojas do raio que a última busca deixou sem preço nenhum
export function semPrecosBusca(c){
  var com = {};
  arr(c.ofertas).forEach(function(o){ com[o.rede] = 1; });
  arr(D.lista).forEach(function(i){ Object.keys(i.precos || {}).forEach(function(r){ com[r] = 1; }); arr(i.tamanhos).forEach(function(t){ com[t.rede] = 1; }); });
  return arr(c.lojas).filter(function(l){ return G[l.rede] && !com[l.rede] && !l.nova && acompanha(l.rede) && c.id !== 'online'; });
}
