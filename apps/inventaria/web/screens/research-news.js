/* Pesquisas › Novidades. */
import { API, didNotLoad } from "../api/server.js";
import { whenShort } from "../components/ai-usage.js";
import { confirmBox } from "../components/dialog.js";
import { oti } from "../components/item-row.js";
import { searchedGroups, researchItemRow, researchRow, researchList } from "../components/research.js";
import { applySearches } from "../components/search-box.js";
import { fail, toast } from "../components/toast.js";
import { D, newsOn, tagOf } from "../core/state.js";
import { $, $$, ic, int, plural } from "../helpers/format.js";
import { ofHome } from "../shared/house.js";
import { draw, html, live, chunks } from "../shared/lit.js";
import { newRead, renderNow, usesPend } from "./home.js";
import { paintAppsDet } from "./phone-apps.js";
import { loadRecAll } from "./research-recalls.js";
import { runningBatch, newsJob, newsNums, newsOv, newsTimer, setNewsJob, setNewsNums, setNewsOv, setNewsTimer } from "./research.js";
import { joinE } from "./settings-news.js";

// o que o servidor mandou das novidades; Com as que ninguém leu, do Agora
export function putNews(ov, since) { setNewsOv(ov); if (ov && usesPend("novas", ov.novas, since)) renderNow(); }
export async function loadNews() {
  const since = Date.now();
  try { putNews(await API.get("api/news"), since); }
  catch (e) { didNotLoad(e, "news-list", "news-apps", "news-pc"); return; }
  renderNews();
  if (newsOv.job && !newsJob) { setNewsJob(newsOv.job.id); pollNewsAll(); }
}
export const newsCount = (r) => ((r && r.news && r.news.novidades) || []).length;
const newsRecall = (r) => ((r && r.news && r.news.novidades) || []).some((x) => x.tipo === "recall");
// As novidades que não estavam na conferência anterior (o servidor marca nova), para achar o que mudou
export const newsNew = (r) => ((r && r.news && r.news.novidades) || []).filter((x) => x.nova).length;
// Abriu as novidades (a janela ou a ficha): o que era novo foi visto e deixa de ser novo na lista. A tela que está aberta continua mostrando o Nova
// desta vez.
export const noNew = (r) => (r && r.news ? { ...r, news: { ...r.news, novidades: (r.news.novidades || []).map(({ nova: newOne, ...x }) => x) } } : r);
export function seenNews(target, r) {
  if (!newsNew(r)) return;
  API.post("api/news/visto", target).catch(() => {});
  newRead(target); // Sai do Agora
  if (!newsOv) return;
  if (target.item) {
    const g = (newsOv.grupos || {})[target.item];
    for (const [id, v] of Object.entries(newsOv.itens || {})) if (id === target.item || (g && (newsOv.grupos || {})[id] === g)) newsOv.itens[id] = noNew(v);
  } else {
    const a = ((newsOv.apps && newsOv.apps.lista) || []).find((x) => x.pacote === target.pacote);
    if (a) a.res = noNew(a.res);
  }
  renderNews();
}
export const newsSt = (r) => {
  const n = newsCount(r), k = newsNew(r);
  return !r ? "Ainda não conferido" : `${k ? `${plural(k, "nova", "novas")} de ${int(n)}` : n ? plural(n, "novidade", "novidades") : "Nada novo"} · ${whenShort(r.at)}`;
};
const newsPill = (r) => {
  const n = newsCount(r), k = newsNew(r);
  return newsRecall(r) ? html`<span class="pill warn">Recall</span>` : k ? html`<span class="pill new-button" title="${plural(k, "nova", "novas")}">${int(k)}</span>` : n ? html`<span class="pill">${int(n)}</span>` : "";
};
// a ordem: recall, com novidades novas, com novidades (já vistas), ainda não conferido, nada novo
const newsRank = (r) => (newsRecall(r) ? 0 : newsNew(r) ? 1 : newsCount(r) ? 2 : !r ? 3 : 4);
// uma linha por equipamento: o mesmo em vários cômodos (ou no plural) fica junto, com o nome mais curto. Buscar também em Equipamentos e
// Eletrônicos (com mais de 6), como nos Apps do celular: pelo nome, pelo código ou pelo cômodo, sem acento; um deixado de fora que bate
// abre a lista dele: a busca de cada lista (com mais de 6) saiu; o searchField("pesq") do alto filtra as listas de todas as abas, pelo
// data-busca de cada linha (o applySearches)
export const searchOf = (items) => items.map((x) => `${x.name} ${tagOf(x)} ${D.roomById.get(x.room)?.name || ""}`).join(" ");
const newsRow = (g) => researchItemRow("news-open", g, newsSt(g.r), newsPill(g.r), newsNew(g.r));
export function renderNews() {
  const ov = newsOv;
  const ls = $('#view [data-slot="news-list"]');
  if (!ov || !ls) return;
  const res = ov.itens || {}, tri = ov.triagem || {};
  const sortG = (a, b) => newsRank(a.r) - newsRank(b.r) || newsNew(b.r) - newsNew(a.r) || newsCount(b.r) - newsCount(a.r) || a.it.name.localeCompare(b.it.name, "pt-BR");
  // na lista: os que a IA escolheu e os já conferidos (um deixado de fora conferido sai de lá); embaixo, os deixados de fora
  const chosen = searchedGroups(D.pat.filter((it) => ov.cats.includes(it.cat) && (tri[it.id] === true || res[it.id])), ov).sort(sortG);
  const seenItems = chosen.filter((g) => g.r);
  setNewsNums({ conferidos: seenItems.length, com: seenItems.filter((g) => newsNew(g.r) > 0).length });
  const out = searchedGroups(D.pat.filter((it) => tri[it.id] === false && !res[it.id] && ov.cats.includes(it.cat)), ov).sort(sortG);
  const seenApps = ((ov.apps && ov.apps.lista) || []).filter((a) => a.res);
  newsNums.conferidos += seenApps.length;
  newsNums.com += seenApps.filter((a) => newsNew(a.res) > 0).length;
  const pcSeen = ((ov.pc && ov.pc.lista) || []).filter((a) => a.res);
  newsNums.conferidos += pcSeen.length;
  newsNums.com += pcSeen.filter((a) => newsNew(a.res) > 0).length;
  renderNewsApps();
  renderNewsPc();
  // os deixados de fora no fim, recolhidos (o padrão dos apps para o que fica de fora): abertos, ficam abertos
  // enquanto a tela está aberta (conferir um por um não fecha a lista); ao voltar à tela, recolhidos de novo
  const wasOpen = !!$(".news-out[open]", ls);
  draw(html`${researchList(chosen.map(newsRow), ov.pendentes ? "Toque em Os que faltam: a IA escolhe os equipamentos." : "Nenhum item em Eletrônicos.")}
      ${out.length ? html`<details class="news-out" ?open=${live(!!wasOpen)}><summary>${ic("chev", "sm")}${oti("archive")}Deixados de fora pela IA (${int(out.length)})</summary><ul class="nlist" data-results>${out.map(newsRow)}</ul></details>` : ""}`, ls);
  applySearches();
  if (!newsJob) renderNewsJob(null);
}
// Apps do celular: os que a IA (ou a pessoa) escolheu e os já conferidos, com de quem é o celular; os novos entram na próxima conferência; embaixo,
// recolhidos, os deixados de fora (pela IA ou pela pessoa)
export const APPS_WITHOUT_SENSOR = () => !ofHome().ha ? "No celular Android, no aplicativo CorrerIA, abra A sua conta › Este celular › Escolher o que os módulos usam e ligue Aplicativos usados." : "Ligue o sensor Último app usado no app Home Assistant de cada celular: Configurações › Aplicativo complementar › Gerenciar sensores.";
export const APPS_NONE = "Nenhum app ainda: abra no celular os apps que quer acompanhar.";
const appRow = (a) => researchRow({ ato: "app-open", id: a.pacote, nome: a.nome, sub: [joinE(a.pessoas || []), newsSt(a.res)].filter(Boolean).join(" · "), busca: `${a.nome} ${a.pacote}`, pill: newsPill(a.res), nova: newsNew(a.res) });
const sortedApps = (x, y) => newsRank(x.res) - newsRank(y.res) || newsNew(y.res) - newsNew(x.res) || newsCount(y.res) - newsCount(x.res) || x.nome.localeCompare(y.nome, "pt-BR");
function renderNewsApps() {
  const sl = $('#view [data-slot="news-apps"]'), A = newsOv && newsOv.apps;
  if (!sl || !A) return;
  const L = A.lista || [];
  const chosen = L.filter((a) => a.conferir === true || a.res).sort(sortedApps);
  const newOnes = L.filter((a) => a.conferir == null && !a.res).length;
  if (!L.length) {
    draw(html`<p class="muted">${A.sensores ? APPS_NONE : APPS_WITHOUT_SENSOR()}</p>${pcButtons(true)}`, sl);
    return;
  }
  draw(html`${chosen.length ? html`<ul class="nlist" data-results>${chosen.map(appRow)}</ul>` : ""}
      ${newOnes ? html`<p class="muted">${chosen.length ? `${plural(newOnes, "app novo entra", "apps novos entram")} na próxima conferência.` : "Toque em Os que faltam: a IA escolhe os apps."}</p>` : ""}
      ${!chosen.length && !newOnes ? html`<p class="muted">Nenhum app acompanhado. Ligue os apps em Configurações › Opções › Apps detectados.</p>` : ""}${pcButtons(true)}`, sl);
  applySearches();
}
// O cartão Apps do computador, ao lado do dos apps do celular: a lista (todos são conferidos pelo Todos e pelo Os que faltam das Novidades), o Novo
// app (o nome escrito) e o Encontrar com IA (os prints); Os mesmos dois no celular
export const PC_NONE = "Nenhum app do computador ainda.";
const pcList = () => (newsOv && newsOv.pc && newsOv.pc.lista) || [];
// Só o Novo app e o Encontrar com IA, nos dois cartões
export const pcButtons = (cel = false) => html`<div class="sec-action two-cols part-actions"><button type="button" class="btn" data-act="${cel ? "apps-novo" : "pc-novo"}">${ic("plus")}Novo app</button>
      <button type="button" class="btn" data-act="${cel ? "apps-ia" : "pc-ia"}">${ic("spark")}Encontrar com IA</button></div>`;
