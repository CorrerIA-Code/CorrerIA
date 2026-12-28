/* A tela Agora. */
import { API } from "../api/server.js";
import { bilhetesFaltam, garDias, prazoDe } from "../components/fields.js";
import { foldSecs } from "../components/folds.js";
import { itemRow, roomRow, secIc } from "../components/item-row.js";
import { procurar } from "../components/search-box.js";
import { fail, toast } from "../components/toast.js";
import { faltam, fimData } from "../core/constants.js";
import { captureFocus, refreshAll, renderView, restoreFocus } from "../core/render.js";
import { base, sheet } from "../core/router.js";
import { D, S, TIPO, aiOn, apOn, appsOn, bensId, bensOn, comprasPeca, consId, consOn, deprecOn, garOn, itensOn, luzOn, newsOn, pcOn, pilTxt, tiposOn, vl } from "../core/state.js";
import { $, MULTI_PICK, PREVIEW, ago, esc, ic, int, money, moneyR, numTxt, parseDate, pct, pctFmt, plural, shortDateTime } from "../helpers/format.js";
import { cartoesGraf, ordemGraficos } from "../shared/card-order.js";
import { administra } from "../shared/home-assistant.js";
import { JANELA } from "../shared/window-mode.js";
import { AGORA_CARTOES, AGORA_IDS, AGORA_VISTOS, graficosAMostrar, setAGORA_VISTOS } from "./charts.js";
import { durToques } from "./consumable-duration.js";
import { openAppNews, openNews } from "./item-research.js";
import { LISTA_EM, NA_LISTA, marcaCompra } from "./item-shopping.js";

