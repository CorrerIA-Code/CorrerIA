/* As chaves e os testes dos serviços de fora. */
import { erroMsg, lida, semHA, toast } from "../api/server.js";
import { ligaPrazo, virgula } from "../components/custom-field.js";
import { CFG_Q, aplicaBuscaCfg } from "../components/search-box.js";
import { $, arr } from "../core/boot.js";
import { tudo } from "../core/navigation.js";
import { salvar } from "../core/save.js";
import { D, MODO, estado } from "../core/state.js";
import { marcaMkt } from "../helpers/offers.js";
import { administra } from "../shared/home-assistant.js";
import * as icons from "../shared/icon-set.js";
import { desenhar, desenhoSvg, html, nothing } from "../shared/lit.js";
import { pintaSentido } from "./ai-settings.js";
import { GR, pintaGraficos } from "./charts.js";
import { semRespostaTxt, tentaAqui } from "./fuel.js";
import { renderGoogleLimits, renderTomTomLimits } from "./google-limits.js";
import { juntaE } from "./lists.js";
import { pintaDeals } from "./offers.js";
import { carregaRotas } from "./route.js";
import { atualizaRegiao, iaOn, kmEntrega } from "./settings-options.js";
import { MKT_API, pelaApi, pintaLojas } from "./stores.js";

ligaPrazo('entregaKm', {prontos:[], un:['km'], ex:25, rot:'Distância em km', faixa:function(){ return [Math.floor(estado.raio_km) + 1, 50]; }, valor:function(){ return {n:kmEntrega(), un:'km'}; },
  guarda:function(p){ estado.online.entrega_km = p.n; salvar('Mercados que entregam: até ' + virgula(p.n) + ' km'); atualizaRegiao(); }});

// ----- chave guardada: o campo aparece preenchido (••••); tocar nele limpa para colar outra -----
var OCULTO = '••••••••••••••••';
function guardado(id, sim){
  var el = $(id); el.value = sim ? OCULTO : ''; el.placeholder = sim ? '' : 'Cole aqui';
  $(id + 'Ok').hidden = !sim;
}
['shSenha', 'alSenha', 'spKey', 'tKey', 'gKey', 'iKey', 'bKey', 'mlSenha'].forEach(function(id){
  $(id).addEventListener('focus', function(){ if (this.value === OCULTO) this.value = ''; });
  $(id).addEventListener('blur', function(){ if (!this.value && !$(id + 'Ok').hidden) this.value = OCULTO; });
});
// ----- O Mais fontes de preço: uma linha por serviço, com o estado em cinza, pela chave guardada -----
var FONTE_CHAVE = {shopee:'shSenha', ali:'alSenha', serp:'spKey', tomtom:'tKey', google:'gKey', brave:'bKey', ml:'mlSenha', insta:'iKey'}, FONTES_LIDAS = false;
function fonteLigada(l){ return !$(FONTE_CHAVE[l.dataset.fonte] + 'Ok').hidden; }
function pintaFontes(){
  [].forEach.call($('fontes').children, function(l){
    l.querySelector('.agrupar-val').textContent = !FONTES_LIDAS ? '' : !fonteLigada(l) ? '· Desligado' : l.querySelector('.ia-st').classList.contains('erro') ? '· Com erro' : '· Ligado';
  });
}
// quem já está ligada fica no alto. Só ao ler as chaves e com todas as linhas fechadas: nada muda de lugar debaixo do dedo
function ordenaFontes(){
  var cx = $('fontes'), ls = [].slice.call(cx.children), ordem = Object.keys(FONTE_CHAVE);
  if (ls.some(function(l){ return !l.classList.contains('fechado'); })) return;
  function lugar(l){ return (fonteLigada(l) ? 0 : ordem.length) + ordem.indexOf(l.dataset.fonte); }
  var nova = ls.slice().sort(function(a, b){ return lugar(a) - lugar(b); });
  if (nova.some(function(l, i){ return l !== ls[i]; })) nova.forEach(function(l){ cx.appendChild(l); });
}
export function abreFonte(l, abrir){ l.classList.toggle('fechado', !abrir); l.firstElementChild.setAttribute('aria-expanded', String(!!abrir)); }
$('fontes').addEventListener('click', function(e){
  var b = e.target.closest('.agrupar-l'); if (!b) return;
  window.semPular.segurar(b);
  abreFonte(b.parentNode, b.parentNode.classList.contains('fechado'));
  window.semPular.acertar();
});
/* As chaves e as contas da casa também são de quem administra. Para os outros, cada linha mostra o estado, o Testar da chave guardada e as opções;
   os campos, os passos e os botões de mexer não aparecem, e a dica diz por quê */
