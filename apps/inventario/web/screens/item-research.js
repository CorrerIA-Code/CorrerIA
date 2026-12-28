/* A ficha do item: recall, parecer, preço de mercado e novidades. */
import { API } from "../api/server.js";
import { whenShort } from "../components/ai-usage.js";
import { confirmBox, requestClose } from "../components/dialog.js";
import { IA_DESLIGADA, deItem, janelaPesq, pesqFicha, pintaPesq } from "../components/research.js";
import { mudaItem } from "../components/save-items.js";
import { fail, toast } from "../components/toast.js";
import { siteOf } from "../components/web-photos.js";
import { sheet } from "../core/router.js";
import { D, S, aiOn, appsOn, dataCurta, isCons, pcOn, serpMercOn } from "../core/state.js";
import { $, RS, esc, ic, money, norm, parseMoney } from "../helpers/format.js";
import { paintAppsDet } from "./phone-apps.js";
import { newsCount, newsNew, poeNews, renderNews, seenNews, semNova } from "./research-news.js";
import { newsOv } from "./research.js";

// Novidades do produto: a IA com busca na web traz as 3 mais recentes (atualizações, lançamentos, modelo novo, recalls e
// fim de suporte), cada uma com a fonte. O resultado fica guardado no servidor: a ficha mostra direto, sem chamar a IA.
const NEWS_KIND = { atualizacao: "Atualização", lancamento: "Lançamento", sucessor: "Modelo novo", recall: "Recall", suporte: "Fim de suporte", outro: "Novidade" };
const MES = ["jan.", "fev.", "mar.", "abr.", "maio", "jun.", "jul.", "ago.", "set.", "out.", "nov.", "dez."];
export const newsDate = (d) => {
  const [y, m, day] = String(d || "").split("-");
  if (!y) return "";
  return day ? `${+day} ${MES[+m - 1]} ${y}` : m ? `${MES[+m - 1]} ${y}` : y;
};
function newsListHtml(r, it) {
  const list = (r.news && r.news.novidades) || [], prod = (r.news && r.news.produto) || "";
  return `${list.length ? `<ul class="news">${list.map((x) => `<li>
        <div class="news-meta">${x.nova ? `<span class="pill nova">Nova</span>` : ""}<span class="pill${x.tipo === "recall" ? " warn" : ""}">${esc(NEWS_KIND[x.tipo] || "Novidade")}</span>${x.boato ? `<span class="pill">Boato</span>` : ""}${x.data ? `<span class="news-date">${esc(newsDate(x.data))}</span>` : ""}</div>
        <b>${esc(x.titulo)}</b>${x.resumo ? `<p>${esc(x.resumo)}</p>` : ""}
        <a href="${esc(x.fonte)}" target="_blank" rel="noopener noreferrer">${esc(x.site || siteOf(x.fonte))}</a></li>`).join("")}</ul>`
    : `<p class="muted news-none">${r.news && r.news.apagadas ? "Nada novo além do que você apagou." : "Nada novo nos últimos 12 meses."}</p>`}
      <p class="muted news-foot">${r.example ? "Exemplo simulado da prévia. " : ""}Buscado ${esc(whenShort(r.at))}${prod && norm(prod) !== norm(it.name) ? `, como ${esc(prod)}` : ""}.</p>`;
}
// na ficha: o que já foi conferido aparece direto; Novidades (ou Buscar de novo) procura ali mesmo. A busca segue no servidor se a ficha fechar, e o
// resultado fica guardado. -- Recursos: a IA diz o que o equipamento tem (funções, modos, conexões), em Eletrônicos, Utilidades e Veículos, só com a
// IA ligada. Fica guardado no servidor até o item mudar; Ver de novo pergunta outra vez. -- Manual e recall: a busca com fonte (o Gemini com a busca
// do Google; Ou o Claude com a busca na web, st.ia) acha o manual oficial e os recalls no Brasil de um item da casa ou de um bem com a marca e o
// modelo, com as fontes. A resposta fica 30 dias no servidor (por marca e modelo); «Guardar o link do manual» grava na ficha só com o toque (nada é
// guardado sozinho).
export const buscaOn = () => aiOn() && !!S.busca && S.busca.modo !== "desligado";
export const manualOn = (it) => buscaOn() && !isCons(it.room);
export const IMAN = { id: null, st: null, gen: 0 };
// as fontes de uma pesquisa da IA, sempre assim: uma lista, no fim da resposta (cada uma {url, titulo ou site})
export const fontesHtml = (fs) => (fs && fs.length ? `<p class="man-fontes-h">${fs.length === 1 ? "Fonte" : "Fontes"}</p><ul class="man-fontes">${fs.map((f) => `<li>${linkFora(f.url, f.titulo || f.site)}</li>`).join("")}</ul>` : "");
export const linkFora = (url, txt, icone = "") => `<a href="${esc(url)}" target="_blank" rel="noopener noreferrer">${icone ? ic(icone, "sm") : ""}${esc(txt || siteOf(url))}</a>`;
export const recBody = (r) => `<ul class="rec-list">${(r.recursos || []).map((x) => `<li><b>${esc(x.nome)}</b>${x.detalhe ? `<span>${esc(x.detalhe)}</span>` : ""}</li>`).join("")}</ul>${fontesHtml(r.fonte ? [{ url: r.fonte, site: r.site }] : [])}`;
export const IREC = pesqFicha({ ato: "item-rec", rota: "api/recursos", titulo: "Recursos", icone: "sliders", vazio: () => "Funções, modos e conexões deste modelo.", botao: () => ["spark", "Ver recursos"],
  procurando: "Procurando os recursos…", guardado: (r) => r && r.recursos && r.recursos.length, achou: (st) => st.rec, corpo: recBody });
