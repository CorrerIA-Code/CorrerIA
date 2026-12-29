/* Amados e odiados. */
import { API } from "../api/server.js";
import { guardaCampos, ligaForm, openDialog, requestClose } from "../components/dialog.js";
import { dlgT, itemRow } from "../components/item-row.js";
import { campoBusca, dobra } from "../components/search-box.js";
import { fail, toast } from "../components/toast.js";
import { finalizeThen } from "../components/viewer.js";
import { AMADOS_ABAS, CCAT, CCATS, GOSTO_NOME, amadosVer, gostoDe } from "../core/constants.js";
import { refreshAll } from "../core/render.js";
import { base } from "../core/router.js";
import { JAN, janelaAdicionou } from "../core/add-window.js";
import { D, S, dataCurta, derive, setRev, upsertItem } from "../core/state.js";
import { corCat } from "../helpers/colors.js";
import { $, $$, LS, cursorNo, ic, int, plural } from "../helpers/format.js";
import { desenhar, html, pedacos, valorVivo } from "../shared/lit.js";
import { recusar } from "../shared/refuse-field.js";
import { dobrarGrupos, grupoHtml } from "./goods.js";
import { emptyMark } from "./home.js";

// -- Substituir e Arquivar (os consumíveis). o antigo vai para os arquivados (o parecer fica guardado) e pode voltar, substituindo o que
// estiver em uso.
export function arqHtml(it) {
  const bt = (act, icone, txt, cls = "") => html`<button type="button" class="btn${cls}" data-act="${act}" data-id="${it.id}">${ic(icone)}${txt}</button>`;
  if (it.archived) {
    const nv = it.replacedBy ? D.itemById.get(it.replacedBy) : null;
    return html`<h3 class="inews-h">${ic("archive")}Arquivado</h3>
        <p class="venda-l" data-slot="arq-l"><b>Desde ${dataCurta(it.archived)}</b>${nv ? html` · no lugar: <a href="#/i/${encodeURIComponent(nv.id)}">${nv.name}</a>` : ""}</p>
        <div class="venda-b">${bt("item-reativar", "archive-restore", "Voltar a usar", " primary")}</div>`;
  }
  return html`<h3 class="inews-h">${ic("swap")}Trocar de produto</h3>
      <div class="venda-b">${bt("item-substituir", "swap", "Substituir")}${bt("item-arquivar", "archive", "Arquivar")}</div>`;
}
// -- o Amei e o Odiei. Na ficha, Vocês gostaram?, os dois botões (um toque marca e pergunta o porquê; o marcado, outro toque tira) e o
// porquê, com quem marcou e quando; na linha, o coração. Tudo com o Desfazer.
export function gostoHtml(it) {
  const g = gostoDe(it);
  const bt = (v, icone) => html`<button type="button" class="btn gosto-b ${v}" data-act="item-gosto" data-v="${v}" data-id="${it.id}" aria-pressed="${!!(g && g.v === v)}">${ic(icone)}${GOSTO_NOME[v]}</button>`;
  const quem = g ? [g.by, g.at ? dataCurta(g.at) : ""].filter(Boolean).join(", ") : "";
  return html`<h3 class="inews-h">${ic("heart")}Vocês gostaram?</h3>
      <div class="venda-b gosto-bs">${bt("amei", "heart")}${bt("odiei", "thumbs-down")}</div>
      ${g ? html`<p class="venda-l gosto-l" data-slot="gosto-l">${g.por ? html`<b>Por quê:</b> ${g.por}` : "Sem o porquê."}${quem ? html`<small> · ${quem}</small>` : ""}</p>
      <div class="venda-b"><button type="button" class="btn" data-act="gosto-por" data-id="${it.id}">${ic("edit")}${g.por ? "Mudar o porquê" : "Escrever o porquê"}</button></div>` : ""}`;
}
// o Desfazer volta o gosto de antes (com o porquê, o quando e o quem) ou tira
function desfazGosto(it, antes, msg) {
  toast(msg, { action: "Desfazer", onAction: async () => {
    try {
      const r = await API.post(`api/items/${encodeURIComponent(it.id)}/gosto`, antes ? { gosto: antes.v, porque: antes.por || "", at: antes.at, by: antes.by } : { gosto: "" });
      setRev(r.rev); upsertItem(r.item); derive(); refreshAll();
    } catch (e) { fail(e); }
  } });
}
export async function mudarGosto(it, v, { perguntar = false, aviso = "" } = {}) {
  const antes = gostoDe(it) ? { ...it.gosto } : null;
  const msg = aviso || (v ? (v === "amei" ? "Amado" : "Odiado: o EconomIA não sugere mais") : antes && antes.v === "amei" ? "Sem o Amei" : "Sem o Odiei");
  try {
    const res = await API.post(`api/items/${encodeURIComponent(it.id)}/gosto`, { gosto: v });
    setRev(res.rev); upsertItem(res.item); derive(); refreshAll();
    // da ficha, marcado, pergunta o porquê; o aviso com o Desfazer vem quando a janela fecha (aberto junto, cobria o campo)
    if (perguntar && v) abrirPorque(res.item, () => desfazGosto(it, antes, msg));
    else desfazGosto(it, antes, msg);
  } catch (e) { fail(e); }
}
export function abrirPorque(it, fim = null) {
  const g = gostoDe(it);
  if (!g) return;
  const antes = { ...g };
  let salvo = false;
  const amei = g.v === "amei", titulo = amei ? "Por que vocês amam?" : "Por que vocês odeiam?";
  const entry = openDialog({
    cls: "modal narrow", label: titulo, onClose: () => { if (!salvo && fim) fim(); },
    html: html`<div class="dlg"><div class="dlg-h"><h2>${dlgT(amei ? "heart" : "thumbs-down", titulo)}</h2><button class="btn ghost icon" data-x tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
        <form class="dlg-b" data-gp><div class="form">
          <p class="help gosto-nome">${it.name}</p>
          <div class="field"><label for="gp-por">Por quê</label><textarea id="gp-por" class="input grow" rows="2" name="por" maxlength="300" autocomplete="off"
            placeholder="${amei ? "Ex.: não resseca a pele, cheiro suave, rende bem" : "Ex.: cheiro forte demais, acaba rápido"}" .value=${valorVivo(g.por || "")}></textarea></div>
          <div class="formerr" data-err hidden></div>
        </div></form>
        <div class="dlg-f"><button class="btn primary" data-ok>${ic("check")}Salvar</button></div></div>`,
  });
  const form = $("[data-gp]", entry.dlg), err = $("[data-err]", entry.dlg);
  const go = async () => {
    try {
      const res = await API.post(`api/items/${encodeURIComponent(it.id)}/gosto`, { gosto: g.v, porque: form.por.value.trim() });
      setRev(res.rev); upsertItem(res.item); derive();
      salvo = true;
      finalizeThen(entry, () => { refreshAll(); if (fim) fim(); else desfazGosto(it, antes, "Porquê guardado"); });
    } catch (e) { err.hidden = false; err.textContent = e.message; }
  };
  ligaForm(entry, form, go);
}
// Mais › Amados e odiados. Os consumíveis amados (ou, no seletor, os odiados), também os arquivados, por categoria, cada um com o porquê; nos
// Odiados, também as marcas e os produtos odiados (fora do inventário), com o Odiar marca ou produto
export function viewAmados() {
  const todos = D.consItems.concat(D.arqItems || []).filter((it) => gostoDe(it));
  const odiados = S.odiados || [];
  const amados = S.amados || []; // As marcas e os produtos amados no Escolher a marca do EconomIA
  if (!todos.length && !odiados.length && !amados.length) {
    return html`<div class="mscreen"><div class="empty">${emptyMark()}<h2>Nada amado nem odiado ainda</h2>
        <p>Toque no coração de um consumível, ou em Amei e Odiei na ficha, e escreva o porquê. Uma marca ou um produto que vocês odeiam o EconomIA nunca sugere.</p>
        <div class="acts"><a class="btn" href="#/consumiveis">${ic("drop")}Ver os consumíveis</a><button type="button" class="btn nova" data-act="odiar-nova">${ic("thumbs-down")}Odiar marca ou produto</button></div></div></div>`;
  }
  const n = (k) => todos.filter((it) => gostoDe(it).v === k).length + (k === "odiei" ? odiados.length : amados.length);
  const v = amadosVer();
  const lista = todos.filter((it) => gostoDe(it).v === v);
  const porNome = (a, b) => a.name.localeCompare(b.name, "pt-BR");
  const groups = CCATS.map(([k, name]) => [`c:${k}`, name, lista.filter((it) => (CCAT[it.cat] ? it.cat : "c-outros") === k)]).filter((x) => x[2].length);
  // A barra de abas das Configurações (.more-tabs, role tab), não as escolhas em botões
  const abas = pedacos(AMADOS_ABAS.map(([k, t, i]) =>
    html`<button type="button" role="tab" id="am-${k}" aria-controls="am-painel" aria-selected="${k === v}" tabindex="${k === v ? 0 : -1}" data-act="amados-ver" data-v="${k}" data-tab="${k}">${ic(i, "sm")}<span>${t} (${int(n(k))})</span></button>`));
  // Marcas e Produtos, cada um com o ícone, a contagem e o fechado dele. Nos Odiados, os dois sempre, com a frase de vazio e sem o botão; nos Amados
  // (os do EconomIA e o Amar), só o que tem algum
  const marcas = marcasCartoes(v === "odiei" ? odiados : amados, v);
  return html`<div class="mscreen amados">
      <div class="more-anchor" aria-hidden="true"></div>
      ${campoBusca("amados", "Procurar", dobrarGrupos(".mscreen.amados"))}
      <div class="tabs-wrap"><div class="more-tabs amados-abas" role="tablist" aria-label="Gostos">${abas}</div></div>
      <div class="more-panel" id="am-painel" role="tabpanel" aria-labelledby="am-${v}">
      ${/* A conta da aba (com as marcas e os produtos); a de cada tipo, no cartão dele */ n(v) ? html`<div class="ssum"><span class="ssum-n">${v === "odiei" ? plural(n(v), "odiado", "odiados") : plural(n(v), "amado", "amados")}</span></div>`
      // Só mostra frase de vazio quando não há consumível nem marca/produto na aba
      : (!marcas ? html`<div class="ssum am-nada"><span class="ssum-n">${v === "amei" ? "Nenhum item amado ainda." : "Nenhum item odiado."}</span></div>` : "")}
      ${groups.map(([key, name, its]) => grupoHtml("amados-fechados", key, name, "drop", plural(its.length, "consumível", "consumíveis"),
      html`<ul class="ilist">${its.sort(porNome).map((it) => itemRow(it, { mode: "gosto" }))}</ul>`, "", corCat(key.slice(2))))}
      ${marcas}
    </div></div>`;
}
const TIPO_ODIADO = { marca: ["Marca", "tag"], produto: ["Produto", "package"] };
// Os cartões Marcas e Produtos de uma aba (v: "amei" ou "odiei"); as chaves do fechado: marcas e produtos nos Odiados, marcas-amadas e
// produtos-amados nos Amados
const MARCAS_CARTOES = [["marca", "Marcas", ["amada", "amadas"], ["odiada", "odiadas"], "Nenhuma marca odiada."],
  ["produto", "Produtos", ["amado", "amados"], ["odiado", "odiados"], "Nenhum produto odiado."]];
