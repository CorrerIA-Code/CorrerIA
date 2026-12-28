/* O tema (claro, escuro, automático) e a cor do app. */
import { LS } from "../helpers/format.js";
import { CORES_ID, PALETA, corDoDia } from "../shared/palette.js";

export const ACCENT0 = "ouro"; // a cor do app quando ninguém escolheu (a etiqueta do ícone)
// as cores de antes da paleta da família (até a 1.41): uma gravada vira a mais próxima
const OLD_ACCENTS = { amarelo: "#f5c400", kraft: "#caa377", cinza: "#acb2b9" };
export function nearestAccent(a) {
  if (CORES_ID.includes(a)) return a;
  const hex = OLD_ACCENTS[a] || (/^#[0-9a-f]{6}$/i.test(a || "") ? a : null);
  if (!hex) return ACCENT0;
  const rgb = (h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16));
  const c = rgb(hex);
  const dist = (h) => { const [r, g, b] = rgb(h), m = (r + c[0]) / 2; return (2 + m / 256) * (r - c[0]) ** 2 + 4 * (g - c[1]) ** 2 + (2 + (255 - m) / 256) * (b - c[2]) ** 2; };
  return PALETA.reduce((best, x) => (dist(x.fill) < dist(best.fill) ? x : best)).id;
}
// a da casa (depois de carregar: settings.accent e accent_daily) ou a cópia do aparelho
export let HOUSE_LOOK = {};
export function setHOUSE_LOOK(v) { return (HOUSE_LOOK = v); }
export const houseSet = (k) => HOUSE_LOOK[k] != null;
export const pickedAccent = () => nearestAccent(houseSet("accent") ? HOUSE_LOOK.accent : LS.get("accent", ACCENT0));
export const accentDaily = () => (houseSet("accent_daily") ? HOUSE_LOOK.accent_daily !== false : LS.get("accentDaily", true) !== false);
export const accentOf = () => (accentDaily() ? corDoDia() : pickedAccent());
// Mais é um menu (#/mais): Novidades (#/novidades), Categorias (#/categorias), Relatório, Configurações e, por último, Sobre (#/sobre). Configurações em abas,
// na ordem da família (Integrações › Dados › Aparência › Opções), abrindo em Integrações: #/config (Integrações), #/config/dados (com Exportar no
// alto), #/config/aparencia e #/config/opcoes.
export const ALL_TABS = [["integracoes", "Integrações", "blocks"], ["dados", "Dados", "archive"], ["aparencia", "Aparência", "palette"], ["opcoes", "Opções", "toggle"]];
export const moreTabs = () => ALL_TABS;
export const moreTab = (t) => (ALL_TABS.some(([k]) => k === t) ? t : ALL_TABS[0][0]);
export const IN_MORE = ["menu", "rooms", "itens", "bens", "cons", "amados", "vendas", "charts", "news", "cats", "data", "report", "about"]; // telas que ficam embaixo de Mais
export function applyAccent(a) {
  if (a === ACCENT0) delete document.documentElement.dataset.accent;
  else document.documentElement.dataset.accent = a;
  // Aparência aberta: a cor que está valendo fica marcada
  document.querySelectorAll('[data-input="accent"]').forEach((r) => { r.checked = r.value === a; });
}
applyAccent(accentOf());
// passou da meia-noite com o app aberto: a cor do dia novo, sem recarregar
const refreshAccent = () => { if (accentDaily()) applyAccent(corDoDia()); };
setInterval(refreshAccent, 60000);
document.addEventListener("visibilitychange", () => { if (!document.hidden) refreshAccent(); });
window.addEventListener("focus", refreshAccent);
