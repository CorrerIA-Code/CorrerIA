/* Escrever, escolher, arrastar com o dedo e as teclas. */
import { API } from "../api/server.js";
import { renderAiPanel } from "../components/ai-card.js";
import { topEntry } from "../components/dialog.js";
import { stack } from "../components/fields.js";
import { inMore, nav } from "../components/nav.js";
import { fail, toast } from "../components/toast.js";
import { loadVoice, renderVoicePanel } from "../components/voice.js";
import { $, $$, COARSE, LS } from "../helpers/format.js";
import { openEditor } from "../screens/item-editor.js";
import { chosenSensors, considerApp, filterAppsDet, loadAppsDet, setAppsDetSearch } from "../screens/phone-apps.js";
import { setResearchTab } from "../screens/research.js";
import { zoneHere, zonesHtml } from "../screens/room.js";
import { filtersOf, updateSearch } from "../screens/search.js";
import { loadPeople, saveSearchQuery } from "../screens/settings-integrations.js";
import { EACH, noticeFor, eachChanged, newsFor, newsPeople, saveNews } from "../screens/settings-news.js";
import { saveLife } from "../screens/settings-options.js";
import { aiCache, aiStatus, paintVoiceLead, setMoreTab } from "../screens/settings.js";
import { draw, travar } from "../shared/lit.js";
import { dragScreens } from "../shared/swipe.js";
import { LOVED_TABS, setLovedView } from "./constants.js";
import { setAccent, setAccentDaily } from "./look.js";
import { renderView } from "./render.js";
import { base, hashOf, onRoute } from "./router.js";
import { S, KIND, debounce, derive, mainTab, researchTabs, roomFilter, setFocusSearch } from "./state.js";
import { checkRev } from "./sync.js";
import { moreTabs } from "./theme.js";