// Avaliar com IA, na ficha de um consumível: a nota, se vale a pena, os pontos fortes e fracos, como render mais, outras opções e o preço de hoje,
// pela busca na web; fica guardado até o item mudar, como os Recursos
export const parOn = (it) => aiOn() && isCons(it.room);
export const IPAR = pesqFicha({ ato: "item-par", rota: "api/parecer", titulo: "Parecer da IA", icone: "star", vazio: () => "Qualidade, pontos fortes e fracos, dicas e outras opções, pelas avaliações na internet.", botao: () => ["spark", "Avaliar com IA"],
  procurando: "Avaliando…", guardado: (r) => r && (r.resumo || (r.fortes || []).length), achou: (st) => st.parecer, corpo: (p) => parBody(p) });
const estrelas = (n) => `<span class="par-nota" aria-label="Nota ${String(n).replace(".", ",")} de 5">${[1, 2, 3, 4, 5].map((k) => `<span class="${n >= k ? "on" : n >= k - 0.5 ? "meia" : ""}">${ic("star", "sm")}</span>`).join("")}<b>${String(n).replace(".", ",")}</b></span>`;
// o parecer (na ficha e na janela das Pesquisas da IA): a nota, o resumo, o preço, os pontos fortes e fracos, as dicas e as fontes
export function parBody(p) {
  const lista = (icon, titulo, xs) => xs && xs.length ? `<div class="par-bloco"><b>${ic(icon, "sm")}${titulo}</b><ul>${xs.map((x) => `<li>${esc(x)}</li>`).join("")}</ul></div>` : "";
  const alts = (p.alternativas || []).length ? `<div class="par-bloco"><b>${ic("layers", "sm")}Outras opções</b><ul>${p.alternativas.map((a) => `<li><span class="par-alt">${esc(a.nome)}</span>${a.porque ? ` · ${esc(a.porque)}` : ""}</li>`).join("")}</ul></div>` : "";
  return `<div class="par">
        ${p.nota ? estrelas(p.nota) : ""}
        ${p.resumo ? `<p class="par-resumo">${esc(p.resumo)}</p>` : ""}
        ${p.preco ? `<p class="par-preco">${ic("receipt", "sm")}<span>Preço hoje: <b>${esc(p.preco)}</b></span></p>` : ""}
        ${lista("check", "Pontos fortes", p.fortes)}${lista("alert", "Pontos fracos", p.fracos)}${lista("info", "Dicas", p.dicas)}${alts}
        ${p.at ? `<p class="par-em">Avaliado em ${esc(dataCurta(p.at.slice(0, 10)))}</p>` : ""}${fontesHtml(p.fontes)}</div>`;
}
// A Tabela FIPE de um veículo (o valor do mês pela BrasilAPI, guardado no servidor por uma semana): na ficha, o valor e de quando é a tabela, e o
// Usar este valor (o valor do bem só muda por esse botão, com o Desfazer)
const IFIPE = {};
export function loadItemFipe(it) {
  const paint = () => {
    const dd = $('[data-slot="fipe"]', sheet ? sheet.dlg : document), r = IFIPE[it.id];
    if (!dd || !r || (sheet && sheet.itemId !== it.id)) return;
    const cur = D.itemById.get(it.id) || it;
    if (r.erro) { dd.textContent = `${it.fipe} · ${it.fipeYear || ""} · ${r.erro}`; return; }
    if (!r.valor) { dd.textContent = `${it.fipe} · sem o ano ${it.fipeYear || ""} na tabela`; return; }
    dd.innerHTML = `<b data-slot="fipe-valor">${esc(money(r.valor))}</b> · ${esc(r.mes || "")}${Math.abs((+cur.value || 0) - r.valor) >= 0.005 ? `<button type="button" class="btn fipe-usar" data-act="fipe-usar" data-id="${esc(it.id)}">${ic("check", "sm")}Usar este valor</button>` : ""}`;
  };
  if (IFIPE[it.id] && IFIPE[it.id].de === `${it.fipe} ${it.fipeYear}`) { paint(); return; }
  API.get(`api/fipe?item=${encodeURIComponent(it.id)}`).then((r) => { IFIPE[it.id] = { ...r, de: `${it.fipe} ${it.fipeYear}` }; paint(); })
    .catch((e) => { IFIPE[it.id] = { erro: (e && e.message) || "sem resposta agora", de: "" }; paint(); });
}
// o Usar este valor (o da Tabela FIPE e o do preço de mercado: só muda quando a pessoa toca)
export const usarValor = (it, valor) => (it && valor > 0 ? mudaItem(it, { value: valor }, { value: it.value }, `Valor: ${money(valor)}`) : undefined);
export const usarFipe = (it) => usarValor(it, (IFIPE[it.id] || {}).valor);
// Preço de mercado (usado no Brasil), na ficha de qualquer item da casa ou bem, só com a IA ligada; fica guardado até o item mudar. Usar este valor
// muda o valor gravado só quando a pessoa toca, com Desfazer (como a Tabela FIPE).
export const mercOn = (it) => (aiOn() || serpMercOn()) && !isCons(it.room);
export const IMERC = pesqFicha({ ato: "item-merc", rota: "api/mercado", titulo: "Preço de mercado", icone: "wallet", vazio: () => mercDe(), botao: () => [serpMercOn() ? "search" : "spark", "Buscar preço de mercado"],
  procurando: "Pesquisando preço de mercado…", desligada: () => (aiOn() || serpMercOn() ? "" : "Ligue a IA ou o SerpApi em Mais › Configurações › Integrações."),
  guardado: (r) => r && r.preco_medio, achou: (st) => st.mercado, corpo: (m, it) => mercBody(m, it) });
