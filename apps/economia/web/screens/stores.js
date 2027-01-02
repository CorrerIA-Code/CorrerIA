/* As lojas. */
import { noHA, toast } from "../api/server.js";
import { shortWhen } from "../components/ai-usage.js";
import { comma } from "../components/custom-field.js";
import { markTabs } from "../components/folds.js";
import { IC_PICK, icPick } from "../components/icons.js";
import { T_IC, onOpen, bIc, groupIcons } from "../components/title-icons.js";
import { DLG, openDialog, closeDialog, photoJn } from "../components/window.js";
import { $, toggles, arr, strip } from "../core/boot.js";
import { everything } from "../core/navigation.js";
import { isTracking, save } from "../core/save.js";
import { SUBS, D, FLYERS, G, MKT, MODE, state, indexes, setD, setSample, ui } from "../core/state.js";
import { saveUI } from "../core/theme.js";
import { cuts, brDate, km, norm } from "../helpers/format.js";
import { marketBrand, radiusOf, setFollows } from "../helpers/offers.js";
import { hasNotHere, notHereButton, openNotHere } from "./not-here.js";
import { DISCOUNT_NAME, discountKey, discountOf, discountName, pctTxt } from "../helpers/price-math.js";
import * as icons from "../shared/icon-set.js";
import { draw, desenhoSvg, asText, html, doMerge, keyedRow, keyedRows, live, chunks, valorVivo } from "../shared/lit.js";
import { hasAll } from "./ai-memory.js";
import { BEN_BATCH, CLUB_OPEN, CLUB_SEARCH, SVG_CLUB, subscriptionHtml, benefitsHtml, searchBenefits, clubHtml, scheduleOf, storeName, setLOVED } from "./benefits.js";
import { choicesHtml } from "./compare.js";
import { INTEG } from "./integrations.js";
import { closedTop, setSELLUNDO, toastUndo } from "./list.js";
import { IC_L, didNotReply } from "./lists.js";
import { actionsButton, nothingFound, regional } from "./offers.js";
import { noSearchPrices } from "./restock.js";
import { setRouteView } from "./route.js";
import { zipAddress, mask } from "./settings-house.js";
import { iaOn } from "./settings-options.js";
import { openSection } from "./speak.js";
import { NAME } from "../shared/text-sizes.js";

