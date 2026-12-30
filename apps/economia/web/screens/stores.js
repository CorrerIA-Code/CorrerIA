/* As lojas. */
import { semHA, toast } from "../api/server.js";
import { quandoCurto } from "../components/ai-usage.js";
import { virgula } from "../components/custom-field.js";
import { marcaAbas } from "../components/folds.js";
import { IC_PICK, icPick } from "../components/icons.js";
import { T_IC, aoAbrir, bIc, iconesGrupos } from "../components/title-icons.js";
import { JN, abreJanela, fechaJanela, fotoJn } from "../components/window.js";
import { $, alterna, arr, tira } from "../core/boot.js";
import { tudo } from "../core/navigation.js";
import { acompanha, salvar } from "../core/save.js";
import { ASS, D, FLYERS, G, MKT, MODO, estado, indexa, setD, setExemplo, ui } from "../core/state.js";
import { salvarUI } from "../core/theme.js";
import { corta, dataBR, km, norm } from "../helpers/format.js";
import { marcaMkt, raioDe, setAcompanha } from "../helpers/offers.js";
import { DESC_NOME, descChave, descDe, descNome, pctTxt } from "../helpers/price-math.js";
import { desenhar, emTexto, html, juntar, keyedRow, keyedRows, live, pedacos, valorVivo } from "../shared/lit.js";
import { temTudo } from "./ai-memory.js";
import { BEN_LOTE, CLUBE_ABERTO, CLUBE_BUSCA, SVG_CLUBE, assinaturaHtml, beneficiosHtml, buscaBeneficios, clubeHtml, horarioDe, nomeLoja, setAMADOS } from "./benefits.js";
import { escolhasHtml } from "./compare.js";
import { INTEG } from "./integrations.js";
import { altoFechado, setSELL_DESFAZ, toastDesfazer } from "./list.js";
import { IC_L } from "./lists.js";
import { botaoAcoes, nadaAchado, regional } from "./offers.js";
import { semPrecosBusca } from "./restock.js";
import { setRotVer } from "./route.js";
import { enderecoCep, mascara } from "./settings-house.js";
import { iaOn } from "./settings-options.js";
import { abreSecao } from "./speak.js";