document.addEventListener("submit", (e) => {
  const f = e.target.closest("[data-form]");
  if (!f) return;
  e.preventDefault();
  if (f.dataset.form === "homesearch") { const q = f.q.value.trim(); setFocusSearch(true); nav(hashOf({ name: "search", q: q ? { q } : {} })); }
  if (f.dataset.form === "search") { const inp = f.q; if (COARSE) inp.blur(); }
});
const onSearchInput = debounce((v) => updateSearch({ q: v }), 120);
const onRoomFilter = debounce((rid, v) => { roomFilter[rid] = v; const z = $("#zones"); if (z) draw(zonesHtml(rid), z); }, 100);
document.addEventListener("input", (e) => {
  const t = e.target;
  const k = t.dataset && t.dataset.input;
  if (!k) return;
  if (t.matches(".search-quick > input")) $(".search-x", t.parentNode).hidden = !t.value; // O X de toda busca
  if (k === "search-q") onSearchInput(t.value);
  else if (k === "room-filter") onRoomFilter(t.dataset.room, t.value);
  else if (k === "apps-busca") { setAppsDetSearch(t.value); filterAppsDet(); }
  else if (EACH[k]) { // O número do Outro (dia ou dias)
    const cleaned = t.value.replace(EACH[k].un ? /\D+/g : /[^\d.,]+/g, "");
    if (cleaned !== t.value) t.value = cleaned;
    if (EACH[k].un) $("[data-cada-un]", t.parentElement).textContent = EACH[k].un[+t.value === 1 ? 0 : 1];
    $(`#${k}-err`).hidden = true;
  }
  else if (k === "home-q" && t.value.trim()) {
    setFocusSearch(true);
    nav(hashOf({ name: "search", q: { q: t.value } }));
    onRoute(); // já troca de tela aqui, para o teclado do celular continuar aberto
  }
});
document.addEventListener("change", async (e) => {
  const t = e.target;
  const k = t.dataset && t.dataset.input;
  if (!k) return;
  if (k === "search-tipo") { // cada tipo tem as suas categorias: a escolhida sai; o cômodo fica se o tipo novo filtra por ele
    base.q = { ...base.q, tipo: t.value, cat: "", ...(filtersOf(t.value).room ? {} : { room: "" }) };
    try { history.replaceState(history.state, "", hashOf(base)); } catch { /* sem histórico */ }
    renderView(false);
  }
  else if (k === "search-room") updateSearch({ room: t.value });
  else if (k === "search-cat") updateSearch({ cat: t.value });
  else if (k === "search-emp") updateSearch({ emp: t.value });
  else if (k === "rep-photos") { LS.set("reportPhotos", t.checked); renderView(false); }
  else if (k === "rep-items") { LS.set("reportItems", t.checked); renderView(false); }
  else if (k === "rep-cons") { LS.set("reportCons", t.checked); renderView(false); }
  else if (k === "accent" && t.checked) setAccent(t.value);
  else if (k === "accent-daily") setAccentDaily(t.checked);
  else if (k === "ai-entity") {
    try { await API.put("api/settings", { ai_entity: t.value }); S.settings.ai_entity = t.value; const slot = $('#view [data-slot="ai-panel"]'); if (slot) { renderAiPanel(slot, await aiStatus(true)); paintVoiceLead(); } toast("IA para ler fotos e PDFs atualizada"); }
    catch (er) { fail(er); }
  }
  else if (k === "ai-chat") {  // A IA para conversar
    try { await API.put("api/settings", { ai_chat: t.value }); S.settings.ai_chat = t.value; const slot = $('#view [data-slot="ai-panel"]'); if (slot) { renderAiPanel(slot, await aiStatus(true)); paintVoiceLead(); } toast("IA para conversar atualizada"); }
    catch (er) { fail(er); }
  }
  else if (k === "voice-stt") {
    travar(t);
    try {
      await API.put("api/settings", { voice_stt: t.value });
      await loadVoice(true);
      const slot = $('#view [data-slot="voice-panel"]');
      if (slot) renderVoicePanel(slot);
      toast(S.voice && S.voice.ready ? `Falar agora transcreve com ${S.voice.name || S.voice.engine}` : "Passar a fala para texto: atualizado");
    } catch (er) { fail(er); t.disabled = false; }
  }
  else if (k === "ai-search") {
    try { await API.put("api/settings", { ai_search: t.value }); S.settings.ai_search = t.value; aiCache.at = 0; const slot = $('#view [data-slot="ai-panel"]'); if (slot) renderAiPanel(slot, await aiStatus(true)); toast("IA para pesquisar na internet atualizada"); }
    catch (er) { fail(er); }
  }
  else if (k.startsWith("vida-")) saveLife(t.dataset.id, t.value);
  else if (EACH[k]) eachChanged(t); // O número do Outro
  else if (k === "busca-on") saveSearchQuery(() => API.put("api/settings", { busca: t.checked ? "correria" : "desligado" }), (x) => (x.modo === "correria" ? "Busca com fonte ligada" : "Busca com fonte desligada"));
  // A conferência de recall, como o Conferir sozinho das Novidades (ligada, a cada 30 dias)
  else if (k === "recall-on") saveSearchQuery(() => API.put("api/settings", { recall_every: t.checked ? 30 : 0 }), (x) => (x.recall_every ? `Conferir recalls sozinho: a cada ${x.recall_every} dias, às ${x.recall_hora}` : "Conferir recalls sozinho desligado"));
  else if (k === "recall-hora") saveSearchQuery(() => API.put("api/settings", { recall_hora: t.value }), (x) => `Conferir recalls às ${x.recall_hora}`);
  else if (k === "recall-aviso") {
    // ligou o aviso sem ninguém escolhido: começa com quem está usando o app (como o das Novidades)
    if (t.checked) await loadPeople();
    const me = (newsPeople || []).find((x) => x.eu), patch = { recall_aviso: t.checked };
    if (t.checked && !((S.busca && S.busca.recall_para) || []).length && me) patch.recall_para = [me.id];
    saveSearchQuery(() => API.put("api/settings", patch), (x) => (x.recall_aviso ? "Aviso no celular ligado" : "Aviso no celular desligado"));
  }
  else if (k === "news-hora") saveNews({ news_hora: t.value }, `Conferir às ${t.value}`);
  else if (k === "app-considerar") considerApp(t);
  else if (k === "app-sensor") { if (await saveNews({ news_sensores: chosenSensors(t.dataset.sensor, t.checked) }, t.checked ? "Celular ligado" : "Celular desligado")) loadAppsDet(); }
  else if (k === "news-pc") { if (await saveNews({ news_pc: t.checked }, t.checked ? "Apps do computador ligados" : "Apps do computador desligados") && t.checked) loadAppsDet(); }
  else if (k === "news-apps") { if (await saveNews({ news_apps: t.checked }, t.checked ? "Apps do celular ligados" : "Apps do celular desligados") && t.checked) loadAppsDet(); }
  else if (k === "news-auto") saveNews({ news_every: t.checked ? 7 : 0 }, t.checked ? `Conferir sozinho: a cada 7 dias, às ${S.settings.news_hora || "10:00"}` : "Conferir sozinho desligado");
  else if (k === "news-aviso") {
    // ligou o aviso sem ninguém escolhido: começa com quem está usando o app (como no GerencIA)
    const me = (newsPeople || []).find((x) => x.eu), patch = { news_aviso: t.checked };
    if (t.checked && !newsFor().length && me) patch.news_para = [me.id];
    saveNews(patch, t.checked ? "Aviso no celular ligado" : "Aviso no celular desligado");
  }
  // O aviso da garantia que vence, como o das Novidades
  else if (k === "gar-hora") saveNews({ garantia_hora: t.value }, `Avisar às ${t.value}`);
  else if (k === "gar-aviso" || k === "dev-aviso") { // O prazo de devolver, com o mesmo horário e quem recebe
    if (t.checked) await loadPeople();
    const dev = k === "dev-aviso", me = (newsPeople || []).find((x) => x.eu), patch = { [dev ? "devolver_aviso" : "garantia_aviso"]: t.checked };
    if (t.checked && !noticeFor("garantia").length && me) patch.garantia_para = [me.id];
    saveNews(patch, `Aviso ${dev ? "do prazo de devolver" : "da garantia"} ${t.checked ? "ligado" : "desligado"}`);
  }
  else if (k === "ai-on" || k === "zones-on" || k === "sensors-on" || k === "news-on" || k === "bens-on" || k === "itens-on" || k === "cons-on" || k === "consc-on" || k === "correria-on" || k === "deprec-on" || k === "cartao-on" || k === "venda-on" || k === "nota-on" || k === "sep-on" || k === "gar-on" || k === "memoria-on" || k === "anx-on" || k === "pecas-on" || k === "bk-auto" || k === "ap-on" || k === "luz-on") {
    const key = { "ai-on": "ai", "zones-on": "zones", "news-on": "news", "bens-on": "bens", "itens-on": "itens", "cons-on": "consumiveis", "consc-on": "cons_comodo", "correria-on": "correria", "deprec-on": "deprec", "cartao-on": "garantia_cartao", "venda-on": "venda_apps", "nota-on": "nota_email", "sep-on": "nota_separada", "pecas-on": "pecas", "gar-on": "garantia", "memoria-on": "memoria", "anx-on": "anexos", "bk-auto": "backup_auto", "ap-on": "aparelhos", "luz-on": "luz" }[k] || "ha_sensors", on = t.checked;
    travar(t);
    try {
      await API.put("api/settings", { [key]: on });
      S.settings[key] = on;
      aiCache.at = 0;
      if (key === "ai" || key === "correria") S.busca = await API.get("api/busca").catch(() => S.busca); // A busca com fonte depende das duas
      if (key === "correria") loadVoice(true); // O Gemini do CorrerIA vem e vai na fala para texto
      if (key === "bens" || key === "deprec" || key === "itens" || key === "consumiveis") derive(); // os bens (ou o valor de hoje) entram ou saem de tudo (patrimônio, busca, gráficos, relatório)
      renderView(false);
      if (on && ["ai", "news", "itens", "bens"].includes(key)) checkRev(); // As novidades por ler do que voltou
      toast(key === "ai" ? (on ? "IA ligada" : "IA desligada")
        : key === "ha_sensors" ? (on ? "Sensores criados no Home Assistant" : "Sensores desligados: saíram do Home Assistant")
        : key === "news" ? (on ? "Novidades ligadas" : "Novidades desligadas")
        : key === "bens" ? (on ? "Bens ligados" : "Bens desligados")
        : key === "itens" ? (on ? "Itens da casa ligados" : "Itens da casa desligados")
        : key === "consumiveis" ? (on ? "Consumíveis ligados" : "Consumíveis desligados")
        : key === "cons_comodo" ? (on ? "Consumíveis por cômodo ligados" : "Consumíveis por cômodo desligados")
        : key === "correria" ? (on ? "CorrerIA ligado" : "CorrerIA desligado")
        : key === "deprec" ? (on ? "Valor de hoje ligado" : "Valor de hoje desligado")
        : key === "garantia" ? (on ? "Garantia ligada" : "Garantia desligada")
        : key === "garantia_cartao" ? (on ? "Opção ligada. No Editar de um item, escolha o cartão." : "Garantia do cartão desligada")
        : key === "venda_apps" || key === "nota_email" || key === "nota_separada" ? (on ? "Opção ligada" : "Opção desligada")
        : key === "memoria" ? (on ? "Anotações na ficha ligadas" : "Anotações na ficha desligadas")
        : key === "anexos" ? (on ? "Anexos ligados" : "Anexos desligados")
        : key === "pecas" ? (on ? "Opção ligada. Na ficha de um item, toque em O que ele usa." : "Opção desligada")
        : key === "luz" ? (on ? "Gasto de luz ligado" : "Gasto de luz desligado")
        : key === "aparelhos" ? (on ? "Opção ligada. Toque em Escolher aparelhos." : "Opção desligada") // sem o nome: «aparelhos desligados» parece outra coisa
        : key === "backup_auto" ? (on ? "Backup sozinho ligado" : "Backup sozinho desligado")
        : on ? "Zonas ligadas" : "Zonas desligadas");
    } catch (er) { t.checked = !on; fail(er); }
    finally { t.disabled = false; }
  }
});
// A text of one line in a box that shows all of it (textarea.grow): Enter doesn't break the line; inside a form it sends the form, as the field of
// one line did (a field with its own Enter, like the hint for the AI, goes first)
document.addEventListener("keydown", (e) => {
  const t = e.target;
  if (e.key !== "Enter" || e.shiftKey || e.isComposing || e.defaultPrevented || !(t instanceof HTMLTextAreaElement) || !t.classList.contains("grow")) return;
  e.preventDefault();
  if (t.form && t.form.requestSubmit) t.form.requestSubmit();
});
// O número do Outro vem marcado (escrever troca o de agora), e o Enter grava
document.addEventListener("focusin", (e) => { const t = e.target; if (t.dataset && EACH[t.dataset.input]) t.setSelectionRange(0, t.value.length); });
document.addEventListener("keydown", (e) => { if (e.key === "Enter" && e.target.dataset && (EACH[e.target.dataset.input] || /^vida-/.test(e.target.dataset.input))) { e.preventDefault(); e.target.blur(); } });
document.addEventListener("keydown", (e) => {
  const tabBtn = e.target.closest && e.target.closest('.more-tabs [role="tab"]');
  if (tabBtn && ["ArrowLeft", "ArrowRight", "Home", "End"].includes(e.key)) {
    e.preventDefault();
    const research = tabBtn.dataset.act === "pesq-tab", loved = tabBtn.dataset.act === "amados-ver";
    const keys = (loved ? LOVED_TABS : research ? researchTabs() : moreTabs()).map(([k]) => k), i = keys.indexOf(tabBtn.dataset.tab);
    const j = e.key === "Home" ? 0 : e.key === "End" ? keys.length - 1 : (i + (e.key === "ArrowRight" ? 1 : -1) + keys.length) % keys.length;
    (loved ? setLovedView : research ? setResearchTab : setMoreTab)(keys[j]);
    return;
  }
  if (stack.length) {
    const top = topEntry();
    if ((e.ctrlKey || e.metaKey) && e.key === "Enter" && top.onSubmit) { e.preventDefault(); top.onSubmit(); }
    return;
  }
  if (e.ctrlKey || e.metaKey || e.altKey) return;
  // a busca do Início pode estar com o cursor: "/" nela vazia continua sendo o atalho do Buscar
  if (e.key === "/" && e.target.matches && e.target.matches('[data-input="home-q"]') && !e.target.value) { e.preventDefault(); setFocusSearch(true); nav("#/buscar"); return; }
  if (e.target.closest && e.target.closest("input, textarea, select, [contenteditable]")) return;
  if (e.key === "/") {
    e.preventDefault();
    // o Procurar da tela em que a pessoa está; sem ele (e no Agora, que leva até lá), o Buscar
    const field = base.name === "home" ? null : [...$$('#view input[type="search"]')].find((i) => i.offsetWidth);
    if (field) field.focus();
    else { setFocusSearch(true); nav("#/buscar"); }
  } else if (e.key === "n" || e.key === "N") { e.preventDefault(); openEditor({ room: base.name === "room" ? base.id : null, zone: zoneHere() || null }); }
});
// Arrastar para o lado troca de aba no celular, como no ResolvIA e no CronologIA: Agora ⇄ Buscar ⇄ Cômodos ⇄ Mais.
// Dentro de um cômodo, arrastar para a direita volta para Cômodos; no relatório, para Mais. Não vale começando na
// borda da tela (é o Voltar do celular), num campo, numa fileira que rola para o lado ou com uma janela aberta.
const SWIPE_TABS = () => [["home", "#/"], ["search", "#/buscar"], [mainTab(), KIND[mainTab()][0]], ["menu", "#/mais"]]; // A 3ª aba é a do tipo
export let slideFrom = 0;
export function setSlideFrom(v) { return (slideFrom = v); }
dragScreens({ pode: () => !window.matchMedia("(min-width: 1000px)").matches && !document.querySelector("dialog[open]"), fora: ".tabbar, .side", trocar: (d) => {
  let to = null;
  if (base.name === "room") to = d < 0 ? (base.conferir ? hashOf({ ...base, conferir: false }) : zoneHere() ? `#/c/${encodeURIComponent(base.id)}` : "#/comodos") : null;
  else if (inMore(base.name) && base.name !== "menu") to = d < 0 ? "#/mais" : null; // Relatório, Novidades, Configurações, Sobre: volta ao menu
  else {
    const tabs = SWIPE_TABS(), i = tabs.findIndex(([n]) => n === base.name), j = i + d;
    if (i >= 0 && j >= 0 && j < tabs.length) to = tabs[j][1];
  }
  if (!to) return;
  slideFrom = d;
  nav(to);
} });
window.addEventListener("hashchange", () => { onRoute(); });
