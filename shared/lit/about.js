// Mais › Sobre: CorrerIA Code (who makes the apps), what is new in the version, the apps of the family with a line
// each and the GitHub. The same page in each app of the family: only `app`, `version` and `novidades` change.
import { html, css, unsafeSVG } from "../../vendor/lit-all.min.js";
import { ICONS } from "../helpers/icons.js";

export const GITHUB = "https://github.com/CorrerIA-Code";
/** The page of each app, in the repository that has them all. */
export const pageOf = (app) => `${GITHUB}/CorrerIA${app === "correria" ? "" : `/tree/main/apps/${app}`}`;

/** The apps of the family, in order: [name, repository, icon, the line about it]. */
export const PRODUCTS = [
  ["CronologIA", "cronologia", "calendar-days", "Agenda, remédios, rotinas e recompensas."],
  ["ResolvIA", "resolvia", "list-checks", "Listas de tarefas com prazos, pontos e repetição."],
  ["GerencIA", "gerencia", "wallet", "Caixa, contas, cartões, investimentos, metas e benefícios."],
  ["InventarIA", "inventaria", "package", "Itens, garantias, notas, manuais, consumíveis e bens."],
  ["EconomIA", "economia", "receipt", "Lista de compras com o melhor preço perto de você."],
  ["MemorIA", "memoria", "book-open", "Cadernos de anotação que abrem na hora certa."],
  ["OdisseIA", "odisseia", "clapperboard", "Filmes, séries, jogos e livros, e onde assistir."],
  ["CorrerIA", "correria", "message-circle", "Pergunte e peça a qualquer módulo, aqui ou no WhatsApp."],
];

/** O formulário do GitHub já com o que o módulo sabe: qual é, a versão, o aparelho e como está instalado. Ali o GitHub só preenche campo de texto, nunca uma lista de escolha. */
export const problemUrl = (app, version) => {
  const { device, place } = window.appsDoSite;
  return `${GITHUB}/CorrerIA/issues/new?${new URLSearchParams({ template: "bug_report.yml", module: app, version, device: device(), environment: place() })}`;
};

const icon = (name) =>
  html`<svg class="i" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${unsafeSVG(ICONS[name] || ICONS.info)}</svg>`;

/** "CronologIA" with the "IA" in the accent color (one piece: the name never breaks). */
const wordmark = (name) => html`<span class="ab-wm">${name.slice(0, -2)}<span>${name.slice(-2)}</span></span>`;

const link = (href, body, cls) => html`<a class=${cls} href=${href} target="_blank" rel="noopener">${body}</a>`;

/** «**Nome**: o que mudou», com o nome em negrito; um ** sem par sai como veio. */
const rich = (t) => {
  const p = String(t).split("**");
  return p.length % 2 ? p.map((x, i) => (i % 2 ? html`<b>${x}</b>` : x)) : t;
};
const newVersion = (v) => html`<h3 class="news-v">Versão ${v.versao}</h3>
  <ul class="news-l">
    ${v.itens.map((t) => html`<li>${rich(t)}</li>`)}
  </ul>`;
const fold = (e) => {
  const closed = e.currentTarget.parentElement.classList.toggle("is-closed");
  e.currentTarget.setAttribute("aria-expanded", String(!closed));
};

/** Novidades da versão: a que está rodando e, numa linha que dobra, as de antes. versoes: [{versao, itens}] (shared/release-notes.js). */
export function newsItemsCard(versions) {
  const [thisOne, ...before] = versions || [];
  if (!thisOne) return "";
  return html`<div class="panel about-news">
    <div class="more-head"><span class="more-ic" aria-hidden="true">${icon("megaphone")}</span><h2>Novidades da versão</h2></div>
    ${newVersion(thisOne)}
    ${before.length
      ? html`<div class="news-before is-closed">
          <button type="button" class="grouping-l" tabindex="-1" aria-expanded="false" @click=${fold}>${icon("archive-restore")}<span>Versões anteriores</span>${icon("chevron-down")}</button>
          <div class="news-old">${before.map(newVersion)}</div>
        </div>`
      : ""}
  </div>`;
}

/** The page. app: the name of this app (marked "Este app", with its version); novidades: as versões do CHANGELOG.md. */
export function aboutPage({ app, version, novidades: newsItems }) {
  return html`<div class="about">
    <div class="fold-all-line"><button type="button" class="fold-all-button" data-cabecas=".panel > .more-head" data-escopo=".about" data-min="1" hidden></button></div>
    <div class="about-hero">
      <span class="ab-mark" aria-hidden="true">${icon("zap")}</span>
      <h2 class="ab-name">Correr<span>IA</span> Code</h2>
      <p class="ab-what">desenvolvimento de softwares</p>
      <p class="ab-tag">Feito na correria, rodado pela IA.</p>
    </div>

    ${newsItemsCard(newsItems)}

    <div class="panel about-why">
      <div class="more-head"><span class="more-ic" aria-hidden="true">${icon("hourglass")}</span><h2>Por que CorrerIA?</h2></div>
      <p>Porque eu sou um programador sem tempo: vivo na correria. Então eu uso a IA para rodar tudo isso aqui. Ela escreve, testa e publica; eu dou as ideias e reclamo dos botões tortos.</p>
    </div>

    <div class="panel">
      <div class="more-head"><span class="more-ic" aria-hidden="true">${icon("layers")}</span><h2>Os módulos</h2></div>
      <ul class="about-apps" aria-label="Os módulos">
        ${PRODUCTS.map(
          ([name, repo, ic, line]) => html`<li>
            ${link(
              pageOf(repo),
              html`<span class="more-ic" aria-hidden="true">${icon(ic)}</span>
                <span class="mb"><b class="ab-app">${wordmark(name)}${name === app ? html`<em class="ab-here">Este módulo · v${version}</em>` : ""}</b><span>${line}</span></span>
                ${icon("external-link")}`,
              `ab-row${name === app ? " here" : ""}`,
            )}
          </li>`,
        )}
      </ul>
    </div>

    ${link(problemUrl(app, version), html`${icon("external-link")}Relatar problema`, "btn outline ab-report")}
    ${link(GITHUB, html`${icon("external-link")}Meu GitHub`, "btn primary ab-github")}
  </div>`;
}