function marcasCartoes(lista, v) {
  migraFechados();
  const odeia = v === "odiei";
  return pedacos(MARCAS_CARTOES.map(([tipo, titulo, am, od]) => {
    const os = lista.filter((o) => (TIPO_ODIADO[o.tipo] ? o.tipo : "marca") === tipo).toSorted((a, b) => a.nome.localeCompare(b.nome, "pt-BR"));
    // Só mostra Marcas e Produtos quando tiver algum, igual nos Amados
    if (!os.length) return "";
    const [um, varios] = odeia ? od : am, chave = `${tipo}s${odeia ? "" : tipo === "marca" ? "-amadas" : "-amados"}`;
    return grupoHtml("amados-fechados", chave, titulo, TIPO_ODIADO[tipo][1], plural(os.length, um, varios),
      html`<ul class="ilist odlist">${os.map((o) => odiadoRow(o, odeia ? "odiados" : "amados"))}</ul>`);
  }));
}
// o fechado de antes (um cartão Marcas e produtos: «marcas» e «marcas-amadas») fecha os dois cartões de agora
function migraFechados() {
  if (LS.get("amados-fechados-2", false)) return;
  const s = new Set(LS.get("amados-fechados", []));
  if (s.has("marcas")) s.add("produtos");
  if (s.has("marcas-amadas")) s.add("produtos-amados");
  LS.set("amados-fechados", [...s]);
  LS.set("amados-fechados-2", true);
}
// A mesma linha para os amados de fora do inventário (lista "amados"); «pelo EconomIA» quando veio de lá. Sem o tipo (o título do cartão
// diz); sem o EconomIA nem o porquê, só o nome
function odiadoRow(o, lista = "odiados") {
  const icone = (TIPO_ODIADO[o.tipo] || TIPO_ODIADO.marca)[1];
  const meta = [o.by === "EconomIA" ? "pelo EconomIA" : "", o.por ? o.por : ""].filter(Boolean).join(" · ");
  return html`<li class="od-li"><span class="od-ic" aria-hidden="true">${ic(icone)}</span>
      <span class="od-b"><b class="od-n">${o.nome}</b>${meta ? html`<span class="od-m">${meta}</span>` : ""}</span>
      <div class="iacts"><button type="button" class="btn icon" data-act="odiado-editar" data-lista="${lista}" data-id="${o.id}" aria-label="Editar ${o.nome}" title="Editar">${ic("edit")}</button>
        <button type="button" class="btn icon od-tirar" data-act="odiado-tirar" data-lista="${lista}" data-id="${o.id}" tabindex="-1" aria-label="Tirar ${o.nome} dos ${lista}" title="Tirar dos ${lista}">${ic("trash")}</button></div></li>`;
}
// o Desfazer: o que saiu volta com o mesmo id, o porquê, o quando e o quem; o que mudou só o porquê volta ao de antes
async function voltaOdiado(o, lista = "odiados") {
  try {
    const r = await API.post(`api/${lista}`, { id: o.id, tipo: o.tipo, nome: o.nome, porque: o.por || "", at: o.at, by: o.by });
    const v = r.odiado || r.amado;
    setRev(r.rev); S[lista] = (S[lista] || []).filter((x) => x.id !== v.id).concat([v]); refreshAll();
  } catch (e) { fail(e); }
}
export async function tirarOdiado(id, lista = "odiados") {
  const o = (S[lista] || []).find((x) => x.id === id);
  if (!o) return;
  try {
    const r = await API.del(`api/${lista}/${encodeURIComponent(id)}`);
    setRev(r.rev); S[lista] = (S[lista] || []).filter((x) => x.id !== id); refreshAll();
    toast(`${o.nome} saiu dos ${lista}`, { action: "Desfazer", onAction: () => voltaOdiado(o, lista) });
  } catch (e) { fail(e); }
}
// O lápis muda o mesmo registro (o id e o «pelo EconomIA» ficam), que com o outro gosto passa para a outra aba; o Desfazer é o mesmo caminho com o
// de antes. de: a lista em que ele está; corpo: {lista, tipo, nome, porque}
async function mudaOdiado(id, de, corpo) {
  const r = await API.put(`api/${de}/${encodeURIComponent(id)}`, corpo), v = r.odiado || r.amado;
  setRev(r.rev);
  S[de] = (S[de] || []).filter((x) => x.id !== id);
  S[corpo.lista] = (S[corpo.lista] || []).concat([v]);
  if (base.name === "amados") LS.set("amados-ver", corpo.lista === "amados" ? "amei" : "odiei");
  return v;
}
// A mesma janela para os amados (lista "amados"): Amar marca ou produto, com o coração, pelo POST /api/amados; o EconomIA mostra no Escolher a
// marca: o Gosto (Amei ou Odiei) vem antes do Tipo; a lista de entrada é só a escolha de início
const OD_TXT = {
  amados: { titulo: "Amar marca ou produto", ic: "heart", help: "O EconomIA mostra primeiro, com o coração, ao escolher a marca.", por: "Ex.: rende muito, cheiro bom" },
  odiados: { titulo: "Odiar marca ou produto", ic: "thumbs-down", help: "O EconomIA nunca sugere uma oferta com ela, e a IA também não.", por: "Ex.: cheiro forte demais, acaba rápido" },
};
// Ed, a marca ou o produto do lápis: a mesma janela já preenchida, com o Salvar
export function openOdiar(lista = "odiados", ed = null) {
  const de = lista, exemplo = () => (tipo === "marca" ? "Ex.: Rex" : "Ex.: Sabão Rex 1 kg");
  let amar = lista === "amados";
  let tipo = ed ? ed.tipo : "marca";
  const titulo = ed ? "Editar gosto" : OD_TXT[lista].titulo;
  const entry = openDialog({
    cls: "modal narrow", label: titulo,
    html: html`<div class="dlg"><div class="dlg-h"><h2>${dlgT(amar ? "heart" : "thumbs-down", titulo)}</h2><button class="btn ghost icon" data-x tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
        <form class="dlg-b" data-od><div class="form">
          ${/* O Nome antes; o que a escolha faz, dentro do Gosto */ ""}
          <div class="field" data-sem-dobra><label for="od-nome">Nome</label><input id="od-nome" class="input" name="nome" maxlength="80" autocomplete="off" aria-required="true" placeholder="${exemplo()}" value="${ed ? ed.nome : ""}"></div>
          <div class="field" data-f="gosto"><span class="lbl" id="od-gosto-l">Gosto</span><div class="seg agrupar-seg od-gosto" role="group" aria-labelledby="od-gosto-l" style="--n:2">
            <button type="button" data-od-gosto="amados" aria-pressed="${amar}">${ic("heart", "sm")}Amei</button><button type="button" data-od-gosto="odiados" aria-pressed="${!amar}">${ic("thumbs-down", "sm")}Odiei</button></div>
            <p class="help" data-od-help>${OD_TXT[lista].help}</p></div>
          <div class="field" data-f="tipo"><span class="lbl" id="od-tipo-l">Tipo</span><div class="seg agrupar-seg od-tipo" role="group" aria-labelledby="od-tipo-l" style="--n:2">
            ${Object.entries(TIPO_ODIADO).map(([k, [t, i]]) => html`<button type="button" data-od-tipo="${k}" aria-pressed="${k === tipo}">${ic(i, "sm")}${t}</button>`)}</div></div>
          <div class="field" data-f="por"><label for="od-por">Por quê</label><textarea id="od-por" class="input grow" rows="2" name="por" maxlength="300" autocomplete="off" placeholder="${OD_TXT[lista].por}" .value=${valorVivo((ed && ed.por) || "")}></textarea></div>
          <div class="formerr" data-err hidden></div>
        </div></form>
        ${ed ? html`<div class="dlg-f"><button class="btn primary" data-ok>${ic("check")}Salvar</button></div>`
        : html`<div class="dlg-f"><button type="button" class="btn outro" data-outro>${ic("plus")}Adicionar e abrir outro</button><button class="btn primary" data-ok>${ic("plus")}Adicionar</button></div>`}</div>`,
  });
  const form = $("[data-od]", entry.dlg), err = $("[data-err]", entry.dlg);
  cursorNo(form.nome); // No computador, o cursor no Nome (no celular, o foco do app não vale)
  const foi = (nome) => (amar ? `${nome}: amado` : `${nome}: odiado. O EconomIA não sugere mais.`);
  const salvar = async (nome, porque) => {
    if (lista === de && tipo === ed.tipo && nome === ed.nome && porque === (ed.por || "")) { requestClose(entry, { force: true }); return; }
    const o = await mudaOdiado(ed.id, de, { lista, tipo, nome, porque });
    finalizeThen(entry, () => {
      refreshAll();
      toast(lista !== de ? foi(o.nome) : tipo === "marca" ? "Marca salva" : "Produto salvo", { action: "Desfazer", onAction: async () => {
        try { await mudaOdiado(o.id, lista, { lista: de, tipo: ed.tipo, nome: ed.nome, porque: ed.por || "" }); refreshAll(); } catch (e) { fail(e); }
      } });
    });
  };
  // O outro odeia e deixa a janela limpa, com o mesmo tipo (marca ou produto)
  const go = async (outro = false) => {
    const nome = form.nome.value.trim();
    if (!nome) { err.hidden = false; err.textContent = "Escreva o nome da marca ou do produto."; recusar(form.nome); return; }
    const antes = (S[lista] || []).find((x) => x.tipo === tipo && dobra(x.nome) === dobra(nome));
    try {
      if (ed) { await salvar(nome, form.por.value.trim()); return; }
      const r = await API.post(`api/${lista}`, { tipo, nome, porque: form.por.value.trim() });
      const o = r.odiado || r.amado;
      setRev(r.rev); S[lista] = (S[lista] || []).filter((x) => x.id !== o.id).concat([o]);
      if (outro) {
        refreshAll();
        form.nome.value = ""; form.por.value = ""; err.hidden = true;
        janelaAdicionou(o.nome); // Na janela do CorrerIA, o adicionado
        toast("Adicionado. Pode adicionar o próximo.");
        return;
      }
      JAN.salvo = o.nome;
      finalizeThen(entry, () => {
        const aba = amar ? "amei" : "odiei";
        if (amadosVer() !== aba && base.name === "amados") LS.set("amados-ver", aba);
        refreshAll();
        toast(foi(o.nome), { action: "Desfazer", onAction: () => (antes ? voltaOdiado(antes, lista) : tirarOdiado(o.id, lista)) });
      });
    } catch (e) { err.hidden = false; err.textContent = e.message; }
  };
  form.addEventListener("submit", (e) => { e.preventDefault(); go(); });
  form.nome.addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.isComposing && e.keyCode !== 229) { e.preventDefault(); go(); } });
  guardaCampos(entry);
  entry.dlg.addEventListener("click", (e) => {
    const gb = e.target.closest("[data-od-gosto]");
    if (gb && gb.dataset.odGosto !== lista) {
      lista = gb.dataset.odGosto; amar = lista === "amados";
      const t = OD_TXT[lista];
      $$("[data-od-gosto]", entry.dlg).forEach((x) => x.setAttribute("aria-pressed", String(x === gb)));
      desenhar(dlgT(t.ic, ed ? titulo : t.titulo), $(".dlg-h h2", entry.dlg));
      entry.dlg.setAttribute("aria-label", ed ? titulo : t.titulo);
      $("[data-od-help]", entry.dlg).textContent = t.help;
      form.por.placeholder = t.por;
    }
    const tb = e.target.closest("[data-od-tipo]");
    if (tb) {
      tipo = tb.dataset.odTipo;
      $$("[data-od-tipo]", entry.dlg).forEach((x) => x.setAttribute("aria-pressed", String(x === tb)));
      form.nome.placeholder = exemplo();
    }
    if (e.target.closest("[data-x]")) requestClose(entry);
    if (e.target.closest("[data-ok]")) go();
    if (e.target.closest("[data-outro]")) go(true);
  });
}
