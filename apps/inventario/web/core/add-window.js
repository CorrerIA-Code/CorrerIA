/* A janela de adicionar que o CorrerIA abre (/novo/<tipo>): o que cada tipo abre e o que se conta à página em volta. */
import { requestClose } from "../components/dialog.js";
import { stack } from "../components/fields.js";
import { LS } from "../helpers/format.js";
import { openCatalog } from "../screens/catalog.js";
import { openCatName } from "../screens/categories.js";
import { openCupomFiscal } from "../screens/fiscal-receipt.js";
import { openEditor } from "../screens/item-editor.js";
import { openOdiar } from "../screens/loved-and-hated.js";
import { openRoomNew } from "../screens/room-forms.js";
import { openVendaEscolher } from "../screens/sales.js";
import { JANELA } from "../shared/window-mode.js";
import { amadosVer } from "./constants.js";
import { renderView } from "./render.js";
import { base } from "./router.js";
import { S, aiOn, bensId, bensOn, consId, consOn, itensOn } from "./state.js";

// O Adicionar pelo CorrerIA (o contrato no AGENTS.md do CorrerIA). NOVOS_JANELA: cada tipo do correria.json (NOVOS no server.py), com a tela que
// fica atrás no /novo/<tipo> e o que abre; um tipo desligado não abre.
const NOVOS_JANELA = {
  item: ["#/", () => itensOn(), () => openEditor()],
  bem: ["#/bens", () => bensOn(), () => openEditor({ room: bensId() })],
  consumivel: ["#/consumiveis", () => consOn(), () => openEditor({ room: consId() })],
  comodo: ["#/comodos", () => itensOn(), () => openRoomNew()],
  // A Nova categoria (a lista de início como a da tela Categorias) e o Catalogar itens com IA
  categoria: ["#/categorias", () => itensOn() || bensOn() || consOn(), () => openCatName(null, itensOn() || bensOn() ? "" : "consumiveis")],
  catalog: ["#/", () => itensOn() && aiOn(), () => openCatalog()],
  // O Pôr à venda de Mais › Vendas (a escolha do item, depois o preço)
  venda: ["#/vendas", () => itensOn() || bensOn(), () => openVendaEscolher()],
  // Sem o app_pc da 1.176.0: o Amar e o Odiar marca ou produto, com a mesma condição da tela Amados e odiados (os consumíveis ligados)
  amado: ["#/amados", () => consOn(), () => { abaAmados("amei"); openOdiar("amados"); }],
  odiado: ["#/amados", () => consOn(), () => { abaAmados("odiei"); openOdiar("odiados"); }],
  // Os Gostos do CorrerIA (um só no menu): a janela escolhe Amei ou Odiei, de início Amei (o amado e o odiado ficam para os endereços de antes)
  gosto: ["#/amados", () => consOn(), () => { abaAmados("amei"); openOdiar("amados"); }],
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
