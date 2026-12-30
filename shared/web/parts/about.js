/* O Sobre: os apps da família e as Novidades da versão. */
import { attrs, html } from "./lit.js";
/* global ABOUT -- de cada app */
/* A mesma página em todos os apps: quem faz (CorrerIA Code), os apps, cada um com a sua linha e o link para o GitHub, e o Meu
   GitHub; só muda qual é «Este app». O SOBRE de cada app: { este (o repositório), versao(), ic(chave) → o ícone na moldura, fora
   (o ícone do link), icones (os nomes de ícone que mudam aqui), cl (as classes) } */
export const GITHUB = 'https://github.com/CorrerIA-Code';
// a página de cada um, no repositório que tem todos
const appAddress = app => `${GITHUB}/CorrerIA${app === 'correria' ? '' : `/tree/main/apps/${app}`}`;
export const PRODUCTS_LIST = [ // [nome, repositório, ícone, a linha sobre ele], nesta ordem
  ['CronologIA', 'cronologia', 'calendar-days', 'Agenda, remédios, rotinas e recompensas.'],
  ['ResolvIA', 'resolvia', 'list-checks', 'Listas de tarefas com prazos, pontos e repetição.'],
  ['GerencIA', 'gerencia', 'wallet', 'Caixa, contas, cartões, investimentos, metas e benefícios.'],
  ['InventarIA', 'inventaria', 'package', 'Itens, garantias, notas, manuais, consumíveis e bens.'],
  ['EconomIA', 'economia', 'receipt', 'Lista de compras com o melhor preço perto de você.'],
  ['MemorIA', 'memoria', 'book-open', 'Cadernos de anotação que abrem na hora certa.'],
  ['OdisseIA', 'odisseia', 'clapperboard', 'Filmes, séries, jogos e livros, e onde assistir.'],
  ['CorrerIA', 'correria', 'chat', 'Pergunte e peça a qualquer módulo, aqui ou no WhatsApp.'],
];
// o formulário do GitHub já com o que o módulo sabe: qual é, a versão, o aparelho e como está instalado. Ali o GitHub só preenche campo de texto, nunca uma lista de escolha
export function problemUrl() {
  const [name] = PRODUCTS_LIST.find(([, repo]) => repo === ABOUT.este), { device, place } = window.appsDoSite;
  return `${GITHUB}/CorrerIA/issues/new?${new URLSearchParams({ template: 'bug_report.yml', module: name, version: ABOUT.versao(), device: device(), environment: place() })}`;
}
export const ABOUT_WHY = 'Porque eu sou um programador sem tempo: vivo na correria. Então eu uso a IA para rodar tudo isso aqui. Ela escreve, testa e publica; eu dou as ideias e reclamo dos botões tortos.';
export const ABOUT_CL = { marca: 'sb-wm', lista: 'sb-apps', app: 'sb-app', este: 'here', aqui: 'sb-here' };
// o nome com o "IA" na cor de destaque, numa peça só (não quebra)
export const brandName = n => html`<span class="${(ABOUT.cl || ABOUT_CL).marca}">${n.slice(0, -2)}<span>${n.slice(-2)}</span></span>`;
export function aboutApps() {
  const cl = ABOUT.cl || ABOUT_CL, iconList = ABOUT.icones || {};
  return html`<ul class="${cl.lista}" aria-label="Os módulos">${PRODUCTS_LIST.map(([name, repo, iconName, row]) => {
    const thisItem = repo === ABOUT.este;
    return html`<li><a class="${cl.app}${thisItem ? ` ${cl.este}` : ''}" href="${appAddress(repo)}" target="_blank" rel="noopener">${ABOUT.ic(iconList[iconName] || iconName)}
      <span class="mb"><b>${brandName(name)}${thisItem ? html`<em class="${cl.aqui}">Este módulo · v${ABOUT.versao()}</em>` : ''}</b><span>${row}</span></span>${ABOUT.fora}</a></li>`;
  })}</ul>`;
}
/* o que o CHANGELOG.md diz da que está rodando (o release_notes.py) e, numa linha que dobra, das de antes. botao: os atributos do botão
   ({ id, 'data-a' }); todas: as de antes na página mesmo fechadas (o CSS esconde) */
// «**Nome**: o que mudou», com o nome em negrito; um ** sem par sai como veio
export const bold = t => { const p = String(t).split('**'); return p.length % 2 ? p.map((x, i) => (i % 2 ? html`<b>${x}</b>` : x)) : t; };
export const newVersion = v => html`<h3 class="news-v">Versão ${v.versao}</h3><ul class="news-l">${v.itens.map(t => html`<li>${bold(t)}</li>`)}</ul>`;
export function versionsHtml([thisOne, ...before], { aberta: opened = false, botao: button, icone: iconName, seta: arrow = '', todas: everyOne = false }) {
  return html`${newVersion(thisOne)}${!before.length ? '' : html`<div class="grouping news-before${opened ? '' : ' is-closed'}">
      <button type="button" class="grouping-l" ${attrs(button)} tabindex="-1" aria-expanded="${!!opened}">${iconName}<span>Versões anteriores</span>${arrow}</button>
      ${opened || everyOne ? html`<div class="news-old">${before.map(newVersion)}</div>` : ''}</div>`}`;
}
