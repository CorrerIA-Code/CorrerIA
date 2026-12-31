/* Configurações › Opções: as Novidades e o Avisar no celular. */
import { API } from "../api/server.js";
import { oti, sectionIcon } from "../components/item-row.js";
import { fail, toast } from "../components/toast.js";
import { renderView } from "../core/render.js";
import { base } from "../core/router.js";
import { houseNumber, S, aiOn, someApp, appsOn, newsOn, pcOn } from "../core/state.js";
import { checkRev } from "../core/sync.js";
import { $, LS, ic, icTxt, money, parseMoney, plural } from "../helpers/format.js";
import { ofHome } from "../shared/house.js";
import { html, doMerge, live, nothing, renderInto, valorVivo } from "../shared/lit.js";
import { ID_COLORS } from "../shared/palette.js";
import { refuse } from "../shared/refuse-field.js";
import { appsDetHtml, pcDetHtml } from "./phone-apps.js";
import { SEC_MAX, secWait, secMin, setSecWait } from "./report.js";
import { paintSearch, saveSearchQuery, switchHtml } from "./settings-integrations.js";
import { COPY_NUMBERS, DELETED_NUMBERS, FREE_NUMBERS, moreOptions, PHOTO_NUMBERS, VOICE_NUMBERS, numberText, rangeText } from "../shared/number-field.js";

