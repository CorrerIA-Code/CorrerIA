/* Quanto dura um consumível. */
import { API, loadData } from "../api/server.js";
import { calendarCal } from "../components/calendar.js";
import { storeBy, openDialog, requestClose } from "../components/dialog.js";
import { fieldValues } from "../components/fields.js";
import { shortUntil, dlgT, durIv, oti } from "../components/item-row.js";
import { withUndo, putItems, restoreItems } from "../components/save-items.js";
import { fail, toast } from "../components/toast.js";
import { finalizeThen } from "../components/viewer.js";
import { DURS, durUntil, durNum, durParts, durText } from "../core/constants.js";
import { refreshAll } from "../core/render.js";
import { D, derive, localDay, setRev, upsertItem } from "../core/state.js";
import { $, $$, ic, icTxt } from "../helpers/format.js";
import { draw, html, live, chunks, travar, valorVivo } from "../shared/lit.js";
import { refuse } from "../shared/refuse-field.js";

// tocar no período (ou no ⋯ no celular estreito) abre a janela de duração flexível com 3 modos: Duração total, Ainda dura… («Ainda dura
// quanto tempo?») e Acaba em… (calendário padrão do app, calculando a duração exata pela data final); só grava ao tocar em Salvar no rodapé
// (com Desfazer)
export function openDurationRow(id) {
  const it0 = D.itemById.get(id);
  if (!it0) return;
  const orig = durNum(it0.dur);
  const baseD = localDay(it0.durAt || it0.createdAt) || (() => { const d = new Date(); d.setHours(0, 0, 0, 0); return d; })();
  const today0 = new Date(); today0.setHours(0, 0, 0, 0);
  const elapsed = Math.max(0, Math.round((today0 - baseD) / 864e5));
  const isoOf = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  const endDateOf = (days) => { const d = new Date(baseD.getFullYear(), baseD.getMonth(), baseD.getDate() + days); return isoOf(d); };
  let draft = orig, mode = "total", remainingPart = Math.max(1, orig - elapsed), saving = false;
  const step = (go, txt, iconName) => html`<button type="button" class="ia-b so-ic" data-dur="${go}" aria-label="${txt}" title="${txt}">${ic(iconName)}</button>`;
  const [q0, u0] = durParts(orig);
  const entry = openDialog({
    cls: "modal narrow", label: it0.name,
    html: html`<div class="dlg"><div class="dlg-h"><h2>${dlgT("drop", it0.name)}</h2><button class="btn ghost icon" data-x tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
        <div class="dlg-b"><div class="form linha-dur">
          <div class="field" data-dur-campo><span class="lbl">${oti("sliders")}Como ajustar</span>
            <div class="seg dur-modo" role="group" aria-label="Como ajustar a duração">
              <button type="button" data-dur-modo="total" aria-pressed="true">${ic("clock", "sm")}<span>Total</span></button>
              <button type="button" data-dur-modo="falta" aria-pressed="false">${ic("hourglass", "sm")}<span>Ainda dura</span></button>
              <button type="button" data-dur-modo="data" aria-pressed="false">${ic("calendar", "sm")}<span>Data final</span></button>
            </div>
            <div class="dur-hero">
              <p class="help" data-dur-lbl>Duração estimada</p>
              <div class="iacts durs grande" data-slot="dur"></div>
              <p class="help dur-calc" data-slot="hoje-sub" hidden></p>
            </div>
          </div>
          <div class="field dobravel" data-dur-nums><span class="lbl">${oti("clock")}Ajuste rápido</span>
            <div class="chips grid dur-saltos" role="group" aria-label="Ajuste rápido">
              <button type="button" class="chip" data-dur="-30">${icTxt("minus", "30 dias")}</button>
              <button type="button" class="chip" data-dur="-7">${icTxt("minus", "7 dias")}</button>
              <button type="button" class="chip" data-dur="7">${icTxt("plus", "7 dias")}</button>
              <button type="button" class="chip" data-dur="30">${icTxt("plus", "30 dias")}</button>
            </div>
          </div>
          <div class="field dobravel" data-dur-nums><span class="lbl">${oti("calendar")}Duração pronta</span>
            <div class="chips grid durs dur-prontas" data-slot="prontas"></div>
          </div>
          <div class="field dobravel" data-dur-nums><span class="lbl">${oti("edit")}Outra duração</span>
            <form class="row2 dur-livre" data-dur-form>
              <div class="field"><label for="ld-qtd">Quanto</label><input id="ld-qtd" type="text" class="input" name="qtd" inputmode="numeric" maxlength="4" .value=${valorVivo(String(q0 || ""))} placeholder="Ex.: 45"></div>
              <div class="field"><label for="ld-un">Unidade</label><select id="ld-un" class="select" name="un">
                <option value="1" .selected=${live(u0 === 1)}>dias</option>
                <option value="7" .selected=${live(u0 === 7)}>semanas</option>
                <option value="30" .selected=${live(u0 === 30)}>meses</option>
                <option value="365" .selected=${live(u0 === 365)}>anos</option>
              </select></div>
            </form>
          </div>
          <div class="field" data-dur-cal-f hidden><span class="lbl">${oti("calendar")}Dia em que acaba</span>
            <div class="dur-cal" data-dur-cal></div>
          </div>
        </div></div>
        <div class="dlg-f"><button type="button" class="btn primary" data-dur-ok>${ic("check")}Salvar</button></div></div>`,
    guard: storeBy(() => currentTotal() !== orig && !saving, () => save()),
  });
  const form = $("[data-dur-form]", entry.dlg), okBtn = $("[data-dur-ok]", entry.dlg);
  const todaySub = $('[data-slot="hoje-sub"]', entry.dlg), durLbl = $("[data-dur-lbl]", entry.dlg);
  const numsBoxes = $$("[data-dur-nums]", entry.dlg), calField = $("[data-dur-cal-f]", entry.dlg), calBox = $("[data-dur-cal]", entry.dlg);
  const currentTotal = () => (mode === "falta" ? Math.min(3650, Math.max(1, elapsed + remainingPart)) : draft);
  const activeValue = () => (mode === "falta" ? remainingPart : draft);
  const setActive = (v) => {
    if (mode === "falta") { remainingPart = Math.min(Math.max(1, 3650 - elapsed), Math.max(1, v)); draft = currentTotal(); }
    else { draft = Math.min(3650, Math.max(1, v)); remainingPart = Math.max(1, draft - elapsed); }
  };
  const cal = calendarCal(calBox, {
    aoEscolher: (iso) => {
      const target = localDay(iso);
      if (!target) return;
      const days = Math.round((target - baseD) / 864e5);
      draft = Math.min(3650, Math.max(1, days));
      remainingPart = Math.max(1, draft - elapsed);
      cal.valor = endDateOf(draft);
      cal.abrir();
      paint(true);
    },
  });
  const paint = (syncInputs = true) => {
    const it = D.itemById.get(id) || it0;
    const box = $("[data-slot=dur]", entry.dlg);
    const pr = $("[data-slot=prontas]", entry.dlg);
    const tot = currentTotal(), active = activeValue();
    const preview = { ...it, dur: tot };
    $$("[data-dur-modo]", entry.dlg).forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.durModo === mode)));
    if (durLbl) durLbl.textContent = mode === "falta" ? "Ainda dura quanto tempo?" : mode === "data" ? "Escolha o dia em que acaba" : "Duração estimada";
    numsBoxes.forEach((el) => { el.hidden = mode === "data"; });
    if (calField) calField.hidden = mode !== "data";
    if (mode === "data") { cal.valor = endDateOf(tot); if (!cal.aberto) cal.abrir(); }
    else if (cal.aberto) cal.fechar();
    if (box) {
      const middle = mode === "falta"
        ? html`<span class="iv cons"><span class="val ate">até ${shortUntil(preview)}</span><span class="qty">ainda ${durText(remainingPart)}</span></span>`
        : durIv(preview);
      draw(chunks([step("-1", "Um dia a menos", "minus"), middle, step("1", "Um dia a mais", "plus")]), box);
    }
    // Fechado, o Como ajustar diz o modo e até quando («Total · até 11/12»)
    const modeField = $("[data-dur-campo]", entry.dlg);
    if (modeField) { modeField.dataset.valMais = ((box && $(".val", box)) || {}).textContent || ""; fieldValues(entry.dlg); }
    if (todaySub) {
      todaySub.hidden = mode === "total";
      if (mode === "falta") todaySub.textContent = elapsed
        ? `Já passaram ${durText(elapsed)} · nova duração estimada: ${durText(tot)}`
        : `Nova duração estimada: ${durText(tot)}`;
      else if (mode === "data") todaySub.textContent = `Acaba em ${durUntil(preview)} · duração estimada: ${durText(tot)}`;
    }
    if (pr) draw(chunks(DURS.map(([d, t]) => html`<button type="button" class="chip${active === d ? " on" : ""}" data-dur-set="${d}" aria-pressed="${active === d}">${icTxt("calendar", t)}</button>`)), pr);
    if (syncInputs && form) {
      const [q, u] = durParts(active);
      form.qtd.value = String(q || "");
      form.un.value = String(u || 1);
    }
  };
  const readFree = () => {
    const q = Math.trunc(+String(form.qtd.value || "").replace(/\D+/g, "")), u = +form.un.value || 1;
    if (q > 0) { setActive(q * u); paint(false); }
  };
  const save = async () => {
    if (saving) return;
    const it = D.itemById.get(id);
    if (!it) { requestClose(entry, { force: true }); return; }
    if (mode !== "data") {
      const q = Math.trunc(+String(form.qtd.value || "").replace(/\D+/g, "")), u = +form.un.value || 1;
      if (!(q > 0)) { refuse(form.qtd); return; }
      setActive(q * u);
    }
    const tot = currentTotal();
    const delta = tot - durNum(it.dur);
    if (!delta) { requestClose(entry, { force: true }); return; }
    const before = { id: it.id, dur: durNum(it.dur), durAt: it.durAt || "" };
    saving = true; travar(okBtn);
    try {
      const [x] = await putItems([{ id: it.id, durMais: delta }]);
      refreshAll();
      finalizeThen(entry, () => withUndo(`${x.name}: ${durText(x.dur)}, até ${shortUntil(x)}`, [before]));
    } catch (e) { saving = false; okBtn.disabled = false; fail(e); }
  };
  paint(true);
  form.addEventListener("input", readFree);
  form.addEventListener("change", readFree);
  form.addEventListener("submit", (e) => { e.preventDefault(); save(); });
  entry.dlg.addEventListener("click", (e) => {
    if (e.target.closest("[data-x]")) { requestClose(entry); return; }
    if (e.target.closest("[data-dur-ok]")) { save(); return; }
    const md = e.target.closest("[data-dur-modo]");
    if (md) {
      const want = md.dataset.durModo;
      if (want !== mode) {
        draft = currentTotal();
        mode = want;
        if (mode === "falta") remainingPart = Math.max(1, draft - elapsed);
        paint(true);
      }
      return;
    }
    const b = e.target.closest("[data-dur]");
    if (b) { setActive(activeValue() + +b.dataset.dur); if (mode === "data") { cal.valor = endDateOf(currentTotal()); cal.abrir(); } paint(true); return; }
    const s = e.target.closest("[data-dur-set]");
    if (s) { setActive(+s.dataset.durSet); paint(true); }
  });
}
// o − e o + da linha de um consumível: um dia a menos ou a mais na duração (o Dura até anda junto); a linha muda na hora e
// o app grava um pouco depois do último toque, uma vez só, com o Desfazer
export const durTaps = new Map();
export function durStep(it, n) {
  const t = durTaps.get(it.id) || { soma: 0, antes: { id: it.id, dur: durNum(it.dur), durAt: it.durAt || "" }, timer: 0 };
  const newItem = Math.min(3650, Math.max(1, durNum(it.dur) + n));
  if (newItem === durNum(it.dur)) return;
  t.soma += newItem - durNum(it.dur);
  it.dur = newItem;
  clearTimeout(t.timer);
  durTaps.set(it.id, t);
  refreshAll();
  t.grava = async () => {
    clearTimeout(t.timer);
    durTaps.delete(it.id);
    if (!t.soma) { refreshAll(); return; }
    try {
      const [x] = await putItems([{ id: it.id, durMais: t.soma }]);
      refreshAll();
      withUndo(`${x.name}: ${durText(x.dur)}, até ${shortUntil(x)}`, [t.antes]);
    } catch (e) { fail(e); try { await loadData(); refreshAll(); } catch { /* fora do ar: o aviso já diz */ } } // a linha volta ao que está gravado
  };
  t.timer = setTimeout(t.grava, 900);
}
// Um consumível como está antes do Comprei hoje ou do Substituir, para o Desfazer: a duração e a embalagem
export const howIsIt = (x) => ({ id: x.id, dur: durNum(x.dur), durAt: x.durAt || "", ...(x.validade || x.lote ? { validade: x.validade || "", lote: x.lote || "", valAt: x.valAt || "" } : {}) });
const returnDur = (before) => restoreItems([before]);
// o Comprei hoje da linha: a mesma duração, contada de hoje (o comprei do CorrerIA faz igual), com o Desfazer
const I_BOUGHT = new Set(); // as que estão gravando: dois toques seguidos valem um (o botão desligado perderia o foco do teclado)
export async function boughtToday(it) {
  if (I_BOUGHT.has(it.id)) return;
  I_BOUGHT.add(it.id);
  try {
    const tap = durTaps.get(it.id);
    if (tap) await tap.grava(); // os dias que a pessoa acabou de pôr no − e no + valem antes
    const x = D.itemById.get(it.id) || it, before = howIsIt(x);
    const res = await API.put(`api/items/${encodeURIComponent(x.id)}`, { _comprado: true });
    setRev(res.rev); upsertItem(res.item); derive(); refreshAll();
    toast(`Compra registrada: ${res.item.name}${durUntil(res.item) ? `, até ${shortUntil(res.item)}` : ""}`, { action: "Desfazer", onAction: () => returnDur(before) });
  } catch (e) { fail(e); } finally { I_BOUGHT.delete(it.id); }
}
