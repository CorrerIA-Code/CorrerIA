/* As linhas de Mais fontes de preço, em Configurações › Integrações: o nome, o texto, os campos da chave e os botões de cada serviço. */
import { drawIcon } from "../components/icons.js";
import * as icons from "../shared/icon-set.js";
import { draw, html } from "../shared/lit.js";

function siteLink(href, name){ return html`<a class="site" href=${href} target="_blank" rel="noopener noreferrer">${name}</a>`; }
function optionRow(id, title, text){ return html`<div><h3 class="set-t"><label for=${id}>${title}</label></h3><p class="sec-meta">${text}</p></div><input type="checkbox" class="switch" role="switch" id=${id}>`; }
/* Cada serviço, pelo data-fonte da linha dele (a ordem é a da tela: a que traz mais preços primeiro; as de mapa, no cartão delas). p: o começo dos ids; about: a frase da linha fechada; service: o nome no servidor; who: com quem se testa; gone: o aviso do Apagar. app e password: o
   app e a senha; key: a chave só; missing: o que falta escrever. quota: o que já se usou do mês; before e after: o que só ele tem, antes e depois dos botões. O Google e o Mercado Livre,
   com partes só deles, ficam inteiros no HTML: aqui, só o que os botões usam */
export var PRICE_SOURCES = {
  serp:{p:'sp', status:'spSt', service:'serpapi', who:'o SerpApi', gone:'Chave do SerpApi apagada', name:'SerpApi', about:'Amazon, Google Shopping e Mercado Livre, e a nota no Reclame Aqui. Grátis, até o limite do mês.', icon:icons.ZOOM_IN, quota:true,
    text:html`Traz os preços da Amazon, do Google Shopping e do Mercado Livre, e a nota das lojas no Reclame Aqui. A chave grátis fica em ${siteLink('https://serpapi.com/users/sign_up?plan=free', 'serpapi.com')}.`,
    key:{label:'Chave', missing:'Cole a chave do SerpApi.'},
    before:html`<div class="sub-box api-sub" id="spOpts" hidden><p class="api-sub-heading">Onde o SerpApi é usado no EconomIA</p>${[
      ['spShopping', 'Google Shopping na busca de preços', 'Busca preços da sua lista em várias lojas do Brasil de uma vez.'],
      ['spAmazon', 'Amazon Brasil na busca de preços', 'Busca preços da sua lista na Amazon Brasil para o seu CEP, com frete Prime.'],
      ['spMl', 'Mercado Livre na busca de preços', 'Busca preços da sua lista no Mercado Livre, só de produtos novos.']].map(function(o){ return html`<div class="set-row">${optionRow(o[0], o[1], o[2])}</div>`; })}</div>`},
  shopee:{p:'sh', status:'shSt', service:'shopee', who:'a Shopee', gone:'Chaves da Shopee apagadas', name:'Shopee', about:'Os preços da Shopee. Com uma conta de afiliado.', icon:icons.SHOPEE,
    text:html`Os preços da Shopee entram nas buscas. O App ID e a senha ficam em ${siteLink('https://affiliate.shopee.com.br/', 'affiliate.shopee.com.br')} › Open API.`,
    app:{label:'App ID', field:'app_id', missing:'Escreva o App ID.'}, password:{label:'Senha (Secret)', missing:'Falta a senha.'}},
  ali:{p:'al', status:'alSt', service:'aliexpress', who:'o AliExpress', gone:'Chaves do AliExpress apagadas', name:'AliExpress', about:'Os preços do AliExpress. Grátis, com uma conta de afiliado.', icon:icons.GLOBE,
    text:html`Os preços do AliExpress entram nas buscas. O App Key e o App Secret ficam em ${siteLink('https://openservice.aliexpress.com/', 'openservice.aliexpress.com')}, com a conta de afiliado de ${siteLink('https://portals.aliexpress.com/', 'portals.aliexpress.com')}.`,
    app:{label:'App Key', field:'app_key', missing:'Escreva o App Key.'}, password:{label:'App Secret', missing:'Falta o App Secret.'}},
  insta:{p:'i', status:'iSt', service:'instagram', who:'o Instagram', gone:'Chave do Instagram apagada', name:'Instagram', about:'Os encartes que as lojas postam. Com uma conta profissional.', icon:icons.INSTAGRAM,
    text:html`Lê os encartes que as lojas postam no Instagram. Você precisa de uma conta profissional do Instagram ligada a uma página do Facebook. A chave de acesso fica em ${siteLink('https://developers.facebook.com/tools/explorer', 'developers.facebook.com')} › Explorador da Graph API.`,
    key:{label:'Chave de acesso', field:'token', missing:'Cole a chave de acesso da Meta.'}, after:html`<p class="hint">O @ da loja vem do mapa, ou escreva em Adicionar site, na loja.</p>`},
  brave:{p:'b', status:'bSt', service:'brave', who:'o Brave', gone:'Chave do Brave apagada', name:'Brave Search', about:'O site das lojas que o mapa não traz. Pede cartão.', icon:icons.SEARCH, quota:true,
    text:html`Acha o site das lojas que o mapa não traz. A chave fica em ${siteLink('https://api-dashboard.search.brave.com/', 'api-dashboard.search.brave.com')}. O Brave pede um cartão e dá um crédito por mês: quanto é e quanto resta, o site do Brave mostra.`,
    key:{label:'Chave', field:'key', missing:'Cole a chave do Brave.'}},
  ml:{p:'ml', status:'mlSt', service:'ml', who:'o Mercado Livre', gone:'Mercado Livre desligado', password:{}},
  // O caminho de carro com o trânsito sem o Google: a Hora de sair do CronologIA e a ordem do Roteiro
  tomtom:{p:'t', status:'tSt', service:'tomtom', who:'o TomTom', gone:'Chave do TomTom apagada', name:'TomTom', about:'O tempo de carro com o trânsito. Grátis, sem cartão.', icon:icons.CAR_FRONT,
    text:'O tempo de carro com o trânsito, sem o Google e sem cartão: a hora de sair do CronologIA e a melhor ordem do Roteiro.', key:{label:'Chave', field:'key', missing:'Cole a chave do TomTom.'},
    after:html`<div class="set-row" id="t-leave" hidden>${optionRow('option-leave-t', 'Hora de sair do CronologIA', 'O CronologIA avisa a hora de sair, com o trânsito. O EconomIA para antes do limite grátis do mês.')}</div>
      <div id="tLimits" hidden></div>
      <details class="ml-how-to" id="t-how-to"><summary>${drawIcon(icons.CHEVRON_RIGHT, 't-ic last-ic')}${drawIcon(icons.KEY, 't-ic last-ic')}Como conseguir a chave do TomTom</summary><ol class="instructions">
        <li>Crie uma conta grátis em <b>${siteLink('https://developer.tomtom.com/', 'developer.tomtom.com')}</b>.</li><li>Abra o painel da conta e copie a chave.</li><li>Cole aqui e toque em <b>Salvar e testar</b>.</li></ol></details>`},
  google:{p:'g', status:'gSt', service:'google', who:'o Google', gone:'Chave do Google apagada', key:{field:'key', missing:'Cole a chave do Google.'}}};

