/* Vendido, receber e desfazer a venda. */
import { API, naoVeio } from "../api/server.js";
import { calendario, diaMais } from "../components/calendar.js";
import { confirmBox, guardaCampos, openDialog, requestClose } from "../components/dialog.js";
import { valoresCampos, vendaOn } from "../components/fields.js";
import { dlgT, oti } from "../components/item-row.js";
import { KEEP, aplicaLote, atalhoOuNumero, chipLote, chipManter, comDesfazer, desmarcaTodos, janelaLote, mudaItem, poeItens } from "../components/save-items.js";
import { fail, toast } from "../components/toast.js";
import { finalizeThen } from "../components/viewer.js";
import { refreshAll } from "../core/render.js";
import { sheet } from "../core/router.js";
import { S, dataCurta, derive, removeItem, setRev, upsertItem, vl } from "../core/state.js";
import { $, cursorNo, ic, int, money, moneyInput, plural } from "../helpers/format.js";
import { clearBusy, desenhar, html, live, markBusy, pedacos, valorVivo } from "../shared/lit.js";
import { recusar } from "../shared/refuse-field.js";
import { PCTS, comPct, pctDe, pctRotulo } from "./sales.js";

// Vendas › Selecionar › Alterar N itens: o Percentual sobre o valor (os PCTS e o Outro, como no Pôr à venda), começando em Manter; o preço pedido de
// cada um sai do valor dele (o vl: o de hoje com o Valor de hoje ligado). Sem a Observação; por último, antes do Aplicar, **Como vão ficar** (o
// preço de cada um), que fecha pelo título; o Desfazer volta o preço de antes
export function selEditVenda(its) {
  const n = plural(its.length, "item", "itens");
  const base = new Map(its.map((i) => [i.id, Math.round((vl(i) || 0) * 100) / 100]));
  const semValor = its.filter((i) => !(base.get(i.id) > 0)).length;
  if (semValor === its.length) { toast(its.length === 1 ? "O item não tem valor para calcular o preço." : "Nenhum tem valor para calcular o preço."); return; }
  const lote = janelaLote(n, html`
          <div class="field" data-f="pct"><span class="lbl" id="bv-l-pct">Percentual sobre o valor</span>
            <p class="help">O preço de venda sai do valor de cada um.${semValor ? ` ${semValor === 1 ? "Um sem valor fica com o preço de antes." : `${int(semValor)} sem valor ficam com o preço de antes.`}` : ""}</p>
            <div class="chips vp-pcts" role="radiogroup" aria-labelledby="bv-l-pct">${chipManter("bv-pct")}${PCTS.map((p) => chipLote("bv-pct", p, pctRotulo(p), false, "tag"))}</div>
            <div class="vp-outro"><input id="bv-pct-n" class="input" inputmode="text" placeholder="Outro: -15 ou 15" autocomplete="off" aria-label="Outro percentual"><span aria-hidden="true">%</span></div></div>
          <div class="field dobravel" data-f="previa"><span class="lbl" id="bv-l-previa">${oti("tag")}Como vão ficar</span><ul class="vp-lista" data-vp-lista aria-labelledby="bv-l-previa"></ul></div>`, "bv"), { dlg, ok } = lote;
  const outro = $("#bv-pct-n", dlg), ul = $("[data-vp-lista]", dlg), previa = $('[data-f="previa"]', dlg);
  const preco = (i, p) => (typeof p === "number" && base.get(i.id) > 0 ? comPct(base.get(i.id), p) : +(i.sale || {}).price || 0);
  const sync = () => {
    const p = pct();
    if (p === null) outro.setAttribute("aria-invalid", "true"); else outro.removeAttribute("aria-invalid");
    desenhar(pedacos(its.map((i) => html`<li><span class="vp-n">${i.name}</span><span class="vp-v">${preco(i, p) ? money(preco(i, p)) : "Sem preço"}</span></li>`)), ul);
    // fechado, ao lado do título: quantos e a soma dos preços pedidos
    previa.dataset.vazio = `${plural(its.length, "item", "itens")} · ${money(its.reduce((t, i) => t + preco(i, p), 0))}`;
    valoresCampos(dlg);
    ok.disabled = p === null || p === KEEP;
  };
  const pct = atalhoOuNumero(lote, "bv-pct", outro, pctDe, sync);
  sync();
  aplicaLote(lote, its.filter((i) => base.get(i.id) > 0), {
    muda: (i) => ({ sale: { price: comPct(base.get(i.id), pct()) } }),
    antes: (i) => ({ sale: { price: ((i || {}).sale || {}).price || "" } }), // o preço de antes ("" tira; a observação fica como está)
    aviso: (n) => plural(n, "item alterado", "itens alterados"),
  });
}
/*: no Selecionar, o Tirar da venda (Vendas) e o Arquivar (Consumíveis), de uma vez pelo
   POST api/items/bulk, com o Desfazer (a venda volta com o preço, a observação e o desde quando de cada um) */
