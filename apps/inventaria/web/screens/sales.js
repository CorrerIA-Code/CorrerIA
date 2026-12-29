/* As Vendas: pôr à venda e os aparelhos. */
import { API, naoVeio } from "../api/server.js";
import { diaMais } from "../components/calendar.js";
import { guardaCampos, guardaPor, openDialog, requestClose } from "../components/dialog.js";
import { vendaOn } from "../components/fields.js";
import { dlgT, itemRow, oti } from "../components/item-row.js";
import { comDesfazer, desmarcaTodos, poeItens } from "../components/save-items.js";
import { buscaNada, campoBusca, dobra, procurar, temTudo } from "../components/search-box.js";
import { selBarra } from "../components/selection.js";
import { fail, toast } from "../components/toast.js";
import { finalizeThen } from "../components/viewer.js";
import { CAT, CATS } from "../core/constants.js";
import { refreshAll } from "../core/render.js";
import { D, S, aiOn, anxOn, dataCurta, derive, isArea, isBens, isCons, removeItem, serpMercOn, setRev, upsertItem, vl } from "../core/state.js";
import { corCat, corRoom, pontoRoom, roomPk } from "../helpers/colors.js";
import { $, $$, LS, ic, icTxt, int, money, moneyInput, numTxt, plural } from "../helpers/format.js";
import { attrs, desenhar, emTexto, html, live, pedacos, valorVivo } from "../shared/lit.js";
import { aVenda, agruparHtml, dobrarGrupos, grupoHtml } from "./goods.js";
import { emptyMark } from "./home.js";
import { SEL, SEL_TELA } from "./search.js";

