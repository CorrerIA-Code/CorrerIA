/* O Relatório. */
import { paintScreen } from "../core/render.js";
import { API, offline } from "../api/server.js";
import { attUrl } from "../components/attachments.js";
import { warBr } from "../components/fields.js";
import { shortUntil, kpiCard, kpiN, oti, sectionIcon, noYear } from "../components/item-row.js";
import { opensPhoto, downloadHere, downloadAtTop, toJpeg } from "../components/photos.js";
import { fail, toast } from "../components/toast.js";
import { siteOf } from "../components/web-photos.js";
import { CCAT, durEnd, durNum, durText, stillMissing, finalDate, byExpiry, valData } from "../core/constants.js";
import { base } from "../core/router.js";
import { D, S, assetsOn, attOn, consOn, deprecOn, goodsNoun, isArea, itemsOn, snippet, tagOf, vl, zonesOn } from "../core/state.js";
import { $, APP_ICON, LS, closedTop, ic, icTxt, int, money, moneyR, plural, qtyClean, src } from "../helpers/format.js";
import { chartsSortOrder } from "../shared/card-order.js";
import { html, live, nothing, chunks, repeat } from "../shared/lit.js";
import { REL_CARDS, REL_IDS, chartData, chartsToShow, newCharts, leadSign, whereAmount, setRELWATCHED } from "./charts.js";
import { MISSING_IN, notesOf } from "./search.js";
import { eachHtml } from "./settings-news.js";

// -- relatório: o padrão dos relatórios dos apps (o do ResolvIA e do GerencIA): o cabeçalho (a faixa na cor do app, o ícone, o app, o título, a
// contagem e quando), os números, os gráficos da tela Gráficos, um cômodo depois do outro e, no fim, a marca CorrerIA Code (como no Mais >
// Sobre). Baixar PDF: o servidor faz o mesmo relatório como arquivo (o app do Home Assistant no Android não imprime a página). Os cartões na Ordem
// dos cartões, na tela e no PDF.
const RADIUS = "M13 2L3 14L12 14L11 22L21 10L12 10Z";
const REPORT_BRAND = html`<footer class="brand-mark"><span class="bolt" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="${RADIUS}"/></svg></span><span><b class="name">Correr<i>IA</i> Code</b><small>desenvolvimento de softwares</small></span></footer>`;
const repHeader = (row) => html`<header class="rcab">${APP_ICON}<div><div class="rapp"><span class="wm">Inventar<b>IA</b></span> · inventário da casa</div>
        <h2 class="rtit">Relatório</h2><p class="rmeta">${row}</p></div></header>`;
