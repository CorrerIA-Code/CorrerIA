/* Os benefícios. */
import { semHA, toast } from "../api/server.js";
import { quandoCurto } from "../components/ai-usage.js";
import { abreJanela } from "../components/window.js";
import { $, arr, brl, esc } from "../core/boot.js";
import { acompanha } from "../core/save.js";
import { ASS, D, G, LOJA, MKT, MODO, estado } from "../core/state.js";
import { norm } from "../helpers/format.js";
import { ICO_ABRIR, IC_LEVAR, IC_REMEDIO, abreLink } from "../helpers/price-math.js";
import { chaveLoja, host, pintaLojas } from "./stores.js";

// clubes conferidos: preço de membro na loja, com CPF. Os outros vêm marcados pela busca com IA ("Clube" nas fontes).
var CLUBES = [
  // preço de membro com o CPF
  {re:/\bgiassi\b/, nome:'Amigo Giassi'}, {re:/\bnissei\b/, nome:'Club Nissei'}, {re:/\bpanvel\b/, nome:'Bem Panvel'},
  {re:/\bcatarinense\b/, nome:'Clube DC'}, {re:/\bpreco popular\b/, nome:'Clube PP'}, {re:/\b(raia|drogasil)\b/, nome:'Mais Saúde'},
  {re:/\bfort\b/, nome:'Clube Mais'},
  // ofertas ativadas no app (entram também pelo print em Cupons do app)
  {re:/\bbistek\b/, nome:'Clube Bistek'}, {re:/\bimperatriz\b/, nome:'Super Clube'}, {re:/\b(komprao|koch)\b/, nome:'Clube K'},
  {re:/\batacadao\b/, nome:'Meu Atacadão'}, {re:/\bpague menos\b/, nome:'Sempre Bem'}, {re:/\bcobasi\b/, nome:'Amigo Cobasi'},
  {re:/\bpetz\b/, nome:'Clubz'}
];
var SEM_CLUBE = [/\bangeloni\b/];  // clube só de pontos ou cartão: não muda o preço da prateleira
function clubeDe(c, l){
  var n = norm(G[l.rede].nome);
  for (var i = 0; i < CLUBES.length; i++) if (CLUBES[i].re.test(n)) return CLUBES[i].nome;
  if (SEM_CLUBE.some(function(re){ return re.test(n); })) return null;
  return arr(c.contas).some(function(a){ return a.rede === l.rede; }) || arr(l.fontes).indexOf('Clube') >= 0 ? 'tem' : '';
}
export var SVG_CLUBE = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 8a2 2 0 0 0 2-2h14a2 2 0 0 0 2 2v2a2 2 0 0 0 0 4v2a2 2 0 0 0-2 2H5a2 2 0 0 0-2-2v-2a2 2 0 0 0 0-4z"/></svg>';
export function clubeHtml(c, l){
  if (!/^(farmacias|mercados|petshops)$/.test(c.id)) return '';
  var k = clubeDe(c, l), socio = estado.clubes.indexOf(l.rede) >= 0, rb = CLUBES_BEN[chaveLoja(G[l.rede].nome)];
  // Os benefícios que a IA achou valem sobre a lista do app (o Clube Angeloni, de pontos, ganha o botão depois deles)
  var tem = rb ? !!(rb.clube || arr(rb.beneficios).length) : k !== null;
  if (!tem && !socio) return '';
  // Um botão do app com a caixinha de marcar, para ficar claro que o toque diz que você é do clube (o preço de sócio passa a valer); com o nome do
  // clube quando a busca sabe
  var rot = 'Sou do ' + (rb && rb.clube ? rb.clube : k && k !== 'tem' ? k : 'clube');
  return '<button type="button" class="ghost big ic-btn loja-btn clube" data-clube="' + esc(l.rede) + '" aria-pressed="' + socio + '" aria-label="' + esc(rot + ': ' + G[l.rede].nome) + '" title="' + esc(rot) + '">'
    + caixinha(socio) + 'Sou do clube</button>';
}
function caixinha(on){ return '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3.5" y="3.5" width="17" height="17" rx="4"/>' + (on ? '<path d="M8 12.5l3 3 5.5-6"/>' : '') + '</svg>'; }
// Nas lojas online, a assinatura com frete grátis (Prime, Meli+, Clube iFood) é o Sou do clube da linha, como nas outras
var ASS_DE = {amazon:'prime', mercadolivre:'melimais', ifood:'clubeifood'};
export function assinaturaHtml(nome){
  var n = norm(nome || ''), m = MKT.filter(function(x){ return n.indexOf(norm(x.nome)) === 0; })[0], id = m && ASS_DE[m.id];
  if (!id) return '';
  var a = ASS.filter(function(x){ return x.id === id; })[0], on = estado.online.assinaturas.indexOf(id) >= 0;
  return '<button type="button" class="ghost big ic-btn loja-btn clube" data-assin="' + id + '" aria-pressed="' + on + '" aria-label="' + esc('Sou do ' + a.nome + ': ' + nome) + '" title="' + esc('Sou do ' + a.nome) + '">'
    + caixinha(on) + 'Sou do clube</button>';
}
// Benefícios do clube: a IA procura o que o clube da loja dá (guardado no servidor, por loja); com a IA ligada
export var CLUBES_BEN = {}, CLUBE_BUSCA = null, CLUBE_ABERTO = {};
export function setCLUBES_BEN(v) { return (CLUBES_BEN = v); }
export var BUSCAS_SITE = {};
export function setBUSCAS_SITE(v) { return (BUSCAS_SITE = v); }  // {loja: a busca do site, com {} no lugar das palavras}, das lojas em que ela funcionou no teste
export var AMADOS = {};
export function setAMADOS(v) { return (AMADOS = v); }  // {produto: {nome, porque?, redes}}, os amados do InventarIA (o servidor diz quais lojas têm o amado)
export var ICO_AMADO = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 21s-7.5-4.6-9.6-9.3C.9 8.2 3 4.5 6.6 4.5c2.1 0 3.8 1.2 5.4 3.1 1.6-1.9 3.3-3.1 5.4-3.1 3.6 0 5.7 3.7 4.2 7.2C19.5 16.4 12 21 12 21z"/></svg>';
// o coração com o porquê e, com preço, a conta do amado contra o mais barato do item (os preços do mesmo tamanho): o que está na lista oficial do
// programa (o farmacia_popular.py: pelo código de barras ou pelo nome com a dose). A etiqueta vai no item, na Reposição e na oferta; a janela diz o
// que levar
export var FP = {itens:{}, ofertas:{}};
export function guardaGratis(fp){ FP = fp && fp.itens ? fp : {itens:{}, ofertas:{}}; }
export function gratisDe(nome){ return FP.itens[norm(nome)] || null; }
export function chipGratis(g){ return g ? ' <span class="chip selo" title="Na Farmácia Popular">De graça</span>' : ''; }
export function linhaGratis(nome, oferta){
  return !(oferta ? FP.ofertas[nome] : gratisDe(nome)) ? '' : '<p class="i-esc-nota">' + chipGratis(1).trim() + ' na Farmácia Popular. <button type="button" class="link" data-gratis="' + esc(nome) + '"' + (oferta ? ' data-of="1"' : '') + '>O que levar</button></p>';
}
export function htmlGratis(g, cls){
  return '<div class="jn-campo"><span class="jn-tit">' + IC_REMEDIO + 'De graça na Farmácia Popular</span><p class="av-prod"><b>' + esc(g.nome) + '</b><small>Para ' + esc(g.para) + ' · lista de ' + esc(FP.lista) + '</small></p>'
    + '<p class="hint">' + (g.codigo ? 'Este produto está na lista do programa.' : 'O programa tem este remédio nesta dose. Pergunte na farmácia quais marcas saem de graça.') + '</p></div>'
    + '<div class="jn-campo"><span class="jn-tit">' + IC_LEVAR + 'O que levar</span><ol class="passos"><li>Documento com foto e CPF.</li><li>Receita médica na validade, do SUS ou particular.</li></ol></div>'
    + '<div class="row-form">' + abreLink({url:FP.farmacias}, cls + ' ic-btn', ICO_ABRIR + 'Ver farmácias do programa') + '</div>';
}
function abreGratis(nome, oferta){
  var g = oferta ? FP.ofertas[nome] : gratisDe(nome); if (!g) return;
  abreJanela(nome, '', '<div class="marca-corpo">' + htmlGratis(g, 'btn') + '</div>');
  $('jnIc').innerHTML = IC_REMEDIO;
}
document.addEventListener('click', function(e){ var b = e.target.closest('[data-gratis]'); if (b) abreGratis(b.dataset.gratis, !!b.dataset.of); });
export function blocoAmado(x, p){
  var am = AMADOS[x.it.produto];
  if (!am) return '';
  var quem = norm(am.nome) === norm(x.it.produto) ? '' : ' ' + esc(am.nome);
  var h = '<p class="i-amado">' + ICO_AMADO + '<span>Vocês amam' + quem + (am.porque ? ': ' + esc(am.porque) : '') + '</span></p>';
  var a = (p || []).filter(function(y){ return arr(am.redes).indexOf(y.id) >= 0; })[0], best = (p || [])[0];
  if (!a || !best) return h;
  if (a === best) return h + '<p class="i-amado num"><span>O que vocês amam é o mais barato: <b>' + brl.format(a.v) + '</b> (' + esc(G[a.id].nome) + ').</span></p>';
  var pct = Math.round((a.v - best.v) / best.v * 100);
  return h + '<p class="i-amado num"><span>O que vocês amam sai <b>' + brl.format(a.v) + '</b> (' + esc(G[a.id].nome) + '), ' + pct + '% a mais que o mais barato: '
    + brl.format(best.v) + (best.obs ? ', ' + esc(best.obs) : '') + '.</span></p>';
}
export var SIM_SALVOS = {};
export function setSIM_SALVOS(v) { return (SIM_SALVOS = v); }  // {item: {em, itens}}, os similares que uma busca de antes achou (o servidor guarda)
// O nome que cada similar vira na lista (o nomeDoItem), para o Pôr na lista dele dizer Tirar da lista quando ele já está nela
export var SIM_NOME = {};
// O nome da loja também das online que a busca ainda não trouxe (mkt:amazon), para os benefícios (Prime, Meli+)
export function nomeLoja(rid){ return G[rid] ? G[rid].nome : ((MKT.filter(function(m){ return 'mkt:' + m.id === rid; })[0]) || {}).nome || ''; }
// O horário da loja só quando é um horário ("Aberta até 22h", "Seg-Sex 9h-19h", "24 horas"); "Online" não é
export function horarioDe(l){ var h = String(l.horario || '').trim(); return /\d|fechad|abert/i.test(h) ? h : ''; }
export function beneficiosHtml(c, l){
  if (c && !/^(farmacias|mercados|petshops|online)$/.test(c.id)) return '';
  var k = c ? clubeDe(c, l) : '', nome = nomeLoja(l.rede), r = CLUBES_BEN[chaveLoja(nome)];
  if (CLUBE_BUSCA === l.rede) return '<span class="testando">Procurando os benefícios…</span>';
  if (k === null && !r) return '';
  if (!r) return '';  // O Benefícios do clube fica nos botões da loja
  // O botão Benefícios fica sempre nos botões da loja (os benefícios mudam: procura de novo daqui a meses); aqui, só o que foi achado. Sem clube,
  // nada (o aviso da procura já disse)
  if (!r.clube && !arr(r.beneficios).length) return '';
  var linhas = arr(r.beneficios).map(function(b){ return '<li><b>' + esc(b.titulo) + '</b>' + (b.detalhe ? ' ' + esc(b.detalhe) : '') + '</li>'; }).join('');
  var extra = [r.custo ? 'Custo: ' + r.custo : '', r.como_entrar ? 'Como entrar: ' + r.como_entrar : ''].filter(Boolean).map(function(t){ return '<li>' + esc(t) + '</li>'; }).join('');
  var tit = 'Benefícios ' + (r.clube ? 'do ' + r.clube : 'do clube');
  return '<details class="fonte-det clube-ben"' + (CLUBE_ABERTO[l.rede] ? ' open' : '') + ' data-clube-det="' + esc(l.rede) + '"><summary>' + esc(tit)
    + (r.em ? ' · ' + esc(quandoCurto(r.em)) : '') + '</summary><div class="fd-box">' + (linhas + extra ? '<ul>' + linhas + extra + '</ul>' : '')
    + (r.fonte ? '<a class="linkbtn" href="' + esc(r.fonte) + '" target="_blank" rel="noopener">Fonte: ' + esc(host(r.fonte)) + '</a>' : '') + '</div></details>';
}
// lote (o Benefícios de todas): sem o aviso de cada loja e sem abrir os benefícios dela; devolve o erro, ou '' quando deu certo
export function buscaBeneficios(rid, lote){
  if (MODO !== 'addon'){ toast('No Home Assistant, a IA procura os benefícios do clube desta loja.'); return Promise.resolve('fora'); }
  var nome = nomeLoja(rid), cat = G[rid] ? (D.categorias.filter(function(c){ return c.id === G[rid].cat; })[0]) || {} : null, k = cat ? clubeDe(cat, LOJA[rid] || {rede:rid}) : '';
  CLUBE_BUSCA = rid; if (!lote) CLUBE_ABERTO[rid] = true; pintaLojas();
  return fetch('api/clube/beneficios', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({nome:nome, clube:k && k !== 'tem' ? k : ''})})
    .then(function(r){ return r.json().then(function(j){ return {ok:r.ok, j:j}; }); })
    .then(function(x){
      CLUBE_BUSCA = null;
      if (!x.ok){ if (!lote) toast(x.j.erro || 'Não consegui procurar agora. Tente de novo.'); pintaLojas(); return x.j.erro || 'Não consegui procurar agora. Tente de novo.'; }
      CLUBES_BEN[chaveLoja(nome)] = x.j; pintaLojas();
      if (!lote) toast(x.j.clube || arr(x.j.beneficios).length ? 'Benefícios ' + (x.j.clube ? 'do ' + x.j.clube : 'do clube') + ' guardados' : 'Não achei clube de vantagens em ' + nome);
      return '';
    })
    .catch(function(){ CLUBE_BUSCA = null; if (!lote) toast(semHA()); pintaLojas(); return semHA(); });
}
// Benefícios de todas: as lojas que você acompanha nas abas com clube (uma por rede, pelo nome), menos as procuradas nos últimos 60 dias (o
// DIAS_CLUBE do servidor; o Benefícios de cada loja procura de novo); uma de cada vez, com Parar
export var BEN_LOTE = null, BEN_DIAS = 60;
function lojasBeneficios(){
  var vistas = {}, ids = [], velho = Date.now() - BEN_DIAS * 864e5;
  var poe = function(rid){
    var n = nomeLoja(rid), k = n && chaveLoja(n), r = k && CLUBES_BEN[k];
    if (!k || vistas[k]) return; vistas[k] = 1;
    if (r && r.em && Date.parse(r.em) > velho) return;
    ids.push(rid);
  };
  D.categorias.forEach(function(c){
    if (!/^(farmacias|mercados|petshops|online)$/.test(c.id) || estado.categorias.indexOf(c.id) < 0) return;
    arr(c.lojas).toSorted(function(a, b){ return (a.distancia_km == null ? 99 : a.distancia_km) - (b.distancia_km == null ? 99 : b.distancia_km); })
      .forEach(function(l){ if (G[l.rede] && acompanha(l.rede)) poe(l.rede); });
  });
  if (estado.categorias.indexOf('online') >= 0) estado.online.marketplaces.forEach(function(id){ poe('mkt:' + id); });
  return ids;
}
function pintaBenTodas(msg){
  var b = $('benTodas'), m = $('benTodasMsg');
  b.querySelector('span').textContent = BEN_LOTE ? 'Parar' : 'Benefícios de todas';
  b.setAttribute('aria-pressed', BEN_LOTE ? 'true' : 'false');
  if (msg != null){ m.textContent = msg; m.hidden = !msg; }
}
export function beneficiosTodas(){
  if (BEN_LOTE){ BEN_LOTE.parar = true; pintaBenTodas('Parando depois desta loja…'); return; }
  if (MODO !== 'addon'){ toast('No Home Assistant, a IA procura os benefícios do clube de todas as lojas.'); return; }
  if (CLUBE_BUSCA) return;
  var ids = lojasBeneficios();
  if (!ids.length){ toast('Os benefícios de todas as lojas já foram procurados nos últimos ' + BEN_DIAS + ' dias.'); return; }
  var lote = BEN_LOTE = {parar:false}, i = 0, com = 0;
  var fim = function(msg){ BEN_LOTE = null; pintaBenTodas(msg); pintaLojas(); };
  var proxima = function(){
    if (lote.parar || i >= ids.length){
      var feitas = i;
      return fim(feitas ? 'Benefícios procurados em ' + feitas + (feitas === 1 ? ' loja' : ' lojas') + (com ? ': ' + com + ' com clube.' : '. Nenhuma com clube.') : '');
    }
    var rid = ids[i];
    pintaBenTodas('Procurando os benefícios: ' + (i + 1) + ' de ' + ids.length + ' · ' + nomeLoja(rid));
    buscaBeneficios(rid, true).then(function(erro){
      if (erro){ return fim(erro); }
      var r = CLUBES_BEN[chaveLoja(nomeLoja(rid))];
      if (r && (r.clube || arr(r.beneficios).length)) com++;
      i++; proxima();
    });
  };
  proxima();
}
