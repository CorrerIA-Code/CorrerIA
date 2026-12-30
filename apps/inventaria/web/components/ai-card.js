/* O cartão da IA, a Memória da IA e o Falar nas Configurações. */
import { ic } from "../helpers/format.js";
import { aiStatus } from "../screens/settings.js";
import { IA_CENTRAL } from "../shared/ai-usage.js";
import { ofHome } from "../shared/house.js";
import { draw, html, live, chunks } from "../shared/lit.js";
import { DIALOG } from "../shared/window-mode.js";
import { NO_API } from "./ai-usage.js";
import { openDialog, requestClose } from "./dialog.js";
import { dlgT, oti } from "./item-row.js";
import { toast } from "./toast.js";

function aiReasonText(st) {
  switch (st.reason) {
    case "no_api": return NO_API;  // Sem «API» (o texto do servidor)
    case "no_entity": return ofHome().ha ? "Nenhuma integração de IA encontrada no Home Assistant." : "Nenhuma IA escolhida.";
    case "no_vision": return st.selected || st.chat ? "A IA escolhida não aceita fotos. Escolha outra para ler fotos." : "As IAs configuradas não aceitam fotos.";
    case "error": return st.message || "Não consegui consultar o Home Assistant.";
    case "preview": return "Na prévia, a leitura é simulada.";
    case "gone": return st.gone; // O Claude ou o Gemini do CorrerIA que saiu (fica escolhido, sem outra no lugar)
    default: { const e = (st.entities || []).find((x) => x.id === (st.selected || st.chat)); return (e ? `Usando ${e.name}.` : "Usando a IA preferida do Home Assistant.") + (st.missing ? " A escolhida saiu do Home Assistant." : "") + (st.gone ? ` ${st.gone}` : ""); }
  }
}
export const stepsOf = l => chunks(l.map(p => html`<li>${p}</li>`));
const aiSteps = () => !ofHome().ha ? html`<ol class="steps">${stepsOf([...ofHome().passosIa.slice(0, 2), "Escolha essa IA aqui, em Mais › Configurações › Integrações."])}</ol>` : html`<ol class="steps">
    <li>No Home Assistant, abra Configurações › Dispositivos e serviços › Adicionar integração.</li>
    <li>Escolha a IA: Anthropic para o Claude, OpenAI, Google Gemini ou Ollama, que roda em casa e é de graça. Cole a chave quando o Home Assistant pedir.</li>
    <li>Na integração, adicione uma tarefa de IA. Para ler fotos, escolha um modelo que entenda imagens.</li>
    <li>Escolha essa IA aqui, em Mais › Configurações › Integrações.</li></ol>`;