// Opções: o que muda o jeito de cadastrar e de ver o inventário, para a casa toda Novidades › o aviso no celular, o mesmo componente dos apps da
// família (o modelo é o do GerencIA): Conferir sozinho, o Horário (uma caixa do app, de meia em meia hora, sem o AM/PM do celular) e A cada, lado a
// lado; Avisar no celular; Quem recebe (um botão por pessoa da casa, do mesmo tamanho, lado a lado; nunca um aparelho: os celulares de cada pessoa
// são os ligados a ela no Home Assistant) e Testar no meu celular, na largura toda, embaixo. Um número com as opções prontas em botões (eram caixas
// de seleção) e o Outro, com o lápis, no fim: marcado, o número fica logo abaixo, no mesmo campo. O guardado que não é um dos prontos abre com o
// Outro marcado; fora da faixa, a frase embaixo diz qual é, e nada é gravado
// Dados › quantas cópias guardar, de quanto em quanto tempo e quanto deixar livre: o campo é o mesmo nos oito módulos (o shared/browser/number-field.js)
const copies = (key) => {
  const o = { ...COPY_NUMBERS, ...DELETED_NUMBERS, ...FREE_NUMBERS, ...VOICE_NUMBERS, ...PHOTO_NUMBERS }[key], say = (n) => numberText(o, n);
  return { nome: o.title, ic: o.icon, prontos: o.ready, botao: say, antes: "", un: o.unit, digitos: String(o.high).length, min: o.low, max: o.high, faixa: rangeText(o),
    agora: () => houseNumber(key), pinta: () => renderView(false), salvar: (n) => saveNews({ [key]: n }, `${o.title}: ${say(n)}`) };
};
export const EACH = {
  "news-every": { nome: "A cada", ic: "refresh", prontos: [7, 15, 30], botao: (n) => `${n} dias`, antes: "A cada", un: ["dia", "dias"], max: 365, faixa: "De 1 a 365 dias.",
    agora: () => +S.settings.news_every || 0, pinta: () => renderView(false),
    salvar: (n) => saveNews({ news_every: n }, n === 1 ? "Conferir todo dia" : `Conferir a cada ${n} dias`) },
  "recall-every": { nome: "A cada", ic: "refresh", prontos: [7, 15, 30], botao: (n) => `${n} dias`, antes: "A cada", un: ["dia", "dias"], max: 365, faixa: "De 1 a 365 dias.",
    agora: () => +(S.busca || {}).recall_every || 0, pinta: () => paintSearch(),
    salvar: (n) => saveSearchQuery(() => API.put("api/settings", { recall_every: n }), (x) => (x.recall_every === 1 ? "Conferir recalls todo dia" : `Conferir recalls a cada ${x.recall_every} dias`)) },
  "recall-max": { nome: "Itens por mês", ic: "calendar", prontos: [5, 10, 20, 50], botao: (n) => `Até ${n}`, antes: "Até", un: ["item", "itens"], max: 1000, digitos: 4, faixa: "De 1 a 1000 itens por mês.",
    agora: () => +(S.busca || {}).recall_max || 0, pinta: () => paintSearch(),
    salvar: (n) => saveSearchQuery(() => API.put("api/settings", { recall_max: n }), (x) => `Até ${plural(x.recall_max, "item", "itens")} por mês`) },
  "warranty-days": { nome: "Garantia: quantos dias antes", ic: "calendar", prontos: [7, 15, 30, 60], botao: (n) => `${n} dias`, antes: "", un: ["dia", "dias"], max: 365, faixa: "De 1 a 365 dias.",
    agora: () => houseNumber("garantia_dias"), pinta: () => renderView(false), salvar: (n) => saveNews({ garantia_dias: n }, `Aviso da garantia: ${plural(n, "dia", "dias")} antes`) },
  "return-days": { nome: "Devolver: quantos dias antes", ic: "package", prontos: [1, 2, 3, 5], botao: (n) => plural(n, "dia", "dias"), antes: "", un: ["dia", "dias"], max: 30, faixa: "De 1 a 30 dias.",
    agora: () => houseNumber("devolver_dias"), pinta: () => renderView(false), salvar: (n) => saveNews({ devolver_dias: n }, `Aviso de devolver: ${plural(n, "dia", "dias")} antes`) },
  "warranty-window": { nome: "O gráfico mostra as que acabam nos próximos", ic: "bars", prontos: [30, 90, 180, 365], botao: (n) => `${n} dias`, antes: "", un: ["dia", "dias"], min: 30, max: 730, faixa: "De 30 a 730 dias.",
    agora: () => houseNumber("garantia_grafico"), pinta: () => renderView(false), salvar: (n) => saveNews({ garantia_grafico: n }, `Garantias vencendo: os próximos ${n} dias`) },
  "valuable-from": { nome: "Um item é valioso a partir de", ic: "wallet", prontos: [500, 1000, 5000], botao: (n) => money(n), antes: "R$", digitos: 13, max: 1e7, faixa: "De R$ 1 a R$ 10.000.000.",
    agora: () => houseNumber("valioso_reais"), pinta: () => renderView(false), salvar: (n) => saveNews({ valioso_reais: n }, `Item valioso: a partir de ${money(n)}`) },
  "backup-days": copies("backup_dias"), "backup-keep": copies("backup_guardar"), "backup-spare": copies("backup_livre"), "versions-keep": copies("versoes_guardar"), "deleted-days": copies("apagados_dias"), "usage-days": copies("uso_ia_dias"), "vision-free": copies("google_pct"), "talk-minutes": copies("falar_minutos"), "photo-side": copies("foto_lado"),
  // O Relatório para o seguro (fica no aparelho, como as outras escolhas do Relatório). Digitado, a tela só muda depois do toque que tirou o foco do
  // campo: senão, o Baixar PDF tocado sumia antes do clique
  "rep-min": { nome: "A partir de", ic: "wallet", prontos: [500, 1000, 5000], botao: (n) => money(n), antes: "R$", digitos: 13, get max() { return SEC_MAX; }, faixa: "De R$ 1 a R$ 10.000.000.", linha: true,
    agora: () => secMin(), pinta: () => renderView(false),
    salvar: (n, typed) => {
      LS.set("reportMin", n); clearTimeout(secWait);
      if (typed) setSecWait(setTimeout(() => {
        const focus = base.name === "report" && [".rep-pdf", ".rsg-missing"].find((s) => document.activeElement.matches(s));
        if (base.name === "report") renderView(false);
        if (focus) $(`#view ${focus}`)?.focus({ preventScroll: true });
      }, 300));
      else { renderView(false); $(`#rep-min-${n}`)?.focus({ preventScroll: true }); }
    } },
};
/** O Mais opções de um assunto: more(chave, () => os campos). */
export const more = moreOptions({ html, look: { ic: () => ic("sliders", "sm"), arrow: () => ic("chev", "sm arrow"), box: (fields) => html`<div class="sub-box notice-when">${fields}</div>`, redraw: () => renderView(false) } });
export let eachOther = "";
export function setEachOther(v) { return (eachOther = v); } // o campo com o Outro aberto e ainda com um dos números prontos
export function eachHtml(k, after = "") {
  const c = EACH[k], n = c.agora(), other = eachOther === k || !c.prontos.includes(n);
  const bt = (v, i, t, on) => html`<button type="button" class="chip" id="${k}-${v}" data-act="cada" data-k="${k}" data-v="${v}" aria-pressed="${on}">${icTxt(i, t)}</button>`;
  return html`<div class="field"><span class="lbl" id="${k}-l">${oti(c.ic)}${c.nome}</span>
      <div class="chips columns" ?data-choice-grid=${!c.linha} role="group" aria-labelledby="${k}-l">${c.prontos.map((v) => bt(v, c.ic, c.botao(v), !other && v === n))}${bt("outro", "edit", "Outro", other)}</div>
      ${other ? html`<div class="sale-price-other"><span aria-hidden="true">${c.antes}</span><input id="${k}" class="input" type="text" inputmode="${c.un ? "numeric" : "decimal"}" maxlength="${c.digitos || 3}" autocomplete="off" enterkeyhint="done" data-input="${k}" .value=${valorVivo(n)} aria-label="${c.un ? `${c.antes} quantos ${c.un[1]}` : `${c.nome} quantos reais`}" aria-describedby="${k}-err">${c.un ? html`<span aria-hidden="true" data-cada-un .textContent=${live(n === 1 ? c.un[0] : c.un[1])}></span>` : ""}</div>
      <p class="err" id="${k}-err" role="alert" ?hidden=${live(true)}>${c.faixa}</p>` : ""}${after}</div>`;
}
// o Outro: só os números entram (nos reais, também a vírgula e o ponto); ao sair do campo (ou no Enter), grava
export function eachChanged(t) {
  const c = EACH[t.dataset.input], n = c.un ? +t.value : Math.floor(parseMoney(t.value)); // 1500,50 vale R$ 1.500: para cima, o item desse valor ficava fora
  if (!(n >= (c.min || 1) && n <= c.max)) { $(`#${t.id}-err`).hidden = false; refuse(t); return; }
  eachOther = "";
  if (n === c.agora()) c.pinta(); else c.salvar(n, true);
}
const NEWS_HOURS = Array.from({ length: 48 }, (_, k) => `${String(k >> 1).padStart(2, "0")}:${k % 2 ? "30" : "00"}`);
// o Horário dos avisos: de meia em meia hora; o guardado que não é um deles entra na lista
export const timeHtml = (id, time) => html`<div class="field"><label for="${id}">${oti("clock")}Horário</label><select id="${id}" class="select" data-input="${id}">${(NEWS_HOURS.includes(time) ? NEWS_HOURS : [...NEWS_HOURS, time].sort())
  .map((x) => html`<option value="${x}" .selected=${live(x === time)}>${x}</option>`)}</select></div>`;
