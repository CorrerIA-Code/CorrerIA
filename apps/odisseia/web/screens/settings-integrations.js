/* Configurações › Integrações. */
import { stashes } from "../components/fields.js";
import { card, lbl } from "../components/header.js";
import { ic } from "../components/icons.js";
import { willLeave } from "../components/title-row.js";
import { render } from "../core/render.js";
import { S, answered, api, askAgainIn } from "../core/state.js";
import { ownerOnly } from "../core/theme.js";
import { day, togetherList, enabled, plural, kindsOn } from "../helpers/format.js";
import { site } from "../shared/ai-usage.js";
import { ofHome } from "../shared/house.js";
import { asText, html, excerpts } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { MISSING, missingHtml, wasMissing } from "./home.js";
import { preOn } from "./prices.js";
import { hasStream } from "./search.js";

export function tmdbCard() {
  const t = S.e.tmdb, show = !t.chave || S.trocarChave, { filme, serie } = S.e.ajustes.tipos;
  return card('tmdb', 'film', `${filme && serie ? 'Filmes e séries' : filme ? 'Filmes' : 'Séries'} (TMDB)`, html`<p class="lead">Com a chave grátis do ${site('https://www.themoviedb.org/signup', 'TMDB')}, o OdisseIA acha ${kindsOn({ filme: 'os filmes', serie: 'as séries' })}, as capas e onde assistir. Peça a chave de uso pessoal em ${site('https://www.themoviedb.org/settings/api', 'Configurações › API')}, no site do TMDB.</p>
      <p class="credit">O OdisseIA usa a API do TMDB, mas não é endossado nem certificado pelo TMDB. Onde assistir: dados da ${site('https://www.justwatch.com/br', 'JustWatch')}.</p>
      ${t.chave ? html`<p class="status${t.erro ? ' error' : ''}">${t.erro ? t.erro : `Chave ${asText(t.fim)} · funcionando`}</p>` : ''}
      ${ownerOnly(show ? html`<div class="form-field">${lbl('key', 'Chave da API ou token de leitura', 'f-key')}<input class="inp" id="f-key" type="password" autocomplete="off" spellcheck="false" placeholder="Cole aqui"></div>
        <div class="actions${t.chave ? ' two-cols' : ''}">${t.chave ? html`<button class="btn out" data-a="chave-cancelar">${ic('x', 'ic-s')}Cancelar</button>` : ''}<button class="btn pri" data-a="chave-salvar">${ic('check', 'ic-s')}Salvar e testar</button></div>`
      : html`<div class="actions two-cols"><button class="btn risk" data-a="chave-apagar">${ic('trash', 'ic-s')}Apagar</button><button class="btn pri" data-a="chave-trocar">${ic('key', 'ic-s')}Trocar</button></div>`)}`);
}
// Os jogos vêm do IGDB (da Twitch), com o Client ID e o Client Secret de um app grátis no Twitch Developers
export function igdbCard() {
  const t = S.e.igdb, show = !t.chave || S.trocarIGDB;
  return card('igdb', 'gamepad', 'Jogos (IGDB)', html`<p class="lead">Com um app grátis da Twitch, o OdisseIA acha os jogos e as capas.</p>
      ${t.chave ? html`<p class="status${t.erro ? ' error' : ''}">${t.erro ? t.erro : `Client ID ${asText(t.fim)} · funcionando`}</p>` : ''}
      ${ownerOnly(show ? html`<div class="instructions-box"><b>Como configurar</b><ol class="instructions">
          <li>Ligue a verificação em duas etapas na conta da Twitch.</li>
          <li>No ${site('https://dev.twitch.tv/console/apps/create', 'Twitch Developers')}, crie um app com o endereço <code>http://localhost</code> e a categoria Application Integration.</li>
          <li>Cole aqui o Client ID e um Client Secret novo.</li></ol></div>
        <div class="form-field">${lbl('key', 'Client ID', 'f-igdb-id')}<input class="inp" id="f-igdb-id" type="text" autocomplete="off" spellcheck="false" autocapitalize="off" placeholder="Cole aqui"></div>
        <div class="form-field">${lbl('key', 'Client Secret', 'f-igdb-secret')}<input class="inp" id="f-igdb-secret" type="password" autocomplete="off" spellcheck="false" placeholder="Cole aqui"></div>
        <div class="actions${t.chave ? ' two-cols' : ''}">${t.chave ? html`<button class="btn out" data-a="igdb-cancelar">${ic('x', 'ic-s')}Cancelar</button>` : ''}<button class="btn pri" data-a="igdb-salvar">${ic('check', 'ic-s')}Salvar e testar</button></div>`
      : html`<div class="actions two-cols"><button class="btn risk" data-a="igdb-apagar">${ic('trash', 'ic-s')}Apagar</button><button class="btn pri" data-a="igdb-trocar">${ic('key', 'ic-s')}Trocar</button></div>`)}`);
}
// A chave grátis do Movie of the Night, que diz o dia em que cada título sai do streaming
export function outflowsCard() {
  const t = S.e.saidas, show = !t.chave || S.trocarSaidas, n = S.e.titulos.filter(willLeave).length;
  return card('saidas', 'hourglass', 'O que vai sair do streaming', html`<p class="lead">O que a casa quer ver ganha um aviso, como «Netflix: sai em 5 dias». A chave do ${site('https://developers.movieofthenight.com', 'Movie of the Night')} é grátis.</p>
      ${t.chave ? html`<p class="status${t.erro ? ' error' : ''}">${t.erro ? t.erro : `Chave ${asText(t.fim)} · ${!hasStream() ? 'funcionando' : !t.lida ? 'vendo o que sai…' : n ? plural(n, 'título da lista vai sair', 'títulos da lista vão sair') : 'nada da lista vai sair neste mês'}`}</p>${hasStream() ? '' : html`<p class="note-text">Marque os streamings da casa em Opções.</p>`}` : ''}
      ${ownerOnly(show ? html`<div class="form-field">${lbl('key', 'Chave de API', 'f-outflows')}<input class="inp" id="f-outflows" type="password" autocomplete="off" spellcheck="false" placeholder="Cole aqui"></div>
        <div class="actions${t.chave ? ' two-cols' : ''}">${t.chave ? html`<button class="btn out" data-a="saidas-cancelar">${ic('x', 'ic-s')}Cancelar</button>` : ''}<button class="btn pri" data-a="saidas-salvar">${ic('check', 'ic-s')}Salvar e testar</button></div>`
      : html`<div class="actions two-cols"><button class="btn risk" data-a="saidas-apagar">${ic('trash', 'ic-s')}Apagar</button><button class="btn pri" data-a="saidas-trocar">${ic('key', 'ic-s')}Trocar</button></div>`)}`);
}
// Quanto da cota do dia já foi, com a barra
function quotaBar(q, unit) {
  if (!q || !q.limite) return '';
  const used = Math.max(0, Number(q.usadas) || 0), limit = Math.max(1, Number(q.limite)), left = Math.max(0, Number(q.restam != null ? q.restam : limit - used) || 0);
  const percent = Math.min(100, Math.round((used * 100) / limit)), tone = percent >= 90 || left === 0 ? ' error' : percent >= 70 ? ' notice' : '', n = x => x.toLocaleString('pt-BR');
  return html`<div class="api-quota${tone}"><div class="api-quota-top"><span class="api-quota-k">Usado hoje</span><b class="api-quota-v">${n(used)} de ${n(limit)} ${unit}</b><span class="api-quota-r">restam ${n(left)}</span></div><div class="api-quota-bar" aria-hidden="true"><i style="width:${percent}%"></i></div></div>`;
}
// O limite do dia que a pessoa põe no lugar do da tabela. route: o do servidor; name: onde a resposta traz o cartão
const limitField = (id, route, name, unit, quota, note) => html`<div class="form-field">${lbl('gauge', `Limite de ${unit} por dia`, id)}<input class="inp" id="${id}" type="text" inputmode="numeric" autocomplete="off" maxlength="7" placeholder="${String((quota || {}).padrao || '')}" .value=${String((quota || {}).proprio || '')} @change=${async ev => {
    const limit = Number(ev.target.value.replace(/\D/g, '')) || null;
    try { S.e[name] = (await api.post(route, { limite: limit }))[name]; toast(limit ? `Até ${limit.toLocaleString('pt-BR')} ${unit} por dia` : 'Voltou ao limite da tabela'); } catch (err) { toast(err.message); }
    render();
  }}>
          <p class="note-text">${note}</p></div>`;
