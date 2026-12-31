/* O número de respostas novas da Conversa. */
import { api, load } from "../api/server.js";
import { loadConversation } from "../core/navigation.js";
import { reportToPanel } from "../core/panel-messages.js";
import { S, loadingList, viewingConversation } from "../core/state.js";
import { panelHdr } from "../screens/add-menu.js";
import { loadAlexaLists } from "../screens/alexa.js";
import { loadArrivals } from "../screens/arrival.js";
import { loadHome } from "../screens/charts.js";
import { moreConversations } from "../screens/chat-pages.js";
import { loadList } from "../screens/conversations.js";
import { loadAlexa, loadMcps } from "../screens/external-mcps.js";
import { encRooms } from "../screens/find-things.js";
import { loadBlocksG } from "../screens/google-outlook.js";
import { loadPackages } from "../screens/gov-emails.js";
import { loadTopics } from "../screens/followed-topics.js";
import { loadWatchedPages } from "../screens/watched-pages.js";
import { loadNow } from "../screens/home.js";
import { loadProg } from "../screens/program.js";
import { loadReport } from "../screens/report.js";
import { iaOn, readRoundsChoice } from "../screens/rounds-ask.js";
import { loadData } from "../screens/settings-data.js";
import { loadPhoneBlocks, loadSpeakers, loadPhone } from "../screens/settings-house.js";
import { loadExp, loadMemories, loadRounds } from "../screens/settings-messages.js";
import { loadAccess, loadLeft } from "../screens/settings.js";
import { loadYear } from "../screens/year.js";
import { noSkip } from "../shared/keep-scroll.js";
import { attrs, html, live } from "../shared/lit.js";
import { $, ic } from "./icons.js";

export function howManyNew(id) {  // de uma conversa ou, sem o id, de todas
  if (!iaOn(S.e)) return 0;  // Sem a IA não há Conversa para abrir (os e-mails do governo ficam nos Gráficos)
  const { novas: newList, conversa: conversation, msgs } = S.ch, seeing = viewingConversation();
  if (seeing && msgs === null) return 0;  // abrindo: a conversa que vai aparecer é quem diz
  return Object.keys(newList).reduce((t, k) => t + ((!id || k === id) && !(seeing && k === conversation) ? newList[k] : 0), 0);
}
const newTxt = n => `${n} ${n === 1 ? 'mensagem não lida' : 'mensagens não lidas'}`;
export const newOnesName = name => (n => (n ? `${name}: ${newTxt(n)}` : name))(howManyNew());
const badgeText = n => (n > 99 ? '99+' : n ? String(n) : '');
const badgeAttributes = n => ({ hidden: !n, role: n ? 'img' : null, 'aria-label': n ? newTxt(n) : null, title: n ? newTxt(n) : null });
// o renderNewOnes muda o número à mão: por isso o attrs e o live, que conferem o elemento
export const newB = (id = '') => (n => html`<em class="n-behind" data-novas="${id}" ${attrs(badgeAttributes(n))} .textContent=${live(badgeText(n))}></em>`)(howManyNew(id));
function updateBadge(el) {
  const n = howManyNew(el.dataset.novas), { hidden, ...rest } = badgeAttributes(n);
  el.hidden = hidden;
  el.textContent = badgeText(n);
  for (const [name, value] of Object.entries(rest)) if (value == null) el.removeAttribute(name); else el.setAttribute(name, value);
}
export function renderNewOnes() {  // só os números, sem desenhar a tela de novo (a conversa ficaria pulando)
  // O Resumo do dia abriu uma conversa. A não lida que está mais embaixo do que a lista mostra não faz a lista ser lida a cada vez
  const c = S.ch, L = c.lista, unknown = L && !loadingList ? Object.keys(c.novas).filter(id => !L.some(x => x.id === id) && !(c.procuradas || []).includes(id)) : [];
  if (unknown.length) { c.procuradas = [...(c.procuradas || []), ...unknown]; loadList(); }
  document.querySelectorAll('[data-novas]').forEach(updateBadge);
  document.querySelectorAll('[data-novas-nome]').forEach(b => b.setAttribute('aria-label', newOnesName(b.dataset.novasNome)));
  reportToPanel();
}
export function read(conversation, readItems) {
  const c = S.ch;
  c.lendo = (c.lendo || 0) + 1;
  return api.post('conversa/lida', { conversa: conversation, lidas: readItems }).then(r => { c.novas = r.nao_lidas || {}; }).catch(() => { /* a próxima leitura do estado traz o número de volta */ })
    .then(() => { c.lendo -= 1; c.lidaEm = Date.now(); renderNewOnes(); });
}
// A tela, ao ser redesenhada sozinha, vai para o fim da conversa: quem está lendo o meio dela continua na mesma mensagem, também quando uma de cima
// muda de altura (outra pessoa dispensou um e-mail, e os botões dele saíram)
export function noScrollDown(make) {
  const itemList = $('#ch-lista'), inPanel = panelHdr() && itemList, r = inPanel || document.scrollingElement, top = inPanel ? r.getBoundingClientRect().top : 0;
  const isReading = !S.tela && iaOn(S.e) && itemList && r.scrollHeight - r.clientHeight - r.scrollTop > 8;
  const k = isReading ? [...itemList.children].findIndex(m => m.matches('.ch-msg') && m.getBoundingClientRect().bottom > top + 90) : -1;
  if (k < 0) make(); else noSkip(`#ch-lista > :nth-child(${k + 1})`, make);
}
export function readNew(already) {
  const c = S.ch, canRead = () => c.novas[c.conversa] && c.msgs && viewingConversation() && !c.enviando && !c.trocando;
  const mark = () => {
    c.vistaEm = clearTimeout(c.vistaEm);
    const N = canRead() ? c.msgs.filter(m => m.nova) : [];
    if (!N.length) return;
    const readItems = N.map(m => m.nova);
    N.forEach(m => { delete m.nova; });
    delete c.novas[c.conversa];
    read(c.conversa, readItems);
  };
  if (!canRead()) return;
  if (!c.msgs.some(m => m.nova)) {  // chegou depois de a conversa carregar: lê de novo
    if (!c.relendo) { c.relendo = true; loadConversation(noScrollDown).then(() => { c.relendo = false; }); }
  } else if (already) mark();
  else if (!c.vistaEm) c.vistaEm = setTimeout(mark, 800);
}
document.addEventListener('visibilitychange', () => { if (!document.hidden && S.e) { readNew(); renderNewOnes(); } });
/* Um valor não se parte em duas linhas: depois do R$ e do US$, o espaço que não quebra. O que chega pronto dos apps e do servidor só para mostrar
   passa pelo toSee */
