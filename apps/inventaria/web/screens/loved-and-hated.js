/* Amados e odiados. */
import { API } from "../api/server.js";
import { storeFields, enableForm, openDialog, requestClose } from "../components/dialog.js";
import { dlgT, itemRow } from "../components/item-row.js";
import { searchField, fold } from "../components/search-box.js";
import { fail, toast } from "../components/toast.js";
import { finalizeThen } from "../components/viewer.js";
import { LOVED_TABS, CCAT, CCATS, TASTE_NAME, viewLovedOnes, tasteOf } from "../core/constants.js";
import { refreshAll } from "../core/render.js";
import { base } from "../core/router.js";
import { JAN, dialogAdded } from "../core/add-window.js";
import { D, S, aiOn, shortDate, derive, setRev, upsertItem } from "../core/state.js";
import { catColor } from "../helpers/colors.js";
import { $, $$, LS, cursorNo, ic, int, plural } from "../helpers/format.js";
import { draw, html, chunks, valorVivo } from "../shared/lit.js";
import { refuse } from "../shared/refuse-field.js";
import { foldGroups, groupMarkup } from "./goods.js";
import { emptyMark } from "./home.js";
import { NAME, TEXT } from "../shared/text-sizes.js";

// -- Substituir e Arquivar (os consumíveis). o antigo vai para os arquivados (o parecer fica guardado) e pode voltar, substituindo o que
// estiver em uso.
export function fileHtml(it) {
  const bt = (act, iconName, txt, cls = "") => html`<button type="button" class="btn${cls}" data-act="${act}" data-id="${it.id}">${ic(iconName)}${txt}</button>`;
  if (it.archived) {
    const nv = it.replacedBy ? D.itemById.get(it.replacedBy) : null;
    return html`<h3 class="inews-h">${ic("archive")}Arquivado</h3>
        <p class="sale-l" data-slot="arq-l"><b>Desde ${shortDate(it.archived)}</b>${nv ? html` · no lugar: <a href="#/i/${encodeURIComponent(nv.id)}">${nv.name}</a>` : ""}</p>
        <div class="sale-b">${bt("item-reativar", "archive-restore", "Voltar a usar", " primary")}</div>`;
  }
  return html`<h3 class="inews-h">${ic("swap")}Trocar de produto</h3>
      <div class="sale-b">${bt("item-substituir", "swap", "Substituir")}${bt("item-arquivar", "archive", "Arquivar")}</div>`;
}
// -- o Amei e o Odiei. Na ficha, Vocês gostaram?, os dois botões (um toque marca e pergunta o porquê; o marcado, outro toque tira) e o
// porquê, com quem marcou e quando; na linha, o coração. Tudo com o Desfazer.
export function tasteHtml(it) {
  const g = tasteOf(it);
  const bt = (v, iconName) => html`<button type="button" class="btn taste-b ${v}" data-act="item-gosto" data-v="${v}" data-id="${it.id}" aria-pressed="${!!(g && g.v === v)}">${ic(iconName)}${TASTE_NAME[v]}</button>`;
  const who = g ? [g.by, g.at ? shortDate(g.at) : ""].filter(Boolean).join(", ") : "";
  return html`<h3 class="inews-h">${ic("heart")}Vocês gostaram?</h3>
      <div class="sale-b taste-bs">${bt("amei", "heart")}${bt("odiei", "thumbs-down")}</div>
      ${g ? html`<p class="sale-l taste-l" data-slot="gosto-l">${g.por ? html`<b>Por quê:</b> ${g.por}` : "Sem o porquê."}${who ? html`<small> · ${who}</small>` : ""}</p>
      <div class="sale-b"><button type="button" class="btn" data-act="gosto-por" data-id="${it.id}">${ic("edit")}${g.por ? "Mudar o porquê" : "Escrever o porquê"}</button></div>` : ""}`;
}
// o Desfazer volta o gosto de antes (com o porquê, o quando e o quem) ou tira
function undoTaste(it, before, msg) {
  toast(msg, { action: "Desfazer", onAction: async () => {
    try {
      const r = await API.post(`api/items/${encodeURIComponent(it.id)}/gosto`, before ? { gosto: before.v, porque: before.por || "", at: before.at, by: before.by } : { gosto: "" });
      setRev(r.rev); upsertItem(r.item); derive(); refreshAll();
    } catch (e) { fail(e); }
  } });
}
export async function changeTaste(it, v, { perguntar: ask = false, aviso: notice = "" } = {}) {
  const before = tasteOf(it) ? { ...it.gosto } : null;
  const msg = notice || (v ? (v === "amei" ? "Amado" : "Odiado: o EconomIA não sugere mais") : before && before.v === "amei" ? "Sem o Amei" : "Sem o Odiei");
  try {
    const res = await API.post(`api/items/${encodeURIComponent(it.id)}/gosto`, { gosto: v });
    setRev(res.rev); upsertItem(res.item); derive(); refreshAll();
    // da ficha, marcado, pergunta o porquê; o aviso com o Desfazer vem quando a janela fecha (aberto junto, cobria o campo)
    if (ask && v) openWhy(res.item, () => undoTaste(it, before, msg));
    else undoTaste(it, before, msg);
  } catch (e) { fail(e); }
}
export function openWhy(it, end = null) {
  const g = tasteOf(it);
  if (!g) return;
  const before = { ...g };
  let wasSaved = false;
  const iLoved = g.v === "amei", title = iLoved ? "Por que vocês amam?" : "Por que vocês odeiam?";
  const entry = openDialog({
    cls: "modal narrow", label: title, onClose: () => { if (!wasSaved && end) end(); },
    html: html`<div class="dlg"><div class="dlg-h"><h2>${dlgT(iLoved ? "heart" : "thumbs-down", title)}</h2><button class="btn ghost icon" data-x tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
        <form class="dlg-b" data-gp><div class="form">
          <p class="help taste-name">${it.name}</p>
          <div class="field"><label for="gp-por">Por quê</label><textarea id="gp-por" class="input grow" rows="2" name="por" maxlength="${TEXT}" autocomplete="off"
            placeholder="${iLoved ? "Ex.: não resseca a pele, cheiro suave, rende bem" : "Ex.: cheiro forte demais, acaba rápido"}" .value=${valorVivo(g.por || "")}></textarea></div>
          <div class="formerr" data-err hidden></div>
        </div></form>
        <div class="dlg-f"><button class="btn primary" data-ok>${ic("check")}Salvar</button></div></div>`,
  });
  const form = $("[data-gp]", entry.dlg), err = $("[data-err]", entry.dlg);
  const go = async () => {
    try {
      const res = await API.post(`api/items/${encodeURIComponent(it.id)}/gosto`, { gosto: g.v, porque: form.por.value.trim() });
      setRev(res.rev); upsertItem(res.item); derive();
      wasSaved = true;
      finalizeThen(entry, () => { refreshAll(); if (end) end(); else undoTaste(it, before, "Porquê guardado"); });
    } catch (e) { err.hidden = false; err.textContent = e.message; }
  };
  enableForm(entry, form, go);
}
// Mais › Amados e odiados. Os consumíveis amados (ou, no seletor, os odiados), também os arquivados, por categoria, cada um com o porquê; nos
// Odiados, também as marcas e os produtos odiados (fora do inventário), com o Odiar marca ou produto
export function viewLoved() {
  const allItems = D.consItems.concat(D.arqItems || []).filter((it) => tasteOf(it));
  const disliked = S.odiados || [];
  const loved = S.amados || []; // As marcas e os produtos amados no Escolher a marca do EconomIA
  if (!allItems.length && !disliked.length && !loved.length) {
    return html`<div class="mscreen"><div class="empty">${emptyMark()}<h2>Nada amado nem odiado ainda</h2>
        <p>Toque no coração de um consumível, ou em Amei e Odiei na ficha, e escreva o porquê. Uma marca ou um produto que vocês odeiam o EconomIA nunca sugere.</p>
        <div class="acts"><a class="btn" href="#/consumiveis">${ic("drop")}Ver os consumíveis</a><button type="button" class="btn new-button" data-act="odiar-nova">${ic("thumbs-down")}Odiar marca ou produto</button></div></div></div>`;
  }
  const n = (k) => allItems.filter((it) => tasteOf(it).v === k).length + (k === "odiei" ? disliked.length : loved.length);
  const v = viewLovedOnes();
  const itemList = allItems.filter((it) => tasteOf(it).v === v);
  const byName = (a, b) => a.name.localeCompare(b.name, "pt-BR");
  const groups = CCATS.map(([k, name]) => [`c:${k}`, name, itemList.filter((it) => (CCAT[it.cat] ? it.cat : "c-outros") === k)]).filter((x) => x[2].length);
  // A barra de abas das Configurações (.more-tabs, role tab), não as escolhas em botões
  const tabs = chunks(LOVED_TABS.map(([k, t, i]) =>
    html`<button type="button" role="tab" id="taste-tab-${k}" aria-controls="taste-tab-panel" aria-selected="${k === v}" tabindex="${k === v ? 0 : -1}" data-act="amados-ver" data-v="${k}" data-tab="${k}">${ic(i, "sm")}<span>${t} (${int(n(k))})</span></button>`));
  // Marcas e Produtos, cada um com o ícone, a contagem e o fechado dele. Nos Odiados, os dois sempre, com a frase de vazio e sem o botão; nos Amados
  // (os do EconomIA e o Amar), só o que tem algum
  const brands = brandCards(v === "odiei" ? disliked : loved, v);
  return html`<div class="mscreen amados">
      <div class="more-anchor" aria-hidden="true"></div>
      ${searchField("amados", "Procurar", foldGroups(".mscreen.amados"))}
      <div class="tabs-wrap"><div class="more-tabs loved-tabs" role="tablist" aria-label="Gostos">${tabs}</div></div>
      <div class="more-panel" id="taste-tab-panel" role="tabpanel" aria-labelledby="taste-tab-${v}">
      ${/* A conta da aba (com as marcas e os produtos); a de cada tipo, no cartão dele */ n(v) ? html`<div class="ssum"><span class="ssum-n">${v === "odiei" ? plural(n(v), "odiado", "odiados") : plural(n(v), "amado", "amados")}</span></div>`
      // Só mostra frase de vazio quando não há consumível nem marca/produto na aba
      : (!brands ? html`<div class="ssum taste-tab-nothing"><span class="ssum-n">${v === "amei" ? "Nenhum item amado ainda." : "Nenhum item odiado."}</span></div>` : "")}
      ${groups.map(([key, name, its]) => groupMarkup("amados-fechados", key, name, "drop", plural(its.length, "consumível", "consumíveis"),
      html`<ul class="ilist">${its.sort(byName).map((it) => itemRow(it, { mode: "gosto" }))}</ul>`, "", catColor(key.slice(2))))}
      ${brands}
    </div></div>`;
}
const DISLIKED_KIND = { marca: ["Marca", "tag"], produto: ["Produto", "package"] };
// Os cartões Marcas e Produtos de uma aba (v: "amei" ou "odiei"); as chaves do fechado: marcas e produtos nos Odiados, marcas-amadas e
// produtos-amados nos Amados
const BRAND_CARDS = [["marca", "Marcas", ["amada", "amadas"], ["odiada", "odiadas"], "Nenhuma marca odiada."],
  ["produto", "Produtos", ["amado", "amados"], ["odiado", "odiados"], "Nenhum produto odiado."]];
