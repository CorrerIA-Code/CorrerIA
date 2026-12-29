/* O menu Adicionar. */
import { openDialog, requestClose } from "../components/dialog.js";
import { dlgT } from "../components/item-row.js";
import { finalizeThen, finalizeTroca } from "../components/viewer.js";
import { voiceReady } from "../components/voice.js";
import { amadosVer } from "../core/constants.js";
import { base } from "../core/router.js";
import { D, aiOn, bensId, bensOn, consId, consOn, eBusca, itensOn } from "../core/state.js";
import { ic } from "../helpers/format.js";
import { html } from "../shared/lit.js";
import { openCatalog } from "./catalog.js";
import { openCatName } from "./categories.js";
import { openCupomFiscal } from "./fiscal-receipt.js";
import { openEditor } from "./item-editor.js";
import { openOdiar } from "./loved-and-hated.js";
import { openRoomNew } from "./room-forms.js";
import { zonaAqui } from "./room.js";
import { openVendaEscolher } from "./sales.js";
import { filtrosDe, tipoBens, tipoCons, tipoDaBusca } from "./search.js";
import { aiStatus, voiceSplit } from "./settings.js";

let addMenuOpening = false;
// No Buscar, o que os filtros dizem (o tipo, o cômodo e a categoria); a pessoa ainda pode trocar na janela
function addContexto() {
  const q = (base && base.q) || {}, tipo = tipoDaBusca(q), F = filtrosDe(tipo);
  return {
    tipo,
    room: F.room && !tipoCons(tipo) && D.rooms.some((r) => r.id === q.room) ? q.room : "",
    cat: F.cats.some(([k]) => k === q.cat) ? q.cat : "",
  };
}
export async function openAddMenu() {
  const ctx = eBusca(base.name) ? addContexto() : null;
  if (ctx && tipoCons(ctx.tipo) && consOn()) { openEditor({ room: consId(), cat: ctx.cat }); return; }
  if (ctx && tipoBens(ctx.tipo) && bensOn()) { openEditor({ room: bensId(), cat: ctx.tipo === "outros" ? "" : ctx.tipo }); return; }
  const rid = base.name === "room" ? base.id : (ctx && ctx.room) || null, zone = zonaAqui() || null; // Numa zona, já nela
  const cat = ctx && ctx.tipo === "casa" ? ctx.cat : "";
  if (base.name === "bens") { openEditor({ room: bensId() }); return; } // em Bens, Adicionar é um bem (sem foto do cômodo nem Falar)
  if (base.name === "cons") { openEditor({ room: consId() }); return; } // em Consumíveis, um consumível
  // Em Cômodos, um cômodo; em Categorias, uma categoria
  if (base.name === "rooms" && itensOn()) { openRoomNew(); return; }
  if (base.name === "cats") { openCatName(null, itensOn() || bensOn() ? "" : "consumiveis"); return; }
  if (base.name === "vendas") { openVendaEscolher(); return; } // Em Vendas, pôr um item à venda
  if (base.name === "amados") { openOdiar(amadosVer() === "odiei" ? "odiados" : "amados"); return; } // nos Amados, o Amar
  if (addMenuOpening) return;
  // com o Falar, a linha diz quem separa os itens: a IA, se houver uma pronta, ou o app (o mesmo teste do openCatalog)
  let st = null;
  if (voiceReady() && itensOn()) { addMenuOpening = true; try { st = await aiStatus(); } finally { addMenuOpening = false; } }
  // Novo cômodo fica na aba Cômodos; aqui só o que entra no inventário
  const opts = [
    itensOn() && ["item", "plus", "Adicionar item", "Com foto e valor, preenchendo os campos"],
    itensOn() && aiOn() && ["catalog", "scan", "Catalogar itens com IA", "A IA lista vários itens de uma foto"],
    itensOn() && voiceReady() && ["voice", "mic", "Falar os itens", `Diga o que tem e quanto vale; ${voiceSplit(st)}`],
    bensOn() && base.name !== "rooms" && !rid && ["bem", "home", "Adicionar bem", "Casa, terreno, carro: o que fica fora de casa"], // por último: o que não é item da casa; nos cômodos, só itens
    consOn() && base.name !== "rooms" && !rid && ["cons", "drop", "Adicionar consumível", "Sabão, café, pilhas: o que se gasta"],
    (consOn() || (itensOn() && (aiOn() || bensOn()))) && base.name !== "rooms" && !rid && ["cupom", "receipt", "Nota fiscal", "A câmera lê o cupom e os itens entram sozinhos"],
  ].filter(Boolean);
  if (opts.length === 1) { openEditor({ room: { item: rid, bem: bensId(), cons: consId() }[opts[0][0]], zone, cat: opts[0][0] === "item" ? cat : "" }); return; } // uma opção só: direto nela, sem um menu de uma linha
  const entry = openDialog({
    cls: "modal narrow", label: "Adicionar",
    html: html`<div class="dlg"><div class="dlg-h"><h2>${dlgT("plus", `Adicionar`)}</h2><button class="btn ghost icon" data-x tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
        <div class="dlg-b dlg-opcoes"><ul class="opts" style="border-top:0">
          ${opts.map(([go, icon, title, sub], i) => html`<li style="padding:0;border:0"><button class="rrow nocode rrow-op${i === opts.length - 1 ? " fim" : ""}" data-go="${go}">${ic(icon, "lg")}<span class="rn">${title}<small>${sub}</small></span></button></li>`)}
        </ul></div></div>`,
  });
  entry.dlg.addEventListener("click", (e) => {
    if (e.target.closest("[data-x]")) { requestClose(entry, { force: true }); return; }
    const b = e.target.closest("[data-go]");
    if (!b) return;
    const go = b.dataset.go;
    // As janelas que abrem na hora herdam a entrada do Adicionar (finalizeTroca); o Catalogar espera a IA antes
    if (go === "catalog" || go === "voice") { finalizeThen(entry, () => openCatalog({ room: rid, zone, voice: go === "voice" })); return; }
    finalizeTroca(entry, () => { if (go === "item") openEditor({ room: rid, zone, cat }); else if (go === "bem") openEditor({ room: bensId() }); else if (go === "cons") openEditor({ room: consId() }); else if (go === "cupom") openCupomFiscal({ room: rid }); });
  });
}
