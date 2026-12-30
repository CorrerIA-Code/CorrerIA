/* O tema (claro, escuro, automático) e a cor do app. */
import { renderColors } from "../screens/settings-look.js";
import { PALETTE, dayColor, numberOfDay } from "../shared/palette.js";
import { $ } from "./boot.js";
import { KEY_UI, writeLocal, ui } from "./state.js";

export function saveUI(){ writeLocal(KEY_UI, ui); }
// tema: Sistema segue o aparelho; Claro e Escuro fixam
export function appliesTheme(t){
  var r = document.documentElement;
  if (t === 'claro') r.setAttribute('data-theme', 'light');
  else if (t === 'escuro') r.setAttribute('data-theme', 'dark');
  else if (t === 'auto') r.removeAttribute('data-theme');
}
appliesTheme(ui.tema || 'auto');  // o tema vale só no aparelho e começa em Sistema
// nomes de antes: os da paleta da família; uma cor que não está nela vira a mais próxima (Magenta é Rosa)
var STALE_COLORS = {amarelo:'ouro', roxo:'lilas', magenta:'rosa', cinza:'grafite'};
export function paletteColor(c){ c = STALE_COLORS[c] || c; return PALETTE.some(function(x){ return x.id === c; }) ? c : ''; }
export function applyColor(c){ document.documentElement.setAttribute('data-color', paletteColor(c) || 'verde'); }
export function cssColor(name){ return getComputedStyle(document.documentElement).getPropertyValue(name).trim(); }
export function dayColorOn(){ return ui.corDia !== false; }
export function currentColor(){ return dayColorOn() ? dayColor() : (paletteColor(ui.cor) || 'verde'); }
applyColor(currentColor());
// passou da meia-noite com o app aberto: a cor do dia novo, sem recarregar
export var colorDay = numberOfDay();
export function setColorDay(v) { return (colorDay = v); }
function checksDayColor(){
  if (!dayColorOn() || numberOfDay() === colorDay) return;
  colorDay = numberOfDay(); applyColor(currentColor()); if ($('colors')) renderColors();
}
setInterval(checksDayColor, 60000);
window.addEventListener('focus', checksDayColor);
document.addEventListener('visibilitychange', function(){ if (!document.hidden) checksDayColor(); });
