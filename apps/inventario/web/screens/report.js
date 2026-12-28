/* O Relatório. */
import { API, foraDoAr } from "../api/server.js";
import { anxUrl } from "../components/attachments.js";
import { garBr } from "../components/fields.js";
import { ateCurto, kpiCard, kpiN, oti, secIc, semAno } from "../components/item-row.js";
import { abreFoto, baixarAqui, baixarNoTopo, toJpeg } from "../components/photos.js";
import { fail, toast } from "../components/toast.js";
import { siteOf } from "../components/web-photos.js";
import { CCAT, durFim, durNum, durText, faltam, fimData, pelaValidade, valData } from "../core/constants.js";
import { base } from "../core/router.js";
import { D, S, anxOn, consOn, deprecOn, isArea, snippet, tagOf, vl, zonesOn } from "../core/state.js";
import { $, APP_ICON, LS, altoFechado, esc, ic, icTxt, int, money, moneyR, plural, qtyClean, src } from "../helpers/format.js";
import { ordemGraficos } from "../shared/card-order.js";
import { REL_CARTOES, REL_IDS, chartData, graficosAMostrar, graficosNovos, leadSinal, ondeValor, setREL_VISTOS } from "./charts.js";
import { FALTA_NO, notasDe } from "./search.js";
import { cadaHtml } from "./settings-news.js";

// -- relatório: o padrão dos relatórios dos apps (o do ResolvIA e do GerencIA): o cabeçalho (a faixa na cor do app, o ícone, o app, o título, a
// contagem e quando), os números, os gráficos da tela Gráficos, um cômodo depois do outro e, no fim, a marca da CorrerIA Code (como no Mais >
// Sobre). Baixar PDF: o servidor faz o mesmo relatório como arquivo (o app do Home Assistant no Android não imprime a página). Os cartões na Ordem
// dos cartões, na tela e no PDF.
const RAIO = "M13 2L3 14L12 14L11 22L21 10L12 10Z";
const MARCA = `<footer class="marca"><span class="raio" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="${RAIO}"/></svg></span><span><b class="nome">Correr<i>IA</i> Code</b><small>desenvolvimento de softwares</small></span></footer>`;
const repCab = (linha) => `<header class="rcab">${APP_ICON}<div><div class="rapp"><span class="wm">Inventar<b>IA</b></span> · inventário da casa</div>
        <h2 class="rtit">Relatório</h2><p class="rmeta">${linha}</p></div></header>`;
function repCores(q) { // a cor do app e a do texto em destaque, para o PDF sair como a tela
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
  return `api/relatorio.pdf?${repCores(q)}`;
}

/* IN-R43 (num roubo ou incêndio, a seguradora pede a lista com a foto, o valor e a nota): nos Filtros, o Tipo: o Completo, de sempre, e o Para o
   seguro: só os itens da casa a partir de um valor, do mais caro para o mais barato, o total e, no fim, as notas anexadas em imagem (as que são PDF,
   só o nome). O PDF é do seguro.py, com estas mesmas contas. */
export const SEG_MAX = 1e7;
export const repSeguro = () => D.houseCount > 0 && LS.get("reportTipo", "") === "seguro";
export const segMin = () => { const n = Math.round(+LS.get("reportMin", 500)); return n >= 1 && n <= SEG_MAX ? n : 500; };
const segValor = (it) => Math.round(vl(it) * 100) / 100;
const segItens = () => D.items.filter((it) => !isArea(it.room) && segValor(it) >= segMin()).sort((x, y) => segValor(y) - segValor(x) || (tagOf(x) < tagOf(y) ? -1 : 1));
// a loja e o dia da compra, do que a leitura de uma nota e o Ler com a IA de um anexo escrevem no item. O valor digitado leva a
// hora em que foi digitado: só o do anexo fica à meia-noite, o dia da compra (a conta do seguro.compra)
const NOTA_LINHA = /^(?:Nota fiscal|Cupom fiscal|NF-e)(?: · EAN \d+)?(?: · (.+?))??(?: · (\d{2}\/\d{2}\/\d{4}))?\s*$/m, LOJA_LINHA = /^Loja: (.+?)\s*$/m;
function compraDe(it) {
  const em = String(it.valueAt || ""), n = NOTA_LINHA.exec(it.details || "") || [], l = LOJA_LINHA.exec(it.details || "") || [];
  return { loja: (n[1] !== "Estabelecimento" && n[1]) || l[1] || "", dia: n[2] || (em.slice(11, 19) === "00:00:00" ? garBr(em) : "") };
}
const segNotas = (it) => (anxOn() ? notasDe(it) : []);
const segImagens = (its) => its.flatMap((it) => segNotas(it).filter((x) => x.tipo !== "application/pdf").map((x) => ({ it, a: x })));
const repTipo = (seg) => `<div class="field"><span class="lbl" id="rep-tipo-l">${oti("layers")}Tipo</span>
      <div class="chips colunas" role="group" aria-labelledby="rep-tipo-l">${[["completo", "Completo", "relatorio"], ["seguro", "Para o seguro", "seguro"]].map(([k, v, i]) =>
  `<button type="button" class="chip" id="rep-tipo-${k}" data-act="rep-tipo" data-v="${k}" aria-pressed="${seg === (k === "seguro")}">${icTxt(i, v)}</button>`).join("")}</div></div>`;
