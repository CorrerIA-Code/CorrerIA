/* As chaves e as cotas dos serviços de fora. */
import { foldPanels } from "../components/folds.js";
import { oti, secIc } from "../components/item-row.js";
import { paintScreen, renderView } from "../core/render.js";
import { base } from "../core/router.js";
import { S, pesqNome } from "../core/state.js";
import { $, PREVIEW, ic } from "../helpers/format.js";
import { administra } from "../shared/home-assistant.js";
import { desenhar, html, live, nothing, valorVivo } from "../shared/lit.js";
import { switchHtml } from "./settings-integrations.js";
import { OCULTO_CHAVE, extInteg, setExtInteg } from "./settings.js";

function faixaCotaApi(rot, usadas, limite, restam, unid) {
  const u = Math.max(0, Number(usadas) || 0), lim = Math.max(1, Number(limite) || 1);
  const r = Math.max(0, Number(restam != null ? restam : lim - u) || 0);
  const pct = Math.min(100, Math.round((u * 100) / lim));
  const cls = pct >= 90 || r === 0 ? " erro" : pct >= 70 ? " aviso" : "";
  return html`<div class="api-cota${cls}">
      <div class="api-cota-top"><span class="api-cota-k">${rot}</span><b class="api-cota-v">${u.toLocaleString("pt-BR")} de ${lim.toLocaleString("pt-BR")} ${unid}</b><span class="api-cota-r">restam ${r.toLocaleString("pt-BR")}</span></div>
      <div class="api-cota-bar" aria-hidden="true"><i style="width:${pct}%"></i></div>
    </div>`;
}
// Barras iguais ao CorrerIA
export function cotasGraficoHtml(j) {
  if (!j) return "";
  const vis = j.vision || {}, sp = j.serpapi || {}, si5 = j.si5 || {}, rows = [];
  if (vis.tem_chave) {
    const c = vis.cota || { usadas: 0, limite: 1000, restam: 1000 };
    const u = Number(c.usadas) || 0, lim = Number(c.limite) || 1000, r = Number(c.restam != null ? c.restam : Math.max(0, lim - u));
    const pct = Math.min(100, Math.round((u * 100) / Math.max(1, lim)));
    rows.push({ nome: "Google Cloud Vision", val: `${u.toLocaleString("pt-BR")}/${lim.toLocaleString("pt-BR")}`, pct, sub: `restam ${r.toLocaleString("pt-BR")} fotos no mês`, alerta: pct >= 80 || r === 0 });
  }
  if (sp.tem_chave) {
    const c = sp.cota;
    if (c && c.mes) {
      const u = Number(c.usadas) || 0, lim = Number(c.mes) || 250, r = Number(c.restam != null ? c.restam : Math.max(0, lim - u));
      const pct = Math.min(100, Math.round((u * 100) / Math.max(1, lim)));
      rows.push({ nome: "SerpApi (Google Shopping e Imagens)", val: `${u.toLocaleString("pt-BR")}/${lim.toLocaleString("pt-BR")}`, pct, sub: `restam ${r.toLocaleString("pt-BR")} buscas no mês`, alerta: pct >= 80 || r === 0 });
    } else {
      rows.push({ nome: "SerpApi (Google Shopping e Imagens)", val: "Ligado", pct: 0, sub: "Toque em Testar em Configurações › Integrações para ver o limite.", alerta: false });
    }
  }
  if (si5.tem_chave) {
    const c = si5.cota || {}, u = Number(c.usadas) || 0, lim = Number(c.limite) || 0, r = Number(c.restam != null ? c.restam : Math.max(0, lim - u));
    const pct = Math.min(100, Math.round((u * 100) / Math.max(1, lim)));
    if (!lim) rows.push({ nome: "SI5 Global (códigos de barras)", val: "Ligado", pct: 0, sub: "Toque em Testar em Configurações › Integrações para ver o limite.", alerta: false });
    else rows.push({ nome: "SI5 Global (códigos de barras)", val: `${u.toLocaleString("pt-BR")}/${lim.toLocaleString("pt-BR")}`, pct, sub: `restam ${r.toLocaleString("pt-BR")} consultas hoje`, alerta: pct >= 80 || r === 0 });
  }
  if (!rows.length) return "";
  rows.sort((a, b) => b.pct - a.pct);
  const nAl = rows.filter((x) => x.alerta).length;
  const resumo = nAl ? `${nAl} perto do limite` : `${rows.length} ${rows.length === 1 ? "integração configurada" : "integrações configuradas"}`;
  return html`<section class="panel" id="g-cotas">
      <h2>${secIc("gauge")}Cotas das integrações</h2>
      <p class="lead">${resumo}.</p>
      <ul class="vis-bar">${rows.map((x) => html`<li class=${x.alerta ? 'atrasado' : nothing}>
        <div class="vis-b-l"><span>${x.nome}</span><b>${x.val}</b></div>
        <span class="vis-b-t"><i style="width:${x.pct}%"></i></span>
        <small>${x.sub}</small>
      </li>`)}</ul>
    </section>`;
}
// como está a chave; o Testar escreve por cima (o clique do data-api-act), e a pintura seguinte volta
const keyLine = (ini, ok, txt) => html`<p class=${live(`api-st${ok ? " ok" : ""}`)} id="${ini}-st" .textContent=${live(txt)}></p>`;
// A chave é da casa: o campo, o Salvar e o Apagar, só de quem administra (o servidor confere); o Testar é de todos
const campoChave = (ini, tem) => (administra() ? html`<div class="field"><label for="${ini}-key">${oti("key")}Chave${tem ? html` <span class="api-badge">Guardada</span>` : ""}</label>
          <input id="${ini}-key" class="input" type="password" autocomplete="off" spellcheck="false" .value=${valorVivo(tem ? OCULTO_CHAVE : "")} placeholder="${tem ? "" : "Cole aqui"}"
            @focus=${(e) => { if (e.target.value === OCULTO_CHAVE) e.target.value = ""; }} @blur=${(e) => { if (tem && !e.target.value) e.target.value = OCULTO_CHAVE; }}></div>`
  : html`<p class="help">Só quem administra muda as chaves e as contas da casa.</p>`);
