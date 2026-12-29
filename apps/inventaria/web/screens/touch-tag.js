/* A etiqueta de encostar (NFC) de um cômodo ou de uma zona: ler, gravar e tirar. Encostada depois, ela abre o mesmo lugar do QR Code. */
import { API } from "../api/server.js";
import { openDialog, requestClose } from "../components/dialog.js";
import { dlgT, oti } from "../components/item-row.js";
import { fail, toast } from "../components/toast.js";
import { D, S, derive, setRev, upsertRoom, zonesOf, zonesOn } from "../core/state.js";
import { $, ic } from "../helpers/format.js";
import { desenhar, html } from "../shared/lit.js";

/** O botão do alto do cômodo e da zona. */
export const touchTagButton = (roomId, zone = "") => html`<button type="button" class="btn" data-act="touch-tag" data-room="${roomId}" data-zona="${zone}">${ic("nfc")}Etiqueta de encostar</button>`;

const touchTagOf = (roomId, zone) => ((D.roomById.get(roomId)?.etiquetas || []).find((t) => t.zona === zone) || {}).codigo || "";
const touchTagCodes = () => S.rooms.flatMap((r) => (r.etiquetas || []).map((t) => t.codigo));

async function saveTouchTag(roomId, zone, code) {
  const res = await API.put(`api/rooms/${encodeURIComponent(roomId)}/etiqueta`, { codigo: code, zona: zone });
  // o código que era de outro cômodo saiu dele também
  if (code) for (const r of S.rooms) if (r.id !== roomId && r.etiquetas) r.etiquetas = r.etiquetas.filter((t) => t.codigo !== code);
  setRev(res.rev);
  upsertRoom(res.room);
  derive();
  return res.de;
}

export function openTouchTag(roomId, zone = "") {
  if (!D.roomById.has(roomId)) return;
  const zones = zonesOn() || zone ? zonesOf(roomId) : [], reader = window.tagReader;
  let place = zone, reading = null, saving = false;
  const entry = openDialog({
    cls: "modal narrow", label: "Etiqueta de encostar",
    html: html`<div class="dlg"><div class="dlg-h"><h2>${dlgT("nfc", "Etiqueta de encostar")}</h2><button class="btn ghost icon" data-x tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
        <div class="dlg-b"><div class="form">
          ${zones.length ? html`<div class="field"><span class="lbl" id="tag-place-l">${oti("tag")}Etiqueta de</span><div class="pick-grid" role="group" aria-labelledby="tag-place-l" data-tag-places></div></div>` : ""}
          <p data-tag-hint role="status"></p>
        </div></div>
        <div class="dlg-f" data-tag-f></div></div>`,
    onClose: () => reading && reading.cancel(),
  });
  const dlg = entry.dlg, places = $("[data-tag-places]", dlg);
  const button = (act, icon, name, cls = "") => html`<button type="button" class="btn${cls}" data-tag-act="${act}" ?disabled=${saving}>${ic(icon)}${name}</button>`;

  function hint() {
    if (reading) return reading.step.hint;
    if (touchTagOf(roomId, place)) return "Encostar o celular na etiqueta abre a lista deste lugar.";
    return reader.available() ? "Encoste o celular numa etiqueta NFC para ela abrir a lista deste lugar." : `Encostar o celular numa etiqueta NFC abre a lista deste lugar, como o QR Code. ${reader.needsApp()}`;
  }
  function buttons() {
    if (reading) return [button("cancel", "close", "Cancelar"), reading.step.button ? button("press", "nfc", reading.step.button, " primary") : ""];
    if (touchTagOf(roomId, place)) return button("remove", "close", "Tirar");
    return reader.available() ? button("read", "nfc", "Ler agora", " primary") : html`<button type="button" class="btn primary" data-x>${ic("check")}Entendi</button>`;
  }
  function paint() {
    if (!dlg.isConnected) return;
    if (places) {
      desenhar([["", "O cômodo todo", "rooms"], ...zones.map((z) => [z, z, "pin"])]
        .map(([v, name, icon]) => html`<button type="button" class="pk${v === place ? " on" : ""}" data-tag-place="${v}" aria-pressed="${v === place}">${ic(icon, "sm")}<span>${name}</span></button>`), places);
    }
    $("[data-tag-hint]", dlg).textContent = hint();
    desenhar(buttons(), $("[data-tag-f]", dlg));
  }
  async function save(code, said) {
    const target = place;
    saving = true;
    paint();
    try {
      const before = await saveTouchTag(roomId, target, code);
      said(before, target);
    } catch (e) {
      fail(e);
    }
    saving = false;
    paint();
  }
  async function read() {
    reading = reader.start({ known: touchTagCodes(), change: paint });
    const mine = reading;
    paint();
    let code = null;
    try {
      code = await mine.done;
      if (code === "") toast("Nenhuma etiqueta encostada em 1 minuto");
    } catch (e) {
      fail(e);
    }
    if (reading === mine) reading = null;
    if (code) await save(code, (before) => toast(before ? `Etiqueta ligada; antes era de ${before}` : "Etiqueta ligada"));
    else paint();
  }
  const remove = () => {
    const code = touchTagOf(roomId, place);
    return save("", (_, target) => toast("Etiqueta tirada", { action: "Desfazer", onAction: () => saveTouchTag(roomId, target, code).then(paint, fail) }));
  };
  const acts = { read, remove, cancel: () => reading.cancel(), press: () => reading.press() };

  dlg.addEventListener("click", (e) => {
    if (e.target.closest("[data-x]")) { requestClose(entry, { force: true }); return; }
    const act = e.target.closest("[data-tag-act]"), chosen = e.target.closest("[data-tag-place]");
    if (act) acts[act.dataset.tagAct]();
    if (!chosen) return;
    if (reading) reading.cancel();
    place = chosen.dataset.tagPlace;
    paint();
    $(`[data-tag-place="${CSS.escape(place)}"]`, dlg)?.focus({ preventScroll: true });
  });
  paint();
}