export let segFazendo = "", segEspera;
export function setSegEspera(v) { return (segEspera = v); } // o que o Baixar PDF diz enquanto as notas são preparadas; a tela que espera o toque acabar
const segHref = () => `api/relatorio/seguro.pdf?${repCores(new URLSearchParams({ min: segMin() }))}`;
function segPdf() {
  const p2 = (n) => String(n).padStart(2, "0"), d = new Date(), ico = ic("download");
  if (segFazendo) return `<button type="button" class="btn primary rep-pdf" disabled><span class="spin"></span>${segFazendo}</button>`;
  if (!segItens().length) return `<button type="button" class="btn primary rep-pdf" disabled>${ico}Baixar PDF</button>`;
  return `<a class="btn primary rep-pdf" data-act="rep-pdf" href="${esc(segHref())}" download="inventario-seguro-${d.getFullYear()}-${p2(d.getMonth() + 1)}-${p2(d.getDate())}.pdf">${ico}Baixar PDF</a>`;
}
function viewSeguro(when) {
  const min = segMin(), its = segItens(), total = its.reduce((s, it) => s + segValor(it), 0), shut = altoFechado("rep-filtros");
  const semFoto = its.filter(FALTA_NO.foto).length, semNota = its.filter(FALTA_NO.nota).length, pdfs = its.reduce((s, it) => s + segNotas(it).length, 0) - segImagens(its).length;
  const linha = (it) => {
    const f = (it.photos || [])[0], c = compraDe(it), q = qtyClean(it.qty), notas = segNotas(it).map((x) => x.nome), v = segValor(it);
    const pares = [["Marca", it.brand], ["Modelo", it.model], ["Comprado em", c.dia], ["Loja", c.loja], ["Quantidade", q === "1" ? "" : q], [notas.length > 1 ? "Notas" : "Nota", notas.join(", ")]].filter((x) => x[1]);
    return `<li class="rsg"><span class="rsg-ft">${f ? `<img src="${esc(src(f))}" alt="" width="104" height="104" loading="lazy" decoding="async">` : ic("image")}</span>
        <div class="rsg-h"><b>${esc(it.name)}</b><span class="rsg-v">${money(v)}${Math.abs(+it.value - v) >= 0.005 ? `<small>${money(+it.value)} em ${garBr(it.valueAt || it.createdAt)}</small>` : ""}</span><p>${esc(tagOf(it))} · ${esc((D.roomById.get(it.room) || {}).name || "")}</p></div>
        ${pares.length ? `<dl class="rsg-d">${pares.map(([k, x]) => `<div${/^Nota/.test(k) ? ' class="toda"' : ""}><dt>${k}</dt><dd>${esc(x)}</dd></div>`).join("")}</dl>` : ""}
        ${f && (it.photoSrc || {})[f] ? `<p class="rsg-il">Foto ilustrativa, de ${esc(siteOf(it.photoSrc[f]))}</p>` : ""}</li>`;
  };
  const falta = [semFoto && "foto", semNota && "nota"].filter(Boolean);
  const quantos = [semFoto && `${plural(semFoto, "item", "itens")} sem foto`, semNota && (semFoto ? `${int(semNota)} sem nota` : `${plural(semNota, "item", "itens")} sem nota`)].filter(Boolean).map((t) => t.replace(/ /g, "\u00a0")).join(", ");
  return `
    <div class="rep-tools no-print">
      <div class="alto-lista"><button type="button" class="filtros-h" id="rep-filtros-h" tabindex="-1" data-act="rep-filtros" aria-expanded="${!shut}">${ic("sliders", "sm")}<span>Filtros${shut ? `<span class="filtros-val"> · Para o seguro, a partir de ${money(min)}</span>` : ""}</span>${ic("chev", "sm seta")}</button>
      <div class="sfilters rep-esc"${shut ? " hidden" : ""}>${repTipo(true)}${cadaHtml("rep-min")}</div></div>
      ${falta.length ? `<div class="rsg-avisos"><a class="nfce-alert rsg-falta" href="#/itens?falta=${falta.join(",")}">${ic("alert", "sm")}<span>${quantos}</span><b>Completar</b>${ic("chev", "sm")}</a>
        ${semNota && !anxOn() ? `<p class="muted">Para guardar as notas, ligue Anexos em Mais › Configurações › Opções.</p>` : ""}</div>` : ""}
      ${pdfs ? `<p class="muted rsg-pdfs">${pdfs === 1 ? "1 nota em PDF não entra no relatório: baixe no item e mande junto." : `${int(pdfs)} notas em PDF não entram no relatório: baixe nos itens e mande junto.`}</p>` : ""}
      ${segPdf()}
    </div>
    <article class="report">
      ${repCab(`Para o seguro · a partir de ${money(min)}${deprecOn() ? " · valor de hoje" : ""} · ${when}`)}
      ${its.length ? `<div class="kpis rtotal" style="${kpiN(moneyR(total), int(its.length))}">${kpiCard("wallet", "Total", moneyR(total))}${kpiCard("package", "Itens", int(its.length))}</div>
      <ul class="rsg-l">${its.map(linha).join("")}</ul>
      <p class="rsg-tot"><span>Total</span><b>${money(total)}</b></p>
      ${segImagens(its).map(({ it, a: x }) => `<figure class="rsg-nota"><figcaption><b>${esc(it.name)}</b><span>${esc(tagOf(it))} · ${esc(x.nome)}</span></figcaption><img src="${esc((window.INV_ANEXO_URL && window.INV_ANEXO_URL(x.file)) || `${anxUrl(it.id, x)}/menor`)}" alt="Nota: ${esc(x.nome)}" loading="lazy" decoding="async"></figure>`).join("")}`
  : `<p class="muted rsg-vazio">Nenhum item a partir de ${money(min)}. ${D.houseTotal >= 1 ? "Escolha um valor menor em Filtros." : "Ponha o valor na ficha de cada item."}</p>`}
      ${MARCA}
    </article>`;
}
/* O servidor não mexe em imagem: antes de baixar, a tela faz a cópia menor de cada nota que ainda não tem uma (em pé, em JPG, do
   tamanho das fotos do app) e a guarda lá. Só na primeira vez de cada nota; a que não abre vai só com o nome. Uma nota comprida
   (o cupom, a captura rolada de um pedido) tem os mesmos pontos, mais alta: em 1600 de altura, a letra dela sumia. */
