/* As listas e os valores fixos da tela. */
import { diaMais } from "../components/calendar.js";
import { coresDe } from "../helpers/colors.js";
import { $, LS, altoFechado, ic, icTxt } from "../helpers/format.js";
import { html, live, renderInto } from "../shared/lit.js";
import { renderView } from "./render.js";
import { dataCurta, diaLocal } from "./state.js";

// ------------------------------------------------------------------ constantes
// categorias: a lista padrão até a casa editar (Mais > Categorias); a lista da casa vem com os dados
const DEFAULT_CATS = [
  ["eletronicos", "Eletrônicos"], ["moveis", "Móveis"], ["decoracao", "Decoração e arte"],
  ["colecao", "Colecionáveis"], ["cozinha", "Cozinha e bar"], ["texteis", "Tapetes e têxteis"],
  ["plantas", "Plantas"], ["livros", "Livros e jogos"], ["pets", "Pets"], ["saude", "Saúde"],
  ["vestuario", "Roupas e calçados"], ["utilidades", "Utilidades"], ["imoveis", "Imóveis"], ["veiculos", "Veículos"], ["outros", "Outros"],
];
export let CATS = DEFAULT_CATS, CAT = Object.fromEntries(CATS);
export let CAT_YEARS = {}; // {categoria: quantos anos dura um item dela}, só as que a casa mudou
export const isUsualCat = (id) => DEFAULT_CATS.some(([k]) => k === id);
// Os consumíveis têm as categorias deles (os ids começam por "c-") e a duração estimada, em dias
const DEFAULT_CCATS = [
  ["c-limpeza", "Limpeza"], ["c-higiene", "Higiene e cuidados"], ["c-despensa", "Cozinha e despensa"], ["c-farmacia", "Farmácia"],
  ["c-pets", "Pets"], ["c-papelaria", "Escritório e papelaria"], ["c-manutencao", "Manutenção e reparos"], ["c-eletronicos", "Pilhas e eletrônicos"],
  ["c-carro", "Carro"], ["c-jardim", "Jardim"], ["c-outros", "Outros"],
];
export let CCATS = DEFAULT_CCATS, CCAT = Object.fromEntries(CCATS);
export const DURS = [[7, "1 semana"], [15, "15 dias"], [30, "1 mês"], [90, "3 meses"], [180, "6 meses"], [365, "1 ano"]];
export const durNum = (d) => { const n = Math.trunc(+d); return n > 0 && n <= 3650 ? n : 0; };
// A duração escolhida à mão, numa conta redonda, diz a unidade ("2 anos", "4 meses", "3 semanas"); a regra do dur_text do dates.py
const DUR_UN = [[365, "ano", "anos"], [30, "mês", "meses"], [7, "semana", "semanas"], [1, "dia", "dias"]];
export const durText = (d) => {
  const n = durNum(d);
  if (!n) return "";
  const pronto = DURS.find(([k]) => k === n);
  if (pronto) return pronto[1];
  const [tam, um, varios] = DUR_UN.find(([t]) => n % t === 0);
  return `${n / tam} ${n / tam === 1 ? um : varios}`;
};
// Já passou do Dura até (hora de comprar de novo)
export const durFim = (it) => { const a = durAte(it); if (!a) return false; const h = new Date(); h.setHours(0, 0, 0, 0); return new Date(+a.slice(6), +a.slice(3, 5) - 1, +a.slice(0, 2)) < h; };
// a duração em número e unidade, para o Outra do formulário (730 → [2, 365])
export const durPartes = (d) => { const n = durNum(d); if (!n) return ["", 30]; const [tam] = DUR_UN.find(([t]) => n % t === 0); return [n / tam, tam]; };
// até quando dura: a duração contada do dia em que foi informada (durAt; num de antes, o do cadastro); "21/11/2027"
// o dia em que o consumível acaba (a duração contada de quando foi informada), ou null sem duração
export const durData = (it) => {
  const n = durNum(it && it.dur), m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String((it && (it.durAt || it.createdAt)) || ""));
  return n && m ? new Date(+m[1], +m[2] - 1, +m[3] + n) : null;
};
// a validade (a data da embalagem). O dia em que um consumível pede outro é o Dura até ou a validade, o que vem antes (o fim_de do
// dates.py): a data da linha, do Agora, do Vencimento e do gráfico O que acaba e quando
export const valData = (it) => diaLocal((it && it.validade) || "");
export const fimData = (it) => { const d = durData(it), v = valData(it); return v && (!d || v < d) ? v : d; };
export const pelaValidade = (it) => { const d = durData(it), v = valData(it); return !!v && (!d || v < d); };
// Quantos dias faltam para uma data (0 hoje; negativo, já passou); null sem data
export const faltam = (d, hoje = new Date()) => (d ? Math.round((d - new Date(hoje.getFullYear(), hoje.getMonth(), hoje.getDate())) / 864e5) : null);
export const durAte = (it) => {
  const d = durData(it), p = (x) => String(x).padStart(2, "0");
  return d ? `${p(d.getDate())}/${p(d.getMonth() + 1)}/${d.getFullYear()}` : "";
};
// O grupo do Dura até, pelo dia de hoje (a semana vai até o domingo). A Semana que vem (de segunda a domingo) antes do Este mês, que fica com o
// resto do mês; o vence_grupo do ferramentas.py faz a mesma conta
export const VENCE = [["acabou", "Já acabou"], ["semana", "Esta semana"], ["semana-vem", "Semana que vem"], ["mes", "Este mês"], ["proximo", "Mês que vem"], ["depois", "Depois"], ["sem", "Sem duração"]];
export const venceGrupo = (it, hoje = new Date()) => grupoDaData(fimData(it), hoje);
export function grupoDaData(d, hoje) {
  if (!d) return "sem";
  const h = new Date(hoje.getFullYear(), hoje.getMonth(), hoje.getDate());
  if (d < h) return "acabou";
  const domingo = new Date(h.getFullYear(), h.getMonth(), h.getDate() + ((7 - h.getDay()) % 7));
  if (d <= domingo) return "semana";
  if (d <= new Date(domingo.getFullYear(), domingo.getMonth(), domingo.getDate() + 7)) return "semana-vem";
  if (d.getFullYear() === h.getFullYear() && d.getMonth() === h.getMonth()) return "mes";
  const prox = new Date(h.getFullYear(), h.getMonth() + 1, 1);
  if (d.getFullYear() === prox.getFullYear() && d.getMonth() === prox.getMonth()) return "proximo";
  return "depois";
}
// De hoje até o domingo, de hoje até o fim do mês (com esta semana) e o mês que vem inteiro; o que já acabou fica fora dos três. E os
// Amados e os Odiados (o coração da linha e o Vocês gostaram? da ficha)
const VENCE_FILTRO = [["", "Todos", "drop"], ["semana", "Vence esta semana", "clock"], ["mes", "Vence este mês", "calendar"], ["proximo", "Vence mês que vem", "calendar"],
  ["amei", "Amados", "heart"], ["odiei", "Odiados", "thumbs-down"], ["periodo", "Outro período", "edit"]];