function renderNewsPc() {
  const sl = $('#view [data-slot="news-pc"]');
  if (!sl || !newsOv || !newsOv.pc) return;
  const L = pcList().toSorted(sortedApps);
  draw(chunks([researchList(L.map(appRow), PC_NONE), pcButtons()]), sl);
  applySearches();
}
// o app de uma das duas listas, pelo pacote (no computador, pc.<nome>)
export const appOf = (id) => ((newsOv && newsOv.apps && newsOv.apps.lista) || []).find((x) => x.pacote === id) || pcList().find((x) => x.pacote === id);
export function renderNewsJob(st) {
  const js = $('#view [data-slot="news-job"]');
  if (!js) return;
  for (const btn of $$('#view [data-act="news-all"]')) btn.disabled = !!(st && st.stage === "busy");
  if (st && st.stage === "busy") {
    draw(runningBatch(st, "Conferindo…", "news-cancel"), js);
    return;
  }
  if (st && st.stage === "error") { draw(html`<p class="formerr njob">${st.msg}</p>`, js); return; }
  // os números de agora: os equipamentos que estão na lista e já foram conferidos; um item apagado (ou que saiu de Eletrônicos) depois de conferir
  // não conta mais
  const u = $("#view #p-news") && newsOv && newsOv.ultima, c = newsNums; // o Conferido é das Novidades (não da aba Recursos)
  draw(u ? html`<p class="muted njob">Conferido ${whenShort(u.at)}: ${c && c.conferidos ? `${int(c.com)} de ${int(c.conferidos)} com novidades novas` : "nada para conferir agora"}.</p>` : "", js);
}
export let newsOnly = "";
export function setNewsOnly(v) { return (newsOnly = v); }
export async function startNewsAll(so = "", items = null, allItems = false) {
  newsOnly = so;
  try { const r = await API.post("api/news/all", { so, ...(items ? { itens: items } : {}), ...(allItems ? { todos: true } : {}) }); setNewsJob(r.id); renderNewsJob({ stage: "busy", msg: "Começando…" }); pollNewsAll(); }
  catch (e) { fail(e); }
}
export async function pollNewsAll() {
  clearTimeout(newsTimer);
  if (!newsJob) return;
  let st;
  try { st = await API.get(`api/news/${newsJob}`); }
  catch (e) { setNewsJob(null); renderNewsJob({ stage: "error", msg: e.message }); return; }
  if (st.stage === "busy") {
    renderNewsJob(st);
    if ($('#view [data-slot="news-job"]')) setNewsTimer(setTimeout(pollNewsAll, 1500)); else setNewsJob(null); // saiu da aba: segue no servidor
    return;
  }
  API.del(`api/news/${newsJob}`).catch(() => {});
  setNewsJob(null);
  renderNewsJob(null); // os botões voltam (na aba Recursos não há a lista das novidades, que fazia isso)
  const sm = st.summary || {};
  const rec = sm.recursos ? ` Recursos de ${plural(sm.recursos, "eletrônico", "eletrônicos")}.` : "";
  if (st.stage === "done") toast(sm.conferidos ? `Conferidos ${int(sm.conferidos)}: ${int(sm.novos || 0)} com novidades novas.${rec}` : rec ? rec.trim() : newsOnly === "recursos" ? "Todos os eletrônicos já têm os recursos." : "Tudo conferido nos últimos 7 dias.");
  loadRecAll();
  if (newsOn()) await loadNews();
  if (st.stage === "error") renderNewsJob(st);
}
// Limpar todas, só as dos equipamentos ou só as dos apps do celular
export async function clearNews(so = "") {
  const src = { itens: " dos equipamentos", apps: " dos apps" }[so] || "";
  const ok = await confirmBox({ title: `Apagar as novidades${src}?`, body: so === "apps" ? "Os apps que você acompanha continuam." : "O inventário não muda.", ok: "Apagar", danger: true });
  if (!ok) return;
  try {
    putNews(await API.del(so ? `api/news?so=${so}` : "api/news"));
    const run = newsOv && newsOv.job;  // uma conferência que não mexe no que foi limpo continua
    if (!run) { setNewsJob(null); clearTimeout(newsTimer); }
    renderNews();
    if (!run) renderNewsJob(null);
    paintAppsDet();
    toast(`Novidades${src} apagadas.`);
  } catch (e) { fail(e); }
}
export async function cancelNewsAll() {
  if (!newsJob) return;
  const j = newsJob;
  setNewsJob(null);
  clearTimeout(newsTimer);
  await API.del(`api/news/${j}`).catch(() => {});
  toast("Conferência parada. O que já foi conferido ficou salvo.");
  loadNews();
}
