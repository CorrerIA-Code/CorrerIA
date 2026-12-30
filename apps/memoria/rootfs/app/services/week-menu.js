// O Cardápio da semana de um bloco de receitas. O bloco com a opção ligada (`cardapio: true`) guarda no `menu` o que vai em cada dia: {"2026-12-28":
// {page: "id da folha"} ou {txt: "Pizza"}}. Os dias que passaram ficam guardados, para repetir a semana. Serve ao servidor e à tela.
import { sheetItems } from "./ingredients.js";
import { linksToText } from "../helpers/links.js";
import { firstLine } from "../helpers/writing.js";
import { fold } from "../shared/text.js";
import { toIsoDay } from "../shared/dates.js";
import { NAME } from "../shared/text-sizes.js";

/** Quantos dias a janela mostra, de hoje em diante. */
export const MEAL_PLAN_DAYS = 7;
export const MAX_TXT = NAME;
const WEEK = ["Domingo", "Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado"];

const p2 = (n) => String(n).padStart(2, "0");
const more = (d, n) => new Date(d.getFullYear(), d.getMonth(), d.getDate() + n, 12);

/** O dia existe? ("2026-02-30", não.) */
export function dayOk(day) {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(day || ""));
  return !!m && toIsoDay(new Date(+m[1], +m[2] - 1, +m[3], 12)) === day;
}

/** Os sete dias da janela, de hoje em diante, ou de outro começo: [{dia, nome: "Hoje", "Amanhã" ou "Segunda, 28/12"}]. */
export function week(today, start = today) {
  const near = { [toIsoDay(today)]: "Hoje", [toIsoDay(more(today, 1))]: "Amanhã" };
  return Array.from({ length: MEAL_PLAN_DAYS }, (_, i) => {
    const d = more(start, i);
    const day = toIsoDay(d);
    return { dia: day, nome: near[day] || `${WEEK[d.getDay()]}, ${p2(d.getDate())}/${p2(d.getMonth() + 1)}` };
  });
}

const choice = (v) => {
  if (!v || typeof v !== "object") return null;
  if (typeof v.page === "string" && /^[a-z0-9]{6,32}$/i.test(v.page)) return { page: v.page };
  const txt = typeof v.txt === "string" ? v.txt.replace(/\s+/g, " ").trim().slice(0, MAX_TXT) : "";
  return txt ? { txt } : null;
};

/** O menu de um arquivo (importado, de um backup): só os dias e as escolhas que valem; vazio, undefined. */
export function menuIn(v) {
  const out = {};
  for (const [day, x] of Object.entries(v && typeof v === "object" && !Array.isArray(v) ? v : {})) {
    const e = dayOk(day) && choice(x);
    if (e) out[day] = e;
  }
  return Object.keys(out).length ? out : undefined;
}

/** O menu com a escolha de um dia (null: tira). */
export function changeMenu(menu, day, x) {
  const out = Object.fromEntries(Object.entries(menu || {}).filter(([d]) => d !== day));
  const e = choice(x);
  if (e) out[day] = e;
  return Object.keys(out).length ? out : undefined;
}

/** O nome da folha: a primeira linha, sem a caixa nem os links. */
export const sheetName = (page) => firstLine(linksToText((page && page.text) || "")).replace(/^(?:[☐☑]|\[[ xX]?\])\s*/, "").trim();

/** O que vai num dia: {nome, page?}; null sem escolha (ou com a folha apagada). */
export function onDay(data, block, day) {
  const x = block && block.menu && block.menu[day];
  if (!x) return null;
  if (x.txt) return { nome: x.txt };
  const page = data.pages.find((p) => p.id === x.page);
  const name = page && sheetName(page);
  return name ? { nome: name, page: page.id } : null;
}

const dateOf = (day) => new Date(+day.slice(0, 4), +day.slice(5, 7) - 1, +day.slice(8), 12);
/** "21/12", ou "27/12/2025" no de outro ano. */
const shortDay = (day, today) => day.split("-").slice(day.startsWith(String(today.getFullYear())) ? 1 : 0).reverse().join("/");

/**
 * As semanas que já foram, da mais nova para a mais antiga, contadas de hoje para trás de 7 em 7 dias, para a terça cair na terça: [{de, ate, rotulo:
 * "21/12 a 27/12" (com o ano, se for outro), nomes}]. Só as que ainda têm o que repetir.
 */
export function pastWeeks(data, block, today) {
  const first = Object.keys((block && block.menu) || {}).sort()[0];
  const out = [];
  for (let start = more(today, -MEAL_PLAN_DAYS); first && toIsoDay(more(start, MEAL_PLAN_DAYS - 1)) >= first; start = more(start, -MEAL_PLAN_DAYS)) {
    const days = week(start).map((d) => d.dia);
    const names = days.map((d) => (onDay(data, block, d) || {}).nome).filter(Boolean);
    if (names.length) out.push({ de: days[0], ate: days[6], rotulo: `${shortDay(days[0], today)} a ${shortDay(days[6], today)}`, nomes: names });
  }
  return out;
}

/** O que a semana que começou em start põe nos dias livres dos próximos 7: [{dia, nome (do dia), escolha: {page} ou {txt}, oque}]. O dia já escolhido fica. */
export function repeatWeek(data, block, start, today) {
  if (!dayOk(start)) return [];
  const from = week(today, dateOf(start));
  return week(today)
    .map((d, i) => ({ ...d, escolha: ((block && block.menu) || {})[from[i].dia], oque: (onDay(data, block, from[i].dia) || {}).nome }))
    .filter((d) => d.oque && !onDay(data, block, d.dia));
}

/** Os blocos com o Cardápio da semana ligado (os arquivados não). */
export const withMealPlan = (data) => data.blocks.filter((b) => b.cardapio === true && !b.archived);

/** O de hoje em cada bloco com cardápio: [{bloco, rotulo ("Hoje" ou, com mais de um bloco, o nome dele), nome, page?}]. */
export function todays(data, blocks, day) {
  const has = blocks.map((block) => ({ bloco: block, ...onDay(data, block, day) })).filter((x) => x.nome);
  return has.map((x) => ({ ...x, rotulo: has.length > 1 ? x.bloco.name : "Hoje" }));
}

/**
 * O que comprar para os dias escolhidos, um de cada nome, somando as receitas: [{linha: "3 ovos (Lasanha) · 2 ovos (Bolo)", nome, on}].
 * A receita que se repete na semana conta uma vez.
 */
export function weekItems(data, block, today) {
  const ids = [...new Set(week(today).map(({ dia: day }) => (onDay(data, block, day) || {}).page).filter(Boolean))];
  const out = new Map();
  for (const page of ids.map((id) => data.pages.find((p) => p.id === id))) {
    const recipe = sheetName(page);
    for (const i of sheetItems(page.text)) {
      const k = fold(i.nome);
      if (k === fold(recipe)) continue;
      const row = ids.length > 1 ? `${i.linha} (${recipe})` : i.linha;
      const has = out.get(k);
      out.set(k, has ? { ...has, linha: `${has.linha} · ${row}`, on: has.on || i.on } : { ...i, linha: row });
    }
  }
  return [...out.values()];
}