// O Outro período, com o De e o Até (o aparelho lembra); de início, de hoje a 30 dias
export function consPeriodo() {
  const p = LS.get("cons-periodo", null) || {}, dia = (s, n) => (diaLocal(s) ? String(s) : diaMais(n));
  return { de: dia(p.de, 0), ate: dia(p.ate, 30) };
}
// «01/12 a 15/12», «28/12 a 05/01/2027»: o ano só quando não é o de hoje (uma vez, se é o mesmo dos dois); de um dia só, o dia
function periodoTxt(de, ate) {
  const ano = (s) => s.slice(0, 4), hoje = ano(diaMais(0)), dia = (s, comAno) => dataCurta(s).slice(0, comAno ? 10 : 5);
  return de === ate ? dia(de, ano(de) !== hoje) : `${dia(de, ano(de) !== ano(ate) && ano(de) !== hoje)} a ${dia(ate, ano(ate) !== hoje)}`;
}
// O gosto de um consumível, {v: "amei" ou "odiei", por, at, by}
export const GOSTO_NOME = { amei: "Amei", odiei: "Odiei" };
export const amadosVer = () => (LS.get("amados-ver", "amei") === "odiei" ? "odiei" : "amei"); // o que a tela Amados e odiados mostra
export const AMADOS_ABAS = [["amei", "Amados", "heart"], ["odiei", "Odiados", "thumbs-down"]];
// Trocar de aba mantém as abas no alto e o foco na aba (como o setMoreTab das Configurações)
export function setAmadosVer(k) {
  k = k === "odiei" ? "odiei" : "amei";
  if (amadosVer() === k) return;
  const y = window.scrollY, anchor = $("#view .more-anchor"), tabs = $("#view .more-tabs");
  const natural = anchor && tabs ? anchor.getBoundingClientRect().top + window.scrollY + (parseFloat(getComputedStyle(tabs).marginTop) || 0) : 0;
  LS.set("amados-ver", k);
  renderView(false);
  window.scrollTo(0, Math.min(y, natural));
  $(`#am-${k}`)?.focus({ preventScroll: true });
}
export const gostoDe = (it) => (it && it.gosto && GOSTO_NOME[it.gosto.v] ? it.gosto : null);
export function venceNo(it, f, hoje = new Date()) {
  if (!f) return true;
  if (GOSTO_NOME[f]) return (gostoDe(it) || {}).v === f;
  const d = fimData(it);
  if (!d) return false;
  if (f === "periodo") { const p = consPeriodo(); return d >= diaLocal(p.de) && d <= diaLocal(p.ate); } // também os que já acabaram
  const h = new Date(hoje.getFullYear(), hoje.getMonth(), hoje.getDate());
  if (d < h) return false;
  if (f === "semana") return d <= new Date(h.getFullYear(), h.getMonth(), h.getDate() + ((7 - h.getDay()) % 7));
  if (f === "mes") return d.getFullYear() === h.getFullYear() && d.getMonth() === h.getMonth();
  const prox = new Date(h.getFullYear(), h.getMonth() + 1, 1);
  return f === "proximo" && d.getFullYear() === prox.getFullYear() && d.getMonth() === prox.getMonth();
}
export const consFiltro = () => { const f = LS.get("cons-filtro", ""); return VENCE_FILTRO.some(([k]) => k === f) ? f : ""; };
// o mês que o De e o Até abrem é à mão (o cons-per dos cliques): a tela desenhada de novo o fecha
export function consFiltrosHtml(f) {
  const shut = altoFechado("cons-filtros");
  const p = consPeriodo();
  const nome = f === "periodo" ? periodoTxt(p.de, p.ate) : VENCE_FILTRO.find(([k]) => k === f)[1];
  const lado = (k, t) => html`<button type="button" class="chip" id="cons-per-${k}" data-act="cons-per" data-v="${k}" aria-expanded=${live("false")}>${icTxt("calendar", `${t} ${dataCurta(p[k])}`)}</button>`;
  return html`<button type="button" class="filtros-h" id="cons-filtros-h" tabindex="-1" data-act="cons-filtros" aria-expanded="${!shut}">${ic("sliders", "sm")}<span>Filtros${shut ? html`<span class="filtros-val"> · ${nome}</span>` : ""}</span>${ic("chev", "sm seta")}</button>
      <div class="seg agrupar-seg cons-vence" role="group" aria-labelledby="cons-filtros-h" style="--n:2" ?hidden=${shut}>${VENCE_FILTRO.map(([k, v, i]) => html`<button type="button" data-act="cons-filtro" data-v="${k}" aria-pressed="${f === k}">${ic(i, "sm")}<span>${v}</span></button>`)}</div>
      ${f === "periodo" ? html`<div class="sub-box cons-periodo" ?hidden=${shut}><div class="chips colunas" role="group" aria-label="Período">${lado("de", "De")}${lado("ate", "Até")}</div><div data-slot="cons-cal" ${renderInto("")}></div></div>` : ""}`;
}
export function applyCats(list, clist) {
  CATS = Array.isArray(list) && list.length ? list.map((c) => [c.id, c.name]) : DEFAULT_CATS;
  CAT = Object.fromEntries(CATS);
  CAT_YEARS = Object.fromEntries((Array.isArray(list) ? list : []).filter((c) => c.anos).map((c) => [c.id, c.anos]));
  CORES_CAT.casa = coresDe(CATS, Array.isArray(list) ? list : []);
  if (clist !== undefined) {
    CCATS = Array.isArray(clist) && clist.length ? clist.map((c) => [c.id, c.name]) : DEFAULT_CCATS; CCAT = Object.fromEntries(CCATS);
    CORES_CAT.cons = coresDe(CCATS, Array.isArray(clist) ? clist : []);
  }
}
// Cada categoria tem uma cor da paleta (a de Outros, Grafite). A que veio sem (a lista padrão) ganha a primeira que nenhuma outra usa, na ordem: a
// mesma conta do com_cores do clean.py
export const CORES_CAT = { casa: {}, cons: {} };
