/* Os preços dos jogos e os grátis. */
import { card, lbl } from "../components/header.js";
import { ic } from "../components/icons.js";
import { titleRow } from "../components/title-row.js";
import { render } from "../core/render.js";
import { S, answered, api, askAgainIn } from "../core/state.js";
import { ownerOnly } from "../core/theme.js";
import { day, plural } from "../helpers/format.js";
import { site } from "../shared/ai-usage.js";
import { asText, html, doMerge, live, chunks } from "../shared/lit.js";
import { MISSING, missingHtml, wasMissing } from "./home.js";
import { NEWS_ITEM_HOURS, whenNews } from "./more.js";
import { everyField, whoGets } from "./settings-options.js";

/* ----------: em Integrações, uma chave por loja (desligada de início; ligada, conectar), os Preços dos jogos e o Grátis na Epic; Mais › Biblioteca
   de jogos, onde nada entra sozinho na lista (a pessoa escolhe o Quero jogar ou o Jogando); o Menor preço na ficha; o Continuar jogando, o Em
   promoção e o Grátis na Epic no Agora */
const STORE_BRINGS = { steam: 'A biblioteca, as horas, as conquistas e a lista de desejos.', epic: 'A biblioteca e as horas.', gog: 'A biblioteca e as horas.',
  xbox: 'Os jogos que você jogou, quando jogou, as conquistas e as horas.', amazon: 'A biblioteca, também os jogos do Prime Gaming.',
  ea: 'A biblioteca e as horas.', ubisoft: 'A biblioteca.', battlenet: 'Os jogos da sua conta.',
  psn: 'Os jogos comprados e jogados, as horas e os troféus.' };
