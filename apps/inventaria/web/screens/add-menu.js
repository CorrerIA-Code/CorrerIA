/* O menu Adicionar. */
import { openDialog, requestClose } from "../components/dialog.js";
import { dlgT } from "../components/item-row.js";
import { finalizeThen, finalizeSwap } from "../components/viewer.js";
import { voiceReady } from "../components/voice.js";
import { viewLovedOnes } from "../core/constants.js";
import { base } from "../core/router.js";
import { D, aiOn, assetsId, assetsOn, consId, consOn, isSearch, itemsOn } from "../core/state.js";
import { ic } from "../helpers/format.js";
import { html } from "../shared/lit.js";
import { openCatalog } from "./catalog.js";
import { openCatName } from "./categories.js";
import { openFiscalReceipt } from "./fiscal-receipt.js";
import { openEditor } from "./item-editor.js";
import { openDislike } from "./loved-and-hated.js";
import { openRoomNew } from "./room-forms.js";
import { zoneHere } from "./room.js";
import { openSaleChoose } from "./sales.js";
import { filtersOf, assetsKind, consumableKind, searchKind } from "./search.js";
import { aiStatus, voiceSplit } from "./settings.js";

let addMenuOpening = false;
// No Buscar, o que os filtros dizem (o tipo, o cômodo e a categoria); a pessoa ainda pode trocar na janela
function addContext() {
  const q = (base && base.q) || {}, kind = searchKind(q), F = filtersOf(kind);
  return {
    tipo: kind,
    room: F.room && !consumableKind(kind) && D.rooms.some((r) => r.id === q.room) ? q.room : "",
    cat: F.cats.some(([k]) => k === q.cat) ? q.cat : "",
  };
}
export async function openAddMenu() {
  const ctx = isSearch(base.name) ? addContext() : null;
  if (ctx && consumableKind(ctx.tipo) && consOn()) { openEditor({ room: consId(), cat: ctx.cat }); return; }
  if (ctx && assetsKind(ctx.tipo) && assetsOn()) { openEditor({ room: assetsId(), cat: ctx.tipo === "outros" ? "" : ctx.tipo }); return; }
  const rid = base.name === "room" ? base.id : (ctx && ctx.room) || null, zone = zoneHere() || null; // Numa zona, já nela
  const cat = ctx && ctx.tipo === "casa" ? ctx.cat : "";
  if (base.name === "bens") { openEditor({ room: assetsId() }); return; } // em Bens, Adicionar é um bem (sem foto do cômodo nem Falar)
  if (base.name === "cons") { openEditor({ room: consId() }); return; } // em Consumíveis, um consumível
  // Em Cômodos, um cômodo; em Categorias, uma categoria
  if (base.name === "rooms" && itemsOn()) { openRoomNew(); return; }
  if (base.name === "cats") { openCatName(null, itemsOn() || assetsOn() ? "" : "consumiveis"); return; }
  if (base.name === "vendas") { openSaleChoose(); return; } // Em Vendas, pôr um item à venda
  if (base.name === "amados") { openDislike(viewLovedOnes() === "odiei" ? "odiados" : "amados"); return; } // nos Amados, o Amar
  if (addMenuOpening) return;
  // com o Falar, a linha diz quem separa os itens: a IA, se houver uma pronta, ou o app (o mesmo teste do openCatalog)
  let st = null;
  if (voiceReady() && itemsOn()) { addMenuOpening = true; try { st = await aiStatus(); } finally { addMenuOpening = false; } }
  // Novo cômodo fica na aba Cômodos; aqui só o que entra no inventário
  const opts = [
    itemsOn() && ["item", "plus", "Adicionar item", "Com foto e valor, preenchendo os campos"],
    itemsOn() && aiOn() && ["catalog", "scan", "Catalogar itens com IA", "A IA lista vários itens de uma foto"],
    itemsOn() && voiceReady() && ["voice", "mic", "Falar os itens", `Diga o que tem e quanto vale; ${voiceSplit(st)}`],
    assetsOn() && base.name !== "rooms" && !rid && ["bem", "home", "Adicionar bem", "Casa, terreno, carro: o que fica fora de casa"], // por último: o que não é item da casa; nos cômodos, só itens
    consOn() && base.name !== "rooms" && !rid && ["cons", "drop", "Adicionar consumível", "Sabão, café, pilhas: o que se gasta"],
    (consOn() || (itemsOn() && (aiOn() || assetsOn()))) && base.name !== "rooms" && !rid && ["cupom", "receipt", "Nota fiscal", "A câmera lê o cupom e os itens entram sozinhos"],
  ].filter(Boolean);
  if (opts.length === 1) { openEditor({ room: { item: rid, bem: assetsId(), cons: consId() }[opts[0][0]], zone, cat: opts[0][0] === "item" ? cat : "" }); return; } // uma opção só: direto nela, sem um menu de uma linha
  const entry = openDialog({
    cls: "modal narrow", label: "Adicionar",
    html: html`<div class="dlg"><div class="dlg-h"><h2>${dlgT("plus", `Adicionar`)}</h2><button class="btn ghost icon" data-x tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
        <div class="dlg-b dlg-options"><ul class="opts" style="border-top:0">
          ${opts.map(([go, icon, title, sub], i) => html`<li style="padding:0;border:0"><button class="rrow nocode rrow-op${i === opts.length - 1 ? " at-end" : ""}" data-go="${go}">${ic(icon, "lg")}<span class="rn">${title}<small>${sub}</small></span></button></li>`)}
        </ul></div></div>`,
  });
  entry.dlg.addEventListener("click", (e) => {
    if (e.target.closest("[data-x]")) { requestClose(entry, { force: true }); return; }
    const b = e.target.closest("[data-go]");
    if (!b) return;
    const go = b.dataset.go;
    // As janelas que abrem na hora herdam a entrada do Adicionar (finalizeSwap); o Catalogar espera a IA antes
    if (go === "catalog" || go === "voice") { finalizeThen(entry, () => openCatalog({ room: rid, zone, voice: go === "voice" })); return; }
    finalizeSwap(entry, () => { if (go === "item") openEditor({ room: rid, zone, cat }); else if (go === "bem") openEditor({ room: assetsId() }); else if (go === "cons") openEditor({ room: consId() }); else if (go === "cupom") openFiscalReceipt({ room: rid }); });
  });
}