export function vendaHtml(it) {
  const s = it.sale, bt = (act, icone, txt, cls = "") => html`<button type="button" class="btn${cls}" data-act="${act}" data-id="${it.id}">${ic(icone)}${txt}</button>`;
  return html`<h3 class="inews-h">${ic("tag")}Venda</h3>
      ${s ? html`<p class="venda-l" data-slot="venda-l"><b>À venda</b>${s.price ? ` · pedindo ${emTexto(money(s.price))}` : ""}${s.note ? ` · ${emTexto(s.note)}` : ""}</p>` : ""}
      <div class="venda-b">${s ? pedacos([bt("venda-vendido", "check", "Vendido", " primary"), bt("venda-por", "tag", "Alterar venda"), bt("venda-tirar", "close", "Tirar da venda")])
      : pedacos([bt("venda-por", "tag", "Pôr à venda"), bt("venda-vendido", "check", "Vendido")])}</div>`;
}
export function viewVendas() {
  const its = aVenda().sort((a, b) => String((b.sale || {}).at || "").localeCompare(String((a.sale || {}).at || "")));
  const vendidos = (S.sold || []).toSorted((a, b) => String(b.soldAt || "").localeCompare(String(a.soldAt || "")) || String(b.soldTs || "").localeCompare(String(a.soldTs || "")));
  if (!its.length && !vendidos.length) {
    // Com a lista vazia, o Pôr à venda (o + também)
    return html`<div class="mscreen"><div class="empty">${emptyMark()}<h2>Nada à venda</h2><p>Escolha um item da casa ou um bem.</p>
        <div class="acts"><button type="button" class="btn" data-act="venda-escolher">${ic("tag")}Pôr à venda</button></div></div></div>`;
  }
  const como = LS.get("vendas-agrupar", "comodo");
  const chave = (it) => como === "cat" ? (isArea(it.room) ? "Bens" : CAT[it.cat] || "Outros") : como === "comodo" ? (D.roomById.get(it.room) || {}).name || "Outros" : "";
  const nomes = [...new Set(its.map(chave))].sort((a, b) => a.localeCompare(b, "pt-BR"));
  const pedido = its.reduce((t, i) => t + (+(i.sale || {}).price || 0), 0);
  // O Selecionar da família, como nos Consumíveis: na linha da contagem (o Fechar tudo à esquerda dele) ou segurando o dedo numa linha; em cima o X,
  // quantos e o Todos; embaixo o Alterar (o selEditVenda)
  const sel = SEL && SEL_TELA === "vendas" ? SEL : null;
  if (sel) { const ok = new Set(its.map((i) => i.id)); for (const id of [...sel]) if (!ok.has(id)) sel.delete(id); }
  const ns = sel ? sel.size : 0;
  const lista = (ls) => html`<ul class="ilist">${ls.map((it) => itemRow(it, { mode: "venda", ...(sel ? { pick: sel.has(it.id) } : { acoes: true }) }))}</ul>`;
  const linhaV = (v) => html`<li class="vend" data-vid="${v.id}"><div class="vend-t"><b>${v.name}</b>
        <span>${money(v.soldValue || 0)} · ${dataCurta(v.soldAt)}${v.soldRoom ? ` · ${emTexto(v.soldRoom)}` : ""}${v.soldReceived ? " · no GerencIA" : ""}</span></div>
      <div class="vend-b"><button type="button" class="btn sm" data-act="vendido-desfazer" data-id="${v.id}">${ic("history", "sm")}Desfazer</button>
        ${S.gerenciaRecebe && !v.soldReceived && +v.soldValue ? html`<button type="button" class="btn sm" data-act="vendido-receber" data-id="${v.id}">${ic("wallet", "sm")}Lançar no GerencIA</button>` : ""}
        ${vendaOn() && String(v.soldAt || "") >= diaMais(-30) ? html`<button type="button" class="btn sm" data-act="vendido-parar" data-id="${v.id}">${ic("ban", "sm")}Parar o resto</button>` : ""}
        ${anxOn() ? html`<button type="button" class="btn sm" data-act="vendido-anexos" data-id="${v.id}">${ic("clip", "sm")}Anexos${(v.anexos || []).length ? ` (${int(v.anexos.length)})` : ""}</button>` : ""}
        <button type="button" class="btn sm danger" data-act="vendido-apagar" data-id="${v.id}">${ic("trash", "sm")}Apagar</button></div></li>`;
  return html`<div class="mscreen vendas">
      ${campoBusca("vendas", "Procurar item", dobrarGrupos(".mscreen.vendas"))}
      ${its.length ? html`${agruparHtml("vendas-agrupar", [["comodo", "Cômodo", "rooms"], ["cat", "Categoria", "grid"], ["", "Nenhum", "sort"]], como, "vendas-agrupar")}
        ${sel ? html`<div class="ssum sel"><button type="button" class="btn ghost icon sm" data-act="sel-end" aria-label="Cancelar seleção">${ic("close")}</button>
          <span class="sel-n">${ns ? plural(ns, "selecionado", "selecionados") : "Selecionar"}</span>
          <button type="button" class="btn ghost sm" data-act="sel-all">${ic("checks", "sm")}${ns && ns === its.length ? "Nenhum" : "Todos"}</button></div>`
      : html`<div class="ssum"><span class="ssum-n">${plural(its.length, "item à venda", "itens à venda")}${pedido ? html` · <b>${money(pedido)}</b>` : ""}</span><button type="button" class="sel-go" data-act="sel-start">${ic("checks", "sm")}Selecionar</button></div>`}
        ${como ? nomes.map((n) => { const ls = its.filter((i) => chave(i) === n); const ck = como === "cat" && (CATS.find(([, v]) => v === n) || [])[0]; return grupoHtml("vendas-fechados", n, n, isBens(ls[0].room) ? "home" : como === "cat" ? "grid" : "rooms", plural(ls.length, "item", "itens"), lista(ls), "", ck ? corCat(ck) : como === "comodo" ? corRoom(ls[0].room) : ""); }) : grupoHtml("vendas-fechados", "-", "À venda", "tag", plural(its.length, "item", "itens"), lista(its))}
        ${sel ? selBarra(ns, plural(ns, "item", "itens"), "sel-tirar-venda", "close", "Tirar da venda") : ""}`
      : html`<p class="muted vendas-nada">Nada à venda agora.</p>`}
      ${vendidos.length ? html`<details class="news-out vendidos" ?open=${live(!!(document.querySelector(".vendidos[open]")))}><summary>${ic("chev", "sm")}${oti("archive")}Vendidos (${int(vendidos.length)})</summary>
        <p class="vend-soma">${money(vendidos.reduce((t, v) => t + (+v.soldValue || 0), 0))} no total</p><ul class="vend-l">${vendidos.map(linhaV)}</ul></details>` : ""}
    </div>`;
}
// Pôr à venda por Mais › Vendas (o + da barra e o botão da lista vazia): os itens da casa e os bens que não estão à venda, com a busca no alto; o
// toque abre o preço pedido e a observação, como na ficha
export function openVendaEscolher() {
  const its = D.items.concat(D.bensItems || []).filter((it, i, a) => !it.sale && !isCons(it.room) && a.findIndex((x) => x.id === it.id) === i)
    .sort((a, b) => a.name.localeCompare(b.name, "pt-BR"));
  if (!its.length) { toast("Nenhum item para pôr à venda."); return; }
  escolherItem("tag", "Pôr à venda", its, openVendaPor);
}
// A lista de itens com a busca no alto, para escolher um: o Pôr à venda e o Associar de um aparelho
function escolherItem(icone, titulo, its, aoEscolher) {
  const onde = (it) => [(D.roomById.get(it.room) || {}).name || "", vl(it) > 0 ? money(vl(it)) : ""].filter(Boolean).join(" · "); // O valor de hoje, como nas outras telas
  const entry = openDialog({
    cls: "modal", label: titulo,
    html: html`<div class="dlg"><div class="dlg-h"><h2>${dlgT(icone, titulo)}</h2><button type="button" class="btn ghost icon" data-x tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
        <div class="dlg-b">${procurar({ 'data-vq': '', 'data-input': 'venda-q' }, "Procurar item")}
          ${buscaNada("venda-q", { 'data-vq-nada': '', hidden: true })}
          <ul class="nlist venda-esc" data-resultados>${its.map((it) => html`<li data-t="${dobra(`${it.name} ${onde(it)}`)}"><button type="button" class="nrow" data-vid="${it.id}"><span class="nb"><b>${it.name}</b><span class="nm">${onde(it)}</span></span>${ic("chev", "sm")}</button></li>`)}</ul></div></div>`,
  });
  const dlg = entry.dlg, inp = $("[data-vq]", dlg), nada = $("[data-vq-nada]", dlg);
  const filtra = () => {
    const q = dobra(inp.value);
    let algum = false;
    $$(".venda-esc > li", dlg).forEach((li) => { const v = !q || temTudo(li.dataset.t, q); li.hidden = !v; if (v) algum = true; });
    nada.hidden = algum;
  };
  inp.addEventListener("input", filtra);
  dlg.addEventListener("click", (e) => {
    if (e.target.closest("[data-x]")) { requestClose(entry, { force: true }); return; }
    const b = e.target.closest("[data-vid]"), it = b && D.itemById.get(b.dataset.vid);
    if (it) finalizeThen(entry, () => aoEscolher(it));
  });
}
/* os aparelhos que o Home Assistant conhece, por cômodo, nenhum marcado. Marcar e Adicionar cria um item de cada; o Associar liga o
   aparelho a um item que já existe; no fim, os que já estão no inventário, com o Desassociar */
