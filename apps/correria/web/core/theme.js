/* O tema (claro, escuro, automático) e a cor do app. */
import { stored, stash, ic } from "../components/icons.js";
import { site } from "../shared/ai-usage.js";
import { manages } from "../shared/home-assistant.js";
import { html } from "../shared/lit.js";
import { PALETTE, dayColor } from "../shared/palette.js";
import { renderColor, renderTheme } from "../shared/theme-paint.js";
import { S } from "./state.js";

export const TOAST = { icone: 'voltar' };

// As chaves e as contas da casa: quem não administra vê o estado e, no lugar dos campos e dos botões, esta dica
export const ADM_ONLY = html`<p class="tip-text">Só quem administra muda as chaves e as contas da casa.</p>`;
export const ownerOnly = fields => (manages() ? fields : ADM_ONLY);
export function applyTheme() { renderTheme(S.tema); }
// a cor do app é da casa toda (no config.json); o aparelho guarda uma cópia só para abrir já com ela
export function currentColor(e) {
  let ap = (e || S.e || {}).aparencia;
  if (!ap) { try { ap = JSON.parse(stored('correria-cor') || '{}'); } catch { ap = {}; } }
  return ap.cor_dia !== false ? dayColor() : (PALETTE.some(c => c.id === ap.cor) ? ap.cor : 'ouro');
}
export function applyColor() {
  const c = PALETTE.find(x => x.id === currentColor());
  renderColor(c.fill, c.ink);
  if (S.e && S.e.aparencia) stash('correria-cor', JSON.stringify(S.e.aparencia));
}
applyTheme();
applyColor();
setInterval(applyTheme, 2000);
setInterval(applyColor, 60000);  // passou da meia-noite com o app aberto: a cor do dia novo
try { matchMedia('(prefers-color-scheme: light)').addEventListener('change', applyTheme); } catch { /* antigo */ }

/* ---------- datas (o quando() fica mais abaixo, com a lista das conversas) */
export const shortTime = isoTxt => {
  const d = new Date(isoTxt), h = new Date();
  return d.toDateString() === h.toDateString() ? d.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' }) : d.toLocaleDateString('pt-BR', { day: '2-digit', month: '2-digit' });
};
export const phoneNum = n => {
  const d = String(n || '').replace(/\D/g, '');
  const m = d.match(/^55(\d{2})(\d{4,5})(\d{4})$/);
  return m ? `+55 ${m[1]} ${m[2]}-${m[3]}` : (d ? '+' + d : '');
};

/* ---------- a tela */
// toda linha com título tem um ícone pequeno antes dele; todo campo também
export const rowTitle = (iconName, title) => html`<b>${ic(iconName, 'ic-s')}${title}</b>`;
// Onde a tela fala de um site (o painel da Meta, o da Cloudflare, o do provedor da IA), o nome abre o site
export const outsideSite = site;
// A página de entrar da própria Meta, que depois abre os apps
export const META = 'https://business.facebook.com/business/loginpage/?next=https%3A%2F%2Fdevelopers.facebook.com%2Fapps%2F';
// O Duck DNS (onde se cria o endereço da casa) e a Cloudflare, em todo lugar onde a tela fala deles
export const DUCK = () => site('https://www.duckdns.org/', 'Duck DNS'), CLOUD = () => site('https://dash.cloudflare.com/', 'Cloudflare');
export const label = (to, iconName, title) => html`<label for="${to}">${ic(iconName, 'ic-s')}${title}</label>`;
// Na Prévia do quadro (semDobra), o cartão como nos Gráficos, mas o título não fecha (é só para ver)
export let noFold = false;
export function setNoFold(v) { return (noFold = v); }
// A chave do que fica fechado é o título; a chave própria (chave) separa dois cartões com o mesmo título (o Resumo do Agora e o do Relatório de
// rondas)
// outOfSearch: o Procurar da tela não esconde este título
export const hdr = (iconName, title, extra = '', key = title, outOfSearch = false) => (noFold ? html`<div class="rot"><span class="rot-ic">${ic(iconName)}</span><h2>${title}</h2>${extra}</div>`
  : html`<div class="rot" ?data-search-outside=${outOfSearch} role="button" tabindex="-1" data-fold="${key}" aria-expanded="${!closedList().has(key)}"><span class="rot-ic">${ic(iconName)}</span><h2>${title}</h2>${extra}<span class="fold-arrow" aria-hidden="true">${ic('chev', 'ic-s')}</span></div>`);
// O botão do fold-all.js (o mesmo em todos os apps), à direita
/* O botão nasce à vista, com a altura dele (o fold-all.js esconde depois, se não há o que dobrar); escondido, a linha sumia até o fold-all.js
   mostrar, a tela ficava 50 px mais curta e, perto do fim, a rolagem era cortada e a tela pulava */
// inHeader: no cabeçalho de uma janela, antes do X; allTabs: também os cartões das outras abas
export const foldAllB = (heads, scope = '#app', { inHeader = false, allTabs = false } = {}) => html`<button type="button" class="fold-all-button${inHeader ? ' dt-header' : ''}" ?data-todas=${allTabs} data-cabecas="${heads}" data-escopo="${scope}"><span class="dt-l">Fechar tudo</span></button>`;
export const foldAllBt = (heads, scope = '#app') => html`<div class="fold-all-line">${foldAllB(heads, scope)}</div>`;
// toda seção (cartão) contrai e expande num toque no cabeçalho; o aparelho lembra as fechadas
export const closedList = () => { try { return new Set(JSON.parse(stored('correria-fechadas') || '[]')); } catch { return new Set(); } };
export const closeCards = el => { const F = closedList(); el.querySelectorAll('section.card > .rot[data-fold]').forEach(r => r.parentElement.classList.toggle('folded', F.has(r.dataset.fold))); };