async function emLote(its, mudar, volta, aviso) {
  if (!its.length) return;
  try {
    const feitos = await poeItens(its.map((i) => ({ id: i.id, ...mudar })));
    desmarcaTodos();
    refreshAll();
    comDesfazer(aviso(feitos.length), its.map(volta));
  } catch (e) { fail(e); }
}
export const tirarDaVendaLote = (its) => emLote(its, { sale: false }, (i) => ({ id: i.id, sale: i.sale }),
  (n) => (n === 1 ? "Fora da venda" : `${plural(n, "item", "itens")} fora da venda`));
export const arquivarLote = (its) => emLote(its, { archived: true }, (i) => ({ id: i.id, archived: false }),
  (n) => plural(n, "consumível arquivado", "consumíveis arquivados"));
export const tirarDaVenda = (it) => mudaItem(it, { sale: false }, { sale: it.sale }, "Fora da venda");
// Vendido: o valor, o dia e, com o GerencIA ligado, a pergunta do recebimento (a pessoa escolhe: lançar ou não)
/* o que era do item nos outros apps, para escolher o que parar (o CorrerIA procura). Nada vem marcado */
function listaFicou(slot, iid, aoMudar) {
  const quer = new Set();
  let r = null, erro = null;
  const linha = (x) => html`<li><button type="button" class="irow selr" data-ficou="${x.id}" aria-pressed=${live(String(quer.has(x.id)))}><span class="pk" aria-hidden="true">${ic("check", "sm")}</span>
      <span class="ib"><span class="nm">${x.nome}</span><span class="meta"><span class="z">${[x.app, x.diz].filter(Boolean).join(" · ")}</span></span></span></button></li>`;
  const pinta = () => {
    const its = (r && r.itens) || [], mudos = (r && r.mudos) || [];
    desenhar(erro ? naoVeio(erro, { 'data-ficou-denovo': '' }) : !r ? html`<p class="muted"><span class="spin"></span> Procurando nos outros módulos…</p>`
      : pedacos([its.length ? html`<ul class="ilist ficou-l">${its.map(linha)}</ul>` : "", mudos.length ? naoVeio(new Error(`${mudos.length > 1 ? `${mudos.slice(0, -1).join(", ")} e ${mudos.at(-1)} não responderam` : `O ${mudos[0]} não respondeu`}.`), { 'data-ficou-denovo': '' }) : "", its.length || mudos.length ? "" : html`<p class="muted">Nada deste item nos outros módulos.</p>`]), slot);
    aoMudar(quer.size);
  };
  const ler = async () => {
    r = erro = null; pinta();
    try { r = await API.get(`api/items/${encodeURIComponent(iid)}/ficou`); } catch (e) { erro = e; }
    if (!document.contains(slot)) return;
    for (const id of [...quer]) if (!r || !r.itens.some((x) => x.id === id)) quer.delete(id);
    pinta();
  };
  slot.addEventListener("click", (e) => {
    if (e.target.closest("[data-ficou-denovo]")) return void ler();
    const b = e.target.closest("[data-ficou]");
    if (!b) return;
    const id = b.dataset.ficou;
    if (!quer.delete(id)) quer.add(id);
    b.setAttribute("aria-pressed", String(quer.has(id)));
    aoMudar(quer.size);
  });
  ler();
  return () => [...quer];
}
const pararam = (n) => `${plural(n, "coisa parou", "coisas pararam")} nos outros módulos`;
// O Parar o resto de um vendido: a venda feita por uma IA, sem escolher ou com um app sem resposta
export function openPararResto(id) {
  const v = (S.sold || []).find((x) => x.id === id);
  if (!v) return;
  const entry = openDialog({
    cls: "modal narrow", label: "Parar o resto",
    html: html`<div class="dlg"><div class="dlg-h"><h2>${dlgT("ban", "Parar o resto")}</h2><button type="button" class="btn ghost icon" data-x tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
        <div class="dlg-b"><div class="form"><p class="help">O que é de ${v.name} nos outros módulos. O Desfazer da venda traz de volta.</p><div data-slot="ficou"></div><div class="formerr" data-err hidden></div></div></div>
        <div class="dlg-f"><button type="button" class="btn primary" data-ok disabled>${ic("check")}Parar</button></div></div>`,
  });
  const dlg = entry.dlg, ok = $("[data-ok]", dlg), err = $("[data-err]", dlg);
  const paintLabel = (n) => desenhar(pedacos([ic("check"), n ? `Parar ${int(n)}` : "Parar"]), ok);
  const quais = listaFicou($('[data-slot="ficou"]', dlg), id, (n) => { ok.disabled = !n; paintLabel(n); err.hidden = true; });
  const guarda = (res) => { setRev(res.rev); S.sold = (S.sold || []).map((x) => (x.id === id ? res.sold : x)); refreshAll(); };
  const volta = async (n) => {
    try {
      const res = await API.post(`api/sold/${encodeURIComponent(id)}/parar`, { voltar: n });
      guarda(res);
      if (res.erro_voltar) fail(new Error(`Não voltou: ${res.erro_voltar}`)); else toast("De volta nos outros módulos");
    } catch (e) { fail(e); }
  };
  dlg.addEventListener("click", async (e) => {
    if (e.target.closest("[data-x]")) return void requestClose(entry);
    if (!e.target.closest("[data-ok]")) return;
    markBusy(ok, html`<span class="spin"></span>Parando`);
    try {
      const era = (v.soldParou || []).length, res = await API.post(`api/sold/${encodeURIComponent(id)}/parar`, { ids: quais() });
      finalizeThen(entry, () => {
        guarda(res);
        const n = (res.sold.soldParou || []).length - era;
        if (res.erro_parar) fail(new Error(`${res.parou ? `${pararam(res.parou)}. ` : ""}Não parou: ${res.erro_parar}`));
        else toast(pararam(res.parou), n > 0 ? { action: "Desfazer", onAction: () => volta(n) } : {});
      });
    } catch (er) { err.hidden = false; err.textContent = er.message; clearBusy(ok); paintLabel(0); }
  });
}
export function openVendido(it) {
  const chip = (name, value, label, on = false, icone = "") => html`<label class="chip" ?data-outra=${value === "outra"}><input type="radio" name="${name}" value="${value}" .checked=${live(!!on)}>${icone ? html`${ic(icone, "sm")}<span ?data-outra-l=${value === "outra"}>${label}</span>` : label}</label>`;
  const hojeIso = diaMais(0), ontemIso = diaMais(-1);
  const antes = { veiculos: "Comunique a venda no Detran. Sem isso, as multas podem vir para você.", eletronicos: "Saia das contas do aparelho e apague os dados." }[it.cat];
  const entry = openDialog({
    cls: "modal narrow", label: "Vendido",
    html: html`<div class="dlg"><div class="dlg-h"><h2>${dlgT("check", "Vendido")}</h2><button class="btn ghost icon" data-x tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
        <form class="dlg-b" data-vd><div class="form">
          <p class="help">${it.name} sai do inventário e fica em Vendas › Vendidos.</p>
          <div class="field"><label for="vd-valor">Valor da venda</label><div class="money"><input id="vd-valor" class="input" name="valor" aria-required="true" inputmode="decimal" .value=${valorVivo(moneyInput((it.sale || {}).price))} autocomplete="off"></div></div>
          <div class="field"><span class="lbl" id="vd-dia-l">Quando</span><div class="chips grid" role="radiogroup" aria-labelledby="vd-dia-l">${chip("vd-dia", hojeIso, "Hoje", true, "sun")}${chip("vd-dia", ontemIso, "Ontem", false, "history")}${chip("vd-dia", "outra", "Outra data", false, "calendar")}</div>
            <div data-vd-cal hidden></div></div>
          ${S.gerenciaRecebe ? html`<div class="field" data-f="receber"><span class="lbl" id="vd-rec-l">Lançar o recebimento no GerencIA?</span>
            <div class="chips grid" role="radiogroup" aria-labelledby="vd-rec-l">${chip("vd-rec", "sim", "Lançar", false, "wallet")}${chip("vd-rec", "nao", "Não lançar", false, "close")}</div></div>`
          : (S.motivos || {}).receber ? html`<p class="help motivo" data-slot="vd-rec-motivo">${S.motivos.receber}</p>` : ""}
          ${vendaOn() ? html`<div class="field dobravel" data-f="ficou" data-val-fixo="Nada"><span class="lbl">${oti("ban")}O que parar nos outros módulos?</span><div data-slot="ficou"></div></div>
          ${antes ? html`<div class="field dobravel" data-f="antes"><span class="lbl">${oti("alert")}Antes de entregar</span><p class="help">${antes}</p></div>` : ""}` : ""}
          <div class="formerr" data-err hidden></div>
        </div></form>
        <div class="dlg-f"><button class="btn primary" data-ok>${ic("check")}Vendido</button></div></div>`,
  });
  const dlg = entry.dlg, form = $("[data-vd]", dlg), err = $("[data-err]", dlg);
  const val = (name) => (form.querySelector(`input[name="${name}"]:checked`) || {}).value || "";
  // A Outra data abre o mês no visual do app, como o Prazo da Nova tarefa (o calHtml); escolhido o dia, ele fica no botão e o mês fecha. Até amanhã,
  // como o servidor
  const cal = calendario($("[data-vd-cal]", dlg), { ate: diaMais(1), aoEscolher: (d) => { $("[data-outra-l]", dlg).textContent = dataCurta(d); err.hidden = true; } });
  dlg.addEventListener("change", (e) => { if (e.target.name === "vd-dia") { if (e.target.value === "outra") cal.abrir(); else cal.fechar(); } err.hidden = true; });
  // o aviso sai enquanto a pessoa escreve o valor: no celular, sair do campo (o change) no toque numa data encolhia a janela
  // (presa embaixo) e o toque caía fora da data
  form.valor.addEventListener("input", () => { err.hidden = true; });
  $("[data-outra]", dlg).addEventListener("click", (e) => { if (e.target.matches("input") && e.target.checked && !cal.aberto && cal.valor) cal.abrir(); });
  cursorNo(form.valor);
  let busy = false;
  const ok = $("[data-ok]", dlg), quais = vendaOn() ? listaFicou($('[data-slot="ficou"]', dlg), it.id, (n) => { $('[data-f="ficou"]', dlg).dataset.valFixo = n ? plural(n, "marcado", "marcados") : "Nada"; valoresCampos(dlg); }) : () => [];
  const go = async () => {
    if (busy) return;
    const erro = (m, campo) => { err.hidden = false; err.textContent = m; if (campo) recusar(campo); };
    if (!form.valor.value.trim()) return erro("Coloque o valor da venda.", form.valor);
    const dia = val("vd-dia") === "outra" ? cal.valor : val("vd-dia");
    if (!dia) { cal.abrir(); return erro("Escolha a data."); }
    const rec = val("vd-rec");
    if (S.gerenciaRecebe && !rec) return erro("Escolha se o recebimento vai para o GerencIA.");
    const parar = quais();
    busy = true;
    if (parar.length) { markBusy(ok, html`<span class="spin"></span>Parando nos outros módulos`); }
    try {
      const res = await API.post(`api/items/${encodeURIComponent(it.id)}/sell`, { value: form.valor.value.trim(), date: dia, receber: rec === "sim", ...(parar.length ? { parar } : {}) });
      setRev(res.rev); removeItem(it.id); S.sold = (S.sold || []).filter((x) => x.id !== res.sold.id).concat([res.sold]); derive();
      finalizeThen(entry, () => {
        if (sheet && sheet.itemId === it.id) requestClose(sheet, { force: true });
        refreshAll();
        const falhas = [res.erro_gerencia && `O recebimento não foi para o GerencIA: ${res.erro_gerencia}`, res.erro_parar && `Não parou: ${res.erro_parar}`].filter(Boolean);
        if (falhas.length) fail(new Error(`Vendido. ${falhas.join(" ")}`));
        else toast(["Vendido", res.recebido && "O recebimento foi para o GerencIA", res.parou && pararam(res.parou)].filter(Boolean).join(". ") + (res.recebido || res.parou ? "." : ""),
          { action: "Desfazer", onAction: () => desfazerVenda(res.sold.id) });
      });
    } catch (e) { erro(e.message); }
    finally { busy = false; clearBusy(ok); }
  };
  form.addEventListener("submit", (e) => { e.preventDefault(); go(); });
  guardaCampos(entry); // «Salvar as mudanças?»
  dlg.addEventListener("click", (e) => { if (e.target.closest("[data-x]")) requestClose(entry); if (e.target.closest("[data-ok]")) go(); });
}
export async function desfazerVenda(id) {
  const v = (S.sold || []).find((x) => x.id === id);
  if (v && (v.soldParou || []).length) toast("Trazendo de volta…");
  try {
    const res = await API.post(`api/sold/${encodeURIComponent(id)}/restore`, {});
    setRev(res.rev); S.sold = (S.sold || []).filter((x) => x.id !== id); upsertItem(res.item); derive(); refreshAll();
    if (res.erro_voltar) return void fail(new Error(`De volta ao inventário. Nos outros módulos, não voltou: ${res.erro_voltar}`));
    const tudo = [res.voltaram && "O que tinha parado nos outros módulos também voltou", v && v.soldReceived && "O recebimento continua no GerencIA"].filter(Boolean);
    toast(["De volta ao inventário", ...tudo].join(". ") + (tudo.length ? "." : ""));
  } catch (e) { fail(e); }
}
export async function receberVenda(id) {
  try {
    const res = await API.post(`api/sold/${encodeURIComponent(id)}/receber`, {});
    setRev(res.rev); S.sold = (S.sold || []).map((x) => (x.id === id ? res.sold : x)); refreshAll();
    toast("Recebimento lançado no GerencIA");
  } catch (e) { fail(e); }
}
export async function apagarVendido(id) {
  const v = (S.sold || []).find((x) => x.id === id);
  if (!v) return;
  const ok = await confirmBox({ title: "Apagar dos vendidos?", body: html`<b>${v.name}</b> sai dos vendidos. Dá para trazer de volta por 30 dias, em Configurações › Dados.`, ok: "Apagar", danger: true });
  if (!ok) return;
  try {
    const res = await API.del(`api/sold/${encodeURIComponent(id)}`);
    setRev(res.rev); S.sold = (S.sold || []).filter((x) => x.id !== id); refreshAll();
    toast("Apagado dos vendidos");
  } catch (e) { fail(e); }
}
