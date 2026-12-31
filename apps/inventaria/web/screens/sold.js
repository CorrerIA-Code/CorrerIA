/* Vendido, receber e desfazer a venda. */
import { API, didNotCome } from "../api/server.js";
import { calendarCal, dayPlus } from "../components/calendar.js";
import { confirmBox, storeFields, openDialog, requestClose } from "../components/dialog.js";
import { fieldValues, saleOn } from "../components/fields.js";
import { dlgT, oti } from "../components/item-row.js";
import { KEEP, applyBatch, shortcutOrNumber, batchChip, keepChip, withUndo, unmarksAll, batchDialog, changeItem, putItems } from "../components/save-items.js";
import { fail, toast } from "../components/toast.js";
import { finalizeThen } from "../components/viewer.js";
import { refreshAll } from "../core/render.js";
import { sheet } from "../core/router.js";
import { houseNumber, S, shortDate, derive, goodsNoun, removeItem, setRev, upsertItem, vl } from "../core/state.js";
import { $, cursorNo, ic, int, money, moneyInput, plural } from "../helpers/format.js";
import { clearBusy, draw, html, live, markBusy, chunks, valorVivo } from "../shared/lit.js";
import { refuse } from "../shared/refuse-field.js";
import { PCTS, withPct, pctOf, pctLabel } from "./sales.js";
import { keptFor } from "../shared/number-field.js";

// Vendas › Selecionar › Alterar N itens: o Percentual sobre o valor (os PCTS e o Outro, como no Pôr à venda), começando em Manter; o preço pedido de
// cada um sai do valor dele (o vl: o de hoje com o Valor de hoje ligado). Sem a Observação; por último, antes do Aplicar, **Como vão ficar** (o
// preço de cada um), que fecha pelo título; o Desfazer volta o preço de antes
export function selEditSale(its) {
  const n = plural(its.length, ...goodsNoun());
  const base = new Map(its.map((i) => [i.id, Math.round((vl(i) || 0) * 100) / 100]));
  const noValue = its.filter((i) => !(base.get(i.id) > 0)).length;
  if (noValue === its.length) { toast(its.length === 1 ? `O ${goodsNoun()[0]} não tem valor para calcular o preço.` : "Nenhum tem valor para calcular o preço."); return; }
  const batch = batchDialog(n, html`
          <div class="field" data-f="pct"><span class="lbl" id="bv-l-pct">Percentual sobre o valor</span>
            <p class="help">O preço de venda sai do valor de cada um.${noValue ? ` ${noValue === 1 ? "Um sem valor fica com o preço de antes." : `${int(noValue)} sem valor ficam com o preço de antes.`}` : ""}</p>
            <div class="chips sale-price-pcts" role="radiogroup" aria-labelledby="bv-l-pct">${keepChip("bv-pct")}${PCTS.map((p) => batchChip("bv-pct", p, pctLabel(p), false, "tag"))}</div>
            <div class="sale-price-other"><input id="bv-pct-n" class="input" inputmode="text" placeholder="Outro: -15 ou 15" autocomplete="off" aria-label="Outro percentual"><span aria-hidden="true">%</span></div></div>
          <div class="field foldable" data-f="previa"><span class="lbl" id="bv-l-preview">${oti("tag")}Como vão ficar</span><ul class="sale-price-list" data-vp-lista aria-labelledby="bv-l-preview"></ul></div>`, "bv"), { dlg, ok } = batch;
  const other = $("#bv-pct-n", dlg), ul = $("[data-vp-lista]", dlg), previewData = $('[data-f="previa"]', dlg);
  const price = (i, p) => (typeof p === "number" && base.get(i.id) > 0 ? withPct(base.get(i.id), p) : +(i.sale || {}).price || 0);
  const sync = () => {
    const p = pct();
    if (p === null) other.setAttribute("aria-invalid", "true"); else other.removeAttribute("aria-invalid");
    draw(chunks(its.map((i) => html`<li><span class="sale-price-n">${i.name}</span><span class="sale-price-v">${price(i, p) ? money(price(i, p)) : "Sem preço"}</span></li>`)), ul);
    // fechado, ao lado do título: quantos e a soma dos preços pedidos
    previewData.dataset.vazio = `${plural(its.length, ...goodsNoun())} · ${money(its.reduce((t, i) => t + price(i, p), 0))}`;
    fieldValues(dlg);
    ok.disabled = p === null || p === KEEP;
  };
  const pct = shortcutOrNumber(batch, "bv-pct", other, pctOf, sync);
  sync();
  applyBatch(batch, its.filter((i) => base.get(i.id) > 0), {
    muda: (i) => ({ sale: { price: withPct(base.get(i.id), pct()) } }),
    antes: (i) => ({ sale: { price: ((i || {}).sale || {}).price || "" } }), // o preço de antes ("" tira; a observação fica como está)
    aviso: (n) => plural(n, ...goodsNoun().map((word, i) => `${word} ${i ? "alterados" : "alterado"}`)),
  });
}
/*: no Selecionar, o Tirar da venda (Vendas) e o Arquivar (Consumíveis), de uma vez pelo
   POST api/items/bulk, com o Desfazer (a venda volta com o preço, a observação e o desde quando de cada um) */
