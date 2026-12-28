/* A ficha do item. */
import { API } from "../api/server.js";
import { anexosHtml, loadNotebook } from "../components/attachments.js";
import { confirmBox, openDialog, requestClose } from "../components/dialog.js";
import { cartaoDe, diasAte, garAte, garBr, garDias, garTxt, prazoDe, prazoTxt } from "../components/fields.js";
import { cartaoHtml, durTom, emprestadoHtml, tomDaData, valFalta } from "../components/item-row.js";
import { lePesq, paraPesq, pesqFichaHtml } from "../components/research.js";
import { fail, rolaDaJanela, toast } from "../components/toast.js";
import { fichaEm, setFichaEm, siteOf } from "../components/web-photos.js";
import { CAT, CCAT, durAte, durFim, durNum, durText, faltam, valData } from "../core/constants.js";
import { refreshAll } from "../core/render.js";
import { base, hashOf, inAppNavs, setSheet, sheet } from "../core/router.js";
import { D, S, aiOn, anxOn, apOn, bensGroup, consComodoOn, dataCurta, deprecOn, derive, isBens, isCons, luzDe, luzTxt, memoriaOn, newsOn, nomesDeAntes, pecasOn, pilTxt, removeItem, serpFotosOn, setRev, tagOf, taxaDe, taxaTxt, upsertItem, usadoEm, visionOn, vl, zonesOn } from "../core/state.js";
import { $, SOURCES, esc, ic, int, money, qtyClean, qtyLabel, qtyNum, src } from "../helpers/format.js";
import { itemManualHtml, loadItemManual } from "./item-manual.js";
import { anotacoesHtml, loadAnotacoes } from "./item-notes.js";
import { IUSA, recOn, usaHtml } from "./item-parts.js";
import { carroHtml, consertosHtml, ehCarro, loadCarro } from "./item-repairs.js";
import { IMAN, IMERC, INEWS, IPAR, IREC, linkFora, loadItemFipe, manualOn, mercOn, parOn } from "./item-research.js";
import { comprasHtml, loadCompras } from "./item-shopping.js";
import { consertoOn, loadTarefas, tarefasHtml } from "./item-tasks.js";
import { arqHtml, gostoHtml } from "./loved-and-hated.js";
import { newsOv } from "./research.js";
import { vendaHtml } from "./sales.js";

