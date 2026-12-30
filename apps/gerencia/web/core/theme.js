/* O tema (claro, escuro, automático) e a cor do app. */
import { moreTab, moreSection } from "../components/search.js";
import { colorOk, store } from "../helpers/format.js";
import { checkNumber } from "../screens/home.js";
import { html } from "../shared/lit.js";
import { numberOfDay } from "../shared/palette.js";
import { renderColor, renderTheme } from "../shared/theme-paint.js";
import { $, DEFAULT_SETTINGS, DEMO, colorInPalette, hexOfDay, colorLetter } from "./constants.js";
import { render } from "./render.js";
import { S } from "./state.js";

// As chaves e as contas da casa também. O cartão mostra o que está ligado, sem os campos e os botões de mexer
export const onlyAdminNote = className => html`<p class="${className}">Só quem administra muda as chaves e as contas da casa.</p>`;
export const KEYS_SOLO = onlyAdminNote('note-text');
// Na prévia, o modo automático respeita o tema escolhido no visualizador.
const THEME_HOST = document.documentElement.getAttribute('data-theme');
// a cor que vale agora: a do dia (só um "desligado" explícito desliga) ou a escolhida em Aparência
export const dayColorOn = () => S.d.ajustes.cor_dia !== false;
// o azul de antes da paleta única da família vira o de agora (como no calc.py)
const OLD_COLORS = { '#56AEFF': '#62B5FF' };
export const appColor = () => { if (dayColorOn()) return hexOfDay(); const c = colorOk(S.d.ajustes.cor); return c ? OLD_COLORS[c.toUpperCase()] || c : DEFAULT_SETTINGS.cor; };
let colorDay = null; // o dia da cor posta por último
// o tema vale só neste aparelho (padrão da família; começa em Sistema). Quem já tinha escolhido, na versão em que o
// tema valia para a casa toda, fica com aquele até escolher outro aqui.
const THEMES = ['auto', 'claro', 'escuro'];
export const themeHere = () => { const t = store.get('tema', null); return THEMES.includes(t) ? t : THEMES.includes(S.d && S.d.ajustes.tema) ? S.d.ajustes.tema : 'auto'; };
export function applyTheme() {
  if (!S.d) return;
  const a = S.d.ajustes, themeName = themeHere();
  const root = document.documentElement;
  if (DEMO && themeName === 'auto') {
    if (THEME_HOST) root.setAttribute('data-theme', THEME_HOST); else root.removeAttribute('data-theme');
  } else {
    renderTheme(themeName);
  }
  colorDay = numberOfDay();
  const color = appColor();
  renderColor(color, colorLetter(color), colorInPalette(color) === '#FF5A4F' ? '#FF7268' : color);
  root.dataset.aiMark = a.ia === false ? 'off' : 'on';
  const meta = $('meta[name="theme-color"]');
  if (meta) meta.content = getComputedStyle(root).getPropertyValue('--bg').trim() || '#111111';
}
if (!DEMO) setInterval(() => { if (S.d && themeHere() === 'auto') applyTheme(); }, 2000);
// Com a Cor do dia, o app aberto troca de cor à meia-noite sem recarregar (confere a cada minuto e ao voltar para ele).
function checkDayColor() {
  if (!S.d || !dayColorOn() || numberOfDay() === colorDay) return;
  if (moreSection() === 'config' && moreTab() === 'aparencia') render(); else applyTheme();
}
// E o número do Agora também muda sozinho (virou o dia, passou o horário do aviso das horas, chegou uma promoção)
function everyMinute() { checkDayColor(); checkNumber(); }
setInterval(everyMinute, 60000);
window.addEventListener('focus', everyMinute);
document.addEventListener('visibilitychange', () => { if (!document.hidden) everyMinute(); });
try { matchMedia('(prefers-color-scheme: light)').addEventListener('change', applyTheme); } catch { /* antigo */ }
