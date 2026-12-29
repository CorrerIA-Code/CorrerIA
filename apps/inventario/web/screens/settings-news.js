/* Configurações › Opções: as Novidades e o Avisar no celular. */
import { API } from "../api/server.js";
import { oti, secIc } from "../components/item-row.js";
import { fail, toast } from "../components/toast.js";
import { renderView } from "../core/render.js";
import { base } from "../core/router.js";
import { S, aiOn, algumApp, appsOn, newsOn, pcOn } from "../core/state.js";
import { checkRev } from "../core/sync.js";
import { $, LS, ic, icTxt, money, parseMoney, plural } from "../helpers/format.js";
import { daCasa } from "../shared/house.js";
import { html, juntar, live, nothing, renderInto, valorVivo } from "../shared/lit.js";
import { CORES_ID } from "../shared/palette.js";
import { recusar } from "../shared/refuse-field.js";
import { appsDetHtml, pcDetHtml } from "./phone-apps.js";
import { SEG_MAX, segEspera, segMin, setSegEspera } from "./report.js";
import { paintBusca, saveBusca, switchHtml } from "./settings-integrations.js";

// Opções: o que muda o jeito de cadastrar e de ver o inventário, para a casa toda Novidades › o aviso no celular, o mesmo componente dos apps da
// família (o modelo é o do GerencIA): Conferir sozinho, o Horário (uma caixa do app, de meia em meia hora, sem o AM/PM do celular) e A cada, lado a
// lado; Avisar no celular; Quem recebe (um botão por pessoa da casa, do mesmo tamanho, lado a lado; nunca um aparelho: os celulares de cada pessoa
// são os ligados a ela no Home Assistant) e Testar no meu celular, na largura toda, embaixo. Um número com as opções prontas em botões (eram caixas
// de seleção) e o Outro, com o lápis, no fim: marcado, o número fica logo abaixo, no mesmo campo. O guardado que não é um dos prontos abre com o
// Outro marcado; fora da faixa, a frase embaixo diz qual é, e nada é gravado
export const CADA = {
  "news-every": { nome: "A cada", ic: "refresh", prontos: [7, 15, 30], botao: (n) => `${n} dias`, antes: "A cada", un: ["dia", "dias"], max: 365, faixa: "De 1 a 365 dias.",
    agora: () => +S.settings.news_every || 0, pinta: () => renderView(false),
    salvar: (n) => saveNews({ news_every: n }, n === 1 ? "Conferir todo dia" : `Conferir a cada ${n} dias`) },
  "recall-every": { nome: "A cada", ic: "refresh", prontos: [7, 15, 30], botao: (n) => `${n} dias`, antes: "A cada", un: ["dia", "dias"], max: 365, faixa: "De 1 a 365 dias.",
    agora: () => +(S.busca || {}).recall_every || 0, pinta: () => paintBusca(),
    salvar: (n) => saveBusca(() => API.put("api/settings", { recall_every: n }), (x) => (x.recall_every === 1 ? "Conferir recalls todo dia" : `Conferir recalls a cada ${x.recall_every} dias`)) },
  "recall-max": { nome: "Itens por mês", ic: "calendar", prontos: [5, 10, 20, 50], botao: (n) => `Até ${n}`, antes: "Até", un: ["item", "itens"], max: 100, faixa: "De 1 a 100 itens por mês.",
    agora: () => +(S.busca || {}).recall_max || 0, pinta: () => paintBusca(),
    salvar: (n) => saveBusca(() => API.put("api/settings", { recall_max: n }), (x) => `Até ${plural(x.recall_max, "item", "itens")} por mês`) },
  // O Relatório para o seguro (fica no aparelho, como as outras escolhas do Relatório). Digitado, a tela só muda depois do toque que tirou o foco do
  // campo: senão, o Baixar PDF tocado sumia antes do clique
  "rep-min": { nome: "A partir de", ic: "wallet", prontos: [500, 1000, 5000], botao: (n) => money(n), antes: "R$", digitos: 13, get max() { return SEG_MAX; }, faixa: "De R$ 1 a R$ 10.000.000.", linha: true,
    agora: () => segMin(), pinta: () => renderView(false),
    salvar: (n, digitado) => {
      LS.set("reportMin", n); clearTimeout(segEspera);
      if (digitado) setSegEspera(setTimeout(() => {
        const foco = base.name === "report" && [".rep-pdf", ".rsg-falta"].find((s) => document.activeElement.matches(s));
        if (base.name === "report") renderView(false);
        if (foco) $(`#view ${foco}`)?.focus({ preventScroll: true });
      }, 300));
      else { renderView(false); $(`#rep-min-${n}`)?.focus({ preventScroll: true }); }
    } },
};
export let cadaOutro = "";
export function setCadaOutro(v) { return (cadaOutro = v); } // o campo com o Outro aberto e ainda com um dos números prontos
export function cadaHtml(k, depois = "") {
  const c = CADA[k], n = c.agora(), outro = cadaOutro === k || !c.prontos.includes(n);
  const bt = (v, i, t, on) => html`<button type="button" class="chip" id="${k}-${v}" data-act="cada" data-k="${k}" data-v="${v}" aria-pressed="${on}">${icTxt(i, t)}</button>`;
  return html`<div class="field"><span class="lbl" id="${k}-l">${oti(c.ic)}${c.nome}</span>
      <div class="chips colunas" ?data-sc-grade=${!c.linha} role="group" aria-labelledby="${k}-l">${c.prontos.map((v) => bt(v, c.ic, c.botao(v), !outro && v === n))}${bt("outro", "edit", "Outro", outro)}</div>
      ${outro ? html`<div class="vp-outro"><span aria-hidden="true">${c.antes}</span><input id="${k}" class="input" type="text" inputmode="${c.un ? "numeric" : "decimal"}" maxlength="${c.digitos || 3}" autocomplete="off" enterkeyhint="done" data-input="${k}" .value=${valorVivo(n)} aria-label="${c.un ? `${c.antes} quantos ${c.un[1]}` : `${c.nome} quantos reais`}" aria-describedby="${k}-err">${c.un ? html`<span aria-hidden="true" data-cada-un .textContent=${live(n === 1 ? c.un[0] : c.un[1])}></span>` : ""}</div>
      <p class="err" id="${k}-err" role="alert" ?hidden=${live(true)}>${c.faixa}</p>` : ""}${depois}</div>`;
}
// o Outro: só os números entram (nos reais, também a vírgula e o ponto); ao sair do campo (ou no Enter), grava
export function cadaMudou(t) {
  const c = CADA[t.dataset.input], n = c.un ? +t.value : Math.floor(parseMoney(t.value)); // 1500,50 vale R$ 1.500: para cima, o item desse valor ficava fora
  if (!(n >= 1 && n <= c.max)) { $(`#${t.id}-err`).hidden = false; recusar(t); return; }
  cadaOutro = "";
  if (n === c.agora()) c.pinta(); else c.salvar(n, true);
}
const NEWS_HORAS = Array.from({ length: 48 }, (_, k) => `${String(k >> 1).padStart(2, "0")}:${k % 2 ? "30" : "00"}`);
// o Horário dos avisos: de meia em meia hora; o guardado que não é um deles entra na lista
export const horaHtml = (id, hora) => html`<div class="field"><label for="${id}">${oti("clock")}Horário</label><select id="${id}" class="select" data-input="${id}">${(NEWS_HORAS.includes(hora) ? NEWS_HORAS : [...NEWS_HORAS, hora].sort())
  .map((x) => html`<option value="${x}" .selected=${live(x === hora)}>${x}</option>`)}</select></div>`;
