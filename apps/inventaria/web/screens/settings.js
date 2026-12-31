/* As Configurações: as abas e os cartões. */
import { API, didNotLoad, didNotCome } from "../api/server.js";
import { renderAiPanel } from "../components/ai-card.js";
import { NO_SPACE, NO_SHARE, renderUsage, setUsageData, usageExample } from "../components/ai-usage.js";
import { oti, sectionIcon } from "../components/item-row.js";
import { applySearches, searchField, hasSearch } from "../components/search-box.js";
import { toast } from "../components/toast.js";
import { renderVoicePanel } from "../components/voice.js";
import { renderView } from "../core/render.js";
import { base, hashOf, setBase } from "../core/router.js";
import { S } from "../core/state.js";
import { accentDaily, accentOf, moreTab } from "../core/theme.js";
import { SWATCH } from "../helpers/colors.js";
import { $, LS, PREVIEW, ic, shortDateTime } from "../helpers/format.js";
import { manages } from "../shared/home-assistant.js";
import { draw, html, live, valorVivo } from "../shared/lit.js";
import { PALETTE } from "../shared/palette.js";
import { renderExtApis } from "./external-apis.js";
import { loadTables } from "./official-tables.js";
import { loadAppsDet, loadNewsTargets } from "./phone-apps.js";
import { loadPeople, switchHtml } from "./settings-integrations.js";
import { loadAccess } from "./settings-options.js";
import { memoryCost } from "../shared/memory-cost.js";

export function moreLook() {
  const theme = LS.get("theme", "auto");
  const accent = accentOf();
  return html`
    <section class="panel" id="p-look">
      <h2>${sectionIcon("contrast")}Tema</h2>
      <p class="lead">Cada aparelho guarda a sua escolha.</p>
      <div class="seg themes" role="group" aria-label="Tema">
        ${[["auto", "Sistema", "phone"], ["light", "Claro", "sun"], ["dark", "Escuro", "moon"]].map(([k, v, i]) => html`<button type="button" data-act="theme" data-theme="${k}" aria-pressed="${theme === k}">${ic(i)}<span>${v}</span></button>`)}
      </div>
    </section>
    <section class="panel" id="p-accent">
      <h2 id="accent-h">${sectionIcon("palette")}Cor do módulo</h2>
      <p class="lead">Vale para todos os aparelhos.</p>
      <ul class="opts"><li><div class="ot"><b id="daily-h">${oti("calendar")}Cor do dia</b><span>Muda a cor do módulo todo dia.</span></div>
        <div class="oa">${switchHtml("accent-daily", accentDaily(), "daily-h")}</div></li></ul>
      <div class="swatches" role="radiogroup" aria-labelledby="accent-h">${PALETTE.map(({ id: k, nome: v }) => html`<label class="sw" data-accent="${k}"><input type="radio" name="accent" value="${k}" data-input="accent" .checked=${live(k === accent)}>${SWATCH}<span>${v}</span></label>`)}</div>
    </section>`;
}
// Trocar de aba substitui o endereço (não enche o histórico: Voltar sai de Mais) e mantém as abas no alto.
export function setMoreTab(k) {
  k = moreTab(k);
  if (base.name !== "data" || moreTab(base.tab) === k) return;
  const y = window.scrollY;
  const anchor = $("#view .more-anchor"), tabs = $("#view .more-tabs");
  const natural = anchor && tabs ? anchor.getBoundingClientRect().top + window.scrollY + (parseFloat(getComputedStyle(tabs).marginTop) || 0) : 0;
  setBase({ ...base, tab: k });
  try { history.replaceState(history.state, "", hashOf(base)); } catch { /* ok */ }
  renderView(false);
  window.scrollTo(0, Math.min(y, natural));
  $(`#mt-${k}`)?.focus({ preventScroll: true });
  showMoreTab();
}
// a barra de abas rola para o lado no celular estreito: a aba escolhida fica à vista
export function showMoreTab() {
  const bar = $("#view .more-tabs"), on = bar && $('[aria-selected="true"]', bar);
  if (!on) return;
  const l = on.offsetLeft, r = l + on.offsetWidth, from = bar.scrollLeft;
  if (from && l - 8 < from) bar.scrollLeft = l - 8;  // a folga vale também para a aba que já aparece: a barra é a mesma de uma aba para a outra
  else if (r + 8 > from + bar.clientWidth) bar.scrollLeft = r - bar.clientWidth + 8;
}