export async function openAparelhos() {
  const titulo = "Aparelhos do Home Assistant", SELA = new Set(), SALA = new Map(); // SALA: o cômodo escolhido para o de um cômodo que o inventário não tem
  let A = null, erro = null, indo = false;
  const entry = openDialog({
    cls: "modal", label: titulo,
    html: html`<div class="dlg"><div class="dlg-h"><h2>${dlgT("plug", titulo)}</h2><button type="button" class="btn ghost icon" data-x tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
        <div class="dlg-b"><div class="busca-linha">${procurar({ 'data-apq': '', 'data-input': 'ap-q' }, "Procurar aparelho")}${dobrarGrupos("^.dlg-b")}</div>
          ${buscaNada("ap-q", { 'data-ap-nada': '', hidden: true })}<div data-slot="ap"></div></div>
        <div class="dlg-f"><button type="button" class="btn primary" data-ok disabled>${ic("plus")}Adicionar</button></div></div>`,
    guard: guardaPor(() => SELA.size > 0, () => adicionar()),
  });
  const dlg = entry.dlg, q = $("[data-apq]", dlg), ok = $("[data-ok]", dlg), alto = $(".busca-linha", dlg), corpo = $('[data-slot="ap"]', dlg);
  const chave = (a) => a.ids[0], marca = (a) => [a.marca, a.modelo].filter(Boolean).join(" · ");
  const salaDe = (a) => (D.roomById.has(a.comodo) ? a.comodo : SALA.get(a.area) ?? (a.area ? "+" : "")); // +: um cômodo novo com o nome de lá
  const itemDe = (a) => D.pat.find((it) => (it.ha || []).some((x) => a.ids.includes(x)));
  const busca = (a, mais = "") => dobra([a.nome, a.marca, a.modelo, a.area, mais].join(" "));
  const linha = (a) => html`<li class="ia-li" data-t="${busca(a)}"><button type="button" class="irow selr" data-ap="${chave(a)}" aria-pressed="${SELA.has(chave(a))}"><span class="pk" aria-hidden="true">${ic("check", "sm")}</span>
      <span class="ib"><span class="nm">${a.nome}</span>${marca(a) ? html`<span class="meta"><span class="z">${marca(a)}</span></span>` : ""}</span></button>
      <div class="iacts"><button type="button" class="ia-b" data-ap-liga="${chave(a)}" aria-label="Associar ${a.nome} a um item">${ic("link")}<span class="ia-t">Associar</span></button></div></li>`;
  const ligada = (a, it) => html`<li class="ia-li" data-t="${busca(a, it.name)}"><div class="irow"><span class="ib"><span class="nm">${a.nome}</span>
      <span class="meta"><span class="z">${pontoRoom(it.room)}${[it.name, (D.roomById.get(it.room) || {}).name].filter(Boolean).join(" · ")}</span></span></span></div>
      <div class="iacts"><button type="button" class="ia-b" data-ap-solta="${chave(a)}" aria-label="Desassociar ${a.nome} de ${it.name}">${ic("close")}<span class="ia-t">Desassociar</span></button></div></li>`;
  const comodos = (area, as) => {
    if (!as.some((a) => SELA.has(chave(a))) || D.roomById.has(as[0].comodo)) return "";
    const v = salaDe(as[0]), bt = (id, cls, attr, ico, nome) => html`<button type="button" class="pk${v === id ? " on" : ""}${cls}" data-ap-sala="${id}" data-area="${area}" aria-pressed="${v === id}" ${attrs(attr)}>${ico}<span>${nome}</span></button>`;
    return html`<div class="field ap-comodo" data-ap-comodo><span class="lbl">${oti("rooms")}Em qual cômodo?</span><div class="pick-grid" role="group" aria-label="Em qual cômodo?">${area ? bt("+", "", null, ic("plus", "sm"), `Criar ${area}`) : ""}${
      D.rooms.map((r) => { const p = roomPk(r.id); return bt(r.id, p.cls, p.attr, p.ico, r.name); })}</div></div>`;
  };
  function pinta() {
    const novos = (A || []).filter((a) => !itemDe(a)), com = (A || []).filter(itemDe);
    for (const k of [...SELA]) if (!novos.some((a) => chave(a) === k)) SELA.delete(k);
    alto.hidden = !A || !A.length;
    ok.disabled = indo || !SELA.size;
    desenhar(indo ? html`<span class="spin"></span>Adicionando` : pedacos([ic("plus"), SELA.size ? `Adicionar ${plural(SELA.size, "item", "itens")}` : "Adicionar"]), ok);
    const n = (l) => plural(l.length, "aparelho", "aparelhos");
    desenhar(erro ? naoVeio(erro, { 'data-ap-denovo': '' }) : !A ? html`<p class="muted"><span class="spin"></span> Lendo os aparelhos…</p>`
      : !A.length ? html`<p class="muted">O Home Assistant não tem nenhum aparelho.</p>`
      : pedacos([[...new Set(novos.map((a) => a.area))].map((area) => { const as = novos.filter((a) => a.area === area);
        return grupoHtml("ap-fechados", `a:${area}`, area || "Sem cômodo no Home Assistant", "rooms", n(as), html`<ul class="ilist ap-l">${as.map(linha)}</ul>${comodos(area, as)}`); }), com.length ? grupoHtml("ap-fechados", "com", "Já no inventário", "check", n(com), html`<ul class="ilist ap-l">${com.map((a) => ligada(a, itemDe(a)))}</ul>`) : ""]), corpo);
    filtra();
  }
  function filtra() {
    const t = dobra(q.value), shut = new Set(LS.get("ap-fechados", []));
    let algum = !t;
    $$("section.zone", corpo).forEach((z) => {
      let v = 0;
      $$("li[data-t]", z).forEach((li) => { li.hidden = !!t && !temTudo(li.dataset.t, t); if (!li.hidden) v++; });
      z.hidden = !v;
      z.classList.toggle("fechada", !t && shut.has(z.dataset.zk)); // com uma busca, o grupo fechado mostra o que achou
      if (v) algum = true;
    });
    $("[data-ap-nada]", dlg).hidden = algum;
  }
  async function ler() {
    erro = null; pinta();
    try { A = (await API.get("api/aparelhos")).aparelhos || []; } catch (e) { erro = e; }
    if (document.contains(dlg)) pinta();
  }
  // grava num item o aparelho (e o que ele não tinha: a marca, o modelo e a pilha); o Desfazer volta o que era
  async function gravar(it, muda) {
    const r = await API.put(`api/items/${encodeURIComponent(it.id)}`, muda);
    setRev(r.rev); upsertItem(r.item); derive(); refreshAll();
    if (document.contains(dlg)) pinta();
  }
  async function mudar(it, muda, txt) {
    const era = { ha: it.ha || [], brand: it.brand || "", model: it.model || "", pilha: it.pilha || null };
    try { await gravar(it, muda); toast(txt, { action: "Desfazer", onAction: () => gravar(it, era).catch(fail) }); } catch (e) { fail(e); }
  }
  const associar = (a) => escolherItem("link", `Associar ${a.nome}`, D.pat.toSorted((x, y) => x.name.localeCompare(y.name, "pt-BR")), (it) => mudar(it, {
    ha: [...(it.ha || []), ...a.ids], ...(it.brand || it.model ? {} : { brand: a.marca, model: a.modelo }), ...(a.pilha && !it.pilha ? { pilha: a.pilha } : {}),
  }, `${a.nome} associado a ${it.name}`));
  async function adicionar() {
    const as = (A || []).filter((a) => SELA.has(chave(a)));
    if (indo || !as.length) return;
    const falta = as.find((a) => !salaDe(a));
    if (falta) { toast(`Escolha o cômodo de ${falta.nome}.`, { error: true }); $(`[data-ap-sala][data-area="${CSS.escape(falta.area)}"]`, dlg)?.focus(); return; }
    indo = true; pinta();
    const criados = [], novos = [];
    const desfaz = async () => {
      for (const it of novos) { setRev((await API.del(`api/items/${encodeURIComponent(it.id)}?desfazer=1`)).rev); removeItem(it.id); }
      for (const r of criados) { const v = await API.del(`api/rooms/${encodeURIComponent(r.id)}`); setRev(v.rev); S.rooms = v.rooms; }
      derive(); refreshAll();
    };
    try {
      const sala = new Map();
      for (const area of new Set(as.filter((a) => salaDe(a) === "+").map((a) => a.area))) {
        const r = await API.post("api/rooms", { name: area });
        setRev(r.rev); S.rooms = r.rooms; criados.push(r.room); sala.set(area, r.room.id);
      }
      const corpos = as.map((a) => ({ room: salaDe(a) === "+" ? sala.get(a.area) : salaDe(a), name: a.nome, brand: a.marca, model: a.modelo, cat: CAT.eletronicos ? "eletronicos" : "outros",
        ha: a.ids, pilha: a.pilha, source: "aparelhos" }));
      for (let i = 0; i < corpos.length; i += 60) {
        const r = await API.post("api/items/batch", { items: corpos.slice(i, i + 60) });
        setRev(r.rev); r.items.forEach(upsertItem); novos.push(...r.items);
      }
    } catch (e) {
      indo = false;
      await desfaz().catch(() => {}); // tudo ou nada
      fail(e);
      if (document.contains(dlg)) pinta();
      return;
    }
    derive(); SELA.clear();
    requestClose(entry, { force: true });
    refreshAll();
    toast(plural(novos.length, "item adicionado", "itens adicionados"), { action: "Desfazer", onAction: () => desfaz().catch(fail) });
  }
  q.addEventListener("input", filtra);
  dlg.addEventListener("click", (e) => {
    const de = (k) => { const b = e.target.closest(`[data-${k}]`); return b && (A || []).find((a) => chave(a) === b.getAttribute(`data-${k}`)); };
    const m = de("ap"), l = de("ap-liga"), s = de("ap-solta"), c = e.target.closest("[data-ap-sala]");
    if (e.target.closest("[data-x]")) requestClose(entry);
    else if (e.target.closest("[data-ap-denovo]")) ler();
    else if (e.target.closest("[data-ok]")) adicionar();
    else if (indo) return;
    else if (m) { if (!SELA.delete(chave(m))) SELA.add(chave(m)); pinta(); $(`[data-ap="${CSS.escape(chave(m))}"]`, dlg)?.focus({ preventScroll: true }); }
    else if (c) { SALA.set(c.dataset.area, c.dataset.apSala); pinta(); $(`[data-ap-sala="${CSS.escape(c.dataset.apSala)}"][data-area="${CSS.escape(c.dataset.area)}"]`, dlg)?.focus({ preventScroll: true }); }
    else if (l) associar(l);
    else if (s) { const it = itemDe(s); if (it) mudar(it, { ha: it.ha.filter((x) => !s.ids.includes(x)) }, `${s.nome} desassociado de ${it.name}`); }
  });
  await ler();
}
// O Percentual sobre o valor (o de cada item, o de hoje com o Valor de hoje ligado) calcula o preço pedido; com vários itens (Buscar › Selecionar ›
// Pôr à venda), cada um pelo seu valor
export const PCTS = [-30, -20, -10, 10, 20, 30];
export const pctDe = (t) => {
  const m = /^\s*([+\-−–]?)\s*(\d{1,3}(?:[.,]\d{1,2})?)\s*%?\s*$/.exec(String(t || ""));
  if (!m) return null;
  const p = parseFloat(m[2].replace(",", ".")) * (m[1] && m[1] !== "+" ? -1 : 1);
  return p > -100 && p <= 500 ? p : null;
};
export const comPct = (v, p) => Math.round(v * (1 + p / 100) * 100) / 100;
export const pctRotulo = (p) => `${p > 0 ? "+" : "−"}${numTxt(Math.abs(p))}%`;
export function openVendaPor(arg) {
  const its = (Array.isArray(arg) ? arg : [arg]).filter(Boolean);
  if (!its.length) return;
  const um = its.length === 1, it = its[0], s = um ? it.sale || {} : {}, editar = um && !!it.sale;
  const base = new Map(its.map((i) => [i.id, Math.round((vl(i) || 0) * 100) / 100]));
  const comValor = its.filter((i) => base.get(i.id) > 0).length;
  const titulo = editar ? "À venda" : um ? "Pôr à venda" : `Pôr ${plural(its.length, "item", "itens")} à venda`;
  const pctCampo = comValor ? html`<div class="field" data-f="pct"><span class="lbl" id="vp-pct-l">Percentual sobre o valor</span>
            <p class="help">${um ? `O valor do item: ${emTexto(money(base.get(it.id)))}.` : `Sobre o valor de cada um.${comValor < its.length ? ` ${plural(its.length - comValor, "item sem valor fica", "itens sem valor ficam")} sem preço.` : ""}`}</p>
            <div class="chips vp-pcts" role="radiogroup" aria-labelledby="vp-pct-l">${PCTS.map((p) => html`<label class="chip"><input type="radio" name="vp-pct" value="${p}">${icTxt("tag", pctRotulo(p))}</label>`)}</div>
            <div class="vp-outro"><input id="vp-pct" class="input" ?data-no-cursor=${um} name="pct" inputmode="text" placeholder="Outro: -15 ou 15" autocomplete="off" aria-label="Outro percentual"><span aria-hidden="true">%</span></div></div>` : "";
  const podeMerc = um && (aiOn() || serpMercOn());
  let mercJob = null, mercTimer = null, mercGen = 0;
  const entry = openDialog({
    cls: "modal narrow", label: titulo,
    html: html`<div class="dlg"><div class="dlg-h"><h2>${dlgT("tag", titulo)}</h2><button class="btn ghost icon" data-x tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
        <form class="dlg-b" data-vp><div class="form">
          ${pctCampo}
          ${"" /* O preço pedido começa no valor (a base do percentual, o de hoje com o Valor de hoje ligado); À venda (editar) mostra o gravado; sem valor, vazio */}
          ${um ? html`<div class="field"><label for="vp-preco">Preço de venda</label><div class="money"><input id="vp-preco" class="input" name="preco" inputmode="decimal" .value=${valorVivo(moneyInput(editar ? s.price : base.get(it.id)))} placeholder="Opcional" autocomplete="off"></div>${podeMerc ? html`<div class="vp-merc" data-vp-merc></div>` : ""}</div>`
          : html`<ul class="vp-lista" data-vp-lista></ul>`}
          <div class="field"><label for="vp-nota">Observação</label><textarea id="vp-nota" class="input grow" rows="1" name="nota" maxlength="200" placeholder="Opcional" autocomplete="off" .value=${valorVivo(s.note || "")}></textarea></div>
          <div class="formerr" data-err hidden></div>
        </div></form>
        <div class="dlg-f"><button class="btn primary" data-ok>${ic("check")}${editar ? "Salvar" : "Pôr à venda"}</button></div></div>`,
    onClose: () => { mercGen++; clearTimeout(mercTimer); if (mercJob) API.del(`api/mercado/${mercJob}`).catch(() => {}); mercJob = null; },
  });
  const form = $("[data-vp]", entry.dlg), err = $("[data-err]", entry.dlg);
  const mercSlot = $("[data-vp-merc]", entry.dlg);
  const pintaVpMerc = (m) => {
    if (!mercSlot) return;
    if (m && m.preco_medio) {
      const faixa = m.preco_min && m.preco_max && m.preco_min !== m.preco_max ? ` (entre ${money(m.preco_min)} e ${money(m.preco_max)})` : "";
      desenhar(html`<p class="help">Preço de mercado: <b>${money(m.preco_medio)}</b>${faixa}.</p>
          <div class="vp-merc-bts"><button type="button" class="btn" data-vp-usar="${m.preco_medio}">${ic("check")}Usar este preço</button>
            <button type="button" class="btn" data-vp-buscar>${ic("refresh")}Buscar de novo</button></div>`, mercSlot);
    } else {
      desenhar(html`<div class="vp-merc-bts"><button type="button" class="btn" data-vp-buscar>${ic("search")}Buscar preço de mercado</button></div>`, mercSlot);
    }
  };
  const erroVpMerc = (txt) => { desenhar(html`<p class="formerr">${txt}</p><div class="sec-acao"><button type="button" class="btn" data-vp-buscar>${ic("search")}Buscar preço de mercado</button></div>`, mercSlot); }; // com o Buscar, para tentar de novo
  const buscaVpMerc = async () => {
    if (!mercSlot) return;
    const my = ++mercGen;
    clearTimeout(mercTimer);
    if (mercJob) { API.del(`api/mercado/${mercJob}`).catch(() => {}); mercJob = null; }
    desenhar(html`<p class="help">Pesquisando preço de mercado…</p>`, mercSlot);
    try { mercJob = (await API.post("api/mercado", { item: it.id })).id; }
    catch (e) { if (my === mercGen) erroVpMerc(e.message); return; }
    const poll = async () => {
      if (my !== mercGen) return;
      let st;
      try { st = await API.get(`api/mercado/${mercJob}`); }
      catch (e) { if (my === mercGen) erroVpMerc(e.message); return; }
      if (my !== mercGen) return;
      if (st.stage === "busy") { mercTimer = setTimeout(poll, 1000); return; }
      API.del(`api/mercado/${mercJob}`).catch(() => {}); mercJob = null;
      if (st.stage === "error") { erroVpMerc(st.msg || "Não consegui pesquisar."); return; }
      pintaVpMerc(st.mercado || {});
    };
    poll();
  };
  if (mercSlot) {
    pintaVpMerc(null);
    API.get(`api/mercado?item=${encodeURIComponent(it.id)}`).then((r) => { if (document.contains(entry.dlg) && r && r.preco_medio) pintaVpMerc(r); }).catch(() => {});
    mercSlot.addEventListener("click", (e) => {
      const usar = e.target.closest("[data-vp-usar]");
      if (usar) {
        form.preco.value = moneyInput(+usar.dataset.vpUsar);
        $$('input[name="vp-pct"]', entry.dlg).forEach((r) => (r.checked = false));
        if (form.pct) form.pct.value = "";
        return;
      }
      if (e.target.closest("[data-vp-buscar]")) buscaVpMerc();
    });
  }
  const pct = () => { const r = $('input[name="vp-pct"]:checked', entry.dlg); return r ? +r.value : form.pct ? pctDe(form.pct.value) : null; };
  const lista = () => {
    const ul = $("[data-vp-lista]", entry.dlg);
    if (!ul) return;
    const p = pct();
    desenhar(pedacos(its.map((i) => {
      const b = base.get(i.id), preco = p != null && b > 0 ? comPct(b, p) : (i.sale || {}).price || 0;
      return html`<li><span class="vp-n">${i.name}</span><span class="vp-v">${preco ? money(preco) : "Sem preço"}</span></li>`;
    })), ul);
  };
  const aplicarPct = () => {
    const p = pct();
    if (um && p != null && base.get(it.id) > 0) form.preco.value = moneyInput(comPct(base.get(it.id), p));
    lista();
  };
  lista();
  entry.dlg.addEventListener("change", (e) => {
    if (e.target.name === "vp-pct") { if (form.pct) form.pct.value = ""; aplicarPct(); }
  });
  entry.dlg.addEventListener("input", (e) => {
    if (e.target === form.pct) { $$('input[name="vp-pct"]', entry.dlg).forEach((r) => (r.checked = false)); if (pctDe(form.pct.value) != null) aplicarPct(); else lista(); }
    else if (um && e.target === form.preco) { $$('input[name="vp-pct"]', entry.dlg).forEach((r) => (r.checked = false)); if (form.pct) form.pct.value = ""; } // o preço escrito à mão vale
  });
  const go = async () => {
    if (form.pct && form.pct.value.trim() && pctDe(form.pct.value) == null) { err.hidden = false; err.textContent = "Percentual: um número de -99 a 500, como -20 ou 20."; return; }
    const nota = form.nota.value.trim();
    try {
      if (um) {
        const res = await API.put(`api/items/${encodeURIComponent(it.id)}`, { sale: { price: form.preco.value.trim(), note: nota }, _base: it.updatedAt });
        setRev(res.rev); upsertItem(res.item); derive();
        finalizeThen(entry, () => { refreshAll(); toast(editar ? "Venda salva" : "À venda"); });
        return;
      }
      const p = pct();
      const todo = its.map((i) => ({ id: i.id, sale: { ...(p != null && base.get(i.id) > 0 ? { price: comPct(base.get(i.id), p) } : {}), ...(nota ? { note: nota } : {}) } }));
      const antes = its.map((i) => ({ id: i.id, sale: i.sale || false }));
      const feitos = await poeItens(todo);
      desmarcaTodos();
      finalizeThen(entry, () => { refreshAll(); comDesfazer(`${plural(feitos.length, "item", "itens")} à venda`, antes); });
    } catch (e) { err.hidden = false; err.textContent = e.message; }
  };
  form.addEventListener("submit", (e) => { e.preventDefault(); go(); });
  // O formulário tem dois campos de texto e o botão fora dele, então o navegador não envia sozinho; o Enter num campo de uma linha (o Preço pedido,
  // o Outro percentual) salva
  form.addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.isComposing && e.target.matches("input:not([type=radio]):not([type=checkbox])")) { e.preventDefault(); go(); } });
  guardaCampos(entry); // «Salvar as mudanças?»
  entry.dlg.addEventListener("click", (e) => { if (e.target.closest("[data-x]")) requestClose(entry); if (e.target.closest("[data-ok]")) go(); });
}