// O Testar agora achou de onde tirar o preço (site, busca direta, páginas, folheto, Instagram ou a IA ligada)
function sourceOk(l){ return howPrice(l) !== 'nenhum'; }
// "Sem preços de": só as que nem o teste achou de onde tirar (as outras trazem preço na próxima busca)
export function noPrices(c){ return noSearchPrices(c).filter(function(l){ return !sourceOk(l); }); }
// o nome começa pelo outro em palavras inteiras: «Extra Centro» é da Extra; «Extrabom», não
function beginsWith(whole, start){ return (norm(whole) + ' ').indexOf(norm(start) + ' ') === 0; }
// a loja posta à mão que é esta: a de nome igual. Sem ela, a que só começa por ele («Extra Centro» da Extra), se não há na lista outra loja com esse nome inteiro
function putByHand(name, rows){
  var full = function(a){ return norm(String(a.nome || '').split(',')[0]); }, all = Object.keys(G).map(function(id){ return norm(G[id].nome); });
  return rows.filter(function(a){ return full(a) === norm(name); })[0] ||
    rows.filter(function(a){ return beginsWith(a.nome, name) && !twoFormats(a.nome, name) && all.indexOf(full(a)) < 0; })[0];
}
// «Mercado Sol» e «Mercado Sol Atacado» são duas lojas (o two_formats do servidor)
function twoFormats(a, b){
  var wholesale = /\b(atacad|atacarejo)/, retail = /\b((super|mini|hiper)?mercados?|mercearia|farmacias?|drogarias?)\b/, x = norm(a), y = norm(b);
  return wholesale.test(x) !== wholesale.test(y) && retail.test(wholesale.test(x) ? y : x);
}
function siteManual(name){ return putByHand(name, state.lojas.adicionar.filter(function(a){ return a.site; })); }
export function host(u){ return String(u || '').replace(/^https?:\/\//, '').replace(/^www\./, '').split('/')[0]; }
function isInsta(u){ return /(^@|instagram\.com\/)/i.test(String(u || '')); }
function instaOf(l){
  var man = G[l.rede] && siteManual(G[l.rede].nome), u = man && isInsta(man.site) ? man.site : (isInsta(l.social) ? l.social : '');
  var m = String(u).match(/instagram\.com\/([A-Za-z0-9._]+)/i) || String(u).match(/^@([A-Za-z0-9._]+)$/);
  return m ? m[1].replace(/\.$/, '') : '';
}
function instaChip(l){
  var h = instaOf(l);
  return h ? html`<a class="src map-a" href="https://www.instagram.com/${h}/" target="_blank" rel="noopener" aria-label="Abrir o Instagram de ${G[l.rede].nome}"><svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.INSTAGRAM)}</svg>@${h}</a>` : '';
}
export function mktOf(name){
  var n = norm(name);
  if (/magazine luiza/.test(n)) return 'magalu';
  for (var i = 0; i < MKT.length; i++) if (n.indexOf(norm(MKT[i].nome)) >= 0) return MKT[i].id;
  return '';
}
function siteOf(l){
  var man = G[l.rede] && siteManual(G[l.rede].nome);
  if (man && !isInsta(man.site)) return man.site;
  if (l.site) return l.site;
  var mk = G[l.rede] && G[l.rede].cat === 'online' && !regional(l.rede) && mktOf(G[l.rede].nome);
  if (mk) return MKT.filter(function(m){ return m.id === mk; })[0].site;
  var t = l.preco_fonte && l.preco_fonte.site;
  return t ? 'https://' + String(t).replace(/^https?:\/\//, '') : '';
}
function siteChip(l){ return siteTag(siteOf(l), G[l.rede].nome); }
function siteTag(u, name){
  return u ? html`<a class="src map-a" href="${u}" target="_blank" rel="noopener" aria-label="Abrir o site de ${name}"><svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.GLOBE)}</svg>${host(u)}</a>` : '';
}
function siteButton(l){
  return html`<button type="button" class="ghost big ic-btn store-btn" data-site="${l.rede}"><svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.GLOBE)}</svg>${siteOf(l) ? 'Trocar site' : 'Adicionar site'}</button>`;
}
// botão Mapa: abre a loja no Google Maps (pelo lugar do Google, pelas coordenadas ou pelo endereço)
function mapUrl(l, name){
  var q = 'https://www.google.com/maps/search/?api=1&query=';
  if (l.place_id) return q + encodeURIComponent(name) + '&query_place_id=' + encodeURIComponent(l.place_id);
  if (l.lat != null && l.lon != null) return q + l.lat + ',' + l.lon;
  if (l.endereco && /\d/.test(l.endereco)) return q + encodeURIComponent(name + ', ' + l.endereco);
  return '';
}
function mapChip(l, name){
  var u = mapUrl(l, name);
  return u ? html`<a class="src map-a" href="${u}" target="_blank" rel="noopener" aria-label="Abrir ${name} no mapa"><svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.MAP_PIN)}</svg>Mapa</a>`
    : '';  // Sem o «Sem localização» (ao lado do «0,6 km», confundia; o grupo das que não estão no mapa já diz)
}
var isSiteOpen = null, SITE_TYPED = null, INAT_OPEN = {};  // SITE_TYPED: o que se escreve no site da loja (a busca que acaba pinta as lojas de novo)
var STORE_GENERICS = /^(farmacias?|drogarias?|droga|supermercados?|mercados?|mercearia|minimercado|hipermercado|atacadista|atacado|pet|shop|petshop|lojas?|super|hiper|de|do|da|dos|das|e|ltda|me|filial|unidade)$/;
export function storeKey(name){
  var base = String(name || '').split(/\s+[-–|]\s+/)[0];
  var w = norm(base).split(' ').filter(function(x){ return x && !STORE_GENERICS.test(x); });
  return w.join(' ') || norm(base);
}
// Quem tem o preço pela API: a Shopee e o AliExpress, pela de afiliados; a Amazon e o Mercado Livre, pelo SerpApi. Pela chave
// ligada (o servidor diz), e não pelo que a última busca achou: sem achado, a loja dizia «Sem fonte de preço». A chave
// que entrou ou saiu agora já vale
export var VIA_THE_API = [], MKT_API = {shopee:'shopee', aliexpress:'aliexpress', amazon:'amazon', 'mercado livre':'mercadolivre', mercadolivre:'mercadolivre'};
export function setVIAAPI(v) { return (VIA_THE_API = v); }
export function viaApi(name){
  var id = MKT_API[norm(name)], serp = id === 'amazon' || id === 'mercadolivre', j = (INTEG || {})[serp ? 'serpapi' : id];
  return !!id && (!j ? VIA_THE_API.indexOf(id) >= 0 : serp ? !!(j.tem_chave && j[id === 'amazon' ? 'amazon' : 'ml']) : !!j.tem_senha);
}
// o teste de preço da loja (Encontrar lojas, Testar agora) com o que está ligado agora: o que veio da IA ou da API vem de quem
// está ligada, ou de lugar nenhum
function rowName(l){ return /^mkt:/.test(l.rede) ? l.rede.slice(4) : (G[l.rede] || {}).nome; }
function howPrice(l){
  var c = (l.preco_fonte || {}).como || 'nenhum';
  return c !== 'ia' && c !== 'api' ? c : viaApi(rowName(l)) ? 'api' : iaOn() ? 'ia' : 'nenhum';
}
function onlineSource(name){
  if (viaApi(name)) return html`<span class="chip seal">Preço direto da loja</span>`;
  return iaOn() ? html`<span class="chip">Preço pela busca da IA</span>` : html`<span class="chip warn">Sem fonte de preço</span>`;
}
// mesma regra do selo: "Sem fonte de preço" (teste sem fonte, ou só com IA e a IA desligada) e "Sem preços"
var ONLY_UNSOURCED = !!ui.soSemFonte, STORE_TERM = '';
function noSource(c, l, web){
  // O mercado da região que entrega sem a entrega confirmada (pelo site ou por você) ainda não tem de onde tirar o preço
  if (c.id === 'online' && regional(l.rede) && l.entrega && !l.entrega.atende && !simDelivery(l.rede) && !l.preco_fonte) return true;
  if (l.preco_fonte) return !sourceOk(l);
  if (web) return !iaOn() && !viaApi(G[l.rede].nome);
  return noPrices(c).indexOf(l) >= 0;
}
function countWithoutSource(cats){
  var n = 0;
  cats.forEach(function(c){
    var names = [];
    arr(c.lojas).forEach(function(l){
      if (!G[l.rede] || !isTracking(l.rede)) return;
      var web = c.id === 'online' && !regional(l.rede);
      names.push(norm(G[l.rede].nome));
      if (noSource(c, l, web)) n++;
    });
    if (c.id === 'online') state.online.marketplaces.forEach(function(id){
      var m = MKT.filter(function(x){ return x.id === id; })[0], f = m && (c.fontes_mkt || {})[id];
      if (!m || names.some(function(x){ return x.indexOf(norm(m.nome)) === 0; })) return;
      if (f ? !sourceOk({rede:'mkt:' + id, preco_fonte:f}) : !iaOn() && !viaApi(m.nome)) n++;
    });
  });
  return n;
}
function storeKinds(){  // os tipos ligados em Configurações › Casa › Onde
  return D.categorias.filter(function(c){ return state.categorias.indexOf(c.id) >= 0; });
}
const flyerNames = () => FLYERS.sites.map(s => s.nome).join(', ').replace(/, (?=[^,]*$)/, ' e ');
// os sites de folhetos e, quando faz duas semanas que nenhum chega, o que a pessoa pode fazer (o none_since, no servidor)
export function renderFlyers(){
  draw(html`${chunks(FLYERS.sites.map((s, i) => html`${i ? (i === FLYERS.sites.length - 1 ? ' e ' : ', ') : ''}<a class="site" href=${s.site} target="_blank" rel="noopener noreferrer">${s.nome}</a>`))}, lidos uma vez pela IA.`, $('flyerSites'));
  $('flyerNames').textContent = flyerNames();
  [['flyersNone', ''], ['option-flyers-none', ', em Mais › Lojas']].forEach(([id, where]) => {
    $(id).hidden = !FLYERS.sem_desde || !state.opcoes.folhetos;
    $(id).textContent = FLYERS.sem_desde ? `Nenhum folheto chega desde ${FLYERS.sem_desde.split('-').reverse().join('/')}. Se a loja mostra o encarte no site dela, toque em Adicionar site, na loja${where}, e cole o endereço da página.` : '';
  });
}
export function renderStores(){
  renderFlyers();
  var active = storeKinds();
  // abas por tipo de loja; procurando pelo nome, vale a lista inteira
  var tab = active.some(function(c){ return c.id === ui.lojasAba; }) ? ui.lojasAba : (active[0] || {}).id;
  draw(chunks(active.map(function(c){ var p = IC_PICK[c.id]; return html`<button type="button" role="tab" data-loja-aba="${c.id}" aria-selected="${c.id === tab && !STORE_TERM}">${p ? html`<svg viewBox="0 0 24 24" aria-hidden="true">${p}</svg>` : ''}<span>${c.nome}</span></button>`; })), $('stores-tabs'));
  $('stores-tabs').hidden = active.length < 2; markTabs();
  var allActive = active;
  if (!STORE_TERM) active = active.filter(function(c){ return c.id === tab; });
  $('stores-cats').classList.toggle('with-tabs', !STORE_TERM && allActive.length > 1);  // a aba já diz o tipo
  // As opções de mercados que entregam ficam em Configurações › Casa › Onde (renderProfile) loja sem localização conta como online: sai da aba dela e
  // aparece em Online
  var noLocation = function(l){ return l.distancia_km == null && !mapUrl(l, G[l.rede] ? G[l.rede].nome : ''); };
  var allInactive = [];  // As inativas de todos os grupos da aba, juntas numa só, no fim
  var group = function(c, mode){
    var phys = c.id !== 'online';
    var dist = function(l){ return l.distancia_km == null ? 99 : l.distancia_km; };
    var ord = arr(c.lojas).toSorted(function(a, b){ return dist(a) - dist(b); });
    if (phys) ord = ord.filter(function(l){ return mode === 'semLocal' ? noLocation(l) : !noLocation(l); });
    if (c.id === 'online'){
      var physical = {};
      // só a loja do raio da casa (a do bairro) esconde o mesmo mercado em Online; a de longe, não
      D.categorias.forEach(function(k){ if (k.id !== 'online') arr(k.lojas).forEach(function(l){ if (G[l.rede] && (l.distancia_km == null || l.distancia_km <= state.raio_km)) physical[storeKey(G[l.rede].nome)] = 1; }); });
      ord = ord.filter(function(l){ return !(regional(l.rede) && physical[storeKey(G[l.rede].nome)]); });
    }
    var active = ord.map(function(l){ return isTracking(l.rede); });
    var used = {};
    var manualOf = function(name){
      for (var i = 0; i < state.lojas.adicionar.length; i++){
        var a = state.lojas.adicionar[i];
        if (a.categoria === c.id && norm(a.nome).split(',')[0] && (beginsWith(name, a.nome) || beginsWith(a.nome, name))) return i;
      }
      return -1;
    };
    var noF = [], nameOk = [];
    var rows = ord.map(function(l){
      var on = isTracking(l.rede), far = l.distancia_km > radiusOf(l.rede), mi = manualOf(G[l.rede].nome), web = c.id === 'online' && !regional(l.rede);
      if (mi >= 0) used[mi] = true;
      noF.push(noSource(c, l, web)); nameOk.push(!STORE_TERM || hasAll(norm(G[l.rede].nome), STORE_TERM));
      // Desmarcada, a loja não diz nada; a caixa já diz
      var txt = far ? (on ? 'Mais longe, mas você acompanha' : 'Mais longe que ' + comma(radiusOf(l.rede)) + ' km') : (on ? scheduleOf(l) : '');
      return keyedRow(l.rede, html`<li class="row has-track${on ? '' : ' out'}"><label
        class="track"><input type="checkbox" class="circle" data-rede="${l.rede}" .checked=${live(!!on)}><span class="r-name">${G[l.rede].nome}</span></label><span
        class="r-val num">${web ? '' : km(l.distancia_km)}</span><span
        class="r-sub">${
        // Em ordem: o horário e o endereço, os links, de onde vem o preço, o clube, os recolhidos e os botões
        txt ? html`<span class="r-l">${txt}</span>` : ''}${l.endereco ? html`<span class="r-l">${l.endereco}</span>` : ''}<span
        class="r-links">${web ? '' : mapChip(l, G[l.rede].nome)}${siteChip(l)}${instaChip(l)}${arr(l.fontes).filter(function(f){ return f !== 'Mapa' && f !== 'Clube' && !(f === 'Site' && siteOf(l)) && !(f === 'Instagram' && instaOf(l)); }).map(function(f){ return html`<span class="src">${f}</span>`; })}${
        l.instagram ? html`<a class="linkbtn" href="${l.instagram}" target="_blank" rel="noopener">Encarte do Instagram${l.instagram_ate ? ' até ' + brDate(l.instagram_ate) : ''}</a>` : ''}</span>${
        c.id === 'online' && regional(l.rede) ? deliveryHtml(l) : ''}${
        l.encarte_auto ? html`<span class="r-l">Encarte lido do site ${host(l.site)}${l.encarte_mais ? ' · há mais páginas que as lidas' : ''}</span>` : ''}${l.folheto ? html`<span class="r-l">Folheto da semana${l.folheto_ate ? ' até ' + brDate(l.folheto_ate) : ''}${l.folheto_lidas ? ' · ' + l.folheto_lidas[0] + ' de ' + l.folheto_lidas[1] + ' páginas lidas' : ''}</span>` : ''}${on ? flyerNotice(G[l.rede].nome) : ''}<span
        class="r-price">${on && changeChip(G[l.rede].nome) || (sourceMissing(l) ? sourceHtml(l, c.id, c, 'falta') : l.preco_fonte ? '' : web ? onlineSource(G[l.rede].nome) : noPriceNotice(c, l))}</span>${
        benefitsHtml(c, l)}${sourceDet(l, c.id, c)}${
        mi >= 0 ? html`<span class="r-l">Adicionada por você</span>` : ''}${storeButtons(c, l, c.id, mi)}</span>${
        isSiteOpen === l.rede ? html`<form class="site-form" novalidate data-site-form="${l.rede}" data-cat="${c.id}"><input class="field" type="url" inputmode="url" .value=${valorVivo(SITE_TYPED === null ? siteOf(l) : SITE_TYPED)} placeholder="Site, página de ofertas ou @ do Instagram" aria-label="Site de ofertas de ${G[l.rede].nome}"><button class="btn" type="submit">Salvar</button><button type="button" class="ghost big" data-site-fecha="1">Cancelar</button></form>` : ''}</li
        >`);
    });
    var manuals = [];
    arr(c.lojas).forEach(function(l){ if (G[l.rede]){ var m2 = manualOf(G[l.rede].nome); if (m2 >= 0) used[m2] = true; } });  // já aparece como loja
    state.lojas.adicionar.forEach(function(a, i){  // cadastrada e ainda sem dados: também sem localização
      if (a.categoria !== c.id || used[i] || mode !== 'semLocal' && phys || (STORE_TERM && !hasAll(norm(a.nome), STORE_TERM))) return;
      // a loja adicionada à mão (e o encarte do site dela) só entra na busca com IA
      manuals.push(keyedRow('add:' + a.nome, html`<li class="row"><span class="r-name">${a.nome}</span><span class="r-sub">${a.endereco ? html`<span>${a.endereco}</span>` : ''}<span>Adicionada por você${!iaOn() ? '' : a.site ? ' · o encarte de ' + asText(host(a.site)) + ' é lido a cada busca' : ' · entra na próxima busca'}</span><span
        class="store-buttons">${discountOfButton(discountKey(a.nome), a.nome)}${removeButton(i)}</span></span></li>`));  // O Desconto também aqui
    });
    var mktOn = [], mktOff = [];
    if (c.id === 'online' && mode !== 'semLocal'){
      // marketplaces escolhidos que a última busca ainda não trouxe: mesma linha do Mercado Livre (Site, App, Testar agora)
      var has = ord.map(function(l){ return norm(G[l.rede].nome); });
      MKT.forEach(function(m){
        if (has.some(function(n){ return n.indexOf(norm(m.nome)) === 0; })) return;
        var on = state.online.marketplaces.indexOf(m.id) >= 0, f = (c.fontes_mkt || {})[m.id], l = {rede:'mkt:' + m.id, preco_fonte:f};
        var sf = f ? !sourceOk(l) : !iaOn() && !viaApi(m.nome);
        if ((ONLY_UNSOURCED && !sf) || (STORE_TERM && !hasAll(norm(m.nome), STORE_TERM))) return;
        (on ? mktOn : mktOff).push(keyedRow('mkt:' + m.id, html`<li class="row has-track${on ? '' : ' out'}"><label class="track"><input type="checkbox" class="circle" data-mkt="${m.id}" .checked=${live(!!on)}><span class="r-name">${m.nome}</span></label><span class="r-val num"></span><span
          class="r-sub">${on ? html`<span>Entrega no seu CEP</span>` : ''}${siteTag(m.site, m.nome)}<span class="src">App</span><span
          class="r-price">${on && changeChip(m.nome) || (sourceMissing(l) ? sourceHtml(l, 'online', null, 'falta') : f ? '' : onlineSource(m.nome))}</span>${benefitsHtml(null, l)}${sourceDet(l, 'online')}${storeButtons(null, l, 'online')}</span></li>`));
      });
    }
    if (ONLY_UNSOURCED || STORE_TERM){  // só as sem fonte de preço (as adicionadas à mão ainda não foram testadas) e/ou só o nome procurado
      var stays = rows.map(function(_, i){ return (!ONLY_UNSOURCED || noF[i]) && nameOk[i]; });
      rows = rows.filter(function(_, i){ return stays[i]; }); active = active.filter(function(_, i){ return stays[i]; });
      ord = ord.filter(function(_, i){ return stays[i]; }); if (ONLY_UNSOURCED) manuals = [];
    }
    allInactive.push.apply(allInactive, rows.filter(function(_, i){ return !active[i]; }).concat(mktOff));
    var reg = ord.map(function(l){ return c.id === 'online' && regional(l.rede); });
    var mk = rows.filter(function(_, i){ return active[i] && !reg[i]; }), rg = rows.filter(function(_, i){ return active[i] && reg[i]; });
    var main = mk.concat(mktOn, manuals);
    // Todas desmarcadas: por que não há preço online e onde marcar (só com a lista inteira à vista)
    var noneFound = c.id === 'online' && !main.length && !state.online.marketplaces.length && !ONLY_UNSOURCED && !STORE_TERM;
    if (!main.length && !rg.length && !noneFound) return '';
    return chunks([main.length || noneFound ? html`<div class="group"><h3>${mode === 'semLocal' ? c.nome + ' sem localização' : c.nome}</h3>${mode === 'semLocal' ? html`<p class="hint">Sem endereço no mapa: contam como online, que entregam.</p>` : ''}${
      noneFound ? html`<p class="hint">Nenhuma loja online está marcada. Abra Inativas e marque as que quiser.</p>` : html`<ul class="rows">${keyedRows(main)}</ul>`}</div>` : '', rg.length ? html`<div class="group"><h3>Mercados da região que entregam</h3><ul class="rows">${keyedRows(rg)}</ul></div>` : '']);
  };
  var content = doMerge(active.map(function(c){ return group(c, 'local'); }));
  if (STORE_TERM || tab === 'online') content = doMerge(content, allActive.filter(function(c){ return c.id !== 'online'; }).map(function(c){ return group(c, 'semLocal'); }));
  // sem a aba Online (a busca ainda não trouxe nada online), as lojas sem localização ficam na aba delas
  else content = doMerge(content, (!allActive.some(function(c){ return c.id === 'online'; })) ? active.map(function(c){ return group(c, 'semLocal'); }) : '');
  var kInat = STORE_TERM ? 'busca' : 'aba:' + tab;
  content = doMerge(content, allInactive.length ? html`<div class="group"><details class="inactive" data-inat="${kInat}" ?open=${live(!!(INAT_OPEN[kInat] || STORE_TERM))}><summary>Inativas (${allInactive.length})</summary><ul class="rows">${keyedRows(allInactive)}</ul></details></div>` : '');
  draw(content || (STORE_TERM ? html`<div class="search-nothing" role="status">${nothingFound('store-search')}</div>` : ONLY_UNSOURCED ? html`<p class="hint">Todas as lojas têm fonte de preço.</p>` : ''), $('stores-cats')); groupIcons($('stores-cats'));
  var nWithout = countWithoutSource(allActive);
  $('n-no-source').textContent = nWithout ? '(' + nWithout + ')' : '';
  $('only-no-source').checked = ONLY_UNSOURCED;
  renderStoreFilters();
  renderStoreKind();
}
// resultado do teste de preço (Encontrar lojas): de onde dá para tirar preço e, passo a passo, o que funcionou
var SOURCE_LABEL = {site:['seal', 'Preço pelo site'], paginas:['seal', 'Preço pelas páginas do site'], ofertas_site:['seal', 'Preço pela página do site'], busca_site:['seal', 'Preço pela busca do site'], folheto:['', 'Folheto da semana'], instagram:['', 'Encarte do Instagram'], instagram_novo:['', 'Tem encarte no Instagram'],
  folheto_novo:['', 'Tem folheto'], api:['seal', 'Preço direto da loja'], ia:['', 'Preço pela busca da IA'], nenhum:['warn', 'Sem fonte de preço']};
var TESTING = null, OPEN_SOURCE = {}, STORE_ACTIONS = {};
function testButton(l, cid){
  if (!/^(farmacias|mercados|petshops|online)$/.test(cid)) return '';
  return html`<button type="button" class="ghost big ic-btn store-btn" data-testar="${l.rede}" data-cat="${cid}" ?disabled=${TESTING}><svg
    viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.ROTATE_CW)}</svg>${TESTING === l.rede ? 'Testando…' : 'Testar agora'}</button>`;
}
function removeButton(i){ return html`<button type="button" class="ghost big risk store-btn rm" data-loja="${i}">${IC_L.lixo}Tirar</button>`; }
// Os botões da loja no padrão do app, juntos no fim da linha (dois por linha no celular): Sou do clube, Benefícios do clube, Testar agora e o site
// de ofertas
function storeButtons(c, l, cid, mi){
  // os benefícios também nas online (Mercado Livre: Meli+; Amazon: Prime; iFood: Clube iFood)
  var f = l.preco_fonte;
  // Sempre, também com os benefícios guardados (procura de novo: eles mudam) e na loja sem clube (pode ter criado um)
  var ben = (!c || /^(farmacias|mercados|petshops|online)$/.test(c.id)) && storeName(l.rede) && iaOn() && CLUB_SEARCH !== l.rede
    ? html`<button type="button" class="ghost big ic-btn store-btn" data-clube-ben="${l.rede}" ?disabled=${CLUB_SEARCH || BEN_BATCH}>${SVG_CLUB}Benefícios</button>` : '';
  var noP = !f && c && c.id !== 'online' && G[l.rede] && !(l.nova && isTracking(l.rede)) && noPrices(c).indexOf(l) >= 0 && !siteManual(G[l.rede].nome);
  var site = (f && (f.como === 'ia' || f.como === 'nenhum') && !(cid === 'online' && !regional(l.rede))) || noP ? siteButton(l) : '';
  var rm = mi >= 0 ? removeButton(mi) : '';
  // À vista, o que esta loja guarda ou pede (o Sou do clube, o desconto que já tem, a entrega, o site de uma sem preços); o resto nas Ações
  var desc = discountButton(l), hasDiscount = !!findStoreDiscount(l), full = function(x){ return !!x; };
  var bs = [c && c.id !== 'online' ? clubHtml(c, l) : subscriptionHtml(storeName(l.rede)), hasDiscount ? desc : '', c && c.id === 'online' && regional(l.rede) ? deliveryButton(l) : '', site].filter(full);
  var notHere = G[l.rede] ? notHereButton(l.rede) : '', hasNone = hasNotHere(l.rede);
  if (hasNone) bs.push(notHere);
  var rest = [hasDiscount ? '' : desc, hasNone ? '' : notHere, ben, testButton(l, cid), rm].filter(full), opened = STORE_ACTIONS[l.rede];
  if (rest.length) bs.push(actionsButton('store-btn', l.rede, opened));
  return chunks([bs.length ? html`<span class="store-buttons" data-choice-grid>${bs}</span>` : '', opened && rest.length ? html`<span class="store-buttons" data-choice-grid>${rest}</span>` : '']);
}
// o Desconto da linha da loja; com um, «Desconto 5%»
var SVG_PCT = html`<svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.PERCENT)}</svg>`;
var SVG_CARD = html`<svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.CREDIT_CARD)}</svg>`;
var DISCOUNT_PCTS = [2, 3, 5, 10];
// o desconto fixo que a casa já pôs nesta loja
function findStoreDiscount(l){
  var mk = MKT.filter(function(m){ return 'mkt:' + m.id === l.rede; })[0];
  return discountOf(G[l.rede] ? l.rede : mk ? discountKey(mk.nome) : '');
}
function discountButton(l){
  var mk = MKT.filter(function(m){ return 'mkt:' + m.id === l.rede; })[0];
  if (G[l.rede]) return discountOfButton(l.rede, G[l.rede].nome);
  return mk ? discountOfButton(discountKey(mk.nome), mk.nome) : '';
}
function discountOfButton(id, name){
  DISCOUNT_NAME[id] = name;
  var d = discountOf(id);
  return html`<button type="button" class="ghost big ic-btn store-btn" data-desc="${id}" aria-pressed="${!!d}" aria-label="${'Desconto fixo em ' + name}">${SVG_PCT}${d ? 'Desconto ' + pctTxt(d.pct) + '%' : 'Desconto'}</button>`;
}
function removeDiscount(rid){ delete state.descontos[rid]; delete state.descontos[discountKey(discountName(rid))]; }
function openDiscount(rid){
  var d = discountOf(rid) || {pct:0, como:''}, name = discountName(rid), other = !!d.pct && DISCOUNT_PCTS.indexOf(d.pct) < 0;
  // Os campos na .window-form (o vão da Nova reposição), as escolhas esticando até a borda do campo
  var content = html`<div class="window-form"><p class="hint">${name}: o desconto que vale sempre, como o do cartão da loja ou um cashback.</p><div
    class="window-field"><span class="window-heading">${SVG_PCT}Desconto</span><div
    class="seg choices" id="discount-pcts" role="group" aria-label="Desconto">${DISCOUNT_PCTS.map(function(n){ return html`<button type="button" data-pct="${n}" aria-pressed="${d.pct === n}">${icPick(T_IC.tag)}<span>${n}%</span></button>`; })}<button
    type="button" data-pct="outro" aria-pressed="${other}">${icPick(T_IC.edit)}<span>Outro</span></button></div><input
    type="hidden" id="discount-pct" value="${d.pct && !other ? d.pct : ''}"><input
    class="field num" id="discount-other" type="text" inputmode="decimal" maxlength="5" autocomplete="off" placeholder="Ex.: 7,5" aria-label="Outro desconto, em %" .value=${valorVivo(other ? pctTxt(d.pct) : '')} ?hidden=${!other}></div><div
    class="window-field"><label class="window-heading" for="discount-how-to">${SVG_CARD}Como</label><input class="field" id="discount-how-to" maxlength="${NAME}" autocomplete="off" placeholder="Ex.: cartão da loja, cashback do app" .value=${valorVivo(d.como || '')} enterkeyhint="done"></div><p
    class="hint" id="discount-error" hidden></p><div
    class="row-form window-actions">${discountOf(rid) ? html`<button type="button" class="ghost big risk" id="discount-remove">${bIc('trash')}Tirar</button>` : ''}<button type="button" class="btn" id="discount-save">${bIc('check')}Salvar</button></div></div>`;
  openDialog('Desconto fixo', 'h-lojas', content, function(e){
    var b = e.target.closest('[data-pct]');
    if (b){
      [].forEach.call($('discount-pcts').querySelectorAll('[data-pct]'), function(x){ x.setAttribute('aria-pressed', String(x === b)); });
      var o = b.dataset.pct === 'outro';
      $('discount-pct').value = o ? '' : b.dataset.pct; $('discount-other').hidden = !o;
      return;
    }
    if (e.target.closest('#discount-save')){ saveDiscount(rid); return; }
    if (e.target.closest('#discount-remove')){ removeDiscount(rid); DLG.foto = null; closeDialog(); save('Sem desconto fixo: ' + name); everything(); }
  }, true);
  DLG.foto = photoJn(); DLG.salvar = function(){ saveDiscount(rid); };
}
function saveDiscount(rid){
  var other = !$('discount-other').hidden, n = Math.round(Number(other ? $('discount-other').value.replace(',', '.') : $('discount-pct').value) * 10) / 10;
  if (!(n >= 0.5 && n <= 50)){ $('discount-error').textContent = 'Escolha o desconto: de 0,5% a 50%.'; $('discount-error').hidden = false; return; }
  removeDiscount(rid); state.descontos[rid] = {pct:n, como:cuts($('discount-how-to').value.trim(), NAME)};
  DLG.foto = null; closeDialog();
  save('Desconto de ' + pctTxt(n) + '% em ' + discountName(rid));
  setRouteView(null); everything();
}
function testaLoja(cid, rid){
  if (MODE !== 'addon'){ toast('No Home Assistant, este botão testa o preço desta loja na hora.'); return; }
  TESTING = rid; OPEN_SOURCE[rid] = true; renderStores();
  var end = function(msg){
    TESTING = null;
    fetch('api/estado', {cache:'no-store'}).then(function(r){ return r.json(); }).then(function(api){
      setLOVED(api.amados || {}); NO_ANSWER = api.sem_resposta || {}; VIA_THE_API = arr(api.pela_api);
      if (api.ofertas && api.ofertas.categorias){ setD(api.ofertas); setSample(false); indexes(); everything(); }
      else renderStores();
      if (msg) toast(msg);
    }).catch(function(){ renderStores(); if (msg) toast(msg); });
  };
  fetch('api/lojas-mapa/testar-loja', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({categoria:cid, rede:rid})})
    .then(function(r){ return r.json().then(function(j){ return {ok:r.ok, j:j}; }); })
    .then(function(x){
      if (!x.ok){ TESTING = null; renderStores(); toast(x.j.msg || 'Não consegui testar agora. Tente de novo.'); return; }
      var waits = function(n){
        fetch('api/lojas-mapa/teste', {cache:'no-store'}).then(function(r){ return r.json(); }).then(function(t){
          if (t.rodando && n < 120){ setTimeout(function(){ waits(n + 1); }, 1500); return; }
          end(t.resumo);
        }).catch(function(){ if (n < 120) setTimeout(function(){ waits(n + 1); }, 3000); else end('Sem resposta do Home Assistant.'); });
      };
      waits(0);
    })
    .catch(function(){ TESTING = null; renderStores(); toast(noHA()); });
}
// parte: 'falta' só o selo (à vista, quando falta fonte); 'det' o resto (o exemplo do teste e a próxima busca)
function sourceHtml(l, cid, c, part){
  var f = l.preco_fonte, how = howPrice(l), labelText = SOURCE_LABEL[how] || SOURCE_LABEL.nenhum;
  // Testada com fonte, mas a última busca foi antes: os preços dela vêm na próxima
  var after = c && sourceOk(l) && noSearchPrices(c).indexOf(l) >= 0;
  var badge = html`<span class="chip ${labelText[0]}">${labelText[1]}</span>`;
  var rest = chunks([f.exemplo ? html`<span class="r-l">ex.: ${priceTogether(f.exemplo)}</span>` : '', after ? html`<span class="r-l">A última busca foi antes deste teste: os preços desta loja vêm na próxima.</span>` : '']);
  return part === 'falta' ? badge : part === 'det' ? rest : chunks([badge, rest]);
}
// O Como foi testado fica junto dos outros recolhidos, antes dos botões da loja, e leva dentro de onde vem o preço (Preço pelo site, pela busca da
// IA, o exemplo); só o que falta (Sem fonte de preço) fica à vista
function sourceMissing(l){ return !!l.preco_fonte && !sourceOk(l); }
function sourceDet(l, cid, c){
  var f = l.preco_fonte; if (!f) return '';
  var info = sourceHtml(l, cid, c, sourceMissing(l) ? 'det' : '');
  if (!info && !arr(f.passos).length) return '';
  return html`<details class="source-detail" ?open=${live(!!(OPEN_SOURCE[l.rede]))} data-fonte="${l.rede}"><summary>Como foi testado${f.em ? ' · ' + asText(shortWhen(f.em)) : ''}</summary><div class="fd-box">${
    info ? html`<p class="source-info">${info}</p>` : ''}${
    arr(f.passos).length ? html`<ul>${arr(f.passos).map(function(t){ return html`<li>${priceTogether(t)}</li>`; })}</ul>` : ''}</div></details>`;
}
export function priceTogether(t){ return String(t).replace(/R\$ (?=\d)/g, 'R$\u00a0'); }  // No celular, o «R$» ficava no fim da linha e o número na de baixo (o Como foi testado e as Novidades da versão)
// Mercado da região: se entrega no CEP (pelo site, ou confirmado por você), com o Como foi testado
export function simDelivery(id){
  var n = G[id] ? storeKey(G[id].nome) : '';
  return !!n && state.online.entrega_sim.some(function(x){ return storeKey(x) === n; });
}
function deliveryHtml(l){
  var e = l.entrega; if (!e) return '';
  var yes = simDelivery(l.rede), k = 'e:' + l.rede;
  var chip = e.atende ? html`<span class="chip seal">Entrega no seu CEP</span>`
    : yes ? ''  // O Entrega aqui marcado já diz
    : e.atende === false ? html`<span class="chip warn">Não entrega no seu CEP</span>`
    : html`<span class="chip warn">Sem preços</span><span>Não sei se entrega no seu CEP</span>`;
  var det = arr(e.passos).length ? html`<details class="source-detail" ?open=${live(!!(OPEN_SOURCE[k]))} data-fonte="${k}"><summary>Como foi testada a entrega${e.em ? ' · ' + asText(shortWhen(e.em)) : ''}</summary><div class="fd-box"><ul>${
    arr(e.passos).map(function(t){ return html`<li>${t}</li>`; })}</ul></div></details>` : '';
  return chunks([chip ? html`<span class="r-price">${chip}</span>` : '', det]);  // O Entrega aqui (marcar ou desmarcar) fica nos botões da loja
}
// Como o Sou do clube: um botão com a caixinha, marcado quando você confirmou que entrega no seu CEP
function deliveryButton(l){
  var e = l.entrega; if (!e || e.atende) return '';
  var yes = simDelivery(l.rede);
  return html`<button type="button" class="ghost big ic-btn store-btn brand-mark" data-entrega="${l.rede}" aria-pressed="${yes}" aria-label="${'Entrega no meu CEP: ' + G[l.rede].nome}">${
    yes ? html`<svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.SQUARE_CHECK)}</svg>` : html`<svg viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.SQUARE)}</svg>`}Entrega aqui</button>`;
}
// A que não respondeu nas duas últimas buscas ou mais (o servidor conta: anota_mudas); os preços que aparecem são os de antes, cada um com o dia
// dele
export var NO_ANSWER = {};
export function setNOANSWER(v) { return (NO_ANSWER = v); }
function changeChip(name){ var d = NO_ANSWER[norm(name)]; return d ? html`<span class="chip warn">Sem resposta desde ${brDate(d)}</span>` : ''; }
/* O folheto que ficou por saber na última busca: o site ou a IA que não respondeu, e não «não há». */
function flyerNotice(name){
  var f = arr((D.relatorio || {}).folhetos).find(function(x){ return norm(x.loja) === norm(name); });
  var txt = !f || !state.opcoes.folhetos ? '' : f.sem_resposta ? didNotReply(f.sem_resposta) + ' O folheto fica para a próxima busca' : (f.erro || '').replace(/^./, function(c){ return c.toUpperCase(); });
  return txt ? html`<span class="r-l">${txt}</span>` : '';
}
function noPriceNotice(c, l){
  if (l.nova && isTracking(l.rede)) return html`<span>Loja nova: os preços vêm na próxima busca</span>`;
  if (noPrices(c).indexOf(l) < 0) return '';
  var man = siteManual(G[l.rede].nome);
  if (man) return html`<span class="chip warn">Sem preços</span><span>O site ${host(man.site)} entra na próxima busca</span>`;
  return html`<span class="chip warn">Sem preços</span>${l.encarte_sem_resposta ? html`<span class="r-l">${didNotReply([l.encarte_sem_resposta])} O encarte fica para a próxima busca</span>` : l.site_sem_encarte ? html`<span class="r-l">Não achei encarte em ${host(l.site)}</span>` : ''}`;
}
// o endereço como a pessoa escreve: sem o https, ou o @ do Instagram
function siteWritten(url){
  url = url.trim();
  if (/^@[A-Za-z0-9._]{2,30}$/.test(url)) url = 'https://www.instagram.com/' + url.slice(1) + '/';
  return url && !/^https?:\/\//i.test(url) ? 'https://' + url : url;
}
function saveSite(rid, cat, url){
  url = siteWritten(url);
  if (!/^https?:\/\/[^\s.]+\.[^\s]+$/i.test(url)){ toast('Esse endereço não parece um site.'); return false; }
  var name = G[rid].nome, man = putByHand(name, state.lojas.adicionar);
  if (man){ man.site = url; man.categoria = man.categoria || cat; } else state.lojas.adicionar.push({categoria:cat, nome:name, site:url});
  save('Site salvo: ' + name + ' é testado de novo no próximo Encontrar lojas e entra na próxima busca');
  return true;
}
$('stores-cats').addEventListener('click', function(e){
  var ac = e.target.closest('[data-acoes]');
  if (ac){ STORE_ACTIONS[ac.dataset.acoes] = !STORE_ACTIONS[ac.dataset.acoes]; renderStores(); return; }
  var sa = e.target.closest('[data-assin]');
  if (sa){
    var aid = sa.dataset.assin, a = SUBS.filter(function(x){ return x.id === aid; })[0], turnsOn = state.online.assinaturas.indexOf(aid) < 0;
    toggles(state.online.assinaturas, aid);
    save(a.nome + (turnsOn ? ': frete grátis nos produtos elegíveis' : ' desligado'));
    everything(); return;
  }
  var cb = e.target.closest('[data-clube]');
  if (cb){
    var id = cb.dataset.clube, on = state.clubes.indexOf(id) < 0;
    if (on) state.clubes.push(id); else strip(state.clubes, id);
    save((on ? 'Preço de clube ligado: ' : 'Preço de clube desligado: ') + G[id].nome);
    everything(); return;
  }
  var cb2 = e.target.closest('[data-clube-ben]');
  if (cb2){ if (!CLUB_SEARCH && !BEN_BATCH) searchBenefits(cb2.dataset.clubeBen); return; }
  var en = e.target.closest('[data-entrega]');
  if (en){
    var rid = en.dataset.entrega, name = G[rid].nome, yes = simDelivery(rid);
    state.online.entrega_sim = state.online.entrega_sim.filter(function(x){ return storeKey(x) !== storeKey(name); });
    if (!yes) state.online.entrega_sim.push(name);
    save(yes ? name + ': não entrega no seu CEP' : name + ': entrega no seu CEP, os preços vêm na próxima busca');
    everything(); return;
  }
  var nh = e.target.closest('[data-not-here]'); if (nh){ openNotHere(nh.dataset.notHere); return; }
  var dsc = e.target.closest('[data-desc]');
  if (dsc){ openDiscount(dsc.dataset.desc); return; }
  var tl = e.target.closest('[data-testar]');
  if (tl){ if (!TESTING) testaLoja(tl.dataset.cat, tl.dataset.testar); return; }
  var b = e.target.closest('[data-site]');
  if (b){ isSiteOpen = b.dataset.site; SITE_TYPED = null; renderStores(); var f = document.querySelector('[data-site-form] input'); if (f) f.focus(); return; }
  if (e.target.closest('[data-site-fecha]')){ isSiteOpen = null; renderStores(); }
});
$('stores-cats').addEventListener('input', function(e){ if (e.target.closest('[data-site-form]')) SITE_TYPED = e.target.value; });
$('stores-cats').addEventListener('submit', function(e){
  var f = e.target.closest('[data-site-form]'); if (!f) return;
  e.preventDefault();
  if (saveSite(f.dataset.siteForm, f.dataset.cat, f.querySelector('input').value)){ isSiteOpen = null; everything(); }
});
onOpen($('stores-cats'), function(d, didOpen){
  if (d.classList.contains('inactive')) INAT_OPEN[d.dataset.inat] = didOpen;
  if (d.dataset.fonte) OPEN_SOURCE[d.dataset.fonte] = didOpen;
  if (d.dataset.clubeDet) CLUB_OPEN[d.dataset.clubeDet] = didOpen;
});
$('stores-tabs').addEventListener('click', function(e){
  var b = e.target.closest('[data-loja-aba]'); if (!b) return;
  ui.lojasAba = b.dataset.lojaAba; saveUI();
  if (STORE_TERM){ $('store-search').value = ''; STORE_TERM = ''; }
  renderStores();
});
$('store-search').addEventListener('input', function(){ STORE_TERM = norm(this.value); if (STORE_TERM) openSection($('stores-cats')); renderStores(); });
$('only-no-source').addEventListener('change', function(){ ONLY_UNSOURCED = this.checked; ui.soSemFonte = ONLY_UNSOURCED; saveUI(); renderStores(); });
// O Filtros das Lojas fecha pelo título; fechado, «· Só sem fonte de preço» ou «· Todas» ao lado
function renderStoreFilters(){
  var shut = closedTop('lojasFiltrosFechado');
  $('stores-filters').classList.toggle('is-closed', shut);
  $('stores-filters-l').setAttribute('aria-expanded', String(!shut));
  $('stores-filters-body').hidden = shut;
  $('stores-filters-val').hidden = !shut;
  $('stores-filters-val').textContent = '· ' + (ONLY_UNSOURCED ? 'Só sem fonte de preço' : 'Todas');
}
$('stores-filters-l').addEventListener('click', function(){ ui.lojasFiltrosFechado = !closedTop('lojasFiltrosFechado'); saveUI(); renderStoreFilters(); });
$('stores-cats').addEventListener('change', function(e){
  var mk = e.target.closest('input[data-mkt]');
  if (mk){
    var nm = MKT.filter(function(x){ return x.id === mk.dataset.mkt; })[0].nome;
    marketBrand(mk.dataset.mkt, mk.checked);
    save(mk.checked ? 'A busca passa a olhar ' + nm : nm + ' sai da busca');
    everything(); return;
  }
  var c = e.target.closest('input[data-rede]'); if (!c) return;
  setFollows(c.dataset.rede, c.checked);
  save(c.checked ? 'Você passa a acompanhar ' + G[c.dataset.rede].nome : G[c.dataset.rede].nome + ' não aparece mais');
  everything();
});
$('stores-cats').addEventListener('click', function(e){
  var b = e.target.closest('.rm[data-loja]'); if (!b) return;
  setSELLUNDO(JSON.stringify({lojas:state.lojas}));  // Com o Desfazer
  state.lojas.adicionar.splice(Number(b.dataset.loja), 1); save(false); toastUndo('Loja tirada'); renderStores();
});
// O CEP da loja preenche o endereço (se está vazio ou ainda é o de outro CEP); a pessoa completa o número
$('new-store-cep').addEventListener('input', function(){
  this.value = mask(this.value);
  var cep = this.value;
  if (cep.length !== 9) return;
  zipAddress(cep, function(j){
    var end = $('new-store-end'), msg = $('store-msg');
    if (cep !== $('new-store-cep').value || !j) return;
    if (!j.ok){ msg.className = 'hint err'; msg.textContent = 'Não achei esse CEP: escreva o endereço.'; return; }
    if (!end.value.trim() || end.value === end.dataset.doCep) end.value = end.dataset.doCep = j.endereco;
    if (msg.classList.contains('err')){ msg.className = 'hint'; msg.textContent = ''; }
  });
});
// O Tipo de loja. O escolhido fica no campo escondido, e as Lojas pintadas de novo (a busca acabou) não o trocam; a janela abre no tipo da aba
// aberta
function renderStoreKind(v){
  var cs = storeKinds(), c = $('new-store-cat');
  if (v) c.value = v;
  if (!cs.some(function(x){ return x.id === c.value; })) c.value = cs.length ? cs[0].id : '';
  draw(choicesHtml(cs.map(function(x){ return [x.id, x.singular, IC_PICK[x.id]]; }), c.value), $('new-store-cat-choice'));
}
$('new-store-cat-choice').addEventListener('click', function(e){ var b = e.target.closest('button[data-v]'); if (b) renderStoreKind(b.dataset.v); });
// A janela Nova loja
var STORE_FORM = $('add-store'), STORE_OTHER = false;
function clearNewStore(){
  $('new-store').value = ''; $('new-store-site').value = ''; $('new-store-cep').value = '';
  $('new-store-end').value = $('new-store-end').dataset.doCep = '';
}
export function openStore(){
  renderStoreKind(ui.lojasAba); clearNewStore(); $('store-msg').className = 'hint'; $('store-msg').textContent = '';
  openDialog('Nova loja', 'h-lojas', STORE_FORM, null, true);
  DLG.aoFechar = function(){ $('store-form-house').appendChild(STORE_FORM); clearNewStore(); $('store-msg').className = 'hint'; $('store-msg').textContent = ''; };
  DLG.foto = photoJn(); DLG.salvar = function(){ STORE_FORM.requestSubmit ? STORE_FORM.requestSubmit() : $('store-save').click(); };
  $('new-store').focus({preventScroll:true});
}
$('store-other').addEventListener('click', function(){ STORE_OTHER = true; if (STORE_FORM.requestSubmit) STORE_FORM.requestSubmit(); else $('store-save').click(); });
$('add-store').addEventListener('submit', function(e){
  e.preventDefault();
  var other = STORE_OTHER; STORE_OTHER = false;
  var name = $('new-store').value.trim(), msg = $('store-msg');
  if (name.length < 3){ msg.className = 'hint err'; msg.textContent = 'Escreva o nome da loja.'; return; }  // A rua tem o campo dela
  var site = siteWritten($('new-store-site').value);
  if (site && !/^https?:\/\/[^\s.]+\.[^\s]+$/i.test(site)){ msg.className = 'hint err'; msg.textContent = 'O site de ofertas não parece um endereço válido.'; return; }
  var newOne = {categoria:$('new-store-cat').value, nome:name}, cepL = mask($('new-store-cep').value), endL = $('new-store-end').value.replace(/\s+/g, ' ').trim();
  if (site) newOne.site = site;
  if (cepL.length === 9) newOne.cep = cepL;  // O CEP e o endereço da loja, para a busca com IA
  if (endL) newOne.endereco = endL;
  state.lojas.adicionar.push(newOne); clearNewStore();
  var notice = !iaOn() ? '"' + name + '" adicionada.' : '"' + name + '" entra na próxima busca' + (site ? ', com o encarte do site.' : '.');
  if (other && DLG){
    msg.className = 'hint ok'; msg.textContent = notice;
    DLG.foto = photoJn();
    save('Adicionada. Pode adicionar a próxima.'); renderStores();
    $('new-store').focus({preventScroll:true});
    return;
  }
  DLG && (DLG.foto = null); closeDialog();
  save(notice); renderStores();
});
