/* A ficha do item: recall, parecer, preço de mercado e novidades. */
import { API } from "../api/server.js";
import { whenShort } from "../components/ai-usage.js";
import { confirmBox, requestClose } from "../components/dialog.js";
import { AI_DISABLED, ofItem, researchDialog, researchSpecSheet, renderResearch } from "../components/research.js";
import { changeItem } from "../components/save-items.js";
import { fail, toast } from "../components/toast.js";
import { siteOf } from "../components/web-photos.js";
import { sheet } from "../core/router.js";
import { D, S, aiOn, appsOn, shortDate, isCons, pcOn, serpGroceryOn } from "../core/state.js";
import { $, RS, ic, money, norm, parseMoney } from "../helpers/format.js";
import { draw, asText, html, valorVivo } from "../shared/lit.js";
import { paintAppsDet } from "./phone-apps.js";
import { newsCount, newsNew, putNews, renderNews, seenNews, noNew } from "./research-news.js";
import { newsOv } from "./research.js";

// Novidades do produto: a IA com busca na web traz as 3 mais recentes (atualizações, lançamentos, modelo novo, recalls e
// fim de suporte), cada uma com a fonte. O resultado fica guardado no servidor: a ficha mostra direto, sem chamar a IA.
const NEWS_KIND = { atualizacao: "Atualização", lancamento: "Lançamento", sucessor: "Modelo novo", recall: "Recall", suporte: "Fim de suporte", outro: "Novidade" };
const MONTH = ["jan.", "fev.", "mar.", "abr.", "maio", "jun.", "jul.", "ago.", "set.", "out.", "nov.", "dez."];
export const newsDate = (d) => {
  const [y, m, day] = String(d || "").split("-");
  if (!y) return "";
  return day ? `${+day} ${MONTH[+m - 1]} ${y}` : m ? `${MONTH[+m - 1]} ${y}` : y;
};
function newsListHtml(r, it) {
  const list = (r.news && r.news.novidades) || [], prod = (r.news && r.news.produto) || "";
  return html`${list.length ? html`<ul class="news">${list.map((x) => html`<li>
        <div class="news-meta">${x.nova ? html`<span class="pill new-button">Nova</span>` : ""}<span class="pill${x.tipo === "recall" ? " warn" : ""}">${NEWS_KIND[x.tipo] || "Novidade"}</span>${x.boato ? html`<span class="pill">Boato</span>` : ""}${x.data ? html`<span class="news-date">${newsDate(x.data)}</span>` : ""}</div>
        <b>${x.titulo}</b>${x.resumo ? html`<p>${x.resumo}</p>` : ""}
        <a href="${x.fonte}" target="_blank" rel="noopener noreferrer">${x.site || siteOf(x.fonte)}</a></li>`)}</ul>`
    : html`<p class="muted news-none">${r.news && r.news.apagadas ? "Nada novo além do que você apagou." : "Nada novo nos últimos 12 meses."}</p>`}
      <p class="muted news-foot">${r.example ? "Exemplo simulado da prévia. " : ""}Buscado ${whenShort(r.at)}${prod && norm(prod) !== norm(it.name) ? `, como ${asText(prod)}` : ""}.</p>`;
}
// na ficha: o que já foi conferido aparece direto; Novidades (ou Buscar de novo) procura ali mesmo. A busca segue no servidor se a ficha fechar, e o
// resultado fica guardado. -- Recursos: a IA diz o que o equipamento tem (funções, modos, conexões), em Eletrônicos, Utilidades e Veículos, só com a
// IA ligada. Fica guardado no servidor até o item mudar; Ver de novo pergunta outra vez. -- Manual e recall: a busca com fonte (o Gemini com a busca
// do Google; Ou o Claude com a busca na web, st.ia) acha o manual oficial e os recalls no Brasil de um item da casa ou de um bem com a marca e o
// modelo, com as fontes. A resposta fica 30 dias no servidor (por marca e modelo); «Guardar o link do manual» grava na ficha só com o toque (nada é
// guardado sozinho).
export const searchOn = () => aiOn() && !!S.busca && S.busca.modo !== "desligado";
export const manualOn = (it) => searchOn() && !isCons(it.room);
export const IMAN = { id: null, was: "", st: null, gen: 0 };
// as fontes de uma pesquisa da IA, sempre assim: uma lista, no fim da resposta (cada uma {url, titulo ou site})
export const sourcesHtml = (fs) => (fs && fs.length ? html`<p class="manual-sources-h">${fs.length === 1 ? "Fonte" : "Fontes"}</p><ul class="manual-sources">${fs.map((f) => html`<li>${externalLink(f.url, f.titulo || f.site)}</li>`)}</ul>` : "");
export const externalLink = (url, txt, iconName = "") => html`<a href="${url}" target="_blank" rel="noopener noreferrer">${iconName ? ic(iconName, "sm") : ""}${txt || siteOf(url)}</a>`;
export const recBody = (r) => html`<ul class="rec-list">${(r.recursos || []).map((x) => html`<li><b>${x.nome}</b>${x.detalhe ? html`<span>${x.detalhe}</span>` : ""}</li>`)}</ul>${sourcesHtml(r.fonte ? [{ url: r.fonte, site: r.site }] : [])}`;
export const IREC = researchSpecSheet({ ato: "item-rec", rota: "api/recursos", titulo: "Recursos", icone: "sliders", vazio: () => "Funções, modos e conexões deste modelo.", botao: () => ["spark", "Ver recursos"],
  procurando: "Procurando os recursos…", guardado: (r) => r && r.recursos && r.recursos.length, didFind: (st) => st.rec, corpo: recBody });