// o campo do que é segredo: a chave ou a senha
export function secretField(s){ return s.p + (s.key ? '-key' : '-password'); }
function secretRow(s){
  var id = secretField(s);
  return html`<label for=${id}><span>${(s.key || s.password).label} <span class="chip seal" id="${id}-ok" hidden>Guardada</span></span><input class="field" id=${id} type="password" autocomplete=${s.key ? 'off' : 'new-password'} spellcheck="false"></label>`;
}
function sourceRow(s, heading){
  var p = s.p, appRow = s.app ? html`<label for="${p}-app">${s.app.label}<input class="field" id="${p}-app" inputmode="numeric" autocomplete="off" spellcheck="false"></label>` : '';
  return html`<button type="button" class="grouping-l" tabindex="-1" aria-expanded="false">${drawIcon(s.icon)}<span id=${heading}>${s.name}</span><span class="grouping-val"></span></button>${s.about ? html`<p class="source-says">${s.about}</p>` : ''}
    <div class="source-c"><p class="sec-meta">${s.text}</p><p class="ai-st" id=${s.status}></p>${s.quota ? html`<div id="${p}-quota" hidden></div>` : ''}<div class="sh-row">${appRow}${secretRow(s)}</div>${s.before || ''}
      <div class="row-form"><button type="button" class="btn" id="${p}-save">Salvar e testar</button><button type="button" class="ghost big" id="${p}-test">Testar</button><button type="button" class="ghost big risk" id="${p}-delete" hidden>Apagar</button></div>${s.after || ''}</div>`;
}
Array.from(document.querySelectorAll('.sources > .source:empty')).forEach(function(row){ draw(sourceRow(PRICE_SOURCES[row.dataset.fonte], row.getAttribute('aria-labelledby')), row); });