export const together = t => String(t).replace(/(R\$|US\$) (?=[\d−-])/g, '$1\u00a0');
export const toSee = j => JSON.parse(together(JSON.stringify(j)));
export const usd = n => together(n > 0 && n < 0.01 ? 'menos de US$ 0,01' : 'US$ ' + (Math.round(n * 100) / 100).toFixed(2).replace('.', ','));
/* O que não carregou. A tela diz o porquê, com o Tentar de novo embaixo; quando a conexão volta, tudo o que faltou por ela é lido sozinho (o
   religar, na próxima leitura do estado que dá certo) */
export const WAS_MISSING = {};  // {o que: o erro}
export const READ = { abertura: () => load(), google_blocos: () => loadBlocksG(), conversa: () => loadConversation(), conversas: () => loadList(), mais_conversas: () => moreConversations(), agora: () => { loadNow(); if (WAS_MISSING.casa) loadHome(); },
  casa: () => loadHome(), relatorio: () => loadReport(true), ano: () => loadYear(true), rondas: () => loadRounds(), escolha: () => (S.ch.rondas ? readRoundsChoice() : came('escolha')),
  dados: () => loadData(), memoria: () => loadMemories(), saiu: () => loadLeft(), desp: () => loadExp(), cheg: () => loadArrivals(), mcps: () => loadMcps(), alexa: () => loadAlexa(), prog: () => loadProg(), alexaListas: () => loadAlexaLists(), caixas: () => loadSpeakers(), encomendas: () => loadPackages(), paginas: () => loadWatchedPages(), assuntos: () => loadTopics(), celular: () => loadPhone(), cel_blocos: () => loadPhoneBlocks(), enc_comodos: () => encRooms(), acesso: () => loadAccess() };
export const came = k => { delete WAS_MISSING[k]; };
export const why = k => WAS_MISSING[k].message.replace(/ (Espere um pouco e tente|Tente) de novo\.$/, '');  // o botão já diz
// O caminho para ligar um app da família, o mesmo na Conversa vazia, em Rondas, em Roteiros e nos Gráficos
export const ENABLE_APPS = 'Em cada módulo, ligue Mais › Configurações › Integrações › CorrerIA.';
export const attemptTo = k => html`<button class="btn out" data-a="de-novo" data-v="${k}">${ic('refresh', 'ic-s')}Tentar de novo</button>`;
export const againNewsBadge = (k, before = '') => html`<p class="lead">${before}${why(k)}</p><div class="data-actions">${attemptTo(k)}</div>`;
export const cardAgain = (k, before) => html`<section class="card">${againNewsBadge(k, before)}</section>`;
export function reenable() {
  Object.keys(WAS_MISSING).filter(k => WAS_MISSING[k].caiu && !WAS_MISSING[k].lendo && !(k === 'conversa' && S.ch.enviando)).forEach(k => { WAS_MISSING[k].lendo = true; READ[k](); });
}