async function segMenor(it, x) {
  const r = await fetch(anxUrl(it.id, x), { cache: "no-store", credentials: "same-origin" });
  if (!r.ok) throw Object.assign(new Error("Este anexo não existe mais."), { status: r.status });
  const [img, solta] = await abreFoto(await r.blob()), l = [img.width, img.height].sort((a, b) => b - a);
  try { await API.raw("POST", `${anxUrl(it.id, x)}/menor`, await toJpeg(img, Math.min(4000, Math.max(1600, Math.sqrt(1600 * 1200 * l[0] / l[1]))), 0.8)); } finally { solta(); }
}
export async function segBaixar(nome) {
  if (segFazendo) return;
  const diz = (t) => { segFazendo = t; const b = base.name === "report" && repSeguro() && $("#view .rep-pdf"); if (b) b.outerHTML = segPdf(); };
  const todas = segImagens(segItens()), href = new URL(segHref(), location.href).href; // o PDF do toque, mesmo que o valor mude no meio
  let falhas = 0;
  if (todas.length) {
    diz("Preparando as notas");
    try {
      const prontas = new Set((await API.get("api/relatorio/notas")).prontas), faltam = todas.filter((n) => !prontas.has(n.a.file));
      for (const [k, n] of faltam.entries()) {
        diz(`Preparando as notas: ${int(k + 1)} de ${int(faltam.length)}`);
        try { await segMenor(n.it, n.a); } catch (e) {
          const st = e instanceof TypeError ? 0 : e.status;
          if (st === 0 || st === 401 || st === 403 || st >= 500) throw foraDoAr(st ? "app" : "rede", st); // a nota está boa: nada de um PDF sem ela
          falhas++;
        }
      }
    } catch (e) { fail(e); return; } finally { diz(""); if (document.activeElement === document.body) $("#view .rep-pdf")?.focus({ preventScroll: true }); }
  }
  if (!baixarNoTopo(href, nome)) baixarAqui(document, href, nome);
  toast(falhas ? `Baixando o PDF… ${plural(falhas, "nota não abriu e vai só com o nome", "notas não abriram e vão só com o nome")}.` : "Baixando o PDF…");
}
// 1.139.0 / 1.165.0: Mostrar itens, Mostrar consumíveis e Mostrar fotos no padrão .switch (como Configurações)
export const repItens = () => LS.get("reportItems", true);
const repCons = () => LS.get("reportCons", false);
export function viewReport() {
  const now = new Date();
  const p2 = (n) => String(n).padStart(2, "0");
  const when = `${p2(now.getDate())}/${p2(now.getMonth() + 1)}/${now.getFullYear()} às ${p2(now.getHours())}:${p2(now.getMinutes())}`;
  if (repSeguro()) return viewSeguro(when);
  const withItems = repItens();
  const nc = consOn() && D.consItems.length > 0;
  const withCons = nc && repCons();
  const withPhotos = (withItems || withCons) && LS.get("reportPhotos", true);
  const nb = D.bensItems.length > 0; // os bens (fora de casa) vêm numa seção à parte, com o total deles
  const day = `${now.getFullYear()}-${p2(now.getMonth() + 1)}-${p2(now.getDate())}`;
  // os gráficos da tela Gráficos: os que levam a uma ação e, no fim, «Onde está o valor» (aberto: o relatório é para ler e imprimir, e o PDF sai
  // igual)
  const graf = (id, icon, title, body) => `<section class="rep-g" id="rg-${id}"><h2>${secIc(icon)}${title}</h2>${body}</section>`;
  const charts = Object.fromEntries(graficosNovos().map((g) => [g.id, graf(g.id, g.icon, g.title, leadSinal(g) + g.body)]));
  const partes = D.pat.length ? ondeValor(chartData(), "rg", false) : "";
  // Sem os itens e sem os consumíveis, o Mostrar fotos fica à vista, com a escolha guardada, só de leitura (`leitura`: o porquê no title)
  const swBtn = (cls, inp, icon, label, on, leitura = "") => `<label class="btn rep-sw ${cls}${leitura ? " so-leitura" : ""}"${leitura ? ` aria-disabled="true" title="${esc(leitura)}"` : ""}>${ic(icon, "sm")}<span class="rep-sw-l">${label}</span><span class="switch"><input type="checkbox" role="switch" switch data-input="${inp}"${on ? " checked" : ""}${leitura ? " disabled" : ""}><span class="track"></span></span></label>`;
  const nTools = 3 + (nc ? 1 : 0);
  // A coluna da foto só quando algum item tem uma; as classes das colunas são do bloco do celular (style.css) e dão a largura de cada uma, a mesma
  // em todos os cômodos (o cols)
  const fotoDe = (it) => (withPhotos && it.photos && it.photos[0]) || "", thFoto = `<th class="t"><span class="sr">Foto</span></th>`;
  const tdFoto = (it) => `<td class="t">${fotoDe(it) ? `<img src="${esc(src(fotoDe(it)))}" alt="" width="44" height="44" loading="lazy" decoding="async">` : ""}</td>`;
  const tdNome = (it) => `<td class="c">${esc(tagOf(it))}</td><td class="n">${esc(it.name)}${it.details ? `<span class="d">${esc(snippet(it.details, 140))}</span>` : ""}${fotoDe(it) && (it.photoSrc || {})[fotoDe(it)] ? `<span class="d">Foto ilustrativa, de ${esc(siteOf(it.photoSrc[fotoDe(it)]))}</span>` : ""}</td>`;
  const cf = D.pat.some(fotoDe), cols = (zona) => `<colgroup>${cf ? '<col class="t">' : ""}<col class="c"><col>${zona ? '<col class="z">' : ""}<col class="q"><col class="v"></colgroup>`;
  const semFotos = withItems || withCons ? "" : nc ? "Ligue o Mostrar itens ou o Mostrar consumíveis para escolher." : "Ligue o Mostrar itens para escolher.";
  // O que se mostra fica no Filtros, que fecha pelo título, e só o Baixar PDF fora
  const repShut = altoFechado("rep-filtros"), repMostra = [withItems && "itens", withCons && "consumíveis", withPhotos && "fotos"].filter(Boolean).join(", ");
  const repVal = `${D.houseCount ? "Completo, " : ""}${repMostra ? `${D.houseCount ? "com" : "Com"} ${repMostra}` : `${D.houseCount ? "só" : "Só"} os números e os gráficos`}`;
  // cada cartão da Ordem dos cartões; um sem nada para mostrar não entra
  const lista = (r) => {
    const its = D.byRoom.get(r.id) || [];
    if (!withItems || !its.length) return "";
    const bens = r === D.bens, zc = zonesOn() && !bens;
    return `<section class="rep-room${bens ? " rep-bens" : ""}"><h2><span class="mt">${esc(r.code)}</span>${esc(r.name)}</h2>
          <p class="rs">${bens ? `${plural(its.length, "bem", "bens")} fora de casa` : plural(its.length, "item", "itens")}, ${money(D.roomTotals.get(r.id) || 0)}</p>
          <table class="rtable rcols">${cols(zc)}<thead><tr>${cf ? thFoto : ""}<th>Código</th><th>Item</th>${zc ? "<th>Zona</th>" : ""}<th class="r">Qtd.</th><th class="r">Valor</th></tr></thead><tbody>
          ${its.map((it) => `<tr>${cf ? tdFoto(it) : ""}${tdNome(it)}${zc ? `<td class="z">${esc(it.zone || "")}</td>` : ""}
            <td class="r q${qtyClean(it.qty) === "1" ? " um" : ""}">${esc(qtyClean(it.qty))}</td><td class="r v">${money(vl(it))}</td></tr>`).join("")}
          </tbody><tfoot><tr>${cf ? '<td class="t"></td>' : ""}<td colspan="${zc ? 4 : 3}">${bens ? "Total dos bens" : "Subtotal"}</td><td class="r">${money(D.roomTotals.get(r.id) || 0)}</td></tr></tfoot></table></section>`;
  };
  // «até 05/01», «acabou em 20/12»; Pela validade, «vence em 05/01», «venceu em 20/12» (sempre o dia: o papel não anda)
  const fimRel = (it) => (pelaValidade(it) ? `${faltam(valData(it)) < 0 ? "venceu em" : "vence em"} ${semAno(garBr(it.validade))}` : `${durFim(it) ? "acabou em" : "até"} ${ateCurto(it)}`);
  const listaCons = () => {
    const cr = D.cons || { code: "CON", name: "Consumíveis" };
    const its = D.consItems, cf = its.some(fotoDe);
    return `<section class="rep-room rep-cons-sec"><h2><span class="mt">${esc(cr.code)}</span>${esc(cr.name)}</h2>
          <p class="rs">${plural(its.length, "consumível", "consumíveis")}</p>
          <table class="rtable"><thead><tr>${cf ? thFoto : ""}<th>Código</th><th>Consumível</th><th>Categoria</th><th class="r">Duração</th></tr></thead><tbody>
          ${its.map((it) => `<tr>${cf ? tdFoto(it) : ""}${tdNome(it)}
            <td class="z">${esc(CCAT[it.cat] || "Outros")}</td><td class="r v">${durNum(it.dur) ? esc(durText(it.dur)) : "–"}${fimData(it) ? `<span class="d">${esc(fimRel(it))}</span>` : ""}</td></tr>`).join("")}
          </tbody><tfoot><tr>${cf ? '<td class="t"></td>' : ""}<td colspan="3">Total dos consumíveis</td><td class="r">${plural(its.length, "consumível", "consumíveis")}</td></tr></tfoot></table></section>`;
  };
  const C = {
    kpis: `<div class="kpis rtotal" style="${kpiN(moneyR(D.houseTotal), nb ? moneyR(D.bensTotal) : "")}">
        ${kpiCard("wallet", nb ? "Na casa" : "Patrimônio", moneyR(D.houseTotal))}
        ${kpiCard("package", "Itens", int(D.houseCount))}
        ${kpiCard("rooms", "Cômodos", int(D.rooms.length))}
        ${nb ? kpiCard("home", "Bens", moneyR(D.bensTotal)) : ""}
        ${nc ? kpiCard("drop", "Consumíveis", int(D.consItems.length)) : ""}
      </div>`,
    ...charts,
    valor: partes ? `<section class="rep-g rep-valor" id="rg-valor"><h2>${secIc("wallet")}Onde está o valor</h2><div class="valor-partes">${partes}</div></section>` : "",
    comodos: D.rooms.map(lista).join(""), bens: nb ? lista(D.bens) : "", cons: withCons ? listaCons() : "",
  };
  const st = S.settings || {};
  setREL_VISTOS(ordemGraficos(st.relatorio_ordem, REL_IDS).filter((id) => C[id]).map((id) => REL_CARTOES.find((x) => x[0] === id)));
  // Os gráficos em cartões com borda, como no ResolvIA, os de uma linha com a altura do maior; sem o mosaico, que deixava cada um com a sua altura.
  // Os seguidos na ordem ficam no mesmo quadro
  let corpo = "", quadro = "";
  const fecha = () => { if (quadro) corpo += `<div class="rep-graf">${quadro}</div>`; quadro = ""; };
  for (const id of graficosAMostrar(st, REL_IDS, "relatorio").filter((x) => C[x])) {
    if (charts[id]) quadro += C[id];
    else { fecha(); corpo += C[id]; }
  }
  fecha();
  return `
    <div class="rep-tools no-print">
      <div class="alto-lista"><button type="button" class="filtros-h" id="rep-filtros-h" tabindex="-1" data-act="rep-filtros" aria-expanded="${!repShut}">${ic("sliders", "sm")}<span>Filtros${repShut ? `<span class="filtros-val"> · ${repVal}</span>` : ""}</span>${ic("chev", "sm seta")}</button>
      <div class="sfilters rep-esc"${repShut ? " hidden" : ""}>${D.houseCount ? repTipo(false) : ""}
      <div class="rep-fil" style="--n:${nTools - 1}">
      ${swBtn("rep-itens", "rep-items", "list", "Mostrar itens", withItems)}
      ${nc ? swBtn("rep-cons", "rep-cons", "drop", "Mostrar consumíveis", withCons) : ""}
      ${swBtn("rep-fotos", "rep-photos", "image", "Mostrar fotos", withItems || withCons ? withPhotos : LS.get("reportPhotos", true), semFotos)}
      </div></div></div>
      ${/* Com todos os cartões escondidos não há o que baixar */ corpo || !(D.pat.length || nc) ? `<a class="btn primary rep-pdf" data-act="rep-pdf" href="${esc(reportPdfHref(withPhotos, withItems, withCons))}" download="inventario-${day}.pdf">${ic("download")}Baixar PDF</a>` : `<button type="button" class="btn primary rep-pdf" disabled>${ic("download")}Baixar PDF</button>`}
    </div>
    <article class="report">
      ${repCab(`${plural(D.houseCount, "item", "itens")} em ${plural(D.rooms.length, "cômodo", "cômodos")}${nc ? ` · ${plural(D.consItems.length, "consumível", "consumíveis")}` : ""}${deprecOn() ? " · valor de hoje" : ""} · ${when}`)}
      ${corpo || (D.pat.length || nc ? `<p class="muted ordem-vazio">Todos os cartões estão escondidos. Mostre algum em Ordem dos cartões.</p>` : "")}
      ${D.pat.length || nc ? "" : `<p class="muted">Nenhum item cadastrado.</p>`}
      ${MARCA}
    </article>
    <button type="button" class="ordem-fim no-print" data-act="rel-ordem">${ic("sliders-horizontal")}Ordem dos cartões</button>`;
}