// O arquivo dos dados estragou. O app volta sozinho à versão mais nova que abre (o cartão fica no alto do Agora até alguém da casa tocar em Entendi)
// ou, sem nenhuma, não grava nada por cima até restaurar, importar ou começar do zero: as telas dos dados mostram só o cartão, e nada abre para
// cadastrar o que não ficaria guardado
export const naoAbriu = () => `Não consegui abrir os dados guardados. Nada foi apagado. ${administra() ? "Restaure um backup ou importe um arquivo." : "Quem administra pode restaurar uma versão."}`;
export function avisoDados() {
  if (!S.naoAbriu && !S.voltou) return "";
  const dono = administra();
  return `<section class="sec" id="home-dados">
      <div class="sec-h"><h2>${secIc("alert")}Os dados não abriram</h2></div>
      <p class="lead">${S.naoAbriu ? naoAbriu() : `O arquivo dos dados estragou. Voltei à versão de ${esc(shortDateTime(S.voltou).replace(" às", ","))}. O que mudou depois dela se perdeu.`}</p>
      ${S.naoAbriu ? (dono ? `<div class="sec-acao"><button type="button" class="btn" data-act="backups">${ic("archive-restore")}Ver backups</button></div>` : "")
      : `<div class="sec-acao${dono ? " dois" : ""}">${dono ? `<button type="button" class="btn" data-act="versions">${ic("archive-restore")}Ver versões</button>` : ""}
        <button type="button" class="btn" data-act="dados-entendi">${ic("check")}Entendi</button></div>`}
    </section>`;
}
export async function dadosEntendi() {
  try { await API.post("api/dados/entendi"); S.voltou = ""; renderView(false); }
  catch (e) { fail(e); }
}
// o fio da etiqueta: vai do alto até o furo (a metade da altura dela), seja qual for a altura
const FIO = `<svg class="string" viewBox="0 0 120 132" preserveAspectRatio="none" aria-hidden="true"><path d="M36 132 C 35 104, 28 50, 25 0"/></svg>`;
export function viewHome() {
  if (itensOn() && !D.rooms.length) {
    const dono = administra(); // Importar um backup é de quem administra
    return `${avisoDados()}<section class="hero welcome">
        <div class="tagwrap">
          <div class="tagswing">
            ${FIO}
            <div class="tag" role="img" aria-label="Bem-vindo ao InventarIA">
              <div class="tag-body"><p class="tag-label">Bem-vindo ao</p><p class="tag-value">InventarIA</p><p class="tag-sub">Cômodos, itens, fotos e valores</p></div>
            </div>
          </div>
        </div>
        <section class="panel comeco welcome-text" id="comeco">
          <h2>${secIc("flag")}Vamos começar</h2>
          <p>Crie o primeiro cômodo.${dono ? " Se você já tem um backup, importe." : ""}</p>
          <div class="comeco-acts" data-sc-grade><button type="button" class="btn nova" data-act="room-new">${ic("plus")}Criar o primeiro cômodo</button>${dono ? `
            <button type="button" class="btn" data-act="import-file">${ic("upload")}Importar backup</button>` : ""}</div>
          ${"" /* A frase das partes aparece com o toque no Importar (quem começa não tem um backup) */}<p class="muted bk-dica" hidden>${MULTI_PICK ? "Backup em partes: escolha todas de uma vez." : "Backup em partes: uma de cada vez, começando pela parte 1."}</p>
        </section>
      </section>`;
  }
  const n = D.items.length;
  const byValue = D.pat.toSorted((a, b) => vl(b) - vl(a)); // o patrimônio: sem os consumíveis
  const recent = D.items.toSorted((a, b) => parseDate(b.createdAt) - parseDate(a.createdAt)).slice(0, 6);
  const maxRoom = Math.max(0, ...D.rooms.map((r) => D.roomTotals.get(r.id) || 0));
  const bigRoom = D.rooms.find((r) => (D.roomTotals.get(r.id) || 0) === maxRoom);
  const top = byValue[0], last = recent[0];
  // o que conta no patrimônio, numa linha: os itens da casa e os bens (os consumíveis ficam de fora)
  const conta = [itensOn() && `${plural(D.houseCount, "item", "itens")} em ${plural(D.rooms.length, "cômodo", "cômodos")}`,
    D.bensItems.length && plural(D.bensItems.length, "bem", "bens")].filter(Boolean).join(" e ") || "Nada com valor ainda";
  // Com mais de um tipo ligado, um quadro para cada (itens da casa, bens, consumíveis), lado a lado: a contagem, o total e um toque para abrir
  const tile = (k, n1, n2, sub) => `<a class="tipo" href="${TIPO[k][0]}" data-tipo="${k}"><span class="sec-ic" aria-hidden="true">${ic(TIPO[k][1])}</span>
      <b>${k === "itens" ? "Itens da casa" : TIPO[k][2]}</b><span class="tn">${n1}</span><span class="ts">${n2}</span>${sub ? `<span class="tv">${sub}</span>` : ""}</a>`;
  // (só com os consumíveis ligados ou com mais de um tipo em uso: quem só tem os itens da casa fica como antes)
  const emUso = [itensOn() && D.houseCount, D.bensItems.length, D.consItems.length].filter(Boolean).length;
  const tiles = tiposOn() > 1 && (consOn() || emUso > 1) ? `<nav class="tipos n${tiposOn()}" aria-label="O que o inventário guarda">
      ${itensOn() ? tile("itens", int(D.houseCount), D.houseCount === 1 ? "item" : "itens", moneyR(D.houseTotal)) : ""}
      ${bensOn() ? tile("bens", int(D.bensItems.length), D.bensItems.length === 1 ? "bem" : "bens", moneyR(D.bensTotal)) : ""}
      ${consOn() ? tile("cons", int(D.consItems.length), D.consItems.length === 1 ? "consumível" : "consumíveis", "") : ""}</nav>` : "";
  return `${avisoDados()}
    <section class="hero">
      <div class="tagwrap">
        <div class="tagswing">
          ${FIO}
          <div class="tag" role="img" aria-label="Patrimônio: ${esc(money(D.total))} em ${esc(plural(D.pat.length, "item", "itens"))}">
            <div class="tag-body">
              <p class="tag-label">${deprecOn() ? "Patrimônio hoje" : "Patrimônio"}</p>
              <p class="tag-value" style="--n:${numTxt(Math.round(D.total)).length}"><span class="cur">R$</span>${numTxt(Math.round(D.total))}</p>
              <p class="tag-sub">${conta}</p>
            </div>
          </div>
        </div>
      </div>
      ${/* A busca com o Abrir tudo e o Fechar tudo à direita, e os números de cima (Mais valioso…) com os quadros dos tipos num cartão só, o Resumo, que
   fecha pelo título. No computador, a busca numa linha inteira em cima; embaixo, a etiqueta e o Resumo lado a lado, com a mesma altura (no celular,
   a etiqueta, a busca e o Resumo, como antes) */ ""}
      <div class="busca-linha home-busca">
      <form data-form="homesearch" role="search">${procurar(`name="q" data-input="home-q"`, `Procurar entre ${plural(n, "item", "itens")}`)}</form>
      <button type="button" class="dobrar-tudo" data-cabecas="section.sec[id] > .sec-h h2" data-escopo="#view" data-min="1" hidden></button>
      </div>
      ${n ? "" : (() => { const c = primeiroItem(); return `<section class="sec home-primeiro"><div class="sec-h"><h2>${secIc(c.icone)}Cadastre o primeiro ${c.nome}</h2></div>
        <p class="muted">${c.frase}</p><div class="acts">${c.acts}</div></section>`; })()}
      ${n ? `<section class="sec home-resumo" id="home-resumo">
      <div class="sec-h"><h2>${secIc("pie")}Resumo</h2></div>
      <dl class="facts">
        ${top && vl(top) > 0 ? `<div><dt>${secIc("gem")}Mais valioso</dt><dd><a href="#/i/${encodeURIComponent(top.id)}">${esc(top.name)}</a></dd><dd class="fv">${money(vl(top))}</dd></div>` : ""}
        ${bigRoom && maxRoom > 0 ? `<div><dt>${secIc("pie")}Maior cômodo</dt><dd><a href="#/c/${encodeURIComponent(bigRoom.id)}">${esc(bigRoom.name)}</a></dd><dd class="fv">${pctFmt(pct(maxRoom, D.houseTotal))}</dd></div>` : ""}
        ${last ? `<div><dt>${secIc("clock")}Último cadastro</dt><dd><a href="#/i/${encodeURIComponent(last.id)}">${esc(last.name)}</a></dd><dd class="fv muted">${esc(ago(last.createdAt))}</dd></div>` : ""}
        <div><dt>${secIc("images")}Fotos</dt><dd>${plural(D.photoCount, "foto guardada", "fotos guardadas")}</dd><dd class="fv"></dd></div>
      </dl>
      ${tiles}
      </section>` : ""}
    </section>
    ${cartoesAgora({ cons: acabandoCard(), pilhas: pilhasCard(), notas: notasCard(), novas: novasCard(), bilhetes: bilhetesCard(), devolver: devolverCard(), garantias: garantiasCard(), comodos: itensOn() ? `<section class="sec" id="home-comodos">
      <div class="sec-h"><h2>${secIc("rooms")}Cômodos</h2></div>
      <ul class="rows">${D.rooms.map((r) => roomRow(r, maxRoom)).join("")}</ul>
      ${D.rooms.length ? "" : `<div class="nova-fim"><button type="button" class="btn nova room-nova" data-act="room-new">${ic("plus")}Novo cômodo</button></div>`}
    </section>` : "",
  bens: D.bensItems.length ? `<section class="sec" id="home-bens">
      <div class="sec-h"><h2>${secIc("home")}Bens</h2><a class="aside" href="#/bens">Ver todos</a></div>
      <ul class="ilist">${D.bensItems.toSorted((a, b) => vl(b) - vl(a)).slice(0, 5).map((it) => itemRow(it, { mode: "bens" })).join("")}</ul>
    </section>` : "",
  recentes: recent.length ? `<section class="sec" id="home-recentes">
      <div class="sec-h"><h2>${secIc("clock")}Últimos cadastros</h2><a class="aside" href="#/buscar?ord=new">Ver todos</a></div>
      <ul class="ilist">${recent.map((it) => itemRow(it)).join("")}</ul>
    </section>` : "" })}`;
}
/* O que pede ação no Agora, em três cartões antes dos Cômodos, e o número vermelho ao lado do nome. Cada linha conta 1: o número é a soma das
   contagens dos títulos. Consumíveis acabando: os que já acabaram e os que acabam em até ACABA_LOGO dias, do que acabou há mais tempo ao que acaba
   depois (sem data ou arquivado não entra; Também pela validade, se vem antes do Dura até). O que já está na lista de compras do EconomIA sai.
   IN-R02: a linha é a da tela Consumíveis, com os mesmos botões; enquanto a pessoa toca no − ou no +, ela fica onde estava. Pendentes de lançamento:
   as notas fiscais lidas e não lançadas, as da janela da Nota fiscal; o toque abre a revisão daquela, o X dispensa. Novidades para ler: as que
   ninguém abriu ainda (o novas do servidor), uma linha por equipamento ou app, os recalls primeiro. */
