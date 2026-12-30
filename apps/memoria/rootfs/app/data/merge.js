// Juntar o que duas pessoas escreveram na mesma folha: quem mexeu em linhas diferentes não perde nada, e ninguém ganha uma cópia da folha; na mesma
// linha, o juntar não escolhe (null), e a tela guarda as duas versões. O servidor junta ao salvar (store.js, savePage); a tela, a resposta dele com
// o que foi escrito enquanto ela vinha (frontend/src/core/save.js).
import { checkOf } from "../helpers/writing.js";

/** Linhas de um lado × linhas do outro a comparar: acima disto, o pedaço do meio conta como uma mudança só. */
const CEILING = 1000000;

/** O começo (o recuo e a caixa) e o texto de uma linha. */
function body(row) {
  const c = checkOf(row);
  return c ? [row.slice(0, c.len), row.slice(c.len)] : ["", row];
}

/** Uma linha sem nada escrito (vazia, só a caixa ou só o traço da lista). */
const blank = (row) => !body(row)[1].replace(/^[\s•\-–*]+/, "").trim();

/** Quanto uma linha é a outra corrigida ou aumentada (0 a 1): as letras iguais no começo e no fim, sobre a menor das duas. */
function similar(a, b) {
  const [x, y] = [body(a)[1], body(b)[1]];
  const n = Math.min(x.length, y.length);
  if (!n) return 0;
  let i = 0;
  while (i < n && x[i] === y[i]) i++;
  let j = 0;
  while (j < n - i && x[x.length - 1 - j] === y[y.length - 1 - j]) j++;
  return (i + j) / n;
}
const isTheSame = (a, b) => similar(a, b) > 0.5;

/**
 * O que mudou de `a` para `b` (listas de linhas), em ordem: [[de, ate, novas]], as linhas de..ate de `a` viraram `novas`
 * (de = ate: linhas novas naquele ponto). Uma mudança por linha sempre que dá: duas caixas vizinhas são duas mudanças.
 */
function changes(a, b) {
  const out = [];
  const put = (src, until, newList) => {
    const q = until - src;
    if (!q && !newList.length) return;
    if (q && (newList.length === q || !newList.length)) {
      for (let k = 0; k < q; k++) if (a[src + k] !== newList[k]) out.push([src + k, src + k + 1, newList.slice(k, k + 1)]);
      return;
    }
    // uma linha que mudou e ganhou outras em volta: a mudança é nela, e as outras são linhas novas
    let k = -1;
    if (q === 1) newList.forEach((l, i) => isTheSame(a[src], l) && (k < 0 || similar(a[src], l) > similar(a[src], newList[k])) && (k = i));
    if (k < 0) return out.push([src, until, newList]);
    if (k) out.push([src, src, newList.slice(0, k)]);
    out.push([src, until, [newList[k]]]);
    if (k + 1 < newList.length) out.push([until, until, newList.slice(k + 1)]);
  };
  let ini = 0;
  let fa = a.length;
  let fb = b.length;
  while (ini < fa && ini < fb && a[ini] === b[ini]) ini++;
  while (fa > ini && fb > ini && a[fa - 1] === b[fb - 1]) (fa--, fb--);
  const n = fa - ini;
  const m = fb - ini;
  if (!n || !m || n * m > CEILING) {
    put(ini, fa, b.slice(ini, fb));
    return out;
  }
  // a maior sequência de linhas iguais dos dois lados, contada do fim para o começo
  const w = m + 1;
  const t = new Uint16Array((n + 1) * w);
  for (let i = n - 1; i >= 0; i--)
    for (let j = m - 1; j >= 0; j--) t[i * w + j] = a[ini + i] === b[ini + j] ? t[(i + 1) * w + j + 1] + 1 : Math.max(t[(i + 1) * w + j], t[i * w + j + 1]);
  let i = 0, j = 0, di = 0, dj = 0;
  while (i < n && j < m) {
    if (a[ini + i] === b[ini + j]) {
      if (i > di || j > dj) put(ini + di, ini + i, b.slice(ini + dj, ini + j));
      di = ++i;
      dj = ++j;
    } else if (t[(i + 1) * w + j] >= t[i * w + j + 1]) i++;
    else j++;
  }
  put(ini + di, fa, b.slice(ini + dj, fb));
  return out;
}

