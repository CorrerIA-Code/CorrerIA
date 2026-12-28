// Pure helpers shared by the MemorIA screens.

import { PALETTE, hexToRgba, emColunas, hm } from "../shared/basics.js";
export { PALETTE, hexToRgba, emColunas, foldKeepLength, marcas, tempoDoAviso, daquiA, clip, ymd, hm, fromYmd, greeting, prepareImage } from "../shared/basics.js";

export { SEM_CONEXAO } from "../shared/phrases.js";
export const colorById = (id) => PALETTE.find((c) => c.id === id);

export function colorVars(color, dark, prefix = "c") {
  return `--${prefix}:${color.fill};--${prefix}i:${dark ? color.claro || color.fill : color.ink};--${prefix}s:${hexToRgba(color.fill, dark ? 0.17 : 0.15)};`;
}
/** A partir de que largura do campo (em px) cabe cada número de colunas: [largura, colunas]. */
const faixas = (sel, de) =>
  de.map(([px, n], i) => `@container escolhas (min-width: ${px}px)${de[i + 1] ? ` and (max-width: ${de[i + 1][0] - 0.02}px)` : ""} { ${emColunas(sel, n)} }`).join("\n");
/**
 * Nas janelas, 136 px por escolha (128 com duas), com 8 px entre elas; as pessoas, duas por linha; o Fica no Agora, que tem
 * sempre oito, em duas colunas ou em quatro. Nos Filtros, duas por linha no celular, três num cartão maior e daí 170 px por
 * escolha.
 */
export const ESCOLHAS_CSS = [
  faixas(".chip-row.grid:not(.periods-pick, .owner-pick, .dur-pick, .two)", [[0, 1], [264, 2], [424, 3], [568, 4], [712, 5], [856, 6]]),
  faixas(".chip-row.grid.owner-pick", [[0, 2]]),
  faixas(".chip-row.grid.dur-pick", [[0, 2], [568, 4]]),
  faixas(".chip-track", [[0, 2], [381, 3], [704, 4], [882, 5], [1060, 6]]),
].join("\n");

// ---------- text ----------

// fold (accents and case ignored), firstLine (the title of a sheet) and achou (the search by words) are shared with the server
export { fold, firstLine, achou, ondeAchou } from "../../../rootfs/app/helpers/writing.js";

/** Alguma folha escrita na casa: sem nenhuma, os Gráficos e o Relatório não têm o que mostrar. */
export const temFolha = (data) => ((data && data.pages) || []).some((p) => String(p.text || "").trim());

/** O aviso do que não deu certo: o que era e o porquê. O limite da casa já vem do servidor numa frase inteira. */
export const naoDeu = (oQue, err) => (err.code === "limite" ? err.message : `${oQue}: ${err.message}`);

/** «1 folha», «3 folhas», «1.234 folhas». */
export const plural = (n, one, many) => `${String(n).replace(/\B(?=(\d{3})+$)/g, ".")} ${n === 1 ? one : many}`;

/** As escolhas guardadas neste aparelho. */
export const local = {
  get(key, fallback) {
    try {
      const v = localStorage.getItem(key);
      return v == null ? fallback : JSON.parse(v);
    } catch {
      return fallback;
    }
  },
  set(key, value) {
    try {
      localStorage.setItem(key, JSON.stringify(value));
    } catch {
      /* private mode etc. */
    }
  },
};

/** O Enter de verdade, e não o que fecha a composição do teclado (acentos, japonês, o teclado do celular): o PADROES.md. */
export const enterKey = (e) => e.key === "Enter" && !e.isComposing && e.keyCode !== 229;

// ---------- dates ----------

const WEEKDAYS = ["Domingo", "Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado"];
const MONTHS = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"];

export function addDays(date, n) {
  const d = new Date(date.getFullYear(), date.getMonth(), date.getDate());
  d.setDate(d.getDate() + n);
  return d;
}

/** "hoje, 14:32" / "ontem" / "sex, 17 out" — how a page shows when it was written. */
export function writtenAt(ms, now = new Date()) {
  const d = new Date(ms);
  const days = Math.round((new Date(now.getFullYear(), now.getMonth(), now.getDate()) - new Date(d.getFullYear(), d.getMonth(), d.getDate())) / 86400000);
  if (days === 0) return `hoje, ${hm(d)}`;
  if (days === 1) return `ontem, ${hm(d)}`;
  const wd = WEEKDAYS[d.getDay()].slice(0, 3).toLowerCase();
  const base = `${wd}, ${d.getDate()} ${MONTHS[d.getMonth()]}`;
  return d.getFullYear() === now.getFullYear() ? base : `${base} ${d.getFullYear()}`;
}

/** As folhas de um bloco em ordem: a de antes primeiro (duas do mesmo instante, pelo id: a mesma ordem em toda tela). */
export const byCreated = (a, b) => a.created - b.created || (a.id < b.id ? -1 : 1);

export const newId = () =>
  Array.from(crypto.getRandomValues(new Uint8Array(6)), (b) => b.toString(16).padStart(2, "0")).join("");

