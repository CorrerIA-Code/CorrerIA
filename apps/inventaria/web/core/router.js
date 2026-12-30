/* O endereço (#…) de cada tela. */
import { finalize } from "../components/dialog.js";
import { toast } from "../components/toast.js";
import { showItemSheet } from "../screens/item-sheet.js";
import { renderView } from "./render.js";
import { D, S, aiOn, assetsOn, consOn, isSearch, isAssets, isCons, itemsOn, mainTab, researchOn, researchTab } from "./state.js";
import { ALL_TABS, IN_MORE, moreTab } from "./theme.js";

// ------------------------------------------------------------------ rotas
export function parseHash(h = location.hash) {
  const raw = h.replace(/^#\/?/, "");
  const [path, qs = ""] = raw.split("?");
  const parts = path.split("/").filter(Boolean).map((p) => { try { return decodeURIComponent(p); } catch { return p; } });
  const q = Object.fromEntries(new URLSearchParams(qs));
  switch (parts[0]) {
    case "c": return D && D.bens && parts[1] === D.bens.id ? { name: "bens", q } : D && D.cons && parts[1] === D.cons.id ? { name: "cons", q } : { name: "room", id: parts[1], q, conferir: parts[2] === "conferir" }; // #/c/<id>/conferir
    case "bens": return assetsOn() ? { name: "bens", q } : { name: "menu" }; // bens desligados: o menu Mais
    case "consumiveis": return consOn() ? { name: "cons", q } : { name: "menu" };
    case "vendas": return { name: itemsOn() || assetsOn() ? "vendas" : mainTab(), q };
    case "amados": return consOn() ? { name: "amados", q } : { name: "menu" };
    case "i": return { name: "item", id: parts[1], q };
    case "buscar": return { name: "search", q };
    case "itens": return itemsOn() ? { name: "itens", q: { ...q, tipo: "casa" } } : { name: mainTab(), q };
    case "relatorio": return { name: "report", q };
    case "comodos": return { name: itemsOn() ? "rooms" : mainTab(), q }; // sem os itens da casa, a aba é Bens (ou Consumíveis)
    case "mais": // #/mais é o menu; #/mais/<aba> é o endereço antigo de Configurações (e de Novidades)
      if (!parts[1]) return { name: "menu", q };
      if (parts[1] === "novidades") return aiOn() ? { name: "news", tab: researchTab("novidades"), q } : { name: "menu", q };
      if (parts[1] === "sobre") return { name: "about", q }; // como no CronologIA (#/mais/sobre)
      return { name: "data", tab: moreTab(parts[1]), q };
    case "config": return { name: "data", tab: moreTab(parts[1]), q };
    case "dados": return { name: "data", tab: "dados", q }; // o endereço antigo dos Dados
    case "novidades": return aiOn() ? { name: "news", tab: researchTab("novidades"), q } : { name: "menu", q }; // o endereço de antes (e o do aviso no celular)
    case "pesquisas": return researchOn() ? { name: "news", tab: parts[1] ? researchTab(parts[1]) : "", q } : { name: "menu", q }; // usa a IA (ou o SerpApi): desligada, fica o menu
    case "categorias": return { name: "cats", q };
    case "graficos": return { name: "charts", q };
    case "sobre": return { name: "about", q };
    default: return { name: "home", q };
  }
}
export function hashOf(r) {
  switch (r.name) {
    case "room": return `#/c/${encodeURIComponent(r.id)}${r.conferir ? "/conferir" : r.q && r.q.zona ? `?zona=${encodeURIComponent(r.q.zona)}` : ""}`; // Uma zona só
    case "item": return `#/i/${encodeURIComponent(r.id)}`;
    case "search": {
      const q = Object.fromEntries(Object.entries(r.q || {}).filter(([, v]) => v));
      const qs = new URLSearchParams(q).toString();
      return "#/buscar" + (qs ? "?" + qs : "");
    }
    case "itens": { // O tipo é sempre o dos itens da casa (não vai no endereço)
      const q = Object.fromEntries(Object.entries(r.q || {}).filter(([k, v]) => v && k !== "tipo"));
      const qs = new URLSearchParams(q).toString();
      return "#/itens" + (qs ? "?" + qs : "");
    }
    case "report": return "#/relatorio";
    case "rooms": return "#/comodos";
    case "menu": return "#/mais";
    case "news": return "#/pesquisas" + (r.tab ? `/${r.tab}` : "");
    case "cats": return "#/categorias";
    case "charts": return "#/graficos";
    case "bens": return "#/bens";
    case "cons": return "#/consumiveis";
    case "vendas": return "#/vendas";
    case "amados": return "#/amados";
    case "about": return "#/sobre";
    case "data": { const t = moreTab(r.tab); return t === ALL_TABS[0][0] ? "#/config" : `#/config/${t}`; }
    default: return "#/";
  }
}
export let base = { name: "home", q: {} };
export function setBase(v) { return (base = v); }
export let renderedEl = null;
export function setRendered(v) { return (renderedEl = v); }
export let inAppNavs = 0;
export function setInAppNavs(v) { return (inAppNavs = v); }
export let sheet = null;
export function setSheet(v) { return (sheet = v); }
export const scrollMemo = new Map();

export function onRoute() {
  if (!S.loaded) return;
  const r = parseHash();
  if (r.name === "item") {
    const it = D.itemById.get(r.id);
    if (!it) {
      if (sheet) finalize(sheet);
      if (!S.naoAbriu) toast("Este item não existe mais.");
      location.replace(renderedEl ? hashOf(base) : "#/");
      return;
    }
    if (!renderedEl) { base = isAssets(it.room) ? { name: "bens", q: {} } : isCons(it.room) ? { name: "cons", q: {} } : { name: "room", id: it.room, q: {} }; renderView(true); }
    showItemSheet(it);
    return;
  }
  if (IN_MORE.includes(r.name) && location.hash.split("?")[0] !== hashOf(r)) { // endereço antigo: troca pelo de agora
    try { history.replaceState(history.state, "", hashOf(r)); } catch { /* ok */ }
  }
  const hadSheet = !!sheet;
  if (sheet) finalize(sheet);
  if (renderedEl && renderedEl === hashOf(r) && (hadSheet || isSearch(r.name))) { base = r; return; }
  if (renderedEl) scrollMemo.set(renderedEl, window.scrollY);
  base = r;
  renderView(true);
}