export function showItemSheet(it) {
  const html = itemSheetHtml(it);
  if (sheet) {
    // O mesmo item desenhado de novo (o Amei, o Arquivar) fica onde estava, e não volta para o alto
    const corpo = sheet.itemId === it.id && rolaDaJanela(sheet.dlg), y = corpo ? corpo.scrollTop : 0;
    const box = sheet.dlg.querySelector("#toasts");
    sheet.dlg.innerHTML = html;
    if (box) sheet.dlg.append(box);
    if (y) { const c = rolaDaJanela(sheet.dlg); if (c) c.scrollTop = y; }
    sheet.dlg.setAttribute("aria-label", it.name); sheet.itemId = it.id; sheet.closing = false;
  } else {
    setSheet(openDialog({ cls: "sheet", html, routed: true, label: it.name }));
    sheet.itemId = it.id;
    sheet.onRouteClose = leaveItem;
    sheet.onClose = () => { setSheet(null); for (const P of [INEWS, IREC, IPAR, IMERC]) { paraPesq(P); P.id = null; } IMAN.gen++; IMAN.id = null; IUSA.gen++; IUSA.id = null; };
  }
  if (manualOn(it)) loadItemManual(it);
  if (recOn(it)) lePesq(IREC, it);
  if (mercOn(it)) lePesq(IMERC, it);
  if (it.fipe && isBens(it.room)) loadItemFipe(it);
  if (parOn(it)) lePesq(IPAR, it);
  if (newsOn() && it.cat === "eletronicos") { const r = newsOv && newsOv.itens && newsOv.itens[it.id]; lePesq(INEWS, it, r ? { r } : null); } // as novidades são só dos eletrônicos
  if (S.resolvia) loadTarefas(it);
  if (ehCarro(it)) loadCarro(it);
  if (memoriaOn() && !isCons(it.room)) loadAnotacoes(it); // Também nos bens
  if (S.economia && isCons(it.room)) loadCompras(it);
  if (anxOn() && (S.notebook || {}).conectado && (it.anexos || []).some((a) => a.nb)) loadNotebook(it.id);
  const parte = fichaEm && $(`[data-slot="${fichaEm}"]`, sheet.dlg);
  setFichaEm("");
  if (parte) {
    parte.scrollIntoView({ block: "center" });
    ($('[aria-pressed="true"]', parte) || $("button", parte)).focus({ preventScroll: true });
  }
}
function leaveItem() {
  if (inAppNavs > 0) history.back();
  else location.replace(hashOf(base));
}
export function galleryHtml(it, i = 0) {
  const ph = it.photos || [];
  const web = (it.photoSrc || {})[ph[i]];
  return `<div class="gal"><button type="button" class="gal-main" data-act="viewer-item" data-id="${esc(it.id)}" data-i="${i}" aria-label="Ampliar foto">
        <img src="${esc(src(ph[i], "photos"))}" alt="Foto de ${esc(it.name)}" decoding="async" fetchpriority="high"></button></div>
      ${web ? `<p class="gal-src">${ic("info", "sm")}<span>Foto ilustrativa de <a href="${esc(web)}" target="_blank" rel="noopener noreferrer">${esc(siteOf(web))}</a></span></p>` : ""}
      ${ph.length > 1 ? `<div class="gal-thumbs">${ph.map((p, k) => `<button type="button" data-act="gal" data-id="${esc(it.id)}" data-i="${k}" aria-current="${k === i}" aria-label="Foto ${k + 1}"><img src="${esc(src(p))}" alt="" width="64" height="64" loading="lazy" decoding="async"></button>`).join("")}</div>` : ""}`;
}
function itemSheetHtml(it) {
  const room = D.roomById.get(it.room) || { id: it.room, code: "?", name: it.room };
  const n = qtyNum(it.qty);
    return `<div class="dlg">
      <div class="dlg-h"><span class="mt">${esc(tagOf(it))}</span><h2 class="sr">${esc(it.name)}</h2><span style="flex:1"></span>
        ${/* Sem o Conversar no alto da janela do item */ ""}
        <button type="button" class="btn ghost icon" data-act="sheet-close" tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
      <div class="dlg-b">
        <div data-slot="gallery">${(it.photos || []).length ? galleryHtml(it, 0)
        : `<div class="gal"><div class="gal-none">${ic("image", "lg")}<span>Sem foto</span><div class="gal-acts">
              <button type="button" class="btn sm" data-act="item-edit" data-id="${esc(it.id)}">${ic("plus", "sm")}Adicionar foto</button>
              ${aiOn() || serpFotosOn() ? `<button type="button" class="btn sm" data-act="web-photo" data-id="${esc(it.id)}">${ic("search", "sm")}Buscar na internet</button>` : ""}</div></div></div>`}</div>
        ${(it.photos || []).length && (aiOn() || visionOn()) ? `<div class="gal-id"><button type="button" class="btn" data-act="item-identificar" data-id="${esc(it.id)}">${ic("scan")}${aiOn() ? "Identificar com IA" : "Identificar pela foto"}</button></div>` : ""}
        <div class="ihead"><h1>${esc(it.name)}</h1>
          <div class="ival">${room.kind === "consumiveis" // Um consumível: quanto dura (estimado); sem quantidade e sem valor
          ? (durNum(it.dur) ? `<span class="big">${esc(durText(it.dur))}</span><span class="unit">duração estimada</span>` : "")
          : `<span class="big">${money(vl(it))}</span>${n && n > 1 ? `<span class="unit">${int(n)} unidades, ${money(vl(it) / n)} cada</span>` : qtyClean(it.qty) !== "1" ? `<span class="unit">${esc(qtyLabel(it.qty))}</span>` : ""}`}
            ${deprecOn() && room.kind !== "consumiveis" && +it.value && Math.abs(vl(it) - it.value) >= 0.005 ? `<span class="unit" data-slot="valor-gravado">${esc(`${money(+it.value)} em ${dataCurta(it.valueAt || it.createdAt)}, ${taxaTxt(taxaDe(it))} ao ano`)}</span>` : ""}</div></div>
        ${it.details ? `<p class="idet">${esc(it.details)}</p>` : ""}
        ${it.flag ? `<p class="inote">${ic("info")}<span>${esc(it.flag)}</span></p>` : ""}
        <dl class="props">
          <dt>${room.kind ? "Onde" : "Cômodo"}</dt><dd><a tabindex="-1" href="${room.kind === "bens" ? "#/bens" : room.kind === "consumiveis" ? "#/consumiveis" : `#/c/${encodeURIComponent(room.id)}`}"><span class="mt soft">${esc(room.code)}</span><span class="rnm">${esc(room.name)}</span></a></dd>
          ${zonesOn() && it.zone && room.kind !== "consumiveis" ? `<dt>Zona</dt><dd>${esc(it.zone)}</dd>` : ""}
          ${room.kind === "consumiveis"
          ? `<dt>Categoria</dt><dd><a tabindex="-1" href="#/buscar?tipo=consumiveis&amp;cat=${esc(CCAT[it.cat] ? it.cat : "c-outros")}"><span class="rnm">${esc(CCAT[it.cat] || "Outros")}</span></a></dd>
          ${consComodoOn() ? `<dt>Usado em</dt><dd data-slot="usado-em">${usadoEm(it).length ? usadoEm(it).map((r) => `<a tabindex="-1" href="#/c/${encodeURIComponent(r.id)}"><span class="rnm">${esc(r.name)}</span></a>`).join(", ") : "Nenhum cômodo"}</dd>` : ""}
          ${durAte(it) ? `<dt>Dura até</dt><dd data-slot="dura-ate"${durTom(it) ? ` class="${durTom(it)}"` : ""}>${esc(durAte(it))}${durFim(it) ? " · acabou" : ""}</dd>` : `<dt>Duração estimada</dt><dd>Sem duração</dd>`}
          ${valData(it) ? `<dt>Validade</dt><dd data-slot="validade"${tomDaData(valData(it)) ? ` class="${tomDaData(valData(it))}"` : ""}>${esc([garBr(it.validade), faltam(valData(it)) < 0 ? "venceu" : valFalta(it)].filter(Boolean).join(" · "))}</dd>` : ""}
          ${it.lote ? `<dt>Lote</dt><dd data-slot="lote">${esc(it.lote)}</dd>` : ""}`
          : room.kind === "bens" // Um bem não tem categoria, tem o tipo (como no editor)
            ? `<dt>Tipo</dt><dd><a tabindex="-1" href="#/buscar?tipo=${bensGroup(it) || "outros"}&amp;ord=val"><span class="rnm">${{ imoveis: "Imóvel", veiculos: "Veículo" }[bensGroup(it)] || "Outro bem"}</span></a></dd>
          <dt>Quantidade</dt><dd>${esc(qtyLabel(it.qty))}</dd>`
            : `<dt>Categoria</dt><dd><a tabindex="-1" href="#/buscar?cat=${esc(CAT[it.cat] ? it.cat : "outros")}&amp;ord=val"><span class="rnm">${esc(CAT[it.cat] || "Outros")}</span></a></dd>
          <dt>Quantidade</dt><dd>${esc(qtyLabel(it.qty))}</dd>`}
          ${room.kind !== "consumiveis" && garTxt(it) ? `<dt>Garantia até</dt><dd data-slot="garantia"${garDias(it) < 0 ? ' class="fim"' : ""}>${esc(garTxt(it))}${garAte(it) !== String(it.warranty) ? " · com a do cartão" : ""}</dd>` : ""}
          ${room.kind !== "consumiveis" && prazoDe(it) ? `<dt>${prazoDe(it).tipo === "devolver" ? "Devolver até" : "Reclamar de defeito até"}</dt><dd data-slot="prazo">${esc(prazoTxt(prazoDe(it)))}</dd>` : ""}
${apOn() && it.pilha && !isCons(it.room) ? `<dt>Pilha</dt><dd data-slot="pilha">${esc(pilTxt(it.pilha))}</dd>` : ""}
${luzDe(it) ? `<dt>Luz</dt><dd data-slot="luz">${esc(luzTxt(luzDe(it)))}</dd>` : ""}
${manualOn(it) && (it.brand || it.model) ? `<dt>Marca e modelo</dt><dd data-slot="marca-modelo">${esc([it.brand, it.model].filter(Boolean).join(" · "))}</dd>` : ""}
${manualOn(it) && it.manual ? `<dt>Manual</dt><dd data-slot="manual">${linkFora(it.manual.url, it.manual.titulo, "file")}</dd>` : ""}
${room.kind === "bens" && it.fipe ? `<dt>Tabela FIPE</dt><dd data-slot="fipe">${esc(it.fipe)} · ${esc(String(it.fipeYear || ""))}</dd>` : ""}
          ${nomesDeAntes(it).length ? `<dt>Juntado com</dt><dd data-slot="juntado">${esc(nomesDeAntes(it).join(" · "))}</dd>` : ""}
          <dt>Origem</dt><dd>${esc(SOURCES[it.source] || "Cadastro manual")}</dd>
        </dl>
        ${ehCarro(it) ? `<div class="inews icarro" data-slot="item-carro" aria-live="polite">${carroHtml(it)}</div>` : ""}
        ${it.lentTo && room.kind !== "consumiveis" ? `<div class="inews iemp" data-slot="item-emp">${emprestadoHtml(it)}</div>` : ""}
        ${cartaoDe(it) && diasAte(it.card.ate) >= 0 ? `<div class="inews icar" data-slot="item-cartao">${cartaoHtml(it)}</div>` : ""}
        ${anxOn() && room.kind !== "consumiveis" ? `<div class="inews ianx" data-slot="item-anexos">${anexosHtml(it)}</div>` : ""}
        ${pecasOn() && !room.kind ? `<div class="inews iusa" data-slot="item-usa">${usaHtml(it)}</div>` : ""}
        ${room.kind === "consumiveis" ? `<div class="inews igosto" data-slot="item-gosto">${gostoHtml(it)}</div>` : ""}
        ${room.kind === "consumiveis" ? `<div class="inews iarq" data-slot="item-arq">${arqHtml(it)}</div>` : ""}
        ${room.kind !== "consumiveis" ? `<div class="inews ivenda" data-slot="item-venda">${vendaHtml(it)}</div>` : ""}
        ${S.resolvia && room.kind !== "consumiveis" ? `<div class="inews itasks" data-slot="item-tarefas">
          <h3 class="inews-h">${ic("checks")}Tarefas no ResolvIA</h3>
          <div data-slot="tarefas-lista" aria-live="polite">${tarefasHtml(it)}</div>
          <button type="button" class="btn" data-act="tarefa-nova" data-id="${esc(it.id)}">${ic("plus")}Nova tarefa</button></div>` : ""}
        ${consertoOn(it) ? `<div class="inews icons" data-slot="item-consertos">${consertosHtml(it)}</div>` : ""}
        ${memoriaOn() && room.kind !== "consumiveis" ? `<div class="inews itasks imemo" data-slot="item-anotacoes">
          <h3 class="inews-h">${ic("book")}Anotações no MemorIA</h3>
          <div data-slot="anotacoes-lista" aria-live="polite">${anotacoesHtml(it)}</div>
          ${S.memoriaTela ? `<button type="button" class="btn" data-act="folha-nova" data-id="${esc(it.id)}">${ic("plus")}Nova folha</button>` : ""}</div>` : ""}
        ${S.economia && room.kind === "consumiveis" ? `<div class="inews itasks icompras" data-slot="item-compras">
          <h3 class="inews-h">${ic("receipt")}Compras no EconomIA</h3>
          <div data-slot="compras-lista" aria-live="polite">${comprasHtml(it)}</div></div>`
        : room.kind === "consumiveis" && (S.motivos || {}).compras ? `<div class="inews itasks icompras" data-slot="item-compras">
          <h3 class="inews-h">${ic("receipt")}Compras no EconomIA</h3><p class="help motivo">${esc(S.motivos.compras)}</p></div>` : ""}
        ${parOn(it) ? `<div class="inews ipar" data-slot="item-par" aria-live="polite">${pesqFichaHtml(IPAR, it)}</div>` : ""}
        ${mercOn(it) ? `<div class="inews imerc" data-slot="item-merc" aria-live="polite">${pesqFichaHtml(IMERC, it)}</div>` : ""}
        ${manualOn(it) ? `<div class="inews iman" data-slot="item-manual" aria-live="polite">${itemManualHtml(it)}</div>` : ""}
        ${recOn(it) ? `<div class="inews irec" data-slot="item-rec" aria-live="polite">${pesqFichaHtml(IREC, it)}</div>` : ""}
        ${newsOn() && it.cat === "eletronicos" ? `<div class="inews" data-slot="item-news" aria-live="polite">${pesqFichaHtml(INEWS, it)}</div>` : ""}
      </div>
      <div class="dlg-f">
        <button type="button" class="btn" data-act="item-move" data-id="${esc(it.id)}">${ic("move")}Mover</button>
        <button type="button" class="btn" data-act="item-dup" data-id="${esc(it.id)}">${ic("copy")}Duplicar</button>
        <button type="button" class="btn primary" data-act="item-edit" data-id="${esc(it.id)}">${ic("edit")}Editar</button>
      </div></div>`;
}

export async function deleteItem(it) {
  const ok = await confirmBox({ title: "Apagar este item?", body: `<b>${esc(it.name)}</b> sai do inventário. Dá para trazer de volta por 30 dias, em Configurações › Dados.`, ok: "Apagar", danger: true });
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
