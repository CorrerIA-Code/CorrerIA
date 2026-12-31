/* A ficha do item. */
import { API } from "../api/server.js";
import { attachmentsHtml, loadNotebook } from "../components/attachments.js";
import { confirmBox, openDialog, requestClose } from "../components/dialog.js";
import { cardOf, daysUntil, warUntil, warBr, warDays, warTxt, dueDateOf, dueDateTxt } from "../components/fields.js";
import { cardHtml, durTone, lentHtml, dateTone, valMissing } from "../components/item-row.js";
import { readResearch, forResearch, researchSpecSheetHtml } from "../components/research.js";
import { fail, dialogScroll, toast } from "../components/toast.js";
import { profileAt, setRecordIn, siteOf } from "../components/web-photos.js";
import { CAT, CCAT, durUntil, durEnd, durNum, durText, stillMissing, valData } from "../core/constants.js";
import { refreshAll } from "../core/render.js";
import { base, hashOf, inAppNavs, setSheet, sheet } from "../core/router.js";
import { houseNumber, D, S, aiOn, attOn, apOn, assetsGroup, consRoomOn, shortDate, deprecOn, derive, isAssets, isCons, lightOf, electricityTxt, memoriaOn, newsOn, previousNames, partsOn, pillTxt, removeItem, serpPhotosOn, setRev, tagOf, rateOf, rateTxt, upsertItem, usedAt, visionOn, vl, zonesOn } from "../core/state.js";
import { $, SOURCES, ic, int, money, qtyClean, qtyLabel, qtyNum, src } from "../helpers/format.js";
import { draw, html, intercalar, keyed, nothing, renderInto } from "../shared/lit.js";
import { itemManualHtml, loadItemManual } from "./item-manual.js";
import { annotationsHtml, loadNotes } from "./item-notes.js";
import { IUSA, recOn, usesHtml } from "./item-parts.js";
import { carHtml, repairsHtml, isCar, loadCar } from "./item-repairs.js";
import { IMAN, IMARKET, INEWS, IPAR, IREC, externalLink, loadItemFipe, manualOn, marketOn, parOn } from "./item-research.js";
import { purchasesHtml, loadPurchases } from "./item-shopping.js";
import { repairOn, loadTasks, tasksHtml } from "./item-tasks.js";
import { fileHtml, tasteHtml } from "./loved-and-hated.js";
import { newsOv } from "./research.js";
import { saleHtml } from "./sales.js";
import { keptFor } from "../shared/number-field.js";

