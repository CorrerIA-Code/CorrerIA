/* Configurações › Integrações. */
import { API, didNotLoad } from "../api/server.js";
import { correriaUsageTxt } from "../components/ai-usage.js";
import { oti, sectionIcon } from "../components/item-row.js";
import { fail, toast } from "../components/toast.js";
import { S, aiOn, attOn, apOn, consOn, correriaOn, deprecOn, warOn, itemsOn, electricityOn, memoriaOn, newsOn, sensorsOn } from "../core/state.js";
import { $, ic, plural } from "../helpers/format.js";
import { ofHome } from "../shared/house.js";
import { draw, html, doMerge, live, nothing, renderInto, excerpts } from "../shared/lit.js";
import { lightState } from "./home.js";
import { eachHtml, more, timeHtml, newsPeople, whoGets, setNewsPeople } from "./settings-news.js";

// chave liga/desliga (um checkbox com papel de switch), rotulada pelo título da linha
export const switchHtml = (key, on, labelledby, stuck = false) => html`<label class="switch"><input ?disabled=${stuck} type="checkbox" role="switch" switch data-input="${key}" aria-labelledby="${labelledby}" .checked=${live(!!on)}><span class="track" aria-hidden="true"></span></label>`;
export function moreIntegrations() {
  const on = aiOn();
  // na ordem da família: os outros apps (o GerencIA) › CorrerIA › IA › Falar › Uso da IA › Sensores. Sem o GerencIA compartilhar a
  // depreciação, o cartão fica, com o porquê no lugar da chave
  const rates = !!(S.gerencia && S.gerencia.taxas), noGer = (S.motivos || {}).valor_hoje;
  // sem um cartão com garantia estendida lá, o que falta; um GerencIA de antes não diz nada
  const carOn = S.settings.garantia_cartao === true;
  const noNote = !attOn() ? "Ligue antes Anexos, em Configurações › Opções." : (S.nota || {}).tem ? "" : "Atualize o CorrerIA e ligue nele o Gmail, em Integrações › Conta do Google.";
  const noCar = !warOn() ? "Ligue antes Controlar garantia, em Configurações › Opções." : carOn || (S.cartoes || []).length ? "" : "Cadastre no GerencIA o benefício Garantia estendida do cartão, em Mais › Benefícios.";
  // o GerencIA de antes não recebe a compra dividida; as contas e as categorias vêm pelo CorrerIA
  const sepOn = S.settings.nota_separada === true;
  const noSep = sepOn ? "" : S.separa === false ? "Atualize o GerencIA." : !correriaOn() ? "Ligue antes Usar com o CorrerIA." : "";
  const sensorList = [
    // O sensor de IA só com o Usar IA ligado
    ...(on ? [["sensor.inventaria_ia_hoje", "pedidos à IA hoje, com erros, limite e tokens estimados"]] : []),
    ...(newsOn() ? [["binary_sensor.inventaria_recall", "ligado com um recall nas Novidades"]] : []),
    // sem depender da IA, cada um com a chave do seu recurso; com algum sensor, o cartão aparece também com a IA desligada
    ...(consOn() ? [["sensor.inventaria_consumiveis_acabaram", "consumíveis que já acabaram ou venceram e os desta semana"]] : []),
    ...(warOn() ? [["sensor.inventaria_garantias_30_dias", "garantias que acabam nos próximos 30 dias"]] : []),
  ];
  return html`
    ${rates || noGer || S.cartoes || carOn || S.separa !== null || sepOn ? html`<section class="panel" id="p-gerencia">
      <h2>${sectionIcon("wallet")}GerencIA</h2>
      <ul class="opts">${rates || noGer ? html`<li><div class="ot"><b id="deprec-h">${oti("wallet")}Valor de hoje</b><span class=${rates ? nothing : 'reason'}>${rates ? "Os valores perdem, por ano, a taxa de cada categoria do GerencIA." : noGer}</span></div>
        ${rates ? html`<div class="oa">${switchHtml("deprec-on", deprecOn(), "deprec-h")}</div>` : ""}</li>` : ""}
      ${S.cartoes || carOn ? html`<li><div class="ot"><b id="card-h">${oti("seguro")}Garantia do cartão</b><span class=${noCar ? 'reason' : nothing}>${noCar || "A ficha soma a garantia que o cartão da compra dá a mais e lembra de emitir o bilhete."}</span></div>
        ${noCar ? "" : html`<div class="oa">${switchHtml("cartao-on", carOn, "card-h")}</div>`}</li>` : ""}
      ${S.separa !== null || sepOn ? html`<li><div class="ot"><b id="sep-h">${oti("receipt")}Separar por categoria</b><span class=${noSep ? 'reason' : nothing}>${noSep || "Ao lançar o gasto de uma nota fiscal, cada categoria vira um lançamento: Mercado, Pets, Casa."}</span></div>
        ${noSep ? "" : html`<div class="oa">${switchHtml("sep-on", sepOn, "sep-h")}</div>`}</li>` : ""}</ul>
    </section>` : ""}
    ${S.memoria || (S.motivos || {}).memoria ? html`<section class="panel" id="p-memoria-app">
      <h2>${sectionIcon("book")}MemorIA</h2>
      <ul class="opts"><li><div class="ot"><b id="memoria-h">${oti("book")}Anotações na ficha</b><span class=${S.memoria ? nothing : 'reason'}>${S.memoria ? "A ficha de um item mostra os blocos do MemorIA ligados a ele." : S.motivos.memoria}</span></div>
        ${S.memoria ? html`<div class="oa">${switchHtml("memoria-on", memoriaOn(), "memoria-h")}</div>` : ""}</li></ul>
    </section>` : ""}
    <section class="panel" id="p-correria">
      <h2>${sectionIcon("flash")}CorrerIA</h2>
      <ul class="opts"><li><div class="ot"><b id="correria-h">${oti("flash")}Usar com o CorrerIA</b><span>Veja e mude o inventário pela Conversa do CorrerIA, pelo WhatsApp ou por outra IA.</span></div>
        <div class="oa">${switchHtml("correria-on", correriaOn(), "correria-h")}</div></li>
        ${correriaOn() ? html`<li><div class="ot"><b id="sale-h">${oti("tag")}Vendeu? O resto vai junto</b><span class=${S.venda ? nothing : 'reason'}>${S.venda ? "Ao marcar um item como vendido, escolha o que parar nos outros módulos: a manutenção, o seguro, as tarefas." : "Atualize o CorrerIA."}</span></div>
        ${S.venda ? html`<div class="oa">${switchHtml("venda-on", S.settings.venda_apps === true, "sale-h")}</div>` : ""}</li>
        <li><div class="ot"><b id="note-h">${oti("mail")}A nota no e-mail</b><span class=${noNote ? 'reason' : nothing}>${noNote || `Num item sem nota, o botão Procurar no e-mail acha a da loja no seu Gmail.${S.nota.meu ? "" : " Ele aparece para quem está em Quem recebe, no CorrerIA."}`}</span></div>
        ${noNote ? "" : html`<div class="oa">${switchHtml("nota-on", S.settings.nota_email === true, "note-h")}</div>`}</li>` : ""}</ul>
      ${correriaOn() ? html`<p class="help" data-slot="correria-uso" .textContent=${live(correriaUsageTxt())}></p>` : ""}
    </section>
    ${itemsOn() && ofHome().aparelhos ? html`<section class="panel" id="p-aparelhos">
      <h2>${sectionIcon("plug")}Aparelhos do Home Assistant</h2>
      <ul class="opts"><li><div class="ot"><b id="device-h">${oti("plug")}Usar aparelhos do Home Assistant</b><span>Traga para o inventário os aparelhos que quiser, associe outros a um item e veja qual pilha comprar.</span></div>
        <div class="oa">${switchHtml("ap-on", apOn(), "device-h")}</div></li>
        ${apOn() ? (([t, reason]) => html`<li><div class="ot"><b id="power-h">${oti("bulb")}Gasto de luz</b><span id="power-st" class=${reason ? 'reason' : nothing}>${t}</span></div>
        <div class="oa">${switchHtml("luz-on", electricityOn(), "power-h")}</div></li>`)(lightState()) : ""}</ul>
      ${apOn() ? html`<button type="button" class="btn block" data-act="aparelhos">${ic("list")}Escolher aparelhos</button>` : ""}
    </section>` : ""}
    <section class="panel" id="p-ai">
      <h2>${sectionIcon("spark")}IA</h2>
      <p class="lead">${ofHome().aiSource(correriaOn())}</p>
      <ul class="opts"><li class=${on ? 'has-sub' : nothing}><div class="ot"><b id="ai-on-h">${oti("spark")}Usar IA</b><span>A IA lê fotos, cataloga os itens, pesquisa na internet e conversa com você.</span></div>
        <div class="oa">${switchHtml("ai-on", on, "ai-on-h")}</div></li></ul>
      ${on ? html`<div class="sub-op"><div class="sub-box" data-slot="ai-panel"><p class="muted">Verificando…</p></div></div>` : ""}
    </section>
    ${on ? html`<section class="panel" id="p-memoria">
      <h2>${sectionIcon("spark")}Memória da IA</h2>
      <p class="lead">O que você escreve aqui a IA lembra em toda conversa, em todos os módulos.</p>
      <div data-slot="memoria-ia"><p class="muted">Carregando…</p></div>
    </section>` : ""}
    ${on ? html`<section class="panel" id="p-voice">
      <h2>${sectionIcon("mic")}Falar</h2>
      <p class="lead">Quem transforma a sua fala em texto, na Conversa.</p>
      <div data-slot="voice-panel"><p class="muted">Verificando…</p></div>
      ${more("speak", () => eachHtml("talk-minutes"))}
    </section>
    <section class="panel" id="p-usage">
      <h2>${sectionIcon("bars")}Uso da IA</h2>
      <p class="lead">Quantas vezes o InventarIA usou a IA, dia a dia.</p>
      <div data-slot="usage"><p class="muted">Carregando…</p></div>
    </section>
    ${correriaOn() ? html`<section class="panel" id="p-busca">
      <h2>${sectionIcon("search")}Manual e recall</h2>
      <p class="lead">A IA do CorrerIA procura na internet e mostra as fontes.</p>
      <div data-slot="busca-panel" ${renderInto(searchPanel())}></div>
    </section>` : ""}` : ""}
    <section class="panel" id="p-vision">
      <h2>${sectionIcon("scan")}Google Cloud Vision</h2>
      <p class="lead">Ajuda a reconhecer marca e modelo nas fotos. A chave fica em <a class="site" href="https://console.cloud.google.com/apis/library/vision.googleapis.com" target="_blank" rel="noopener noreferrer">console.cloud.google.com</a>.</p>
      <div data-slot="vision-panel"><p class="muted">Carregando…</p></div>
    </section>
    <section class="panel" id="p-serpapi">
      <h2>${sectionIcon("search")}SerpApi (Google Shopping e Imagens)</h2>
      <p class="lead">Busca preços no Google Shopping, no Mercado Livre e na Amazon, e fotos no Google Imagens. A chave é grátis em <a class="site" href="https://serpapi.com/users/sign_up?plan=free" target="_blank" rel="noopener noreferrer">serpapi.com</a>.</p>
      <div data-slot="serpapi-panel"><p class="muted">Carregando…</p></div>
    </section>
    <section class="panel" id="p-si5">
      <h2>${sectionIcon("scan")}SI5 Global (códigos de barras)</h2>
      <p class="lead">Identifica produtos brasileiros pelo código de barras nas notas fiscais. A chave é grátis em <a class="site" href="https://global.si5.com.br/" target="_blank" rel="noopener noreferrer">global.si5.com.br</a>.</p>
      <div data-slot="si5-panel"><p class="muted">Carregando…</p></div>
    </section>
    ${sensorList.length && ofHome().ha ? html`<section class="panel" id="p-sensors">
      <h2>${sectionIcon("activity")}Sensores no Home Assistant</h2>
      <ul class="opts"><li class=${sensorsOn() ? 'has-sub' : nothing}><div class="ot"><b id="sensors-h">${oti("activity")}Criar sensores</b><span>O que o InventarIA acompanha aparece no Home Assistant, para usar em painéis e automações.</span></div>
        <div class="oa">${switchHtml("sensors-on", sensorsOn(), "sensors-h")}</div></li>
        ${sensorsOn() ? html`<li class="sub"><div class="sub-box sensor-list">${sensorList.map(([e, o]) => html`<div class="sensor-row"><code>${excerpts(e, /_/g, () => html`_<wbr>`)}</code><span>${o}</span></div>`)}</div></li>` : ""}</ul>
    </section>` : ""}
`;
}
/* A busca com fonte. A chave da família no lugar das três escolhas (saiu a chave do Gemini colada aqui); sem a central do CorrerIA, ela fica
   desligada e a frase diz o que fazer. Com a busca valendo, a conferência de recall no componente das Novidades: Conferir recalls sozinho, o Horário
   e o A cada lado a lado e o limite do mês; Avisar no celular, Quem recebe e Testar no meu celular. */