// Avaliar com IA, na ficha de um consumível: a nota, se vale a pena, os pontos fortes e fracos, como render mais, outras opções e o preço de hoje,
// pela busca na web; fica guardado até o item mudar, como os Recursos
export const parOn = (it) => aiOn() && isCons(it.room);
export const IPAR = researchSpecSheet({ ato: "item-par", rota: "api/parecer", titulo: "Parecer da IA", icone: "star", vazio: () => "Qualidade, pontos fortes e fracos, dicas e outras opções, pelas avaliações na internet.", botao: () => ["spark", "Avaliar com IA"],
  procurando: "Avaliando…", guardado: (r) => r && (r.resumo || (r.fortes || []).length), didFind: (st) => st.parecer, corpo: (p) => parBody(p) });
const stars = (n) => html`<span class="research-note" aria-label="Nota ${String(n).replace(".", ",")} de 5">${[1, 2, 3, 4, 5].map((k) => html`<span class="${n >= k ? "on" : n >= k - 0.5 ? "half" : ""}">${ic("star", "sm")}</span>`)}<b>${String(n).replace(".", ",")}</b></span>`;
// o parecer (na ficha e na janela das Pesquisas da IA): a nota, o resumo, o preço, os pontos fortes e fracos, as dicas e as fontes
export function parBody(p) {
  const itemList = (icon, title, xs) => xs && xs.length ? html`<div class="research-block"><b>${ic(icon, "sm")}${title}</b><ul>${xs.map((x) => html`<li>${x}</li>`)}</ul></div>` : "";
  const alts = (p.alternativas || []).length ? html`<div class="research-block"><b>${ic("layers", "sm")}Outras opções</b><ul>${p.alternativas.map((a) => html`<li><span class="research-alt">${a.nome}</span>${a.porque ? ` · ${asText(a.porque)}` : ""}</li>`)}</ul></div>` : "";
  return html`<div class="pair">
        ${p.nota ? stars(p.nota) : ""}
        ${p.resumo ? html`<p class="research-summary">${p.resumo}</p>` : ""}
        ${p.preco ? html`<p class="research-price">${ic("receipt", "sm")}<span>Preço hoje: <b>${p.preco}</b></span></p>` : ""}
        ${itemList("check", "Pontos fortes", p.fortes)}${itemList("alert", "Pontos fracos", p.fracos)}${itemList("info", "Dicas", p.dicas)}${alts}
        ${p.at ? html`<p class="research-in">Avaliado em ${shortDate(p.at.slice(0, 10))}</p>` : ""}${sourcesHtml(p.fontes)}</div>`;
}
// A Tabela FIPE de um veículo (o valor do mês pela BrasilAPI, guardado no servidor por uma semana): na ficha, o valor e de quando é a tabela, e o
// Usar este valor (o valor do bem só muda por esse botão, com o Desfazer)
const IFIPE = {};
export function loadItemFipe(it) {
  const paint = () => {
    const dd = $('[data-slot="fipe"]', sheet ? sheet.dlg : document), r = IFIPE[it.id];
    if (!dd || !r || (sheet && sheet.itemId !== it.id)) return;
    const cur = D.itemById.get(it.id) || it;
    if (r.erro) { draw(`${it.fipe} · ${it.fipeYear || ""} · ${r.erro}`, dd); return; }
    if (!r.valor) { draw(`${it.fipe} · sem o ano ${it.fipeYear || ""} na tabela`, dd); return; }
    draw(html`<b data-slot="fipe-valor">${money(r.valor)}</b> · ${r.mes || ""}${r.lido ? ` · lido em ${shortDate(r.lido)}` : ""}${Math.abs((+cur.value || 0) - r.valor) >= 0.005 ? html`<button type="button" class="btn fipe-use" data-act="fipe-usar" data-id="${it.id}">${ic("check", "sm")}Usar este valor</button>` : ""}`, dd);
  };
  if (IFIPE[it.id] && IFIPE[it.id].de === `${it.fipe} ${it.fipeYear}`) { paint(); return; }
  API.get(`api/fipe?item=${encodeURIComponent(it.id)}`).then((r) => { IFIPE[it.id] = { ...r, de: `${it.fipe} ${it.fipeYear}` }; paint(); })
    .catch((e) => { IFIPE[it.id] = { erro: (e && e.message) || "sem resposta agora", de: "" }; paint(); });
}
// o Usar este valor (o da Tabela FIPE e o do preço de mercado: só muda quando a pessoa toca)
export const useValue = (it, value) => (it && value > 0 ? changeItem(it, { value: value }, { value: it.value }, `Valor: ${money(value)}`) : undefined);
export const useFipe = (it) => useValue(it, (IFIPE[it.id] || {}).valor);
// Preço de mercado (usado no Brasil), na ficha de qualquer item da casa ou bem, só com a IA ligada; fica guardado até o item mudar. Usar este valor
// muda o valor gravado só quando a pessoa toca, com Desfazer (como a Tabela FIPE).
export const marketOn = (it) => (aiOn() || serpGroceryOn()) && !isCons(it.room);
export const IMARKET = researchSpecSheet({ ato: "item-merc", rota: "api/mercado", titulo: "Preço de mercado", icone: "wallet", vazio: () => marketOf(), botao: () => [serpGroceryOn() ? "search" : "spark", "Buscar preço de mercado"],
  procurando: "Pesquisando preço de mercado…", disabled: () => (aiOn() || serpGroceryOn() ? "" : "Ligue a IA ou o SerpApi em Mais › Configurações › Integrações."),
  guardado: (r) => r && r.preco_medio, didFind: (st) => st.mercado, corpo: (m, it) => marketBody(m, it) });
