/* O cartão do Uso da IA. */
import { isoDay, S } from "../core/state.js";
import { LS, ic, int, plural } from "../helpers/format.js";
import { aiCache } from "../screens/settings.js";
import { usageCostRows, thousandTokens, readUsage } from "../shared/ai-usage-by-kind.js";
import { IA_CENTRAL, usageBody, usageCost, aiNotes, usdRequest, chosenUsage, usageSeconds } from "../shared/ai-usage.js";
import { ofHome } from "../shared/house.js";
import * as icons from "../shared/icon-set.js";
import { draw, desenhoSvg, html } from "../shared/lit.js";

// CorrerIA (o WhatsApp e qualquer IA com MCP) usa as ferramentas do servidor (ferramentas.py),
// sem a IA daqui: não depende do Usar IA. A linha diz quem usou por último (o cliente do último pedido) e quando.
export function correriaUsageTxt() {
  const u = S.correriaUso, d = u && u.em ? new Date(u.em) : null;
  if (!d || Number.isNaN(d.getTime())) return "Nenhum pedido. Faça um pedido na Conversa do CorrerIA.";  // O texto da família
  const k = isoDay(d), day = k === isoDay(new Date()) ? "hoje" : k === isoDay(new Date(Date.now() - 864e5)) ? "ontem" : `em ${ddmm(k)}`;
  return `${u.app || "CorrerIA"} usou ${day} às ${d.toLocaleTimeString("pt-BR", { hour: "numeric", minute: "2-digit" })}.`;
}

// -- uso da IA (igual ao do EconomIA): hoje, 7 dias e o mês, gráfico por dia e as últimas chamadas
export let usageData = null, usageSel = null;
export function setUsageSel(v) { return (usageSel = v); }
export function setUsageData(v) { return (usageData = v); }
// Cada tipo diz o que é, e o que juntava duas coisas (as novidades, a escolha, a foto do consumível) agora conta cada uma
const USAGE_KIND = { foto: "Digitalizar com IA", identificar: "Identificar item pela foto", catalogo: "Catalogar itens", mensagem: "Ler mensagem colada", busca: "Buscar foto na internet",
  parecer: "Avaliar item com IA", mercado: "Preço de mercado do item", fala: "Falar os itens", novidades: "Novidades dos equipamentos",
  novidades_app: "Novidades dos apps", triagem: "Escolher equipamentos", triagem_apps: "Escolher apps", chat: "Conversa por chat",
  recursos: "Recursos dos equipamentos", apps: "Encontrar apps", manual: "Manual e recall", anexo: "Anexos de itens", anexo_bem: "Anexos de bens", nota_email: "Ler a nota no e-mail", pecas: "Peças e refis do item",
  consumivel: "Ler foto do consumível", cupom: "Leitura de NFC-e/NF-e", voz: "Passar a fala para texto" };
const USAGE_RES = { ok: "", cota: "recusado pelo limite", formato: "resposta que não deu para ler", sem_busca: "sem busca na web", erro: "erro" };
const ddmm = (day) => `${day.slice(8, 10)}/${day.slice(5, 7)}`;
export function whenShort(iso) {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "";
  const hm = d.toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });
  const k = isoDay(d), today = isoDay(new Date()), yest = isoDay(new Date(Date.now() - 864e5));
  return k === today ? `hoje ${hm}` : k === yest ? `ontem ${hm}` : `${ddmm(k)} ${hm}`;
}
function aiName(id) {
  if (!id || id === "padrão do Home Assistant") return "Padrão do Home Assistant";
  if (IA_CENTRAL[id]) return IA_CENTRAL[id];
  const all = [...(aiCache.data?.entities || []), ...(aiCache.data?.agents || [])];
  const x = all.find((e) => e.id === id);
  return x ? x.name : id === "ai_task.simulado" ? "IA simulada (teste)" : id.replace(/^[a-z_]+\./, "").replace(/_/g, " ");
}
export function usageExample() {
  const day = (i) => isoDay(new Date(Date.now() - (6 - i) * 864e5));
  const recent = [["catalogo", "ok", 8.4, 2100, 1], ["foto", "ok", 5.1, 1300, 1], ["busca", "ok", 31.0, 1900, 0], ["foto", "cota", 1.2, 900, 1]]
    .map(([kind, result, seconds, tokens, images], i) => ({ at: new Date(Date.now() - (i * 9 + 4) * 60000).toISOString(), kind, entity: "ai_task.google_ai_task", result, seconds, tokens, images }));
  return { today: { calls: 4, errors: 0, quota: 1, tokens: 6200, images: 3, kinds: { foto: 2, catalogo: 1, busca: 1 }, entities: {} },
    week: { calls: 19, errors: 1, quota: 1, tokens: 31000, images: 14, kinds: { foto: 9, catalogo: 6, busca: 4 }, entities: { "ai_task.google_ai_task": 19 } },
    month: { calls: 47, errors: 2, quota: 1, tokens: 78000, images: 36, kinds: {}, entities: {} },
    days: [2, 0, 5, 3, 0, 5, 4].map((calls, i) => ({ day: day(i), calls, errors: i === 2 ? 1 : 0, quota: i === 6 ? 1 : 0 })), recent, sensor: "sensor.inventaria_ia_hoje" };
}
const LAST_ARROW = html`<svg class="ic sm" viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.CHEVRON_RIGHT)}</svg>`;
const LAST_CLOCK = html`<svg class="ic sm" viewBox="0 0 24 24" aria-hidden="true">${desenhoSvg(icons.CLOCK)}</svg>`;
export const USAGE_APP = { grade: "usage-tiles", quadro: "usage-tile", rotulo: "k", nota: "usage-remark", mil: thousandTokens, num: int, toque: (d) => ({ "data-usage-day": d }),
  ic: (n) => ({ seta: LAST_ARROW, relogio: LAST_CLOCK })[n] || ic({ info: "info", carteira: "wallet" }[n], "sm") };