// As notas do IMDb, do Rotten Tomatoes e do Metacritic na ficha, com a chave grátis da OMDb
export function omdbCard() {
  const t = S.e.omdb || {}, editing = !t.chave || S.changeOmdb;
  return card('omdb', 'star', `Notas ${kindsOn({ filme: 'dos filmes', serie: 'das séries' })} (OMDb)`, html`<p class="lead">A ficha mostra as notas do IMDb, do Rotten Tomatoes e do Metacritic.</p>
      ${t.chave ? html`<p class="status${t.erro ? ' error' : ''}">${t.erro ? t.erro : `Chave ${asText(t.fim)} · funcionando`}</p>${quotaBar(t.cota, 'consultas')}` : ''}
      ${ownerOnly(editing ? html`<div class="instructions-box"><b>Como configurar</b><ol class="instructions">
          <li>Em ${site('https://www.omdbapi.com/apikey.aspx', 'omdbapi.com › API Key')}, escolha <b>FREE</b> e escreva o seu e-mail.</li>
          <li>Abra o e-mail deles e toque no link que ativa a chave.</li>
          <li>Cole a chave aqui e toque em <b>Salvar e testar</b>.</li></ol></div>
        <div class="form-field">${lbl('key', 'Chave da API', 'f-omdb')}<input class="inp" id="f-omdb" type="password" autocomplete="off" spellcheck="false" placeholder="Cole aqui"></div>
        <div class="actions${t.chave ? ' two-cols' : ''}">${t.chave ? html`<button class="btn out" data-a="omdb-cancel">${ic('x', 'ic-s')}Cancelar</button>` : ''}<button class="btn pri" data-a="omdb-save">${ic('check', 'ic-s')}Salvar e testar</button></div>`
      : html`${limitField('f-omdb-limit', 'omdb', 'omdb', 'consultas', t.cota, html`Sem um número aqui, vale o limite da chave grátis. Quem paga o ${site('https://www.patreon.com/join/omdb', 'Patreon da OMDb')} tem um limite maior.`)}
        <div class="actions two-cols"><button class="btn risk" data-a="omdb-delete">${ic('trash', 'ic-s')}Apagar</button><button class="btn pri" data-a="omdb-change">${ic('key', 'ic-s')}Trocar</button></div>`)}`);
}
// Os livros vêm do Google Books (a chave é opcional: sem ela, a cota grátis dividida com todo mundo) e da BrasilAPI
export function cardGB() {
  const t = S.e.gb, show = !t.chave || S.trocarGB;
  return card('gb', 'book-open', 'Livros (Google Books)', html`<p class="lead">O OdisseIA acha os livros pelo nome e pelo código de barras. A chave do ${site('https://console.cloud.google.com/apis/library/books.googleapis.com', 'Google Cloud')} é grátis e opcional. Sem a chave, o limite grátis é dividido com todo mundo e acaba cedo.</p>
      ${t.chave || t.erro ? html`<p class="status${t.erro ? ' error' : ''}">${t.erro ? t.erro : `Chave ${asText(t.fim)} · funcionando`}</p>` : ''}
      ${t.chave ? quotaBar(t.cota, 'buscas') : ''}
      ${ownerOnly(show ? html`<div class="form-field">${lbl('key', 'Chave de API', 'f-gb')}<input class="inp" id="f-gb" type="password" autocomplete="off" spellcheck="false" placeholder="Cole aqui"></div>
        <div class="actions${t.chave ? ' two-cols' : ''}">${t.chave ? html`<button class="btn out" data-a="gb-cancelar">${ic('x', 'ic-s')}Cancelar</button>` : ''}<button class="btn pri" data-a="gb-salvar">${ic('check', 'ic-s')}Salvar e testar</button></div>`
      : html`${limitField('f-gb-limit', 'googlebooks', 'gb', 'buscas', t.cota, html`Vazio, vale o limite normal do Google. O da sua chave aparece em ${site('https://console.cloud.google.com/apis/api/books.googleapis.com/quotas', 'Google Cloud › Cotas')}. Depois do limite, a busca para até o dia seguinte, sem cobrança.`)}
        <div class="actions two-cols"><button class="btn risk" data-a="gb-apagar">${ic('trash', 'ic-s')}Apagar</button><button class="btn pri" data-a="gb-trocar">${ic('key', 'ic-s')}Trocar</button></div>`)}`);
}
// Cada pessoa entra com a conta dela, e vê só a dela
function loadKindle(force) {
  if (S.kiPedindo || ((S.kindle || MISSING.has('kindle')) && !force)) return;
  S.kiPedindo = true;
  MISSING.delete('kindle');
  api.get('kindle').then(r => { S.kindle = r; answered('kindle', true); }).catch(err => { answered('kindle', false); wasMissing('kindle', err, () => loadKindle(true)); }).finally(() => { S.kiPedindo = false; render(); watchKindle(); });
}
export function watchKindle() {  // lendo: a tela pergunta de 2 em 2 s, e menos sem conexão
  if (S.kiTimer || !(S.kindle && S.kindle.lendo)) return;
  S.kiTimer = setTimeout(() => { S.kiTimer = 0; loadKindle(true); }, askAgainIn('kindle'));
}
function kindleTxt(k) {
  if (k.lendo) return 'Lendo o Kindle…';
  if (k.erro) return k.erro;
  const l = k.livro, pct = l && `${String(l.pct).replace('.', ',')}%`;
  if (!l) return 'Nenhum livro recente do Kindle está em Quero ler ou em Lendo.';
  return l.pagina ? `${l.nome}: página ${l.pagina} de ${l.paginas} (${pct}).` : `${l.nome}: ${pct}. Para marcar a página, ponha o total de páginas na ficha do livro.`;
}
export function kindleCard() {
  loadKindle();
  const k = S.kindle, country = S.kiPais || (k && k.pais) || 'br';
  const bt = (v, name) => html`<button class="choice${country === v ? ' on' : ''}" data-a="ki-pais" data-v="${v}" aria-pressed="${country === v}">${ic(country === v ? 'check' : 'globe', 'ic-s')}${name}</button>`;
  const body = !k ? (MISSING.has('kindle') ? missingHtml('kindle') : '')
    : !k.pessoa ? html`<p class="status">O OdisseIA não sabe quem é você. Entre com o seu login.</p>`
      : k.conectada ? html`<p class="lead">Conectado como <b>${k.conta}</b></p><p class="status${k.lendo ? ' manual' : k.erro ? ' error' : ''}" role="status">${kindleTxt(k)}</p>
          <div class="actions two-cols"><button class="btn risk" data-a="ki-sair">${ic('unlink', 'ic-s')}Desconectar</button><button class="btn out" data-a="ki-ler" ?disabled=${k.lendo}>${ic('refresh', 'ic-s')}Ler de novo</button></div>`
        : html`${k.erro ? html`<p class="status error" role="status">${k.erro}</p>` : ''}<div class="form-field">${lbl('globe', 'País da conta da Amazon')}<div class="choices" role="group" aria-label="País da conta da Amazon">${bt('br', 'Brasil')}${bt('us', 'Estados Unidos')}</div></div>
          <p class="lead">Toque em <b>Entrar na Amazon</b> e entre com a sua conta, no site da Amazon. No fim, copie o endereço da página, que tem <code>openid.oa2.authorization_code</code>, e cole aqui. O endereço vale poucos minutos.</p>
          <div class="actions"><button class="btn out" data-a="ki-entrar">${ic('external-link', 'ic-s')}Entrar na Amazon</button></div>
          <div class="form-field">${lbl('globe', 'Endereço copiado', 'f-kindle')}<input class="inp" id="f-kindle" type="text" autocomplete="off" spellcheck="false" autocapitalize="off" placeholder="https://www.amazon.com/ap/maplanding…"></div>
          <div class="actions"><button class="btn pri" data-a="ki-conectar">${ic('check', 'ic-s')}Conectar</button></div>`;
  return card('kindle', 'book-open', 'Kindle', html`<p class="lead">A página dos seus livros em Lendo acompanha o seu Kindle. Cada pessoa entra com a conta dela.</p>${body}`);
}
export function correrIACard() {
  const c = S.e.correria, u = c.ultimo;
  return card('correria', 'zap', 'CorrerIA', html`<div class="line-sw"><div><b>${ic('zap', 'ic-s')}Usar com o CorrerIA</b><span>Veja e mude a lista da casa pela Conversa do CorrerIA, pelo WhatsApp ou por outra IA.</span></div>
      <button class="sw${c.ligado ? ' on' : ''}" data-a="aj" data-k="correria" role="switch" aria-checked="${c.ligado}" aria-label="Usar com o CorrerIA"></button></div>
      ${/* ligado e sem uso, o que fazer, como nos outros apps */ ''}${c.ligado ? html`<p class="lead correria-usage">${u ? `Último uso: ${asText(u.app)}, ${asText(day(u.em.slice(0, 10)))} às ${asText(u.em.slice(11, 16))}.` : 'Nenhum pedido. Faça um pedido na Conversa do CorrerIA.'}</p>` : ''}`);
}
// O cartão dos outros apps
export function sensorsCard() {
  const on = !!S.e.ajustes.sensores, l = enabled();
  const itemList = [
    ['sensor.odisseia_quero_ver', 'quantos em Quero ver, por tipo'],
    l.includes('serie') && ['sensor.odisseia_em_andamento', 'as séries em andamento e onde cada uma parou'],
    l.includes('serie') && ['sensor.odisseia_proximo_episodio', 'a data do próximo episódio, com a série'],
    l.includes('jogo') && ['sensor.odisseia_proximo_jogo', 'a data do próximo jogo que vai sair'],
    stashes() && ['sensor.odisseia_concluidos_no_mes', 'quantos foram vistos ou jogados neste mês'],
    ['serie', 'filme', 'jogo'].some(k => l.includes(k)) && ['sensor.odisseia_sai_hoje', `${togetherList([['serie', 'os episódios'], ['filme', 'os filmes'], ['jogo', 'os jogos']].filter(([k]) => l.includes(k)).map(x => x[1]))} que saem hoje`],
    preOn() && ['binary_sensor.odisseia_promocao', 'ligado com um jogo da lista em promoção'],
  ].filter(Boolean);
  if (!ofHome().ha) return '';
  return card('sensores', 'activity', 'Sensores no Home Assistant', html`<div class="line-sw"><div><b>${ic('activity', 'ic-s')}Criar sensores</b><span>O que a casa quer ver e já viu aparece no Home Assistant, para usar em painéis e automações.</span></div>
        <button class="sw${on ? ' on' : ''}" data-a="aj" data-k="sensores" role="switch" aria-checked="${on}" aria-label="Criar sensores"></button></div>
      ${on ? html`<div class="sub-box sensor-list">${itemList.map(([id, o]) => html`<div class="sensor-row"><code>${excerpts(id, /_/g, () => html`_<wbr>`)}</code><span>${o}</span></div>`)}</div>` : ''}`);
}