export const aboutStyles = css`
  .about-hero {
    position: relative;
    overflow: hidden;
    text-align: center;
    padding: 30px 20px 26px;
    margin-bottom: 18px;
    border-radius: var(--rv-r-card, 20px);
    border: 1px solid var(--rv-line);
    background:
      radial-gradient(120% 90% at 50% 0%, var(--rv-accent-soft), transparent 70%),
      var(--rv-surface);
  }
  .ab-mark {
    display: inline-grid;
    place-items: center;
    width: 58px;
    height: 58px;
    border-radius: 18px;
    background: var(--rv-accent);
    color: var(--rv-on-accent);
    transform: rotate(-8deg);
    box-shadow: 0 10px 24px -12px var(--rv-accent);
  }
  .ab-mark .i {
    width: 30px;
    height: 30px;
    fill: currentColor;
    stroke-width: 1.4;
  }
  .ab-name {
    margin: 16px 0 4px;
    font-family: var(--rv-display);
    font-size: 34px;
    font-weight: 700;
    line-height: 1.05;
    color: var(--rv-text);
  }
  .ab-name span,
  .ab-wm span {
    color: var(--rv-accent-ink);
  }
  .ab-what {
    margin: 0;
    color: var(--rv-muted);
    font-size: 13px;
    font-weight: 600;
    letter-spacing: 0.14em;
    text-transform: uppercase;
  }
  @media (max-width: 360px) {
    .ab-what {
      font-size: 12px;
      letter-spacing: 0.06em;
    }
  }
  .ab-tag {
    margin: 14px 0 0;
    color: var(--rv-text);
    font-size: 16px;
    font-style: italic;
  }
  .about-why p {
    margin: 0 0 16px;
    color: var(--rv-text);
    font-size: 15px;
    line-height: 1.55;
  }
  .news-v {
    margin: 0 0 8px;
    color: var(--rv-muted);
    font-size: 14px;
    font-weight: 500;
    line-height: 1.3;
  }
  .news-l {
    display: grid;
    gap: 8px;
    margin: 0;
    padding: 0 0 0 20px;
    font-size: 15px;
    line-height: 1.55;
  }
  .news-l li::marker {
    color: var(--rv-accent-ink);
  }
  .news-before {
    margin: 12px 0 10px;
  }
  .about-news > .news-l:last-child {
    margin-bottom: 20px;
  }
  .news-before > .grouping-l {
    display: flex;
    align-items: center;
    gap: 8px;
    width: 100%;
    min-height: 40px;
    padding: 0 2px;
    border: 0;
    background: none;
    color: var(--rv-text);
    font: inherit;
    font-size: 15px;
    font-weight: 500;
    line-height: 1.2;
    text-align: left;
    cursor: pointer;
    -webkit-tap-highlight-color: transparent;
  }
  .news-before > .grouping-l > .i {
    flex: none;
    width: 18px;
    height: 18px;
    color: var(--rv-accent-ink);
  }
  .news-before > .grouping-l > .i:last-child {
    margin-left: auto;
    color: var(--rv-muted);
    transition: transform 0.2s;
  }
  .news-before.is-closed > .grouping-l > .i:last-child {
    transform: rotate(-90deg);
  }
  .news-old {
    display: grid;
    padding-top: 8px;
  }
  .news-old > .news-l + .news-v {
    margin-top: 18px;
  }
  .news-old > .news-l:last-child {
    margin-bottom: 10px;
  }
  .news-before.is-closed > .news-old {
    display: none;
  }
  .about-apps {
    list-style: none;
    margin: 0 0 6px;
    padding: 0;
  }
  .ab-row {
    display: flex;
    align-items: center;
    gap: 14px;
    min-height: 68px;
    padding: 10px 0;
    color: inherit;
    text-decoration: none;
    border-top: 1px solid var(--rv-line);
  }
  .about-apps > li:first-child > .ab-row {
    border-top: 0;
  }
  .ab-row .mb {
    flex: 1;
    min-width: 0;
    display: grid;
    gap: 2px;
  }
  .ab-row b {
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    gap: 4px 8px;
    font-family: var(--rv-display);
    font-size: 20px;
    font-weight: 600;
    line-height: 1.2;
  }
  .ab-row .mb > span {
    color: var(--rv-muted);
    font-size: 14px;
    line-height: 1.35;
  }
  .ab-row > .i {
    flex: none;
    width: 18px;
    height: 18px;
    color: var(--rv-faint);
  }
  .ab-here {
    font-family: var(--rv-body, inherit);
    font-size: 12px;
    font-style: normal;
    font-weight: 600;
    color: var(--rv-accent-ink);
    background: var(--rv-accent-soft);
    border-radius: 999px;
    padding: 2px 8px;
  }
  .ab-report,
  .ab-github {
    display: flex;
    width: 100%;
    margin: 4px 0 8px;
    text-decoration: none;
  }
  .ab-report .i,
  .ab-github .i {
    width: 19px;
    height: 19px;
  }
`;
