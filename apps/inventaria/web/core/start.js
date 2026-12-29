/* Abrir o app: o endereço de entrada, a primeira carga e a ligação com os arquivos comuns. */
import { durTom, valFalta, valTxt } from "../components/item-row.js";
import { filtraSide, setSIDE_Q } from "../components/nav.js";
import { splitSpoken, wordsToNumbers } from "../components/voice.js";
import { siteOf, webFills } from "../components/web-photos.js";
import { PREVIEW, ago, esc, money, moneyInput, moneyR, norm, numTxt, parseMoney, pct, pctFmt, plural, qtyClean, qtyLabel, qtyNum, qtyShort } from "../helpers/format.js";
import { moneyK, pctTxt } from "../screens/charts.js";
import { chatHtml } from "../screens/chat.js";
import { newsDate } from "../screens/item-research.js";
import { setPESQ_TODAS } from "../screens/research.js";
import { suggestCode } from "../screens/room-forms.js";
import { setCFG_TODAS } from "../screens/settings-data.js";
import { CORES_DIA, CORES_ID, corDoDia } from "../shared/palette.js";
import { CATS, VENCE, applyCats, pelaValidade, venceGrupo, venceNo } from "./constants.js";
import { renderView } from "./render.js";
import { base } from "./router.js";
import { hl } from "./state.js";
import { boot } from "./sync.js";
import { nearestAccent } from "./theme.js";

// os testes da tela (tests/e2e) pedem as funções puras para conferir as contas e as regras
if (typeof window.INV_TEST === "function") {
  window.INV_TEST({ esc, norm, numTxt, money, moneyR, plural, pct, pctFmt, ago, parseMoney, moneyInput, qtyClean, qtyNum, qtyLabel, qtyShort,
    splitSpoken, wordsToNumbers, newsDate, moneyK, pctTxt, chatHtml, webFills, siteOf, suggestCode, hl, applyCats, cats: () => CATS,
    colorOfDay: corDoDia, nearestAccent, dayAccents: () => CORES_DIA, accents: () => CORES_ID, venceGrupo, venceNo, durTom, vence: () => VENCE, valTxt, valFalta, pelaValidade });
}
// As setas nas escolhas e o Tab com uma parada por campo, na janela aberta (o teclas.js, o mesmo em todos os apps)
if (window.abaNova) window.abaNova.ligar(document); // A tela numa aba nova pelo botão do meio do mouse
if (window.appsDoSite) window.appsDoSite.ligar(document); // No site do CorrerIA, o nome do app no alto abre a lista de apps
// O Abrir tudo e o Fechar tudo; Nas janelas também, numa linha no alto: sem o ícone, a linha de baixo, a letra menor
if (window.semCorte) window.semCorte.observar(document, { botoes: ".seg > button, .btn, .chip, .pk, .ia-lg" });
if (window.dobrarTudo) window.dobrarTudo.observar(document, { janelas: [{ janela: ".dlg-b", topo: ".dlg-h", cabecas: ".field.dobravel > [aria-expanded]" }] }); // O botão no .dlg-h, antes do X
// Por um instante, as Configurações desenham os cartões de todas as abas, e o Abrir tudo e o Fechar tudo tocam em todos
document.addEventListener("input", (e) => { if (e.target && e.target.id === "side-busca") { setSIDE_Q(e.target.value); filtraSide(); } });
document.addEventListener("dobrartudo-todas", (e) => {
  if (base.name === "data") { setCFG_TODAS(!!e.detail.liga); renderView(false); }
  else if (base.name === "news") { setPESQ_TODAS(!!e.detail.liga); renderView(false); } // As abas das Pesquisas da IA
});
if (window.tecladoComputador) window.tecladoComputador({ raiz: () => document, janelas: "dialog[open]:not(.ss-wrap)", grupos: ".pick-grid, .seg, .chips, .swatches, [role=radiogroup], [role=group]", adicionar: ".tabbar .tab-add", abas: "#side a, .tabbar a, [role=tab]" });
if (!PREVIEW || window.INV_BACKEND) boot();
else window.INV_BOOT = boot;
