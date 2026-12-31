/* O estado da tela e o que se guarda no aparelho. */
import { API } from "../api/server.js";
import { warDays } from "../components/fields.js";
import { LS, int, money, moneyR, norm, plural } from "../helpers/format.js";
import { joinE } from "../screens/settings-news.js";
import { html, live, chunks } from "../shared/lit.js";
import { CAT, CCAT, applyCats } from "./constants.js";
import { COPY_NUMBERS, DELETED_NUMBERS, FREE_NUMBERS, PHOTO_NUMBERS, VOICE_NUMBERS } from "../shared/number-field.js";

export function debounce(fn, ms) { let t; return (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); }; } // função: há arquivo que a chama já ao carregar
export const tokens = (q) => norm(q).split(/\s+/).filter(Boolean);
export function hl(text, toks) {
  text = String(text ?? "");
  if (!toks || !toks.length) return text;
  let ns = "";
  const map = [];
  for (let i = 0; i < text.length; i++) for (const ch of norm(text[i])) { ns += ch; map.push(i); }
  const marks = new Uint8Array(text.length);
  for (const t of toks) {
    let p = 0;
    while ((p = ns.indexOf(t, p)) !== -1) { for (let k = p; k < p + t.length; k++) marks[map[k]] = 1; p += t.length; }
  }
  const out = [];
  for (let i = 1, src = 0; i <= text.length; i++) {
    if (i < text.length && marks[i] === marks[src]) continue;
    const t = text.slice(src, i);
    out.push(marks[src] ? html`<mark>${t}</mark>` : t);
    src = i;
  }
  return chunks(out);
}
export const snippet = (s, n = 90) => { s = String(s || "").replace(/\s+/g, " ").trim(); return s.length > n ? s.slice(0, n - 1).trimEnd() + "…" : s; };

// ------------------------------------------------------------------ estado
export const S = { rooms: [], items: [], rev: 0, updatedAt: null, user: null, version: "", features: {}, settings: {}, prazos: {}, vida: {}, loaded: false, error: null, stale: false };
// Opções da casa (Mais), iguais em todos os aparelhos: a IA vem ligada; as zonas, desligadas.
// Desligar só esconde: nada do que já foi gravado se perde.
export const aiOn = () => S.settings.ai !== false;
export const zonesOn = () => S.settings.zones === true;
// Desligada, a Garantia até some da ficha e do editor; a data gravada fica guardada
export const warOn = () => S.settings.garantia !== false && (itemsOn() || assetsOn());
// Anexos (Opções), desligados de início: os arquivos dos itens da casa, dos bens e dos vendidos
export const attOn = () => S.settings.anexos === true && (itemsOn() || assetsOn());
export const newsOn = () => aiOn() && S.settings.news !== false; // Novidades: precisa da IA e pode ser desligada em Opções
export const appsOn = () => newsOn() && S.settings.news_apps === true; // Apps do celular nas Novidades: desligado de início
// Os apps do computador nas Novidades (a lista que a pessoa escreve ou que a IA lê dos prints): desligado de início
export const pcOn = () => newsOn() && S.settings.news_pc === true;
export const someApp = () => appsOn() || pcOn();
// Mais › Pesquisas da IA, em abas: Novidades (com as Novidades ligadas), Recursos (os eletrônicos) e Pareceres (com os consumíveis). Com a
// IA desligada, o Preço de mercado do SerpApi segue valendo: a tela fica só com ele, e com o nome dele
export const researchOn = () => aiOn() || (serpGroceryOn() && (itemsOn() || assetsOn()));
export const researchName = () => (aiOn() ? "Pesquisas da IA" : "Preços de mercado");
// Recalls e Manuais, com a busca com fonte ligada (o Manual e recall das Integrações)
export const manResearchOn = () => aiOn() && !!S.busca && S.busca.modo !== "desligado" && (itemsOn() || assetsOn());
export const researchTabs = () => [newsOn() && ["novidades", "Novidades", "spark"], aiOn() && ["recursos", "Recursos", "sliders"], (itemsOn() || assetsOn()) && ["mercado", "Preços de mercado", "wallet"],
  manResearchOn() && ["recalls", "Recalls", "alert"], manResearchOn() && ["manuais", "Manuais", "book"], aiOn() && consOn() && ["pareceres", "Pareceres", "star"]].filter(Boolean);