export let newsPeople = null;
export function setNewsPeople(v) { return (newsPeople = v); }
export const joinE = (l) => (l.length > 1 ? `${l.slice(0, -1).join(", ")} e ${l[l.length - 1]}` : l[0] || "");
// quem recebe; do jeito antigo, "todos" marca todas as pessoas com celular
export function newsFor() {
  const p = S.settings.news_para || [];
  return p.includes("todos") ? (newsPeople || []).filter((x) => x.phone).map((x) => x.id) : p;
}
export function moreNewsOptions() {
  if (!aiOn()) return "";
  const on = newsOn(), every = +S.settings.news_every || 0, notice = !!S.settings.news_aviso;
  return html`
    <section class="panel" id="p-news-opts">
      <h2>${sectionIcon("spark")}Novidades</h2>
      <ul class="opts"><li><div class="ot"><b id="news-h">${oti("spark")}Usar novidades</b><span>A IA procura atualizações e recalls dos eletrônicos.</span></div>
        <div class="oa">${switchHtml("news-on", on, "news-h")}</div></li>
      ${on ? html`<li class=${every ? 'has-sub' : nothing}><div class="ot"><b id="news-auto-h">${oti("clock")}Conferir sozinho</b><span>A IA confere os eletrônicos${someApp() ? " e os apps" : ""} de tempos em tempos.</span></div>
        <div class="oa">${switchHtml("news-auto", !!every, "news-auto-h")}</div></li>` : ""}
      ${on && every ? html`<li class="sub"><div class="sub-box notice-when">
          ${timeHtml("news-hora", S.settings.news_hora || "10:00")}
          ${eachHtml("news-every")}</div></li>
        <li class=${notice ? 'has-sub' : nothing}><div class="ot"><b id="news-notice-h">${oti("bell")}Avisar no celular</b><span>Quando a IA acha uma novidade.</span></div>
          <div class="oa">${switchHtml("news-aviso", notice, "news-notice-h")}</div></li>
        ${notice ? html`<li class="sub"><div class="sub-box notice-who" data-slot="news-quem" ${renderInto(whoGets())}></div></li>` : ""}` : ""}
      </ul>
    </section>
    ${on ? html`<section class="panel" id="p-apps">
      <h2>${sectionIcon("phone")}Apps do celular</h2>
      <ul class="opts"><li class=${appsOn() ? 'has-sub' : nothing}><div class="ot"><b id="news-apps-h">${oti("phone")}Usar os apps do celular</b><span>A IA também confere as novidades dos apps que vocês usam no celular.</span></div>
        <div class="oa">${switchHtml("news-apps", appsOn(), "news-apps-h")}</div></li>
      ${appsOn() ? html`<li class="apps-detail-li" data-slot="apps-det" ${renderInto(appsDetHtml())}></li>` : ""}</ul>
    </section>
    <section class="panel" id="p-pc">
      <h2>${sectionIcon("monitor")}Apps do computador</h2>
      <ul class="opts"><li class=${pcOn() ? 'has-sub' : nothing}><div class="ot"><b id="news-pc-h">${oti("monitor")}Usar os apps do computador</b><span>A IA também confere versões novas, mudanças de plano e fim de suporte dos apps da sua lista.</span></div>
        <div class="oa">${switchHtml("news-pc", pcOn(), "news-pc-h")}</div></li>
      ${pcOn() ? html`<li class="apps-detail-li" data-slot="pc-det" ${renderInto(pcDetHtml())}></li>` : ""}</ul>
    </section>` : ""}`;
}
// Testar no meu celular: o aviso vai para o celular de quem está na tela (como nos outros apps); sem celular, fica inativo
export function newsTestWhy() {
  if (!newsPeople) return "";
  const me = newsPeople.find((x) => x.eu);
  // Os textos do CorrerIA e do OdisseIA (o Testar no meu celular é igual nos 8 apps) no site, o login já é a pessoa: falta só ligar os avisos em A
  // sua conta
  return !me && ofHome().ha ? "Sua conta não está ligada a uma pessoa no Home Assistant (Configurações › Pessoas)." : me && me.phone ? "" : ofHome().semCelular;
}
// Também o da conferência de recall (tipo "recall": os ajustes dela, recall_para, e o Testar dela); E o da garantia que vence (garantia_para)
export const noticeFor = (kind) => (kind === "recall" ? (S.busca && S.busca.recall_para) || [] : kind === "garantia" ? S.settings.garantia_para || [] : newsFor());
export function whoGets(kind = "news") {
  const P = newsPeople, to = new Set(noticeFor(kind)), lid = kind === "news" ? "who-l" : `who-l-${kind}`;
  let h = "";
  if (!P) h = doMerge(h, html`<p class="help">Procurando as pessoas da casa…</p>`);
  else if (!P.length) h = doMerge(h, html`<p class="help">${ofHome().ha ? "Nenhuma pessoa da casa no Home Assistant." : "Nenhuma pessoa cadastrada no site."}</p>`);
  else {
    // A pessoa com a cor do CronologIA (p.cor, achada pelo nome no servidor): o pontinho no lugar do ícone e, marcada, o fundo clarinho na cor dela,
    // como a categoria; sem cor, o ícone e a cor do app
    const personColorOf = (p) => (ID_COLORS.includes(p.cor) ? p.cor : "");
    h = doMerge(h, html`<div class="who" role="group" aria-labelledby="${lid}">${P.map((p) => html`<button type="button" class="who-p${to.has(p.id) ? " on" : ""}${p.phone ? "" : " sem"}${personColorOf(p) ? " pk-acc" : ""}" data-act="${kind}-pessoa" data-id="${p.id}" aria-pressed="${to.has(p.id)}" data-accent=${personColorOf(p) || nothing}>${personColorOf(p) ? html`<span class="cat-dot" data-accent="${personColorOf(p)}" aria-hidden="true"></span>` : ic("user", "sm")}<b>${p.name}</b>${p.phone ? "" : html`<span>sem celular</span>`}</button>`)}</div>`);
    const without = P.filter((p) => to.has(p.id) && !p.phone).map((p) => p.name);
    h = doMerge(h, without.length ? html`<p class="help">Sem celular para ${joinE(without)}: ${ofHome().comoLigar}</p>` : '');
  }
  const why = newsTestWhy();
  return html`<div class="field"><span class="lbl" id="${lid}">${oti("users")}Quem recebe</span>${h}</div><button type="button" class="btn block notice-test" data-act="${kind}-notify-test" ?disabled=${why}>${ic("send")}Testar no meu celular</button>${why ? html`<p class="help">${why}</p>` : ""}`;
}
// Vale já nesta tela, antes da resposta: o toque seguinte (a segunda pessoa do Quem recebe) parte dele, e não apaga o primeiro
export async function saveNews(patch, msg) {
  const before = Object.fromEntries(Object.keys(patch).map((k) => [k, S.settings[k]]));
  Object.assign(S.settings, patch);
  const who = S.settings.news_para;
  try {
    const out = await API.put("api/settings", patch);
    if (out && Array.isArray(out.news_para) && S.settings.news_para === who) S.settings.news_para = out.news_para; // Já tocou em outra: vale a resposta dela
    renderView(false);
    if (patch.news_apps || patch.news_pc) checkRev(); // As por ler dos apps que voltaram
    if (msg) toast(msg);
    return true;
  } catch (er) {
    for (const [k, v] of Object.entries(before)) if (S.settings[k] === patch[k]) S.settings[k] = v;
    fail(er); renderView(false); return false;
  }
}
export function toggleNewsPerson(id, kind = "news") {
  const to = new Set(noticeFor(kind));
  if (to.has(id)) to.delete(id); else to.add(id);
  const p = (newsPeople || []).find((x) => x.id === id);
  saveNews({ [`${kind}_para`]: [...to] }, `${p ? p.name : "A pessoa"} ${to.has(id) ? "recebe" : "não recebe"} o aviso`);
}