// O Testar agora achou de onde tirar o preço (site, busca direta, páginas, folheto, Instagram ou a IA ligada)
function fonteOk(l){ return comoPreco(l) !== 'nenhum'; }
// "Sem preços de": só as que nem o teste achou de onde tirar (as outras trazem preço na próxima busca)
export function semPrecos(c){ return semPrecosBusca(c).filter(function(l){ return !fonteOk(l); }); }
function siteManual(nome){ return estado.lojas.adicionar.filter(function(a){ return a.site && norm(a.nome).indexOf(norm(nome)) === 0; })[0]; }
export function host(u){ return String(u || '').replace(/^https?:\/\//, '').replace(/^www\./, '').split('/')[0]; }
function ehInsta(u){ return /(^@|instagram\.com\/)/i.test(String(u || '')); }
function instaDe(l){
  var man = G[l.rede] && siteManual(G[l.rede].nome), u = man && ehInsta(man.site) ? man.site : (ehInsta(l.social) ? l.social : '');
  var m = String(u).match(/instagram\.com\/([A-Za-z0-9._]+)/i) || String(u).match(/^@([A-Za-z0-9._]+)$/);
  return m ? m[1].replace(/\.$/, '') : '';
}
function instaChip(l){
  var h = instaDe(l);
  return h ? html`<a class="src map-a" href="https://www.instagram.com/${h}/" target="_blank" rel="noopener" aria-label="Abrir o Instagram de ${G[l.rede].nome}"><svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3.5" y="3.5" width="17" height="17" rx="5"/><circle cx="12" cy="12" r="4"/></svg>@${h}</a>` : '';
}
export function mktDe(nome){
  var n = norm(nome);
  if (/magazine luiza/.test(n)) return 'magalu';
  for (var i = 0; i < MKT.length; i++) if (n.indexOf(norm(MKT[i].nome)) >= 0) return MKT[i].id;
  return '';
}
function siteDe(l){
  var man = G[l.rede] && siteManual(G[l.rede].nome);
  if (man && !ehInsta(man.site)) return man.site;
  if (l.site) return l.site;
  var mk = G[l.rede] && G[l.rede].cat === 'online' && !regional(l.rede) && mktDe(G[l.rede].nome);
  if (mk) return MKT.filter(function(m){ return m.id === mk; })[0].site;
  var t = l.preco_fonte && l.preco_fonte.site;
  return t ? 'https://' + String(t).replace(/^https?:\/\//, '') : '';
}
function siteChip(l){ return chipSite(siteDe(l), G[l.rede].nome); }
function chipSite(u, nome){
  return u ? html`<a class="src map-a" href="${u}" target="_blank" rel="noopener" aria-label="Abrir o site de ${nome}"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.5 2.6 3.8 5.6 3.8 9s-1.3 6.4-3.8 9c-2.5-2.6-3.8-5.6-3.8-9S9.5 5.6 12 3z"/></svg>${host(u)}</a>` : '';
}
function botaoSite(l){
  return html`<button type="button" class="ghost big ic-btn loja-btn" data-site="${l.rede}"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18"/></svg>${siteDe(l) ? 'Trocar site' : 'Adicionar site'}</button>`;
}
// botão Mapa: abre a loja no Google Maps (pelo lugar do Google, pelas coordenadas ou pelo endereço)
function mapaUrl(l, nome){
  var q = 'https://www.google.com/maps/search/?api=1&query=';
  if (l.place_id) return q + encodeURIComponent(nome) + '&query_place_id=' + encodeURIComponent(l.place_id);
  if (l.lat != null && l.lon != null) return q + l.lat + ',' + l.lon;
  if (l.endereco && /\d/.test(l.endereco)) return q + encodeURIComponent(nome + ', ' + l.endereco);
  return '';
}
function mapaChip(l, nome){
  var u = mapaUrl(l, nome);
  return u ? html`<a class="src map-a" href="${u}" target="_blank" rel="noopener" aria-label="Abrir ${nome} no mapa"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 21s-7-6.2-7-11a7 7 0 0 1 14 0c0 4.8-7 11-7 11z"/><circle cx="12" cy="10" r="2.5"/></svg>Mapa</a>`
    : '';  // Sem o «Sem localização» (ao lado do «0,6 km», confundia; o grupo das que não estão no mapa já diz)
}
var siteAberto = null, INAT_ABERTO = {};
var GENERICAS_LOJA = /^(farmacias?|drogarias?|droga|supermercados?|mercados?|mercearia|minimercado|hipermercado|atacadista|atacado|pet|shop|petshop|lojas?|super|hiper|de|do|da|dos|das|e|ltda|me|filial|unidade)$/;
export function chaveLoja(nome){
  var base = String(nome || '').split(/\s+[-–|]\s+/)[0];
  var w = norm(base).split(' ').filter(function(x){ return x && !GENERICAS_LOJA.test(x); });
  return w.join(' ') || norm(base);
}
// Quem tem o preço pela API: a Shopee e o AliExpress, pela de afiliados; a Amazon e o Mercado Livre, pelo SerpApi. Pela chave
// ligada (o servidor diz), e não pelo que a última busca achou: sem achado, a loja dizia «Sem fonte de preço · Ligue a IA para ter o preço». A chave
// que entrou ou saiu agora já vale
export var PELA_API = [], MKT_API = {shopee:'shopee', aliexpress:'aliexpress', amazon:'amazon', 'mercado livre':'mercadolivre', mercadolivre:'mercadolivre'};
export function setPELA_API(v) { return (PELA_API = v); }
export function pelaApi(nome){
  var id = MKT_API[norm(nome)], serp = id === 'amazon' || id === 'mercadolivre', j = (INTEG || {})[serp ? 'serpapi' : id];
  return !!id && (!j ? PELA_API.indexOf(id) >= 0 : serp ? !!(j.tem_chave && j[id === 'amazon' ? 'amazon' : 'ml']) : !!j.tem_senha);
}
// o teste de preço da loja (Encontrar lojas, Testar agora) com o que está ligado agora: o que veio da IA ou da API vem de quem
// está ligada, ou de lugar nenhum
function nomeDaLinha(l){ return /^mkt:/.test(l.rede) ? l.rede.slice(4) : (G[l.rede] || {}).nome; }
function comoPreco(l){
  var c = (l.preco_fonte || {}).como || 'nenhum';
  return c !== 'ia' && c !== 'api' ? c : pelaApi(nomeDaLinha(l)) ? 'api' : iaOn() ? 'ia' : 'nenhum';
}
function fonteOnline(nome){
  if (pelaApi(nome)) return html`<span class="chip selo">Preço pela API</span>`;
  return iaOn() ? html`<span class="chip">Preço pela busca da IA</span>` : html`<span class="chip warn">Sem fonte de preço</span><span>Ligue a IA para ter o preço</span>`;
}
// mesma regra do selo: "Sem fonte de preço" (teste sem fonte, ou só com IA e a IA desligada) e "Sem preços"
var SO_SEM_FONTE = !!ui.soSemFonte, TERMO_LOJA = '';
function semFonte(c, l, web){
  // O mercado da região que entrega sem a entrega confirmada (pelo site ou por você) ainda não tem de onde tirar o preço
  if (c.id === 'online' && regional(l.rede) && l.entrega && !l.entrega.atende && !entregaSim(l.rede) && !l.preco_fonte) return true;
  if (l.preco_fonte) return !fonteOk(l);
  if (web) return !iaOn() && !pelaApi(G[l.rede].nome);
  return semPrecos(c).indexOf(l) >= 0;
}
function contaSemFonte(cats){
  var n = 0;
  cats.forEach(function(c){
    var nomes = [];
    arr(c.lojas).forEach(function(l){
      if (!G[l.rede] || !acompanha(l.rede)) return;
      var web = c.id === 'online' && !regional(l.rede);
      nomes.push(norm(G[l.rede].nome));
      if (semFonte(c, l, web)) n++;
    });
    if (c.id === 'online') estado.online.marketplaces.forEach(function(id){
      var m = MKT.filter(function(x){ return x.id === id; })[0], f = m && (c.fontes_mkt || {})[id];
      if (!m || nomes.some(function(x){ return x.indexOf(norm(m.nome)) === 0; })) return;
      if (f ? !fonteOk({rede:'mkt:' + id, preco_fonte:f}) : !iaOn() && !pelaApi(m.nome)) n++;
    });
  });
  return n;
}
function tiposDeLoja(){  // os tipos ligados em Configurações › Casa › Onde
  var ativas = D.categorias.filter(function(c){ return estado.categorias.indexOf(c.id) >= 0; });
  // A aba Online antes da primeira busca com ela (os marketplaces se escolhem na lista dela)
  if (estado.categorias.indexOf('online') >= 0 && !ativas.some(function(c){ return c.id === 'online'; }))
    ativas.push({id:'online', nome:'Online', singular:'Online', redes:[], lojas:[], ofertas:[], cupons:[], lista:[]});
  return ativas;
}
const flyerNames = () => FLYERS.sites.map(s => s.nome).join(', ').replace(/, (?=[^,]*$)/, ' e ');
// os sites de folhetos e, quando faz duas semanas que nenhum chega, o que a pessoa pode fazer (o none_since, no servidor)
export function renderFlyers(){
  desenhar(html`${pedacos(FLYERS.sites.map((s, i) => html`${i ? (i === FLYERS.sites.length - 1 ? ' e ' : ', ') : ''}<a class="site" href=${s.site} target="_blank" rel="noopener noreferrer">${s.nome}</a>`))}, lidos uma vez pela IA.`, $('flyerSites'));
  $('flyerNames').textContent = flyerNames();
  [['flyersNone', ''], ['opFlyersNone', ', em Mais › Lojas']].forEach(([id, where]) => {
    $(id).hidden = !FLYERS.sem_desde || !estado.opcoes.folhetos;
    $(id).textContent = FLYERS.sem_desde ? `Nenhum folheto chega desde ${FLYERS.sem_desde.split('-').reverse().join('/')}. Se a loja mostra o encarte no site dela, toque em Adicionar site, na loja${where}, e cole o endereço da página.` : '';
  });
}
export function pintaLojas(){
  renderFlyers();
  var ativas = tiposDeLoja();
  // abas por tipo de loja; procurando pelo nome, vale a lista inteira
  var aba = ativas.some(function(c){ return c.id === ui.lojasAba; }) ? ui.lojasAba : (ativas[0] || {}).id;
  desenhar(pedacos(ativas.map(function(c){ var p = IC_PICK[c.id]; return html`<button type="button" role="tab" data-loja-aba="${c.id}" aria-selected="${c.id === aba && !TERMO_LOJA}">${p ? html`<svg viewBox="0 0 24 24" aria-hidden="true">${p}</svg>` : ''}<span>${c.nome}</span></button>`; })), $('lojasAbas'));
  $('lojasAbas').hidden = ativas.length < 2; marcaAbas();
  var todasAtivas = ativas;
  if (!TERMO_LOJA) ativas = ativas.filter(function(c){ return c.id === aba; });
  $('lojasCats').classList.toggle('com-abas', !TERMO_LOJA && todasAtivas.length > 1);  // a aba já diz o tipo
  // As opções de mercados que entregam ficam em Configurações › Casa › Onde (pintaPerfil) loja sem localização conta como online: sai da aba dela e
  // aparece em Online
  var semLocal = function(l){ return l.distancia_km == null && !mapaUrl(l, G[l.rede] ? G[l.rede].nome : ''); };
  var todasInat = [];  // As inativas de todos os grupos da aba, juntas numa só, no fim
  var grupo = function(c, modo){
    var fis = c.id !== 'online';
    var dist = function(l){ return l.distancia_km == null ? 99 : l.distancia_km; };
    var ord = arr(c.lojas).toSorted(function(a, b){ return dist(a) - dist(b); });
    if (fis) ord = ord.filter(function(l){ return modo === 'semLocal' ? semLocal(l) : !semLocal(l); });
    if (c.id === 'online'){
      var fisicas = {};
      // só a loja do raio da casa (a do bairro) esconde o mesmo mercado em Online; a de longe, não
      D.categorias.forEach(function(k){ if (k.id !== 'online') arr(k.lojas).forEach(function(l){ if (G[l.rede] && (l.distancia_km == null || l.distancia_km <= estado.raio_km)) fisicas[chaveLoja(G[l.rede].nome)] = 1; }); });
      ord = ord.filter(function(l){ return !(regional(l.rede) && fisicas[chaveLoja(G[l.rede].nome)]); });
    }
    var ativa = ord.map(function(l){ return acompanha(l.rede); });
    var usadas = {};
    var manualDe = function(nome){
      for (var i = 0; i < estado.lojas.adicionar.length; i++){
        var a = estado.lojas.adicionar[i];
        if (a.categoria === c.id && norm(a.nome).split(',')[0] && (norm(nome).indexOf(norm(a.nome)) === 0 || norm(a.nome).indexOf(norm(nome)) === 0)) return i;
      }
      return -1;
    };
    var semF = [], nomeOk = [];
    var rows = ord.map(function(l){
      var on = acompanha(l.rede), longe = l.distancia_km > raioDe(l.rede), mi = manualDe(G[l.rede].nome), web = c.id === 'online' && !regional(l.rede);
      if (mi >= 0) usadas[mi] = true;
      semF.push(semFonte(c, l, web)); nomeOk.push(!TERMO_LOJA || temTudo(norm(G[l.rede].nome), TERMO_LOJA));
      // Desmarcada, a loja não diz nada; a caixa já diz
      var txt = longe ? (on ? 'Mais longe, mas você acompanha' : 'Mais longe que ' + virgula(raioDe(l.rede)) + ' km') : (on ? horarioDe(l) : '');
      return keyedRow(l.rede, html`<li class="row has-track${on ? '' : ' out'}"><label
        class="track"><input type="checkbox" class="circle" data-rede="${l.rede}" .checked=${live(!!on)}><span class="r-name">${G[l.rede].nome}</span></label><span
        class="r-val num">${web ? '' : km(l.distancia_km)}</span><span
        class="r-sub">${
        // Em ordem: o horário e o endereço, os links, de onde vem o preço, o clube, os recolhidos e os botões
        txt ? html`<span class="r-l">${txt}</span>` : ''}${l.endereco ? html`<span class="r-l">${l.endereco}</span>` : ''}<span
        class="r-links">${web ? '' : mapaChip(l, G[l.rede].nome)}${siteChip(l)}${instaChip(l)}${arr(l.fontes).filter(function(f){ return f !== 'Mapa' && f !== 'Clube' && !(f === 'Site' && siteDe(l)) && !(f === 'Instagram' && instaDe(l)); }).map(function(f){ return html`<span class="src">${f}</span>`; })}${
        l.instagram ? html`<a class="linkbtn" href="${l.instagram}" target="_blank" rel="noopener">Encarte do Instagram${l.instagram_ate ? ' até ' + dataBR(l.instagram_ate) : ''}</a>` : ''}</span>${
        c.id === 'online' && regional(l.rede) ? entregaHtml(l) : ''}${
        l.encarte_auto ? html`<span class="r-l">Encarte lido do site ${host(l.site)}</span>` : ''}${l.folheto ? html`<span class="r-l">Folheto da semana${l.folheto_ate ? ' até ' + dataBR(l.folheto_ate) : ''}</span>` : ''}<span
        class="r-preco">${on && chipMuda(G[l.rede].nome) || (fonteFalta(l) ? fonteHtml(l, c.id, c, 'falta') : l.preco_fonte ? '' : web ? fonteOnline(G[l.rede].nome) : avisoSemPreco(c, l))}</span>${
        beneficiosHtml(c, l)}${fonteDet(l, c.id, c)}${
        mi >= 0 ? html`<span class="r-l">Adicionada por você</span>` : ''}${botoesLoja(c, l, c.id, mi)}</span>${
        siteAberto === l.rede ? html`<form class="site-form" novalidate data-site-form="${l.rede}" data-cat="${c.id}"><input class="field" type="url" inputmode="url" .value=${valorVivo(siteDe(l))} placeholder="Site, página de ofertas ou @ do Instagram" aria-label="Site de ofertas de ${G[l.rede].nome}"><button class="btn" type="submit">Salvar</button><button type="button" class="ghost big" data-site-fecha="1">Cancelar</button></form>` : ''}</li
        >`);
    });
    var manuais = [];
    arr(c.lojas).forEach(function(l){ if (G[l.rede]){ var m2 = manualDe(G[l.rede].nome); if (m2 >= 0) usadas[m2] = true; } });  // já aparece como loja
    estado.lojas.adicionar.forEach(function(a, i){  // cadastrada e ainda sem dados: também sem localização
      if (a.categoria !== c.id || usadas[i] || modo !== 'semLocal' && fis || (TERMO_LOJA && !temTudo(norm(a.nome), TERMO_LOJA))) return;
      // a loja adicionada à mão (e o encarte do site dela) só entra na busca com IA
      manuais.push(keyedRow('add:' + a.nome, html`<li class="row"><span class="r-name">${a.nome}</span><span class="r-sub">${a.endereco ? html`<span>${a.endereco}</span>` : ''}<span>Adicionada por você${!iaOn() ? '' : a.site ? ' · o encarte de ' + emTexto(host(a.site)) + ' é lido a cada busca' : ' · entra na próxima busca'}</span><span
        class="loja-botoes">${botaoDescDe(descChave(a.nome), a.nome)}${botaoRemover(i)}</span></span></li>`));  // O Desconto também aqui
    });
    var mktOn = [], mktOff = [];
    if (c.id === 'online' && modo !== 'semLocal'){
      // marketplaces escolhidos que a última busca ainda não trouxe: mesma linha do Mercado Livre (Site, App, Testar agora)
      var tem = ord.map(function(l){ return norm(G[l.rede].nome); });
      MKT.forEach(function(m){
        if (tem.some(function(n){ return n.indexOf(norm(m.nome)) === 0; })) return;
        var on = estado.online.marketplaces.indexOf(m.id) >= 0, f = (c.fontes_mkt || {})[m.id], l = {rede:'mkt:' + m.id, preco_fonte:f};
        var sf = f ? !fonteOk(l) : !iaOn() && !pelaApi(m.nome);
        if ((SO_SEM_FONTE && !sf) || (TERMO_LOJA && !temTudo(norm(m.nome), TERMO_LOJA))) return;
        (on ? mktOn : mktOff).push(keyedRow('mkt:' + m.id, html`<li class="row has-track${on ? '' : ' out'}"><label class="track"><input type="checkbox" class="circle" data-mkt="${m.id}" .checked=${live(!!on)}><span class="r-name">${m.nome}</span></label><span class="r-val num"></span><span
          class="r-sub">${on ? html`<span>Entrega no seu CEP</span>` : ''}${chipSite(m.site, m.nome)}<span class="src">App</span><span
          class="r-preco">${on && chipMuda(m.nome) || (fonteFalta(l) ? fonteHtml(l, 'online', null, 'falta') : f ? '' : fonteOnline(m.nome))}</span>${beneficiosHtml(null, l)}${fonteDet(l, 'online')}${botoesLoja(null, l, 'online')}</span></li>`));
      });
    }
    if (SO_SEM_FONTE || TERMO_LOJA){  // só as sem fonte de preço (as adicionadas à mão ainda não foram testadas) e/ou só o nome procurado
      var fica = rows.map(function(_, i){ return (!SO_SEM_FONTE || semF[i]) && nomeOk[i]; });
      rows = rows.filter(function(_, i){ return fica[i]; }); ativa = ativa.filter(function(_, i){ return fica[i]; });
      ord = ord.filter(function(_, i){ return fica[i]; }); if (SO_SEM_FONTE) manuais = [];
    }
    todasInat.push.apply(todasInat, rows.filter(function(_, i){ return !ativa[i]; }).concat(mktOff));
    var reg = ord.map(function(l){ return c.id === 'online' && regional(l.rede); });
    var mk = rows.filter(function(_, i){ return ativa[i] && !reg[i]; }), rg = rows.filter(function(_, i){ return ativa[i] && reg[i]; });
    var principal = mk.concat(mktOn, manuais);
    // Todas desmarcadas: por que não há preço online e onde marcar (só com a lista inteira à vista)
    var nenhuma = c.id === 'online' && !principal.length && !estado.online.marketplaces.length && !SO_SEM_FONTE && !TERMO_LOJA;
    if (!principal.length && !rg.length && !nenhuma) return '';
    return pedacos([principal.length || nenhuma ? html`<div class="group"><h3>${modo === 'semLocal' ? c.nome + ' sem localização' : c.nome}</h3>${modo === 'semLocal' ? html`<p class="hint">Sem endereço no mapa: contam como online, que entregam.</p>` : ''}${
      nenhuma ? html`<p class="hint">Nenhuma loja online está marcada. Abra Inativas e marque as que quiser.</p>` : html`<ul class="rows">${keyedRows(principal)}</ul>`}</div>` : '', rg.length ? html`<div class="group"><h3>Mercados da região que entregam</h3><ul class="rows">${keyedRows(rg)}</ul></div>` : '']);
  };
  var content = juntar(ativas.map(function(c){ return grupo(c, 'local'); }));
  if (TERMO_LOJA || aba === 'online') content = juntar(content, todasAtivas.filter(function(c){ return c.id !== 'online'; }).map(function(c){ return grupo(c, 'semLocal'); }));
  // sem a aba Online (a busca ainda não trouxe nada online), as lojas sem localização ficam na aba delas
  else content = juntar(content, (!todasAtivas.some(function(c){ return c.id === 'online'; })) ? ativas.map(function(c){ return grupo(c, 'semLocal'); }) : '');
  var kInat = TERMO_LOJA ? 'busca' : 'aba:' + aba;
  content = juntar(content, todasInat.length ? html`<div class="group"><details class="inativas" data-inat="${kInat}" ?open=${live(!!(INAT_ABERTO[kInat] || TERMO_LOJA))}><summary>Inativas (${todasInat.length})</summary><ul class="rows">${keyedRows(todasInat)}</ul></details></div>` : '');
  desenhar(content || (TERMO_LOJA ? html`<div class="busca-nada" role="status">${nadaAchado('lojaBusca')}</div>` : SO_SEM_FONTE ? html`<p class="hint">Todas as lojas têm fonte de preço.</p>` : ''), $('lojasCats')); iconesGrupos($('lojasCats'));
  $('clubeSemIA').hidden = iaOn() || !estado.clubes.length;
  var nSem = contaSemFonte(todasAtivas);
  $('nSemFonte').textContent = nSem ? '(' + nSem + ')' : '';
  $('soSemFonte').checked = SO_SEM_FONTE;
  pintaFiltrosLojas();
  pintaTipoLoja();
}
// resultado do teste de preço (Encontrar lojas): de onde dá para tirar preço e, passo a passo, o que funcionou
var FONTE_ROT = {site:['selo', 'Preço pelo site'], paginas:['selo', 'Preço pelas páginas do site'], ofertas_site:['selo', 'Preço pela página do site'], busca_site:['selo', 'Preço pela busca do site'], folheto:['', 'Folheto da semana'], instagram:['', 'Encarte do Instagram'], instagram_novo:['', 'Tem encarte no Instagram'],
  folheto_novo:['', 'Tem folheto'], api:['selo', 'Preço pela API'], ia:['', 'Preço pela busca da IA'], nenhum:['warn', 'Sem fonte de preço']};
var TESTANDO = null, FONTE_ABERTA = {}, LOJA_ACOES = {};
function botaoTestar(l, cid){
  if (!/^(farmacias|mercados|petshops|online)$/.test(cid)) return '';
  return html`<button type="button" class="ghost big ic-btn loja-btn" data-testar="${l.rede}" data-cat="${cid}" ?disabled=${TESTANDO}><svg
    viewBox="0 0 24 24" aria-hidden="true"><path d="M20 11a8 8 0 1 0-2.3 5.7"/><path d="M20 5v6h-6"/></svg>${TESTANDO === l.rede ? 'Testando…' : 'Testar agora'}</button>`;
}
function botaoRemover(i){ return html`<button type="button" class="ghost big perigo loja-btn rm" data-loja="${i}">${IC_L.lixo}Tirar</button>`; }
// Os botões da loja no padrão do app, juntos no fim da linha (dois por linha no celular): Sou do clube, Benefícios do clube, Testar agora e o site
// de ofertas
function botoesLoja(c, l, cid, mi){
  // os benefícios também nas online (Mercado Livre: Meli+; Amazon: Prime; iFood: Clube iFood)
  var f = l.preco_fonte;
  // Sempre, também com os benefícios guardados (procura de novo: eles mudam) e na loja sem clube (pode ter criado um)
  var ben = (!c || /^(farmacias|mercados|petshops|online)$/.test(c.id)) && nomeLoja(l.rede) && iaOn() && CLUBE_BUSCA !== l.rede
    ? html`<button type="button" class="ghost big ic-btn loja-btn" data-clube-ben="${l.rede}" ?disabled=${CLUBE_BUSCA || BEN_LOTE}>${SVG_CLUBE}Benefícios</button>` : '';
  var semP = !f && c && c.id !== 'online' && G[l.rede] && !(l.nova && acompanha(l.rede)) && semPrecos(c).indexOf(l) >= 0 && !siteManual(G[l.rede].nome);
  var site = (f && (f.como === 'ia' || f.como === 'nenhum') && !(cid === 'online' && !regional(l.rede))) || semP ? botaoSite(l) : '';
  var rm = mi >= 0 ? botaoRemover(mi) : '';
  // À vista, o que esta loja guarda ou pede (o Sou do clube, o desconto que já tem, a entrega, o site de uma sem preços); o resto nas Ações
  var desc = botaoDesc(l), temDesc = !!findStoreDiscount(l), cheio = function(x){ return !!x; };
  var bs = [c && c.id !== 'online' ? clubeHtml(c, l) : assinaturaHtml(nomeLoja(l.rede)), temDesc ? desc : '', c && c.id === 'online' && regional(l.rede) ? botaoEntrega(l) : '', site].filter(cheio);
  var resto = [temDesc ? '' : desc, ben, botaoTestar(l, cid), rm].filter(cheio), aberta = LOJA_ACOES[l.rede];
  if (resto.length) bs.push(botaoAcoes('loja-btn', l.rede, aberta));
  return pedacos([bs.length ? html`<span class="loja-botoes" data-sc-grade>${bs}</span>` : '', aberta && resto.length ? html`<span class="loja-botoes" data-sc-grade>${resto}</span>` : '']);
}
// o Desconto da linha da loja; com um, «Desconto 5%»
var SVG_PCT = html`<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M19 5L5 19"/><circle cx="6.5" cy="6.5" r="2.5"/><circle cx="17.5" cy="17.5" r="2.5"/></svg>`;
var SVG_CARTAO = html`<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="2" y="5" width="20" height="14" rx="2"/><path d="M2 10h20M6 15h4"/></svg>`;
var DESC_PCTS = [2, 3, 5, 10];
// o desconto fixo que a casa já pôs nesta loja
function findStoreDiscount(l){
  var mk = MKT.filter(function(m){ return 'mkt:' + m.id === l.rede; })[0];
  return descDe(G[l.rede] ? l.rede : mk ? descChave(mk.nome) : '');
}
function botaoDesc(l){
  var mk = MKT.filter(function(m){ return 'mkt:' + m.id === l.rede; })[0];
  if (G[l.rede]) return botaoDescDe(l.rede, G[l.rede].nome);
  return mk ? botaoDescDe(descChave(mk.nome), mk.nome) : '';
}
function botaoDescDe(id, nome){
  DESC_NOME[id] = nome;
  var d = descDe(id);
  return html`<button type="button" class="ghost big ic-btn loja-btn" data-desc="${id}" aria-pressed="${!!d}" aria-label="${'Desconto fixo em ' + nome}">${SVG_PCT}${d ? 'Desconto ' + pctTxt(d.pct) + '%' : 'Desconto'}</button>`;
}
function descTira(rid){ delete estado.descontos[rid]; delete estado.descontos[descChave(descNome(rid))]; }
function abreDesconto(rid){
  var d = descDe(rid) || {pct:0, como:''}, nome = descNome(rid), outro = !!d.pct && DESC_PCTS.indexOf(d.pct) < 0;
  // Os campos na .jn-form (o vão da Nova reposição), as escolhas esticando até a borda do campo
  var content = html`<div class="jn-form"><p class="hint">${nome}: o desconto que vale sempre, como o do cartão da loja ou um cashback.</p><div
    class="jn-campo"><span class="jn-tit">${SVG_PCT}Desconto</span><div
    class="seg escolhas" id="descPcts" role="group" aria-label="Desconto">${DESC_PCTS.map(function(n){ return html`<button type="button" data-pct="${n}" aria-pressed="${d.pct === n}">${icPick(T_IC.tag)}<span>${n}%</span></button>`; })}<button
    type="button" data-pct="outro" aria-pressed="${outro}">${icPick(T_IC.edit)}<span>Outro</span></button></div><input
    type="hidden" id="descPct" value="${d.pct && !outro ? d.pct : ''}"><input
    class="field num" id="descOutro" type="text" inputmode="decimal" maxlength="5" autocomplete="off" placeholder="Ex.: 7,5" aria-label="Outro desconto, em %" .value=${valorVivo(outro ? pctTxt(d.pct) : '')} ?hidden=${!outro}></div><div
    class="jn-campo"><label class="jn-tit" for="descComo">${SVG_CARTAO}Como</label><input class="field" id="descComo" maxlength="40" autocomplete="off" placeholder="Ex.: cartão da loja, cashback do app" .value=${valorVivo(d.como || '')} enterkeyhint="done"></div><p
    class="hint" id="descErro" hidden></p><div
    class="row-form jn-acoes">${descDe(rid) ? html`<button type="button" class="ghost big perigo" id="descTirar">${bIc('trash')}Tirar</button>` : ''}<button type="button" class="btn" id="descSalvar">${bIc('check')}Salvar</button></div></div>`;
  abreJanela('Desconto fixo', 'h-lojas', content, function(e){
    var b = e.target.closest('[data-pct]');
    if (b){
      [].forEach.call($('descPcts').querySelectorAll('[data-pct]'), function(x){ x.setAttribute('aria-pressed', String(x === b)); });
      var o = b.dataset.pct === 'outro';
      $('descPct').value = o ? '' : b.dataset.pct; $('descOutro').hidden = !o;
      return;
    }
    if (e.target.closest('#descSalvar')){ salvaDesconto(rid); return; }
    if (e.target.closest('#descTirar')){ descTira(rid); JN.foto = null; fechaJanela(); salvar('Sem desconto fixo: ' + nome); tudo(); }
  }, true);
  JN.foto = fotoJn(); JN.salvar = function(){ salvaDesconto(rid); };
}
function salvaDesconto(rid){
  var outro = !$('descOutro').hidden, n = Math.round(Number(outro ? $('descOutro').value.replace(',', '.') : $('descPct').value) * 10) / 10;
  if (!(n >= 0.5 && n <= 50)){ $('descErro').textContent = 'Escolha o desconto: de 0,5% a 50%.'; $('descErro').hidden = false; return; }
  descTira(rid); estado.descontos[rid] = {pct:n, como:corta($('descComo').value.trim(), 40)};
  JN.foto = null; fechaJanela();
  salvar('Desconto de ' + pctTxt(n) + '% em ' + descNome(rid));
  setRotVer(null); tudo();
}
function testaLoja(cid, rid){
  if (MODO !== 'addon'){ toast('No Home Assistant, este botão testa o preço desta loja na hora.'); return; }
  TESTANDO = rid; FONTE_ABERTA[rid] = true; pintaLojas();
  var fim = function(msg){
    TESTANDO = null;
    fetch('api/estado', {cache:'no-store'}).then(function(r){ return r.json(); }).then(function(api){
      setAMADOS(api.amados || {}); SEM_RESPOSTA = api.sem_resposta || {}; PELA_API = arr(api.pela_api);
      if (api.ofertas && api.ofertas.categorias){ setD(api.ofertas); setExemplo(false); indexa(); tudo(); }
      else pintaLojas();
      if (msg) toast(msg);
    }).catch(function(){ pintaLojas(); if (msg) toast(msg); });
  };
  fetch('api/lojas-mapa/testar-loja', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({categoria:cid, rede:rid})})
    .then(function(r){ return r.json().then(function(j){ return {ok:r.ok, j:j}; }); })
    .then(function(x){
      if (!x.ok){ TESTANDO = null; pintaLojas(); toast(x.j.msg || 'Não consegui testar agora. Tente de novo.'); return; }
      var espera = function(n){
        fetch('api/lojas-mapa/teste', {cache:'no-store'}).then(function(r){ return r.json(); }).then(function(t){
          if (t.rodando && n < 120){ setTimeout(function(){ espera(n + 1); }, 1500); return; }
          fim(t.resumo);
        }).catch(function(){ if (n < 120) setTimeout(function(){ espera(n + 1); }, 3000); else fim('Sem resposta do Home Assistant.'); });
      };
      espera(0);
    })
    .catch(function(){ TESTANDO = null; pintaLojas(); toast(semHA()); });
}
// parte: 'falta' só o selo e o Ligue a IA (à vista, quando falta fonte); 'det' o resto (o exemplo do teste e a próxima busca)
function fonteHtml(l, cid, c, parte){
  var f = l.preco_fonte, como = comoPreco(l), rot = FONTE_ROT[como] || FONTE_ROT.nenhum;
  // Testada com fonte, mas a última busca foi antes: os preços dela vêm na próxima
  var depois = c && fonteOk(l) && semPrecosBusca(c).indexOf(l) >= 0;
  var selo = html`<span class="chip ${rot[0]}">${rot[1]}</span>`, ia = como === 'nenhum' && !iaOn() && !pelaApi(nomeDaLinha(l)) ? html`<span class="r-l">Ligue a IA para ter o preço</span>` : '';
  var resto = pedacos([f.exemplo ? html`<span class="r-l">ex.: ${precoJunto(f.exemplo)}</span>` : '', depois ? html`<span class="r-l">A última busca foi antes deste teste: os preços desta loja vêm na próxima.</span>` : '']);
  return parte === 'falta' ? pedacos([selo, ia]) : parte === 'det' ? resto : pedacos([selo, resto, ia]);
}
// O Como foi testado fica junto dos outros recolhidos, antes dos botões da loja, e leva dentro de onde vem o preço (Preço pelo site, pela busca da
// IA, o exemplo); só o que falta (Sem fonte de preço) fica à vista
function fonteFalta(l){ return !!l.preco_fonte && !fonteOk(l); }
function fonteDet(l, cid, c){
  var f = l.preco_fonte; if (!f) return '';
  var info = fonteHtml(l, cid, c, fonteFalta(l) ? 'det' : '');
  if (!info && !arr(f.passos).length) return '';
  return html`<details class="fonte-det" ?open=${live(!!(FONTE_ABERTA[l.rede]))} data-fonte="${l.rede}"><summary>Como foi testado${f.em ? ' · ' + emTexto(quandoCurto(f.em)) : ''}</summary><div class="fd-box">${
    info ? html`<p class="fonte-info">${info}</p>` : ''}${
    arr(f.passos).length ? html`<ul>${arr(f.passos).map(function(t){ return html`<li>${precoJunto(t)}</li>`; })}</ul>` : ''}</div></details>`;
}
export function precoJunto(t){ return String(t).replace(/R\$ (?=\d)/g, 'R$\u00a0'); }  // No celular, o «R$» ficava no fim da linha e o número na de baixo (o Como foi testado e as Novidades da versão)
// Mercado da região: se entrega no CEP (pelo site, ou confirmado por você), com o Como foi testado
export function entregaSim(id){
  var n = G[id] ? chaveLoja(G[id].nome) : '';
  return !!n && estado.online.entrega_sim.some(function(x){ return chaveLoja(x) === n; });
}
function entregaHtml(l){
  var e = l.entrega; if (!e) return '';
  var sim = entregaSim(l.rede), k = 'e:' + l.rede;
  var chip = e.atende ? html`<span class="chip selo">Entrega no seu CEP</span>`
    : sim ? ''  // O Entrega aqui marcado já diz
    : e.atende === false ? html`<span class="chip warn">Não entrega no seu CEP</span>`
    : html`<span class="chip warn">Sem preços</span><span>Não sei se entrega no seu CEP</span>`;
  var det = arr(e.passos).length ? html`<details class="fonte-det" ?open=${live(!!(FONTE_ABERTA[k]))} data-fonte="${k}"><summary>Como foi testada a entrega${e.em ? ' · ' + emTexto(quandoCurto(e.em)) : ''}</summary><div class="fd-box"><ul>${
    arr(e.passos).map(function(t){ return html`<li>${t}</li>`; })}</ul></div></details>` : '';
  return pedacos([chip ? html`<span class="r-preco">${chip}</span>` : '', det]);  // O Entrega aqui (marcar ou desmarcar) fica nos botões da loja
}
// Como o Sou do clube: um botão com a caixinha, marcado quando você confirmou que entrega no seu CEP
function botaoEntrega(l){
  var e = l.entrega; if (!e || e.atende) return '';
  var sim = entregaSim(l.rede);
  return html`<button type="button" class="ghost big ic-btn loja-btn marca" data-entrega="${l.rede}" aria-pressed="${sim}" aria-label="${'Entrega no meu CEP: ' + G[l.rede].nome}">${
    sim ? html`<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3.5" y="3.5" width="17" height="17" rx="4"/><path d="M8 12.5l3 3 5.5-6"/></svg>` : html`<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3.5" y="3.5" width="17" height="17" rx="4"/></svg>`}Entrega aqui</button>`;
}
// A que não respondeu nas duas últimas buscas ou mais (o servidor conta: anota_mudas); os preços que aparecem são os de antes, cada um com o dia
// dele
export var SEM_RESPOSTA = {};
export function setSEM_RESPOSTA(v) { return (SEM_RESPOSTA = v); }
function chipMuda(nome){ var d = SEM_RESPOSTA[norm(nome)]; return d ? html`<span class="chip warn">Sem resposta desde ${dataBR(d)}</span>` : ''; }
function avisoSemPreco(c, l){
  if (l.nova && acompanha(l.rede)) return html`<span>Loja nova: os preços vêm na próxima busca</span>`;
  if (semPrecos(c).indexOf(l) < 0) return '';
  var man = siteManual(G[l.rede].nome);
  if (man) return html`<span class="chip warn">Sem preços</span><span>O site ${host(man.site)} entra na próxima busca</span>`;
  return html`<span class="chip warn">Sem preços</span>${l.site_sem_encarte ? html`<span class="r-l">Não achei encarte em ${host(l.site)}</span>` : ''}`;
}
function salvaSite(rid, cat, url){
  url = url.trim();
  if (/^@[A-Za-z0-9._]{2,30}$/.test(url)) url = 'https://www.instagram.com/' + url.slice(1) + '/';
  if (url && !/^https?:\/\//i.test(url)) url = 'https://' + url;
  if (!/^https?:\/\/[^\s.]+\.[^\s]+$/i.test(url)){ toast('Esse endereço não parece um site.'); return false; }
  var nome = G[rid].nome, man = estado.lojas.adicionar.filter(function(a){ return norm(a.nome).indexOf(norm(nome)) === 0; })[0];
  if (man){ man.site = url; man.categoria = man.categoria || cat; } else estado.lojas.adicionar.push({categoria:cat, nome:nome, site:url});
  salvar('Site salvo: ' + nome + ' é testado de novo no próximo Encontrar lojas e entra na próxima busca');
  return true;
}
$('lojasCats').addEventListener('click', function(e){
  var ac = e.target.closest('[data-acoes]');
  if (ac){ LOJA_ACOES[ac.dataset.acoes] = !LOJA_ACOES[ac.dataset.acoes]; pintaLojas(); return; }
  var sa = e.target.closest('[data-assin]');
  if (sa){
    var aid = sa.dataset.assin, a = ASS.filter(function(x){ return x.id === aid; })[0], liga = estado.online.assinaturas.indexOf(aid) < 0;
    alterna(estado.online.assinaturas, aid);
    salvar(a.nome + (liga ? ': frete grátis nos produtos elegíveis' : ' desligado'));
    tudo(); return;
  }
  var cb = e.target.closest('[data-clube]');
  if (cb){
    var id = cb.dataset.clube, on = estado.clubes.indexOf(id) < 0;
    if (on) estado.clubes.push(id); else tira(estado.clubes, id);
    salvar((on ? 'Preço de clube ligado: ' : 'Preço de clube desligado: ') + G[id].nome);
    tudo(); return;
  }
  var cb2 = e.target.closest('[data-clube-ben]');
  if (cb2){ if (!CLUBE_BUSCA && !BEN_LOTE) buscaBeneficios(cb2.dataset.clubeBen); return; }
  var en = e.target.closest('[data-entrega]');
  if (en){
    var rid = en.dataset.entrega, nome = G[rid].nome, sim = entregaSim(rid);
    estado.online.entrega_sim = estado.online.entrega_sim.filter(function(x){ return chaveLoja(x) !== chaveLoja(nome); });
    if (!sim) estado.online.entrega_sim.push(nome);
    salvar(sim ? nome + ': não entrega no seu CEP' : nome + ': entrega no seu CEP, os preços vêm na próxima busca');
    tudo(); return;
  }
  var dsc = e.target.closest('[data-desc]');
  if (dsc){ abreDesconto(dsc.dataset.desc); return; }
  var tl = e.target.closest('[data-testar]');
  if (tl){ if (!TESTANDO) testaLoja(tl.dataset.cat, tl.dataset.testar); return; }
  var b = e.target.closest('[data-site]');
  if (b){ siteAberto = b.dataset.site; pintaLojas(); var f = document.querySelector('[data-site-form] input'); if (f) f.focus(); return; }
  if (e.target.closest('[data-site-fecha]')){ siteAberto = null; pintaLojas(); }
});
$('lojasCats').addEventListener('submit', function(e){
  var f = e.target.closest('[data-site-form]'); if (!f) return;
  e.preventDefault();
  if (salvaSite(f.dataset.siteForm, f.dataset.cat, f.querySelector('input').value)){ siteAberto = null; tudo(); }
});
aoAbrir($('lojasCats'), function(d, abriu){
  if (d.classList.contains('inativas')) INAT_ABERTO[d.dataset.inat] = abriu;
  if (d.dataset.fonte) FONTE_ABERTA[d.dataset.fonte] = abriu;
  if (d.dataset.clubeDet) CLUBE_ABERTO[d.dataset.clubeDet] = abriu;
});
$('lojasAbas').addEventListener('click', function(e){
  var b = e.target.closest('[data-loja-aba]'); if (!b) return;
  ui.lojasAba = b.dataset.lojaAba; salvarUI();
  if (TERMO_LOJA){ $('lojaBusca').value = ''; TERMO_LOJA = ''; }
  pintaLojas();
});
$('lojaBusca').addEventListener('input', function(){ TERMO_LOJA = norm(this.value); if (TERMO_LOJA) abreSecao($('lojasCats')); pintaLojas(); });
$('soSemFonte').addEventListener('change', function(){ SO_SEM_FONTE = this.checked; ui.soSemFonte = SO_SEM_FONTE; salvarUI(); pintaLojas(); });
// O Filtros das Lojas fecha pelo título; fechado, «· Só sem fonte de preço» ou «· Todas» ao lado
function pintaFiltrosLojas(){
  var shut = altoFechado('lojasFiltrosFechado');
  $('lojasFiltros').classList.toggle('fechado', shut);
  $('lojasFiltrosL').setAttribute('aria-expanded', String(!shut));
  $('lojasFiltrosCorpo').hidden = shut;
  $('lojasFiltrosVal').hidden = !shut;
  $('lojasFiltrosVal').textContent = '· ' + (SO_SEM_FONTE ? 'Só sem fonte de preço' : 'Todas');
}
$('lojasFiltrosL').addEventListener('click', function(){ ui.lojasFiltrosFechado = !altoFechado('lojasFiltrosFechado'); salvarUI(); pintaFiltrosLojas(); });
$('lojasCats').addEventListener('change', function(e){
  var mk = e.target.closest('input[data-mkt]');
  if (mk){
    var nm = MKT.filter(function(x){ return x.id === mk.dataset.mkt; })[0].nome;
    marcaMkt(mk.dataset.mkt, mk.checked);
    salvar(mk.checked ? 'A busca passa a olhar ' + nm : nm + ' sai da busca');
    tudo(); return;
  }
  var c = e.target.closest('input[data-rede]'); if (!c) return;
  setAcompanha(c.dataset.rede, c.checked);
  salvar(c.checked ? 'Você passa a acompanhar ' + G[c.dataset.rede].nome : G[c.dataset.rede].nome + ' não aparece mais');
  tudo();
});
$('lojasCats').addEventListener('click', function(e){
  var b = e.target.closest('.rm[data-loja]'); if (!b) return;
  setSELL_DESFAZ(JSON.stringify({lojas:estado.lojas}));  // Com o Desfazer
  estado.lojas.adicionar.splice(Number(b.dataset.loja), 1); salvar(false); toastDesfazer('Loja tirada'); pintaLojas();
});
// O CEP da loja preenche o endereço (se está vazio ou ainda é o de outro CEP); a pessoa completa o número
$('novaLojaCep').addEventListener('input', function(){
  this.value = mascara(this.value);
  var cep = this.value;
  if (cep.length !== 9) return;
  enderecoCep(cep, function(j){
    var end = $('novaLojaEnd'), msg = $('lojaMsg');
    if (cep !== $('novaLojaCep').value || !j) return;
    if (!j.ok){ msg.className = 'hint err'; msg.textContent = 'Não achei esse CEP: escreva o endereço.'; return; }
    if (!end.value.trim() || end.value === end.dataset.doCep) end.value = end.dataset.doCep = j.endereco;
    if (msg.classList.contains('err')){ msg.className = 'hint'; msg.textContent = ''; }
  });
});
// O Tipo de loja. O escolhido fica no campo escondido, e as Lojas pintadas de novo (a busca acabou) não o trocam; a janela abre no tipo da aba
// aberta
function pintaTipoLoja(v){
  var cs = tiposDeLoja(), c = $('novaLojaCat');
  if (v) c.value = v;
  if (!cs.some(function(x){ return x.id === c.value; })) c.value = cs.length ? cs[0].id : '';
  desenhar(escolhasHtml(cs.map(function(x){ return [x.id, x.singular, IC_PICK[x.id]]; }), c.value), $('novaLojaCatEsc'));
}
$('novaLojaCatEsc').addEventListener('click', function(e){ var b = e.target.closest('button[data-v]'); if (b) pintaTipoLoja(b.dataset.v); });
// A janela Nova loja
var LOJA_FORM = $('addLoja'), LOJA_OUTRO = false;
function limpaNovaLoja(){
  $('novaLoja').value = ''; $('novaLojaSite').value = ''; $('novaLojaCep').value = '';
  $('novaLojaEnd').value = $('novaLojaEnd').dataset.doCep = '';
}
export function abreLoja(){
  pintaTipoLoja(ui.lojasAba); limpaNovaLoja(); $('lojaMsg').className = 'hint'; $('lojaMsg').textContent = '';
  abreJanela('Nova loja', 'h-lojas', LOJA_FORM, null, true);
  JN.aoFechar = function(){ $('lojaFormCasa').appendChild(LOJA_FORM); limpaNovaLoja(); $('lojaMsg').className = 'hint'; $('lojaMsg').textContent = ''; };
  JN.foto = fotoJn(); JN.salvar = function(){ LOJA_FORM.requestSubmit ? LOJA_FORM.requestSubmit() : $('lojaSalvar').click(); };
  $('novaLoja').focus({preventScroll:true});
}
$('lojaOutro').addEventListener('click', function(){ LOJA_OUTRO = true; if (LOJA_FORM.requestSubmit) LOJA_FORM.requestSubmit(); else $('lojaSalvar').click(); });
$('addLoja').addEventListener('submit', function(e){
  e.preventDefault();
  var outro = LOJA_OUTRO; LOJA_OUTRO = false;
  var nome = $('novaLoja').value.trim(), msg = $('lojaMsg');
  if (nome.length < 3){ msg.className = 'hint err'; msg.textContent = 'Escreva o nome da loja.'; return; }  // A rua tem o campo dela
  var site = $('novaLojaSite').value.trim();
  if (site && !/^https?:\/\//i.test(site)) site = 'https://' + site;
  if (site && !/^https?:\/\/[^\s.]+\.[^\s]+$/i.test(site)){ msg.className = 'hint err'; msg.textContent = 'O site de ofertas não parece um endereço válido.'; return; }
  var nova = {categoria:$('novaLojaCat').value, nome:nome}, cepL = mascara($('novaLojaCep').value), endL = $('novaLojaEnd').value.replace(/\s+/g, ' ').trim();
  if (site) nova.site = site;
  if (cepL.length === 9) nova.cep = cepL;  // O CEP e o endereço da loja, para a busca com IA
  if (endL) nova.endereco = endL;
  estado.lojas.adicionar.push(nova); limpaNovaLoja();
  var aviso = !iaOn() ? '"' + nome + '" adicionada.' : '"' + nome + '" entra na próxima busca' + (site ? ', com o encarte do site.' : '.');
  if (outro && JN){
    msg.className = 'hint ok'; msg.textContent = aviso;
    JN.foto = fotoJn();
    salvar('Adicionada. Pode adicionar a próxima.'); pintaLojas();
    $('novaLoja').focus({preventScroll:true});
    return;
  }
  JN && (JN.foto = null); fechaJanela();
  salvar(aviso); pintaLojas();
});
