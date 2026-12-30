/* As chaves e os testes dos serviços de fora. */
import { errorMsg, read, noHA, toast } from "../api/server.js";
import { enableDueDate, comma } from "../components/custom-field.js";
import { CFG_Q, applySearchCfg } from "../components/search-box.js";
import { $, arr } from "../core/boot.js";
import { everything } from "../core/navigation.js";
import { save } from "../core/save.js";
import { D, MODE, state } from "../core/state.js";
import { marketBrand } from "../helpers/offers.js";
import { manages } from "../shared/home-assistant.js";
import * as icons from "../shared/icon-set.js";
import { draw, desenhoSvg, html, nothing } from "../shared/lit.js";
import { renderSemantic } from "./ai-settings.js";
import { GR, renderCharts } from "./charts.js";
import { noResponseTxt, tryHere } from "./fuel.js";
import { renderGoogleLimits, renderTomTomLimits } from "./google-limits.js";
import { joinWithAnd } from "./lists.js";
import { renderDeals } from "./offers.js";
import { loadsRoutes } from "./route.js";
import { refreshesRegion, iaOn, deliveryKm } from "./settings-options.js";
import { MKT_API, viaApi, renderStores } from "./stores.js";

enableDueDate('entregaKm', {prontos:[], un:['km'], ex:25, rot:'Distância em km', faixa:function(){ return [Math.floor(state.raio_km) + 1, 50]; }, valor:function(){ return {n:deliveryKm(), un:'km'}; },
  guarda:function(p){ state.online.entrega_km = p.n; save('Mercados que entregam: até ' + comma(p.n) + ' km'); refreshesRegion(); }});

// ----- chave guardada: o campo aparece preenchido (••••); tocar nele limpa para colar outra -----
var HIDDEN = '••••••••••••••••';
function kept(id, yes){
  var el = $(id); el.value = yes ? HIDDEN : ''; el.placeholder = yes ? '' : 'Cole aqui';
  $(id + 'Ok').hidden = !yes;
}
['shSenha', 'alSenha', 'spKey', 'tKey', 'gKey', 'iKey', 'bKey', 'mlSenha'].forEach(function(id){
  $(id).addEventListener('focus', function(){ if (this.value === HIDDEN) this.value = ''; });
  $(id).addEventListener('blur', function(){ if (!this.value && !$(id + 'Ok').hidden) this.value = HIDDEN; });
});
// ----- O Mais fontes de preço: uma linha por serviço, com o estado em cinza, pela chave guardada -----
var KEY_SOURCE = {shopee:'shSenha', ali:'alSenha', serp:'spKey', tomtom:'tKey', google:'gKey', brave:'bKey', ml:'mlSenha', insta:'iKey'}, READ_SOURCES = false;
function sourceEnabled(l){ return !$(KEY_SOURCE[l.dataset.fonte] + 'Ok').hidden; }
function renderSources(){
  [].forEach.call($('fontes').children, function(l){
    l.querySelector('.agrupar-val').textContent = !READ_SOURCES ? '' : !sourceEnabled(l) ? '· Desligado' : l.querySelector('.ia-st').classList.contains('erro') ? '· Com erro' : '· Ligado';
  });
}
// quem já está ligada fica no alto. Só ao ler as chaves e com todas as linhas fechadas: nada muda de lugar debaixo do dedo
function sortSources(){
  var cx = $('fontes'), ls = [].slice.call(cx.children), order = Object.keys(KEY_SOURCE);
  if (ls.some(function(l){ return !l.classList.contains('fechado'); })) return;
  function place(l){ return (sourceEnabled(l) ? 0 : order.length) + order.indexOf(l.dataset.fonte); }
  var newOne = ls.slice().sort(function(a, b){ return place(a) - place(b); });
  if (newOne.some(function(l, i){ return l !== ls[i]; })) newOne.forEach(function(l){ cx.appendChild(l); });
}
export function openSource(l, open){ l.classList.toggle('fechado', !open); l.firstElementChild.setAttribute('aria-expanded', String(!!open)); }
$('fontes').addEventListener('click', function(e){
  var b = e.target.closest('.agrupar-l'); if (!b) return;
  window.semPular.segurar(b);
  openSource(b.parentNode, b.parentNode.classList.contains('fechado'));
  window.semPular.acertar();
});
/* As chaves e as contas da casa também são de quem administra. Para os outros, cada linha mostra o estado, o Testar da chave guardada e as opções;
   os campos, os passos e os botões de mexer não aparecem, e a dica diz por quê */