const ACABA_LOGO = 5;
const acabamAte = (dias) => D.consItems.map((it) => [faltam(fimData({ ...it, ...(durToques.get(it.id) || {}).antes })), it]).filter(([n]) => n !== null && n <= dias)
  .sort((a, b) => a[0] - b[0] || a[1].name.localeCompare(b[1].name, "pt-BR")).map((x) => x[1]);
const acabando = () => acabamAte(ACABA_LOGO).filter((it) => !(S.economia && NA_LISTA.has(it.id)));
const novasLer = () => (newsOn() ? (S.novas || []).filter((n) => (n.tipo === "app" ? (n.pc ? pcOn() : appsOn()) : D.itemById.has(n.id))) : []);
export const notasLancar = () => (itensOn() || consOn() ? S.notas || [] : []);
/* IN-N02: Pilhas fracas: os itens associados a um aparelho com 20% de bateria ou menos, com a pilha que cada um usa; como nos consumíveis, a pilha
   que já está na lista de compras sai */
const pilhasFracas = () => (apOn() ? (S.pilhas || []).filter((p) => D.itemById.has(p.id) && !(S.economia && NA_LISTA.has(p.compra.id))) : []);
const AGORA_ACAO = { cons: acabando, pilhas: pilhasFracas, notas: notasLancar, novas: novasLer, bilhetes: bilhetesFaltam }; // as linhas de cada cartão do que pede ação
function acaoCard(id, n, lista, ver = "") {
  const [, icone, nome] = AGORA_CARTOES.find((x) => x[0] === id);
  return n ? `<section class="sec" id="home-${id}">
      <div class="sec-h"><h2>${secIc(icone)}<span>${nome}&nbsp;<span class="cnt">${int(n)}</span></span></h2>${ver}</div>
      ${lista}
    </section>` : "";
}
function acabandoCard() {
  const its = acabando();
  return acaoCard("cons", its.length, `<ul class="ilist">${its.map((it) => itemRow(it, { mode: "cons", acoes: true })).join("")}</ul>`,
    `<a class="aside" href="#/consumiveis">Ver todos</a>`);
}
function pilhasCard() {
  const ps = pilhasFracas();
  return acaoCard("pilhas", ps.length, `<ul class="ilist">${ps.map((p) => itemRow(D.itemById.get(p.id), { pilha: p })).join("")}</ul>`);
}
export const notaQtd = (p) => plural(p.qtd_itens, "item", "itens");
export const notaGasto = (p) => (p.gasto_duvida ? "Confira o gasto no GerencIA" : "Falta o gasto no GerencIA"); // O gasto pode ter entrado lá
function notasCard() {
  const ns = notasLancar();
  return acaoCard("notas", ns.length, `<ul class="nlist">${ns.map((p) => `<li><button type="button" class="nrow" data-act="nota-ver" data-id="${esc(p.chave)}"><span class="nb"><b>${esc(p.emitente)}</b>
        <span class="nm">${[p.data, notaQtd(p)].filter(Boolean).map(esc).join(" · ")}</span>${p.falta_gasto ? `<span class="nm nt ruim">${notaGasto(p)}</span>` : ""}</span><span class="val">${esc(money(p.total))}</span></button>
        <button type="button" class="btn ghost icon nfce-pend-x" data-act="nota-dispensar" data-id="${esc(p.chave)}" tabindex="-1" aria-label="Dispensar ${esc(p.emitente)}" title="Dispensar">${ic("close", "sm")}</button></li>`).join("")}</ul>`);
}
function novasCard() {
  const ns = novasLer();
  return acaoCard("novas", ns.length, `<ul class="nlist">${ns.map((n) => `<li><button type="button" class="nrow" data-act="nova-ver" data-id="${esc(n.id)}"><span class="nb"><b>${esc(n.nome)}</b>
        <span class="nm">${esc(n.onde)}</span><span class="nm nt${n.recall ? " ruim" : ""}">${esc(n.titulo)}</span></span>${ic("chev", "sm")}</button></li>`).join("")}</ul>`,
    `<a class="aside" href="#/pesquisas/novidades">Ver todas</a>`);
}
// IN-P01: o que foi comprado num cartão com garantia a mais e falta emitir o bilhete, enquanto a do fabricante vale
function bilhetesCard() {
  const its = bilhetesFaltam();
  return acaoCard("bilhetes", its.length, `<ul class="ilist">${its.map((it) => itemRow(it, { mode: "bilhete" })).join("")}</ul>`);
}
/* IN-R01: as garantias que acabam de hoje a GAR_LOGO dias (o do graficos.py), a que acaba primeiro antes; o toque abre a ficha. Só informa: sem a
   contagem no título e fora do número vermelho. */
