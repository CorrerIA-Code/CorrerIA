/* O tema (claro, escuro, automático) e a cor do app. */
import { maisAba, maisTela } from "../components/search.js";
import { corOk, store } from "../helpers/format.js";
import { conferirNumero } from "../screens/home.js";
import { html } from "../shared/lit.js";
import { numeroDoDia } from "../shared/palette.js";
import { pintarCor, pintarTema } from "../shared/theme-paint.js";
import { $, AJUSTES_PADRAO, DEMO, corNaPaleta, hexDoDia, letraDaCor } from "./constants.js";
import { render } from "./render.js";
import { S } from "./state.js";

// As chaves e as contas da casa também. O cartão mostra o que está ligado, sem os campos e os botões de mexer
export const onlyAdminNote = className => html`<p class="${className}">Só quem administra muda as chaves e as contas da casa.</p>`;
export const SO_CHAVES = onlyAdminNote('nota');
// Na prévia, o modo automático respeita o tema escolhido no visualizador.
const TEMA_HOST = document.documentElement.getAttribute('data-theme');
// a cor que vale agora: a do dia (só um "desligado" explícito desliga) ou a escolhida em Aparência
export const corDiaOn = () => S.d.ajustes.cor_dia !== false;
// o azul de antes da paleta única da família vira o de agora (como no calc.py)
const CORES_ANTIGAS = { '#56AEFF': '#62B5FF' };
export const corDoApp = () => { if (corDiaOn()) return hexDoDia(); const c = corOk(S.d.ajustes.cor); return c ? CORES_ANTIGAS[c.toUpperCase()] || c : AJUSTES_PADRAO.cor; };
let diaDaCor = null; // o dia da cor posta por último
// o tema vale só neste aparelho (padrão da família; começa em Sistema). Quem já tinha escolhido, na versão em que o
// tema valia para a casa toda, fica com aquele até escolher outro aqui.
const TEMAS = ['auto', 'claro', 'escuro'];
export const temaAqui = () => { const t = store.get('tema', null); return TEMAS.includes(t) ? t : TEMAS.includes(S.d && S.d.ajustes.tema) ? S.d.ajustes.tema : 'auto'; };
export function aplicarTema() {
  if (!S.d) return;
  const a = S.d.ajustes, tema = temaAqui();
  const root = document.documentElement;
  if (DEMO && tema === 'auto') {
    if (TEMA_HOST) root.setAttribute('data-theme', TEMA_HOST); else root.removeAttribute('data-theme');
  } else {
    pintarTema(tema);
  }
  diaDaCor = numeroDoDia();
  const cor = corDoApp();
  pintarCor(cor, letraDaCor(cor), corNaPaleta(cor) === '#FF5A4F' ? '#FF7268' : cor);
  root.dataset.ia = a.ia === false ? 'off' : 'on';
  const meta = $('meta[name="theme-color"]');
  if (meta) meta.content = getComputedStyle(root).getPropertyValue('--bg').trim() || '#111111';
}
if (!DEMO) setInterval(() => { if (S.d && temaAqui() === 'auto') aplicarTema(); }, 2000);
// Com a Cor do dia, o app aberto troca de cor à meia-noite sem recarregar (confere a cada minuto e ao voltar para ele).
function conferirCorDoDia() {
  if (!S.d || !corDiaOn() || numeroDoDia() === diaDaCor) return;
  if (maisTela() === 'config' && maisAba() === 'aparencia') render(); else aplicarTema();
}
// E o número do Agora também muda sozinho (virou o dia, passou o horário do aviso das horas, chegou uma promoção)
function cadaMinuto() { conferirCorDoDia(); conferirNumero(); }
setInterval(cadaMinuto, 60000);
window.addEventListener('focus', cadaMinuto);
document.addEventListener('visibilitychange', () => { if (!document.hidden) cadaMinuto(); });
try { matchMedia('(prefers-color-scheme: light)').addEventListener('change', aplicarTema); } catch { /* antigo */ }