const STORE_FORM = {
  steam: { txt: html`Crie a chave grátis na ${site('https://steamcommunity.com/dev/apikey', 'Steam')}, com <code>localhost</code> em Domínio. Cole aqui a chave e o endereço do seu perfil. O perfil precisa mostrar os jogos: em Privacidade, deixe os Detalhes do jogo como Público.`,
    campos: [['chave', 'Chave da Steam Web API', 'key', 'password', 'Cole aqui'], ['perfil', 'Seu perfil', 'user', 'text', 'steamcommunity.com/id/…']] },
  // A Epic e a GOG pelo site delas (a senha fica lá): a pessoa entra e cola o código ou o endereço do fim
  epic: { entrar: 'Entrar na Epic', txt: html`Toque em <b>Entrar na Epic</b> e entre com a sua conta, no site da Epic. Depois, copie tudo o que aparecer na página e cole aqui. O texto vale poucos minutos.`,
    campos: [['codigo', 'O texto da Epic', 'key', 'text', 'Cole aqui']] },
  gog: { entrar: 'Entrar na GOG', txt: html`Toque em <b>Entrar na GOG</b> e entre com a sua conta, no site da GOG. No fim, a página fica em branco. Copie o endereço da página, que começa com <code>embed.gog.com/on_login_success</code>, e cole aqui.`,
    campos: [['codigo', 'Endereço copiado', 'globe', 'text', 'https://embed.gog.com/on_login_success…']] },
  // O Xbox (a conta da Microsoft) e a Amazon, também pelo endereço do fim
  xbox: { entrar: 'Entrar na Microsoft', txt: html`Toque em <b>Entrar na Microsoft</b> e entre com a conta do Xbox, no site da Microsoft. No fim, a página fica em branco. Copie o endereço da página, que começa com <code>login.live.com/oauth20_desktop.srf</code>, e cole aqui.`,
    campos: [['codigo', 'Endereço copiado', 'globe', 'text', 'https://login.live.com/oauth20_desktop.srf?code=…']] },
  amazon: { entrar: 'Entrar na Amazon', txt: html`Toque em <b>Entrar na Amazon</b> e entre com a sua conta, no site da Amazon. No fim, a Amazon abre a página inicial. Copie o endereço da página, que tem <code>openid.oa2.authorization_code</code>, e cole aqui.`,
    campos: [['codigo', 'Endereço copiado', 'globe', 'text', 'https://www.amazon.com/?openid.oa2.authorization_code=…']] },
  // A EA (o texto do acesso, que vale poucas horas) e a Ubisoft (o e-mail e a senha só neste pedido)
  ea: { entrar: 'Pegar o acesso da EA', txt: html`Entre primeiro no site da EA, <b>ea.com</b>, neste navegador. Depois, toque em <b>Pegar o acesso da EA</b>, copie tudo o que aparecer na página e cole aqui. O acesso vale poucas horas: para ler de novo, repita.`,
    campos: [['codigo', 'O texto da EA', 'key', 'text', 'Cole aqui']] },
  ubisoft: { txt: html`O e-mail e a senha vão direto para a Ubisoft, só neste pedido, e não ficam guardados. Se a conta pedir o código de 2 etapas, ponha o código e toque em <b>Conectar</b> de novo.`,
    campos: [['email', 'E-mail da conta Ubisoft', 'user', 'email', 'voce@exemplo.com'], ['senha', 'Senha', 'key', 'password', ''], ['codigo2', 'Código de 2 etapas', 'phone', 'text', '123456']] },
  // A lista copiada da conta; colada: só muda quando a pessoa cola de novo
  battlenet: { colada: true, entrar: 'Abrir a lista da Battle.net', txt: html`Entre primeiro na sua conta, em ${site('https://account.battle.net', 'account.battle.net')}, neste navegador. Depois, toque em <b>Abrir a lista da Battle.net</b>, copie tudo o que aparecer na página e cole aqui. Só o nome dos jogos fica guardado.`,
    campos: [['codigo', 'O texto da Battle.net', 'key', 'text', 'Cole aqui']] },
  // O texto do acesso vale como a senha (some em pontinhos e não fica guardado)
  psn: { entrar: 'Pegar o acesso da PlayStation', txt: html`Entre primeiro na sua conta, em ${site('https://www.playstation.com/pt-br/', 'playstation.com')}, neste navegador. Depois, toque em <b>Pegar o acesso da PlayStation</b>, copie tudo o que aparecer na página e cole aqui. Não saia da conta no site: sair cancela o acesso.`,
    campos: [['codigo', 'O texto da PlayStation', 'key', 'password', 'Cole aqui']] },
};
export const STORE_NAME = { steam: 'Steam', epic: 'Epic', gog: 'GOG', xbox: 'Xbox', amazon: 'Amazon', ea: 'EA', ubisoft: 'Ubisoft', battlenet: 'Battle.net', psn: 'PlayStation' };
export const LIBRARY_STATUS = { quero: 'Quero jogar', jogando: 'Jogando', acompanhando: 'Acompanhando', visto: 'Jogado' };
export const storesL = () => S.e.lojas.lojas;
export const libraryOn = () => !!(S.e && S.e.ajustes.tipos.jogo && storesL().some(x => x.ligada));
export const preOn = () => !!(S.e && S.e.ajustes.tipos.jogo && S.e.ajustes.precos);
export const graOn = () => !!(S.e && S.e.ajustes.tipos.jogo && S.e.ajustes.gratis);
export const hoursTxt = m => m == null ? '' : m < 60 ? (m ? `${m} min` : 'não jogou') : m >= 600 ? `${Math.round(m / 60)} h` : `${(m / 60).toFixed(1).replace('.', ',')} h`;
export const money = (v, currency) => new Intl.NumberFormat('pt-BR', { style: 'currency', currency: currency }).format(v);
const inStore = x => (x.loja ? ` na ${x.loja}` : '');
export const cutoffTxt = x => (x.corte ? ` (−${x.corte}%)` : '');
export const untilTxt = iso => 'até ' + new Date(iso + ':00Z').toLocaleDateString('pt-BR', { day: '2-digit', month: '2-digit' });
const monthYear = iso => new Date(iso.slice(0, 10) + 'T12:00:00').toLocaleDateString('pt-BR', { month: 'short', year: 'numeric' }).replace('.', '').replace(' de ', ' ');
const swSettings = (k, name, txt, iconName) => html`<div class="line-sw"><div><b>${ic(iconName, 'ic-s')}${name}</b><span>${txt}</span></div>
      <button class="sw${S.e.ajustes[k] ? ' on' : ''}" data-a="aj" data-k="${k}" role="switch" aria-checked="${!!S.e.ajustes[k]}" aria-label="${name}"></button></div>`;
