/* Abrir o app: o endereço de entrada, a primeira carga e a ligação com os arquivos comuns. */
import { durTone, valMissing, valTxt } from "../components/item-row.js";
import { applySideFilter, setSIDE_Q } from "../components/nav.js";
import { splitSpoken, wordsToNumbers } from "../components/voice.js";
import { siteOf, webFills } from "../components/web-photos.js";
import { PREVIEW, ago, money, moneyInput, moneyR, norm, numTxt, parseMoney, pct, pctFmt, plural, qtyClean, qtyLabel, qtyNum, qtyShort } from "../helpers/format.js";
import { moneyK, pctTxt } from "../screens/charts.js";
import { chatHtml } from "../screens/chat.js";
import { newsDate } from "../screens/item-research.js";
import { setRESEARCHALL } from "../screens/research.js";
import { suggestCode } from "../screens/room-forms.js";
import { setCFGALL } from "../screens/settings-data.js";
import { DAY_COLORS, ID_COLORS, dayColor } from "../shared/palette.js";
import { CATS, DUE, applyCats, byExpiry, dueGroup, dueOn } from "./constants.js";
import { renderView } from "./render.js";
import { base } from "./router.js";
import { hl } from "./state.js";
import { boot } from "./sync.js";
import { nearestAccent } from "./theme.js";

// os testes da tela (tests/e2e) pedem as funções puras para conferir as contas e as regras
if (typeof window.INV_TEST === "function") {
  window.INV_TEST({ norm, numTxt, money, moneyR, plural, pct, pctFmt, ago, parseMoney, moneyInput, qtyClean, qtyNum, qtyLabel, qtyShort,
    splitSpoken, wordsToNumbers, newsDate, moneyK, pctTxt, chatHtml, webFills, siteOf, suggestCode, hl, applyCats, cats: () => CATS,
    colorOfDay: dayColor, nearestAccent, dayAccents: () => DAY_COLORS, accents: () => ID_COLORS, venceGrupo: dueGroup, venceNo: dueOn, durTom: durTone, vence: () => DUE, valTxt, valFalta: valMissing, pelaValidade: byExpiry });
}
// As setas nas escolhas e o Tab com uma parada por campo, na janela aberta (o keyboard-keys.js, o mesmo em todos os apps)
if (window.abaNova) window.abaNova.ligar(document); // A tela numa aba nova pelo botão do meio do mouse
if (window.appsDoSite) window.appsDoSite.ligar(document); // No site do CorrerIA, o nome do app no alto abre a lista de apps
// O Abrir tudo e o Fechar tudo; Nas janelas também, numa linha no alto: sem o ícone, a linha de baixo, a letra menor
if (window.semCorte) window.semCorte.observar(document, { botoes: ".seg > button, .btn, .chip, .pk, .ai-lg" });
if (window.dobrarTudo) window.dobrarTudo.observar(document, { janelas: [{ janela: ".dlg-b", topo: ".dlg-h", cabecas: ".field.foldable > [aria-expanded]" }] }); // O botão no .dlg-h, antes do X
// Por um instante, as Configurações desenham os cartões de todas as abas, e o Abrir tudo e o Fechar tudo tocam em todos
document.addEventListener("input", (e) => { if (e.target && e.target.id === "side-search") { setSIDE_Q(e.target.value); applySideFilter(); } });
document.addEventListener("dobrartudo-todas", (e) => {
  if (base.name === "data") { setCFGALL(!!e.detail.liga); renderView(false); }
  else if (base.name === "news") { setRESEARCHALL(!!e.detail.liga); renderView(false); } // As abas das Pesquisas da IA
});
if (window.tecladoComputador) window.tecladoComputador({ raiz: () => document, janelas: "dialog[open]:not(.ss-wrap)", grupos: ".pick-grid, .seg, .chips, .swatches, [role=radiogroup], [role=group]", adicionar: ".tabbar .tab-add", abas: "#side a, .tabbar a, [role=tab]" });
if (!PREVIEW || window.INV_BACKEND) boot();
else window.INV_BOOT = boot;