const GAR_LOGO = 30;
function garantiasCard() {
  const its = garOn() ? D.pat.map((it) => [garDias(it), it]).filter(([n]) => n !== null && n >= 0 && n <= GAR_LOGO)
    .sort((a, b) => a[0] - b[0] || a[1].name.localeCompare(b[1].name, "pt-BR")).map((x) => x[1]) : [];
  return its.length ? `<section class="sec" id="home-garantias">
      <div class="sec-h"><h2>${secIc("calendar")}Garantias vencendo</h2></div>
      <ul class="ilist">${its.map((it) => itemRow(it, { mode: "garantia" })).join("")}</ul>
    </section>` : "";
}
/* IN-S01: o que veio pela internet e dá para devolver, o prazo que acaba primeiro antes. Só informa, como as garantias */
function devolverCard() {
  const its = D.pat.map((it) => [prazoDe(it), it]).filter(([p]) => p && p.tipo === "devolver")
    .sort((a, b) => a[0].n - b[0].n || a[1].name.localeCompare(b[1].name, "pt-BR")).map((x) => x[1]);
  return its.length ? `<section class="sec" id="home-devolver">
      <div class="sec-h"><h2>${secIc("package")}Dá para devolver</h2></div>
      <ul class="ilist">${its.map((it) => itemRow(it, { mode: "devolver" })).join("")}</ul>
    </section>` : "";
}
/* o número, na barra lateral e na aba do celular (o .side-badge e o .badge do ResolvIA), com a frase do CronologIA para quem
   usa o leitor de tela. Um cartão escondido na Ordem dos cartões não conta, nem com o Agora no Vamos começar (sem cartões);
   zero, sem número */