// Um cartão só, com uma chave por loja; ligada, o quadro dela abre logo abaixo (eram sete cartões, cada um com o nome repetido na chave)
function storeBlock(x) {
  const k = 'loja_' + x.id;
  let h = doMerge(swSettings(k, x.nome, STORE_BRINGS[x.id], 'library'));
  if (S.e.ajustes[k] && x.conectada && STORE_FORM[x.id].colada) {
    h = doMerge(h, html`<div class="sub-box"><p class="status${x.atualizando ? ' manual' : ''}" role="status">${x.atualizando || !x.em ? 'Lendo a lista…' : `${plural(x.jogos, 'jogo', 'jogos')}, da lista colada ${whenNews(x.em)}.`}</p>
        ${S.lojaColar === x.id ? storeForm(x) : html`<p class="lead">Comprou um jogo na ${x.nome}? Cole a lista de novo.</p>
        <div class="actions two-cols"><button class="btn risk" data-a="loja-sair" data-v="${x.id}">${ic('unlink', 'ic-s')}Desconectar</button><button class="btn out" data-a="loja-colar" data-v="${x.id}">${ic('refresh', 'ic-s')}Colar de novo</button></div>`}</div>`);
  } else if (S.e.ajustes[k]) {
    const st = x.atualizando ? `Lendo a biblioteca da ${x.nome}…` : x.erro ? x.erro
      : x.em ? `${plural(x.jogos, 'jogo', 'jogos')}${x.desejos ? ` e ${x.desejos} na lista de desejos` : ''}, lidos ${whenNews(x.em)}.${x.faltam ? ` ${x.faltam === 1 ? 'Falta 1, que entra sozinho' : `Faltam ${x.faltam}, que entram sozinhos`} nos próximos minutos.` : ''}${x.so ? ` O ${x.nome} só dá os ${x.so.toLocaleString('pt-BR')} últimos.` : ''}` : 'Lendo a biblioteca…';
    h = doMerge(h, html`<div class="sub-box">${x.conectada ? html`<p class="lead">Conectada como <b>${x.conta}</b>${x.fim ? ` · ${asText(x.fim)}` : ''}</p>
        <p class="status${x.atualizando ? ' manual' : x.erro ? ' error' : ''}" role="status">${st}</p>
        <div class="actions two-cols"><button class="btn risk" data-a="loja-sair" data-v="${x.id}">${ic('unlink', 'ic-s')}Desconectar</button><button class="btn out" data-a="loja-atualizar" data-v="${x.id}" ?disabled=${x.atualizando}>${ic('refresh', 'ic-s')}Ler de novo</button></div>`
      : chunks([x.erro ? html`<p class="status error" role="status">${x.erro}</p>` : '', storeForm(x)])}</div>`);
  }
  return html`<div class="store" id="store-${x.id}">${h}</div>`;
}
function storeForm(x) {
  const f = STORE_FORM[x.id];
  return html`<p class="lead">${f.txt}</p>${f.entrar ? html`<div class="actions"><button class="btn out" data-a="loja-entrar" data-v="${x.id}">${ic('external-link', 'ic-s')}${f.entrar}</button></div>` : ''}
      ${f.campos.map(([k, n, i, tp, ph]) => html`<div class="form-field">${lbl(i, n, `f-${x.id}-${k}`)}<input class="inp" id="f-${x.id}-${k}" data-loja="${x.id}" type="${tp}" autocomplete="${tp === 'password' ? 'new-password' : 'off'}" spellcheck="false" autocapitalize="off" placeholder="${ph}"></div>`)}
      <div class="actions${x.conectada ? ' two-cols' : ''}">${x.conectada ? html`<button class="btn out" data-a="loja-colar" data-v="">${ic('x', 'ic-s')}Cancelar</button>` : ''}<button class="btn pri" data-a="loja-conectar" data-v="${x.id}">${ic('check', 'ic-s')}${x.conectada ? 'Salvar a lista' : 'Conectar'}</button></div>`;
}
function pricesCard() {
  const a = S.e.ajustes, it = S.e.lojas.itad, show = !it.chave || S.trocarITAD;
  let h = doMerge(swSettings('precos', 'Menor preço', `O menor preço de agora e o de todos os tempos dos jogos em Quero jogar${a.loja_steam ? ' e na lista de desejos da Steam' : ''}.`, 'percent'));
  if (a.precos) {
    loadPre();
    const P = S.pre, opt = (v, n, current) => html`<option value="${v}" .selected=${live(String(v) === String(current))}>${n}</option>`;
    const st = !P ? MISSING.has('precos') ? missingHtml('precos') : '' : P.ativo ? html`<p class="status manual" role="status">Conferindo os preços…</p>` : P.erro ? html`<p class="status error" role="status">${P.erro}</p>`
      : P.ultima.at ? html`<p class="status" role="status">${`Última conferência ${whenNews(P.ultima.at)}: ${plural(P.ultima.jogos, 'jogo', 'jogos')}, ${P.ultima.promo ? plural(P.ultima.promo, 'em promoção', 'em promoção') : 'nenhum em promoção'}.${P.faltam ? ` ${P.faltam === 1 ? 'Falta 1 jogo' : `Faltam ${P.faltam} jogos`}: a conferência continua sozinha.` : ''}`}</p>` : '';
    h = doMerge(h, html`<div class="sub-box"><p class="lead">Com a chave grátis do ${site('https://isthereanydeal.com/apps/my/', 'IsThereAnyDeal')}, os preços vêm das lojas do Brasil, em reais. Sem a chave, vêm em dólar.</p>
        ${it.chave && !show ? html`<p class="lead">Chave do IsThereAnyDeal ${it.fim}</p>` : ''}${ownerOnly(show ? html`<div class="form-field">${lbl('key', 'Chave do IsThereAnyDeal', 'f-itad')}<input class="inp" id="f-itad" type="password" autocomplete="new-password" spellcheck="false" placeholder="Cole aqui (se quiser)"></div>
          <div class="actions${it.chave ? ' two-cols' : ''}">${it.chave ? html`<button class="btn out" data-a="itad-cancelar">${ic('x', 'ic-s')}Cancelar</button>` : ''}<button class="btn pri" data-a="itad-salvar">${ic('check', 'ic-s')}Salvar a chave</button></div>`
      : html`<div class="actions two-cols"><button class="btn risk" data-a="itad-apagar">${ic('trash', 'ic-s')}Apagar</button><button class="btn out" data-a="itad-trocar">${ic('key', 'ic-s')}Trocar</button></div>`)}
        ${everyField('pre_cada')}
        ${a.pre_cada ? html`<div class="form-field">${lbl('clock', 'Horário', 'pre-hora')}<select class="inp select" id="pre-hora" data-ic="clock">${NEWS_ITEM_HOURS.map(x => opt(x, x, a.pre_hora))}</select></div>` : ''}
        ${st}<div class="actions"><button class="btn out" data-a="pre-conferir" ?disabled=${P && P.ativo}>${ic('refresh', 'ic-s')}Conferir agora</button></div>
        ${a.pre_cada ? swSettings('pre_aviso', 'Avisar no celular', 'Quando um jogo que vocês querem chega perto do menor preço de todos.', 'send') : ''}
        ${a.pre_cada && a.pre_aviso ? html`<div class="sub-box">${whoGets('pre')}</div>` : ''}</div>`);
  }
  return card('precos', 'percent', 'Preços dos jogos', h);
}
function freeCard() {
  const a = S.e.ajustes;
  let h = doMerge(swSettings('gratis', 'Grátis na Epic', 'Os jogos grátis da semana na Epic aparecem no Agora, com a data de fim.', 'gift'));
  if (a.gratis) h = doMerge(h, html`<div class="sub-box">${swSettings('gra_aviso', 'Avisar no celular', 'Quando aparece um jogo grátis novo.', 'send')}${a.gra_aviso ? html`<div class="sub-box">${whoGets('gra')}</div>` : ''}</div>`);
  return card('gratis', 'gift', 'Grátis na Epic', h);
}
// as lojas, os preços e o grátis, só com os jogos ligados (o Opção desligada some de tudo)
const storesCard = () => card('lojas', 'library', 'Lojas de jogos', html`<p class="lead">Ligue as lojas que a casa usa. Os jogos aparecem em Mais › Biblioteca de jogos.</p>${storesL().map(storeBlock)}`);
export const storeCards = () => (S.e.ajustes.tipos.jogo ? chunks([storesCard(), pricesCard(), freeCard()]) : '');
export function loadPre(force) {
  if (!(preOn() || graOn()) || S.prePedindo || ((S.pre || MISSING.has('precos')) && !force)) return;
  S.prePedindo = true;
  MISSING.delete('precos');
  api.get('precos').then(r => { S.pre = r; }).catch(err => wasMissing('precos', err, () => loadPre(true))).finally(() => { S.prePedindo = false; render(); watchStores(); });
}
export function loadLibrary(force) {
  if (!libraryOn() || S.bibPedindo || ((S.bib || S.bibErro) && !force)) return;  // Sem conexão, pedia de novo sem parar
  S.bibPedindo = true;
  api.get('biblioteca').then(r => { S.bib = r; S.bibErro = ''; }).catch(err => { S.bibErro = err.message; }).finally(() => { S.bibPedindo = false; render(); });
}
// lendo uma loja ou conferindo os preços: a tela pergunta de 2 em 2 s, e menos sem conexão
export function watchStores() {
  if (S.lojaTimer || !(storesL().some(x => x.atualizando) || (S.pre && S.pre.ativo))) return;
  S.lojaTimer = setTimeout(async () => {
    S.lojaTimer = 0;
    const before = storesL().some(x => x.atualizando), preBefore = S.pre && S.pre.ativo;
    try {
      S.e.lojas = await api.get('lojas');
      if (preBefore) S.pre = await api.get('precos');
      if (before && !storesL().some(x => x.atualizando)) { S.bib = null; S.pre = null; }
      answered('lojas', true);
    } catch { answered('lojas', false); }  // a próxima volta tenta de novo
    render();
    watchStores();
  }, askAgainIn('lojas'));
}
export const priceOf = k => (preOn() && S.pre && S.pre.jogos[k]) || null;
export const shortPrice = p => (p.atual ? money(p.atual.valor, p.atual.moeda) + inStore(p.atual) + cutoffTxt(p.atual) : 'Sem oferta agora');
export function priceHtml(p) {
  const a = p.atual, m = p.menor;
  return html`<dl class="where-to"><div><dt>Agora</dt><dd>${a ? chunks([a.link ? site(a.link, money(a.valor, a.moeda)) : money(a.valor, a.moeda), inStore(a) + cutoffTxt(a)]) : 'Sem oferta'}</dd></div>
      ${m ? html`<div><dt>Menor de todos</dt><dd>${money(m.valor, m.moeda) + inStore(m)}${m.em ? `, ${asText(monthYear(m.em))}` : ''}</dd></div>` : ''}</dl>
      ${p.promo ? html`<p class="prices-promo">${ic('zap', 'ic-s')}Em promoção: perto do menor preço de todos.</p>` : ''}`;
}
export const prefilledCredit = () => (S.pre.fonte === 'itad' ? html`Preços do ${site('https://isthereanydeal.com', 'IsThereAnyDeal')}, no Brasil` : html`Preços da ${site('https://www.cheapshark.com', 'CheapShark')}, em dólar`);
// a ficha de um jogo em Quero jogar: o melhor preço de agora e o menor de todos (os que a casa já tem numa loja ficam de fora)
export function priceField(t) {
  if (!preOn() || t.tipo !== 'jogo') return '';
  loadPre();
  const p = priceOf(t.id);
  if (!p && !(S.pre && S.pre.alvos.includes(t.id))) return '';
  return html`<div class="form-field" data-resumo="${p ? shortPrice(p) : 'sem preço'}">${lbl('percent', 'Menor preço')}${p ? priceHtml(p) : html`<p class="empty-text">Sem preço. Vem na próxima conferência.</p>`}
      <p class="credit">${prefilledCredit()}${p && p.em ? `, de ${asText(day(p.em.slice(0, 10)))}` : ''}.</p></div>`;
}
export function promoNow() {
  loadPre();
  const promo = S.pre ? Object.entries(S.pre.jogos).filter(([, p]) => p.promo) : [];
  if (!promo.length) return '';
  const byId = new Map(S.e.titulos.map(t => [t.id, t]));
  return card('promocao', 'zap', html`Em promoção <span class="cont">${promo.length}</span>`, html`<ul class="headings">${promo.map(([k, p]) => (byId.has(k) ? titleRow(byId.get(k), { dest: true, sub: shortPrice(p) })
    : html`<li class="line-heading"><a class="heading" href="${p.atual.link}" target="_blank" rel="noopener noreferrer"><span class="t-txt"><span class="t-l1"><b>${p.nome}</b></span><small class="dest">${shortPrice(p)}</small></span>${ic('external-link', 'ic-s')}</a></li>`))}</ul>`, 'Em promoção');
}
