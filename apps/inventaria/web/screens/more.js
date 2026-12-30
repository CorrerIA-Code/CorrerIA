/* O Mais, o Sobre e as Novidades da versão. */
import { API } from "../api/server.js";
import { sectionIcon } from "../components/item-row.js";
import { renderView } from "../core/render.js";
import { base } from "../core/router.js";
import { S, aiOn, attOn, assetsOn, consOn, goodsNoun, itemsOn, mainTab, researchDesc, researchName, researchOn } from "../core/state.js";
import { LS, PREVIEW, ic } from "../helpers/format.js";
import { GITHUB, ABOUT_WHY, problemUrl, aboutApps, versionsHtml } from "../shared/about.js";
import { asText, html, nothing } from "../shared/lit.js";
import { repItems, restockSafe } from "./report.js";

// -- Mais: um menu com o que não cabe na barra (Novidades, Relatório), Configurações e, por último, Sobre: as linhas que a barra lateral do
// computador já tem (os tipos e o Relatório) levam o `.in-side`, que o CSS esconde a partir de 1000 px; no celular, o Mais tem tudo: os Gráficos
// também na barra, logo acima do Relatório, e fora do Mais no computador
const IN_SIDEBAR = ["#/itens", "#/bens", "#/consumiveis", "#/graficos", "#/relatorio"]; // Os Cômodos ficam no Mais
export function viewMenu() {
  const rows = [
    itemsOn() && mainTab() !== "itens" && ["#/itens", "package", "Itens", "Os itens da casa, com a busca e os filtros."],
    itemsOn() && ["#/comodos", "rooms", "Cômodos", "Os cômodos e o que há em cada um."], // sempre no Mais
    assetsOn() && mainTab() !== "bens" && ["#/bens", "car", "Bens", "Casa, terreno, carro: o que fica fora de casa."],
    consOn() && mainTab() !== "cons" && ["#/consumiveis", "drop", "Consumíveis", "Sabão, café, pilhas: o que se gasta."],
    consOn() && ["#/amados", "heart", "Gostos", "O que vocês amam e o que odeiam: consumíveis, marcas e produtos."],
    (itemsOn() || assetsOn()) && ["#/vendas", "tag", "Vendas", "O que está à venda e o que já foi vendido."], // A linha diz o que é a tela, não quantos
    ["#/graficos", "bars", "Gráficos", "O que pede atenção e onde está o valor."],
    researchOn() && (aiOn() ? ["#/pesquisas", "spark", researchName(), researchDesc()] : ["#/pesquisas", "wallet", researchName(), "De itens usados, pelos anúncios da internet."]),
    ["#/categorias", "grid", "Categorias", `Para agrupar os ${itemsOn() || assetsOn() ? goodsNoun()[1] : "consumíveis"}, cada uma com a sua cor.`],
    ["#/relatorio", "relatorio", "Relatório", restockSafe() ? `Para o seguro, com as fotos${attOn() ? " e as notas" : ""}. Baixa em PDF.` : repItems() ? `${itemsOn() ? "Por cômodo, com" : "Com"} ${LS.get("reportPhotos", true) ? "fotos e " : ""}gráficos. Baixa em PDF.` : "Os números e os gráficos. Baixa em PDF."], // sem Mostrar fotos, não promete fotos; sem Mostrar itens, nem os cômodos
    ["#/config", "gear", "Configurações", "Integrações, dados e backup, aparência e opções."],
    ["#/sobre", "info", "Sobre", "CorrerIA Code, os módulos e o GitHub."],
  ].filter(Boolean);
  return html`<nav aria-label="Mais"><ul class="menu-list">${rows.map(([h, i, t, d]) => html`<li class=${IN_SIDEBAR.includes(h) ? 'in-side' : nothing}><a class="menu-row" href="${h}">${sectionIcon(i)}
        <span class="mb"><b>${t}</b><span>${d}</span></span>${ic("chev", "sm")}</a></li>`)}</ul></nav>
    <p class="foot"><b>Inventar<span class="ai-mark">IA</span></b><br>${PREVIEW ? "Prévia" : `v${asText(S.version)}`} · Itens, garantias, notas, manuais, consumíveis e bens.</p>`;
}
export const ABOUT = { este: "inventaria", versao: () => S.version, icones: { "calendar-days": "calendar", "list-checks": "checks", "book-open": "book" }, ic: (k) => html`<span class="sec-ic" aria-hidden="true">${ic(k)}</span>`, fora: ic("external", "sm"),
  cl: { marca: "ab-wm", lista: "about-apps", app: "ab-row", este: "here", aqui: "ab-here" } };
const outLink = (href, body, cls) => html`<a class="${cls}" href="${href}" target="_blank" rel="noopener">${body}</a>`;
/* Novidades da versão (o newsItemsCard do CronologIA): o que o CHANGELOG.md diz da versão que está rodando e, numa linha que dobra, das de antes. O
   servidor manda uma vez, ao abrir o Sobre; sem versões, sem cartão. */
export let newsVersions = null, newsRequest = false, newsBefore = false;
export function setNewsBefore(v) { return (newsBefore = v); }
const newsItemsCard = (V) => (!V || !V.length ? "" : html`<section class="panel about-news">
      <h2>${sectionIcon("megaphone")}Novidades da versão</h2>
      ${versionsHtml(V, { aberta: newsBefore, todas: true, botao: { "data-act": "nov-antes" }, icone: ic("archive-restore", "sm"), seta: ic("chev", "sm arrow") })}
    </section>`);
export function loadVersionNews() {
  if (newsVersions || newsRequest) return;
  newsRequest = true;
  API.get("api/novidades").then((r) => { newsVersions = r.versoes || []; if (base.name === "about") renderView(false); })
    .catch(() => { /* fora do ar: sem o cartão, e pede de novo ao abrir */ }).finally(() => { newsRequest = false; });
}
export function viewAbout() {
  return html`<div class="mscreen about">
    <div class="fold-all-line"><button type="button" class="fold-all-button" data-cabecas="section.panel > h2 > .fold-btn" data-escopo=".mscreen.about" data-min="1" hidden></button></div>
    <div class="about-hero">
      <span class="ab-mark" aria-hidden="true">${ic("flash")}</span>
      <h2 class="ab-name">Correr<span>IA</span> Code</h2>
      <p class="ab-what">desenvolvimento de softwares</p>
      <p class="ab-tag">Feito na correria, rodado pela IA.</p>
    </div>
    ${newsItemsCard(newsVersions)}
    <section class="panel about-why">
      <h2>${sectionIcon("hourglass")}Por que CorrerIA?</h2>
      <p>${ABOUT_WHY}</p>
    </section>
    <section class="panel">
      <h2>${sectionIcon("layers")}Os módulos</h2>
      ${aboutApps()}
    </section>
    ${outLink(problemUrl(), html`${ic("external")}Relatar problema`, "btn ab-report")}
    ${outLink(GITHUB, html`${ic("external")}Meu GitHub`, "btn primary ab-github")}
    </div>`;
}