// A Memória da IA (Integrações, depois do IA): uma lista só, de todos os apps da casa, na pasta share
function renderMemory(slot, r, draft = ($("#mem-texto", slot) || {}).value || "") {
  const itemList = (r && r.lista) || [];
  const cost = memoryCost(itemList);
  draw(html`${cost ? html`<p class="lead">${cost}</p>` : ""}<label class="field mem-field"><span class="lbl">${oti("edit")}O que lembrar</span>
        <textarea class="input" id="mem-texto" rows="1" maxlength="4000" placeholder="Creme é sempre da categoria Higiene" .value=${valorVivo("")}></textarea></label>
      <div class="sec-action"><button class="btn new-button" data-act="mem-add">${ic("plus")}Adicionar na memória</button></div>
      ${itemList.length > 1 ? searchField("mem", "Procurar na memória") : ""}
      ${itemList.length ? html`<ul class="opts mem-list">${itemList.map((x) => html`<li><div class="ot"><b>${x.texto}</b><span>${[shortDateTime(x.em), x.app, x.quem].filter(Boolean).join(" · ")}</span></div>
        <div class="oa"><button class="btn icon" data-act="mem-del" data-mid="${x.id}" tabindex="-1" aria-label="Apagar">${ic("trash")}</button></div></li>`)}</ul>` : ""}`, slot);
  if (draft) $("#mem-texto", slot).value = draft; // a frase que se escreve não sai com a lista de novo (a tela redesenhada, outra apagada)
  applySearches();
}
export async function memoriaAction(body, ok) {
  const slot = $('#view [data-slot="memoria-ia"]');
  try {
    const r = await API.post("api/memoria-ia", body);
    if (slot && document.contains(slot)) renderMemory(slot, r, ...(body.acao === "nova" ? [""] : []));
    toast(ok);
  } catch (err) { toast(err.message || "Não consegui salvar."); }
}

