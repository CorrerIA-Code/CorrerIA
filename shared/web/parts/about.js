/* O Sobre: os apps da família e as Novidades da versão. */
/* global SOBRE, esc -- de cada app */
/* A mesma página em todos os apps: quem faz (CorrerIA Code), os apps, cada um com a sua linha e o link para o GitHub, e o Meu
   GitHub; só muda qual é «Este app». O SOBRE de cada app: { este (o repositório), versao(), ic(chave) → o ícone na moldura, fora
   (o ícone do link), icones (os nomes de ícone que mudam aqui), cl (as classes) } */
export const GITHUB = 'https://github.com/CorrerIA-Code';
// a página de cada um, no repositório que tem todos
const enderecoDoApp = app => `${GITHUB}/CorrerIA${app === 'correria' ? '' : `/tree/main/apps/${app}`}`;
export const PRODUTOS = [ // [nome, repositório, ícone, a linha sobre ele, o emoji dele no formulário de problema], nesta ordem
  ['CronologIA', 'cronologia', 'calendar-days', 'Agenda, remédios, rotinas e recompensas.', '📅'],
  ['ResolvIA', 'resolvia', 'list-checks', 'Listas de tarefas com prazos, pontos e repetição.', '✅'],
  ['GerencIA', 'gerencia', 'wallet', 'Caixa, contas, cartões, investimentos, metas e benefícios.', '💰'],
  ['InventarIA', 'inventaria', 'package', 'Itens, garantias, notas, manuais, consumíveis e bens.', '🏷️'],
  ['EconomIA', 'economia', 'receipt', 'Lista de compras com o melhor preço perto de você.', '🧾'],
  ['MemorIA', 'memoria', 'book-open', 'Cadernos de anotação que abrem na hora certa.', '📓'],
  ['OdisseIA', 'odisseia', 'clapperboard', 'Filmes, séries, jogos e livros, e onde assistir.', '▶️'],
  ['CorrerIA', 'correria', 'chat', 'Pergunte e peça a qualquer módulo, aqui ou no WhatsApp.', '⚡'],
];
// o formulário do GitHub já aberto com o módulo e a versão: ninguém digita uma versão que não existe
export function problemUrl() {
  const [name, , , , emoji] = PRODUTOS.find(([, repo]) => repo === SOBRE.este);
  return `${GITHUB}/CorrerIA/issues/new?${new URLSearchParams({ template: 'bug_report.yml', module: `${emoji} ${name}`, version: SOBRE.versao() })}`;
}
export const SOBRE_PORQUE = 'Porque eu sou um programador sem tempo: vivo na correria. Então eu uso a IA para rodar tudo isso aqui. Ela escreve, testa e publica; eu dou as ideias e reclamo dos botões tortos.';
export const SOBRE_CL = { marca: 'sb-wm', lista: 'sb-apps', app: 'sb-app', este: 'aqui', aqui: 'sb-aqui' };
// o nome com o "IA" na cor de destaque, numa peça só (não quebra)
export const marcaNome = n => `<span class="${(SOBRE.cl || SOBRE_CL).marca}">${n.slice(0, -2)}<span>${n.slice(-2)}</span></span>`;
export function sobreApps() {
  const cl = SOBRE.cl || SOBRE_CL, icones = SOBRE.icones || {};
  return `<ul class="${cl.lista}" aria-label="Os apps">${PRODUTOS.map(([nome, repo, icone, linha]) => {
    const este = repo === SOBRE.este;
    return `<li><a class="${cl.app}${este ? ` ${cl.este}` : ''}" href="${enderecoDoApp(repo)}" target="_blank" rel="noopener">${SOBRE.ic(icones[icone] || icone)}
      <span class="mb"><b>${marcaNome(nome)}${este ? `<em class="${cl.aqui}">Este app · v${esc(SOBRE.versao())}</em>` : ''}</b><span>${linha}</span></span>${SOBRE.fora}</a></li>`;
  }).join('')}</ul>`;
}
/* o que o CHANGELOG.md diz da que está rodando (o novidades.py) e, numa linha que dobra, das de antes. botao: o data- ou o id do botão; todas: as de
   antes na página mesmo fechadas (o CSS esconde) */
// «**Nome**: o que mudou», com o nome em negrito; um ** sem par sai como veio
export const negrito = t => { const p = esc(t).split('**'); return p.length % 2 ? p.map((x, i) => (i % 2 ? `<b>${x}</b>` : x)).join('') : esc(t); };
export const versaoNova = v => `<h3 class="nov-v">Versão ${esc(v.versao)}</h3><ul class="nov-l">${v.itens.map(t => `<li>${negrito(t)}</li>`).join('')}</ul>`;
export function versoesHtml([esta, ...antes], { aberta = false, botao, icone, seta = '', todas = false }) {
  return versaoNova(esta) + (!antes.length ? '' : `<div class="agrupar nov-antes${aberta ? '' : ' fechado'}">
      <button type="button" class="agrupar-l" ${botao} tabindex="-1" aria-expanded="${!!aberta}">${icone}<span>Versões anteriores</span>${seta}</button>
      ${aberta || todas ? `<div class="nov-velhas">${antes.map(versaoNova).join('')}</div>` : ''}</div>`);
}