// pelo parseMoney: «1.234» sem a vírgula é mil duzentos e trinta e quatro (virava R$ 1,23)
export const parseGroceryValue = (raw) => { const v = parseMoney(raw); return v > 0 ? v : NaN; };
// os anúncios do preço, cada um com a condição (Usado ou Novo), o valor e a loja; a fonte da IA, só o nome
const marketSources = (fs) => ((fs || []).some((f) => f.cond) ? html`<p class="manual-sources-h">Anúncios</p><ul class="manual-sources">${fs.map((f) => html`<li>${externalLink(f.url, f.titulo || f.site)}
      <span class="market-cond"><b>${f.cond === "usado" ? "Usado" : "Novo"}</b>${[f.preco ? money(f.preco) : "", f.loja].filter(Boolean).map((x) => ` · ${x}`).join("")}</span></li>`)}</ul>` : sourcesHtml(fs));
export const marketOf = () => (serpGroceryOn() ? "Preço médio de um usado no Brasil, pelos anúncios do Mercado Livre e do Google Shopping." : "Preço médio de um usado no Brasil, pesquisado pela IA na internet.");
export function marketBody(m, it) {
  const cur = (it && D.itemById.get(it.id)) || it;
  const band = m.preco_min && m.preco_max ? html`<p class="research-price">${ic("tag", "sm")}<span>Faixa encontrada: <b>${money(m.preco_min)} a ${money(m.preco_max)}</b></span></p>` : "";
  const valDefault = m.preco_medio ? (+m.preco_medio).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 }) : "";
  const use = cur && m.preco_medio
    ? html`<div class="market-use-row">
          <div class="market-inp-wrap"><span class="market-rs" aria-hidden="true">R$</span><input type="text" inputmode="decimal" class="input market-inp" data-merc-val .value=${valorVivo(valDefault)} placeholder="${valDefault}" aria-label="Valor para aplicar no item"></div>
          <button type="button" class="btn market-use-btn" data-act="merc-usar" data-id="${cur.id}" data-v="${String(m.preco_medio)}">${ic("check", "sm")}Usar este valor</button>
        </div>` : "";
  return html`<div class="pair">
      ${m.preco_medio ? html`<div class="market-val"><b>${money(m.preco_medio)}</b><span>preço médio de um usado no Brasil</span></div>` : ""}
      ${band}${use}
      ${m.resumo ? html`<p class="research-summary">${asText(m.resumo).replace(/R\$ (?=\d)/g, RS)}</p>` : ""}
      ${m.at ? html`<p class="research-in">Pesquisado em ${shortDate(m.at.slice(0, 10))}</p>` : ""}${marketSources(m.fontes)}</div>`;
}
const newOf = (st) => ({ news: st.news, at: new Date().toISOString(), example: !!st.example });
function putNew(it, r) { if (newsOv) { newsOv.itens = { ...(newsOv.itens || {}), [it.id]: r }; renderNews(); } return r; }
export const INEWS = researchSpecSheet({ ato: "item-news", rota: "api/news", titulo: "Novidades", icone: "spark", vazio: () => "Atualizações, recalls e modelos novos.", botao: () => ["search", "Buscar novidades"],
  procurando: "Procurando novidades…", guardado: (r) => r && r.news, didFind: (st, it) => putNew(it, newOf(st)), corpo: (r, it) => newsListHtml(r, it), deletable: (r) => newsCount(r), pinta: () => paintItemNews() });