export function showItemSheet(it) {
  const brand = keyed(it.id, itemSheetHtml(it)); // outro item nasce de novo; o mesmo só muda o que mudou
  if (sheet) {
    // O mesmo item desenhado de novo (o Amei, o Arquivar) fica onde estava, e não volta para o alto
    const body = sheet.itemId === it.id && dialogScroll(sheet.dlg), y = body ? body.scrollTop : 0;
    const box = sheet.dlg.querySelector("#toasts");
    draw(brand, sheet.dlg);
    if (box) sheet.dlg.append(box);
    if (y) { const c = dialogScroll(sheet.dlg); if (c) c.scrollTop = y; }
    sheet.dlg.setAttribute("aria-label", it.name); sheet.itemId = it.id; sheet.closing = false;
  } else {
    setSheet(openDialog({ cls: "sheet", html: brand, routed: true, label: it.name }));
    sheet.itemId = it.id;
    sheet.onRouteClose = leaveItem;
    sheet.onClose = () => { setSheet(null); for (const P of [INEWS, IREC, IPAR, IMARKET]) { forResearch(P); P.id = null; } IMAN.gen++; IMAN.id = null; IUSA.gen++; IUSA.id = null; };
  }
  if (manualOn(it)) loadItemManual(it);
  if (recOn(it)) readResearch(IREC, it);
  if (marketOn(it)) readResearch(IMARKET, it);
  if (it.fipe && isAssets(it.room)) loadItemFipe(it);
  if (parOn(it)) readResearch(IPAR, it);
  if (newsOn() && it.cat === "eletronicos") { const r = newsOv && newsOv.itens && newsOv.itens[it.id]; readResearch(INEWS, it, r ? { r } : null); } // as novidades são só dos eletrônicos
  if (S.resolvia) loadTasks(it);
  if (isCar(it)) loadCar(it);
  if (memoriaOn() && !isCons(it.room)) loadNotes(it); // Também nos bens
  if (S.economia && isCons(it.room)) loadPurchases(it);
  if (attOn() && (S.notebook || {}).conectado && (it.anexos || []).some((a) => a.nb)) loadNotebook(it.id);
  const target = profileAt && $(`[data-slot="${profileAt}"]`, sheet.dlg);
  setRecordIn("");
  if (target) {
    target.scrollIntoView({ block: "center" });
    ($('[aria-pressed="true"]', target) || $("button", target)).focus({ preventScroll: true });
  }
}
function leaveItem() {
  if (inAppNavs > 0) history.back();
  else location.replace(hashOf(base));
}
export function galleryHtml(it, i = 0) {
  const ph = it.photos || [];
  const web = (it.photoSrc || {})[ph[i]];
  return html`<div class="gal"><button type="button" class="gal-main" data-act="viewer-item" data-id="${it.id}" data-i="${i}" aria-label="Ampliar foto">
        <img src="${src(ph[i], "photos")}" alt="Foto de ${it.name}" decoding="async" fetchpriority="high"></button></div>
      ${web ? html`<p class="gal-src">${ic("info", "sm")}<span>Foto ilustrativa de <a href="${web}" target="_blank" rel="noopener noreferrer">${siteOf(web)}</a></span></p>` : ""}
      ${ph.length > 1 ? html`<div class="gal-thumbs">${ph.map((p, k) => html`<button type="button" data-act="gal" data-id="${it.id}" data-i="${k}" aria-current="${k === i}" aria-label="Foto ${k + 1}"><img src="${src(p)}" alt="" width="64" height="64" loading="lazy" decoding="async"></button>`)}</div>` : ""}`;
}
function itemSheetHtml(it) {
  const room = D.roomById.get(it.room) || { id: it.room, code: "?", name: it.room };
  const n = qtyNum(it.qty);
    return html`<div class="dlg">
      <div class="dlg-h"><span class="mt">${tagOf(it)}</span><h2 class="sr">${it.name}</h2><span style="flex:1"></span>
        ${/* Sem o Conversar no alto da janela do item */ ""}
        <button type="button" class="btn ghost icon" data-act="sheet-close" tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
      <div class="dlg-b">
        <div data-slot="gallery" ${renderInto((it.photos || []).length ? galleryHtml(it, 0)
        : html`<div class="gal"><div class="gal-none">${ic("image", "lg")}<span>Sem foto</span><div class="gal-acts">
              <button type="button" class="btn sm" data-act="item-edit" data-id="${it.id}">${ic("plus", "sm")}Adicionar foto</button>
              ${aiOn() || serpPhotosOn() ? html`<button type="button" class="btn sm" data-act="web-photo" data-id="${it.id}">${ic("search", "sm")}Buscar na internet</button>` : ""}</div></div></div>`)}></div>
        ${(it.photos || []).length && (aiOn() || visionOn()) ? html`<div class="gal-id"><button type="button" class="btn" data-act="item-identificar" data-id="${it.id}">${ic("scan")}${aiOn() ? "Identificar com IA" : "Identificar pela foto"}</button></div>` : ""}
        <div class="ihead"><h1>${it.name}</h1>
          <div class="ival">${room.kind === "consumiveis" // Um consumível: quanto dura (estimado); sem quantidade e sem valor
          ? (durNum(it.dur) ? html`<span class="big">${durText(it.dur)}</span><span class="unit">duração estimada</span>` : "")
          : html`<span class="big">${money(vl(it))}</span>${n && n > 1 ? html`<span class="unit">${int(n)} unidades, ${money(vl(it) / n)} cada</span>` : qtyClean(it.qty) !== "1" ? html`<span class="unit">${qtyLabel(it.qty)}</span>` : ""}`}
            ${deprecOn() && room.kind !== "consumiveis" && +it.value && Math.abs(vl(it) - it.value) >= 0.005 ? html`<span class="unit" data-slot="valor-gravado">${`${money(+it.value)} em ${shortDate(it.valueAt || it.createdAt)}, ${rateTxt(rateOf(it))} ao ano`}</span>` : ""}</div></div>
        ${it.details ? html`<p class="idet">${it.details}</p>` : ""}
        ${it.flag ? html`<p class="inote">${ic("info")}<span>${it.flag}</span></p>` : ""}
        <dl class="props">
          <dt>${room.kind ? "Onde" : "Cômodo"}</dt><dd><a tabindex="-1" href="${room.kind === "bens" ? "#/bens" : room.kind === "consumiveis" ? "#/consumiveis" : `#/c/${encodeURIComponent(room.id)}`}"><span class="mt soft">${room.code}</span><span class="rnm">${room.name}</span></a></dd>
          ${zonesOn() && it.zone && room.kind !== "consumiveis" ? html`<dt>Zona</dt><dd>${it.zone}</dd>` : ""}
          ${room.kind === "consumiveis"
          ? html`<dt>Categoria</dt><dd><a tabindex="-1" href="#/buscar?tipo=consumiveis&amp;cat=${CCAT[it.cat] ? it.cat : "c-outros"}"><span class="rnm">${CCAT[it.cat] || "Outros"}</span></a></dd>
          ${consRoomOn() ? html`<dt>Usado em</dt><dd data-slot="usado-em">${usedAt(it).length ? intercalar(usedAt(it).map((r) => html`<a tabindex="-1" href="#/c/${encodeURIComponent(r.id)}"><span class="rnm">${r.name}</span></a>`), ", ") : "Nenhum cômodo"}</dd>` : ""}
          ${durUntil(it) ? html`<dt>Dura até</dt><dd data-slot="dura-ate" class=${durTone(it) || nothing}>${durUntil(it)}${durEnd(it) ? " · acabou" : ""}</dd>` : html`<dt>Duração estimada</dt><dd>Sem duração</dd>`}
          ${valData(it) ? html`<dt>Validade</dt><dd data-slot="validade" class=${dateTone(valData(it)) || nothing}>${[warBr(it.validade), stillMissing(valData(it)) < 0 ? "venceu" : valMissing(it)].filter(Boolean).join(" · ")}</dd>` : ""}
          ${it.lote ? html`<dt>Lote</dt><dd data-slot="lote">${it.lote}</dd>` : ""}`
          : room.kind === "bens" // Um bem não tem categoria, tem o tipo (como no editor)
            ? html`<dt>Tipo</dt><dd><a tabindex="-1" href="#/buscar?tipo=${assetsGroup(it) || "outros"}&amp;ord=val"><span class="rnm">${{ imoveis: "Imóvel", veiculos: "Veículo" }[assetsGroup(it)] || "Outro bem"}</span></a></dd>
          <dt>Quantidade</dt><dd>${qtyLabel(it.qty)}</dd>`
            : html`<dt>Categoria</dt><dd><a tabindex="-1" href="#/buscar?cat=${CAT[it.cat] ? it.cat : "outros"}&amp;ord=val"><span class="rnm">${CAT[it.cat] || "Outros"}</span></a></dd>
          <dt>Quantidade</dt><dd>${qtyLabel(it.qty)}</dd>`}
          ${room.kind !== "consumiveis" && warTxt(it) ? html`<dt>Garantia até</dt><dd data-slot="garantia" class=${warDays(it) < 0 ? 'at-end' : nothing}>${warTxt(it)}${warUntil(it) !== String(it.warranty) ? " · com a do cartão" : ""}</dd>` : ""}
          ${room.kind !== "consumiveis" && dueDateOf(it) ? html`<dt>${dueDateOf(it).tipo === "devolver" ? "Devolver até" : "Reclamar de defeito até"}</dt><dd data-slot="prazo">${dueDateTxt(dueDateOf(it))}</dd>` : ""}
${apOn() && it.pilha && !isCons(it.room) ? html`<dt>Pilha</dt><dd data-slot="pilha">${pillTxt(it.pilha)}</dd>` : ""}
${lightOf(it) ? html`<dt>Luz</dt><dd data-slot="luz">${electricityTxt(lightOf(it))}</dd>` : ""}
${manualOn(it) && (it.brand || it.model) ? html`<dt>Marca e modelo</dt><dd data-slot="marca-modelo">${[it.brand, it.model].filter(Boolean).join(" · ")}</dd>` : ""}
${manualOn(it) && it.manual ? html`<dt>Manual</dt><dd data-slot="manual">${externalLink(it.manual.url, it.manual.titulo, "file")}</dd>` : ""}
${room.kind === "bens" && it.fipe ? html`<dt>Tabela FIPE</dt><dd data-slot="fipe" ${renderInto(`${it.fipe} · ${it.fipeYear || ""}`)}></dd>` : ""}
          ${previousNames(it).length ? html`<dt>Juntado com</dt><dd data-slot="juntado">${previousNames(it).join(" · ")}</dd>` : ""}
          <dt>Origem</dt><dd>${SOURCES[it.source] || "Cadastro manual"}</dd>
        </dl>
        ${isCar(it) ? html`<div class="inews item-car" data-slot="item-carro" aria-live="polite" ${renderInto(carHtml(it))}></div>` : ""}
        ${it.lentTo && room.kind !== "consumiveis" ? html`<div class="inews item-lent" data-slot="item-emp">${lentHtml(it)}</div>` : ""}
        ${cardOf(it) && daysUntil(it.card.ate) >= 0 ? html`<div class="inews item-car-row" data-slot="item-cartao">${cardHtml(it)}</div>` : ""}
        ${attOn() && room.kind !== "consumiveis" ? html`<div class="inews item-attachments" data-slot="item-anexos">${attachmentsHtml(it)}</div>` : ""}
        ${partsOn() && !room.kind ? html`<div class="inews item-used-by" data-slot="item-usa" ${renderInto(usesHtml(it))}></div>` : ""}
        ${room.kind === "consumiveis" ? html`<div class="inews item-taste" data-slot="item-gosto">${tasteHtml(it)}</div>` : ""}
        ${room.kind === "consumiveis" ? html`<div class="inews item-files" data-slot="item-arq">${fileHtml(it)}</div>` : ""}
        ${room.kind !== "consumiveis" ? html`<div class="inews item-sale" data-slot="item-venda">${saleHtml(it)}</div>` : ""}
        ${S.resolvia && room.kind !== "consumiveis" ? html`<div class="inews itasks" data-slot="item-tarefas">
          <h3 class="inews-h">${ic("checks")}Tarefas no ResolvIA</h3>
          <div data-slot="tarefas-lista" aria-live="polite" ${renderInto(tasksHtml(it))}></div>
          <button type="button" class="btn" data-act="tarefa-nova" data-id="${it.id}">${ic("plus")}Nova tarefa</button></div>` : ""}
        ${repairOn(it) ? html`<div class="inews icons" data-slot="item-consertos" ${renderInto(repairsHtml(it))}></div>` : ""}
        ${memoriaOn() && room.kind !== "consumiveis" ? html`<div class="inews itasks imemo" data-slot="item-anotacoes">
          <h3 class="inews-h">${ic("book")}Anotações no MemorIA</h3>
          <div data-slot="anotacoes-lista" aria-live="polite" ${renderInto(annotationsHtml(it))}></div>
          ${S.memoriaTela ? html`<button type="button" class="btn" data-act="folha-nova" data-id="${it.id}">${ic("plus")}Nova folha</button>` : ""}</div>` : ""}
        ${S.economia && room.kind === "consumiveis" ? html`<div class="inews itasks item-purchases" data-slot="item-compras">
          <h3 class="inews-h">${ic("receipt")}Compras no EconomIA</h3>
          <div data-slot="compras-lista" aria-live="polite" ${renderInto(purchasesHtml(it))}></div></div>`
        : room.kind === "consumiveis" && (S.motivos || {}).compras ? html`<div class="inews itasks item-purchases" data-slot="item-compras">
          <h3 class="inews-h">${ic("receipt")}Compras no EconomIA</h3><p class="help reason">${S.motivos.compras}</p></div>` : ""}
        ${parOn(it) ? html`<div class="inews ipar" data-slot="item-par" aria-live="polite" ${renderInto(researchSpecSheetHtml(IPAR, it))}></div>` : ""}
        ${marketOn(it) ? html`<div class="inews item-market" data-slot="item-merc" aria-live="polite" ${renderInto(researchSpecSheetHtml(IMARKET, it))}></div>` : ""}
        ${manualOn(it) ? html`<div class="inews iman" data-slot="item-manual" aria-live="polite" ${renderInto(itemManualHtml(it))}></div>` : ""}
        ${recOn(it) ? html`<div class="inews irec" data-slot="item-rec" aria-live="polite" ${renderInto(researchSpecSheetHtml(IREC, it))}></div>` : ""}
        ${newsOn() && it.cat === "eletronicos" ? html`<div class="inews" data-slot="item-news" aria-live="polite" ${renderInto(researchSpecSheetHtml(INEWS, it))}></div>` : ""}
      </div>
      <div class="dlg-f">
        <button type="button" class="btn" data-act="item-move" data-id="${it.id}">${ic("move")}Mover</button>
        <button type="button" class="btn" data-act="item-dup" data-id="${it.id}">${ic("copy")}Duplicar</button>
        <button type="button" class="btn primary" data-act="item-edit" data-id="${it.id}">${ic("edit")}Editar</button>
      </div></div>`;
}

export async function deleteItem(it) {
  const ok = await confirmBox({ title: "Apagar este item?", body: html`<b>${it.name}</b> sai do inventário. Dá para trazer de volta ${keptFor(houseNumber("apagados_dias"))}, em Configurações › Dados.`, ok: "Apagar", danger: true });
  if (!ok) return;
  try {
    const res = await API.del(`api/items/${encodeURIComponent(it.id)}`);
    setRev(res.rev);
    removeItem(it.id);
    derive();
    if (sheet && sheet.itemId === it.id) requestClose(sheet, { force: true });
    refreshAll();
    toast("Item apagado", {
      action: "Desfazer",
      onAction: async () => {
        try {
          const r = await API.post("api/items", { ...res.item, _restore: true });
          setRev(r.rev); upsertItem(r.item); derive(); refreshAll();
          toast("Item restaurado");
        } catch (e) { fail(e); }
      },
    });
  } catch (e) { fail(e); }
}
