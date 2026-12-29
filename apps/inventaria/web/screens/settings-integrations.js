/* Configurações › Integrações. */
import { API, naoCarregou } from "../api/server.js";
import { correriaUsoTxt } from "../components/ai-usage.js";
import { oti, secIc } from "../components/item-row.js";
import { fail, toast } from "../components/toast.js";
import { S, aiOn, anxOn, apOn, consOn, correriaOn, deprecOn, garOn, itensOn, luzOn, memoriaOn, newsOn, sensorsOn } from "../core/state.js";
import { $, ic, plural } from "../helpers/format.js";
import { daCasa } from "../shared/house.js";
import { desenhar, html, juntar, live, nothing, renderInto, trechos } from "../shared/lit.js";
import { luzEstado } from "./home.js";
import { cadaHtml, horaHtml, newsPeople, quemRecebe, setNewsPeople } from "./settings-news.js";

// chave liga/desliga (um checkbox com papel de switch), rotulada pelo título da linha
export const switchHtml = (key, on, labelledby, presa = false) => html`<label class="switch"><input ?disabled=${presa} type="checkbox" role="switch" switch data-input="${key}" aria-labelledby="${labelledby}" .checked=${live(!!on)}><span class="track" aria-hidden="true"></span></label>`;
export function moreIntegrations() {
  const on = aiOn();
  // na ordem da família: os outros apps (o GerencIA) › CorrerIA › IA › Falar › Uso da IA › Sensores. Sem o GerencIA compartilhar a
  // depreciação, o cartão fica, com o porquê no lugar da chave
  const taxas = !!(S.gerencia && S.gerencia.taxas), semGer = (S.motivos || {}).valor_hoje;
  // sem um cartão com garantia estendida lá, o que falta; um GerencIA de antes não diz nada
  const carOn = S.settings.garantia_cartao === true;
  const semNota = !anxOn() ? "Ligue antes Anexos, em Configurações › Opções." : (S.nota || {}).tem ? "" : "Ligue o Gmail no CorrerIA 1.186.0, em Integrações › Conta do Google.";
  const semCar = !garOn() ? "Ligue antes Controlar garantia, em Configurações › Opções." : carOn || (S.cartoes || []).length ? "" : "Cadastre no GerencIA o benefício Garantia estendida do cartão, em Mais › Benefícios.";
  // o GerencIA de antes não recebe a compra dividida; as contas e as categorias vêm pelo CorrerIA
  const sepOn = S.settings.nota_separada === true;
  const semSep = sepOn ? "" : S.separa === false ? "Atualize o GerencIA para a versão 1.223.0." : !correriaOn() ? "Ligue antes Usar com o CorrerIA." : "";
  const sensores = [
    // O sensor de IA só com o Usar IA ligado
    ...(on ? [["sensor.inventaria_ia_hoje", "pedidos à IA hoje, com erros, limite e tokens estimados"]] : []),
    ...(newsOn() ? [["binary_sensor.inventaria_recall", "ligado com um recall nas Novidades"]] : []),
    // sem depender da IA, cada um com a chave do seu recurso; com algum sensor, o cartão aparece também com a IA desligada
    ...(consOn() ? [["sensor.inventaria_consumiveis_acabaram", "consumíveis que já acabaram ou venceram e os desta semana"]] : []),
    ...(garOn() ? [["sensor.inventaria_garantias_30_dias", "garantias que acabam nos próximos 30 dias"]] : []),
  ];
  return html`
    ${taxas || semGer || S.cartoes || carOn || S.separa !== null || sepOn ? html`<section class="panel" id="p-gerencia">
      <h2>${secIc("wallet")}GerencIA</h2>
      <ul class="opts">${taxas || semGer ? html`<li><div class="ot"><b id="deprec-h">${oti("wallet")}Valor de hoje</b><span class=${taxas ? nothing : 'motivo'}>${taxas ? "Os valores perdem, por ano, a taxa de cada categoria do GerencIA." : semGer}</span></div>
        ${taxas ? html`<div class="oa">${switchHtml("deprec-on", deprecOn(), "deprec-h")}</div>` : ""}</li>` : ""}
      ${S.cartoes || carOn ? html`<li><div class="ot"><b id="cartao-h">${oti("seguro")}Garantia do cartão</b><span class=${semCar ? 'motivo' : nothing}>${semCar || "A ficha soma a garantia que o cartão da compra dá a mais e lembra de emitir o bilhete."}</span></div>
        ${semCar ? "" : html`<div class="oa">${switchHtml("cartao-on", carOn, "cartao-h")}</div>`}</li>` : ""}
      ${S.separa !== null || sepOn ? html`<li><div class="ot"><b id="sep-h">${oti("receipt")}Separar por categoria</b><span class=${semSep ? 'motivo' : nothing}>${semSep || "Ao lançar o gasto de uma nota fiscal, cada categoria vira um lançamento: Mercado, Pets, Casa."}</span></div>
        ${semSep ? "" : html`<div class="oa">${switchHtml("sep-on", sepOn, "sep-h")}</div>`}</li>` : ""}</ul>
    </section>` : ""}
    ${S.memoria || (S.motivos || {}).memoria ? html`<section class="panel" id="p-memoria-app">
      <h2>${secIc("book")}MemorIA</h2>
      <ul class="opts"><li><div class="ot"><b id="memoria-h">${oti("book")}Anotações na ficha</b><span class=${S.memoria ? nothing : 'motivo'}>${S.memoria ? "A ficha de um item mostra os blocos do MemorIA ligados a ele." : S.motivos.memoria}</span></div>
        ${S.memoria ? html`<div class="oa">${switchHtml("memoria-on", memoriaOn(), "memoria-h")}</div>` : ""}</li></ul>
    </section>` : ""}
    <section class="panel" id="p-correria">
      <h2>${secIc("flash")}CorrerIA</h2>
      <ul class="opts"><li><div class="ot"><b id="correria-h">${oti("chat")}Usar com o CorrerIA</b><span>Veja e mude o inventário pela Conversa do CorrerIA, pelo WhatsApp ou por outra IA.</span></div>
        <div class="oa">${switchHtml("correria-on", correriaOn(), "correria-h")}</div></li>
        ${correriaOn() ? html`<li><div class="ot"><b id="venda-h">${oti("tag")}Vendeu? O resto vai junto</b><span class=${S.venda ? nothing : 'motivo'}>${S.venda ? "Ao marcar um item como vendido, escolha o que parar nos outros módulos: a manutenção, o seguro, as tarefas." : "Atualize o CorrerIA para a versão 1.185.0."}</span></div>
        ${S.venda ? html`<div class="oa">${switchHtml("venda-on", S.settings.venda_apps === true, "venda-h")}</div>` : ""}</li>
        <li><div class="ot"><b id="nota-h">${oti("mail")}A nota no e-mail</b><span class=${semNota ? 'motivo' : nothing}>${semNota || `Num item sem nota, o botão Procurar no e-mail acha a da loja no seu Gmail.${S.nota.meu ? "" : " Ele aparece para quem está em Quem recebe, no CorrerIA."}`}</span></div>
        ${semNota ? "" : html`<div class="oa">${switchHtml("nota-on", S.settings.nota_email === true, "nota-h")}</div>`}</li>` : ""}</ul>
      ${correriaOn() ? html`<p class="help" data-slot="correria-uso" .textContent=${live(correriaUsoTxt())}></p>` : ""}
    </section>
    ${itensOn() && daCasa().aparelhos ? html`<section class="panel" id="p-aparelhos">
      <h2>${secIc("plug")}Aparelhos do Home Assistant</h2>
      <ul class="opts"><li><div class="ot"><b id="ap-h">${oti("plug")}Usar aparelhos do Home Assistant</b><span>Traga para o inventário os aparelhos que quiser, associe outros a um item e veja qual pilha comprar.</span></div>
        <div class="oa">${switchHtml("ap-on", apOn(), "ap-h")}</div></li>
        ${apOn() ? (([t, motivo]) => html`<li><div class="ot"><b id="luz-h">${oti("bulb")}Gasto de luz</b><span id="luz-st" class=${motivo ? 'motivo' : nothing}>${t}</span></div>
        <div class="oa">${switchHtml("luz-on", luzOn(), "luz-h")}</div></li>`)(luzEstado()) : ""}</ul>
      ${apOn() ? html`<button type="button" class="btn block" data-act="aparelhos">${ic("list")}Escolher aparelhos</button>` : ""}
    </section>` : ""}
    <section class="panel" id="p-ai">
      <h2>${secIc("spark")}IA</h2>
      <p class="lead">${daCasa().ha ? "Usa a IA do Home Assistant ou o Claude, o Gemini e o ChatGPT pelo CorrerIA." : daCasa().ia}</p>
      <ul class="opts"><li class=${on ? 'tem-sub' : nothing}><div class="ot"><b id="ai-on-h">${oti("spark")}Usar IA</b><span>A IA lê fotos, cataloga os itens, pesquisa na internet e conversa com você.</span></div>
        <div class="oa">${switchHtml("ai-on", on, "ai-on-h")}</div></li></ul>
      ${on ? html`<div class="sub-op"><div class="sub-box" data-slot="ai-panel"><p class="muted">Verificando…</p></div></div>` : ""}
    </section>
    ${on ? html`<section class="panel" id="p-memoria">
      <h2>${secIc("spark")}Memória da IA</h2>
      <p class="lead">O que você escreve aqui a IA lembra em toda conversa, em todos os módulos.</p>
      <div data-slot="memoria-ia"><p class="muted">Carregando…</p></div>
    </section>` : ""}
    ${on ? html`<section class="panel" id="p-voice">
      <h2>${secIc("mic")}Falar</h2>
      <p class="lead">Quem transforma a sua fala em texto, na Conversa.</p>
      <div data-slot="voice-panel"><p class="muted">Verificando…</p></div>
    </section>
    <section class="panel" id="p-usage">
      <h2>${secIc("bars")}Uso da IA</h2>
      <p class="lead">Quantas vezes o InventarIA usou a IA, dia a dia.</p>
      <div data-slot="usage"><p class="muted">Carregando…</p></div>
    </section>
    <section class="panel" id="p-busca">
      <h2>${secIc("search")}Manual e recall</h2>
      <p class="lead">A IA do CorrerIA procura na internet e mostra as fontes.</p>
      <div data-slot="busca-panel" ${renderInto(buscaPanel())}></div>
    </section>` : ""}
    <section class="panel" id="p-vision">
      <h2>${secIc("scan")}Google Cloud Vision</h2>
      <p class="lead">Ajuda a reconhecer marca e modelo nas fotos. Até 1.000 fotos grátis por mês em <a class="site" href="https://console.cloud.google.com/apis/library/vision.googleapis.com" target="_blank" rel="noopener noreferrer">console.cloud.google.com</a>.</p>
      <div data-slot="vision-panel"><p class="muted">Carregando…</p></div>
    </section>
    <section class="panel" id="p-serpapi">
      <h2>${secIc("search")}SerpApi (Google Shopping e Imagens)</h2>
      <p class="lead">Busca preços no Google Shopping, no Mercado Livre e na Amazon, e fotos no Google Imagens. Até 250 buscas grátis por mês em <a class="site" href="https://serpapi.com/users/sign_up?plan=free" target="_blank" rel="noopener noreferrer">serpapi.com</a>.</p>
      <div data-slot="serpapi-panel"><p class="muted">Carregando…</p></div>
    </section>
    <section class="panel" id="p-si5">
      <h2>${secIc("scan")}SI5 Global (códigos de barras)</h2>
      <p class="lead">Identifica produtos brasileiros pelo código de barras nas notas fiscais. Até 30 consultas grátis por dia em <a class="site" href="https://global.si5.com.br/" target="_blank" rel="noopener noreferrer">global.si5.com.br</a>.</p>
      <div data-slot="si5-panel"><p class="muted">Carregando…</p></div>
    </section>
    ${sensores.length && daCasa().ha ? html`<section class="panel" id="p-sensors">
      <h2>${secIc("activity")}Sensores no Home Assistant</h2>
      <ul class="opts"><li class=${sensorsOn() ? 'tem-sub' : nothing}><div class="ot"><b id="sensors-h">${oti("activity")}Criar sensores</b><span>O que o InventarIA acompanha aparece no Home Assistant, para usar em painéis e automações.</span></div>
        <div class="oa">${switchHtml("sensors-on", sensorsOn(), "sensors-h")}</div></li>
        ${sensorsOn() ? html`<li class="sub"><div class="sub-box sensor-list">${sensores.map(([e, o]) => html`<div class="sensor-row"><code>${trechos(e, /_/g, () => html`_<wbr>`)}</code><span>${o}</span></div>`)}</div></li>` : ""}</ul>
    </section>` : ""}
`;
}
/* A busca com fonte. A chave da família no lugar das três escolhas (saiu a chave do Gemini colada aqui); sem a central do CorrerIA, ela fica
   desligada e a frase diz o que fazer. Com a busca valendo, a conferência de recall no componente das Novidades: Conferir recalls sozinho, o Horário
   e o A cada lado a lado e o limite do mês; Avisar no celular, Quem recebe e Testar no meu celular. */
