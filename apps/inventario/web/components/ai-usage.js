/* O cartão do Uso da IA. */
import { corpoUso } from "../core/shared-html.js";
import { S } from "../core/state.js";
import { LS, iconText, int, plural } from "../helpers/format.js";
import { aiCache } from "../screens/settings.js";
import { linhasCustoUso, milTokens, usoLido } from "../shared/ai-usage-by-kind.js";
import { IA_CENTRAL, custoUso, notasIA, usdPedido, usoEscolhido, usoSegundos } from "../shared/ai-usage.js";
import { daCasa } from "../shared/house.js";
import { desenhar, html } from "../shared/lit.js";

// CorrerIA (o WhatsApp e qualquer IA com MCP) usa as ferramentas do servidor (ferramentas.py),
// sem a IA daqui: não depende do Usar IA. A linha diz quem usou por último (o cliente do último pedido) e quando.
export function correriaUsoTxt() {
  const u = S.correriaUso, d = u && u.em ? new Date(u.em) : null;
  if (!d || Number.isNaN(d.getTime())) return "Nenhum pedido. Faça um pedido na Conversa do CorrerIA.";  // O texto da família
  const k = ymd(d), dia = k === ymd(new Date()) ? "hoje" : k === ymd(new Date(Date.now() - 864e5)) ? "ontem" : `em ${ddmm(k)}`;
  return `${u.app || "CorrerIA"} usou ${dia} às ${d.toLocaleTimeString("pt-BR", { hour: "numeric", minute: "2-digit" })}.`;
}

// -- uso da IA (igual ao do EconomIA): hoje, 7 dias e o mês, gráfico por dia e as últimas chamadas
export let usageData = null, usageSel = null;
export function setUsageSel(v) { return (usageSel = v); }
export function setUsageData(v) { return (usageData = v); }
// Cada tipo diz o que é, e o que juntava duas coisas (as novidades, a escolha, a foto do consumível) agora conta cada uma
const USAGE_KIND = { foto: "Digitalizar com IA", identificar: "Identificar item pela foto", catalogo: "Catalogar itens", busca: "Buscar foto na internet",
  parecer: "Avaliar item com IA", mercado: "Preço de mercado do item", fala: "Falar os itens", novidades: "Novidades dos equipamentos",
  novidades_app: "Novidades dos apps", triagem: "Escolher equipamentos", triagem_apps: "Escolher apps", chat: "Conversa por chat",
  recursos: "Recursos dos equipamentos", apps: "Encontrar apps", manual: "Manual e recall", anexo: "Anexos de itens", anexo_bem: "Anexos de bens", nota_email: "Ler a nota no e-mail", pecas: "Peças e refis do item",
  consumivel: "Ler foto do consumível", cupom: "Leitura de NFC-e/NF-e", voz: "Passar a fala para texto" };
const USAGE_RES = { ok: "", cota: "recusado pelo limite", formato: "fora do formato", sem_busca: "sem busca na web", erro: "erro" };
const ymd = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
const ddmm = (day) => `${day.slice(8, 10)}/${day.slice(5, 7)}`;
export function whenShort(iso) {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "";
  const hm = d.toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" });
  const k = ymd(d), today = ymd(new Date()), yest = ymd(new Date(Date.now() - 864e5));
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
  const day = (i) => ymd(new Date(Date.now() - (6 - i) * 864e5));
  const recent = [["catalogo", "ok", 8.4, 2100, 1], ["foto", "ok", 5.1, 1300, 1], ["busca", "ok", 31.0, 1900, 0], ["foto", "cota", 1.2, 900, 1]]
    .map(([kind, result, seconds, tokens, images], i) => ({ at: new Date(Date.now() - (i * 9 + 4) * 60000).toISOString(), kind, entity: "ai_task.google_ai_task", result, seconds, tokens, images }));
  return { today: { calls: 4, errors: 0, quota: 1, tokens: 6200, images: 3, kinds: { foto: 2, catalogo: 1, busca: 1 }, entities: {} },
    week: { calls: 19, errors: 1, quota: 1, tokens: 31000, images: 14, kinds: { foto: 9, catalogo: 6, busca: 4 }, entities: { "ai_task.google_ai_task": 19 } },
    month: { calls: 47, errors: 2, quota: 1, tokens: 78000, images: 36, kinds: {}, entities: {} },
    days: [2, 0, 5, 3, 0, 5, 4].map((calls, i) => ({ day: day(i), calls, errors: i === 2 ? 1 : 0, quota: i === 6 ? 1 : 0 })), recent, sensor: "sensor.inventaria_ia_hoje" };
}
const ULT_SETA = `<svg class="ic sm" viewBox="0 0 24 24" aria-hidden="true"><path d="m9 18 6-6-6-6"/></svg>`;
const ULT_RELOGIO = `<svg class="ic sm" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg>`;
export const USO_APP = { grade: "uso-tiles", quadro: "uso-tile", rotulo: "k", nota: "uso-nota", mil: milTokens, num: int, toque: (d) => `data-usage-day="${d}"`,
  ic: (n) => ({ seta: ULT_SETA, relogio: ULT_RELOGIO })[n] || iconText({ info: "info", carteira: "wallet" }[n], "sm") };
