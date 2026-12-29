/* Escrever dinheiro, datas, nomes e plurais. */
import { html } from "../shared/lit.js";

export const SOURCES = { foto: "Catalogado por foto", informado: "Valor informado", ia: "Leitura por IA", voz: "Cadastro por voz", manual: "Cadastro manual", correria: "Pelo CorrerIA", aparelhos: "Do Home Assistant" };
export const ORDERS = [["rel", "Mais relevantes"], ["val", "Maior valor"], ["valasc", "Menor valor"], ["az", "Nome, de A a Z"], ["new", "Mais recentes"], ["code", "Código"]];
export const PREVIEW = !!window.INV_PREVIEW;
export const COARSE = window.matchMedia("(pointer: coarse)").matches;
/* A janela abriu, e o cursor vai para o primeiro campo (marcar: com o que já está escrito selecionado). Numa máquina lenta isso vem
   atrasado: quem já tocou em outro campo dela fica nele */
export const cursorNo = (campo, marcar = false) => setTimeout(() => {
  const a = document.activeElement;
  if (a && a !== campo && a.matches("input, textarea, select") && a.closest("dialog") === campo.closest("dialog")) return;
  campo.focus();
  if (marcar) campo.select();
}, 50);
// Dentro do app do Home Assistant no Android (WebView), o botão de câmera abre a galeria
// e a seleção de vários arquivos pode não voltar para a página: lá usamos um arquivo por vez.
const UA = navigator.userAgent || "";
export const ANDROID_APP = /Android/i.test(UA) && (/Home ?Assistant\//i.test(UA) || /; wv\)/.test(UA));
const CAMERA_DIRECT = COARSE && !ANDROID_APP;
// o app do Home Assistant no Android ignora o "capture" e abre a galeria: lá a câmera é a do próprio app (como no ResolvIA)
export const CAMERA = CAMERA_DIRECT || ANDROID_APP;
export const MULTI_PICK = !ANDROID_APP;
// O ícone do app (o mesmo desenho do ícone do app no Home Assistant: a etiqueta com R$ e o fio), na cor
// escolhida em Mais > Configurações > Aparência. O fio fica na cor do texto, para aparecer no tema escuro.
export const APP_ICON = html`<svg class="app-ic" viewBox="0 0 32 32" aria-hidden="true"><g transform="rotate(-12 17 19)"><path d="M10 10h18a2.5 2.5 0 0 1 2.5 2.5v13a2.5 2.5 0 0 1-2.5 2.5H10l-7-7v-4z" style="fill:var(--tag);stroke:var(--tag-edge)" stroke-width="1"/><path d="M12.6 12.6v12.8" style="stroke:var(--tag-ink)" stroke-opacity=".32" stroke-width="1.1" stroke-dasharray="1.7 1.5"/><circle cx="8" cy="19" r="2.3" style="fill:var(--paper);stroke:var(--tag-ring)" stroke-width="1.3"/><text x="21.8" y="23.3" text-anchor="middle" class="tag-rs" font-size="10.5">R$</text></g><path d="M8.2 20.9C6.6 15 5.7 8.6 7 2.6" fill="none" stroke="currentColor" stroke-width="1.3" stroke-linecap="round"/></svg>`;
export const BRAND = APP_ICON;

// ------------------------------------------------------------------ utilidades
export const $ = (s, el = document) => el.querySelector(s);
export const $$ = (s, el = document) => Array.from(el.querySelectorAll(s));
export const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
export const norm = (s) => String(s ?? "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
const nf0 = new Intl.NumberFormat("pt-BR", { maximumFractionDigits: 0 });
const nf2 = new Intl.NumberFormat("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
export const nf1 = new Intl.NumberFormat("pt-BR", { maximumFractionDigits: 1 });
export const numTxt = (v) => { v = +v || 0; return Number.isInteger(v) ? nf0.format(v) : nf2.format(v); };
export const RS = "R$\u00a0"; // o espaço que não quebra; Também nos eixos, nas frases e no dólar (o «R$» sozinho no fim da linha)
export const money = (v) => RS + numTxt(v);
export const moneyR = (v) => money(Math.round(+v || 0));
export const int = (n) => nf0.format(n || 0);
export const plural = (n, one, many) => `${int(n)} ${n === 1 ? one : many}`;
export const pct = (v, t) => (t > 0 ? (v / t) * 100 : 0);
export const pctFmt = (p) => (p === 0 ? "0%" : p < 1 ? "<1%" : `${Math.round(p)}%`);
export const ic = (n, cls = "") => html`<svg class="ic ${cls}" aria-hidden="true"><use href="#i-${n}"/></svg>`;
// o mesmo ícone em texto, para as partes comuns que ainda são em texto (shared/)
export const iconText = (n, cls = "") => `<svg class="ic ${cls}" aria-hidden="true"><use href="#i-${n}"/></svg>`;
// O ícone pequeno e o nome de uma escolha em botões, como as que já tinham (o Hoje, o Lançar, a Garantia)
export const icTxt = (n, t) => html`${ic(n, "sm")}<span>${t}</span>`;
export const src = (f, kind = "thumbs") => (window.INV_PHOTO_URL && window.INV_PHOTO_URL(f, kind)) || `${kind}/${encodeURIComponent(f)}`;
export const parseDate = (s) => { const t = Date.parse(s || ""); return Number.isNaN(t) ? 0 : t; };
const dfDate = new Intl.DateTimeFormat("pt-BR", { day: "numeric", month: "short", year: "numeric" });
const rtf = new Intl.RelativeTimeFormat("pt-BR", { numeric: "auto" });
// a data e a hora de um backup e de uma versão, curta como no ResolvIA: "09/11/2026 às 21:17"
export const shortDateTime = (s) => {
  const t = parseDate(s), d = new Date(t), p = (n) => String(n).padStart(2, "0");
  return t ? `${p(d.getDate())}/${p(d.getMonth() + 1)}/${d.getFullYear()} às ${p(d.getHours())}:${p(d.getMinutes())}` : "";
};
export function ago(s) {
  const t = parseDate(s);
  if (!t) return "";
  const d = (t - Date.now()) / 1000, a = Math.abs(d);
  if (a < 60) return "agora";
  if (a < 3600) return rtf.format(Math.round(d / 60), "minute");
  if (a < 86400) return rtf.format(Math.round(d / 3600), "hour");
  if (a < 86400 * 7) return rtf.format(Math.round(d / 86400), "day");
  return dfDate.format(t);
}
export const qtyClean = (q) => String(q ?? "1").replace(/^~\s*/, "").trim() || "1";
export const qtyNum = (q) => (/^\d+$/.test(qtyClean(q)) ? parseInt(qtyClean(q), 10) : null);
export const qtyLabel = (q) => { const n = qtyNum(q); return n != null ? `${int(n)} ${n === 1 ? "unidade" : "unidades"}` : qtyClean(q); };
export const qtyShort = (q) => { const n = qtyNum(q); return n != null ? `${int(n)} un.` : qtyClean(q); };
export function parseMoney(s) {
  if (typeof s === "number") return s;
  s = String(s ?? "").trim().replace(/R\$|\s| /g, "");
  if (!s) return 0;
  if (s.includes(",")) s = s.replace(/\./g, "").replace(",", ".");
  else if (/^\d{1,3}(\.\d{3})+$/.test(s)) s = s.replace(/\./g, "");
  const v = Number(s);
  return Number.isFinite(v) && v >= 0 ? Math.round(v * 100) / 100 : NaN;
}
export const moneyInput = (v) => (+v ? numTxt(v) : "");
export const LS = {
  get(k, d) { try { const v = localStorage.getItem("inv:" + k); return v == null ? d : JSON.parse(v); } catch { return d; } },
  set(k, v) { try { localStorage.setItem("inv:" + k, JSON.stringify(v)); } catch { /* sem armazenamento */ } },
};
/* Na primeira vez, o Filtros, o Agrupar por e o Ordenar por do alto de uma lista começam fechados no celular (sem a barra do lado), com o escolhido
   ao lado do nome; no computador, abertos. Depois do primeiro toque, vale o que o aparelho guardou. O Agrupar por do Uso da IA fica dentro do cartão
   dele, sem lista atrás: aberto */
export const altoFechado = (key) => LS.get(`${key}-fechado`, null) ?? !matchMedia("(min-width: 1000px)").matches;
export const dobraAlto = (key) => { const shut = !altoFechado(key); LS.set(`${key}-fechado`, shut); return shut; };
