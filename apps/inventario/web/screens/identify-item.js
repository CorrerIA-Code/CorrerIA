/* Identificar um item por foto. */
import { API } from "../api/server.js";
import { campoEscolha, ligarEscolhas, pintaEscolhas } from "../components/choices.js";
import { openDialog, requestClose } from "../components/dialog.js";
import { campoOpcoes, dobrarCampos, iconesCampos } from "../components/fields.js";
import { dlgT, oti } from "../components/item-row.js";
import { fail, toast } from "../components/toast.js";
import { finalizeThen } from "../components/viewer.js";
import { CCATS, durNum, durText } from "../core/constants.js";
import { refreshAll } from "../core/render.js";
import { sheet } from "../core/router.js";
import { D, aiOn, consComodoOn, derive, garOn, setRev, upsertItem, visionOn } from "../core/state.js";
import { $, esc, ic, money } from "../helpers/format.js";
import { recusar } from "../shared/refuse-field.js";
import { showItemSheet } from "./item-sheet.js";
import { catsCasa } from "./search.js";

// Analisa a(s) foto(s) do item com a IA, mostra a explicação completa e os campos atualizados para conferir/editar antes de salvar (com Desfazer)
export function openIdentificar(it0) {
  if (!(aiOn() || visionOn()) || !(it0.photos || []).length) return;
  const room = D.roomById.get(it0.room) || { id: it0.room, kind: "" };
  const cons = room.kind === "consumiveis", bem = room.kind === "bens";
  let gen = 0, busy = false, last = null;
  const entry = openDialog({
    cls: "modal", label: "Identificar com IA",
    html: `<div class="dlg"><div class="dlg-h"><h2>${dlgT("scan", "Identificar com IA")}</h2><button type="button" class="btn ghost icon" data-x tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
        <div class="dlg-b">
          <div class="field"><label for="id-dica">${oti("spark")}Dica para a IA</label><div class="id-refino">
            <input type="text" id="id-dica" class="input" data-id-hint maxlength="400" autocomplete="off" placeholder="Ex.: qual modelo é esse?">
            <button type="button" class="btn" data-id-again>${ic("refresh")}Identificar</button>
          </div></div>
          <div data-slot="id-body" aria-live="polite"></div>
          <div class="formerr" data-id-err hidden></div>
        </div>
        <div class="dlg-f"><button type="button" class="btn primary" data-id-save disabled>${ic("check")}Salvar</button></div></div>`,
    onClose: () => { gen++; },
  });
  const dlg = entry.dlg, slot = $('[data-slot="id-body"]', dlg), err = $("[data-id-err]", dlg);
  ligarEscolhas(slot);
  const hintIn = $("[data-id-hint]", dlg), againBtn = $("[data-id-again]", dlg), saveBtn = $("[data-id-save]", dlg);
  const catOpts = (sel) => {
    const list = cons ? CCATS : bem ? [["imoveis", "Imóvel"], ["veiculos", "Veículo"], ["outros", "Outro"]] : catsCasa(sel);
    return list.map(([k, v]) => `<option value="${esc(k)}"${k === sel ? " selected" : ""}>${esc(v)}</option>`).join("");
  };
  const renderRes = (r, example) => {
    const it = D.itemById.get(it0.id) || it0;
    const showVal = !cons && +r.value > 0;
    const useValDefault = showVal && !(+it.value > 0);
    const showDur = cons && durNum(r.dur) > 0;
    const useDurDefault = showDur && !durNum(it.dur);
    const paras = String(r.resumo || "").split(/\n{2,}/).filter(Boolean).map((p) => `<p>${esc(p).replace(/\n/g, "<br>")}</p>`).join("");
    slot.innerHTML = `
        ${example ? `<p class="help">Exemplo simulado da prévia: no Home Assistant, a IA analisa as fotos reais do item.</p>` : ""}
        ${paras ? `<div class="id-resumo">${paras}</div>` : ""}
        <form class="form id-form" data-id-form novalidate>
          <div class="field"><label for="id-name">${oti("edit")}Nome atualizado</label><textarea id="id-name" class="input grow" rows="1" name="name" maxlength="200">${esc(r.name || it.name)}</textarea></div>
          ${cons ? "" : `<div class="row2">
            <div class="field"><label for="id-brand">${oti("tag")}Marca</label><input id="id-brand" class="input" name="brand" maxlength="60" autocomplete="off" value="${esc(r.brand || it.brand || "")}" placeholder="Ex.: Electrolux"></div>
            <div class="field"><label for="id-model">${oti("tag")}Modelo</label><input id="id-model" class="input" name="model" maxlength="60" autocomplete="off" value="${esc(r.model || it.model || "")}" placeholder="Ex.: SF100"></div>
          </div>`}
          <div class="field"><label for="id-details">${oti("report")}${cons ? "O que é e para que serve" : "Detalhes atualizados"}</label><textarea id="id-details" class="textarea" rows="5" name="details" maxlength="4000">${esc(r.details || it.details || "")}</textarea></div>
          ${bem ? campoEscolha("id-cat", "cat", `${oti("grid")}Tipo`, catOpts(r.cat || it.cat), "seg tipo") : campoEscolha("id-cat", "cat", `${oti("grid")}Categoria`, catOpts(r.cat || it.cat))}
          ${campoOpcoes(showVal ? `<label class="id-opt"><span><b>Atualizar valor estimado</b><small>Sugerido: ${money(r.value)}${+it.value > 0 ? ` · atual: ${money(it.value)}` : ""}</small></span><span class="switch"><input type="checkbox" role="switch" switch name="useVal"${useValDefault ? " checked" : ""}><span class="track"></span></span></label>` : "",
        showDur ? `<label class="id-opt"><span><b>Atualizar duração estimada</b><small>Sugerida: ${esc(durText(r.dur))}${durNum(it.dur) ? ` · atual: ${esc(durText(it.dur))}` : ""}</small></span><span class="switch"><input type="checkbox" role="switch" switch name="useDur"${useDurDefault ? " checked" : ""}><span class="track"></span></span></label>` : "")}
        </form>`;
    pintaEscolhas($("[data-id-form]", slot));
    iconesCampos(slot); dobrarCampos(dlg); // Os campos chegam depois de a janela abrir: fecham pelo título, menos o nome
    saveBtn.disabled = false;
  };
  async function run() {
    if (busy) return;
    const my = ++gen;
    busy = true; err.hidden = true; saveBtn.disabled = true; againBtn.disabled = true;
    slot.innerHTML = `<div class="wbusy"><span class="spin lg"></span><p><b>Identificando pela foto…</b><span>Analisando a foto para identificar o item…</span></p></div>`;
    try {
      const res = await API.post("api/ai/item", { item: it0.id, hint: hintIn.value.trim() });
      if (my !== gen || !document.contains(dlg)) return;
      last = res.item;
      renderRes(res.item, !!res.example);
    } catch (e) {
      if (my !== gen || !document.contains(dlg)) return;
      slot.replaceChildren();
      err.hidden = false; err.textContent = e.message;
    } finally {
      if (my === gen && document.contains(dlg)) { busy = false; againBtn.disabled = false; againBtn.innerHTML = `${ic("refresh")}Identificar de novo`; }
    }
  }
  async function aplicar() {
    const form = $("[data-id-form]", dlg), it = D.itemById.get(it0.id);
    if (!form || !it || !last || busy) return;
    const name = form.name.value.trim();
    if (!name) { err.hidden = false; err.textContent = "Dê um nome ao item."; recusar(form.name); return; }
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
      if (consComodoOn()) body.usedIn = it.usedIn || [];
    } else {
      body.qty = it.qty || "1";
      body.value = form.useVal && form.useVal.checked ? +last.value : (+it.value || 0);
      body.brand = form.brand ? form.brand.value.trim() : (it.brand || "");
      body.model = form.model ? form.model.value.trim() : (it.model || "");
      if (garOn()) body.warranty = it.warranty || "";
      if (bem && it.fipe) body.fipe = it.fipe;
    }
    saveBtn.disabled = true; err.hidden = true;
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
                ...(cons ? { dur: durNum(prev.dur), ...(consComodoOn() ? { usedIn: prev.usedIn || [] } : {}) }
                  : { qty: prev.qty || "1", value: +prev.value || 0, brand: prev.brand || "", model: prev.model || "", ...(garOn() ? { warranty: prev.warranty || "" } : {}), ...(bem && prev.fipe ? { fipe: prev.fipe } : {}) }),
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
    if (e.target.closest("[data-id-save]")) { aplicar(); return; }
  });
  run();
}