export let contaDia = "";
export function pintaConta() {
  const oc = cartoesGraf(S.settings.agora_ocultos, AGORA_IDS);
  const n = S.naoAbriu || (itensOn() && !D.rooms.length) ? 0 : Object.keys(AGORA_ACAO).reduce((s, id) => s + (oc.includes(id) ? 0 : AGORA_ACAO[id]().length), 0);
  const txt = `Agora: ${plural(n, "item precisa", "itens precisam")} de atenção`;
  contaDia = new Date().toDateString();
  for (const [sel, cls] of [['#side .nav a[href="#/"]', "side-badge"], ['#tabbar [data-tab="home"]', "badge"]]) {
    const a = $(sel);
    if (!a) continue;
    a.querySelector(`.${cls}`)?.remove();
    if (n) { a.setAttribute("aria-label", txt); a.insertAdjacentHTML("beforeend", `<span class="${cls}" title="${txt}">${n > 99 ? "99+" : n}</span>`); }
    else a.removeAttribute("aria-label");
  }
}
// os três cartões e o número mudam no lugar: a resposta do EconomIA chega depois da tela, e quem já escreve no Procurar não perde nada (na virada do
// dia, também as Garantias vencendo)
export function pintaAgora() {
  pintaConta();
  if (base.name !== "home" || !$("#view > .hero")) return;
  const t = document.createElement("template");
  t.innerHTML = viewHome(); // a tela como ela fica agora (e as linhas da Ordem dos cartões)
  if ([".ordem-fim", ".ordem-vazio"].some((s) => !!t.content.querySelector(s) !== !!$(`#view > ${s}`))) { renderView(false); return; }
  const naTela = (el) => $(el.id ? `#${el.id}` : "#view > .ordem-fim");
  for (const id of [...Object.keys(AGORA_ACAO), "devolver", "garantias"]) {
    const novo = t.content.querySelector(`#home-${id}`), velho = $(`#home-${id}`);
    if (novo && velho) {
      const foco = captureFocus();
      velho.querySelector(".cnt")?.replaceWith(novo.querySelector(".cnt"));
      velho.querySelector("ul").replaceWith(novo.querySelector("ul"));
      if (foco && foco.sec === velho.id) restoreFocus(foco); // o do teclado fica no cartão
    } else if (velho) velho.remove();
    else if (novo) {
      let depois = novo.nextElementSibling;
      while (!naTela(depois)) depois = depois.nextElementSibling;
      naTela(depois).before(novo);
      foldSecs();
    }
  }
}
/* Quem já está na lista de compras: o servidor pergunta ao EconomIA (e lembra por alguns minutos). A tela pede depois de desenhar, quando os
   consumíveis mudam e, aberta, a cada LISTA_VALE. Sem resposta, ninguém some e nada aparece na tela. De todos, e não só dos que acabam: o carrinho
   dizia Pôr do que já estava na lista, e o toque tirava. */
