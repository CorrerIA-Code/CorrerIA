/* Quanto dura um consumível. */
import { API, loadData } from "../api/server.js";
import { calendario } from "../components/calendar.js";
import { guardaPor, openDialog, requestClose } from "../components/dialog.js";
import { valoresCampos } from "../components/fields.js";
import { ateCurto, dlgT, durIv, oti } from "../components/item-row.js";
import { comDesfazer, poeItens, voltaItens } from "../components/save-items.js";
import { fail, toast } from "../components/toast.js";
import { finalizeThen } from "../components/viewer.js";
import { DURS, durAte, durNum, durPartes, durText } from "../core/constants.js";
import { refreshAll } from "../core/render.js";
import { D, derive, diaLocal, setRev, upsertItem } from "../core/state.js";
import { $, $$, ic, icTxt } from "../helpers/format.js";
import { desenhar, html, live, pedacos, travar, valorVivo } from "../shared/lit.js";
import { recusar } from "../shared/refuse-field.js";

// tocar no período (ou no ⋯ no celular estreito) abre a janela de duração flexível com 3 modos: Duração total, Ainda dura… («Ainda dura
// quanto tempo?») e Acaba em… (calendário padrão do app, calculando a duração exata pela data final); só grava ao tocar em Salvar no rodapé
// (com Desfazer)
export function openLinhaDur(id) {
  const it0 = D.itemById.get(id);
  if (!it0) return;
  const orig = durNum(it0.dur);
  const baseD = diaLocal(it0.durAt || it0.createdAt) || (() => { const d = new Date(); d.setHours(0, 0, 0, 0); return d; })();
  const hoje0 = new Date(); hoje0.setHours(0, 0, 0, 0);
  const decorridos = Math.max(0, Math.round((hoje0 - baseD) / 864e5));
  const isoDe = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  const dataFimDe = (dias) => { const d = new Date(baseD.getFullYear(), baseD.getMonth(), baseD.getDate() + dias); return isoDe(d); };
  let draft = orig, modo = "total", restante = Math.max(1, orig - decorridos), saving = false;
  const passo = (go, txt, icone) => html`<button type="button" class="ia-b so-ic" data-dur="${go}" aria-label="${txt}" title="${txt}">${ic(icone)}</button>`;
  const [q0, u0] = durPartes(orig);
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
    guard: guardaPor(() => totalAtual() !== orig && !saving, () => salvar()),
  });
  const form = $("[data-dur-form]", entry.dlg), okBtn = $("[data-dur-ok]", entry.dlg);
  const hojeSub = $('[data-slot="hoje-sub"]', entry.dlg), durLbl = $("[data-dur-lbl]", entry.dlg);
  const numsBoxes = $$("[data-dur-nums]", entry.dlg), calField = $("[data-dur-cal-f]", entry.dlg), calBox = $("[data-dur-cal]", entry.dlg);
  const totalAtual = () => (modo === "falta" ? Math.min(3650, Math.max(1, decorridos + restante)) : draft);
  const valorAtivo = () => (modo === "falta" ? restante : draft);
  const setAtivo = (v) => {
    if (modo === "falta") { restante = Math.min(Math.max(1, 3650 - decorridos), Math.max(1, v)); draft = totalAtual(); }
    else { draft = Math.min(3650, Math.max(1, v)); restante = Math.max(1, draft - decorridos); }
  };
  const cal = calendario(calBox, {
    aoEscolher: (iso) => {
      const alvo = diaLocal(iso);
      if (!alvo) return;
      const dias = Math.round((alvo - baseD) / 864e5);
      draft = Math.min(3650, Math.max(1, dias));
      restante = Math.max(1, draft - decorridos);
      cal.valor = dataFimDe(draft);
      cal.abrir();
      pinta(true);
    },
  });
  const pinta = (syncInputs = true) => {
    const it = D.itemById.get(id) || it0;
    const box = $("[data-slot=dur]", entry.dlg);
    const pr = $("[data-slot=prontas]", entry.dlg);
    const tot = totalAtual(), ativo = valorAtivo();
    const preview = { ...it, dur: tot };
    $$("[data-dur-modo]", entry.dlg).forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.durModo === modo)));
    if (durLbl) durLbl.textContent = modo === "falta" ? "Ainda dura quanto tempo?" : modo === "data" ? "Escolha o dia em que acaba" : "Duração estimada";
    numsBoxes.forEach((el) => { el.hidden = modo === "data"; });
    if (calField) calField.hidden = modo !== "data";
    if (modo === "data") { cal.valor = dataFimDe(tot); if (!cal.aberto) cal.abrir(); }
    else if (cal.aberto) cal.fechar();
    if (box) {
      const meio = modo === "falta"
        ? html`<span class="iv cons"><span class="val ate">até ${ateCurto(preview)}</span><span class="qty">ainda ${durText(restante)}</span></span>`
        : durIv(preview);
      desenhar(pedacos([passo("-1", "Um dia a menos", "minus"), meio, passo("1", "Um dia a mais", "plus")]), box);
    }
    // Fechado, o Como ajustar diz o modo e até quando («Total · até 11/12»)
    const campoModo = $("[data-dur-campo]", entry.dlg);
    if (campoModo) { campoModo.dataset.valMais = ((box && $(".val", box)) || {}).textContent || ""; valoresCampos(entry.dlg); }
    if (hojeSub) {
      hojeSub.hidden = modo === "total";
      if (modo === "falta") hojeSub.textContent = decorridos
        ? `Já passaram ${durText(decorridos)} · nova duração estimada: ${durText(tot)}`
        : `Nova duração estimada: ${durText(tot)}`;
      else if (modo === "data") hojeSub.textContent = `Acaba em ${durAte(preview)} · duração estimada: ${durText(tot)}`;
    }
    if (pr) desenhar(pedacos(DURS.map(([d, t]) => html`<button type="button" class="chip${ativo === d ? " on" : ""}" data-dur-set="${d}" aria-pressed="${ativo === d}">${icTxt("calendar", t)}</button>`)), pr);
    if (syncInputs && form) {
      const [q, u] = durPartes(ativo);
      form.qtd.value = String(q || "");
      form.un.value = String(u || 1);
    }
  };
  const lerLivre = () => {
    const q = Math.trunc(+String(form.qtd.value || "").replace(/\D+/g, "")), u = +form.un.value || 1;
    if (q > 0) { setAtivo(q * u); pinta(false); }
  };
  const salvar = async () => {
    if (saving) return;
    const it = D.itemById.get(id);
    if (!it) { requestClose(entry, { force: true }); return; }
    if (modo !== "data") {
      const q = Math.trunc(+String(form.qtd.value || "").replace(/\D+/g, "")), u = +form.un.value || 1;
      if (!(q > 0)) { recusar(form.qtd); return; }
      setAtivo(q * u);
    }
    const tot = totalAtual();
    const delta = tot - durNum(it.dur);
    if (!delta) { requestClose(entry, { force: true }); return; }
    const antes = { id: it.id, dur: durNum(it.dur), durAt: it.durAt || "" };
    saving = true; travar(okBtn);
    try {
      const [x] = await poeItens([{ id: it.id, durMais: delta }]);
      refreshAll();
      finalizeThen(entry, () => comDesfazer(`${x.name}: ${durText(x.dur)}, até ${ateCurto(x)}`, [antes]));
    } catch (e) { saving = false; okBtn.disabled = false; fail(e); }
  };
  pinta(true);
  form.addEventListener("input", lerLivre);
  form.addEventListener("change", lerLivre);
  form.addEventListener("submit", (e) => { e.preventDefault(); salvar(); });
  entry.dlg.addEventListener("click", (e) => {
    if (e.target.closest("[data-x]")) { requestClose(entry); return; }
    if (e.target.closest("[data-dur-ok]")) { salvar(); return; }
    const md = e.target.closest("[data-dur-modo]");
    if (md) {
      const want = md.dataset.durModo;
      if (want !== modo) {
        draft = totalAtual();
        modo = want;
        if (modo === "falta") restante = Math.max(1, draft - decorridos);
        pinta(true);
      }
      return;
    }
    const b = e.target.closest("[data-dur]");
    if (b) { setAtivo(valorAtivo() + +b.dataset.dur); if (modo === "data") { cal.valor = dataFimDe(totalAtual()); cal.abrir(); } pinta(true); return; }
    const s = e.target.closest("[data-dur-set]");
    if (s) { setAtivo(+s.dataset.durSet); pinta(true); }
  });
}
// o − e o + da linha de um consumível: um dia a menos ou a mais na duração (o Dura até anda junto); a linha muda na hora e
// o app grava um pouco depois do último toque, uma vez só, com o Desfazer
export const durToques = new Map();
export function durPasso(it, n) {
  const t = durToques.get(it.id) || { soma: 0, antes: { id: it.id, dur: durNum(it.dur), durAt: it.durAt || "" }, timer: 0 };
  const novo = Math.min(3650, Math.max(1, durNum(it.dur) + n));
  if (novo === durNum(it.dur)) return;
  t.soma += novo - durNum(it.dur);
  it.dur = novo;
  clearTimeout(t.timer);
  durToques.set(it.id, t);
  refreshAll();
  t.grava = async () => {
    clearTimeout(t.timer);
    durToques.delete(it.id);
    if (!t.soma) { refreshAll(); return; }
    try {
      const [x] = await poeItens([{ id: it.id, durMais: t.soma }]);
      refreshAll();
      comDesfazer(`${x.name}: ${durText(x.dur)}, até ${ateCurto(x)}`, [t.antes]);
    } catch (e) { fail(e); try { await loadData(); refreshAll(); } catch { /* fora do ar: o aviso já diz */ } } // a linha volta ao que está gravado
  };
  t.timer = setTimeout(t.grava, 900);
}
// Um consumível como está antes do Comprei hoje ou do Substituir, para o Desfazer: a duração e a embalagem
export const comoEsta = (x) => ({ id: x.id, dur: durNum(x.dur), durAt: x.durAt || "", ...(x.validade || x.lote ? { validade: x.validade || "", lote: x.lote || "", valAt: x.valAt || "" } : {}) });
const voltaDur = (antes) => voltaItens([antes]);
// o Comprei hoje da linha: a mesma duração, contada de hoje (o comprei do CorrerIA faz igual), com o Desfazer
const COMPREI = new Set(); // as que estão gravando: dois toques seguidos valem um (o botão desligado perderia o foco do teclado)
export async function compreiHoje(it) {
  if (COMPREI.has(it.id)) return;
  COMPREI.add(it.id);
  try {
    const toque = durToques.get(it.id);
    if (toque) await toque.grava(); // os dias que a pessoa acabou de pôr no − e no + valem antes
    const x = D.itemById.get(it.id) || it, antes = comoEsta(x);
    const res = await API.put(`api/items/${encodeURIComponent(x.id)}`, { _comprado: true });
    setRev(res.rev); upsertItem(res.item); derive(); refreshAll();
    toast(`Compra registrada: ${res.item.name}${durAte(res.item) ? `, até ${ateCurto(res.item)}` : ""}`, { action: "Desfazer", onAction: () => voltaDur(antes) });
  } catch (e) { fail(e); } finally { COMPREI.delete(it.id); }
}