export const usageName = (k) => `InventarIA: ${USAGE_KIND[k] || k}`;
const USAGE_GROUP_BY = [["linha", "Tipo e IA", "checks"], ["tipo", "Tipo", "layers"], ["ia", "IA", "spark"]];
// o custo do mês, para dentro do usageBody()
function monthCost(u) {
  const v = [u.today, u.week, u.month].map((t) => +(t && t.custo_usd) || 0);
  if (!v.some((n) => n > 0)) return "";
  const kinds = Object.entries((u.month && u.month.custo_tipos) || {});
  const kept = LS.get("inv-uso-por", "linha"), by = USAGE_GROUP_BY.some(([k]) => k === kept) ? kept : "linha";
  const shut = LS.get("inv-uso-por-fechado", false) === true, nameBy = USAGE_GROUP_BY.find(([k]) => k === by)[1];
  const group = kinds.length ? html`<div class="upper-list usage-grouping"><div class="grouping${shut ? " is-closed" : ""}">
      <button type="button" class="grouping-l" id="usage-by-l" data-uso-dobra aria-expanded="${!shut}">${ic("layers", "sm")}<span>Agrupar por</span>${shut ? html`<span class="grouping-val">· ${nameBy}</span>` : ""}${ic("chev", "sm arrow")}</button>
      <div class="seg grouping-seg" role="group" aria-labelledby="usage-by-l" style="--n:${USAGE_GROUP_BY.length}" ?hidden=${shut}>${USAGE_GROUP_BY.map(([k, n, i]) => html`<button type="button" data-uso-por="${k}" aria-pressed="${by === k}">${ic(i, "sm")}<span>${n}</span></button>`)}</div></div></div>` : "";
  return usageCost(v, usageCostRows(kinds, usageName, by), { meio: group });
}
// a IA de cada uso, como no servidor (a de fotos e a de pesquisar, vazias, são a de conversar). A busca com fonte (o Manual e recall) entra no uso
// com o nome, «Claude pelo CorrerIA»: também é do CorrerIA
function usageNotes(u) {
  const x = S.settings, conv = x.ai_chat || "", d = aiCache.data || {};
  return aiNotes({ emUso: [conv, x.ai_entity || conv, x.ai_search || conv], usadas: [...Object.keys(u.month.entities || {}), ...Object.keys(u.week.entities || {})],
    entidades: [...(d.entities || []).filter((e) => !e.central), ...(d.agents || [])].map((e) => ({ id: e.id, nome: e.name })), daCentral: (id) => !!IA_CENTRAL[id] || Object.values(IA_CENTRAL).includes(id) });
}
export let usageOpen = null, usageWhereOpen = false;
export function setUsageOpen(v) { return (usageOpen = v); }
export function setUsageWhereOpen(v) { return (usageWhereOpen = v); }
export function renderUsage(slot) {
  const u = usageData;
  if (!u || !u.today || !(u.days || []).length) { draw(html`<p class="muted">Sem dados de uso ainda.</p>`, slot); return; }
  const readData = readUsage(u);
  usageSel = chosenUsage(readData, usageSel);
  draw(usageBody(readData, { dia: usageSel, aberto: usageOpen, capHoje: true, custo: monthCost(u), notas: { notas: usageNotes(u), aberta: usageWhereOpen },
    ultimos: (u.recent || []).map((c) => ({ nome: USAGE_KIND[c.kind] || c.kind, ia: aiName(c.entity), erro: USAGE_RES[c.result] ?? c.result, motivo: c.error,
      detalhes: [usageSeconds(c.seconds), `${IA_CENTRAL[c.entity] ? "" : "≈ "}${thousandTokens(c.tokens)} tokens`, c.images && plural(c.images, "imagem", "imagens"), c.custo_usd > 0 && usdRequest(c.custo_usd), whenShort(c.at)] })) }), slot);
}
// Os mesmos do servidor (NO_SHARE, NOT_A_BACKUP)
export const NO_API = "O InventarIA não consegue falar com o Home Assistant. Reinicie o InventarIA em Configurações › Aplicativos do Home Assistant.";
export const NO_SHARE = () => window.appsDoSite.casa().noFolder("InventarIA");
export const NO_SPACE = () => `O backup sozinho está parado: há menos de 2 GB livres no ${ofHome().maquina}. Libere espaço.`;
export const NOT_A_BACKUP = "Este arquivo não é um backup do InventarIA. Escolha o arquivo de um Exportar ou de um backup.";
