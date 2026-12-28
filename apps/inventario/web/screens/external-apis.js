/* As chaves e as cotas dos serviços de fora. */
import { foldPanels } from "../components/folds.js";
import { oti, secIc } from "../components/item-row.js";
import { renderView } from "../core/render.js";
import { base } from "../core/router.js";
import { S, pesqNome } from "../core/state.js";
import { $, PREVIEW, esc, ic } from "../helpers/format.js";
import { administra } from "../shared/home-assistant.js";
import { switchHtml } from "./settings-integrations.js";
import { OCULTO_CHAVE, extInteg, setExtInteg } from "./settings.js";

function faixaCotaApi(rot, usadas, limite, restam, unid) {
  const u = Math.max(0, Number(usadas) || 0), lim = Math.max(1, Number(limite) || 1);
  const r = Math.max(0, Number(restam != null ? restam : lim - u) || 0);
  const pct = Math.min(100, Math.round((u * 100) / lim));
  const cls = pct >= 90 || r === 0 ? " erro" : pct >= 70 ? " aviso" : "";
  return `<div class="api-cota${cls}">
      <div class="api-cota-top"><span class="api-cota-k">${esc(rot)}</span><b class="api-cota-v">${u.toLocaleString("pt-BR")} de ${lim.toLocaleString("pt-BR")} ${esc(unid)}</b><span class="api-cota-r">restam ${r.toLocaleString("pt-BR")}</span></div>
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
    const c = si5.cota || { usadas: 0, limite: 30, restam: 30 };
    const u = Number(c.usadas) || 0, lim = Number(c.limite) || 30, r = Number(c.restam != null ? c.restam : Math.max(0, lim - u));
    const pct = Math.min(100, Math.round((u * 100) / Math.max(1, lim)));
    rows.push({ nome: "SI5 Global (códigos de barras)", val: `${u.toLocaleString("pt-BR")}/${lim.toLocaleString("pt-BR")}`, pct, sub: `restam ${r.toLocaleString("pt-BR")} consultas hoje`, alerta: pct >= 80 || r === 0 });
  }
  if (!rows.length) return "";
  rows.sort((a, b) => b.pct - a.pct);
  const nAl = rows.filter((x) => x.alerta).length;
  const resumo = nAl ? `${nAl} perto do limite` : `${rows.length} ${rows.length === 1 ? "integração configurada" : "integrações configuradas"}`;
  return `<section class="panel" id="g-cotas">
      <h2>${secIc("gauge")}Cotas das integrações</h2>
      <p class="lead">${esc(resumo)}.</p>
      <ul class="vis-bar">${rows.map((x) => `<li${x.alerta ? ' class="atrasado"' : ""}>
        <div class="vis-b-l"><span>${esc(x.nome)}</span><b>${esc(x.val)}</b></div>
        <span class="vis-b-t"><i style="width:${x.pct}%"></i></span>
        <small>${esc(x.sub)}</small>
      </li>`).join("")}</ul>
    </section>`;
}
// A chave é da casa: o campo, o Salvar e o Apagar, só de quem administra (o servidor confere); o Testar é de todos
const campoChave = (ini, tem) => (administra() ? `<div class="field"><label for="${ini}-key">${oti("key")}Chave${tem ? ' <span class="api-badge">Guardada</span>' : ""}</label>
          <input id="${ini}-key" class="input" type="password" autocomplete="off" spellcheck="false" value="${tem ? OCULTO_CHAVE : ""}" placeholder="${tem ? "" : "Cole aqui"}"></div>`
  : '<p class="help">Só quem administra muda as chaves e as contas da casa.</p>');
function botoesChave(ini, tem) {
  const dono = administra();
  return dono || tem ? `<div class="api-acoes">${dono ? `<button type="button" class="btn primary" data-api-act="${ini}-save">${ic("check")}Salvar e testar</button>` : ""}
          <button type="button" class="btn" data-api-act="${ini}-test">${ic("refresh")}Testar</button>
          ${dono && tem ? `<button type="button" class="btn danger" data-api-act="${ini}-del">${ic("trash")}Apagar</button>` : ""}</div>` : "";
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
    if (sec && temAgora) {
      const tmp = document.createElement("div");
      tmp.innerHTML = cotasGraficoHtml(extInteg);
      if (tmp.firstElementChild) {
        const fechado = sec.classList.contains("fechada");
        sec.replaceWith(tmp.firstElementChild);
        foldPanels();
        if (fechado) $("#g-cotas")?.classList.add("fechada");
      }
    }
  }
  const vslot = $('#view [data-slot="vision-panel"]');
  if (vslot) {
    const vc = vis.cota || (vis.tem_chave ? { usadas: 0, limite: 1000, restam: 1000 } : null);
    const vst = PREVIEW ? "No Home Assistant, cole aqui a chave do Google Cloud Vision."
      : vis.tem_chave ? "Ligado · usado como pista para a IA nas fotos." : "Desligado.";
    vslot.innerHTML = `<p class="api-st${vis.tem_chave ? " ok" : ""}" id="vis-st">${esc(vst)}</p>
        ${vis.tem_chave && vc ? faixaCotaApi("Usado neste mês", vc.usadas, vc.limite, vc.restam, "fotos") : ""}
        ${campoChave("vis", vis.tem_chave)}
        ${botoesChave("vis", vis.tem_chave)}`;
    const vk = $("#vis-key", vslot);
    if (vk) {
      vk.addEventListener("focus", () => { if (vk.value === OCULTO_CHAVE) vk.value = ""; });
      vk.addEventListener("blur", () => { if (!vk.value && vis.tem_chave) vk.value = OCULTO_CHAVE; });
    }
  }
  const sslot = $('#view [data-slot="serpapi-panel"]');
  if (sslot) {
    const sc = sp.cota, ft = sp.fotos !== false, mc = sp.mercado !== false;
    const sst = PREVIEW ? "No Home Assistant, cole aqui a chave do SerpApi."
      : sp.tem_chave ? `Ligado (${ft && mc ? "Preço de mercado e Fotos" : mc ? "Preço de mercado" : ft ? "Fotos" : "nenhuma opção ligada"}).` : "Desligado.";
    sslot.innerHTML = `<p class="api-st${sp.tem_chave && (ft || mc) ? " ok" : ""}" id="serp-st">${esc(sst)}</p>
        ${sp.tem_chave && sc && sc.mes ? faixaCotaApi("Usado neste mês", sc.usadas || 0, sc.mes, sc.restam, "buscas") : ""}
        ${campoChave("serp", sp.tem_chave)}
        ${sp.tem_chave ? `<div class="sub-box api-sub"><p class="sub-tit">${oti("search")}Onde o SerpApi é usado no InventarIA</p><ul class="opts">
          <li><div class="ot"><b id="serp-mc-h">${oti("wallet")}Preço de mercado (usados)</b><span>Pesquisa anúncios novos e usados na ficha do item, em Pôr à venda e em ${pesqNome()}. Cada item usa de 2 a 4 buscas.</span></div>
            <div class="oa">${switchHtml("serp-mercado", mc, "serp-mc-h")}</div></li>
          <li><div class="ot"><b id="serp-ft-h">${oti("image")}Fotos da internet</b><span>Busca fotos no Google Imagens na ficha do item.</span></div>
            <div class="oa">${switchHtml("serp-fotos", ft, "serp-ft-h")}</div></li>
        </ul></div>` : ""}
        ${botoesChave("serp", sp.tem_chave)}`;
    const sk = $("#serp-key", sslot);
    if (sk) {
      sk.addEventListener("focus", () => { if (sk.value === OCULTO_CHAVE) sk.value = ""; });
      sk.addEventListener("blur", () => { if (!sk.value && sp.tem_chave) sk.value = OCULTO_CHAVE; });
    }
  }
  const islot = $('#view [data-slot="si5-panel"]');
  if (islot) {
    const ic5 = si5.cota || (si5.tem_chave ? { usadas: 0, limite: 30, restam: 30 } : null);
    const ist = PREVIEW ? "No Home Assistant, cole aqui a chave da SI5 Global."
      : si5.tem_chave ? "Ligado · usado nas notas fiscais." : "Desligado.";
    islot.innerHTML = `<p class="api-st${si5.tem_chave ? " ok" : ""}" id="si5-st">${esc(ist)}</p>
        ${si5.tem_chave && ic5 ? faixaCotaApi("Usado hoje", ic5.usadas, ic5.limite, ic5.restam, "consultas") : ""}
        ${campoChave("si5", si5.tem_chave)}
        ${botoesChave("si5", si5.tem_chave)}`;
    const ik = $("#si5-key", islot);
    if (ik) {
      ik.addEventListener("focus", () => { if (ik.value === OCULTO_CHAVE) ik.value = ""; });
      ik.addEventListener("blur", () => { if (!ik.value && si5.tem_chave) ik.value = OCULTO_CHAVE; });
    }
  }
}