// Apagar as novidades de um equipamento (na ficha e na janela das Novidades): somem dele e dos outros cômodos com o mesmo, e não voltam nas próximas
// conferências; o que sair de novo aparece
const DELETE_NEW = { title: "Apagar as novidades?", body: "As novidades apagadas não voltam quando a IA conferir de novo.", ok: "Apagar", danger: true };
export async function dismissNews(it) {
  if (!await confirmBox(DELETE_NEW)) return null;
  try {
    const r = await API.del(`api/news?item=${encodeURIComponent(it.id)}`);
    if (newsOv) { try { putNews(await API.get("api/news")); } catch { /* fica a lista de antes */ } renderNews(); }
    if (INEWS.id === it.id) { INEWS.st = r && r.news ? { r } : null; paintItemNews(); }
    toast("Novidades apagadas.");
    return r;
  } catch (e) { fail(e); return null; }
}
// Na ficha, a novidade conta como lida quando a lista aparece na tela.
let newsWatcher = null;
function paintItemNews() {
  if (newsWatcher) newsWatcher.disconnect();
  const where = renderResearch(INEWS);
  if (!where) return;
  const { slot, it } = where;
  const r = INEWS.st && INEWS.st.r, li = newsNew(r) && $(".news > li", slot);
  if (!li) return;
  const eye = newsWatcher = new IntersectionObserver((xs) => {
    if (!xs.some((x) => x.intersectionRatio >= .5)) return;
    eye.disconnect();
    seenNews({ item: it.id }, r);
    if (INEWS.st && INEWS.st.r === r) INEWS.st = { ...INEWS.st, r: noNew(r), visto: true };
  }, { threshold: .5 });
  eye.observe(li);
}
// Guardada, da linha do Agora: o que o servidor tem agora (a lista daqui pode ser de antes), sem chamar a IA
const storedNews = (src) => API.get(`api/news?${src}`).then((r) => { if (!r.news) throw new Error("Estas novidades não estão mais guardadas."); return r; });
// o que já foi conferido fica guardado no servidor: abre na hora, sem chamar a IA
function openStored(j, src) { j.mostra(html`<p class="muted">Carregando…</p>`, false); j.abre(storedNews(src), (e) => j.erro(e.message)); }
export function openNews(it, stored = false) {
  if (!aiOn()) { toast(AI_DISABLED); return; }
  researchDialog({ titulo: "Novidades", icone: "spark", slot: "news", nome: it.name, item: it, giro: " lg", procurando: "Procurando novidades…", rota: "api/news", pedido: () => ({ item: it.id }),
    didFind: (st) => putNew(it, newOf(st)), corpo(r) { seenNews({ item: it.id }, r); return [newsListHtml(r, it), newsCount(r)]; }, apagar: () => dismissNews(it),
    inicio(j) {
      const saved = !stored && newsOv && newsOv.itens && newsOv.itens[it.id];
      if (saved) j.pinta(saved);
      else if (stored) openStored(j, ofItem(it));
      else j.abre(API.get("api/news").then((ov) => { putNews(ov); return (ov.itens || {})[it.id]; }));
    } });
}
// a janela de um app do celular: as novidades guardadas (ou a busca, se ainda não foi conferido), Buscar de novo e Deixar de fora; um deixado de
// fora mostra só o Acompanhar, que volta a conferir
export function openAppNews(a0, stored = false) {
  if (a0.pc ? !pcOn() : !appsOn()) return;
  let a = a0;
  const update = (fn) => { // o app na lista das Novidades, sem ler tudo de novo
    const L = (a.pc ? newsOv && newsOv.pc && newsOv.pc.lista : newsOv && newsOv.apps && newsOv.apps.lista) || [];
    const k = L.findIndex((x) => x.pacote === a.pacote);
    if (k >= 0) { L[k] = a = fn(L[k]); renderNews(); paintAppsDet(); }
  };
  async function choose(follow, j) {
    try { putNews(await API.put("api/news/app", { pacote: a.pacote, acompanhar: follow })); }
    catch (e) { fail(e); return; }
    renderNews();
    paintAppsDet();
    if (follow) { a = { ...a, conferir: true, manual: true }; j.busca(); return; }
    requestClose(j.entry, { force: true });
    toast(`${a.nome}: deixado de fora`);
  }
  researchDialog({ titulo: "Novidades", icone: "spark", slot: "news", nome: a.nome, giro: " lg", procurando: "Procurando novidades…", rota: "api/news", post: "api/news/app", pedido: () => ({ pacote: a.pacote }),
    pe: html`<button type="button" class="btn" data-outside hidden>${ic("archive")}Deixar de fora</button><button type="button" class="btn primary" data-dentro hidden>${ic("plus")}Acompanhar</button>`,
    aoMostrar(isReady, dlg) { $("[data-outside]", dlg).hidden = !isReady || !!a.pc; $("[data-dentro]", dlg).hidden = true; },
    didFind(st) { const r = newOf(st); update((x) => ({ ...x, res: r })); return r; },
    corpo(r) { seenNews({ pacote: a.pacote }, r); return [newsListHtml(r, { name: a.nome }), newsCount(r)]; },
    // Apagar as novidades do app (como as de um equipamento): não voltam nas próximas conferências
    async apagar() {
      if (!await confirmBox(DELETE_NEW)) return null;
      try {
        const r = await API.del(`api/news?pacote=${encodeURIComponent(a.pacote)}`);
        update((x) => ({ ...x, res: r }));
        toast("Novidades apagadas.");
        return r;
      } catch (e) { fail(e); return null; }
    },
    clique(e, j) { if (e.target.closest("[data-outside]")) choose(false, j); if (e.target.closest("[data-dentro]")) choose(true, j); },
    inicio(j) {
      if (a.res) j.pinta(a.res);
      else if (stored) openStored(j, `pacote=${encodeURIComponent(a.pacote)}`); // Da linha do Agora
      else if (a.conferir === false) { draw(html`<p class="muted">Deixado de fora das novidades.</p>`, j.slot); $("[data-dentro]", j.dlg).hidden = false; }
      else j.busca();
    } });
}