// pelo parseMoney: «1.234» sem a vírgula é mil duzentos e trinta e quatro (virava R$ 1,23)
export const parseMercValor = (raw) => { const v = parseMoney(raw); return v > 0 ? v : NaN; };
// EC-R45: os anúncios do preço, cada um com a condição (Usado ou Novo), o valor e a loja; a fonte da IA, só o nome
const mercFontes = (fs) => ((fs || []).some((f) => f.cond) ? `<p class="man-fontes-h">Anúncios</p><ul class="man-fontes">${fs.map((f) => `<li>${linkFora(f.url, f.titulo || f.site)}
      <span class="merc-cond"><b>${f.cond === "usado" ? "Usado" : "Novo"}</b>${esc([f.preco ? money(f.preco) : "", f.loja].filter(Boolean).map((x) => ` · ${x}`).join(""))}</span></li>`).join("")}</ul>` : fontesHtml(fs));
export const mercDe = () => (serpMercOn() ? "Preço médio de um usado no Brasil, pelos anúncios do Mercado Livre e do Google Shopping." : "Preço médio de um usado no Brasil, pesquisado pela IA na internet.");
export function mercBody(m, it) {
  const cur = (it && D.itemById.get(it.id)) || it;
  const faixa = m.preco_min && m.preco_max ? `<p class="par-preco">${ic("tag", "sm")}<span>Faixa encontrada: <b>${esc(money(m.preco_min))} a ${esc(money(m.preco_max))}</b></span></p>` : "";
  const valPadrao = m.preco_medio ? (+m.preco_medio).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 }) : "";
  const usar = cur && m.preco_medio
    ? `<div class="merc-usar-row">
          <div class="merc-inp-wrap"><span class="merc-rs" aria-hidden="true">R$</span><input type="text" inputmode="decimal" class="input merc-inp" data-merc-val value="${esc(valPadrao)}" placeholder="${esc(valPadrao)}" aria-label="Valor para aplicar no item"></div>
          <button type="button" class="btn merc-usar-btn" data-act="merc-usar" data-id="${esc(cur.id)}" data-v="${esc(String(m.preco_medio))}">${ic("check", "sm")}Usar este valor</button>
        </div>` : "";
  return `<div class="par">
      ${m.preco_medio ? `<div class="merc-val"><b>${esc(money(m.preco_medio))}</b><span>preço médio de um usado no Brasil</span></div>` : ""}
      ${faixa}${usar}
      ${m.resumo ? `<p class="par-resumo">${esc(m.resumo).replace(/R\$ (?=\d)/g, RS)}</p>` : ""}
      ${m.at ? `<p class="par-em">Pesquisado em ${esc(dataCurta(m.at.slice(0, 10)))}</p>` : ""}${mercFontes(m.fontes)}</div>`;
}
const novasDe = (st) => ({ news: st.news, at: new Date().toISOString(), example: !!st.example });
function poeNovas(it, r) { if (newsOv) { newsOv.itens = { ...(newsOv.itens || {}), [it.id]: r }; renderNews(); } return r; }
export const INEWS = pesqFicha({ ato: "item-news", rota: "api/news", titulo: "Novidades", icone: "spark", vazio: () => "Atualizações, recalls e modelos novos.", botao: () => ["search", "Buscar novidades"],
  procurando: "Procurando novidades…", guardado: (r) => r && r.news, achou: (st, it) => poeNovas(it, novasDe(st)), corpo: (r, it) => newsListHtml(r, it), apagavel: (r) => newsCount(r), pinta: () => paintItemNews() });
