/* Os pedidos ao servidor. */
import { $, ic } from "../components/icons.js";
import { WAS_MISSING, againNewsBadge, readNew, renderNewOnes, reenable, noScrollDown, came } from "../components/news-badge.js";
import { googleLine } from "../components/quota.js";
import { render } from "../core/render.js";
import { S, NO_NETWORK, fell, ok } from "../core/state.js";
import { openPart } from "../screens/chat-pages.js";
import { govItems } from "../screens/gov-emails.js";
import { bottomNotices } from "../screens/settings.js";
import { draw, html } from "../shared/lit.js";
import { opening } from "../shared/opening.js";
import { toast } from "../shared/toast.js";

export const askFor = (route, op = { cache: 'no-store' }) => fetch('api/' + route, op).catch(() => { throw fell(NO_NETWORK); }).then(ok);
export const api = {
  get: () => askFor('estado' + (S.mensagens ? '?registro=' + S.mensagens : '')),  // as últimas mensagens que a pessoa pediu com o Ver mais
  post: (route, body) => askFor(route, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body || {}) }),
  conversa: () => askFor('conversa' + openPart()),
  rondas: () => askFor('rondas'),
  relatorio: qs => askFor('relatorio' + (qs ? '?' + qs : '')),
  ano: qs => askFor('ano?' + qs),
  conversas: ({ quantas } = {}) => askFor('conversas' + (quantas ? '?quantas=' + quantas : '')),
};

// na conversa, só redesenha quando muda o que ela mostra (um pedido para conectar, os apps): assim a lista não pula
const subscription = e => (S.tela ? JSON.stringify(e) : JSON.stringify([(e.mcp || {}).pedidos, e.apps.map(a => [a.app, a.anexos, a.guarda]), e.painel, e.dados, googleLine(e), govItems(e)]));
/* A leitura que saiu antes de uma mudança e chegou depois traz o que havia antes dela, e a chave que a pessoa acabou de ligar voltaria
   atrás. Essa não vale, e a tela lê de novo */
let changedAt = 0;
// Os e-mails do governo que chegaram só vêm na leitura e nos botões deles: na resposta de uma chave, valem os de antes
export const changed = e => { if (e.emails && !e.emails.itens) e.emails.itens = govItems(S.e); S.e = e; changedAt = Date.now(); };
export async function load() {
  const hasLeft = Date.now(), c = S.ch;
  try {
    const { nao_lidas: newList = {}, ...e } = await api.get();
    if (hasLeft < changedAt) return load();
    const other = !S.e || subscription(e) !== subscription(S.e);
    // O que a pessoa não leu; a leitura que saiu antes de a tela marcar uma mensagem como lida não vale
    const haveChanged = !c.lendo && hasLeft >= (c.lidaEm || 0) && JSON.stringify(newList) !== JSON.stringify(c.novas);
    if (haveChanged) c.novas = newList;
    // o que chegou embaixo da última mensagem (um pedido de conexão, os dados que não abriram) é para ver já: a tela vai até lá
    const stopPoint = !!S.e && (!bottomNotices(e) || bottomNotices(e) === bottomNotices(S.e));
    S.e = e; came('abertura'); opening(false);
    if (other) (stopPoint ? noScrollDown : f => f())(render);
    if (haveChanged) { renderNewOnes(); readNew(); }
    reenable();
  } catch (err) {
    if (S.e) return;
    WAS_MISSING.abertura = err; opening(false);
    draw(html`<div class="boot">${againNewsBadge('abertura', err.caiu ? '' : 'Não consegui abrir o CorrerIA. ')}</div>`, $('#app'));
  }
}
export async function action(route, body, msg) {
  try {
    const r = await api.post(route, body);
    if (r && r.versao) changed(r);
    if (route === 'config') { S.agEm = 0; came('agora'); }  // O Agora lê de novo assim que se volta a ele (o servidor também limpa o dele)
    if (msg) toast(msg);
    render();
    return r;
  } catch (err) {
    toast(err.message);
    return null;
  }
}

// Quem recebe e as listas de botões: o mesmo toque põe e tira. O segundo de dois toques seguidos espera o primeiro voltar, para contar com
// ele
let TURN = Promise.resolve();
export const putStrip = (v, read, writes) => (TURN = TURN.then(() => {
  const l = new Set(read());
  if (l.has(v)) l.delete(v); else l.add(v);
  return writes([...l]);
}).catch(() => null));

/* ---------- toques */
/* Arrastar e soltar pela alça, com o dedo e o mouse. A alça é o .grip com o data-arrasta do grupo; a linha, o pai mais perto com o
   data-ordem (o índice dela na lista que se grava). As linhas do mesmo grupo e do mesmo pai abrem espaço, e o soltar chama o
   dropped(grupo, de, para). */
export function handle(group, name) {
  return html`<button type="button" class="bt-icon grip" data-arrasta="${group}" tabindex="-1" aria-label="Arrastar ${name}" title="Arrastar para mudar a ordem">${ic('grip-vertical')}</button>`;
}