export async function loadDataPanels() {
  // Procurando, todas as abas estão na tela (e os cartões que se carregam depois também)
  const tab = hasSearch("config") ? "tudo" : moreTab(base.tab), at = (t) => tab === t || tab === "tudo";
  const mslot = at("integracoes") ? $('#view [data-slot="memoria-ia"]') : null;
  if (mslot) API.get("api/memoria-ia").then((r) => { if (document.contains(mslot)) renderMemory(mslot, r); })
    .catch((e) => { if (document.contains(mslot)) draw(didNotCome(e), mslot); });
  if (at("opcoes")) { loadNewsTargets(); loadAppsDet(); loadAccess(); }
  if (at("integracoes") && S.busca && S.busca.recall_aviso) loadPeople(); // O Quem recebe da conferência de recall
  const bslot = at("dados") ? $('#view [data-slot="backups"]') : null;
  const aslot = at("integracoes") ? $('#view [data-slot="ai-panel"]') : null;
  if (at("dados")) loadTables();
  if (bslot) try {
    const b = await API.get("api/backups");
    if (document.contains(bslot)) {
      // o Ver backups é de quem administra; sozinho, o Criar backup fica como os outros botões da aba
      const owner = manages();
      draw(html`<div class="sec-action${owner ? " two-cols" : ""}"><button class="btn primary" data-act="backup-create" ?disabled=${b.available === false || S.naoAbriu}>${ic("archive")}Criar backup</button>${owner ? html`
          <button class="btn" data-act="backups">${ic("archive-restore")}Ver backups</button>` : ""}</div>
          ${b.available === false ? html`<p class="help">${NO_SHARE()}</p>` : b.sem_espaco && S.settings.backup_auto !== false ? html`<p class="help">${NO_SPACE()}</p>` : ""}`, bslot);
    }
  } catch (e) { draw(didNotCome(e), bslot); }
  if (aslot) { const st = await aiStatus(true); if (document.contains(aslot)) { renderAiPanel(aslot, st); paintVoiceLead(); } }
  showMoreTab();
  const vslot = at("integracoes") ? $('#view [data-slot="voice-panel"]') : null;
  if (vslot) { renderVoicePanel(vslot); }
  const uslot = at("integracoes") ? $('#view [data-slot="usage"]') : null;
  if (uslot) {
    try { setUsageData(PREVIEW ? usageExample() : await API.get("api/ai/usage")); if (document.contains(uslot)) renderUsage(uslot); }
    catch (e) { if (document.contains(uslot)) draw(didNotCome(e), uslot); }
  }
  if (at("integracoes")) loadExtApis();
  applySearches(); // Os cartões que chegaram depois também passam pela busca
}
export const HIDDEN_KEY = "••••••••••••••••";
export let extInteg = null;
export function setExtInteg(v) { return (extInteg = v); }
export async function loadExtApis() {
  if (PREVIEW) { renderExtApis({ vision: { tem_chave: false }, serpapi: { tem_chave: false, fotos: true, mercado: true }, si5: { tem_chave: false } }); return; }
  try { renderExtApis(await API.get("api/integracoes")); }
  catch (e) { didNotLoad(e, "vision-panel", "serpapi-panel", "si5-panel"); }
}
// o começo do id e do data-api-act de cada chave: [o nome no servidor, com quem testa, de quem é]
const API_SERVICES = { vis: ["vision", "o Google Cloud Vision", "do Google Cloud Vision"], serp: ["serpapi", "o SerpApi", "do SerpApi"], si5: ["si5", "a SI5 Global", "da SI5 Global"] };
document.addEventListener("click", async (e) => {
  const btn = e.target.closest && e.target.closest("[data-api-act]");
  if (!btn) return;
  if (PREVIEW) { toast("Só no Home Assistant."); return; }
  const [ini, does] = btn.dataset.apiAct.split("-"), [service, who, src] = API_SERVICES[ini] || [];
  if (!service) return;
  const st = (msg, ok) => { const el = $(`#${ini}-st`); if (!el) return; el.className = "api-st" + (ok === true ? " ok" : ok === false ? " bad" : ""); el.textContent = msg; };
  if (does === "del") {
    try { renderExtApis(await API.put("api/integracoes", { [service]: null })); toast(`Chave ${src} apagada.`); }
    catch (err) { toast(err.message); }
    return;
  }
  const k = ($(`#${ini}-key`)?.value || "").trim();
  if (does === "save" && !k) { st(`Cole a chave ${src}.`, false); return; }
  try {
    if (does === "save" && k !== HIDDEN_KEY) renderExtApis(await API.put("api/integracoes", { [service]: { key: k.replace(/\s/g, "") } }));
    st(`Testando com ${who}…`);
    const r = await API.post("api/integracoes/testar", { servico: service });
    if (r.cota && extInteg) { extInteg[service] = { ...extInteg[service], cota: r.cota }; renderExtApis(extInteg); }
    st(r.msg || "Sem resposta.", !!r.ok);
  } catch (err) { st(err.message, false); }
});
document.addEventListener("change", async (e) => {
  const t = e.target;
  if (!t || t.id !== "vis-limit") return;
  const limit = Number(t.value.replace(/\D/g, "")) || null; // Vazio, o limite da tabela
  try { renderExtApis(await API.put("api/integracoes", { vision: { limite: limit } })); toast(limit ? `Até ${limit.toLocaleString("pt-BR")} fotos por mês` : "Voltou ao limite da tabela"); }
  catch (err) { toast(err.message); renderExtApis(extInteg); }
});
document.addEventListener("change", async (e) => {
  const t = e.target;
  if (!t || !t.dataset || (t.dataset.input !== "serp-fotos" && t.dataset.input !== "serp-mercado")) return;
  if (PREVIEW) return;
  const patch = t.dataset.input === "serp-fotos" ? { fotos: !!t.checked } : { mercado: !!t.checked };
  try { renderExtApis(await API.put("api/integracoes", { serpapi: patch })); } catch (err) { toast(err.message); }
});
export const fmtSize = (n) => (n > 1048576 ? `${(n / 1048576).toLocaleString("pt-BR", { maximumFractionDigits: 1 })} MB` : `${Math.max(1, Math.round(n / 1024))} KB`);

// ------------------------------------------------------------------ IA
export let aiCache = { at: 0, data: null };
// Quem respondeu a busca com fonte (o Manual e a conferência de recall)
export const SEARCH_BY = { "correria.claude": "Pelo Claude com a busca na web", "correria.chatgpt": "Pelo ChatGPT com a busca na web" };
export async function aiStatus(force = false) {
  if (!force && aiCache.data && Date.now() - aiCache.at < 60000) return aiCache.data;
  try { aiCache = { at: Date.now(), data: await API.get("api/ai/status") }; } catch (e) { aiCache = { at: Date.now(), data: { ready: false, reason: "error", message: e.message, entities: [] } }; }
  return aiCache.data;
}
// Falar: quem separa os itens é a IA, se houver uma pronta (como no openCatalog); sem ela, o app, pelas vírgulas
export const voiceSplit = (st) => (st && !st.ready ? "o InventarIA separa pelas vírgulas" : "a IA separa os itens");
// O cartão Falar tem o texto dos outros apps; quem separa os itens aparece na linha de quem transcreve
export function paintVoiceLead() { const slot = $('#view [data-slot="voice-panel"]'); if (slot && S.voice) renderVoicePanel(slot); }