export const researchTab = (t) => { const T = researchTabs(); return (T.find(([k]) => k === t) || T[0])[0]; };
export const researchDesc = () => { const t = joinE(researchTabs().map(([, l]) => l.toLowerCase())); return `${t[0].toUpperCase()}${t.slice(1)}, pela internet.`; };
export const sensorsOn = () => S.settings.ha_sensors === true; // sensores no Home Assistant: só com a opção ligada
export let D = null;
export const roomFilter = {};
export let firstHome = true;
export function setFirstHome(v) { return (firstHome = v); }
export let focusSearch = false;
export function setFocusSearch(v) { return (focusSearch = v); }

// Bens: o que tem valor e fica fora de casa (casa, terreno, carro). Uma área do sistema (kind "bens"), fora da lista
// de cômodos: conta no patrimônio, nos gráficos e na busca; o relatório mostra à parte.
export const ASSETS_NEW = "@bens"; // a área ainda não existe: é criada ao gravar o primeiro bem
export const ASSETS_GROUPS = [["imoveis", "Imóveis"], ["veiculos", "Veículos"], ["", "Outros"]];
export const assetsGroup = (it) => (it.cat === "imoveis" || it.cat === "veiculos" ? it.cat : "");
// Pela garantia, a que acabou, a que acaba em até 60 dias, «Acaba em breve» (a conta do warTxt da ficha), a que vale e os sem garantia
// Os números das Opções que a casa escolheu, com o de início de um servidor de antes (o number_options.py)
const HOUSE_NUMBERS = { garantia_dias: 30, devolver_dias: 2, garantia_grafico: 90, valioso_reais: 1000, ...Object.fromEntries(Object.entries({ ...COPY_NUMBERS, ...DELETED_NUMBERS, ...FREE_NUMBERS, ...PHOTO_NUMBERS, ...VOICE_NUMBERS }).map(([key, o]) => [key, o.start])) };
export const houseNumber = (key) => S.settings?.[key] ?? HOUSE_NUMBERS[key];
export const ASSETS_WARRANTY = [["acabou", "Garantia acabou"], ["breve", "Acaba em breve"], ["valendo", "Na garantia"], ["sem", "Sem garantia"]];
export const assetsWarranty = (it) => { const n = warDays(it); return n == null ? "sem" : n < 0 ? "acabou" : n <= 60 ? "breve" : "valendo"; };
export const assetsOn = () => S.settings.bens !== false; // Mais > Configurações > Opções > Usar bens (desligar não apaga)
// O inventário guarda três tipos, cada um com a sua chave (Opções; pelo menos um ligado; desligar não apaga): os itens da casa (os cômodos e o que
// há neles), os bens (fora de casa) e os consumíveis (o que se gasta e se compra de novo: sabão em pó, filtro de café). Os consumíveis são
// outra área do sistema (kind "consumiveis"), sem cômodo nem zona, e não contam no patrimônio, nos gráficos nem no relatório; aparecem na tela
// deles, no Agora e na busca.
export const CONS_NEW = "@consumiveis"; // a área ainda não existe: é criada ao gravar o primeiro consumível
export const itemsOn = () => S.settings.itens !== false;
export const consOn = () => S.settings.consumiveis === true;
// Consumíveis por cômodo: cada consumível pode dizer em que cômodo é usado (it.usedIn), para a Ronda da casa do CorrerIA
export const consRoomOn = () => consOn() && itemsOn() && S.settings.cons_comodo === true;
// Mais de um cômodo (uma lista de ids; o gravado antes, um id só, vale como uma lista de um). usedAt: os cômodos, na ordem da casa
export const usedIds = (it) => (it && it.usedIn ? [].concat(it.usedIn) : []);
export const usedAt = (it) => (consRoomOn() && usedIds(it).length ? S.rooms.filter((r) => !r.kind && usedIds(it).includes(r.id)) : []);
export const usedNames = (it) => usedAt(it).map((r) => r.name).join(", ");
// o que tem categoria da casa e vai à venda: os itens ou, sem os itens da casa, os bens
export const goodsNoun = () => (itemsOn() ? ["item", "itens"] : ["bem", "bens"]);
export const kindsOn = () => [itemsOn(), assetsOn(), consOn()].filter(Boolean).length;
// a tela principal de cada tipo: a dos itens da casa é a aba Cômodos; sem eles, a aba vira Bens (ou Consumíveis). Com os consumíveis ligados, a aba
// é Consumíveis, e Cômodos vai para o Mais (o Agora continua com os cômodos): o tipo dos itens da casa é a tela Itens (#/itens, o Buscar só com
// eles); Cômodos fica no Mais
export const mainTab = () => (consOn() ? "cons" : itemsOn() ? "itens" : assetsOn() ? "bens" : "cons");
export const KIND = { itens: ["#/itens", "package", "Itens"], bens: ["#/bens", "car", "Bens"], cons: ["#/consumiveis", "drop", "Consumíveis"] };
export const isSearch = (n) => n === "search" || n === "itens"; // a tela Itens é o Buscar com os itens da casa
export const correriaOn = () => S.settings.correria === true; // Mais > Configurações > Integrações > CorrerIA (desligado de início)
export const visionOn = () => !!(S.apis && S.apis.vision);
export const serpPhotosOn = () => !!(S.apis && S.apis.serpapi_fotos);
export const serpGroceryOn = () => !!(S.apis && S.apis.serpapi_mercado);
// Valor de hoje (Mais > Configurações > Integrações > GerencIA, desligado de início): com a depreciação que o GerencIA
// publica (a perda por ano, em %, de cada categoria; negativa: valoriza), o valor perde a taxa por ano, composta, desde
// a data do valor (valueAt). A mesma conta do bens.valor_hoje do GerencIA e do valor_hoje do enabled.py. Só na tela: o
// valor gravado (e o da ficha, ao editar) não muda.
export const deprecOn = () => S.settings.deprec === true && !!(S.gerencia && S.gerencia.taxas);
// Anotações no MemorIA (Integrações › MemorIA, desligado de início; o cartão só com o MemorIA oferecendo). Os aparelhos do Home Assistant e
// a pilha de cada item (Integrações; vem desligada)
export const apOn = () => S.settings.aparelhos === true && itemsOn();
// O que ele usa (Mais › Configurações › Opções; vem desligada): as peças que um item da casa troca de tempos em tempos
export const partsOn = () => S.settings.pecas === true && itemsOn();
export const sparePartsOf = (it) => (partsOn() && it && !isAssets(it.room) && !isCons(it.room) ? it.pecas || [] : []);
// o nome que vai para a lista de compras, com o código (o nome_de do spare_parts.py)
const partName = (p) => (!p.codigo || p.nome.toLowerCase().includes(p.codigo.toLowerCase()) ? p.nome : `${p.nome} ${p.codigo}`);
export const purchasePart = (it, p) => ({ id: `peca:${it.id}:${p.id}`, name: partName(p) });
export const purchasesPart = () => (partsOn() ? D.pat.flatMap((it) => sparePartsOf(it).map((p) => purchasePart(it, p))) : []);
export const BATTERIES = ["AA", "AAA", "CR2032", "CR2450", "9V", "Recarregável"]; // os botões da Pilha no Editar; o Outro escreve
// quanto cada item com medidor gasta de luz por mês (dentro dos aparelhos do Home Assistant; vem desligado)
export const electricityOn = () => S.settings.luz === true && apOn();
export const lightOf = (it) => (electricityOn() && S.luz ? S.luz.gastos.find((g) => g.id === it.id) : null);
// o reais, o kwh_txt e o txt do item_energy.py: sem os centavos a partir de R$ 10
export const electricityBrl = (v) => (v >= 10 ? moneyR(v) : money(v));
export const electricityKwh = (n) => `${n >= 10 ? int(Math.round(n)) : n.toFixed(1).replace(".", ",")}\u00a0kWh`;
export const electricityTxt = (g) => (g.kwh == null ? `Medindo há ${plural(g.dias, "dia", "dias")}` : g.reais != null ? `${electricityBrl(g.reais)} por mês · ${electricityKwh(g.kwh)}` : `${electricityKwh(g.kwh)} por mês`);
export const pillTxt = (p) => (!p || !p.tipo ? "" : p.n > 1 ? `${p.n} ${p.tipo}` : p.tipo);
export const memoriaOn = () => S.settings.memoria === true && S.memoria === true;
export const rateOf = (it) => { const t = (S.gerencia && S.gerencia.taxas) || {}, c = it.cat || "outros"; return c in t ? +t[c] : 10; };
export const isoDay = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
export const localDay = (s) => { const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(s || "")); return m ? new Date(+m[1], +m[2] - 1, +m[3]) : null; };
export function todayValue(it, today = new Date()) {
  const v = +it.value || 0, d0 = localDay(it.valueAt || it.createdAt);
  if (!v || !deprecOn() || !d0) return v;
  const h = new Date(today.getFullYear(), today.getMonth(), today.getDate());
  return v * (1 - rateOf(it) / 100) ** (Math.max(0, Math.round((h - d0) / 864e5)) / 365.25);
}
export const rateTxt = (t) => (t > 0 ? `−${String(+t).replace(".", ",")}%` : t < 0 ? `+${String(-t).replace(".", ",")}%` : "0%");
export const shortDate = (s) => { const d = localDay(s); return d ? `${String(d.getDate()).padStart(2, "0")}/${String(d.getMonth() + 1).padStart(2, "0")}/${d.getFullYear()}` : ""; };
export const vl = (it) => (D && D.vh && D.vh.has(it.id) ? D.vh.get(it.id) : todayValue(it));
export function derive() {
  const sorted = S.rooms.toSorted((a, b) => (a.order ?? 0) - (b.order ?? 0));
  const area = sorted.find((r) => r.kind === "bens") || null, assets = assetsOn() ? area : null;
  const areaC = sorted.find((r) => r.kind === "consumiveis") || null, cons = consOn() ? areaC : null;
  const rooms = itemsOn() ? sorted.filter((r) => !r.kind) : [], all = [...rooms, ...(assets ? [assets] : []), ...(cons ? [cons] : [])];
  const hid = new Set(sorted.filter((r) => !all.includes(r)).map((r) => r.id));
  // Os consumíveis arquivados (o Substituir) ficam fora de tudo; só na lista deles (D.arqItems), na busca e na ficha
  const aliveItems = S.items.filter((i) => !i.archived), fileItems = cons ? S.items.filter((i) => i.archived && i.room === cons.id) : [];
  const items = hid.size ? aliveItems.filter((i) => !hid.has(i.room)) : aliveItems; // os itens que aparecem (sem os de um tipo desligado)
  const pat = cons ? items.filter((i) => i.room !== cons.id) : items; // os que contam no patrimônio: sem os consumíveis
  const roomById = new Map(all.map((r) => [r.id, r]));
  const byRoom = new Map(all.map((r) => [r.id, []]));
  const photoItems = new Map();
  const catTotals = new Map();
  const vh = new Map(S.items.map((it) => [it.id, todayValue(it)]));
  let total = 0;
  for (const it of items) {
    if (!byRoom.has(it.room)) byRoom.set(it.room, []);
    byRoom.get(it.room).push(it);
    const v = vh.get(it.id) || 0;
    if (!cons || it.room !== cons.id) total += v;
    // Um consumível conta na categoria dele (a dos consumíveis; uma de antes, em Outros)
    const c = cons && it.room === cons.id ? (CCAT[it.cat] ? it.cat : "c-outros") : CAT[it.cat] ? it.cat : "outros";
    const ct = catTotals.get(c) || { value: 0, count: 0 };
    ct.value += v; ct.count += 1;
    catTotals.set(c, ct);
    for (const p of it.photos || []) { if (!photoItems.has(p)) photoItems.set(p, []); photoItems.get(p).push(it); }
  }
  const roomTotals = new Map();
  for (const [rid, list] of byRoom) {
    list.sort((a, b) => (a.seq || 0) - (b.seq || 0));
    roomTotals.set(rid, list.reduce((s, i) => s + (vh.get(i.id) || 0), 0));
  }
  const files = new Set();
  for (const it of items) for (const p of it.photos || []) files.add(p);
  for (const r of rooms) for (const p of r.photos || []) files.add(p.file);
  const assetsItems = assets ? byRoom.get(assets.id) || [] : [], assetsTotal = assets ? roomTotals.get(assets.id) || 0 : 0;
  const consItems = cons ? byRoom.get(cons.id) || [] : [];
  // O id de quem o Juntar pôs num item (o link de uma tarefa, de uma anotação, de uma mensagem) abre esse item
  const allItems = [...items, ...fileItems], byId = new Map(allItems.flatMap((i) => (i.joined || []).map((x) => [x.id, i])));
  for (const i of allItems) byId.set(i.id, i);
  D = { vh, rooms, allRooms: all, bens: assets, bensItems: assetsItems, bensTotal: assetsTotal, cons, consItems, arqItems: fileItems, pat, houseTotal: total - assetsTotal, houseCount: pat.length - assetsItems.length, items,
    roomById, byRoom, roomTotals, catTotals, photoItems, total, photoCount: files.size, itemById: byId };
}
export const isAssets = (rid) => rid === ASSETS_NEW || (!!D.bens && rid === D.bens.id);
export const isCons = (rid) => rid === CONS_NEW || (!!D.cons && rid === D.cons.id);
export const isArea = (rid) => isAssets(rid) || isCons(rid); // fora dos cômodos: sem zona, sem a seleção da busca
export const assetsId = () => D.bens?.id || ASSETS_NEW, consId = () => D.cons?.id || CONS_NEW;
// as opções de cômodo de um item: os cômodos e, no fim, Bens e Consumíveis
export const roomOptions = (sel) => chunks([...D.rooms, ...(assetsOn() ? [D.bens || { id: ASSETS_NEW, name: "Bens" }] : []), ...(consOn() ? [D.cons || { id: CONS_NEW, name: "Consumíveis" }] : [])]
  .map((r) => html`<option value="${r.id}" .selected=${live(r.id === sel)}>${r.name}</option>`));