function searchPanel() {
  const b = S.busca || {}, on = b.modo === "correria", every = on ? +b.recall_every || 0 : 0, notice = !!b.recall_aviso;
  // O Claude ou o Gemini pelo CorrerIA (buscar.ia). A caixa embaixo da chave saiu; a busca usa a IA Para pesquisar na internet (Configurações › IA),
  // e a escolhida que saiu diz por quê embaixo da chave
  let h = doMerge(html`<li><div class="ot"><b id="search-h">${oti("search")}Usar a busca com fonte</b><span class=${b.central && !(on && b.ia_saiu) ? nothing : 'reason'}>${!b.central ? b.motivo || "" : on && b.ia_saiu ? b.ia_saiu : "A ficha de um item com marca e modelo mostra o manual e os recalls."}</span></div>
      <div class="oa">${switchHtml("busca-on", on, "search-h", !b.central)}</div></li>`);
  if (on) {
    h = doMerge(h, html`<li class=${every ? 'has-sub' : nothing}><div class="ot"><b id="recall-h">${oti("alert")}Conferir recalls sozinho</b><span>A busca confere os itens com marca e modelo de tempos em tempos.</span></div>
        <div class="oa">${switchHtml("recall-on", !!every, "recall-h")}</div></li>
      ${every ? html`<li class="sub"><div class="sub-box notice-when">
          ${timeHtml("recall-hora", b.recall_hora || "10:00")}
          ${eachHtml("recall-every")}
          ${eachHtml("recall-max", html`<p class="help" data-slot="recall-mes">${b.recall_mes ? `${plural(b.recall_mes, "busca", "buscas")} este mês.` : "Nenhuma busca este mês."}</p>`)}</div></li>
        <li class=${notice ? 'has-sub' : nothing}><div class="ot"><b id="recall-notice-h">${oti("bell")}Avisar no celular</b><span>Quando a busca acha um recall.</span></div>
          <div class="oa">${switchHtml("recall-aviso", notice, "recall-notice-h")}</div></li>
        ${notice ? html`<li class="sub"><div class="sub-box notice-who" data-slot="recall-quem" ${renderInto(whoGets("recall"))}></div></li>` : ""}` : ""}`);
  }
  return html`<ul class="opts">${h}</ul>`;
}
export function paintSearch() {
  const slot = $('#view [data-slot="busca-panel"]');
  if (slot) draw(searchPanel(), slot);
}
export async function saveSearchQuery(make, msg) {
  try {
    await make();
    S.busca = await API.get("api/busca");
    paintSearch(); // só o cartão: a tela fica onde estava
    if (msg) toast(msg(S.busca));
    return true;
  } catch (e) { fail(e); paintSearch(); return false; }
}
// O Quem recebe da conferência de recall (as pessoas são as mesmas das Novidades: api/news/people)
export async function loadPeople() {
  if (newsPeople) return;
  try { setNewsPeople((await API.get("api/news/people")).people || []); }
  catch (e) { didNotLoad(e, "news-quem", "recall-quem", "gar-quem"); return; } // Sem resposta não é «Nenhuma pessoa da casa»
  for (const [slot, kind] of [["news-quem", "news"], ["recall-quem", "recall"], ["gar-quem", "garantia"]]) {
    const el = $(`#view [data-slot="${slot}"]`);
    if (el) draw(whoGets(kind), el);
  }
}
export async function toggleRecallPerson(id) {
  const before = (S.busca && S.busca.recall_para) || [], to = new Set(before);
  if (to.has(id)) to.delete(id); else to.add(id);
  const p = (newsPeople || []).find((x) => x.id === id);
  if (S.busca) S.busca.recall_para = [...to]; // já vale para o toque seguinte, como no saveNews
  const ok = await saveSearchQuery(() => API.put("api/settings", { recall_para: [...to] }), () => `${p ? p.name : "A pessoa"} ${to.has(id) ? "recebe" : "não recebe"} o aviso`);
  if (!ok && S.busca) { S.busca.recall_para = before; paintSearch(); }
}
