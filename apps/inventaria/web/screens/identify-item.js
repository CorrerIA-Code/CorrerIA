/* Identificar um item por foto. */
import { API } from "../api/server.js";
import { choiceField, bindChoices, renderChoices } from "../components/choices.js";
import { openDialog, requestClose } from "../components/dialog.js";
import { optionsField, foldFields, fieldIcons } from "../components/fields.js";
import { dlgT, oti } from "../components/item-row.js";
import { fail, toast } from "../components/toast.js";
import { finalizeThen } from "../components/viewer.js";
import { CCATS, durNum, durText } from "../core/constants.js";
import { refreshAll } from "../core/render.js";
import { sheet } from "../core/router.js";
import { D, aiOn, consRoomOn, derive, warOn, setRev, upsertItem, visionOn } from "../core/state.js";
import { $, ic, money } from "../helpers/format.js";
import { draw, asText, html, live, nothing, chunks, travar, excerpts, valorVivo } from "../shared/lit.js";
import { refuse } from "../shared/refuse-field.js";
import { showItemSheet } from "./item-sheet.js";
import { homeCats } from "./search.js";
import { NAME, TEXT } from "../shared/text-sizes.js";

// Analisa a(s) foto(s) do item com a IA, mostra a explicação completa e os campos atualizados para conferir/editar antes de salvar (com Desfazer)
export function openIdentify(it0) {
  if (!(aiOn() || visionOn()) || !(it0.photos || []).length) return;
  const room = D.roomById.get(it0.room) || { id: it0.room, kind: "" };
  const cons = room.kind === "consumiveis", well = room.kind === "bens";
  let gen = 0, busy = false, last = null;
  const entry = openDialog({
    cls: "modal", label: "Identificar com IA",
    html: html`<div class="dlg"><div class="dlg-h"><h2>${dlgT("scan", "Identificar com IA")}</h2><button type="button" class="btn ghost icon" data-x tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
        <div class="dlg-b">
          <div class="field"><label for="id-tip">${oti("spark")}Dica para a IA</label><div class="id-refine">
            <input type="text" id="id-tip" class="input" data-id-hint maxlength="${TEXT}" autocomplete="off" placeholder="Ex.: qual modelo é esse?">
            <button type="button" class="btn" data-id-again>${ic("spark")}Identificar</button>
          </div></div>
          <div data-slot="id-body" aria-live="polite"></div>
          <div class="formerr" data-id-err hidden></div>
        </div>
        <div class="dlg-f"><button type="button" class="btn primary" data-id-save disabled>${ic("check")}Salvar</button></div></div>`,
    onClose: () => { gen++; },
  });
  const dlg = entry.dlg, slot = $('[data-slot="id-body"]', dlg), err = $("[data-id-err]", dlg);
  bindChoices(slot);
  const hintIn = $("[data-id-hint]", dlg), againBtn = $("[data-id-again]", dlg), saveBtn = $("[data-id-save]", dlg);
  const catOpts = (sel) => {
    const list = cons ? CCATS : well ? [["imoveis", "Imóvel"], ["veiculos", "Veículo"], ["outros", "Outro"]] : homeCats(sel);
    return chunks(list.map(([k, v]) => html`<option value="${k}" .selected=${live(k === sel)}>${v}</option>`));
  };
  const renderRes = (r, example) => {
    const it = D.itemById.get(it0.id) || it0;
    const showVal = !cons && +r.value > 0;
    const useValDefault = showVal && !(+it.value > 0);
    const showDur = cons && durNum(r.dur) > 0;
    const useDurDefault = showDur && !durNum(it.dur);
    const stopsAt = chunks(String(r.resumo || "").split(/\n{2,}/).filter(Boolean).map((p) => html`<p>${excerpts(p, /\n/g, () => html`<br>`)}</p>`));
    draw(html`
        ${example ? html`<p class="help">Exemplo simulado da prévia: no Home Assistant, a IA analisa as fotos reais do item.</p>` : ""}
        ${stopsAt ? html`<div class="id-summary">${stopsAt}</div>` : ""}
        <form class="form id-form" data-id-form novalidate>
          <div class="field"><label for="id-name">${oti("edit")}Nome atualizado</label><textarea id="id-name" class="input grow" rows="1" name="name" maxlength="${NAME}" .value=${valorVivo(r.name || it.name)}></textarea></div>
          ${cons ? "" : html`<div class="row2">
            <div class="field"><label for="id-brand">${oti("tag")}Marca</label><input id="id-brand" class="input" name="brand" maxlength="${NAME}" autocomplete="off" .value=${valorVivo(r.brand || it.brand || "")} placeholder="Ex.: Marca X"></div>
            <div class="field"><label for="id-model">${oti("tag")}Modelo</label><input id="id-model" class="input" name="model" maxlength="${NAME}" autocomplete="off" .value=${valorVivo(r.model || it.model || "")} placeholder="Ex.: AB123"></div>
          </div>`}
          <div class="field"><label for="id-details">${oti("report")}${cons ? "O que é e para que serve" : "Detalhes atualizados"}</label><textarea id="id-details" class="textarea" rows="5" name="details" maxlength="${TEXT}" .value=${valorVivo(r.details || it.details || "")}></textarea></div>
          ${well ? choiceField("id-cat", "cat", html`${oti("layers")}Tipo`, catOpts(r.cat || it.cat), "seg kind") : choiceField("id-cat", "cat", html`${oti("grid")}Categoria`, catOpts(r.cat || it.cat))}
          ${optionsField(showVal ? html`<label class="id-opt"><span><b>Atualizar valor estimado</b><small>Sugerido: ${money(r.value)}${+it.value > 0 ? ` · atual: ${money(it.value)}` : ""}</small></span><span class="switch"><input type="checkbox" role="switch" switch name="useVal" .checked=${live(!!useValDefault)}><span class="track"></span></span></label>` : "",
        showDur ? html`<label class="id-opt"><span><b>Atualizar duração estimada</b><small>Sugerida: ${durText(r.dur)}${durNum(it.dur) ? ` · atual: ${asText(durText(it.dur))}` : ""}</small></span><span class="switch"><input type="checkbox" role="switch" switch name="useDur" .checked=${live(!!useDurDefault)}><span class="track"></span></span></label>` : "")}
        </form>`, slot);
    renderChoices($("[data-id-form]", slot));
    fieldIcons(slot); foldFields(dlg); // Os campos chegam depois de a janela abrir: fecham pelo título, menos o nome
    saveBtn.disabled = false;
  };
  async function run() {
    if (busy) return;
    const my = ++gen;
    busy = true; err.hidden = true; travar(saveBtn); travar(againBtn);
    draw(html`<div class="wbusy"><span class="spin lg"></span><p><b>Identificando pela foto…</b><span>Analisando a foto para identificar o item…</span></p></div>`, slot);
    try {
      const res = await API.post("api/ai/item", { item: it0.id, hint: hintIn.value.trim() });
      if (my !== gen || !document.contains(dlg)) return;
      last = res.item;
      renderRes(res.item, !!res.example);
    } catch (e) {
      if (my !== gen || !document.contains(dlg)) return;
      draw(nothing, slot);
      err.hidden = false; err.textContent = e.message;
    } finally {
      if (my === gen && document.contains(dlg)) { busy = false; againBtn.disabled = false; draw(html`${ic("refresh")}Identificar de novo`, againBtn); }
    }
  }
  async function apply() {
    const form = $("[data-id-form]", dlg), it = D.itemById.get(it0.id);
    if (!form || !it || !last || busy) return;
    const name = form.name.value.trim();
    if (!name) { err.hidden = false; err.textContent = "Dê um nome ao item."; refuse(form.name); return; }
    const prev = { ...it };
    const body = {
      name,
      details: form.details.value.trim(),
      room: it.room,
      zone: it.zone || "",
      cat: form.cat ? form.cat.value : it.cat,
      photos: it.photos || [],
      photoSrc: it.photoSrc || {},
      flag: it.flag || "",
      source: it.source || "manual",
      _base: it.updatedAt,
    };
    if (cons) {
      body.dur = form.useDur && form.useDur.checked ? durNum(last.dur) : durNum(it.dur);
      if (consRoomOn()) body.usedIn = it.usedIn || [];
    } else {
      body.qty = it.qty || "1";
      body.value = form.useVal && form.useVal.checked ? +last.value : (+it.value || 0);
      body.brand = form.brand ? form.brand.value.trim() : (it.brand || "");
      body.model = form.model ? form.model.value.trim() : (it.model || "");
      if (warOn()) body.warranty = it.warranty || "";
      if (well && it.fipe) body.fipe = it.fipe;
    }
    travar(saveBtn); err.hidden = true;
    try {
      const res = await API.put(`api/items/${encodeURIComponent(it.id)}`, body);
      setRev(res.rev); upsertItem(res.item); derive();
      finalizeThen(entry, () => {
        if (sheet && sheet.itemId === it.id) showItemSheet(res.item);
        refreshAll();
        toast("Item atualizado pela IA", {
          action: "Desfazer",
          onAction: async () => {
            try {
              const back = await API.put(`api/items/${encodeURIComponent(it.id)}`, {
                name: prev.name, details: prev.details || "", room: prev.room, zone: prev.zone || "", cat: prev.cat,
                photos: prev.photos || [], photoSrc: prev.photoSrc || {}, flag: prev.flag || "", source: prev.source || "manual",
                ...(cons ? { dur: durNum(prev.dur), ...(consRoomOn() ? { usedIn: prev.usedIn || [] } : {}) }
                  : { qty: prev.qty || "1", value: +prev.value || 0, brand: prev.brand || "", model: prev.model || "", ...(warOn() ? { warranty: prev.warranty || "" } : {}), ...(well && prev.fipe ? { fipe: prev.fipe } : {}) }),
              });
              setRev(back.rev); upsertItem(back.item); derive();
              if (sheet && sheet.itemId === it.id) showItemSheet(back.item);
              refreshAll();
            } catch (er) { fail(er); }
          },
        });
      });
    } catch (e) { err.hidden = false; err.textContent = e.message; saveBtn.disabled = false; }
  }
  hintIn.addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.isComposing) { e.preventDefault(); run(); } });
  dlg.addEventListener("click", (e) => {
    if (e.target.closest("[data-x]")) { requestClose(entry, { force: true }); return; }
    if (e.target.closest("[data-id-again]")) { run(); return; }
    if (e.target.closest("[data-id-save]")) { apply(); return; }
  });
  run();
}