const LISTA_VALE = 180000;
export let listaDe = "", listaEm = 0, listaPedida = false;
export function setListaDe(v) { return (listaDe = v); }
export function conferirLista() {
  const de = JANELA ? "" : [...(S.economia ? [...D.consItems, ...comprasPilha()] : []), ...(S.lista ? comprasPeca() : [])].map((it) => `${it.id} ${it.name}`).join("\n");
  if (!de || listaPedida || (de === listaDe && Date.now() - listaEm < LISTA_VALE)) return;
  listaPedida = true; listaDe = de; listaEm = Date.now();
  API.get("api/economia/na-lista").then((r) => { if (usaLista(r.na_lista, listaEm, r.na_lista_todos)) pintaAgora(); })
    .catch(() => { /* fica como está; pergunta de novo depois */ }).finally(() => { listaPedida = false; conferirLista(); }); // A pilha que chegou durante a pergunta
}
/* As baterias fracas, que o servidor lê do Home Assistant: depois de desenhar, quando um item associado muda e, aberta, a cada LISTA_VALE. Sem
   resposta, o cartão fica como estava */
let pilhasDe = "", pilhasEm = 0;
export const comprasPilha = () => [...new Map((apOn() ? S.pilhas || [] : []).map((p) => [p.compra.id, p.compra])).values()];
export function conferirPilhas() {
  const de = apOn() && !JANELA ? D.pat.filter((it) => (it.ha || []).length).map((it) => `${it.id} ${it.ha} ${pilTxt(it.pilha)}`).join("\n") : "";
  if (!de) { S.pilhas = []; pilhasDe = ""; return; }
  if (de === pilhasDe && Date.now() - pilhasEm < LISTA_VALE) return;
  pilhasDe = de; pilhasEm = Date.now();
  API.get("api/pilhas").then((r) => {
    if (de !== pilhasDe || !Array.isArray(r.pilhas)) return;
    const mudou = JSON.stringify(r.pilhas) !== JSON.stringify(S.pilhas || []);
    S.pilhas = r.pilhas;
    if (mudou) { pintaAgora(); conferirLista(); }
  }).catch(() => { /* fica como está; pergunta de novo depois */ });
}
// os medidores que um item pode ter: os de ninguém e o dele (também o que o Home Assistant não mostrou agora)
// 1.235.0: os cartões do Comprei no cartão: os do GerencIA e o que o item já tem, que pode ter saído de lá
export const cartoesDe = (it) => { const cs = S.cartoes || [], c = it && it.card; return [...cs, ...(c && !cs.some((x) => x.id === c.id) ? [c] : [])]; };
export const mesesTxt = (n) => (n % 12 ? plural(n, "mês", "meses") : plural(n / 12, "ano", "anos"));
export function medidoresDe(F) {
  if (!luzOn()) return [];
  const ms = (S.luz && S.luz.medidores) || [], outros = new Set(D.pat.filter((x) => x.id !== F.id).map((x) => x.medidor));
  return [...ms.filter((m) => !outros.has(m.id)), ...(F.medidor && !ms.some((m) => m.id === F.medidor) ? [{ id: F.medidor, nome: F.medidor }] : [])];
}
/* IN-S02: o gasto de luz, que o servidor lê do Home Assistant (as estatísticas de 30 dias): depois de desenhar, quando a chave liga ou um item ganha
   ou perde um medidor e, aberta, a cada LISTA_VALE. Sem resposta, fica o que estava */