export async function realRoom(rid) { // "@bens" ou "@consumiveis": cria a área (uma vez) e devolve o id dela
  if (rid !== ASSETS_NEW && rid !== CONS_NEW) return rid;
  const res = await API.post("api/rooms", { kind: rid.slice(1) });
  setRev(res.rev); S.rooms = res.rooms; if (res.cats) { S.cats = res.cats; applyCats(res.cats); } derive();
  return res.room.id;
}
export const tagOf = (it) => `${D.roomById.get(it.room)?.code || "ITM"}-${String(it.seq || 0).padStart(3, "0")}`;
export const previousNames = (it) => [...new Set((it.joined || []).map((x) => x.name))].filter((n) => n && norm(n) !== norm(it.name)); // Os dos que entraram nele no Juntar
export const zonesOf = (rid) => [...new Set((D.byRoom.get(rid) || []).map((i) => i.zone).filter(Boolean))];
export const lastRoom = () => { const r = LS.get("lastRoom", null); return D.rooms.some((x) => x.id === r) ? r : D.rooms[0]?.id || ""; };
export function upsertItem(it) { const i = S.items.findIndex((x) => x.id === it.id); if (i >= 0) S.items[i] = it; else S.items.push(it); }
export function removeItem(id) { S.items = S.items.filter((x) => x.id !== id); }
export function upsertRoom(r) { const i = S.rooms.findIndex((x) => x.id === r.id); if (i >= 0) S.rooms[i] = r; else S.rooms.push(r); }
export const setRev = (rev) => { if (rev) S.rev = rev; };