export function renderAiPanel(slot, st) {
  if (st.preview) {
    draw(html`<ul class="opts"><li><div class="ot"><b><span class="status warn"><i></i>Exemplo simulado na prévia</span></b><span>Na prévia, a leitura é simulada.</span></div></li></ul><div class="ai-how-to"><b>Como configurar no Home Assistant</b>${aiSteps()}</div>`, slot);
    return;
  }
  const ents = st.entities || [], agents = st.agents || [];
  const cls = st.ready ? "ok" : st.reason === "no_vision" ? "warn" : "bad";
  const opt = (e, sel) => html`<option value="${e.id}" .selected=${live(e.id === sel)}>${e.name}</option>`;
  // O Claude ou o Gemini do CorrerIA que saiu fica na caixa só com o nome (o porquê vai no alto do cartão: um sufixo depois do nome cortava no
  // celular de 390 px)
  const hasLeft = (sel, itemList = ents) => (sel && IA_CENTRAL[sel] && !itemList.some((e) => e.id === sel) ? html`<option value="${sel}" .selected=${live(true)}>${IA_CENTRAL[sel]}</option>` : "");
  // Na de pesquisar, as do CorrerIA só com o CorrerIA que pesquisa (o pesquisar das entidades, do central.json); com o CorrerIA antigo, ficam fora
  // dela, e a escolhida que perdeu o pesquisar é a que saiu
  const toResearch = ents.filter((e) => !e.central || e.pesquisar), correriaResearch = ents.some((e) => e.central && e.pesquisar);
  // Como no GerencIA e no OdisseIA, o nome em cima e a caixa embaixo, na largura do quadro, sem a dica de cada uma; embaixo da de pesquisar, uma
  // linha só (os passos da busca na web ficam na Documentação)
  const note = correriaResearch ? "Para pesquisar, as IAs do Home Assistant precisam da busca na web ligada lá."
    : IA_CENTRAL[st.chat] && !st.search ? `Para o ${IA_CENTRAL[st.chat]} pesquisar na internet, atualize o CorrerIA. Ou escolha aqui uma IA do Home Assistant com a busca na web.`
    : "Para pesquisar, a IA precisa da busca na web ligada no Home Assistant.";
  draw(html`<ul class="opts">
      <li><div class="ot"><b><span class="status ${cls}"><i></i>${st.ready ? "Pronta para ler fotos" : "Não configurada"}</span></b><span>${aiReasonText(st)}</span></div>
</li></ul>
      ${ents.length || agents.length ? html`<div class="ai-fields">
      ${ents.length ? html`<div class="field"><label for="ai-chat">${oti("chat")}Para conversar</label><select id="ai-chat" class="select" data-input="ai-chat">
          <option value="">${ofHome().ha ? "Padrão do Home Assistant" : "Escolha uma"}</option>
          ${ents.map((e) => opt(e, st.chat))}${hasLeft(st.chat)}
        </select></div>
      <div class="field"><label for="ai-entity">${oti("scan")}Para ler fotos e PDFs</label><select id="ai-entity" class="select" data-input="ai-entity">
          <option value="">Igual à de conversar</option>
          ${ents.map((e) => html`<option value="${e.id}" .selected=${live(e.id === st.selected)} ?disabled=${!e.attachments}>${e.name}${e.attachments ? "" : " (não lê fotos)"}</option>`)}${hasLeft(st.selected)}
        </select></div>` : ""}
      <div class="field"><label for="ai-search">${oti("search")}Para pesquisar na internet</label><select id="ai-search" class="select" data-input="ai-search">
          <option value="">Igual à de conversar</option>
          ${toResearch.length ? html`<optgroup label="Tarefas de IA">${toResearch.map((e) => opt(e, st.search))}</optgroup>` : ""}
          ${agents.length ? html`<optgroup label="Assistentes de conversa">${agents.map((e) => opt(e, st.search))}</optgroup>` : ""}${hasLeft(st.search, toResearch)}
        </select>${ofHome().ha ? html`<p class="help">${note}</p>` : ""}</div></div>` : ""}
      <ul class="opts"><li class="oa-end"><div class="oa"><button class="btn" data-act="ai-refresh">${ic("refresh")}Verificar de novo</button></div></li>
    </ul>${st.ready ? "" : html`<div class="ai-how-to"><b>Como configurar</b>${aiSteps()}</div>`}`, slot);
}
export async function needAi() {
  const st = await aiStatus();
  if (st.ready) return true;
  const outside = st.reason === "error" || st.reason === "gone"; // a IA está configurada, o Home Assistant (ou o CorrerIA) só não deixou
  if (outside && !DIALOG) { toast(aiReasonText(st), { error: true }); return false; } // Na janela do CorrerIA, o aviso fechava junto com ela
  const entry = openDialog({
    cls: "modal narrow", label: "Leitura por IA",
    html: html`<div class="dlg"><div class="dlg-h"><h2>${dlgT("scan", `Leitura por IA`)}</h2><button class="btn ghost icon" data-x tabindex="-1" aria-label="Fechar">${ic("close")}</button></div>
        <div class="dlg-b"><p style="margin-top:0"><span class="status ${st.reason === "no_vision" ? "warn" : "bad"}"><i></i>${aiReasonText(st)}</span></p>
        ${outside ? "" : html`<p>${ofHome().ha ? "Configure no Home Assistant:" : "Como configurar:"}</p>${aiSteps()}`}</div>
        <div class="dlg-f">${DIALOG ? "" : html`<a class="btn" href="#/config/integracoes" data-x>${ic("gear")}Abrir Integrações</a>`}<button class="btn primary" data-x>${ic("check")}Entendi</button></div></div>`,
  });
  entry.dlg.addEventListener("click", (e) => { if (e.target.closest("[data-x]")) requestClose(entry, { force: true }); });
  return false;
}
