// A coluna do tempo da Tela cheia (o Acontecendo agora, o A seguir, o Depois e o placar) em linhas inteiras, na ordem do que importa. O repartir faz
// a conta, sem a tela; o measureColumn lê as alturas; o tidyColumn escreve o resultado (o --wall-max de cada lista, o data-measure da coluna e o
// data-tight do placar). Quem chama é o _scoreboardFits do wall-panel.js, depois de cada desenho.

/** As linhas do Depois que vêm antes do placar grande (o da 1.183.3); sem lugar para elas, o placar fica mais baixo. */
export const AFTER_BEFORE = 3;

/**
 * livre: a altura da coluna sem o que é fixo e sem os espaços. agora, seguir e depois: {cab, linhas} (a altura do cartão sem
 * as linhas, e a de cada linha, em ordem) ou null. placar: {grande, baixo} ou null. A ordem: a primeira linha do agora e do a
 * seguir (sempre), o resto do agora, três linhas do depois, o resto do a seguir, o placar grande, o resto do depois. Uma lista
 * só ganha uma linha que cabe inteira. Devolve {agora, seguir, depois, grande}: a altura de cada cartão, null com todas as
 * linhas à vista.
 */
export function distribute({ livre: free, agora: now = null, seguir: follow = null, depois: after = null, placar: scoreboard = null }) {
  const allLists = { agora: now, seguir: follow, depois: after };
  const n = { agora: 0, seguir: 0, depois: 0 };
  let remains = free - (scoreboard ? scoreboard.baixo : 0);
  for (const l of Object.values(allLists)) if (l) remains -= l.cab;
  const more = (k, until, always = false) => {
    const rows = allLists[k] ? allLists[k].linhas : [];
    const end = Math.min(until, rows.length);
    while (n[k] < end && (always || rows[n[k]] <= remains)) remains -= rows[n[k]++];
    return n[k] >= end;
  };
  more("agora", 1, true);
  more("seguir", 1, true);
  const everything = [more("agora", Infinity), more("depois", AFTER_BEFORE), more("seguir", Infinity)].every(Boolean);
  const big = Boolean(scoreboard) && everything && scoreboard.grande - scoreboard.baixo <= remains;
  if (big) remains -= scoreboard.grande - scoreboard.baixo;
  more("depois", Infinity);
  const height = (k) => {
    const l = allLists[k];
    return !l || n[k] >= l.linhas.length ? null : l.cab + l.linhas.slice(0, n[k]).reduce((a, h) => a + h, 0);
  };
  return { agora: height("agora"), seguir: height("seguir"), depois: height("depois"), grande: big };
}

const num = (v) => parseFloat(v) || 0;
const has = (x, c) => x.classList.contains(c);

/**
 * As alturas das linhas de uma lista: um traço com nome (.wall-sep) vai junto da linha de baixo; o .wall-now-head fica fora. De um
 * fim ao outro, e não a altura de cada uma: elas são quebradas (50,75 px), e o erro de arredondar não pode se somar.
 */
function rowsOf(itemList, style) {
  const out = [];
  let end = null;
  for (const x of itemList.children) {
    if (!x.offsetHeight || has(x, "wall-now-head")) continue;
    if (end == null) end = x.offsetTop - num(style(x).marginTop);
    if (has(x, "wall-sep")) continue;
    const until = x.offsetTop + x.offsetHeight;
    out.push(until - end);
    end = until;
  }
  return out;
}

/** O nome da lista de um cartão da coluna e onde ficam as linhas dele; um cartão fechado não é lista. */
const listOf = (c) =>
  has(c, "folded") ? null : has(c, "wall-now") ? ["agora", ".wall-now-body"] : has(c, "wall-later") ? ["depois", ".wall-tl"] : has(c, "hero-ev") && has(c, "many") ? ["seguir", ".tk-list"] : null;

/**
 * O que a coluna tem agora, sem o placar (o de quem chama): {listas: {agora, seguir, depois}: {el, cab, linhas}, livre}. Um
 * cartão que encolhe (a folha, a Conversa) conta com a altura mínima; com listar false, as listas também.
 */
export function measureColumn(col, scoreboard, style, listItems = true) {
  const allLists = { agora: null, seguir: null, depois: null };
  let free = col.clientHeight;
  for (const c of col.children) {
    if (c === scoreboard) continue;
    const cs = style(c);
    if (cs.display === "none") continue;
    free -= num(cs.marginBottom);
    const q = listItems ? listOf(c) : null;
    const itemList = q && c.querySelector(q[1]);
    if (itemList) {
      const rows = rowsOf(itemList, style);
      // a altura do cartão inteiro, também quando a lista dele está cortada (é ela que rola)
      const integer = c.offsetHeight - itemList.offsetHeight + itemList.scrollHeight;
      allLists[q[0]] = { el: c, linhas: rows, cab: integer - rows.reduce((a, h) => a + h, 0) };
    } else free -= num(cs.flexShrink) > 0 && num(cs.minHeight) > 0 ? num(cs.minHeight) : c.offsetHeight;
  }
  return { listas: allLists, livre: free };
}

/** As alturas quebradas das linhas somadas: uma folga, para o último cartão não passar da coluna. */
const SLACK = 2;

/**
 * Arruma uma coluna da Tela cheia: as listas em linhas inteiras e o placar completo (só na coluna do tempo) grande ou mais
 * baixo. Com as Tarefas do dia na mesma coluna (os blocos do CorrerIA), as listas dividem o lugar pelo CSS, como antes.
 * Empilhadas (a tela estreita, em que a página rola), nada tem altura para repartir.
 */
export function tidyColumn(col, style) {
  const children = [...col.children];
  const pl = has(col, "wall-time") ? children.find((c) => c.id === "placar-agora" && !has(c, "is-compact") && !has(c, "folded")) : null;
  const side = style(col).overflowY === "hidden";
  const listItems = side && !children.some((c) => has(c, "wall-tasks") && !has(c, "folded"));
  col.toggleAttribute("data-measure", listItems); // o CSS da coluna medida já vale na hora de medir
  if (!side) {
    if (pl) pl.toggleAttribute("data-tight", false);
    return;
  }
  const { listas: allLists, livre: free } = measureColumn(col, pl, style, listItems);
  let scoreboard = null;
  let fits = true;
  if (pl) {
    const topEdge = (low) => (pl.toggleAttribute("data-tight", low), pl.offsetHeight);
    scoreboard = { baixo: topEdge(true), grande: topEdge(false) };
    fits = pl.scrollHeight <= pl.clientHeight + 1;
  }
  const r = distribute({ livre: free - SLACK, ...allLists, placar: scoreboard });
  // com a altura que a pessoa escolheu na divisória, vale o que cabe nela
  if (pl) pl.toggleAttribute("data-tight", has(col, "upper") ? !fits : !r.grande);
  for (const [k, l] of Object.entries(allLists)) {
    if (!l) continue;
    if (r[k] == null) l.el.style.removeProperty("--wall-max");
    else l.el.style.setProperty("--wall-max", `${r[k]}px`);
  }
  col.toggleAttribute("data-measure", Object.values(allLists).some(Boolean));
}