function botoesChave(ini, tem) {
  const dono = administra();
  return dono || tem ? html`<div class="api-acoes">${dono ? html`<button type="button" class="btn primary" data-api-act="${ini}-save">${ic("check")}Salvar e testar</button>` : ""}
          <button type="button" class="btn" data-api-act="${ini}-test">${ic("refresh")}Testar</button>
          ${dono && tem ? html`<button type="button" class="btn danger" data-api-act="${ini}-del">${ic("trash")}Apagar</button>` : ""}</div>` : "";
}
export function renderExtApis(j) {
  const tinhaCotas = !!cotasGraficoHtml(extInteg);
  setExtInteg(j || { vision: {}, serpapi: {}, si5: {} });
  const vis = extInteg.vision || {}, sp = extInteg.serpapi || {}, si5 = extInteg.si5 || {};
  S.apis = { vision: !!vis.tem_chave, serpapi_fotos: !!sp.tem_chave && sp.fotos !== false, serpapi_mercado: !!sp.tem_chave && sp.mercado !== false, si5: !!si5.tem_chave };
  if (base.name === "charts") {
    const temAgora = !!cotasGraficoHtml(extInteg);
    const sec = $("#g-cotas");
    if (temAgora !== tinhaCotas || (temAgora && !sec)) { renderView(false); return; }
    if (temAgora) {
      const closed = sec.classList.contains("fechada");
      paintScreen(); foldPanels();
      if (closed) $("#g-cotas")?.classList.add("fechada");
    }
  }
  const vslot = $('#view [data-slot="vision-panel"]');
  if (vslot) {
    const vc = vis.cota;
    const vst = PREVIEW ? "No Home Assistant, cole aqui a chave do Google Cloud Vision."
      : vis.tem_chave ? "Ligado · usado como pista para a IA nas fotos." : "Desligado.";
    desenhar(html`${keyLine("vis", vis.tem_chave, vst)}
        ${vis.tem_chave && vc ? faixaCotaApi("Usado neste mês", vc.usadas, vc.limite, vc.restam, "fotos") : ""}
        ${vis.tem_chave && vc && vc.restam === 0 ? html`<p class="api-st bad">As fotos chegaram ao limite do mês. Voltam no dia 1º.</p>` : ""}
        ${campoChave("vis", vis.tem_chave)}
        ${vis.tem_chave && vc && vc.padrao && administra() ? html`<div class="field"><label for="vis-limit">${oti("gauge")}Limite de fotos por mês</label>
          <input id="vis-limit" class="input" type="text" inputmode="numeric" autocomplete="off" maxlength="7" placeholder="${String(vc.padrao)}" .value=${vc.proprio ? String(vc.proprio) : ""}>
          <p class="help">Sem um número aqui, o InventarIA para antes de o Google cobrar. Depois de ${Number(vc.gratis).toLocaleString("pt-BR")} no mês, o Google cobra a diferença no seu cartão.</p>
          <p class="help">Dentro do Google, nada trava o Vision no mês: a cota dele é por minuto, e o alerta de orçamento só avisa por e-mail.</p></div>` : ""}
        ${botoesChave("vis", vis.tem_chave)}`, vslot);
  }
  const sslot = $('#view [data-slot="serpapi-panel"]');
  if (sslot) {
    const sc = sp.cota, ft = sp.fotos !== false, mc = sp.mercado !== false;
    const sst = PREVIEW ? "No Home Assistant, cole aqui a chave do SerpApi."
      : sp.tem_chave ? `Ligado (${ft && mc ? "Preço de mercado e Fotos" : mc ? "Preço de mercado" : ft ? "Fotos" : "nenhuma opção ligada"}).` : "Desligado.";
    desenhar(html`${keyLine("serp", sp.tem_chave && (ft || mc), sst)}
        ${sp.tem_chave && sc && sc.mes ? faixaCotaApi("Usado neste mês", sc.usadas || 0, sc.mes, sc.restam, "buscas") : ""}
        ${campoChave("serp", sp.tem_chave)}
        ${sp.tem_chave ? html`<div class="sub-box api-sub"><p class="sub-tit">${oti("search")}Onde o SerpApi é usado no InventarIA</p><ul class="opts">
          <li><div class="ot"><b id="serp-mc-h">${oti("wallet")}Preço de mercado (usados)</b><span>Pesquisa anúncios novos e usados na ficha do item, em Pôr à venda e em ${pesqNome()}. Cada item usa de 2 a 4 buscas.</span></div>
            <div class="oa">${switchHtml("serp-mercado", mc, "serp-mc-h")}</div></li>
          <li><div class="ot"><b id="serp-ft-h">${oti("image")}Fotos da internet</b><span>Busca fotos no Google Imagens na ficha do item.</span></div>
            <div class="oa">${switchHtml("serp-fotos", ft, "serp-ft-h")}</div></li>
        </ul></div>` : ""}
        ${botoesChave("serp", sp.tem_chave)}`, sslot);
  }
  const islot = $('#view [data-slot="si5-panel"]');
  if (islot) {
    const ic5 = si5.cota;
    const ist = PREVIEW ? "No Home Assistant, cole aqui a chave da SI5 Global."
      : si5.tem_chave ? "Ligado · usado nas notas fiscais." : "Desligado.";
    desenhar(html`${keyLine("si5", si5.tem_chave, ist)}
        ${si5.tem_chave && ic5 ? faixaCotaApi("Usado hoje", ic5.usadas, ic5.limite, ic5.restam, "consultas") : ""}
        ${campoChave("si5", si5.tem_chave)}
        ${botoesChave("si5", si5.tem_chave)}`, islot);
  }
}