export let newsPeople = null;
export function setNewsPeople(v) { return (newsPeople = v); }
export const joinE = (l) => (l.length > 1 ? `${l.slice(0, -1).join(", ")} e ${l[l.length - 1]}` : l[0] || "");
// quem recebe; do jeito antigo (até a 1.42), "todos" marca todas as pessoas com celular
export function newsPara() {
  const p = S.settings.news_para || [];
  return p.includes("todos") ? (newsPeople || []).filter((x) => x.phone).map((x) => x.id) : p;
}
export function moreNewsOptions() {
  if (!aiOn()) return "";
  const on = newsOn(), every = +S.settings.news_every || 0, aviso = !!S.settings.news_aviso;
  return html`
    <section class="panel" id="p-news-opts">
      <h2>${secIc("spark")}Novidades</h2>
      <ul class="opts"><li><div class="ot"><b id="news-h">${oti("spark")}Usar novidades</b><span>A IA procura atualizações e recalls dos eletrônicos.</span></div>
        <div class="oa">${switchHtml("news-on", on, "news-h")}</div></li>
      ${on ? html`<li class=${every ? 'tem-sub' : nothing}><div class="ot"><b id="news-auto-h">${oti("clock")}Conferir sozinho</b><span>A IA confere os eletrônicos${algumApp() ? " e os apps" : ""} de tempos em tempos.</span></div>
        <div class="oa">${switchHtml("news-auto", !!every, "news-auto-h")}</div></li>` : ""}
      ${on && every ? html`<li class="sub"><div class="sub-box aviso-quando">
          ${horaHtml("news-hora", S.settings.news_hora || "10:00")}
          ${cadaHtml("news-every")}</div></li>
        <li class=${aviso ? 'tem-sub' : nothing}><div class="ot"><b id="news-aviso-h">${oti("send")}Avisar no celular</b><span>Quando a IA acha uma novidade.</span></div>
          <div class="oa">${switchHtml("news-aviso", aviso, "news-aviso-h")}</div></li>
        ${aviso ? html`<li class="sub"><div class="sub-box aviso-quem" data-slot="news-quem" ${renderInto(quemRecebe())}></div></li>` : ""}` : ""}
      </ul>
    </section>
    ${on ? html`<section class="panel" id="p-apps">
      <h2>${secIc("phone")}Apps do celular</h2>
      <ul class="opts"><li class=${appsOn() ? 'tem-sub' : nothing}><div class="ot"><b id="news-apps-h">${oti("phone")}Usar os apps do celular</b><span>A IA também confere as novidades dos apps que vocês usam no celular.</span></div>
        <div class="oa">${switchHtml("news-apps", appsOn(), "news-apps-h")}</div></li>
      ${appsOn() ? html`<li class="apps-det-li" data-slot="apps-det" ${renderInto(appsDetHtml())}></li>` : ""}</ul>
    </section>
    <section class="panel" id="p-pc">
      <h2>${secIc("monitor")}Apps do computador</h2>
      <ul class="opts"><li class=${pcOn() ? 'tem-sub' : nothing}><div class="ot"><b id="news-pc-h">${oti("monitor")}Usar os apps do computador</b><span>A IA também confere versões novas, mudanças de plano e fim de suporte dos apps da sua lista.</span></div>
        <div class="oa">${switchHtml("news-pc", pcOn(), "news-pc-h")}</div></li>
      ${pcOn() ? html`<li class="apps-det-li" data-slot="pc-det" ${renderInto(pcDetHtml())}></li>` : ""}</ul>
    </section>` : ""}`;
}
// Testar no meu celular: o aviso vai para o celular de quem está na tela (como nos outros apps); sem celular, fica inativo
export function newsTestWhy() {
  if (!newsPeople) return "";
  const me = newsPeople.find((x) => x.eu);
  // Os textos do CorrerIA e do OdisseIA (o Testar no meu celular é igual nos 8 apps) no site, o login já é a pessoa: falta só ligar os avisos em A
  // sua conta
  return !me && daCasa().ha ? "Sua conta não está ligada a uma pessoa no Home Assistant (Configurações › Pessoas)." : me && me.phone ? "" : daCasa().semCelular;
}
// Também o da conferência de recall (tipo "recall": os ajustes dela, recall_para, e o Testar dela); E o da garantia que vence (garantia_para)
export const avisoPara = (tipo) => (tipo === "recall" ? (S.busca && S.busca.recall_para) || [] : tipo === "garantia" ? S.settings.garantia_para || [] : newsPara());
export function quemRecebe(tipo = "news") {
  const P = newsPeople, para = new Set(avisoPara(tipo)), lid = tipo === "news" ? "quem-l" : `quem-l-${tipo}`;
  let h = "";
  if (!P) h = juntar(h, html`<p class="help">Procurando as pessoas da casa…</p>`);
  else if (!P.length) h = juntar(h, html`<p class="help">${daCasa().ha ? "Nenhuma pessoa da casa no Home Assistant." : "Nenhuma pessoa cadastrada no site."}</p>`);
  else {
    // A pessoa com a cor do CronologIA (p.cor, achada pelo nome no servidor): o pontinho no lugar do ícone e, marcada, o fundo clarinho na cor dela,
    // como a categoria; sem cor, o ícone e a cor do app
    const corP = (p) => (CORES_ID.includes(p.cor) ? p.cor : "");
    h = juntar(h, html`<div class="quem" role="group" aria-labelledby="${lid}">${P.map((p) => html`<button type="button" class="quem-p${para.has(p.id) ? " on" : ""}${p.phone ? "" : " sem"}${corP(p) ? " pk-acc" : ""}" data-act="${tipo}-pessoa" data-id="${p.id}" aria-pressed="${para.has(p.id)}" data-accent=${corP(p) || nothing}>${corP(p) ? html`<span class="cat-dot" data-accent="${corP(p)}" aria-hidden="true"></span>` : ic("user", "sm")}<b>${p.name}</b>${p.phone ? "" : html`<span>sem celular</span>`}</button>`)}</div>`);
    const sem = P.filter((p) => para.has(p.id) && !p.phone).map((p) => p.name);
    h = juntar(h, sem.length ? html`<p class="help">Sem celular para ${joinE(sem)}: ${daCasa().comoLigar}</p>` : '');
  }
  const why = newsTestWhy();
  return html`<div class="field"><span class="lbl" id="${lid}">${oti("user")}Quem recebe</span>${h}</div><button type="button" class="btn block aviso-testar" data-act="${tipo}-notify-test" ?disabled=${why}>${ic("send")}Testar no meu celular</button>${why ? html`<p class="help">${why}</p>` : ""}`;
}
export async function saveNews(patch, msg) {
  try {
    const out = await API.put("api/settings", patch);
    Object.assign(S.settings, patch);
    if (out && Array.isArray(out.news_para)) S.settings.news_para = out.news_para;
    renderView(false);
    if (patch.news_apps || patch.news_pc) checkRev(); // As por ler dos apps que voltaram
    if (msg) toast(msg);
    return true;
  } catch (er) { fail(er); renderView(false); return false; }
}
export function toggleNewsPessoa(id, tipo = "news") {
  const para = new Set(avisoPara(tipo));
  if (para.has(id)) para.delete(id); else para.add(id);
  const p = (newsPeople || []).find((x) => x.id === id);
  saveNews({ [`${tipo}_para`]: [...para] }, `${p ? p.name : "A pessoa"} ${para.has(id) ? "recebe" : "não recebe"} o aviso`);
}
