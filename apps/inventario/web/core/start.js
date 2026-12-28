/* Abrir o app: o endereço de entrada, a primeira carga e a ligação com os arquivos comuns. */
import { requestClose } from "../components/dialog.js";
import { stack } from "../components/fields.js";
import { durTom, valFalta, valTxt } from "../components/item-row.js";
import { filtraSide, setSIDE_Q } from "../components/nav.js";
import { splitSpoken, wordsToNumbers } from "../components/voice.js";
import { siteOf, webFills } from "../components/web-photos.js";
import { LS, PREVIEW, ago, esc, money, moneyInput, moneyR, norm, numTxt, parseMoney, pct, pctFmt, plural, qtyClean, qtyLabel, qtyNum, qtyShort } from "../helpers/format.js";
import { openCatalog } from "../screens/catalog.js";
import { openCatName } from "../screens/categories.js";
import { moneyK, pctTxt } from "../screens/charts.js";
import { chatHtml } from "../screens/chat.js";
import { openCupomFiscal } from "../screens/fiscal-receipt.js";
import { openEditor } from "../screens/item-editor.js";
import { newsDate } from "../screens/item-research.js";
import { openOdiar } from "../screens/loved-and-hated.js";
import { setPESQ_TODAS } from "../screens/research.js";
import { openRoomNew, suggestCode } from "../screens/room-forms.js";
import { openVendaEscolher } from "../screens/sales.js";
import { setCFG_TODAS } from "../screens/settings-data.js";
import { CORES_DIA, CORES_ID, corDoDia } from "../shared/palette.js";
import { JANELA } from "../shared/window-mode.js";
import { CATS, VENCE, amadosVer, applyCats, pelaValidade, venceGrupo, venceNo } from "./constants.js";
import { renderView } from "./render.js";
import { base } from "./router.js";
import { S, aiOn, bensId, bensOn, consId, consOn, hl, itensOn } from "./state.js";
import { boot } from "./sync.js";
import { nearestAccent } from "./theme.js";

