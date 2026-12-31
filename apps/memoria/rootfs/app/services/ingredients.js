// Os ingredientes de uma folha, para a lista de compras do EconomIA. Sem IA: as linhas com caixa de marcar; sem nenhuma, as que vêm embaixo de
// «Ingredientes», as com um traço ou uma bolinha na frente ou as que começam pela quantidade. Usado no servidor (a ferramenta) e na tela (a janela).
import { linksToText, noPhotos } from "../helpers/links.js";
import { stripFormat } from "../helpers/format.js";
import { checkOf } from "../helpers/writing.js";
import { fold } from "../shared/text.js";
import { toIsoDay } from "../shared/dates.js";
import { NAME } from "../shared/text-sizes.js";

/** Comprado há até tantos dias, o item vem desmarcado. */
export const BOUGHT_DAYS = 7;

const clean = (s) => linksToText(stripFormat(String(s || ""))).replace(/\s+/g, " ").trim();

const FRACTION = "½¼¾⅓⅔⅛⅜⅝⅞";
const NUM = `(?:\\d+\\s+\\d+/\\d+|\\d+(?:[.,/]\\d+)?(?:\\s*[${FRACTION}])?|[${FRACTION}]|uma?s?|dois|duas|tr[eê]s|quatro|cinco|seis|meia|meio|alguns|algumas)`;
const HOW_MUCH = `(?:(?:cerca de|aproximadamente|mais ou menos)\\s+)?${NUM}(?:\\s*(?:e|a|ou|-|–|\\+)\\s*(?:${NUM}))?(?:\\s*x(?=\\s)(?:\\s*${NUM})?)?`;
// colher (de sopa), xícara (chá)…: a medida, com o que vem nos parênteses
const MEASUREMENT =
  "(?:(?:colher(?:es|inhas?)?|colheradas?|x[íi]caras?|copos?)(?:\\s+(?:de\\s+)?(?:sopa|ch[áa]|caf[ée]|sobremesa|americanos?|requeij[ãa]o))?|pitadas?|punhados?|fios?|dentes?|ramos?|raminhos?|galhos?|folhas?|fatias?|peda[çc]os?|cubos?|" +
  "tabletes?|barras?|latas?|caixas?|caixinhas?|pacotes?|pacotinhos?|sach[êe]s?|envelopes?|potes?|vidros?|garrafas?|ma[çc]os?|cabe[çc]as?|bandejas?|sacos?|saquinhos?|unidades?|und?|" +
  "d[úu]zias?|quilos?|kg|kgs|gramas?|grs?|g|mg|ml|litros?|lts?|l)";
// o resto da quantidade, depois da medida: «1 kg e 200 g», «1 litro e meio»
const AND_MORE = `(?:e\\s+${NUM}(?:\\s*${MEASUREMENT})?(?![\\p{L}\\d])\\.?\\s*)?`;
const BEGINNING = new RegExp(`^(?:${HOW_MUCH}(?:\\s*${MEASUREMENT}(?![\\p{L}\\d])\\.?\\s*${AND_MORE}|(?![\\p{L}\\d])\\s*)|${MEASUREMENT}\\s+(?=d[eoa]s?\\s))(?:\\(([^)]*)\\)\\s*)?(?:(?:bem\\s+)?(?:cheias?|rasas?|grandes?|m[ée]di[ao]s?|pequen[ao]s?)\\s+)?(?:d[eoa]s?\\s+)?`, "iu");
const WITH_QUANTITY = new RegExp(`^(?:\\d|[${FRACTION}]|${HOW_MUCH}\\s+${MEASUREMENT}(?![\\p{L}\\d]))`, "iu");
const WITH_MEASURE = new RegExp(`^${HOW_MUCH}\\s*${MEASUREMENT}(?![\\p{L}\\d])`, "iu");
const STEP = /^\d+\s*[.)ºª°-]\s*\p{L}/u; // «1. Misture», «2) Leve ao forno»
// o jeito de usar, no fim: não é o que se compra
const MANNER =
  /(?:^|[\s,;(–-]+)(?:a gosto|[àa] vontade|q\.?\s?b\.?|opcional|(?:bem |rec[ée]m[- ]?|finamente )?(?:picad|cortad|fatiad|descascad|derretid|peneirad|batid|cozid|espremid|amassad|lavad|escorrid|higienizad|triturad|gelad|morn|fervent|quente|cru[as]?\b)[\p{L}]*|em (?:cubos|cubinhos|rodelas|tiras|peda[çc]os|fatias|temperatura ambiente|ponto de).*|para (?:untar|fritar|polvilhar|decorar|servir|pincelar|enfeitar|refogar|temperar|finalizar|a |o |as |os ).*)(?=$|[\s,;.)])[\s\S]*$/iu;
const WATER = /^agua(?:$| )/;

/** O nome do que se compra: «2 xícaras (chá) de leite morno» → «Leite». Sem sobrar nada, a linha como está. */
export function purchaseName(row) {
  const whole = clean(row).replace(/^[-–—•*·▪◦]\s+/, "").replace(/[.;:,]+$/, "");
  let s = whole.replace(BEGINNING, "");
  s = s.replace(/\s*\([^)]*\)/g, " ").replace(MANNER, "");
  s = s.split(/\s*[,;]\s+/)[0].replace(/\s+(?:de|do|da|e|com|para)$/i, "").replace(/\s+/g, " ").replace(/^[\s,;.:–-]+|[\s,;.:–-]+$/g, "");
  if (fold(s).length < 2) s = whole;
  s = s.slice(0, NAME).trim();
  return s && s[0].toUpperCase() + s.slice(1);
}

