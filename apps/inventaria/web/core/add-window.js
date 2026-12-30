/* A janela de adicionar que o CorrerIA abre (/novo/<tipo>): o que cada tipo abre e o que se conta à página em volta. */
import { requestClose } from "../components/dialog.js";
import { stack } from "../components/fields.js";
import { LS } from "../helpers/format.js";
import { openCatalog } from "../screens/catalog.js";
import { openCatName } from "../screens/categories.js";
import { openFiscalReceipt } from "../screens/fiscal-receipt.js";
import { openEditor } from "../screens/item-editor.js";
import { openDislike } from "../screens/loved-and-hated.js";
import { openRoomNew } from "../screens/room-forms.js";
import { openSaleChoose } from "../screens/sales.js";
import { DIALOG } from "../shared/window-mode.js";
import { viewLovedOnes } from "./constants.js";
import { renderView } from "./render.js";
import { base } from "./router.js";
import { S, aiOn, assetsId, assetsOn, consId, consOn, itemsOn } from "./state.js";

// O Adicionar pelo CorrerIA (o contrato no AGENTS.md do CorrerIA). NEW_DIALOG: cada tipo do correria.json (NOVOS no server.py), com a tela que
// fica atrás no /novo/<tipo> e o que abre; um tipo desligado não abre.
const NEW_DIALOG = {
  item: ["#/", () => itemsOn(), () => openEditor()],
  bem: ["#/bens", () => assetsOn(), () => openEditor({ room: assetsId() })],
  consumivel: ["#/consumiveis", () => consOn(), () => openEditor({ room: consId() })],
  comodo: ["#/comodos", () => itemsOn(), () => openRoomNew()],
  // A Nova categoria (a lista de início como a da tela Categorias) e o Catalogar itens com IA
  categoria: ["#/categorias", () => itemsOn() || assetsOn() || consOn(), () => openCatName(null, itemsOn() || assetsOn() ? "" : "consumiveis")],
  catalog: ["#/", () => itemsOn() && aiOn(), () => openCatalog()],
  // O Pôr à venda de Mais › Vendas (a escolha do item, depois o preço)
  venda: ["#/vendas", () => itemsOn() || assetsOn(), () => openSaleChoose()],
  // Sem o app_pc da 1.176.0: o Amar e o Odiar marca ou produto, com a mesma condição da tela Amados e odiados (os consumíveis ligados)
  amado: ["#/amados", () => consOn(), () => { lovedTab("amei"); openDislike("amados"); }],
  odiado: ["#/amados", () => consOn(), () => { lovedTab("odiei"); openDislike("odiados"); }],
  // Os Gostos do CorrerIA (um só no menu): a janela escolhe Amei ou Odiei, de início Amei (o amado e o odiado ficam para os endereços de antes)
  gosto: ["#/amados", () => consOn(), () => { lovedTab("amei"); openDislike("amados"); }],
  cupom: ["#/consumiveis", () => itemsOn() || consOn(), () => openFiscalReceipt({ url: new URLSearchParams(location.search).get("nfce") || "" })],
};
// a tela de trás (o /novo/amado sem a janela) na aba certa
function lovedTab(k) { if (viewLovedOnes() !== k) { LS.set("amados-ver", k); if (base.name === "amados") renderView(false); } }
export const newItemOf = (t) => (Object.prototype.hasOwnProperty.call(NEW_DIALOG, t) && NEW_DIALOG[t][1]() ? NEW_DIALOG[t] : null);
export const JAN = { tipo: DIALOG ? new URLSearchParams(location.search).get("novo") || "" : "", aberta: false, salvo: null, vistos: new Set() };
// O Adicionar e abrir outro na janela do CorrerIA: cada um gravado avisa o adicionado (a janela fica); o que já foi avisado não vira o salvo quando
// ela fecha
export function dialogAdded(name, id) {
  if (!DIALOG || !JAN.aberta) return;
  if (id) JAN.vistos.add(id);
  notifyOutside({ novo: "adicionado", tipo: JAN.tipo, ...(name ? { nome: String(name).slice(0, 80) } : {}) });
}
function notifyOutside(msg) {
  if (window.parent === window) return;
  try { window.parent.postMessage(msg, location.origin); } catch { /* outra origem em volta */ }
}
export async function openNewDialog() {
  const t = JAN.tipo, n = newItemOf(t);
  if (!n) { notifyOutside({ novo: "fechou", tipo: t, erro: "tipo" }); return; }
  const before = new Set([...S.items.map((i) => "i" + i.id), ...S.rooms.map((r) => "r" + r.id)]);
  const onSale = new Set(S.items.filter((i) => i.sale).map((i) => i.id));
  await n[2](); // O Catalogar pergunta da IA antes de abrir: sem esperar, a moldura achava que ele tinha fechado
  if (!stack.length) { notifyOutside({ novo: "fechou", tipo: t }); return; }
  JAN.aberta = true;
  const follow = (entry) => {
    entry.dlg.classList.add("janela-pagina");
    entry.janelaNovo = true;
    const didClose = entry.onClose;
    // fechada (salva ou não): o que apareceu de novo nos itens ou nos cômodos é o salvo, com o nome (na venda, o item que passou a estar à venda);
    // uma janela que abriu outra no lugar (a escolha do item e depois o preço) segue nela
    entry.onClose = () => {
      if (didClose) didClose();
      setTimeout(() => {
        if (!JAN.aberta) return;
        const top = stack[stack.length - 1];
        if (top && !top.janelaNovo) { follow(top); return; }
        JAN.aberta = false;
        const it = t === "venda" ? S.items.find((i) => i.sale && !onSale.has(i.id)) : S.items.find((i) => !before.has("i" + i.id) && !JAN.vistos.has(i.id));
        const newItem = JAN.salvo != null ? { name: JAN.salvo } : t === "comodo" ? S.rooms.find((x) => !before.has("r" + x.id) && !JAN.vistos.has(x.id)) : it;
        notifyOutside(newItem ? { novo: "salvo", tipo: t, ...(newItem.name ? { nome: String(newItem.name) } : {}) } : { novo: "fechou", tipo: t });
      }, 0);
    };
  };
  follow(stack[stack.length - 1]);
  requestAnimationFrame(() => notifyOutside({ novo: "pronto", tipo: t }));
}
// a ordem da página em volta (só dela e da mesma origem): a caixa de seleção aberta fecha; com a pergunta «Salvar as
// mudanças?» aberta, fecha sem salvar; senão fecha a janela de cima, como o X (com a pergunta se mudou algo)
if (DIALOG) window.addEventListener("message", (e) => {
  if (e.source !== window.parent || e.origin !== location.origin || !e.data || e.data.novo !== "fechar") return;
  if (window.__selectSheet && window.__selectSheet.isOpen()) { history.back(); return; }
  const top = stack[stack.length - 1];
  if (!top) { if (JAN.aberta) { JAN.aberta = false; notifyOutside({ novo: "fechou", tipo: JAN.tipo }); } return; }
  if (top.pergunta) top.answer("descartar");
  else requestClose(top);
});
