/* Os Jogos grátis das lojas, pela GamerPower: o cartão do Agora e, em Opções › Novidades dos jogos, a chave e as lojas. */
import { card, lbl } from "../components/header.js";
import { ic } from "../components/icons.js";
import { loadAll } from "../core/changes.js";
import { render } from "../core/render.js";
import { site } from "../shared/ai-usage.js";
import { S } from "../core/state.js";
import { html } from "../shared/lit.js";
import { seeMore } from "./home.js";

const STORES = [['steam', 'Steam'], ['epic', 'Epic'], ['gog', 'GOG'], ['itchio', 'itch.io'], ['playstation', 'PlayStation'], ['xbox', 'Xbox'], ['switch', 'Switch'], ['android', 'Android'], ['ios', 'iPhone']];
/* As de sempre e, depois, as que a GamerPower trouxe, com o nome de lá. */
const allStores = () => [...STORES, ...((S.e.free || {}).outras || []).map(name => [name, name])];
const FIRST = 6;
const ANSWER = 2500;  // quanto o servidor leva para olhar as lojas
const credit = () => site('https://www.gamerpower.com', 'GamerPower.com');
export const freeOn = () => !!(S.e && S.e.ajustes.tipos.jogo && S.e.ajustes.free_games && (S.e.ajustes.free_stores || []).length);
/* A lista de lojas com esta marcada ou desmarcada, na ordem da tela. */
export const toggledStores = id => { const on = S.e.ajustes.free_stores || []; return allStores().map(([k]) => k).filter(k => (k === id) !== on.includes(k)); };
/* Marcou ou desmarcou: os jogos chegam sem recarregar a tela. */
export const lookFreeGames = () => { if (freeOn()) setTimeout(() => loadAll().then(render).catch(() => {}), ANSWER); };

export function freeOptions(a) {
  return html`<div class="line-sw"><div><b>${ic('gift', 'ic-s')}Jogos grátis</b><span>Os jogos completos de graça agora nas lojas que você marcar aparecem no Agora. Pela ${credit()}.</span></div>
      <button class="sw${a.free_games ? ' on' : ''}" data-a="aj" data-k="free_games" role="switch" aria-checked="${!!a.free_games}" aria-label="Jogos grátis"></button></div>${!a.free_games ? '' : html`
    <div class="sub-box" id="free-stores"><div class="form-field">${lbl('library', 'Lojas')}<div class="choices c4" role="group" aria-label="Lojas">${allStores().map(([k, n]) => { const on = (a.free_stores || []).includes(k); return html`<button class="choice${on ? ' on' : ''}" data-a="free-store" data-v="${k}" aria-pressed="${on}">${ic(on ? 'check' : 'gamepad', 'ic-s')}${n}</button>`; })}</div>
      ${(a.free_stores || []).length ? '' : html`<p class="note-text">Marque pelo menos uma.</p>`}</div>
      ${a.ia && a.novidades ? html`<p class="note-text">${a.nov_cada && a.nov_aviso ? 'Um jogo grátis novo também avisa quem recebe as Novidades.' : 'Para avisar no celular, ligue o Avisar no celular das Novidades, acima.'}</p>` : ''}</div>`}`;
}
export function agoraFree() {
  const f = S.e.free || { itens: [] }, games = f.itens, shown = S.abertos.has('free') ? games : games.slice(0, FIRST);
  if (!games.length) return '';
  return card('jogos-gratis', 'gift', html`Jogos grátis <span class="cont">${games.length}</span>`, html`<ul class="headings">${shown.map(g => html`<li class="line-heading"><a class="heading" href="${g.link}" target="_blank" rel="noopener noreferrer"><span class="t-txt"><span class="t-l1"><b>${g.nome}</b></span><small class="dest">${g.onde}</small></span>${ic('external-link', 'ic-s')}</a></li>`)}</ul>${seeMore('free', games.length - shown.length)}<p class="note-text">Pela ${credit()}</p>`, 'Jogos grátis');
}