async function inBatch(its, doChange, back, notice) {
  if (!its.length) return;
  try {
    const done = await putItems(its.map((i) => ({ id: i.id, ...doChange })));
    unmarksAll();
    refreshAll();
    withUndo(notice(done.length), its.map(back));
  } catch (e) { fail(e); }
}
export const removeBatchFromSale = (its) => inBatch(its, { sale: false }, (i) => ({ id: i.id, sale: i.sale }),
  (n) => (n === 1 ? "Fora da venda" : `${plural(n, ...goodsNoun())} fora da venda`));
export const archiveBatch = (its) => inBatch(its, { archived: true }, (i) => ({ id: i.id, archived: false }),
  (n) => plural(n, "consumível arquivado", "consumíveis arquivados"));
export const removeFromSale = (it) => changeItem(it, { sale: false }, { sale: it.sale }, "Fora da venda");
// Vendido: o valor, o dia e, com o GerencIA ligado, a pergunta do recebimento (a pessoa escolhe: lançar ou não)
/* o que era do item nos outros apps, para escolher o que parar (o CorrerIA procura). Nada vem marcado */
function keptList(slot, iid, onChange) {
  const wants = new Set();
  let r = null, error = null;
  const row = (x) => html`<li><button type="button" class="irow selr" data-ficou="${x.id}" aria-pressed=${live(String(wants.has(x.id)))}><span class="pk" aria-hidden="true">${ic("check", "sm")}</span>
      <span class="ib"><span class="nm">${x.nome}</span><span class="meta"><span class="z">${[x.app, x.diz].filter(Boolean).join(" · ")}</span></span></span></button></li>`;
  const paint = () => {
    const its = (r && r.itens) || [], mutedList = (r && r.mudos) || [];
    draw(error ? didNotCome(error, { 'data-ficou-denovo': '' }) : !r ? html`<p class="muted"><span class="spin"></span> Procurando nos outros módulos…</p>`
      : chunks([its.length ? html`<ul class="ilist stayed-l">${its.map(row)}</ul>` : "", mutedList.length ? didNotCome(new Error(`${mutedList.length > 1 ? `${mutedList.slice(0, -1).join(", ")} e ${mutedList.at(-1)} não responderam` : `O ${mutedList[0]} não respondeu`}.`), { 'data-ficou-denovo': '' }) : "", its.length || mutedList.length ? "" : html`<p class="muted">Nada deste item nos outros módulos.</p>`]), slot);
    onChange(wants.size);
  };
  const read = async () => {
    r = error = null; paint();
    try { r = await API.get(`api/items/${encodeURIComponent(iid)}/ficou`); } catch (e) { error = e; }
    if (!document.contains(slot)) return;
    for (const id of [...wants]) if (!r || !r.itens.some((x) => x.id === id)) wants.delete(id);
    paint();
  };
  slot.addEventListener("click", (e) => {
    if (e.target.closest("[data-ficou-denovo]")) return void read();
    const b = e.target.closest("[data-ficou]");
    if (!b) return;
    const id = b.dataset.ficou;
    if (!wants.delete(id)) wants.add(id);
    b.setAttribute("aria-pressed", String(wants.has(id)));
    onChange(wants.size);
  });
  read();
  return () => [...wants];
}
const stoppedAll = (n) => `${plural(n, "coisa parou", "coisas pararam")} nos outros módulos`;
// O Parar o resto de um vendido: a venda feita por uma IA, sem escolher ou com um app sem resposta
export function openStopRest(id) {
  const v = (S.sold || []).find((x) => x.id === id);
  if (!v) return;
  const entry = openDialog({
    cls: "modal narrow", label: "Parar o resto",
    html: html`<div class="dlg"><div class="dlg-h"><h2>${dlgT("ban", "Parar o resto")}</h2><button type="button" class="btn ghost icon" data-x tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
        <div class="dlg-b"><div class="form"><p class="help">O que é de ${v.name} nos outros módulos. O Desfazer da venda traz de volta.</p><div data-slot="ficou"></div><div class="formerr" data-err hidden></div></div></div>
        <div class="dlg-f"><button type="button" class="btn primary" data-ok disabled>${ic("check")}Parar</button></div></div>`,
  });
  const dlg = entry.dlg, ok = $("[data-ok]", dlg), err = $("[data-err]", dlg);
  const paintLabel = (n) => draw(chunks([ic("check"), n ? `Parar ${int(n)}` : "Parar"]), ok);
  const whichOnes = keptList($('[data-slot="ficou"]', dlg), id, (n) => { ok.disabled = !n; paintLabel(n); err.hidden = true; });
  const stashes = (res) => { setRev(res.rev); S.sold = (S.sold || []).map((x) => (x.id === id ? res.sold : x)); refreshAll(); };
  const back = async (n) => {
    try {
      const res = await API.post(`api/sold/${encodeURIComponent(id)}/parar`, { voltar: n });
      stashes(res);
      if (res.erro_voltar) fail(new Error(`Não voltou: ${res.erro_voltar}`)); else toast("De volta nos outros módulos");
    } catch (e) { fail(e); }
  };
  dlg.addEventListener("click", async (e) => {
    if (e.target.closest("[data-x]")) return void requestClose(entry);
    if (!e.target.closest("[data-ok]")) return;
    markBusy(ok, html`<span class="spin"></span>Parando`);
    try {
      const was = (v.soldParou || []).length, res = await API.post(`api/sold/${encodeURIComponent(id)}/parar`, { ids: whichOnes() });
      finalizeThen(entry, () => {
        stashes(res);
        const n = (res.sold.soldParou || []).length - was;
        if (res.erro_parar) fail(new Error(`${res.parou ? `${stoppedAll(res.parou)}. ` : ""}Não parou: ${res.erro_parar}`));
        else toast(stoppedAll(res.parou), n > 0 ? { action: "Desfazer", onAction: () => back(n) } : {});
      });
    } catch (er) { err.hidden = false; err.textContent = er.message; clearBusy(ok); paintLabel(0); }
  });
}
export function openSold(it) {
  const chip = (name, value, label, on = false, iconName = "") => html`<label class="chip" ?data-other=${value === "outra"}><input type="radio" name="${name}" value="${value}" .checked=${live(!!on)}>${iconName ? html`${ic(iconName, "sm")}<span ?data-outra-l=${value === "outra"}>${label}</span>` : label}</label>`;
  const todayIso = dayPlus(0), yesterdayIso = dayPlus(-1);
  const before = { veiculos: "Comunique a venda no Detran. Sem isso, as multas podem vir para você.", eletronicos: "Saia das contas do aparelho e apague os dados." }[it.cat];
  const entry = openDialog({
    cls: "modal narrow", label: "Vendido",
    html: html`<div class="dlg"><div class="dlg-h"><h2>${dlgT("check", "Vendido")}</h2><button class="btn ghost icon" data-x tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
        <form class="dlg-b" data-vd><div class="form">
          <p class="help">${it.name} sai do inventário e fica em Vendas › Vendidos.</p>
          <div class="field"><label for="sale-form-value">Valor da venda</label><div class="money"><input id="sale-form-value" class="input" name="valor" aria-required="true" inputmode="decimal" .value=${valorVivo(moneyInput((it.sale || {}).price))} autocomplete="off"></div></div>
          <div class="field"><span class="lbl" id="sale-form-day-l">Quando</span><div class="chips grid" role="radiogroup" aria-labelledby="sale-form-day-l">${chip("vd-dia", todayIso, "Hoje", true, "sun")}${chip("vd-dia", yesterdayIso, "Ontem", false, "history")}${chip("vd-dia", "outra", "Outra data", false, "calendar")}</div>
            <div data-vd-cal hidden></div></div>
          ${S.gerenciaRecebe ? html`<div class="field" data-f="receber"><span class="lbl" id="sale-form-rec-l">Lançar o recebimento no GerencIA?</span>
            <div class="chips grid" role="radiogroup" aria-labelledby="sale-form-rec-l">${chip("vd-rec", "sim", "Lançar", false, "wallet")}${chip("vd-rec", "nao", "Não lançar", false, "close")}</div></div>`
          : (S.motivos || {}).receber ? html`<p class="help reason" data-slot="vd-rec-motivo">${S.motivos.receber}</p>` : ""}
          ${saleOn() ? html`<div class="field foldable" data-f="ficou" data-val-fixo="Nada"><span class="lbl">${oti("ban")}O que parar nos outros módulos?</span><div data-slot="ficou"></div></div>
          ${before ? html`<div class="field foldable" data-f="antes"><span class="lbl">${oti("alert")}Antes de entregar</span><p class="help">${before}</p></div>` : ""}` : ""}
          <div class="formerr" data-err hidden></div>
        </div></form>
        <div class="dlg-f"><button class="btn primary" data-ok>${ic("check")}Vendido</button></div></div>`,
  });
  const dlg = entry.dlg, form = $("[data-vd]", dlg), err = $("[data-err]", dlg);
  const val = (name) => (form.querySelector(`input[name="${name}"]:checked`) || {}).value || "";
  // A Outra data abre o mês no visual do app, como o Prazo da Nova tarefa (o calHtml); escolhido o dia, ele fica no botão e o mês fecha. Até amanhã,
  // como o servidor
  const cal = calendarCal($("[data-vd-cal]", dlg), { ate: dayPlus(1), aoEscolher: (d) => { $("[data-outra-l]", dlg).textContent = shortDate(d); err.hidden = true; } });
  dlg.addEventListener("change", (e) => { if (e.target.name === "vd-dia") { if (e.target.value === "outra") cal.abrir(); else cal.fechar(); } err.hidden = true; });
  // o aviso sai enquanto a pessoa escreve o valor: no celular, sair do campo (o change) no toque numa data encolhia a janela
  // (presa embaixo) e o toque caía fora da data
  form.valor.addEventListener("input", () => { err.hidden = true; });
  $("[data-other]", dlg).addEventListener("click", (e) => { if (e.target.matches("input") && e.target.checked && !cal.aberto && cal.valor) cal.abrir(); });
  cursorNo(form.valor);
  let busy = false;
  const ok = $("[data-ok]", dlg), whichOnes = saleOn() ? keptList($('[data-slot="ficou"]', dlg), it.id, (n) => { $('[data-f="ficou"]', dlg).dataset.valFixo = n ? plural(n, "marcado", "marcados") : "Nada"; fieldValues(dlg); }) : () => [];
  const go = async () => {
    if (busy) return;
    const error = (m, field) => { err.hidden = false; err.textContent = m; if (field) refuse(field); };
    if (!form.valor.value.trim()) return error("Coloque o valor da venda.", form.valor);
    const day = val("vd-dia") === "outra" ? cal.valor : val("vd-dia");
    if (!day) { cal.abrir(); return error("Escolha a data."); }
    const rec = val("vd-rec");
    if (S.gerenciaRecebe && !rec) return error("Escolha se o recebimento vai para o GerencIA.");
    const stop = whichOnes();
    busy = true;
    if (stop.length) { markBusy(ok, html`<span class="spin"></span>Parando nos outros módulos`); }
    try {
      const res = await API.post(`api/items/${encodeURIComponent(it.id)}/sell`, { value: form.valor.value.trim(), date: day, receber: rec === "sim", ...(stop.length ? { parar: stop } : {}) });
      setRev(res.rev); removeItem(it.id); S.sold = (S.sold || []).filter((x) => x.id !== res.sold.id).concat([res.sold]); derive();
      finalizeThen(entry, () => {
        if (sheet && sheet.itemId === it.id) requestClose(sheet, { force: true });
        refreshAll();
        const failures = [res.erro_gerencia && `O recebimento não foi para o GerencIA: ${res.erro_gerencia}`, res.erro_parar && `Não parou: ${res.erro_parar}`].filter(Boolean);
        if (failures.length) fail(new Error(`Vendido. ${failures.join(" ")}`));
        else toast(["Vendido", res.recebido && "O recebimento foi para o GerencIA", res.parou && stoppedAll(res.parou)].filter(Boolean).join(". ") + (res.recebido || res.parou ? "." : ""),
          { action: "Desfazer", onAction: () => undoSale(res.sold.id) });
      });
    } catch (e) { error(e.message); }
    finally { busy = false; clearBusy(ok); }
  };
  form.addEventListener("submit", (e) => { e.preventDefault(); go(); });
  storeFields(entry); // «Salvar as mudanças?»
  dlg.addEventListener("click", (e) => { if (e.target.closest("[data-x]")) requestClose(entry); if (e.target.closest("[data-ok]")) go(); });
}
export async function undoSale(id) {
  const v = (S.sold || []).find((x) => x.id === id);
  if (v && (v.soldParou || []).length) toast("Trazendo de volta…");
  try {
    const res = await API.post(`api/sold/${encodeURIComponent(id)}/restore`, {});
    setRev(res.rev); S.sold = (S.sold || []).filter((x) => x.id !== id); upsertItem(res.item); derive(); refreshAll();
    if (res.erro_voltar) return void fail(new Error(`De volta ao inventário. Nos outros módulos, não voltou: ${res.erro_voltar}`));
    const everything = [res.voltaram && "O que tinha parado nos outros módulos também voltou", v && v.soldReceived && "O recebimento continua no GerencIA"].filter(Boolean);
    toast(["De volta ao inventário", ...everything].join(". ") + (everything.length ? "." : ""));
  } catch (e) { fail(e); }
}
export async function receiveSale(id) {
  try {
    const res = await API.post(`api/sold/${encodeURIComponent(id)}/receber`, {});
    setRev(res.rev); S.sold = (S.sold || []).map((x) => (x.id === id ? res.sold : x)); refreshAll();
    toast("Recebimento lançado no GerencIA");
  } catch (e) { fail(e); }
}
export async function deleteSold(id) {
  const v = (S.sold || []).find((x) => x.id === id);
  if (!v) return;
  const ok = await confirmBox({ title: "Apagar dos vendidos?", body: html`<b>${v.name}</b> sai dos vendidos. Dá para trazer de volta ${keptFor(houseNumber("apagados_dias"))}, em Configurações › Dados.`, ok: "Apagar", danger: true });
  if (!ok) return;
  try {
    const res = await API.del(`api/sold/${encodeURIComponent(id)}`);
    setRev(res.rev); S.sold = (S.sold || []).filter((x) => x.id !== id); refreshAll();
    toast("Apagado dos vendidos");
  } catch (e) { fail(e); }
}