function buscaPanel() {
  const b = S.busca || {}, on = b.modo === "correria", every = on ? +b.recall_every || 0 : 0, aviso = !!b.recall_aviso;
  // O Claude ou o Gemini pelo CorrerIA (buscar.ia). A caixa embaixo da chave saiu; a busca usa a IA Para pesquisar na internet (Configurações › IA),
  // e a escolhida que saiu diz por quê embaixo da chave
  let h = juntar(html`<li><div class="ot"><b id="busca-h">${oti("search")}Usar a busca com fonte</b><span class=${b.central && !(on && b.ia_saiu) ? nothing : 'motivo'}>${!b.central ? b.motivo || "" : on && b.ia_saiu ? b.ia_saiu : "A ficha de um item com marca e modelo mostra o manual e os recalls."}</span></div>
      <div class="oa">${switchHtml("busca-on", on, "busca-h", !b.central)}</div></li>`);
  if (on) {
    h = juntar(h, html`<li class=${every ? 'tem-sub' : nothing}><div class="ot"><b id="recall-h">${oti("alert")}Conferir recalls sozinho</b><span>A busca confere os itens com marca e modelo de tempos em tempos.</span></div>
        <div class="oa">${switchHtml("recall-on", !!every, "recall-h")}</div></li>
      ${every ? html`<li class="sub"><div class="sub-box aviso-quando">
          ${horaHtml("recall-hora", b.recall_hora || "10:00")}
          ${cadaHtml("recall-every")}
          ${cadaHtml("recall-max", html`<p class="help" data-slot="recall-mes">${b.recall_mes ? `${plural(b.recall_mes, "busca", "buscas")} este mês.` : "Nenhuma busca este mês."}</p>`)}</div></li>
        <li class=${aviso ? 'tem-sub' : nothing}><div class="ot"><b id="recall-aviso-h">${oti("send")}Avisar no celular</b><span>Quando a busca acha um recall.</span></div>
          <div class="oa">${switchHtml("recall-aviso", aviso, "recall-aviso-h")}</div></li>
        ${aviso ? html`<li class="sub"><div class="sub-box aviso-quem" data-slot="recall-quem" ${renderInto(quemRecebe("recall"))}></div></li>` : ""}` : ""}`);
  }
  return html`<ul class="opts">${h}</ul>`;
}
export function paintBusca() {
  const slot = $('#view [data-slot="busca-panel"]');
  if (slot) desenhar(buscaPanel(), slot);
}
export async function saveBusca(fazer, msg) {
  try {
    await fazer();
    S.busca = await API.get("api/busca");
    paintBusca(); // só o cartão: a tela fica onde estava
    if (msg) toast(msg(S.busca));
    return true;
  } catch (e) { fail(e); paintBusca(); return false; }
}
// O Quem recebe da conferência de recall (as pessoas são as mesmas das Novidades: api/news/people)
export async function loadPeople() {
  if (newsPeople) return;
  try { setNewsPeople((await API.get("api/news/people")).people || []); }
  catch (e) { naoCarregou(e, "news-quem", "recall-quem", "gar-quem"); return; } // Sem resposta não é «Nenhuma pessoa da casa»
  for (const [slot, tipo] of [["news-quem", "news"], ["recall-quem", "recall"], ["gar-quem", "garantia"]]) {
    const el = $(`#view [data-slot="${slot}"]`);
    if (el) desenhar(quemRecebe(tipo), el);
  }
}
export function toggleRecallPessoa(id) {
  const para = new Set((S.busca && S.busca.recall_para) || []);
  if (para.has(id)) para.delete(id); else para.add(id);
  const p = (newsPeople || []).find((x) => x.id === id);
  saveBusca(() => API.put("api/settings", { recall_para: [...para] }), () => `${p ? p.name : "A pessoa"} ${para.has(id) ? "recebe" : "não recebe"} o aviso`);
}
