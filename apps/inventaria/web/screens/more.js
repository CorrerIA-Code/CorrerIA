/* O Mais, o Sobre e as Novidades da versão. */
import { API } from "../api/server.js";
import { secIc } from "../components/item-row.js";
import { renderView } from "../core/render.js";
import { base } from "../core/router.js";
import { sobreApps, versoesHtml } from "../core/shared-html.js";
import { S, aiOn, anxOn, bensOn, consOn, itensOn, mainTab, pesqDesc, pesqNome, pesqOn } from "../core/state.js";
import { LS, PREVIEW, ic, iconText } from "../helpers/format.js";
import { GITHUB, SOBRE_PORQUE, problemUrl } from "../shared/about.js";
import { emTexto, html, nothing } from "../shared/lit.js";
import { repItens, repSeguro } from "./report.js";

// -- Mais: um menu com o que não cabe na barra (Novidades, Relatório), Configurações e, por último, Sobre: as linhas que a barra lateral do
// computador já tem (os tipos e o Relatório) levam o `.na-lateral`, que o CSS esconde a partir de 1000 px; no celular, o Mais tem tudo: os Gráficos
// também na barra, logo acima do Relatório, e fora do Mais no computador
const NA_LATERAL = ["#/itens", "#/bens", "#/consumiveis", "#/graficos", "#/relatorio"]; // Os Cômodos ficam no Mais
export function viewMenu() {
  const rows = [
    itensOn() && mainTab() !== "itens" && ["#/itens", "package", "Itens", "Os itens da casa, com a busca e os filtros."],
    itensOn() && ["#/comodos", "rooms", "Cômodos", "Os cômodos e o que há em cada um."], // sempre no Mais
    bensOn() && mainTab() !== "bens" && ["#/bens", "home", "Bens", "Casa, terreno, carro: o que fica fora de casa."],
    consOn() && mainTab() !== "cons" && ["#/consumiveis", "drop", "Consumíveis", "Sabão, café, pilhas: o que se gasta."],
    consOn() && ["#/amados", "heart", "Gostos", "O que vocês amam e o que odeiam: consumíveis, marcas e produtos."],
    ["#/vendas", "tag", "Vendas", "O que está à venda e o que já foi vendido."], // A linha diz o que é a tela, não quantos
    ["#/graficos", "bars", "Gráficos", "O que pede atenção e onde está o valor."],
    pesqOn() && (aiOn() ? ["#/pesquisas", "spark", pesqNome(), pesqDesc()] : ["#/pesquisas", "wallet", pesqNome(), "De itens usados, pelos anúncios da internet."]),
    ["#/categorias", "grid", "Categorias", "Para agrupar os itens, cada uma com a sua cor."],
    ["#/relatorio", "relatorio", "Relatório", repSeguro() ? `Para o seguro, com as fotos${anxOn() ? " e as notas" : ""}. Baixa em PDF.` : repItens() ? `Por cômodo, com ${LS.get("reportPhotos", true) ? "fotos e " : ""}gráficos. Baixa em PDF.` : "Os números e os gráficos. Baixa em PDF."], // sem Mostrar fotos, não promete fotos; sem Mostrar itens, nem os cômodos
    ["#/config", "gear", "Configurações", "Integrações, dados e backup, aparência e opções."],
    ["#/sobre", "info", "Sobre", "CorrerIA Code, os apps e o GitHub."],
  ].filter(Boolean);
  return html`<nav aria-label="Mais"><ul class="menu-list">${rows.map(([h, i, t, d]) => html`<li class=${NA_LATERAL.includes(h) ? 'na-lateral' : nothing}><a class="menu-row" href="${h}">${secIc(i)}
        <span class="mb"><b>${t}</b><span>${d}</span></span>${ic("chev", "sm")}</a></li>`)}</ul></nav>
    <p class="foot"><b>Inventar<span class="ia">IA</span></b><br>${PREVIEW ? "Prévia" : `v${emTexto(S.version)}`} · Itens, garantias, notas, manuais, consumíveis e bens.</p>`;
}
export const SOBRE = { este: "inventaria", versao: () => S.version, icones: { "calendar-days": "calendar", "list-checks": "checks", "book-open": "book" }, ic: (k) => `<span class="sec-ic" aria-hidden="true">${iconText(k)}</span>`, fora: iconText("external", "sm"),
  cl: { marca: "ab-wm", lista: "about-apps", app: "ab-row", este: "here", aqui: "ab-here" } };
const outLink = (href, body, cls) => html`<a class="${cls}" href="${href}" target="_blank" rel="noopener">${body}</a>`;
/* Novidades da versão (o novidadesCard do CronologIA): o que o CHANGELOG.md diz da versão que está rodando e, numa linha que dobra, das de antes. O
   servidor manda uma vez, ao abrir o Sobre; sem versões, sem cartão. */
export let novVersoes = null, novPedido = false, novAntes = false;
export function setNovAntes(v) { return (novAntes = v); }
const novidadesCard = (V) => (!V || !V.length ? "" : html`<section class="panel about-nov">
      <h2>${secIc("megaphone")}Novidades da versão</h2>
      ${versoesHtml(V, { aberta: novAntes, todas: true, botao: 'data-act="nov-antes"', icone: iconText("archive-restore", "sm"), seta: iconText("chev", "sm seta") })}
    </section>`);
export function loadNovidadesVersao() {
  if (novVersoes || novPedido) return;
  novPedido = true;
  API.get("api/novidades").then((r) => { novVersoes = r.versoes || []; if (base.name === "about") renderView(false); })
    .catch(() => { /* fora do ar: sem o cartão, e pede de novo ao abrir */ }).finally(() => { novPedido = false; });
}
export function viewAbout() {
  return html`<div class="mscreen about">
    <div class="dobrar-linha"><button type="button" class="dobrar-tudo" data-cabecas="section.panel > h2 > .fold-btn" data-escopo=".mscreen.about" data-min="1" hidden></button></div>
    <div class="about-hero">
      <span class="ab-mark" aria-hidden="true">${ic("flash")}</span>
      <h2 class="ab-name">Correr<span>IA</span> Code</h2>
      <p class="ab-what">desenvolvimento de softwares</p>
      <p class="ab-tag">Feito na correria, rodado pela IA.</p>
    </div>
    ${novidadesCard(novVersoes)}
    <section class="panel about-why">
      <h2>${secIc("hourglass")}Por que CorrerIA?</h2>
      <p>${SOBRE_PORQUE}</p>
    </section>
    <section class="panel">
      <h2>${secIc("layers")}Os apps</h2>
      ${sobreApps()}
    </section>
    ${outLink(problemUrl(), html`${ic("external")}Relatar problema`, "btn ab-report")}
    ${outLink(GITHUB, html`${ic("external")}Meu GitHub`, "btn primary ab-github")}
    </div>`;
}