/** As linhas novas dos dois no mesmo ponto: primeiro as de quem já salvou, depois as daqui; uma linha igual nas duas, uma vez. */
function bothsOnes(dele, myOne) {
  const out = [];
  let myList = [];
  let p = 0;
  const equalUntil = (q) => {
    if (p >= q) return;
    out.push(...myList, ...dele.slice(p, q));
    myList = [];
    p = q;
  };
  for (const [src, until, newList] of changes(dele, myOne)) {
    equalUntil(src);
    out.push(...dele.slice(src, until));
    p = until;
    myList.push(...newList);
  }
  equalUntil(dele.length);
  return [...out, ...myList];
}

/** A linha `l` mudada pelos dois: só a caixa de um lado e só o texto do outro cabem juntos; dois textos, não (null). */
function oneRow(l, myOne, dele) {
  const [, cl] = body(l);
  const [pm, cm] = body(myOne);
  const [pd, cd] = body(dele);
  if (cm === cl && (cd === cl || isTheSame(l, dele))) return pm + cd;
  if (cd === cl && isTheSame(l, myOne)) return pd + cm;
  return null;
}

/** As duas mudanças no mesmo lugar: as linhas que ficam, ou null (a mesma linha, cada um com um texto). */
function bothOfThem(a, [src, until, myOne], [src2, until2, dele]) {
  if (src !== src2 || until !== until2) return null;
  // linhas novas no mesmo ponto, ou a mesma linha em branco preenchida pelos dois: ficam todas
  if (src === until || (until - src === 1 && blank(a[src]))) return bothsOnes(dele, myOne);
  if (myOne.length === dele.length && myOne.every((l, i) => l === dele[i])) return myOne;
  if (myOne.length === 1 && dele.length === 1) {
    const l = oneRow(a[src], myOne[0], dele[0]);
    return l == null ? null : [l];
  }
  // um tirou a linha e o outro só marcou a caixa dela: ela sai
  const so = !myOne.length ? dele : !dele.length ? myOne : [];
  return so.length === 1 && body(so[0])[1] === body(a[src])[1] ? [] : null;
}

/**
 * Os dois textos juntos: `antes` é o texto de onde os dois partiram; `meu` e `dele`, o que cada um deixou. null quando os dois
 * mudaram a mesma linha.
 */
export function doMerge(before, myOne, dele) {
  if (myOne === dele || before === dele) return myOne;
  if (before === myOne) return dele;
  const a = before.split("\n");
  const X = changes(a, myOne.split("\n"));
  const Y = changes(a, dele.split("\n"));
  const onlyNew = (d) => d[0] === d[1];
  const out = [];
  let p = 0, i = 0, j = 0;
  const copyUpTo = (q) => {
    while (p < q) out.push(a[p++]);
  };
  while (i < X.length || j < Y.length) {
    const x = X[i];
    const y = Y[j];
    if (x && y && (onlyNew(x) && onlyNew(y) ? x[0] === y[0] : x[0] < y[1] && y[0] < x[1])) {
      const theyStay = bothOfThem(a, x, y);
      if (!theyStay) return null;
      copyUpTo(x[0]);
      out.push(...theyStay);
      p = x[1];
      i++;
      j++;
      continue;
    }
    const z = !y || (x && (x[0] < y[0] || (x[0] === y[0] && x[1] < y[1]))) ? X[i++] : Y[j++];
    copyUpTo(z[0]);
    out.push(...z[2]);
    p = z[1];
  }
  copyUpTo(a.length);
  return out.join("\n");
}

/**
 * Onde fica em `depois` o cursor que estava na letra `pos` de `antes`: na mesma linha, que pode ter mudado de lugar, e depois da
 * mesma letra (o texto chegou de outro aparelho com a pessoa escrevendo).
 */
export function moveCursor(before, after, pos) {
  const a = before.split("\n");
  const b = after.split("\n");
  let row = 0;
  let col = Math.max(0, Math.min(pos, before.length));
  while (col > a[row].length) col -= a[row++].length + 1;
  let to = row;
  for (const [src, until, newList] of changes(a, b)) {
    if (src > row) break;
    if (until <= row) {
      to += newList.length - (until - src);
      continue;
    }
    // a linha do cursor saiu (ele vai para o começo da que ficou no lugar) ou mudou
    if (!newList.length) {
      col = 0;
      break;
    }
    const k = Math.min(row - src, newList.length - 1);
    to += k - (row - src);
    const afterCursor = a[row].slice(col);
    if (!newList[k].startsWith(a[row].slice(0, col)) && newList[k].endsWith(afterCursor)) col = newList[k].length - afterCursor.length;
    break;
  }
  if (to >= b.length) return after.length;
  let ini = 0;
  for (let k = 0; k < to; k++) ini += b[k].length + 1;
  return ini + Math.min(col, b[to].length);
}