function renderWhoTouches(j){
  var owner = manages(), has = {sh:(j.shopee || {}).app_id, al:(j.aliexpress || {}).app_key, ml:(j.ml || {}).app_id};
  [['sp', 'serpapi'], ['t', 'tomtom'], ['g', 'google'], ['b', 'brave'], ['i', 'instagram']].forEach(function(x){ has[x[0]] = (j[x[1]] || {}).tem_chave; });
  Object.keys(has).forEach(function(p){
    $(p + 'Salvar').hidden = !owner; $(p + 'Apagar').hidden = !owner || !has[p]; $(p + 'Testar').hidden = !owner && !has[p];
  });
  document.querySelectorAll('#fontes .sh-row, #tComo, #gComo, #mlComo').forEach(function(e){ e.hidden = !owner; });
  $('fontesAdm').hidden = owner;
}
// o estado de um serviço: o texto dentro da linha e o cinza ao lado do nome
function sourceSt(id, msg, ok){
  var el = $(id); el.className = 'ia-st' + (ok === true ? ' ok' : ok === false ? ' erro' : ''); el.textContent = msg;
  renderSources();
}
function inHA(){ if (MODE === 'addon') return true; toast('Só no Home Assistant'); return false; }
// o que o servidor guarda e manda de volta entra no INTEG
function putInteg(name, v){ var n = {}; n[name] = v; INTEG = Object.assign({}, INTEG, n); }
// grava as chaves de um serviço e segue (pronto) com a resposta; o erro fica no estado dele
function saveInteg(st, name, body, isReady){
  var x = {}; x[name] = body;
  fetch('api/integracoes', {method:'PUT', headers:{'Content-Type':'application/json'}, body:JSON.stringify(x)})
    .then(function(r){ return r.json().then(function(j){ return {ok:r.ok, j:j}; }); })
    .then(function(x){ if (x.ok) isReady(x.j[name] || {}); else st(x.j.erro || 'Não consegui salvar. Tente de novo.', false); })
    .catch(function(){ st(noHA(true), false); });
}
function testaInteg(service, who, st, isReady){
  st('Testando com ' + who + '…');
  fetch('api/integracoes/testar', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({servico:service})})
    .then(function(r){ return r.json(); }).then(isReady || function(j){ testou(service, st, j); }).catch(function(){ st(noHA(true), false); });
}
// o que está num campo de chave: '' com os pontinhos (a guardada, que não volta para a tela)
function keyIn(id){ return $(id).value === HIDDEN ? '' : $(id).value.replace(/\s/g, ''); }
// o Salvar e testar e o Testar de um serviço de uma chave só, no campo <p>Key: o vazio com a chave guardada só testa. salva(chave)
function enableKey(p, st, missing, testa, saves){
  $(p + 'Salvar').addEventListener('click', function(){
    if (!inHA()) return;
    var k = keyIn(p + 'Key');
    if (k) saves(k); else if ($(p + 'Key').value === HIDDEN) testa(); else st(missing, false);
  });
  $(p + 'Testar').addEventListener('click', function(){ if (inHA()) testa(); });
}
// os de uma chave só sem mais nada (Google, Brave e Instagram): grava e testa
function writeKey(p, st, name, field, testa){
  return function(k){
    var body = {}; body[field] = k;
    saveInteg(st, name, body, function(){
      putInteg(name, Object.assign({}, (INTEG || {})[name], {tem_chave:true, recusada:''}));
      kept(p + 'Key', true); $(p + 'Apagar').hidden = false; testa();
    });
  };
}
// a loja com o app e a senha (Shopee e AliExpress), nos campos <p>App e <p>Senha. Ligou: ela entra marcada em Mais › Lojas › Online
// (desmarcar lá deixa de buscar)
function enableStore(p, st, name, appField, missingApp, needsPassword, testa){
  $(p + 'Salvar').addEventListener('click', function(){
    if (!inHA()) return;
    var app = $(p + 'App').value.replace(/\s/g, ''), body = {secret:keyIn(p + 'Senha')};
    if (!app){ st(missingApp, false); return; }
    body[appField] = app;
    saveInteg(st, name, body, function(v){
      kept(p + 'Senha', v.tem_senha);
      $(p + 'Apagar').hidden = false;
      putInteg(name, v);
      if (!v.tem_senha){ st(needsPassword, false); return; }
      markInStores([name]);
      testa();
    });
  });
  $(p + 'Testar').addEventListener('click', function(){ if (inHA()) testa(); });
}
// o Apagar de uma chave (e o Desligar do Mercado Livre): só diz que apagou quando o servidor apagou
function enableDelete(id, name, spoken, after){
  $(id).addEventListener('click', function(){
    var x = {}; x[name] = null;
    fetch('api/integracoes', {method:'PUT', headers:{'Content-Type':'application/json'}, body:JSON.stringify(x)})
      .then(function(r){ return read(r, 'Não consegui apagar. Tente de novo.'); })
      .then(function(){ toast(spoken); loadsShopee(true); if (after) after(); }, function(e){ toast(errorMsg(e)); });
  });
}
// O teste de uma chave (o do Salvar e testar). A recusada fica no servidor: o «Com erro» continua ao reabrir o app
function testou(name, st, j){
  if (INTEG && INTEG[name]) putInteg(name, Object.assign({}, INTEG[name], {recusada:j.recusada || ''}));
  st(j.msg || 'Sem resposta.', !!j.ok);
}
// ----- Shopee Afiliados: o App ID aparece; a senha fica só no Home Assistant -----
function shSt(msg, ok){ sourceSt('shSt', msg, ok); }
// abrir a aba duas vezes seguidas (o menu e a aba guardada) não lê de novo: a segunda leitura apagava o que já foi digitado
var INTEG_AT = 0;
export function loadsShopee(force){
  if (MODE === 'addon' && !force && Date.now() - INTEG_AT < 3000){ renderIntegSt(); return; }
  INTEG_AT = Date.now();
  renderWhoTouches(INTEG || {});
  if (MODE !== 'addon'){ READ_SOURCES = true; shSt('No Home Assistant, aqui você liga a loja com as chaves dela.'); alSt('No Home Assistant, aqui você liga a loja com as chaves dela.'); spSt('No Home Assistant, aqui você liga a Amazon, o Google Shopping e o Mercado Livre com a chave do SerpApi.'); gSt('No Home Assistant, aqui você liga o Google Maps com a chave.'); iSt('No Home Assistant, aqui você liga o Instagram com a chave da Meta.'); renderSemantic({sentido:{correria:{msg:'No Home Assistant, aqui você escolhe a IA para reconhecer o mesmo produto nas lojas e ofertas.'}}}); bSt('No Home Assistant, aqui você liga o Brave com a chave.'); return; }
  fetch('api/integracoes', {cache:'no-store'}).then(function(r){ return r.json(); }).then(function(j){
    var sh = j.shopee || {}, g = j.google || {}, ig = j.instagram || {}, br = j.brave || {};
    INTEG = j; READ_SOURCES = true; $('fontesSt').hidden = true; tryHere($('fontesSt'));
    renderWhoTouches(j);
    renderMl(j.ml);
    renderSemantic(j); renderGoodPrice(j);
    kept('bKey', br.tem_chave);
    bSt(br.tem_chave ? 'Ligado.' : 'Desligado.', br.tem_chave ? true : null);
    renderQuota('bCota', br.tem_chave ? br.cota : null, 'buscas');
    pintaTomTom(j.tomtom || {});
    kept('iKey', ig.tem_chave);
    kept('gKey', g.tem_chave); $('gComo').open = !g.tem_chave;
    gSt(g.tem_chave ? 'Ligada: as lojas vêm do OpenStreetMap e do Google Maps.' : 'Desligada: as lojas vêm só do OpenStreetMap.', g.tem_chave ? true : null);
    renderGoogleLimits(g.tem_chave ? g.limites : null);
    renderExit(g);
    $('shApp').value = sh.app_id || '';
    kept('shSenha', sh.tem_senha);
    var al = j.aliexpress || {};
    $('alApp').value = al.app_key || '';
    kept('alSenha', al.tem_senha);
    var sp = j.serpapi || {};
    kept('spKey', sp.tem_chave);
    $('spOpts').hidden = !sp.tem_chave;
    $('spAmazon').checked = sp.amazon !== false;
    $('spShopping').checked = sp.shopping !== false;
    $('spMl').checked = sp.ml !== false;
    renderIntegSt();
    sortSources(); if (CFG_Q) applySearchCfg();
  }).catch(function(e){ $('fontesSt').hidden = false; $('fontesSt').textContent = noResponseTxt(e); tryHere($('fontesSt'), 'integ'); });
}
// o que o Instagram e a Shopee trazem, só quando acontece: o Instagram precisa da IA e dos folhetos (Mais › Configurações › Opções);
// a Shopee precisa da aba Online e, sem a API, da IA com a Shopee marcada na aba Online de Mais › Lojas
export var INTEG = null;
var API_ON_SCREEN = '';
export function renderIntegSt(){
  if (!INTEG) return;
  renderIntegrationQuotas();
  var api = Object.keys(MKT_API).filter(viaApi).join();
  if (api !== API_ON_SCREEN){ API_ON_SCREEN = api; renderStores(); }  // A chave que entrou ou saiu muda de onde vem o preço, nas Lojas
  var sh = INTEG.shopee || {}, ig = INTEG.instagram || {}, online = state.categorias.indexOf('online') >= 0, shOn = state.online.marketplaces.indexOf('shopee') >= 0;
  iSt(ig.tem_chave ? 'Ligado' + (ig.usuario ? ' com a conta @' + ig.usuario : '') + (iaOn() && state.opcoes.folhetos ? ': os encartes postados pelas lojas entram na busca.' : '.') : 'Desligado.', ig.tem_chave ? true : null);
  // Como o AliExpress, a Shopee pela API só marcada em Mais › Lojas › Online (desmarcada, nenhuma consulta)
  shSt(sh.app_id && sh.tem_senha ? (!online ? 'Ligada. Para os preços, marque Online em Configurações › Casa.' : shOn ? 'Ligada. Os preços da Shopee vêm direto da Shopee.' : 'Ligada, mas a Shopee está desmarcada em Mais › Lojas › Online.')
    : online && iaOn() && shOn ? 'Desligada: a Shopee entra pela busca com IA.' : 'Desligada.', sh.app_id && sh.tem_senha ? (online && shOn ? true : null) : null);
  var al = INTEG.aliexpress || {}, alOn = state.online.marketplaces.indexOf('aliexpress') >= 0;
  alSt(al.app_key && al.tem_senha ? (!online ? 'Ligado. Para os preços, marque Online em Configurações › Casa.' : alOn ? 'Ligado. Os preços do AliExpress vêm direto do AliExpress.' : 'Ligado, mas o AliExpress está desmarcado em Mais › Lojas › Online.')
    : online && iaOn() && alOn ? 'Desligado: o AliExpress entra pela busca com IA.' : 'Desligado.', al.app_key && al.tem_senha ? (online && alOn ? true : null) : null);
  // A Amazon e o Mercado Livre precisam da aba Online e de estar marcados em Mais › Lojas › Online; o Google Shopping traz também as lojas do
  // bairro. O texto diz de onde vêm os preços agora, e não só o que está marcado aqui
  var sp = INTEG.serpapi || {}, mk = state.online.marketplaces, spAm = sp.amazon !== false, spSh = sp.shopping !== false, spMl = sp.ml !== false;
  var spComing = [], spOutside = [];
  function ofMkt(yes, id, name){ if (yes) (online && mk.indexOf(id) >= 0 ? spComing : spOutside).push(name); }
  ofMkt(spAm, 'amazon', 'a Amazon'); if (spSh) spComing.push('o Google Shopping'); ofMkt(spMl, 'mercadolivre', 'o Mercado Livre');
  function stripArticle(l){ return joinWithAnd(l.map(function(x){ return x.slice(2); })); }
  var viaAI = online && iaOn() ? [['amazon', 'a Amazon'], ['mercadolivre', 'o Mercado Livre']].filter(function(x){ return mk.indexOf(x[0]) >= 0; }).map(function(x){ return x[1]; }) : [];
  var spMsg = !sp.tem_chave ? (viaAI.length ? 'Desligado: ' + joinWithAnd(viaAI) + (viaAI.length > 1 ? ' entram' : ' entra') + ' pela busca com IA.' : 'Desligado.')
    : spComing.length ? 'Ligado: ' + stripArticle(spComing) + '.'
    : !spOutside.length ? 'Ligado, mas nenhuma busca está marcada abaixo.'
    : !online ? 'Ligado. Para os preços, marque Online em Configurações › Casa.'
    : 'Ligado. Para os preços, marque ' + joinWithAnd(spOutside) + ' em Mais › Lojas › Online.';
  spSt(spMsg, sp.tem_chave && spComing.length ? true : null);
  renderQuota('spCota', sp.tem_chave && sp.cota && sp.cota.mes ? {usadas:sp.cota.usadas || 0, limite:sp.cota.mes, restam:sp.cota.restam} : null, 'buscas');
  // A recusada no último teste, até passar em outro ou mudar
  [['shopee', shSt], ['aliexpress', alSt], ['serpapi', spSt], ['tomtom', tSt], ['google', gSt], ['brave', bSt], ['instagram', iSt], ['ml', mlSt]].forEach(function(x){
    var r = (INTEG[x[0]] || {}).recusada; if (r) x[1](r, false);
  });
}
function testaShopee(){ testaInteg('shopee', 'a Shopee', shSt); }
enableStore('sh', shSt, 'shopee', 'app_id', 'Escreva o App ID.', 'Falta a senha.', testaShopee);
// ----- AliExpress Afiliados: como a Shopee; o App Secret fica só no Home Assistant -----
function alSt(msg, ok){ sourceSt('alSt', msg, ok); }
function testaAli(){ testaInteg('aliexpress', 'o AliExpress', alSt); }
enableStore('al', alSt, 'aliexpress', 'app_key', 'Escreva o App Key.', 'Falta o App Secret.', testaAli);
enableDelete('alApagar', 'aliexpress', 'Chaves do AliExpress apagadas');
// ----- SerpApi: preços da Amazon Brasil e do Google Shopping pela API, sem IA -----
function spSt(msg, ok){ sourceSt('spSt', msg, ok); }
function testaSerp(){
  testaInteg('serpapi', 'o SerpApi', spSt, function(j){
    if (j.cota && INTEG){ putInteg('serpapi', Object.assign({}, INTEG.serpapi, {cota:j.cota})); renderIntegrationQuotas(); }
    spSt(j.msg || 'Sem resposta.', !!j.ok);
  });
}
function serpOpts(){ return {amazon:$('spAmazon').checked, shopping:$('spShopping').checked, ml:$('spMl').checked}; }
// ligou aqui: a Amazon e o Mercado Livre entram marcados em Mais › Lojas › Online, como a Shopee (desmarcar lá deixa de buscar)
function markInStores(whichOnes){
  var stillMissing = whichOnes.filter(function(m){ return state.online.marketplaces.indexOf(m) < 0; });
  if (stillMissing.length){ stillMissing.forEach(function(m){ marketBrand(m, true); }); save(false); everything(); }
}
function saveSerpOpts(e){
  if (MODE !== 'addon') return;
  var which = {spAmazon:'amazon', spMl:'mercadolivre'}[e.target.id];
  saveInteg(spSt, 'serpapi', serpOpts(), function(v){
    putInteg('serpapi', v);
    if (which && e.target.checked) markInStores([which]);
    renderIntegSt();
  });
}
enableKey('sp', spSt, 'Cole a chave do SerpApi.', testaSerp, function(k){
  var newOne = !(INTEG && INTEG.serpapi && INTEG.serpapi.tem_chave);  // trocar a chave não remarca o que a pessoa desmarcou nas Lojas
  saveInteg(spSt, 'serpapi', Object.assign({key:k}, serpOpts()), function(v){
    kept('spKey', true); $('spApagar').hidden = false; $('spOpts').hidden = false;
    putInteg('serpapi', v);
    if (newOne) markInStores([v.amazon !== false && 'amazon', v.ml !== false && 'mercadolivre'].filter(Boolean));
    testaSerp();
  });
});
$('spAmazon').addEventListener('change', saveSerpOpts);
$('spShopping').addEventListener('change', saveSerpOpts);
$('spMl').addEventListener('change', saveSerpOpts);
enableDelete('spApagar', 'serpapi', 'Chave do SerpApi apagada');
// ----- Limites das integrações nos Gráficos (padrão de barras do CorrerIA) e faixa colorida nos cartões -----
function remainingTxt(n){ return (n === 1 ? 'resta ' : 'restam ') + n.toLocaleString('pt-BR'); }
export function hasQuotas(){ return !!INTEG && ['serpapi', 'brave', 'tomtom', 'google'].some(function(k){ return (INTEG[k] || {}).tem_chave; }); }
// so: sozinho na última linha de dois
export function quotasChartHtml(so){
  if (!hasQuotas()) return '';
  var rows = [], sp = INTEG.serpapi || {}, br = INTEG.brave || {}, g = INTEG.google || {};
  if (sp.tem_chave){
    var sc = sp.cota;
    if (sc && sc.mes){
      var su = Number(sc.usadas) || 0, sl = Number(sc.mes), sr = Number(sc.restam) || 0;
      var spct = Math.min(100, Math.round((su * 100) / Math.max(1, sl)));
      rows.push({nome:'SerpApi', val:su.toLocaleString('pt-BR') + '/' + sl.toLocaleString('pt-BR'), pct:spct, sub:remainingTxt(sr) + (sr === 1 ? ' busca' : ' buscas') + ' no mês', alerta:spct >= 80 || sr === 0});
    } else {
      rows.push({nome:'SerpApi', val:'Ligado', pct:0, sub:'Para ver o limite, toque em Testar no SerpApi, em Configurações › Integrações › Mais fontes de preço.', alerta:false});
    }
  }
  if (br.tem_chave){
    var bc = br.cota || {}, bu = Number(bc.usadas) || 0, bl = Number(bc.limite) || 0, brr = Number(bc.restam) || 0;
    if (bl){
      var bpct = Math.min(100, Math.round((bu * 100) / bl));
      rows.push({nome:'Brave Search', val:bu.toLocaleString('pt-BR') + '/' + bl.toLocaleString('pt-BR'), pct:bpct, sub:remainingTxt(brr) + (brr === 1 ? ' busca' : ' buscas') + ' no mês', alerta:bpct >= 80 || brr === 0});
    } else rows.push({nome:'Brave Search', val:bu.toLocaleString('pt-BR'), pct:0, sub:'buscas feitas neste mês', alerta:false});  // o plano com crédito não tem limite de buscas
  }
  var tt = INTEG.tomtom || {};
  if (tt.tem_chave && tt.cota){
    var tpct = Math.max.apply(null, [0].concat(arr(tt.limites).map(function(x){ return Math.min(100, Math.round(x.usadas * 100 / x.limite)); })));
    rows.push({nome:'TomTom', val:tt.cota.usadas.toLocaleString('pt-BR') + '/' + tt.cota.limite.toLocaleString('pt-BR'), pct:tpct, sub:remainingTxt(tt.cota.restam) + (tt.cota.restam === 1 ? ' consulta' : ' consultas') + ' no mês', alerta:tpct >= 80});
  }
  if (g.tem_chave){
    var gu = Number((g.cota || {}).usadas) || 0, gp = Math.max.apply(null, [0].concat(arr(g.limites).map(function(x){ return Math.min(100, Math.round(x.usadas * 100 / x.limite)); })));
    rows.push({nome:'Google Maps', val:gu.toLocaleString('pt-BR'), pct:gp, sub:'consultas feitas neste mês', alerta:gp >= 80});
  }
  rows.sort(function(a, b){ return b.pct - a.pct; });
  var nAl = rows.filter(function(x){ return x.alerta; }).length;
  var summary = nAl ? (nAl + ' perto do limite') : (rows.length + (rows.length === 1 ? ' integração configurada' : ' integrações configuradas'));
  return html`<section class="panel g-bloco${so ? ' so' : ''}" id="gr-cotas" data-g="cotas" aria-labelledby="gr-cotas-h"><div class="sec-head"><h2 id="gr-cotas-h"><span class="h-ic" aria-hidden="true"><svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.GAUGE)}</svg></span>Limites das integrações</h2></div><p
    class="g-frase s-${nAl ? 'ruim' : 'neutro'}">${summary} neste mês.</p><ul
    class="vis-bar">${rows.map(function(x){
      return html`<li class=${x.alerta ? 'atrasado' : nothing}><div class="vis-b-l"><span>${x.nome}</span><b>${x.val}</b></div><span
        class="vis-b-t"><i style="width:${x.pct}%"></i></span><small>${x.sub}</small></li>`;
    })}</ul></section>`;
}
function renderIntegrationQuotas(){
  if (GR && $('grCorpo')) renderCharts();
}
// a barra do que já se usou de um limite
export function cotaBarra(name, c, unit){
  var u = Math.max(0, Number(c.usadas) || 0), lim = Math.max(1, Number(c.limite)), r = Math.max(0, Number(c.restam) || 0), pct = Math.min(100, Math.round((u * 100) / lim));
  return html`<div class="api-cota${pct >= 90 || r === 0 ? ' erro' : pct >= 70 ? ' aviso' : ''}"><div class="api-cota-top"><span class="api-cota-k">${name}</span><b class="api-cota-v">${
    u.toLocaleString('pt-BR')} de ${lim.toLocaleString('pt-BR')}${unit ? ' ' + unit : ''}</b><span class="api-cota-r">${remainingTxt(r)}</span></div><div
    class="api-cota-bar" aria-hidden="true"><i style="width:${pct}%"></i></div></div>`;
}
function renderQuota(id, c, unit){
  var el = $(id);
  if (!el) return;
  if (!c || (!c.limite && !c.usadas)){ el.hidden = true; draw(nothing, el); return; }
  el.hidden = false;
  var u = Math.max(0, Number(c.usadas) || 0);
  if (c.limite) draw(cotaBarra('Usado neste mês', c, unit), el);
  else {
    draw(html`<div class="api-cota"><div class="api-cota-top"><span class="api-cota-k">Usado neste mês</span><b class="api-cota-v">${
      u.toLocaleString('pt-BR')} ${u === 1 ? unit.replace(/s$/, '') : unit}</b><span class="api-cota-r">pelo EconomIA</span></div></div>`, el);
  }
}
function bSt(msg, ok){ sourceSt('bSt', msg, ok); }
// o teste que traz a cota do mês
function testaComCota(service, who, st, id, unit){
  testaInteg(service, who, st, function(j){
    testou(service, st, j);
    if (!j.cota) return;
    renderQuota(id, j.cota, unit);
    if (INTEG){ INTEG[service] = Object.assign({}, INTEG[service], {tem_chave:true, cota:j.cota}); renderIntegrationQuotas(); }
  });
}
function testaBrave(){ testaComCota('brave', 'o Brave', bSt, 'bCota', 'buscas'); }
enableKey('b', bSt, 'Cole a chave do Brave.', testaBrave, writeKey('b', bSt, 'brave', 'key', testaBrave));
enableDelete('bApagar', 'brave', 'Chave do Brave apagada');
// ----- Mercado Livre: previsor de categorias, com o app de desenvolvedor da pessoa -----
function mlSt(msg, ok){ sourceSt('mlSt', msg, ok); }
function renderMl(ml, msg){
  ml = ml || {};
  var owner = manages();
  $('h-ml').closest('.fonte').hidden = !ml.app_id;  // O Mercado Livre recusa os cadastros novos; quem já tem continua
  $('mlApp').value = ml.app_id || ''; kept('mlSenha', !!ml.tem_senha); $('mlUrl').value = ml.url_retorno || '';
  $('mlApagar').hidden = !ml.app_id || !owner;
  var a = $('mlAutorizar'); a.hidden = !ml.autorizar || !owner; a.href = ml.autorizar || '#'; a.textContent = ml.conectado ? 'Autorizar de novo' : 'Autorizar no Mercado Livre';
  $('mlPasso2').hidden = !ml.autorizar || !!ml.conectado || !owner;
  if (msg) mlSt(msg[0], msg[1]);
  else mlSt(ml.conectado ? (ml.erro ? ml.erro : 'Conectado: a categoria confere os produtos achados.') : ml.app_id && ml.tem_senha ? 'Falta autorizar' + (owner ? ': toque em Autorizar no Mercado Livre.' : '.') : 'Desligado.', ml.conectado ? !ml.erro : ml.app_id ? false : null);
}
function testaMl(){ testaInteg('ml', 'o Mercado Livre', mlSt); }
$('mlSalvar').addEventListener('click', function(){
  if (!inHA()) return;
  var app = $('mlApp').value.replace(/\D/g, ''), url = $('mlUrl').value.trim();
  if (!app){ mlSt('Escreva o App ID.', false); return; }
  if (!/^https:\/\//.test(url)){ mlSt('A URL de retorno começa com https:// e é a mesma do app no Mercado Livre.', false); return; }
  saveInteg(mlSt, 'ml', {app_id:app, secret:keyIn('mlSenha'), url_retorno:url}, function(ml){
    renderMl(ml, !ml.tem_senha ? ['Falta a chave secreta.', false] : ml.conectado ? ['Salvo. Continua conectado.', true] : ['Salvo. Agora toque em Autorizar no Mercado Livre.', null]);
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
    }).catch(function(){ mlSt(noHA(true), false); });
});
$('mlTestar').addEventListener('click', function(){ if (inHA()) testaMl(); });
enableDelete('mlApagar', 'ml', 'Mercado Livre desligado');
// ----- Instagram: chave da Meta para ler os encartes que as lojas postam -----
function iSt(msg, ok){ sourceSt('iSt', msg, ok); }
function testaInsta(){ testaInteg('instagram', 'o Instagram', iSt); }
enableKey('i', iSt, 'Cole a chave de acesso da Meta.', testaInsta, writeKey('i', iSt, 'instagram', 'token', testaInsta));
enableDelete('iApagar', 'instagram', 'Chave do Instagram apagada');
// ----- Google Places: chave opcional para achar as lojas perto de casa -----
function gSt(msg, ok){ sourceSt('gSt', msg, ok); }
function testaGoogle(){
  testaInteg('google', 'o Google', gSt, function(j){
    testou('google', gSt, j);
    if (j.limites && INTEG){ INTEG.google = Object.assign({}, INTEG.google, {tem_chave:true, cota:j.cota, limites:j.limites}); renderExit(INTEG.google); renderIntegrationQuotas(); }
  });
}
enableKey('g', gSt, 'Cole a chave do Google.', testaGoogle, writeKey('g', gSt, 'google', 'key', testaGoogle));
enableDelete('gApagar', 'google', 'Chave do Google apagada', loadsRoutes);
// ----- TomTom: o caminho de carro com o trânsito, sem o Google -----
function tSt(msg, ok){ sourceSt('tSt', msg, ok); }
function pintaTomTom(t){
  kept('tKey', t.tem_chave); $('tComo').open = !t.tem_chave;
  tSt(t.tem_chave ? 'Ligado: o tempo de carro vem do TomTom.' : 'Desligado.', t.tem_chave ? true : null);
  renderTomTomLimits(t.tem_chave ? t.limites : null);
  $('tSair').hidden = !t.tem_chave;
  $('opSairT').checked = state.repor.sair;
}
function testaTomTom(){
  testaInteg('tomtom', 'o TomTom', tSt, function(j){
    testou('tomtom', tSt, j);
    if (j.limites && INTEG){ INTEG.tomtom = Object.assign({}, INTEG.tomtom, {tem_chave:true, cota:j.cota, limites:j.limites}); renderTomTomLimits(j.limites); renderIntegrationQuotas(); }
  });
  $('tSair').hidden = false;
  loadsRoutes();
}
enableKey('t', tSt, 'Cole a chave do TomTom.', testaTomTom, writeKey('t', tSt, 'tomtom', 'key', testaTomTom));
enableDelete('tApagar', 'tomtom', 'Chave do TomTom apagada', loadsRoutes);
// A Hora de sair do CronologIA: com a chave do TomTom ou a do Google; na do Google, ligada, as consultas do mês
function renderExit(g){
  $('gSair').hidden = !g.tem_chave;
  $('opSair').checked = $('opSairT').checked = state.repor.sair;
  renderGoogleLimits(g.tem_chave ? g.limites : null);
}
['opSair', 'opSairT'].forEach(function(id){
  $(id).addEventListener('change', function(){
    state.repor.sair = this.checked;
    save('Hora de sair do CronologIA' + (this.checked ? ': ligado' : ': desligado'));
    renderExit((INTEG && INTEG.google) || {});
  });
});
// ----- «Esse preço está bom?» -----: a IA de pesquisar na internet, com o Usar IA; o cartão e a chave saíram. PB_ON (o botão nas ofertas) vem do
// servidor (o preco_bom.modo do api/integracoes)
export var PB_ON = false, PB = {}, PB_ASKS = {};
// ligar ou desligar o Usar IA ou o Usar com o CorrerIA muda o Para reconhecer o mesmo produto e o botão do preço: lê de novo só eles
export function reloadsGemini(){
  if (MODE !== 'addon') return;
  fetch('api/integracoes', {cache:'no-store'}).then(function(r){ return r.json(); }).then(function(j){ renderSemantic(j); renderGoodPrice(j); }).catch(function(){});
}
export function renderGoodPrice(j){
  PB_ON = !!((j && j.preco_bom) || {}).modo;
  if (D) renderDeals();
}
export function goodPrice(id){
  if (PB_ASKS[id]) return;
  PB_ASKS[id] = true; delete PB[id]; renderDeals();
  fetch('api/preco-bom', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({id:id})})
    .then(function(r){ return r.json(); })
    .then(function(j){ PB[id] = j; }, function(e){ PB[id] = {ok:false, msg:errorMsg(e)}; })
    .then(function(){ delete PB_ASKS[id]; renderDeals(); });
}
enableDelete('shApagar', 'shopee', 'Chaves da Shopee apagadas');

// ----- Versões anteriores: as 3 cópias mais recentes do config.json -----
export function storeVersion(reason){
  if (MODE !== 'addon') return Promise.resolve();
  return fetch('api/versoes/guardar', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({motivo:reason})}).then(function(r){
    // Antes de importar, o servidor confere se a pessoa administra o Home Assistant; a recusa dele para a importação
    return r.status !== 403 && r.status !== 503 ? null : r.json().catch(function(){ return {}; }).then(function(j){ if (j.codigo === 'so_adm') throw new Error(j.erro); });
  }, function(){});
}
