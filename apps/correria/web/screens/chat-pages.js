/* A Conversa e a lista das conversas aos poucos: o fim da conversa e as mais recentes da lista, e o resto quando a pessoa chega lá. */
import { api, askFor } from "../api/server.js";
import { render } from "../core/render.js";
import { S } from "../core/state.js";
import { html } from "../shared/lit.js";
import { toast } from "../shared/toast.js";
import { ic } from "../components/icons.js";
import { WAS_MISSING, came } from "../components/news-badge.js";
import { panelHdr } from "./add-menu.js";
import { renderConversations, searchAgain } from "./conversations.js";

const LIST_PAGE = 60;

/* O que o servidor diz da conversa aberta: as últimas mensagens e quantas há antes delas (`anteriores`) */
export function showConversation(r) { Object.assign(S.ch, { msgs: r.mensagens || [], conversa: r.conversa || null, anteriores: r.anteriores || 0 }); }
export function showList(r) { S.ch.lista = r.conversas || S.ch.lista || []; S.ch.total = Math.max(r.total || 0, S.ch.lista.length); }
/* As que já estão na lista, para a resposta de abrir, criar ou apagar não encolher a lista */
export const inList = () => ({ quantas: S.ch.quantas || LIST_PAGE });
/* A conversa que a tela já tem, desde a primeira mensagem à vista: quem está lendo as antigas continua nelas */
export const openPart = () => (S.ch.conversa && S.ch.msgs && S.ch.msgs.length ? `?id=${encodeURIComponent(S.ch.conversa)}&desde=${S.ch.anteriores || 0}` : '');

const listLeft = () => Math.max(0, (S.ch.total || 0) - (S.ch.lista || []).length);
/* O fim da lista (e o das achadas na busca), que pede as seguintes sozinho quando aparece */
export function moreButton(found) {
  const left = found ? 0 : listLeft(), more = found ? !!(S.convAchadas && S.convAchadas.mais) : left > 0;
  return more ? html`<button class="btn out" data-a="conv-mais" data-aos-poucos tabindex="-1" ?disabled=${!!S.ch.buscandoMais}>${ic('chev', 'ic-s')}Ver mais${left ? ` (${left})` : ''}</button>` : '';
}
export async function moreConversations() {
  const c = S.ch, F = S.convAchadas;
  if (c.buscandoMais) return;
  c.buscandoMais = true;
  came('mais_conversas');
  try {
    if (F && F.mais) await searchAgain(F.lista.length + LIST_PAGE);
    else {
      c.quantas = (c.lista || []).length + LIST_PAGE;
      showList(await api.conversas(inList()));
    }
  } catch (err) { WAS_MISSING.mais_conversas = err; toast(err.message); }
  c.buscandoMais = false;
  renderConversations();
  watchEnds();
}
export const earlierButton = () => (S.ch.anteriores > 0 ? html`<div class="data-actions"><button class="btn out" data-a="ch-antes" ?disabled=${!!S.ch.buscandoAntes}>${ic('conversas', 'ic-s')}Ver as anteriores (${S.ch.anteriores})</button></div>` : '');
/* As de antes entram por cima, e a mensagem que a pessoa estava lendo fica no mesmo lugar */
export async function earlierMessages() {
  const c = S.ch, cid = c.conversa;
  if (c.buscandoAntes || !c.anteriores) return;
  c.buscandoAntes = true;
  let r = null;
  try { r = await askFor(`conversa/anteriores?id=${encodeURIComponent(cid)}&ate=${c.anteriores}`); } catch (err) { toast(err.message); }
  c.buscandoAntes = false;
  if (c.conversa !== cid) return;
  const box = panelHdr() ? document.getElementById('ch-lista') : document.scrollingElement, fromEnd = box.scrollHeight - box.scrollTop;
  if (r) { c.msgs = (r.mensagens || []).concat(c.msgs || []); c.anteriores = r.anteriores || 0; }
  render();
  box.scrollTop = box.scrollHeight - fromEnd;
}

let ends = null;
/* A lista inteira, sem um toque a mais: o fim dela à vista pede as seguintes. Depois de uma falha, só o Ver mais ou a volta da conexão (o reenable) */
export function watchEnds() {
  if (ends) ends.disconnect();
  ends = null;
  if (WAS_MISSING.mais_conversas) return;
  const buttons = document.querySelectorAll('[data-aos-poucos]:not([disabled])');
  if (!buttons.length || !window.IntersectionObserver) return;
  ends = new IntersectionObserver(seen => { if (seen.some(x => x.isIntersecting)) moreConversations(); }, { rootMargin: '300px' });
  buttons.forEach(b => ends.observe(b));
}