// O Adicionar pelo CorrerIA (o contrato no AGENTS.md do CorrerIA). NOVOS_JANELA: cada tipo do correria.json (NOVOS no server.py), com a tela que
// fica atrás no /novo/<tipo> e o que abre; um tipo desligado não abre.
const NOVOS_JANELA = {
  item: ["#/", itensOn, () => openEditor()],
  bem: ["#/bens", bensOn, () => openEditor({ room: bensId() })],
  consumivel: ["#/consumiveis", consOn, () => openEditor({ room: consId() })],
  comodo: ["#/comodos", itensOn, () => openRoomNew()],
  // A Nova categoria (a lista de início como a da tela Categorias) e o Catalogar itens com IA
  categoria: ["#/categorias", () => itensOn() || bensOn() || consOn(), () => openCatName(null, itensOn() || bensOn() ? "" : "consumiveis")],
  catalog: ["#/", () => itensOn() && aiOn(), () => openCatalog()],
  // O Pôr à venda de Mais › Vendas (a escolha do item, depois o preço)
  venda: ["#/vendas", () => itensOn() || bensOn(), () => openVendaEscolher()],
  // Sem o app_pc da 1.176.0: o Amar e o Odiar marca ou produto, com a mesma condição da tela Amados e odiados (os consumíveis ligados)
  amado: ["#/amados", consOn, () => { abaAmados("amei"); openOdiar("amados"); }],
  odiado: ["#/amados", consOn, () => { abaAmados("odiei"); openOdiar("odiados"); }],
  // Os Gostos do CorrerIA (um só no menu): a janela escolhe Amei ou Odiei, de início Amei (o amado e o odiado ficam para os endereços de antes)
  gosto: ["#/amados", consOn, () => { abaAmados("amei"); openOdiar("amados"); }],
  cupom: ["#/consumiveis", () => itensOn() || consOn(), () => openCupomFiscal({ url: new URLSearchParams(location.search).get("nfce") || "" })],
};
// a tela de trás (o /novo/amado sem a janela) na aba certa
function abaAmados(k) { if (amadosVer() !== k) { LS.set("amados-ver", k); if (base.name === "amados") renderView(false); } }
export const novoDe = (t) => (Object.prototype.hasOwnProperty.call(NOVOS_JANELA, t) && NOVOS_JANELA[t][1]() ? NOVOS_JANELA[t] : null);
export const JAN = { tipo: JANELA ? new URLSearchParams(location.search).get("novo") || "" : "", aberta: false, salvo: null, vistos: new Set() };
// O Adicionar e abrir outro na janela do CorrerIA: cada um gravado avisa o adicionado (a janela fica); o que já foi avisado não vira o salvo quando
// ela fecha
export function janelaAdicionou(nome, id) {
  if (!JANELA || !JAN.aberta) return;
  if (id) JAN.vistos.add(id);
  avisarFora({ novo: "adicionado", tipo: JAN.tipo, ...(nome ? { nome: String(nome).slice(0, 80) } : {}) });
}
function avisarFora(msg) {
  if (window.parent === window) return;
  try { window.parent.postMessage(msg, location.origin); } catch { /* outra origem em volta */ }
}
export async function abrirJanelaNovo() {
  const t = JAN.tipo, n = novoDe(t);
  if (!n) { avisarFora({ novo: "fechou", tipo: t, erro: "tipo" }); return; }
  const antes = new Set([...S.items.map((i) => "i" + i.id), ...S.rooms.map((r) => "r" + r.id)]);
  const aVenda = new Set(S.items.filter((i) => i.sale).map((i) => i.id));
  await n[2](); // O Catalogar pergunta da IA antes de abrir: sem esperar, a moldura achava que ele tinha fechado
  if (!stack.length) { avisarFora({ novo: "fechou", tipo: t }); return; }
  JAN.aberta = true;
  const acompanhar = (entry) => {
    entry.dlg.classList.add("janela-pagina");
    entry.janelaNovo = true;
    const fechou = entry.onClose;
    // fechada (salva ou não): o que apareceu de novo nos itens ou nos cômodos é o salvo, com o nome (na venda, o item que passou a estar à venda);
    // uma janela que abriu outra no lugar (a escolha do item e depois o preço) segue nela
    entry.onClose = () => {
      if (fechou) fechou();
      setTimeout(() => {
        if (!JAN.aberta) return;
        const top = stack[stack.length - 1];
        if (top && !top.janelaNovo) { acompanhar(top); return; }
        JAN.aberta = false;
        const it = t === "venda" ? S.items.find((i) => i.sale && !aVenda.has(i.id)) : S.items.find((i) => !antes.has("i" + i.id) && !JAN.vistos.has(i.id));
        const novo = JAN.salvo != null ? { name: JAN.salvo } : t === "comodo" ? S.rooms.find((x) => !antes.has("r" + x.id) && !JAN.vistos.has(x.id)) : it;
        avisarFora(novo ? { novo: "salvo", tipo: t, ...(novo.name ? { nome: String(novo.name) } : {}) } : { novo: "fechou", tipo: t });
      }, 0);
    };
  };
  acompanhar(stack[stack.length - 1]);
  requestAnimationFrame(() => avisarFora({ novo: "pronto", tipo: t }));
}
// a ordem da página em volta (só dela e da mesma origem): a caixa de seleção aberta fecha; com a pergunta «Salvar as
// mudanças?» aberta, fecha sem salvar; senão fecha a janela de cima, como o X (com a pergunta se mudou algo)
if (JANELA) window.addEventListener("message", (e) => {
  if (e.source !== window.parent || e.origin !== location.origin || !e.data || e.data.novo !== "fechar") return;
  if (window.__selectSheet && window.__selectSheet.isOpen()) { history.back(); return; }
  const top = stack[stack.length - 1];
  if (!top) { if (JAN.aberta) { JAN.aberta = false; avisarFora({ novo: "fechou", tipo: JAN.tipo }); } return; }
  if (top.pergunta) top.responder("descartar");
  else requestClose(top);
});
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