let luzPedida = "", luzEm = 0;
export function conferirLuz() {
  const de = luzOn() && !JANELA && !PREVIEW ? `on\n${D.pat.filter((it) => it.medidor || (it.ha || []).length).map((it) => `${it.id} ${it.ha || ""} ${it.medidor || ""}`).join("\n")}` : "";
  if (!de) { S.luz = null; luzPedida = ""; return; }
  if (de === luzPedida && Date.now() - luzEm < LISTA_VALE) return;
  luzPedida = de; luzEm = Date.now();
  API.get("api/luz").then((r) => {
    if (de !== luzPedida || !Array.isArray(r.gastos) || (r.erro && S.luz)) return;
    const mudou = JSON.stringify(r) !== JSON.stringify(S.luz);
    S.luz = r;
    if (mudou && (["item", "charts"].includes(base.name) || sheet || $("#view #luz-st"))) refreshAll();
  }).catch(() => { /* fica como está; pergunta de novo depois */ });
}
// a frase da chave Gasto de luz: o que ela faz (desligada) ou o que o app achou
export function luzEstado() {
  const r = S.luz, n = r ? r.gastos.length : 0;
  if (!luzOn()) return ["Cada item com um medidor mostra quanto gasta por mês."];
  if (!r) return ["Lendo os medidores…"];
  if (r.erro) return [r.erro, 1];
  if (!r.medidores.length) return ["O Home Assistant não tem nenhum medidor de energia.", 1];
  if (!n) return ["Nenhum item tem medidor. Escolha o Medidor de luz no Editar do item.", 1];
  return r.preco ? [`${plural(n, "item", "itens")} com medidor, com o kWh a ${money(r.preco)}.`] : ["Falta o preço do kWh. Escreva no GerencIA, em Integrações › Conta de luz.", 1];
}
// marca os consumíveis com o que o servidor disse (todos ou, com um EconomIA de antes, os que acabam); um toque no carrinho depois
// da pergunta (desde) vale mais. true: mudou quem aparece no Agora
export function usaLista(ids, desde, todos = false) {
  const na = new Set(Array.isArray(ids) ? ids : []), quais = () => [...acabando(), ...pilhasFracas()].map((it) => it.id).join(), antes = quais();
  for (const it of [...(todos ? [...D.consItems, ...comprasPeca()] : acabamAte(ACABA_LOGO)), ...comprasPilha()]) if ((LISTA_EM.get(it.id) || 0) < desde && NA_LISTA.has(it.id) !== na.has(it.id)) marcaCompra(it.id, na.has(it.id), false);
  return quais() !== antes;
}
// as novidades por ler (novas) e as notas por lançar (notas) que o servidor mandou; a resposta de um pedido de antes da última
// mudança daqui (desde) não traz de volta o que saiu. true: mudou
const PEND_EM = { novas: 0, notas: 0 };
export function usaPend(k, lista, desde = Date.now()) {
  if (!Array.isArray(lista) || desde < PEND_EM[k]) return false;
  const mudou = JSON.stringify(lista) !== JSON.stringify(S[k] || []);
  S[k] = lista;
  return mudou;
}
// as notas mudaram: no Agora e, aberta, na janela da Nota fiscal (o notasJanela dela)
export let notasJanela = null;
export function setNotasJanela(v) { return (notasJanela = v); }
export function poeNotas(lista, desde) {
  if (!usaPend("notas", lista, desde)) return;
  PEND_EM.notas = Date.now();
  pintaAgora();
  if (notasJanela) notasJanela();
}
// o X da linha, no Agora e na janela: a nota sai das Pendentes de lançamento; o Desfazer a põe de volta
export async function dispensarNota(chave, volta = false) {
  const n = (S.notas || []).find((x) => x.chave === chave);
  try {
    poeNotas((await API.post("api/nfce/dispensar", { chave, dispensada: !volta })).pendentes);
    if (!volta) toast(n ? `Nota dispensada: ${n.emitente}` : "Nota dispensada", { action: "Desfazer", onAction: () => dispensarNota(chave, true) });
  } catch (e) { fail(e); }
}
// alguém abriu as novidades daquele equipamento ou app (seenNews): a linha sai
export function novaLida({ item, pacote }) {
  const fica = (S.novas || []).filter((n) => (item ? !(n.itens || []).includes(item) : n.id !== pacote));
  PEND_EM.novas = Date.now();
  if (fica.length === (S.novas || []).length) return;
  S.novas = fica;
  pintaAgora();
}
// a linha abre a mesma janela da tela Pesquisas da IA, com o que está guardado no servidor
export function abrirNova(id) {
  const n = novasLer().find((x) => x.id === id);
  if (n && n.tipo === "app") openAppNews({ pacote: n.id, nome: n.nome, pc: n.pc === true }, true);
  else if (n) openNews(D.itemById.get(n.id), true);
}
// Os cartões do Agora na Ordem dos cartões, sem os escondidos, e no fim o botão dela (o mesmo dos Gráficos)
function cartoesAgora(C) {
  const st = S.settings || {};
  setAGORA_VISTOS(AGORA_CARTOES.filter(([id]) => C[id]));
  setAGORA_VISTOS(ordemGraficos(st.agora_ordem, AGORA_IDS).map((id) => AGORA_VISTOS.find((x) => x[0] === id)).filter(Boolean));
  const h = graficosAMostrar(st, AGORA_IDS, "agora").map((id) => C[id] || "").join("");
  return (h || (AGORA_VISTOS.length ? `<p class="muted ordem-vazio">Todos os cartões estão escondidos. Mostre algum em Ordem dos cartões.</p>` : ""))
    + (AGORA_VISTOS.length ? `<button type="button" class="ordem-fim" data-act="agora-ordem">${ic("sliders-horizontal")}Ordem dos cartões</button>` : "");
}
export const emptyMark = () => '<svg class="empty-mark" viewBox="0 0 74 50" aria-hidden="true"><path d="M18 2h52a2 2 0 0 1 2 2v42a2 2 0 0 1-2 2H18L2 33V17z" fill="none" stroke="currentColor" stroke-width="2.5"/><circle cx="17" cy="25" r="5" fill="none" stroke="currentColor" stroke-width="2.5"/></svg>';