const IS_TOPIC = /^[-–—•*·▪◦]\s+\S/;
const PREPARATION = /^(?:(?:modo|preparo|como (?:fazer|preparar)|passos?|montagem|rendimento|rende|tempo)\b|instruc|finalizac)/;
const NOTES = /^(?:dicas?|obs|observac|informac|valor)/;
const NOT_AMOUNT = /^\d+(?:\s*(?:a|-|–)\s*\d+)?\s*(?:°|º|graus|min|h\b|hora|porc|pessoa|kcal)/; // «40 minutos», «8 porções»
const hasAmount = (l) => IS_TOPIC.test(l) || (WITH_QUANTITY.test(l) && !STEP.test(l) && !NOT_AMOUNT.test(fold(l)));

/**
 * O que vem embaixo de Ingredientes, até o preparo. Depois de uma linha em branco, a lista só continua com outro grupo («Cobertura:») que tenha uma
 * quantidade, ou com uma linha que é mesmo um ingrediente.
 */
function ingredientsUnder(rows) {
  const out = [];
  let gap = false;
  const groupHasAmount = (i) => {
    const end = rows.indexOf("", i);
    return rows.slice(i, end < 0 ? undefined : end).some(hasAmount);
  };
  for (const [i, l] of rows.entries()) {
    if (!l) {
      gap = out.length > 0;
      continue;
    }
    if (PREPARATION.test(fold(l)) || STEP.test(l)) break;
    const title = (/:$/.test(l) && (!gap || groupHasAmount(i + 1))) || (gap && !hasAmount(l) && l.length <= 40 && hasAmount(rows[i + 1] || ""));
    if (title ? NOTES.test(fold(l)) : gap && !hasAmount(l)) break;
    if (!title) out.push(l);
    gap = false;
  }
  return out;
}

/** As linhas da folha que são os itens: [{linha, feita}]. */
function rowsOf(text) {
  const rows = noPhotos(text).split("\n");
  const speakers = rows.map((l) => [l, checkOf(l)]).filter(([, c]) => c).map(([l, c]) => ({ linha: clean(l.slice(c.len)), feita: c.done }));
  if (speakers.length) return speakers;
  const cleanList = rows.map(clean);
  const src = cleanList.findIndex((l) => /^ingredientes\b/.test(fold(l)) && l.length < 60);
  if (src >= 0) return ingredientsUnder(cleanList.slice(src + 1)).map((row) => ({ linha: row, feita: false }));
  const dashes = cleanList.filter((l) => IS_TOPIC.test(l));
  if (dashes.length) return dashes.map((row) => ({ linha: row, feita: false }));
  const counted = cleanList.filter((l) => l.length <= 80 && WITH_QUANTITY.test(l) && !STEP.test(l));
  return counted.length > 1 && counted.some((l) => WITH_MEASURE.test(l)) ? counted.map((row) => ({ linha: row, feita: false })) : [];
}

/**
 * Os itens da folha, um de cada nome: [{linha (como está na folha), nome (o que se compra), on}]. A linha já marcada e a água vêm
 * desmarcadas.
 */
export function sheetItems(text) {
  const seenItems = new Set();
  const out = [];
  for (const { linha: row, feita: done } of rowsOf(text)) {
    const name = purchaseName(row);
    const k = fold(name);
    if (k.length < 2 || seenItems.has(k)) continue;
    seenItems.add(k);
    out.push({ linha: row.replace(/^[-–—•*·▪◦]\s+/, ""), nome: name, on: !done && !WATER.test(k) });
  }
  return out;
}

/** Há quantos dias foi o dia `ymd` (0: hoje); null sem um dia, ou num dia que não chegou. */
export function daysAgo(ymd, today = new Date()) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(String(ymd || ""))) return null;
  const n = Math.round((Date.parse(`${toIsoDay(today)}T12:00:00Z`) - Date.parse(`${ymd}T12:00:00Z`)) / 86400000);
  return n >= 0 ? n : null;
}

/**
 * Os itens com o que o EconomIA sabe de cada um ([{nome, item, na_lista, ultima}]): `diz` é o que a tela escreve embaixo do nome, e o
 * que já está na lista ou foi comprado há poucos dias vem desmarcado.
 */
export function withWhatHas(items, knows, today = new Date()) {
  const src = new Map((Array.isArray(knows) ? knows : []).filter((x) => x && typeof x.nome === "string").map((x) => [fold(x.nome), x]));
  return items.map((i) => {
    const x = src.get(fold(i.nome));
    if (!x) return i;
    const other = x.item && fold(x.item) !== fold(i.nome) ? `: ${x.item}` : "";
    if (x.na_lista === true) return { ...i, on: false, diz: `já está na lista${other}` };
    const n = daysAgo(x.ultima, today);
    if (n === null || n > BOUGHT_DAYS) return i;
    return { ...i, on: false, diz: `comprado ${n === 0 ? "hoje" : n === 1 ? "ontem" : `há ${n} dias`}${other}` };
  });
}