function pintaQuemMexe(j){
  var dono = administra(), tem = {sh:(j.shopee || {}).app_id, al:(j.aliexpress || {}).app_key, ml:(j.ml || {}).app_id};
  [['sp', 'serpapi'], ['t', 'tomtom'], ['g', 'google'], ['b', 'brave'], ['i', 'instagram']].forEach(function(x){ tem[x[0]] = (j[x[1]] || {}).tem_chave; });
  Object.keys(tem).forEach(function(p){
    $(p + 'Salvar').hidden = !dono; $(p + 'Apagar').hidden = !dono || !tem[p]; $(p + 'Testar').hidden = !dono && !tem[p];
  });
  document.querySelectorAll('#fontes .sh-row, #tComo, #gComo, #mlComo').forEach(function(e){ e.hidden = !dono; });
  $('fontesAdm').hidden = dono;
}
// o estado de um serviço: o texto dentro da linha e o cinza ao lado do nome
function fonteSt(id, msg, ok){
  var el = $(id); el.className = 'ia-st' + (ok === true ? ' ok' : ok === false ? ' erro' : ''); el.textContent = msg;
  pintaFontes();
}
function noHA(){ if (MODO === 'addon') return true; toast('Só no Home Assistant'); return false; }
// o que o servidor guarda e manda de volta entra no INTEG
function poeInteg(nome, v){ var n = {}; n[nome] = v; INTEG = Object.assign({}, INTEG, n); }
// grava as chaves de um serviço e segue (pronto) com a resposta; o erro fica no estado dele
function salvaInteg(st, nome, corpo, pronto){
  var x = {}; x[nome] = corpo;
  fetch('api/integracoes', {method:'PUT', headers:{'Content-Type':'application/json'}, body:JSON.stringify(x)})
    .then(function(r){ return r.json().then(function(j){ return {ok:r.ok, j:j}; }); })
    .then(function(x){ if (x.ok) pronto(x.j[nome] || {}); else st(x.j.erro || 'Não consegui salvar. Tente de novo.', false); })
    .catch(function(){ st(semHA(true), false); });
}
function testaInteg(servico, quem, st, pronto){
  st('Testando com ' + quem + '…');
  fetch('api/integracoes/testar', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({servico:servico})})
    .then(function(r){ return r.json(); }).then(pronto || function(j){ testou(servico, st, j); }).catch(function(){ st(semHA(true), false); });
}
// o que está num campo de chave: '' com os pontinhos (a guardada, que não volta para a tela)
function chaveEm(id){ return $(id).value === OCULTO ? '' : $(id).value.replace(/\s/g, ''); }
// o Salvar e testar e o Testar de um serviço de uma chave só, no campo <p>Key: o vazio com a chave guardada só testa. salva(chave)
function ligaChave(p, st, falta, testa, salva){
  $(p + 'Salvar').addEventListener('click', function(){
    if (!noHA()) return;
    var k = chaveEm(p + 'Key');
    if (k) salva(k); else if ($(p + 'Key').value === OCULTO) testa(); else st(falta, false);
  });
  $(p + 'Testar').addEventListener('click', function(){ if (noHA()) testa(); });
}
// os de uma chave só sem mais nada (Google, Brave e Instagram): grava e testa
function gravaChave(p, st, nome, campo, testa){
  return function(k){
    var corpo = {}; corpo[campo] = k;
    salvaInteg(st, nome, corpo, function(){
      poeInteg(nome, Object.assign({}, (INTEG || {})[nome], {tem_chave:true, recusada:''}));
      guardado(p + 'Key', true); $(p + 'Apagar').hidden = false; testa();
    });
  };
}
// a loja com o app e a senha (Shopee e AliExpress), nos campos <p>App e <p>Senha. Ligou: ela entra marcada em Mais › Lojas › Online
// (desmarcar lá deixa de buscar)
function ligaLoja(p, st, nome, campoApp, faltaApp, faltaSenha, testa){
  $(p + 'Salvar').addEventListener('click', function(){
    if (!noHA()) return;
    var app = $(p + 'App').value.replace(/\s/g, ''), corpo = {secret:chaveEm(p + 'Senha')};
    if (!app){ st(faltaApp, false); return; }
    corpo[campoApp] = app;
    salvaInteg(st, nome, corpo, function(v){
      guardado(p + 'Senha', v.tem_senha);
      $(p + 'Apagar').hidden = false;
      poeInteg(nome, v);
      if (!v.tem_senha){ st(faltaSenha, false); return; }
      marcaNasLojas([nome]);
      testa();
    });
  });
  $(p + 'Testar').addEventListener('click', function(){ if (noHA()) testa(); });
}
// o Apagar de uma chave (e o Desligar do Mercado Livre): só diz que apagou quando o servidor apagou
function ligaApagar(id, nome, dito, depois){
  $(id).addEventListener('click', function(){
    var x = {}; x[nome] = null;
    fetch('api/integracoes', {method:'PUT', headers:{'Content-Type':'application/json'}, body:JSON.stringify(x)})
      .then(function(r){ return lida(r, 'Não consegui apagar. Tente de novo.'); })
      .then(function(){ toast(dito); carregaShopee(true); if (depois) depois(); }, function(e){ toast(erroMsg(e)); });
  });
}
// O teste de uma chave (o do Salvar e testar). A recusada fica no servidor: o «Com erro» continua ao reabrir o app
function testou(nome, st, j){
  if (INTEG && INTEG[nome]) poeInteg(nome, Object.assign({}, INTEG[nome], {recusada:j.recusada || ''}));
  st(j.msg || 'Sem resposta.', !!j.ok);
}
// ----- Shopee Afiliados: o App ID aparece; a senha fica só no Home Assistant -----
function shSt(msg, ok){ fonteSt('shSt', msg, ok); }
// abrir a aba duas vezes seguidas (o menu e a aba guardada) não lê de novo: a segunda leitura apagava o que já foi digitado
var INTEG_EM = 0;
export function carregaShopee(forcar){
  if (MODO === 'addon' && !forcar && Date.now() - INTEG_EM < 3000){ pintaIntegSt(); return; }
  INTEG_EM = Date.now();
  pintaQuemMexe(INTEG || {});
  if (MODO !== 'addon'){ FONTES_LIDAS = true; shSt('No Home Assistant, aqui você liga a loja com as chaves dela.'); alSt('No Home Assistant, aqui você liga a loja com as chaves dela.'); spSt('No Home Assistant, aqui você liga a Amazon, o Google Shopping e o Mercado Livre com a chave do SerpApi.'); gSt('No Home Assistant, aqui você liga o Google Maps com a chave.'); iSt('No Home Assistant, aqui você liga o Instagram com a chave da Meta.'); pintaSentido({sentido:{correria:{msg:'No Home Assistant, aqui você escolhe a IA para reconhecer o mesmo produto nas lojas e ofertas.'}}}); bSt('No Home Assistant, aqui você liga o Brave com a chave.'); return; }
  fetch('api/integracoes', {cache:'no-store'}).then(function(r){ return r.json(); }).then(function(j){
    var sh = j.shopee || {}, g = j.google || {}, ig = j.instagram || {}, br = j.brave || {};
    INTEG = j; FONTES_LIDAS = true; $('fontesSt').hidden = true; tentaAqui($('fontesSt'));
    pintaQuemMexe(j);
    pintaMl(j.ml);
    pintaSentido(j); pintaPrecoBom(j);
    guardado('bKey', br.tem_chave);
    bSt(br.tem_chave ? 'Ligado.' : 'Desligado.', br.tem_chave ? true : null);
    pintaCota('bCota', br.tem_chave ? br.cota : null, 'buscas');
    pintaTomTom(j.tomtom || {});
    guardado('iKey', ig.tem_chave);
    guardado('gKey', g.tem_chave); $('gComo').open = !g.tem_chave;
    gSt(g.tem_chave ? 'Ligada: as lojas vêm do OpenStreetMap e do Google Maps.' : 'Desligada: as lojas vêm só do OpenStreetMap.', g.tem_chave ? true : null);
    renderGoogleLimits(g.tem_chave ? g.limites : null);
    pintaSair(g);
    $('shApp').value = sh.app_id || '';
    guardado('shSenha', sh.tem_senha);
    var al = j.aliexpress || {};
    $('alApp').value = al.app_key || '';
    guardado('alSenha', al.tem_senha);
    var sp = j.serpapi || {};
    guardado('spKey', sp.tem_chave);
    $('spOpts').hidden = !sp.tem_chave;
    $('spAmazon').checked = sp.amazon !== false;
    $('spShopping').checked = sp.shopping !== false;
    $('spMl').checked = sp.ml !== false;
    pintaIntegSt();
    ordenaFontes(); if (CFG_Q) aplicaBuscaCfg();
  }).catch(function(e){ $('fontesSt').hidden = false; $('fontesSt').textContent = semRespostaTxt(e); tentaAqui($('fontesSt'), 'integ'); });
}
// o que o Instagram e a Shopee trazem, só quando acontece: o Instagram precisa da IA e dos folhetos (Mais › Configurações › Opções);
// a Shopee precisa da aba Online e, sem a API, da IA com a Shopee marcada na aba Online de Mais › Lojas
export var INTEG = null;
var API_NA_TELA = '';
export function pintaIntegSt(){
  if (!INTEG) return;
  pintaCotasInteg();
  var api = Object.keys(MKT_API).filter(pelaApi).join();
  if (api !== API_NA_TELA){ API_NA_TELA = api; pintaLojas(); }  // A chave que entrou ou saiu muda de onde vem o preço, nas Lojas
  var sh = INTEG.shopee || {}, ig = INTEG.instagram || {}, online = estado.categorias.indexOf('online') >= 0, shOn = estado.online.marketplaces.indexOf('shopee') >= 0;
  iSt(ig.tem_chave ? 'Ligado' + (ig.usuario ? ' com a conta @' + ig.usuario : '') + (iaOn() && estado.opcoes.folhetos ? ': os encartes postados pelas lojas entram na busca.' : '.') : 'Desligado.', ig.tem_chave ? true : null);
  // Como o AliExpress, a Shopee pela API só marcada em Mais › Lojas › Online (desmarcada, nenhuma consulta)
  shSt(sh.app_id && sh.tem_senha ? (!online ? 'Ligada. Para os preços, marque Online em Configurações › Casa.' : shOn ? 'Ligada. Os preços da Shopee vêm direto da Shopee.' : 'Ligada, mas a Shopee está desmarcada em Mais › Lojas › Online.')
    : online && iaOn() && shOn ? 'Desligada: a Shopee entra pela busca com IA.' : 'Desligada.', sh.app_id && sh.tem_senha ? (online && shOn ? true : null) : null);
  var al = INTEG.aliexpress || {}, alOn = estado.online.marketplaces.indexOf('aliexpress') >= 0;
  alSt(al.app_key && al.tem_senha ? (!online ? 'Ligado. Para os preços, marque Online em Configurações › Casa.' : alOn ? 'Ligado. Os preços do AliExpress vêm direto do AliExpress.' : 'Ligado, mas o AliExpress está desmarcado em Mais › Lojas › Online.')
    : online && iaOn() && alOn ? 'Desligado: o AliExpress entra pela busca com IA.' : 'Desligado.', al.app_key && al.tem_senha ? (online && alOn ? true : null) : null);
  // A Amazon e o Mercado Livre precisam da aba Online e de estar marcados em Mais › Lojas › Online; o Google Shopping traz também as lojas do
  // bairro. O texto diz de onde vêm os preços agora, e não só o que está marcado aqui
  var sp = INTEG.serpapi || {}, mk = estado.online.marketplaces, spAm = sp.amazon !== false, spSh = sp.shopping !== false, spMl = sp.ml !== false;
  var spVem = [], spFora = [];
  function doMkt(sim, id, nome){ if (sim) (online && mk.indexOf(id) >= 0 ? spVem : spFora).push(nome); }
  doMkt(spAm, 'amazon', 'a Amazon'); if (spSh) spVem.push('o Google Shopping'); doMkt(spMl, 'mercadolivre', 'o Mercado Livre');
  function semArtigo(l){ return juntaE(l.map(function(x){ return x.slice(2); })); }
  var pelaIA = online && iaOn() ? [['amazon', 'a Amazon'], ['mercadolivre', 'o Mercado Livre']].filter(function(x){ return mk.indexOf(x[0]) >= 0; }).map(function(x){ return x[1]; }) : [];
  var spMsg = !sp.tem_chave ? (pelaIA.length ? 'Desligado: ' + juntaE(pelaIA) + (pelaIA.length > 1 ? ' entram' : ' entra') + ' pela busca com IA.' : 'Desligado.')
    : spVem.length ? 'Ligado: ' + semArtigo(spVem) + '.'
    : !spFora.length ? 'Ligado, mas nenhuma busca está marcada abaixo.'
    : !online ? 'Ligado. Para os preços, marque Online em Configurações › Casa.'
    : 'Ligado. Para os preços, marque ' + juntaE(spFora) + ' em Mais › Lojas › Online.';
  spSt(spMsg, sp.tem_chave && spVem.length ? true : null);
  pintaCota('spCota', sp.tem_chave && sp.cota && sp.cota.mes ? {usadas:sp.cota.usadas || 0, limite:sp.cota.mes, restam:sp.cota.restam} : null, 'buscas');
  // A recusada no último teste, até passar em outro ou mudar
  [['shopee', shSt], ['aliexpress', alSt], ['serpapi', spSt], ['tomtom', tSt], ['google', gSt], ['brave', bSt], ['instagram', iSt], ['ml', mlSt]].forEach(function(x){
    var r = (INTEG[x[0]] || {}).recusada; if (r) x[1](r, false);
  });
}
function testaShopee(){ testaInteg('shopee', 'a Shopee', shSt); }
ligaLoja('sh', shSt, 'shopee', 'app_id', 'Escreva o App ID.', 'Falta a senha.', testaShopee);
// ----- AliExpress Afiliados: como a Shopee; o App Secret fica só no Home Assistant -----
function alSt(msg, ok){ fonteSt('alSt', msg, ok); }
function testaAli(){ testaInteg('aliexpress', 'o AliExpress', alSt); }
ligaLoja('al', alSt, 'aliexpress', 'app_key', 'Escreva o App Key.', 'Falta o App Secret.', testaAli);
ligaApagar('alApagar', 'aliexpress', 'Chaves do AliExpress apagadas');
// ----- SerpApi: preços da Amazon Brasil e do Google Shopping pela API, sem IA -----
function spSt(msg, ok){ fonteSt('spSt', msg, ok); }
function testaSerp(){
  testaInteg('serpapi', 'o SerpApi', spSt, function(j){
    if (j.cota && INTEG){ poeInteg('serpapi', Object.assign({}, INTEG.serpapi, {cota:j.cota})); pintaCotasInteg(); }
    spSt(j.msg || 'Sem resposta.', !!j.ok);
  });
}
function serpOpts(){ return {amazon:$('spAmazon').checked, shopping:$('spShopping').checked, ml:$('spMl').checked}; }
// ligou aqui: a Amazon e o Mercado Livre entram marcados em Mais › Lojas › Online, como a Shopee (desmarcar lá deixa de buscar)
function marcaNasLojas(quais){
  var faltam = quais.filter(function(m){ return estado.online.marketplaces.indexOf(m) < 0; });
  if (faltam.length){ faltam.forEach(function(m){ marcaMkt(m, true); }); salvar(false); tudo(); }
}
function salvaSerpOpts(e){
  if (MODO !== 'addon') return;
  var qual = {spAmazon:'amazon', spMl:'mercadolivre'}[e.target.id];
  salvaInteg(spSt, 'serpapi', serpOpts(), function(v){
    poeInteg('serpapi', v);
    if (qual && e.target.checked) marcaNasLojas([qual]);
    pintaIntegSt();
  });
}
ligaChave('sp', spSt, 'Cole a chave do SerpApi.', testaSerp, function(k){
  var nova = !(INTEG && INTEG.serpapi && INTEG.serpapi.tem_chave);  // trocar a chave não remarca o que a pessoa desmarcou nas Lojas
  salvaInteg(spSt, 'serpapi', Object.assign({key:k}, serpOpts()), function(v){
    guardado('spKey', true); $('spApagar').hidden = false; $('spOpts').hidden = false;
    poeInteg('serpapi', v);
    if (nova) marcaNasLojas([v.amazon !== false && 'amazon', v.ml !== false && 'mercadolivre'].filter(Boolean));
    testaSerp();
  });
});
$('spAmazon').addEventListener('change', salvaSerpOpts);
$('spShopping').addEventListener('change', salvaSerpOpts);
$('spMl').addEventListener('change', salvaSerpOpts);
ligaApagar('spApagar', 'serpapi', 'Chave do SerpApi apagada');
// ----- Cotas das integrações nos Gráficos (padrão de barras do CorrerIA) e faixa colorida nos cartões -----
function restaTxt(n){ return (n === 1 ? 'resta ' : 'restam ') + n.toLocaleString('pt-BR'); }
export function hasQuotas(){ return !!INTEG && ['serpapi', 'brave', 'tomtom', 'google'].some(function(k){ return (INTEG[k] || {}).tem_chave; }); }
// so: sozinho na última linha de dois
export function cotasGraficoHtml(so){
  if (!hasQuotas()) return '';
  var rows = [], sp = INTEG.serpapi || {}, br = INTEG.brave || {}, g = INTEG.google || {};
  if (sp.tem_chave){
    var sc = sp.cota;
    if (sc && sc.mes){
      var su = Number(sc.usadas) || 0, sl = Number(sc.mes), sr = Number(sc.restam) || 0;
      var spct = Math.min(100, Math.round((su * 100) / Math.max(1, sl)));
      rows.push({nome:'SerpApi', val:su.toLocaleString('pt-BR') + '/' + sl.toLocaleString('pt-BR'), pct:spct, sub:restaTxt(sr) + (sr === 1 ? ' busca' : ' buscas') + ' no mês', alerta:spct >= 80 || sr === 0});
    } else {
      rows.push({nome:'SerpApi', val:'Ligado', pct:0, sub:'Para ver o limite, toque em Testar no SerpApi, em Configurações › Integrações › Mais fontes de preço.', alerta:false});
    }
  }
  if (br.tem_chave){
    var bc = br.cota || {}, bu = Number(bc.usadas) || 0, bl = Number(bc.limite) || 0, brr = Number(bc.restam) || 0;
    if (bl){
      var bpct = Math.min(100, Math.round((bu * 100) / bl));
      rows.push({nome:'Brave Search', val:bu.toLocaleString('pt-BR') + '/' + bl.toLocaleString('pt-BR'), pct:bpct, sub:restaTxt(brr) + (brr === 1 ? ' busca' : ' buscas') + ' no mês', alerta:bpct >= 80 || brr === 0});
    } else rows.push({nome:'Brave Search', val:bu.toLocaleString('pt-BR'), pct:0, sub:'buscas feitas neste mês', alerta:false});  // o plano com crédito não tem limite de buscas
  }
  var tt = INTEG.tomtom || {};
  if (tt.tem_chave && tt.cota){
    var tpct = Math.max.apply(null, [0].concat(arr(tt.limites).map(function(x){ return Math.min(100, Math.round(x.usadas * 100 / x.limite)); })));
    rows.push({nome:'TomTom', val:tt.cota.usadas.toLocaleString('pt-BR') + '/' + tt.cota.limite.toLocaleString('pt-BR'), pct:tpct, sub:restaTxt(tt.cota.restam) + (tt.cota.restam === 1 ? ' consulta' : ' consultas') + ' no mês', alerta:tpct >= 80});
  }
  if (g.tem_chave){
    var gu = Number((g.cota || {}).usadas) || 0, gp = Math.max.apply(null, [0].concat(arr(g.limites).map(function(x){ return Math.min(100, Math.round(x.usadas * 100 / x.limite)); })));
    rows.push({nome:'Google Maps', val:gu.toLocaleString('pt-BR'), pct:gp, sub:'consultas feitas neste mês', alerta:gp >= 80});
  }
  rows.sort(function(a, b){ return b.pct - a.pct; });
  var nAl = rows.filter(function(x){ return x.alerta; }).length;
  var resumo = nAl ? (nAl + ' perto do limite') : (rows.length + (rows.length === 1 ? ' integração configurada' : ' integrações configuradas'));
  return html`<section class="panel g-bloco${so ? ' so' : ''}" id="gr-cotas" data-g="cotas" aria-labelledby="gr-cotas-h"><div class="sec-head"><h2 id="gr-cotas-h"><span class="h-ic" aria-hidden="true"><svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.GAUGE)}</svg></span>Cotas das integrações</h2></div><p
    class="g-frase s-${nAl ? 'ruim' : 'neutro'}">${resumo} neste mês.</p><ul
    class="vis-bar">${rows.map(function(x){
      return html`<li class=${x.alerta ? 'atrasado' : nothing}><div class="vis-b-l"><span>${x.nome}</span><b>${x.val}</b></div><span
        class="vis-b-t"><i style="width:${x.pct}%"></i></span><small>${x.sub}</small></li>`;
    })}</ul></section>`;
}
function pintaCotasInteg(){
  if (GR && $('grCorpo')) pintaGraficos();
}
// a barra do que já se usou de um limite
export function cotaBarra(nome, c, un){
  var u = Math.max(0, Number(c.usadas) || 0), lim = Math.max(1, Number(c.limite)), r = Math.max(0, Number(c.restam) || 0), pct = Math.min(100, Math.round((u * 100) / lim));
  return html`<div class="api-cota${pct >= 90 || r === 0 ? ' erro' : pct >= 70 ? ' aviso' : ''}"><div class="api-cota-top"><span class="api-cota-k">${nome}</span><b class="api-cota-v">${
    u.toLocaleString('pt-BR')} de ${lim.toLocaleString('pt-BR')}${un ? ' ' + un : ''}</b><span class="api-cota-r">${restaTxt(r)}</span></div><div
    class="api-cota-bar" aria-hidden="true"><i style="width:${pct}%"></i></div></div>`;
}
function pintaCota(id, c, un){
  var el = $(id);
  if (!el) return;
  if (!c || (!c.limite && !c.usadas)){ el.hidden = true; desenhar(nothing, el); return; }
  el.hidden = false;
  var u = Math.max(0, Number(c.usadas) || 0);
  if (c.limite) desenhar(cotaBarra('Usado neste mês', c, un), el);
  else {
    desenhar(html`<div class="api-cota"><div class="api-cota-top"><span class="api-cota-k">Usado neste mês</span><b class="api-cota-v">${
      u.toLocaleString('pt-BR')} ${u === 1 ? un.replace(/s$/, '') : un}</b><span class="api-cota-r">pelo EconomIA</span></div></div>`, el);
  }
}
function bSt(msg, ok){ fonteSt('bSt', msg, ok); }
// o teste que traz a cota do mês
function testaComCota(servico, quem, st, id, un){
  testaInteg(servico, quem, st, function(j){
    testou(servico, st, j);
    if (!j.cota) return;
    pintaCota(id, j.cota, un);
    if (INTEG){ INTEG[servico] = Object.assign({}, INTEG[servico], {tem_chave:true, cota:j.cota}); pintaCotasInteg(); }
  });
}
function testaBrave(){ testaComCota('brave', 'o Brave', bSt, 'bCota', 'buscas'); }
ligaChave('b', bSt, 'Cole a chave do Brave.', testaBrave, gravaChave('b', bSt, 'brave', 'key', testaBrave));
ligaApagar('bApagar', 'brave', 'Chave do Brave apagada');
// ----- Mercado Livre: previsor de categorias, com o app de desenvolvedor da pessoa -----
function mlSt(msg, ok){ fonteSt('mlSt', msg, ok); }
function pintaMl(ml, msg){
  ml = ml || {};
  var dono = administra();
  $('h-ml').closest('.fonte').hidden = !ml.app_id;  // O Mercado Livre recusa os cadastros novos; quem já tem continua
  $('mlApp').value = ml.app_id || ''; guardado('mlSenha', !!ml.tem_senha); $('mlUrl').value = ml.url_retorno || '';
  $('mlApagar').hidden = !ml.app_id || !dono;
  var a = $('mlAutorizar'); a.hidden = !ml.autorizar || !dono; a.href = ml.autorizar || '#'; a.textContent = ml.conectado ? 'Autorizar de novo' : 'Autorizar no Mercado Livre';
  $('mlPasso2').hidden = !ml.autorizar || !!ml.conectado || !dono;
  if (msg) mlSt(msg[0], msg[1]);
  else mlSt(ml.conectado ? (ml.erro ? ml.erro : 'Conectado: a categoria confere os produtos achados.') : ml.app_id && ml.tem_senha ? 'Falta autorizar' + (dono ? ': toque em Autorizar no Mercado Livre.' : '.') : 'Desligado.', ml.conectado ? !ml.erro : ml.app_id ? false : null);
}
function testaMl(){ testaInteg('ml', 'o Mercado Livre', mlSt); }
$('mlSalvar').addEventListener('click', function(){
  if (!noHA()) return;
  var app = $('mlApp').value.replace(/\D/g, ''), url = $('mlUrl').value.trim();
  if (!app){ mlSt('Escreva o App ID.', false); return; }
  if (!/^https:\/\//.test(url)){ mlSt('A URL de retorno começa com https:// e é a mesma do app no Mercado Livre.', false); return; }
  salvaInteg(mlSt, 'ml', {app_id:app, secret:chaveEm('mlSenha'), url_retorno:url}, function(ml){
    pintaMl(ml, !ml.tem_senha ? ['Falta a chave secreta.', false] : ml.conectado ? ['Salvo. Continua conectado.', true] : ['Salvo. Agora toque em Autorizar no Mercado Livre.', null]);
  });
});
$('mlAutorizar').addEventListener('click', function(){ $('mlPasso2').hidden = false; mlSt('Depois de aceitar, copie o endereço da página que abrir e cole abaixo.'); });
$('mlConectar').addEventListener('click', function(){
  var t = $('mlCodigo').value.trim();
  if (!t){ mlSt('Cole o endereço que abriu depois de autorizar.', false); return; }
  mlSt('Conectando…');
  fetch('api/integracoes/ml/conectar', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({codigo:t})})
    .then(function(r){ return r.json(); }).then(function(j){
      $('mlCodigo').value = '';
      if (!j.ok){ mlSt(j.msg || j.erro || 'Não consegui conectar. Tente de novo.', false); return; }
      $('mlPasso2').hidden = true; $('mlAutorizar').textContent = 'Autorizar de novo'; mlSt(j.msg, true);
    }).catch(function(){ mlSt(semHA(true), false); });
});
$('mlTestar').addEventListener('click', function(){ if (noHA()) testaMl(); });
ligaApagar('mlApagar', 'ml', 'Mercado Livre desligado');
// ----- Instagram: chave da Meta para ler os encartes que as lojas postam -----
function iSt(msg, ok){ fonteSt('iSt', msg, ok); }
function testaInsta(){ testaInteg('instagram', 'o Instagram', iSt); }
ligaChave('i', iSt, 'Cole a chave de acesso da Meta.', testaInsta, gravaChave('i', iSt, 'instagram', 'token', testaInsta));
ligaApagar('iApagar', 'instagram', 'Chave do Instagram apagada');
// ----- Google Places: chave opcional para achar as lojas perto de casa -----
function gSt(msg, ok){ fonteSt('gSt', msg, ok); }
function testaGoogle(){
  testaInteg('google', 'o Google', gSt, function(j){
    testou('google', gSt, j);
    if (j.limites && INTEG){ INTEG.google = Object.assign({}, INTEG.google, {tem_chave:true, cota:j.cota, limites:j.limites}); pintaSair(INTEG.google); pintaCotasInteg(); }
  });
}
ligaChave('g', gSt, 'Cole a chave do Google.', testaGoogle, gravaChave('g', gSt, 'google', 'key', testaGoogle));
ligaApagar('gApagar', 'google', 'Chave do Google apagada', carregaRotas);
// ----- TomTom: o caminho de carro com o trânsito, sem o Google -----
function tSt(msg, ok){ fonteSt('tSt', msg, ok); }
function pintaTomTom(t){
  guardado('tKey', t.tem_chave); $('tComo').open = !t.tem_chave;
  tSt(t.tem_chave ? 'Ligado: o tempo de carro vem do TomTom.' : 'Desligado.', t.tem_chave ? true : null);
  renderTomTomLimits(t.tem_chave ? t.limites : null);
  $('tSair').hidden = !t.tem_chave;
  $('opSairT').checked = estado.repor.sair;
}
function testaTomTom(){
  testaInteg('tomtom', 'o TomTom', tSt, function(j){
    testou('tomtom', tSt, j);
    if (j.limites && INTEG){ INTEG.tomtom = Object.assign({}, INTEG.tomtom, {tem_chave:true, cota:j.cota, limites:j.limites}); renderTomTomLimits(j.limites); pintaCotasInteg(); }
  });
  $('tSair').hidden = false;
  carregaRotas();
}
ligaChave('t', tSt, 'Cole a chave do TomTom.', testaTomTom, gravaChave('t', tSt, 'tomtom', 'key', testaTomTom));
ligaApagar('tApagar', 'tomtom', 'Chave do TomTom apagada', carregaRotas);
// A Hora de sair do CronologIA: com a chave do TomTom ou a do Google; na do Google, ligada, as consultas do mês
function pintaSair(g){
  $('gSair').hidden = !g.tem_chave;
  $('opSair').checked = $('opSairT').checked = estado.repor.sair;
  renderGoogleLimits(g.tem_chave ? g.limites : null);
}
['opSair', 'opSairT'].forEach(function(id){
  $(id).addEventListener('change', function(){
    estado.repor.sair = this.checked;
    salvar('Hora de sair do CronologIA' + (this.checked ? ': ligado' : ': desligado'));
    pintaSair((INTEG && INTEG.google) || {});
  });
});
// ----- «Esse preço está bom?» -----: a IA de pesquisar na internet, com o Usar IA; o cartão e a chave saíram. PB_ON (o botão nas ofertas) vem do
// servidor (o preco_bom.modo do api/integracoes)
export var PB_ON = false, PB = {}, PB_PEDE = {};
// ligar ou desligar o Usar IA ou o Usar com o CorrerIA muda o Para reconhecer o mesmo produto e o botão do preço: lê de novo só eles
export function recarregaGemini(){
  if (MODO !== 'addon') return;
  fetch('api/integracoes', {cache:'no-store'}).then(function(r){ return r.json(); }).then(function(j){ pintaSentido(j); pintaPrecoBom(j); }).catch(function(){});
}
export function pintaPrecoBom(j){
  PB_ON = !!((j && j.preco_bom) || {}).modo;
  if (D) pintaDeals();
}
export function precoBom(id){
  if (PB_PEDE[id]) return;
  PB_PEDE[id] = true; delete PB[id]; pintaDeals();
  fetch('api/preco-bom', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({id:id})})
    .then(function(r){ return r.json(); })
    .then(function(j){ PB[id] = j; }, function(e){ PB[id] = {ok:false, msg:erroMsg(e)}; })
    .then(function(){ delete PB_PEDE[id]; pintaDeals(); });
}
ligaApagar('shApagar', 'shopee', 'Chaves da Shopee apagadas');

// ----- Versões anteriores: as 3 cópias mais recentes do config.json -----
export function guardarVersao(motivo){
  if (MODO !== 'addon') return Promise.resolve();
  return fetch('api/versoes/guardar', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({motivo:motivo})}).then(function(r){
    // Antes de importar, o servidor confere se a pessoa administra o Home Assistant; a recusa dele para a importação
    return r.status !== 403 && r.status !== 503 ? null : r.json().catch(function(){ return {}; }).then(function(j){ if (j.codigo === 'so_adm') throw new Error(j.erro); });
  }, function(){});
}