function repColors(q) { // a cor do app e a do texto em destaque, para o PDF sair como a tela
  const cs = getComputedStyle(document.documentElement);
  const hex = (v) => (/^#[0-9a-f]{6}$/i.test((v || "").trim()) ? v.trim() : "");
  if (hex(cs.getPropertyValue("--a"))) q.set("cor", hex(cs.getPropertyValue("--a")));
  if (hex(cs.getPropertyValue("--a-text"))) q.set("tinta", hex(cs.getPropertyValue("--a-text")));
  return q;
}
function reportPdfHref(withPhotos, withItems = true, withCons = false) {
  const q = new URLSearchParams({ fotos: withPhotos ? "1" : "0" });
  if (!withItems) q.set("itens", "0"); // O Mostrar itens desligado, o PDF sem as tabelas dos cômodos
  if (withCons) q.set("consumiveis", "1"); // Mostrar consumíveis ligado, o PDF inclui os consumíveis
  return `api/relatorio.pdf?${repColors(q)}`;
}

/* nos Filtros, o Tipo: o Completo, de sempre, e o Para o seguro: só os itens da casa a partir de um valor, do mais caro para o mais
   barato, o total e, no fim, as notas anexadas em imagem (as que são PDF, só o nome). O PDF é do insurance.py, com estas mesmas contas. */
export const SEC_MAX = 1e7;
export const restockSafe = () => D.houseCount > 0 && LS.get("reportTipo", "") === "seguro";
export const secMin = () => { const n = Math.round(+LS.get("reportMin", 500)); return n >= 1 && n <= SEC_MAX ? n : 500; };
const secValue = (it) => Math.round(vl(it) * 100) / 100;
const secItems = () => D.items.filter((it) => !isArea(it.room) && secValue(it) >= secMin()).sort((x, y) => secValue(y) - secValue(x) || (tagOf(x) < tagOf(y) ? -1 : 1));
// a loja e o dia da compra, do que a leitura de uma nota e o Ler com a IA de um anexo escrevem no item. O valor digitado leva a
// hora em que foi digitado: só o do anexo fica à meia-noite, o dia da compra (a conta do seguro.compra)
const INVOICE_ROW = /^(?:Nota fiscal|Cupom fiscal|NF-e)(?: · EAN \d+)?(?: · (.+?))??(?: · (\d{2}\/\d{2}\/\d{4}))?\s*$/m, STORE_ROW = /^Loja: (.+?)\s*$/m;
function purchaseOf(it) {
  const at = String(it.valueAt || ""), n = INVOICE_ROW.exec(it.details || "") || [], l = STORE_ROW.exec(it.details || "") || [];
  return { loja: (n[1] !== "Estabelecimento" && n[1]) || l[1] || "", dia: n[2] || (at.slice(11, 19) === "00:00:00" ? warBr(at) : "") };
}
const secNotes = (it) => (attOn() ? notesOf(it) : []);
// as notas que não abriram, nesta ida ao Relatório: ficam só com o nome, como no PDF
export const failedReceipts = new Set();
const secImages = (its) => its.flatMap((it) => secNotes(it).filter((x) => x.tipo !== "application/pdf").map((x) => ({ it, a: x })));
const repKind = (sec) => html`<div class="field"><span class="lbl" id="rep-kind-l">${oti("layers")}Tipo</span>
      <div class="chips columns" role="group" aria-labelledby="rep-kind-l">${[["completo", "Completo", "relatorio"], ["seguro", "Para o seguro", "seguro"]].map(([k, v, i]) =>
  html`<button type="button" class="chip" id="rep-kind-${k}" data-act="rep-tipo" data-v="${k}" aria-pressed="${sec === (k === "seguro")}">${icTxt(i, v)}</button>`)}</div></div>`;
export let secDoing = "", secWait;
export function setSecWait(v) { return (secWait = v); } // o que o Baixar PDF diz enquanto as notas são preparadas; a tela que espera o toque acabar
const secHref = () => `api/relatorio/seguro.pdf?${repColors(new URLSearchParams({ min: secMin() }))}`;
function secPdf() {
  const p2 = (n) => String(n).padStart(2, "0"), d = new Date(), ico = ic("download");
  if (secDoing) return html`<button type="button" class="btn primary rep-pdf" disabled><span class="spin"></span>${secDoing}</button>`;
  if (!secItems().length) return html`<button type="button" class="btn primary rep-pdf" disabled>${ico}Baixar PDF</button>`;
  return html`<a class="btn primary rep-pdf" data-act="rep-pdf" href="${secHref()}" download="inventario-seguro-${d.getFullYear()}-${p2(d.getMonth() + 1)}-${p2(d.getDate())}.pdf">${ico}Baixar PDF</a>`;
}
function viewSafe(when) {
  const min = secMin(), its = secItems(), total = its.reduce((s, it) => s + secValue(it), 0), shut = closedTop("rep-filtros");
  const noPhoto = its.filter(MISSING_IN.foto).length, noNote = its.filter(MISSING_IN.nota).length, pdfs = its.reduce((s, it) => s + secNotes(it).length, 0) - secImages(its).length;
  const row = (it) => {
    const f = (it.photos || [])[0], c = purchaseOf(it), q = qtyClean(it.qty), notesList = secNotes(it).map((x) => x.nome), v = secValue(it);
    const pairs = [["Marca", it.brand], ["Modelo", it.model], ["Comprado em", c.dia], ["Loja", c.loja], ["Quantidade", q === "1" ? "" : q], [notesList.length > 1 ? "Notas" : "Nota", notesList.join(", ")]].filter((x) => x[1]);
    return html`<li class="rsg"><span class="rsg-ft">${f ? html`<img src="${src(f)}" alt="" width="104" height="104" loading="lazy" decoding="async">` : ic("image")}</span>
        <div class="rsg-h"><b>${it.name}</b><span class="rsg-v">${money(v)}${Math.abs(+it.value - v) >= 0.005 ? html`<small>${money(+it.value)} em ${warBr(it.valueAt || it.createdAt)}</small>` : ""}</span><p>${tagOf(it)} · ${(D.roomById.get(it.room) || {}).name || ""}</p></div>
        ${pairs.length ? html`<dl class="rsg-d">${pairs.map(([k, x]) => html`<div class=${/^Nota/.test(k) ? 'whole' : nothing}><dt>${k}</dt><dd>${x}</dd></div>`)}</dl>` : ""}
        ${f && (it.photoSrc || {})[f] ? html`<p class="rsg-il">Foto ilustrativa, de ${siteOf(it.photoSrc[f])}</p>` : ""}</li>`;
  };
  const missing = [noPhoto && "foto", noNote && "nota"].filter(Boolean);
  const howMany = [noPhoto && `${plural(noPhoto, "item", "itens")} sem foto`, noNote && (noPhoto ? `${int(noNote)} sem nota` : `${plural(noNote, "item", "itens")} sem nota`)].filter(Boolean).map((t) => t.replace(/ /g, "\u00a0")).join(", ");
  return html`
    <div class="rep-tools no-print">
      <div class="upper-list"><button type="button" class="filters-h" id="rep-filters-h" tabindex="-1" data-act="rep-filtros" aria-expanded="${!shut}">${ic("sliders", "sm")}<span>Filtros${shut ? html`<span class="filters-val"> · Para o seguro, a partir de ${money(min)}</span>` : ""}</span>${ic("chev", "sm arrow")}</button>
      <div class="sfilters rep-choice" ?hidden=${shut}>${repKind(true)}${eachHtml("rep-min")}</div></div>
      ${missing.length ? html`<div class="rsg-notices"><a class="nfce-alert rsg-missing" href="#/itens?falta=${missing.join(",")}">${ic("alert", "sm")}<span>${howMany}</span><b>Completar</b>${ic("chev", "sm")}</a>
        ${noNote && !attOn() ? html`<p class="muted">Para guardar as notas, ligue Anexos em Mais › Configurações › Opções.</p>` : ""}</div>` : ""}
      ${pdfs ? html`<p class="muted rsg-pdfs">${pdfs === 1 ? "1 nota em PDF não entra no relatório: baixe no item e mande junto." : `${int(pdfs)} notas em PDF não entram no relatório: baixe nos itens e mande junto.`}</p>` : ""}
      ${secPdf()}
    </div>
    <article class="report">
      ${repHeader(`Para o seguro · a partir de ${money(min)}${deprecOn() ? " · valor de hoje" : ""} · ${when}`)}
      ${its.length ? html`<div class="kpis rtotal" style="${kpiN(moneyR(total), int(its.length))}">${kpiCard("wallet", "Total", moneyR(total))}${kpiCard("package", "Itens", int(its.length))}</div>
      <ul class="rsg-l">${its.map(row)}</ul>
      <p class="rsg-tot"><span>Total</span><b>${money(total)}</b></p>
      ${secImages(its).filter(({ a: x }) => !failedReceipts.has(x.file)).map(({ it, a: x }) => html`<figure class="rsg-note"><figcaption><b>${it.name}</b><span>${tagOf(it)} · ${x.nome}</span></figcaption><img @error=${() => { failedReceipts.add(x.file); paintScreen(); }} src="${(window.INV_ANEXO_URL && window.INV_ANEXO_URL(x.file)) || `${attUrl(it.id, x)}/menor`}" alt="Nota: ${x.nome}" loading="lazy" decoding="async"></figure>`)}`
  : html`<p class="muted rsg-empty">Nenhum item a partir de ${money(min)}. ${D.houseTotal >= 1 ? "Escolha um valor menor em Filtros." : "Ponha o valor na ficha de cada item."}</p>`}
      ${REPORT_BRAND}
    </article>`;
}
/* O servidor não mexe em imagem: antes de baixar, a tela faz a cópia menor de cada nota que ainda não tem uma (em pé, em JPG, do
   tamanho das fotos do app) e a guarda lá. Só na primeira vez de cada nota; a que não abre vai só com o nome. Uma nota comprida
   (o cupom, a captura rolada de um pedido) tem os mesmos pontos, mais alta: em 1600 de altura, a letra dela sumia. */
async function lowerSec(it, x) {
  const r = await fetch(attUrl(it.id, x), { cache: "no-store", credentials: "same-origin" });
  if (!r.ok) throw Object.assign(new Error("Este anexo não existe mais."), { status: r.status });
  const [img, release] = await opensPhoto(await r.blob()), l = [img.width, img.height].sort((a, b) => b - a);
  try { await API.raw("POST", `${attUrl(it.id, x)}/menor`, await toJpeg(img, Math.min(4000, Math.max(1600, Math.sqrt(1600 * 1200 * l[0] / l[1]))), 0.8)); } finally { release(); }
}
export async function secDownload(name) {
  if (secDoing) return;
  const says = (t) => { secDoing = t; if (base.name === "report" && restockSafe()) paintScreen(); };
  const everyOne = secImages(secItems()), href = new URL(secHref(), location.href).href; // o PDF do toque, mesmo que o valor mude no meio
  let failures = 0;
  if (everyOne.length) {
    says("Preparando as notas");
    try {
      const ready = new Set((await API.get("api/relatorio/notas")).prontas), stillMissing = everyOne.filter((n) => !ready.has(n.a.file));
      for (const [k, n] of stillMissing.entries()) {
        says(`Preparando as notas: ${int(k + 1)} de ${int(stillMissing.length)}`);
        try { await lowerSec(n.it, n.a); } catch (e) {
          const st = e instanceof TypeError ? 0 : e.status;
          if (st === 0 || st === 401 || st === 403 || st >= 500) throw offline(st ? "app" : "rede", st); // a nota está boa: nada de um PDF sem ela
          failures++;
        }
      }
    } catch (e) { fail(e); return; } finally { says(""); if (document.activeElement === document.body) $("#view .rep-pdf")?.focus({ preventScroll: true }); }
  }
  if (!downloadAtTop(href, name)) downloadHere(document, href, name);
  toast(failures ? `Baixando o PDF… ${plural(failures, "nota não abriu e vai só com o nome", "notas não abriram e vão só com o nome")}.` : "Baixando o PDF…");
}
// Mostrar itens, Mostrar consumíveis e Mostrar fotos no padrão .switch (como Configurações)
export const repItems = () => LS.get("reportItems", true);
const repCons = () => LS.get("reportCons", false);
export function viewReport() {
  const now = new Date();
  const p2 = (n) => String(n).padStart(2, "0");
  const when = `${p2(now.getDate())}/${p2(now.getMonth() + 1)}/${now.getFullYear()} às ${p2(now.getHours())}:${p2(now.getMinutes())}`;
  if (restockSafe()) return viewSafe(when);
  const withItems = repItems();
  const nc = consOn() && D.consItems.length > 0;
  const withCons = nc && repCons();
  const withPhotos = (withItems || withCons) && LS.get("reportPhotos", true);
  const nb = D.bensItems.length > 0; // os bens (fora de casa) vêm numa seção à parte, com o total deles
  const day = `${now.getFullYear()}-${p2(now.getMonth() + 1)}-${p2(now.getDate())}`;
  // os gráficos da tela Gráficos: os que levam a uma ação e, no fim, «Onde está o valor» (aberto: o relatório é para ler e imprimir, e o PDF sai
  // igual)
  const graph = (id, icon, title, body) => html`<section class="rep-g" id="rg-${id}"><h2>${sectionIcon(icon)}${title}</h2>${body}</section>`;
  const charts = Object.fromEntries(newCharts().map((g) => [g.id, graph(g.id, g.icon, g.title, chunks([leadSign(g), g.body]))]));
  const parts = D.pat.length ? whereAmount(chartData(), "rg", false) : "";
  // Sem os itens e sem os consumíveis, o Mostrar fotos fica à vista, com a escolha guardada, só de leitura (`leitura`: o porquê no title)
  const swBtn = (cls, inp, icon, label, on, reading = "") => html`<label class="btn rep-sw ${cls}${reading ? " only-reading" : ""}" aria-disabled=${reading ? 'true' : nothing} title=${reading || nothing}>${ic(icon, "sm")}<span class="rep-sw-l">${label}</span><span class="switch"><input type="checkbox" role="switch" switch data-input="${inp}" .checked=${live(!!on)} ?disabled=${reading}><span class="track"></span></span></label>`;
  const house = itemsOn() || assetsOn(), many = goodsNoun()[1], nTools = 2 + (house ? 1 : 0) + (nc ? 1 : 0);
  // A coluna da foto só quando algum item tem uma; as classes das colunas são do bloco do celular (style.css) e dão a largura de cada uma, a mesma
  // em todos os cômodos (o cols)
  const photoOf = (it) => (withPhotos && it.photos && it.photos[0]) || "", thPhoto = html`<th class="t"><span class="sr">Foto</span></th>`;
  const tdPhoto = (it) => html`<td class="t">${photoOf(it) ? html`<img src="${src(photoOf(it))}" alt="" width="44" height="44" loading="lazy" decoding="async">` : ""}</td>`;
  const tdName = (it) => html`<td class="c">${tagOf(it)}</td><td class="n">${it.name}${it.details ? html`<span class="d">${snippet(it.details, 140)}</span>` : ""}${photoOf(it) && (it.photoSrc || {})[photoOf(it)] ? html`<span class="d">Foto ilustrativa, de ${siteOf(it.photoSrc[photoOf(it)])}</span>` : ""}</td>`;
  const cf = D.pat.some(photoOf), cols = (zone) => html`<colgroup>${cf ? html`<col class="t">` : ""}<col class="c"><col>${zone ? html`<col class="z">` : ""}<col class="q"><col class="v"></colgroup>`;
  const noPhotos = withItems || withCons ? "" : `Ligue o ${[house && `Mostrar ${many}`, nc && "Mostrar consumíveis"].filter(Boolean).join(" ou o ")} para escolher.`;
  // O que se mostra fica no Filtros, que fecha pelo título, e só o Baixar PDF fora
  const repShut = closedTop("rep-filtros"), repShow = [withItems && house && many, withCons && "consumíveis", withPhotos && "fotos"].filter(Boolean).join(", ");
  const repVal = `${D.houseCount ? "Completo, " : ""}${repShow ? `${D.houseCount ? "com" : "Com"} ${repShow}` : `${D.houseCount ? "só" : "Só"} os números e os gráficos`}`;
  // cada cartão da Ordem dos cartões; um sem nada para mostrar não entra
  const itemList = (r) => {
    const its = D.byRoom.get(r.id) || [];
    if (!withItems || !its.length) return "";
    const assets = r === D.bens, zc = zonesOn() && !assets;
    return html`<section class="rep-room${assets ? " rep-bens" : ""}"><h2><span class="mt">${r.code}</span>${r.name}</h2>
          <p class="rs">${assets ? `${plural(its.length, "bem", "bens")} fora de casa` : plural(its.length, "item", "itens")}, ${money(D.roomTotals.get(r.id) || 0)}</p>
          <table class="rtable rcols">${cols(zc)}<thead><tr>${cf ? thPhoto : ""}<th>Código</th><th>${itemsOn() ? "Item" : "Bem"}</th>${zc ? html`<th>Zona</th>` : ""}<th class="r">Qtd.</th><th class="r">Valor</th></tr></thead><tbody>
          ${its.map((it) => html`<tr>${cf ? tdPhoto(it) : ""}${tdName(it)}${zc ? html`<td class="z">${it.zone || ""}</td>` : ""}
            <td class="r q${qtyClean(it.qty) === "1" ? " one" : ""}">${qtyClean(it.qty)}</td><td class="r v">${money(vl(it))}</td></tr>`)}
          </tbody><tfoot><tr>${cf ? html`<td class="t"></td>` : ""}<td colspan="${zc ? 4 : 3}">${assets ? "Total dos bens" : "Subtotal"}</td><td class="r">${money(D.roomTotals.get(r.id) || 0)}</td></tr></tfoot></table></section>`;
  };
  // «até 05/01», «acabou em 20/12»; Pela validade, «vence em 05/01», «venceu em 20/12» (sempre o dia: o papel não anda)
  const endRel = (it) => (byExpiry(it) ? `${stillMissing(valData(it)) < 0 ? "venceu em" : "vence em"} ${noYear(warBr(it.validade))}` : `${durEnd(it) ? "acabou em" : "até"} ${shortUntil(it)}`);
  const consList = () => {
    const cr = D.cons || { code: "CON", name: "Consumíveis" };
    const its = D.consItems, cf = its.some(photoOf);
    return html`<section class="rep-room rep-cons-sec"><h2><span class="mt">${cr.code}</span>${cr.name}</h2>
          <p class="rs">${plural(its.length, "consumível", "consumíveis")}</p>
          <table class="rtable"><thead><tr>${cf ? thPhoto : ""}<th>Código</th><th>Consumível</th><th>Categoria</th><th class="r">Duração</th></tr></thead><tbody>
          ${its.map((it) => html`<tr>${cf ? tdPhoto(it) : ""}${tdName(it)}
            <td class="z">${CCAT[it.cat] || "Outros"}</td><td class="r v">${durNum(it.dur) ? durText(it.dur) : "–"}${finalDate(it) ? html`<span class="d">${endRel(it)}</span>` : ""}</td></tr>`)}
          </tbody><tfoot><tr>${cf ? html`<td class="t"></td>` : ""}<td colspan="3">Total dos consumíveis</td><td class="r">${plural(its.length, "consumível", "consumíveis")}</td></tr></tfoot></table></section>`;
  };
  const C = {
    kpis: html`<div class="kpis rtotal" style="${kpiN(itemsOn() ? moneyR(D.houseTotal) : "", nb ? moneyR(D.bensTotal) : "")}">
        ${itemsOn() ? chunks([kpiCard("wallet", nb ? "Na casa" : "Patrimônio", moneyR(D.houseTotal)), kpiCard("package", "Itens", int(D.houseCount)), kpiCard("rooms", "Cômodos", int(D.rooms.length))]) : ""}
        ${nb ? kpiCard("car", "Bens", moneyR(D.bensTotal)) : ""}
        ${nc ? kpiCard("drop", "Consumíveis", int(D.consItems.length)) : ""}
      </div>`,
    ...charts,
    valor: parts ? html`<section class="rep-g rep-value" id="rg-valor"><h2>${sectionIcon("wallet")}Onde está o valor</h2><div class="value-parts">${parts}</div></section>` : "",
    comodos: chunks(D.rooms.map(itemList)), bens: nb ? itemList(D.bens) : "", cons: withCons ? consList() : "",
  };
  const st = S.settings || {};
  setRELWATCHED(chartsSortOrder(st.relatorio_ordem, REL_IDS).filter((id) => C[id]).map((id) => REL_CARDS.find((x) => x[0] === id)));
  // Os gráficos em cartões com borda, como no ResolvIA, os de uma linha com a altura do maior; sem o mosaico, que deixava cada um com a sua altura.
  // Os seguidos na ordem ficam no mesmo quadro
  const body = [];
  let board = [];
  const closes = () => { if (board.length) body.push([`quadro-${board[0]}`, html`<div class="rep-chart">${repeat(board, (id) => id, (id) => C[id])}</div>`]); board = []; };
  for (const id of chartsToShow(st, REL_IDS, "relatorio").filter((x) => C[x])) {
    if (charts[id]) board.push(id);
    else { closes(); body.push([id, C[id]]); }
  }
  closes();
  return html`
    <div class="rep-tools no-print">
      <div class="upper-list"><button type="button" class="filters-h" id="rep-filters-h" tabindex="-1" data-act="rep-filtros" aria-expanded="${!repShut}">${ic("sliders", "sm")}<span>Filtros${repShut ? html`<span class="filters-val"> · ${repVal}</span>` : ""}</span>${ic("chev", "sm arrow")}</button>
      <div class="sfilters rep-choice" ?hidden=${repShut}>${D.houseCount ? repKind(false) : ""}
      <div class="rep-filter" style="--n:${nTools - 1}">
      ${house ? swBtn("rep-itens", "rep-items", "list", `Mostrar ${many}`, withItems) : ""}
      ${nc ? swBtn("rep-cons", "rep-cons", "drop", "Mostrar consumíveis", withCons) : ""}
      ${swBtn("rep-fotos", "rep-photos", "image", "Mostrar fotos", withItems || withCons ? withPhotos : LS.get("reportPhotos", true), noPhotos)}
      </div></div></div>
      ${/* Com todos os cartões escondidos não há o que baixar */ body.length || !(D.pat.length || nc) ? html`<a class="btn primary rep-pdf" data-act="rep-pdf" href="${reportPdfHref(withPhotos, withItems, withCons)}" download="inventario-${day}.pdf">${ic("download")}Baixar PDF</a>` : html`<button type="button" class="btn primary rep-pdf" disabled>${ic("download")}Baixar PDF</button>`}
    </div>
    <article class="report">
      ${repHeader(`${[itemsOn() ? `${plural(D.houseCount, "item", "itens")} em ${plural(D.rooms.length, "cômodo", "cômodos")}` : assetsOn() && plural(D.bensItems.length, "bem", "bens"), nc && plural(D.consItems.length, "consumível", "consumíveis")].filter(Boolean).join(" · ")}${deprecOn() ? " · valor de hoje" : ""} · ${when}`)}
      ${body.length ? repeat(body, (x) => x[0], (x) => x[1]) : (D.pat.length || nc ? html`<p class="muted order-empty">Todos os cartões estão escondidos. Mostre algum em Ordem dos cartões.</p>` : "")}
      ${D.pat.length || nc ? "" : html`<p class="muted">Nenhum ${house ? goodsNoun()[0] : "consumível"} cadastrado.</p>`}
      ${REPORT_BRAND}
    </article>
    <button type="button" class="order-end no-print" data-act="rel-ordem">${ic("sliders-horizontal")}Ordem dos cartões</button>`;
}