// Apagar as novidades de um equipamento (na ficha e na janela das Novidades): somem dele e dos outros cômodos com o mesmo, e não voltam nas próximas
// conferências; o que sair de novo aparece
const APAGA_NOVAS = { title: "Apagar as novidades?", body: "As novidades apagadas não voltam quando a IA conferir de novo.", ok: "Apagar", danger: true };
export async function dismissNews(it) {
  if (!await confirmBox(APAGA_NOVAS)) return null;
  try {
    const r = await API.del(`api/news?item=${encodeURIComponent(it.id)}`);
    if (newsOv) { try { poeNews(await API.get("api/news")); } catch { /* fica a lista de antes */ } renderNews(); }
    if (INEWS.id === it.id) { INEWS.st = r && r.news ? { r } : null; paintItemNews(); }
    toast("Novidades apagadas.");
    return r;
  } catch (e) { fail(e); return null; }
}
// Na ficha, a novidade conta como lida quando a lista aparece na tela. Antes, abrir a ficha já contava, também com ela lá embaixo, e a linha saía do
// Agora sem ninguém ver
let inewsOlho = null;
function paintItemNews() {
  if (inewsOlho) inewsOlho.disconnect();
  const onde = pintaPesq(INEWS);
  if (!onde) return;
  const { slot, it } = onde;
  const r = INEWS.st && INEWS.st.r, li = newsNew(r) && $(".news > li", slot);
  if (!li) return;
  const olho = inewsOlho = new IntersectionObserver((xs) => {
    if (!xs.some((x) => x.intersectionRatio >= .5)) return;
    olho.disconnect();
    seenNews({ item: it.id }, r);
    if (INEWS.st && INEWS.st.r === r) INEWS.st = { ...INEWS.st, r: semNova(r), visto: true };
  }, { threshold: .5 });
  olho.observe(li);
}
// Guardada, da linha do Agora: o que o servidor tem agora (a lista daqui pode ser de antes), sem chamar a IA
const novasGuardadas = (de) => API.get(`api/news?${de}`).then((r) => { if (!r.news) throw new Error("Estas novidades não estão mais guardadas."); return r; });
// o que já foi conferido fica guardado no servidor: abre na hora, sem chamar a IA
function abreGuardadas(j, de) { j.mostra(`<p class="muted">Carregando…</p>`, false); j.abre(novasGuardadas(de), (e) => j.erro(e.message)); }
export function openNews(it, guardada = false) {
  if (!aiOn()) { toast(IA_DESLIGADA); return; }
  janelaPesq({ titulo: "Novidades", icone: "spark", slot: "news", nome: it.name, item: it, giro: " lg", procurando: "Procurando novidades…", rota: "api/news", pedido: () => ({ item: it.id }),
    achou: (st) => poeNovas(it, novasDe(st)), corpo(r) { seenNews({ item: it.id }, r); return [newsListHtml(r, it), newsCount(r)]; }, apagar: () => dismissNews(it),
    inicio(j) {
      const saved = !guardada && newsOv && newsOv.itens && newsOv.itens[it.id];
      if (saved) j.pinta(saved);
      else if (guardada) abreGuardadas(j, deItem(it));
      else j.abre(API.get("api/news").then((ov) => { poeNews(ov); return (ov.itens || {})[it.id]; }));
    } });
}
// a janela de um app do celular: as novidades guardadas (ou a busca, se ainda não foi conferido), Buscar de novo e Deixar de fora; um deixado de
// fora mostra só o Acompanhar, que volta a conferir
export function openAppNews(a0, guardada = false) {
  if (a0.pc ? !pcOn() : !appsOn()) return;
  let a = a0;
  const update = (fn) => { // o app na lista das Novidades, sem ler tudo de novo
    const L = (a.pc ? newsOv && newsOv.pc && newsOv.pc.lista : newsOv && newsOv.apps && newsOv.apps.lista) || [];
    const k = L.findIndex((x) => x.pacote === a.pacote);
    if (k >= 0) { L[k] = a = fn(L[k]); renderNews(); paintAppsDet(); }
  };
  async function choose(acompanhar, j) {
    try { poeNews(await API.put("api/news/app", { pacote: a.pacote, acompanhar })); }
    catch (e) { fail(e); return; }
    renderNews();
    paintAppsDet();
    if (acompanhar) { a = { ...a, conferir: true, manual: true }; j.busca(); return; }
    requestClose(j.entry, { force: true });
    toast(`${a.nome}: deixado de fora`);
  }
  janelaPesq({ titulo: "Novidades", icone: "spark", slot: "news", nome: a.nome, giro: " lg", procurando: "Procurando novidades…", rota: "api/news", post: "api/news/app", pedido: () => ({ pacote: a.pacote }),
    pe: `<button type="button" class="btn" data-fora hidden>${ic("archive")}Deixar de fora</button><button type="button" class="btn primary" data-dentro hidden>${ic("plus")}Acompanhar</button>`,
    aoMostrar(pronto, dlg) { $("[data-fora]", dlg).hidden = !pronto || !!a.pc; $("[data-dentro]", dlg).hidden = true; },
    achou(st) { const r = novasDe(st); update((x) => ({ ...x, res: r })); return r; },
    corpo(r) { seenNews({ pacote: a.pacote }, r); return [newsListHtml(r, { name: a.nome }), newsCount(r)]; },
    // Apagar as novidades do app (como as de um equipamento): não voltam nas próximas conferências
    async apagar() {
      if (!await confirmBox(APAGA_NOVAS)) return null;
      try {
        const r = await API.del(`api/news?pacote=${encodeURIComponent(a.pacote)}`);
        update((x) => ({ ...x, res: r }));
        toast("Novidades apagadas.");
        return r;
      } catch (e) { fail(e); return null; }
    },
    clique(e, j) { if (e.target.closest("[data-fora]")) choose(false, j); if (e.target.closest("[data-dentro]")) choose(true, j); },
    inicio(j) {
      if (a.res) j.pinta(a.res);
      else if (guardada) abreGuardadas(j, `pacote=${encodeURIComponent(a.pacote)}`); // Da linha do Agora
      else if (a.conferir === false) { j.slot.innerHTML = `<p class="muted">Deixado de fora das novidades.</p>`; $("[data-dentro]", j.dlg).hidden = false; }
      else j.busca();
    } });
}