export const nomeUso = (k) => `InventarIA: ${USAGE_KIND[k] || k}`;
const USO_AGRUPAR = [["linha", "Tipo e IA", "checks"], ["tipo", "Tipo", "tag"], ["ia", "IA", "spark"]];
// o custo do mês, em texto: vai para dentro do corpoUso(), que ainda é texto (por isso o iconText)
function custoDoMes(u) {
  const v = [u.today, u.week, u.month].map((t) => +(t && t.custo_usd) || 0);
  if (!v.some((n) => n > 0)) return "";
  const tipos = Object.entries((u.month && u.month.custo_tipos) || {});
  const guardado = LS.get("inv-uso-por", "linha"), por = USO_AGRUPAR.some(([k]) => k === guardado) ? guardado : "linha";
  const shut = LS.get("inv-uso-por-fechado", false) === true, nomePor = USO_AGRUPAR.find(([k]) => k === por)[1];
  const agrupar = tipos.length ? `<div class="alto-lista uso-agrupar"><div class="agrupar${shut ? " fechado" : ""}">
      <button type="button" class="agrupar-l" id="uso-por-l" data-uso-dobra aria-expanded="${!shut}">${iconText("layers", "sm")}<span>Agrupar por</span>${shut ? `<span class="agrupar-val">· ${nomePor}</span>` : ""}${iconText("chev", "sm seta")}</button>
      <div class="seg agrupar-seg" role="group" aria-labelledby="uso-por-l" style="--n:${USO_AGRUPAR.length}" ${shut ? "hidden" : ""}>${USO_AGRUPAR.map(([k, n, i]) => `<button type="button" data-uso-por="${k}" aria-pressed="${por === k}">${iconText(i, "sm")}<span>${n}</span></button>`).join("")}</div></div></div>` : "";
  return custoUso(v, linhasCustoUso(tipos, nomeUso, por), { meio: agrupar });
}
// a IA de cada uso, como no servidor (a de fotos e a de pesquisar, vazias, são a de conversar). A busca com fonte (o Manual e recall) entra no uso
// com o nome, «Claude pelo CorrerIA»: também é do CorrerIA
function notasDoUso(u) {
  const x = S.settings, conv = x.ai_chat || "", d = aiCache.data || {};
  return notasIA({ emUso: [conv, x.ai_entity || conv, x.ai_search || conv], usadas: [...Object.keys(u.month.entities || {}), ...Object.keys(u.week.entities || {})],
    entidades: [...(d.entities || []).filter((e) => !e.central), ...(d.agents || [])].map((e) => ({ id: e.id, nome: e.name })), daCentral: (id) => !!IA_CENTRAL[id] || Object.values(IA_CENTRAL).includes(id) });
}
export let usageOpen = null, usageOndeOpen = false;
export function setUsageOpen(v) { return (usageOpen = v); }
export function setUsageOndeOpen(v) { return (usageOndeOpen = v); }
export function renderUsage(slot) {
  const u = usageData;
  if (!u || !u.today || !(u.days || []).length) { desenhar(html`<p class="muted">Sem dados de uso ainda.</p>`, slot); return; }
  const lido = usoLido(u);
  usageSel = usoEscolhido(lido, usageSel);
  desenhar(corpoUso(lido, { dia: usageSel, aberto: usageOpen, capHoje: true, custo: custoDoMes(u), notas: { notas: notasDoUso(u), aberta: usageOndeOpen },
    ultimos: (u.recent || []).map((c) => ({ nome: USAGE_KIND[c.kind] || c.kind, ia: aiName(c.entity), erro: USAGE_RES[c.result] ?? c.result, motivo: c.error,
      detalhes: [usoSegundos(c.seconds), `${IA_CENTRAL[c.entity] ? "" : "≈ "}${milTokens(c.tokens)} tokens`, c.images && plural(c.images, "imagem", "imagens"), c.custo_usd > 0 && usdPedido(c.custo_usd), whenShort(c.at)] })) }), slot);
}
// Os mesmos do servidor (SEM_SHARE, NAO_E_BACKUP)
export const NO_API = "O app não consegue falar com o Home Assistant. Reinicie o InventarIA em Configurações › Aplicativos do Home Assistant.";
export const SEM_SHARE = () => window.appsDoSite.casa().semPasta("InventarIA");
export const SEM_ESPACO = () => `O backup sozinho está parado: há menos de 2 GB livres no ${daCasa().maquina}. Libere espaço.`;
export const NAO_E_BACKUP = "Este arquivo não é um backup do InventarIA. Escolha o arquivo de um Exportar ou de um backup.";