function brandCards(itemList, v) {
  migrateClosed();
  const hates = v === "odiei";
  return chunks(BRAND_CARDS.map(([kind, title, am, od]) => {
    const os = itemList.filter((o) => (DISLIKED_KIND[o.tipo] ? o.tipo : "marca") === kind).toSorted((a, b) => a.nome.localeCompare(b.nome, "pt-BR"));
    // Só mostra Marcas e Produtos quando tiver algum, igual nos Amados
    if (!os.length) return "";
    const [one, several] = hates ? od : am, key = `${kind}s${hates ? "" : kind === "marca" ? "-amadas" : "-amados"}`;
    return groupMarkup("amados-fechados", key, title, DISLIKED_KIND[kind][1], plural(os.length, one, several),
      html`<ul class="ilist odlist">${os.map((o) => dislikedRow(o, hates ? "odiados" : "amados"))}</ul>`);
  }));
}
// o fechado de antes (um cartão Marcas e produtos: «marcas» e «marcas-amadas») fecha os dois cartões de agora
function migrateClosed() {
  if (LS.get("amados-fechados-2", false)) return;
  const s = new Set(LS.get("amados-fechados", []));
  if (s.has("marcas")) s.add("produtos");
  if (s.has("marcas-amadas")) s.add("produtos-amados");
  LS.set("amados-fechados", [...s]);
  LS.set("amados-fechados-2", true);
}
// A mesma linha para os amados de fora do inventário (lista "amados"); «pelo EconomIA» quando veio de lá. Sem o tipo (o título do cartão
// diz); sem o EconomIA nem o porquê, só o nome
function dislikedRow(o, itemList = "odiados") {
  const iconName = (DISLIKED_KIND[o.tipo] || DISLIKED_KIND.marca)[1];
  const meta = [o.by === "EconomIA" ? "pelo EconomIA" : "", o.por ? o.por : ""].filter(Boolean).join(" · ");
  return html`<li class="hated-li"><span class="hated-ic" aria-hidden="true">${ic(iconName)}</span>
      <span class="hated-b"><b class="hated-n">${o.nome}</b>${meta ? html`<span class="hated-m">${meta}</span>` : ""}</span>
      <div class="iacts"><button type="button" class="btn icon" data-act="odiado-editar" data-in-list="${itemList}" data-id="${o.id}" aria-label="Editar ${o.nome}" title="Editar">${ic("edit")}</button>
        <button type="button" class="btn icon hated-remove" data-act="odiado-tirar" data-in-list="${itemList}" data-id="${o.id}" tabindex="-1" aria-label="Tirar ${o.nome} dos ${itemList}" title="Tirar dos ${itemList}">${ic("trash")}</button></div></li>`;
}
// o Desfazer: o que saiu volta com o mesmo id, o porquê, o quando e o quem; o que mudou só o porquê volta ao de antes
async function restoreDisliked(o, itemList = "odiados") {
  try {
    const r = await API.post(`api/${itemList}`, { id: o.id, tipo: o.tipo, nome: o.nome, porque: o.por || "", at: o.at, by: o.by });
    const v = r.odiado || r.amado;
    setRev(r.rev); S[itemList] = (S[itemList] || []).filter((x) => x.id !== v.id).concat([v]); refreshAll();
  } catch (e) { fail(e); }
}
export async function removeDisliked(id, itemList = "odiados") {
  const o = (S[itemList] || []).find((x) => x.id === id);
  if (!o) return;
  try {
    const r = await API.del(`api/${itemList}/${encodeURIComponent(id)}`);
    setRev(r.rev); S[itemList] = (S[itemList] || []).filter((x) => x.id !== id); refreshAll();
    toast(`${o.nome} saiu dos ${itemList}`, { action: "Desfazer", onAction: () => restoreDisliked(o, itemList) });
  } catch (e) { fail(e); }
}
// O lápis muda o mesmo registro (o id e o «pelo EconomIA» ficam), que com o outro gosto passa para a outra aba; o Desfazer é o mesmo caminho com o
// de antes. de: a lista em que ele está; corpo: {lista, tipo, nome, porque}
async function changeDisliked(id, src, body) {
  const r = await API.put(`api/${src}/${encodeURIComponent(id)}`, body), v = r.odiado || r.amado;
  setRev(r.rev);
  S[src] = (S[src] || []).filter((x) => x.id !== id);
  S[body.lista] = (S[body.lista] || []).concat([v]);
  if (base.name === "amados") LS.set("amados-ver", body.lista === "amados" ? "amei" : "odiei");
  return v;
}
// A mesma janela para os amados (lista "amados"): Amar marca ou produto, com o coração, pelo POST /api/amados; o EconomIA mostra no Escolher a
// marca: o Gosto (Amei ou Odiei) vem antes do Tipo; a lista de entrada é só a escolha de início
const DISLIKED_TXT = {
  amados: { titulo: "Amar marca ou produto", ic: "heart", help: "O EconomIA mostra primeiro, com o coração, ao escolher a marca.", por: "Ex.: rende muito, cheiro bom" },
  odiados: { titulo: "Odiar marca ou produto", ic: "thumbs-down", get help() { return `O EconomIA nunca sugere uma oferta com ela${aiOn() ? ", e a IA também não" : ""}.`; }, por: "Ex.: cheiro forte demais, acaba rápido" },
};
// Ed, a marca ou o produto do lápis: a mesma janela já preenchida, com o Salvar
export function openDislike(itemList = "odiados", ed = null) {
  const src = itemList, example = () => (kind === "marca" ? "Ex.: Rex" : "Ex.: Sabão Rex 1 kg");
  let love = itemList === "amados";
  let kind = ed ? ed.tipo : "marca";
  const title = ed ? "Editar gosto" : DISLIKED_TXT[itemList].titulo;
  const entry = openDialog({
    cls: "modal narrow", label: title,
    html: html`<div class="dlg"><div class="dlg-h"><h2>${dlgT(love ? "heart" : "thumbs-down", title)}</h2><button class="btn ghost icon" data-x tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
        <form class="dlg-b" data-od><div class="form">
          ${/* O Nome antes; o que a escolha faz, dentro do Gosto */ ""}
          <div class="field" data-no-fold><label for="hated-name">Nome</label><input id="hated-name" class="input" name="nome" maxlength="${NAME}" autocomplete="off" aria-required="true" placeholder="${example()}" value="${ed ? ed.nome : ""}"></div>
          <div class="field" data-f="gosto"><span class="lbl" id="hated-taste-l">Gosto</span><div class="seg grouping-seg hated-taste" role="group" aria-labelledby="hated-taste-l" style="--n:2">
            <button type="button" data-od-gosto="amados" aria-pressed="${love}">${ic("heart", "sm")}Amei</button><button type="button" data-od-gosto="odiados" aria-pressed="${!love}">${ic("thumbs-down", "sm")}Odiei</button></div>
            <p class="help" data-od-help>${DISLIKED_TXT[itemList].help}</p></div>
          <div class="field" data-f="tipo"><span class="lbl" id="hated-kind-l">Tipo</span><div class="seg grouping-seg hated-kind" role="group" aria-labelledby="hated-kind-l" style="--n:2">
            ${Object.entries(DISLIKED_KIND).map(([k, [t, i]]) => html`<button type="button" data-od-tipo="${k}" aria-pressed="${k === kind}">${ic(i, "sm")}${t}</button>`)}</div></div>
          <div class="field" data-f="por"><label for="od-por">Por quê</label><textarea id="od-por" class="input grow" rows="2" name="por" maxlength="${TEXT}" autocomplete="off" placeholder="${DISLIKED_TXT[itemList].por}" .value=${valorVivo((ed && ed.por) || "")}></textarea></div>
          <div class="formerr" data-err hidden></div>
        </div></form>
        ${ed ? html`<div class="dlg-f"><button class="btn primary" data-ok>${ic("check")}Salvar</button></div>`
        : html`<div class="dlg-f"><button type="button" class="btn other" data-outro>${ic("plus")}Adicionar e abrir outro</button><button class="btn primary" data-ok>${ic("plus")}Adicionar</button></div>`}</div>`,
  });
  const form = $("[data-od]", entry.dlg), err = $("[data-err]", entry.dlg);
  cursorNo(form.nome); // No computador, o cursor no Nome (no celular, o foco do app não vale)
  const wasDone = (name) => (love ? `${name}: amado` : `${name}: odiado. O EconomIA não sugere mais.`);
  const save = async (name, why) => {
    if (itemList === src && kind === ed.tipo && name === ed.nome && why === (ed.por || "")) { requestClose(entry, { force: true }); return; }
    const o = await changeDisliked(ed.id, src, { lista: itemList, tipo: kind, nome: name, porque: why });
    finalizeThen(entry, () => {
      refreshAll();
      toast(itemList !== src ? wasDone(o.nome) : kind === "marca" ? "Marca salva" : "Produto salvo", { action: "Desfazer", onAction: async () => {
        try { await changeDisliked(o.id, itemList, { lista: src, tipo: ed.tipo, nome: ed.nome, porque: ed.por || "" }); refreshAll(); } catch (e) { fail(e); }
      } });
    });
  };
  // O outro odeia e deixa a janela limpa, com o mesmo tipo (marca ou produto)
  const go = async (other = false) => {
    const name = form.nome.value.trim();
    if (!name) { err.hidden = false; err.textContent = "Escreva o nome da marca ou do produto."; refuse(form.nome); return; }
    const before = (S[itemList] || []).find((x) => x.tipo === kind && fold(x.nome) === fold(name));
    try {
      if (ed) { await save(name, form.por.value.trim()); return; }
      const r = await API.post(`api/${itemList}`, { tipo: kind, nome: name, porque: form.por.value.trim() });
      const o = r.odiado || r.amado;
      setRev(r.rev); S[itemList] = (S[itemList] || []).filter((x) => x.id !== o.id).concat([o]);
      if (other) {
        refreshAll();
        form.nome.value = ""; form.por.value = ""; err.hidden = true;
        dialogAdded(o.nome); // Na janela do CorrerIA, o adicionado
        toast("Adicionado. Pode adicionar o próximo.");
        return;
      }
      JAN.salvo = o.nome;
      finalizeThen(entry, () => {
        const tab = love ? "amei" : "odiei";
        if (viewLovedOnes() !== tab && base.name === "amados") LS.set("amados-ver", tab);
        refreshAll();
        toast(wasDone(o.nome), { action: "Desfazer", onAction: () => (before ? restoreDisliked(before, itemList) : removeDisliked(o.id, itemList)) });
      });
    } catch (e) { err.hidden = false; err.textContent = e.message; }
  };
  form.addEventListener("submit", (e) => { e.preventDefault(); go(); });
  form.nome.addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.isComposing && e.keyCode !== 229) { e.preventDefault(); go(); } });
  storeFields(entry);
  entry.dlg.addEventListener("click", (e) => {
    const gb = e.target.closest("[data-od-gosto]");
    if (gb && gb.dataset.odGosto !== itemList) {
      itemList = gb.dataset.odGosto; love = itemList === "amados";
      const t = DISLIKED_TXT[itemList];
      $$("[data-od-gosto]", entry.dlg).forEach((x) => x.setAttribute("aria-pressed", String(x === gb)));
      draw(dlgT(t.ic, ed ? title : t.titulo), $(".dlg-h h2", entry.dlg));
      entry.dlg.setAttribute("aria-label", ed ? title : t.titulo);
      $("[data-od-help]", entry.dlg).textContent = t.help;
      form.por.placeholder = t.por;
    }
    const tb = e.target.closest("[data-od-tipo]");
    if (tb) {
      kind = tb.dataset.odTipo;
      $$("[data-od-tipo]", entry.dlg).forEach((x) => x.setAttribute("aria-pressed", String(x === tb)));
      form.nome.placeholder = example();
    }
    if (e.target.closest("[data-x]")) requestClose(entry);
    if (e.target.closest("[data-ok]")) go();
    if (e.target.closest("[data-outro]")) go(true);
  });
}