/* O convite para o primeiro, o mesmo no Agora, nos Itens, no Buscar e nos Gráficos: o que cadastrar, e os botões (os itens moram num cômodo: sem
   nenhum, ele vem antes) */
export const catalogarBtn = (rid = "") => (aiOn() ? `<button type="button" class="btn" data-act="catalog"${rid ? ` data-room="${esc(rid)}"` : ""}>${ic("scan")}Catalogar itens com IA</button>` : "");
export const novoBtn = (rot, rid = "") => `<button type="button" class="btn nova" data-act="item-new"${rid ? ` data-room="${esc(rid)}"` : ""}>${ic("plus")}Adicionar ${rot}</button>`;
export const SO_NOME = "Basta o nome: a foto e o valor podem ficar para depois.";
export function primeiroItem() {
  if (itensOn() && !D.rooms.length) return { nome: "item", icone: "package", frase: "Os itens ficam dentro dos cômodos. Comece por um.",
    acts: `<button type="button" class="btn nova" data-act="room-new">${ic("plus")}Criar o primeiro cômodo</button>` };
  if (itensOn()) return { nome: "item", icone: "package", frase: `Sofá, geladeira, furadeira: o que fica dentro de casa. ${SO_NOME}`, acts: novoBtn("item") + catalogarBtn() };
  if (bensOn()) return { nome: "bem", icone: "home", frase: BENS_FRASE, acts: novoBtn("bem", bensId()) };
  return { nome: "consumível", icone: "drop", frase: CONS_FRASE, acts: novoBtn("consumível", consId()) };
}
export const BENS_FRASE = "Casa, apartamento, terreno, carro, moto: o que tem valor e fica fora de casa.";
export const CONS_FRASE = "Pasta térmica, creme de massagem, pilhas: o que se gasta e se compra de novo.";
export function nadaAinda() {
  const c = primeiroItem();
  return `<div class="mscreen"><div class="empty">${emptyMark()}<h2>Nenhum ${c.nome} ainda</h2><p>${c.frase}</p><div class="acts">${c.acts}</div></div></div>`;
}
