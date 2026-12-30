/* Ler um código de barras numa imagem, sem o leitor do navegador. */
/* O EAN-13 (e o UPC-A) e o EAN-8: linhas que atravessam a imagem (deitadas e em pé, nos dois sentidos), as larguras das barras e o
   dígito do fim; vale o número que duas linhas leem igual. tipos: [13, 8] ou só um; lados: os tamanhos em que a imagem é lida */
export const EAN_L = ['3211', '2221', '2122', '1411', '1132', '1231', '1114', '1312', '1213', '3112'].map(x => x.split('').map(Number));
export const EAN_G = EAN_L.map(p => p.slice().reverse());
export const EAN_FIRST = ['LLLLLL', 'LLGLGG', 'LLGGLG', 'LLGGGL', 'LGLLGG', 'LGGLLG', 'LGGGLL', 'LGLGLG', 'LGLGGL', 'LGGLGL'];
export function validEan(e) {
  if (!/^(\d{8}|\d{13}|\d{14})$/.test(e || '')) return false;
  const d = e.split('').map(Number), end = d.pop(), s = d.reverse().reduce((t, x, k) => t + x * (k % 2 ? 1 : 3), 0);
  return (10 - s % 10) % 10 === end;
}
export function decodeEAN(img, { lados: sides = [1100, 640, 2200], tipos: kinds = [13, 8] } = {}) {
  const voteList = {}, wid = img.naturalWidth || img.width, alt = img.naturalHeight || img.height;
  let readData = null;
  for (const side of sides) {  // o tamanho médio primeiro; o grande pega o código pequeno na foto
    if (readData) break;
    const fat = Math.min(1, side / Math.max(wid, alt)), W = Math.max(1, Math.round(wid * fat)), H = Math.max(1, Math.round(alt * fat));
    const cv = document.createElement('canvas');
    cv.width = W;
    cv.height = H;
    const cx = cv.getContext('2d');
    cx.drawImage(img, 0, 0, W, H);
    const px = cx.getImageData(0, 0, W, H).data, gray = new Float32Array(W * H);
    for (let i = 0, j = 0; i < gray.length; i++, j += 4) gray[i] = 0.299 * px[j] + 0.587 * px[j + 1] + 0.114 * px[j + 2];
    for (let f = 0.2; f <= 0.81; f += 0.04) {
      const y = Math.round(H * f), x = Math.round(W * f), lin = new Float32Array(W), col = new Float32Array(H);
      for (let k = 0; k < W; k++) lin[k] = (gray[Math.max(0, y - 1) * W + k] + gray[y * W + k] + gray[Math.min(H - 1, y + 1) * W + k]) / 3;
      for (let k = 0; k < H; k++) col[k] = (gray[k * W + Math.max(0, x - 1)] + gray[k * W + x] + gray[k * W + Math.min(W - 1, x + 1)]) / 3;
      for (const v of [lin, col]) {
        const c = eanRow(v, kinds) || eanRow(Array.from(v).reverse(), kinds);
        if (c) voteList[c] = (voteList[c] || 0) + 1;
      }
    }
    readData = Object.keys(voteList).find(c => voteList[c] >= 2) || null;
  }
  const codes = Object.keys(voteList).sort((a, b) => voteList[b] - voteList[a]);
  // uma linha só pode ser acaso do dígito do fim: vale se nenhuma outra leitura discorda
  return codes.length && (voteList[codes[0]] >= 2 || codes.length === 1) ? codes[0] : null;
}
export function eanRow(v, kinds) {
  const n = v.length, w = Math.max(8, Math.round(n / 14)), sv = new Float32Array(n), bar = new Uint8Array(n);
  for (let i = 0; i < n; i++) sv[i] = (v[Math.max(0, i - 1)] + v[i] + v[Math.min(n - 1, i + 1)]) / 3;
  for (let i = 0; i < n; i++) {  // o limiar de cada ponto: o meio entre o mais claro e o mais escuro em volta
    let mn = 255, mx = 0;
    for (let j = Math.max(0, i - w); j <= Math.min(n - 1, i + w); j += 2) { mn = Math.min(mn, sv[j]); mx = Math.max(mx, sv[j]); }
    bar[i] = mx - mn > 35 && sv[i] < (mn + mx) / 2 ? 1 : 0;
  }
  const r = [], color = [];
  let ini = 0;
  for (let i = 1; i <= n; i++) if (i === n || bar[i] !== bar[i - 1]) { r.push(i - ini); color.push(bar[ini]); ini = i; }
  for (let s = 1; s < r.length; s++) if (color[s]) for (const t of kinds) {
    const c = s + (t === 13 ? 59 : 43) <= r.length && eanRuns(r, s, t);
    if (c) return c;
  }
  return null;
}
export function eanRuns(r, s, kind) {
  const m = (r[s] + r[s + 1] + r[s + 2]) / 3;
  const stashes = (i, k) => r.slice(i, i + k).every(x => x / m >= 0.4 && x / m <= 2.2);
  if (!stashes(s, 3) || r[s - 1] < 2.5 * m) return null;
  const half = kind === 13 ? 6 : 4;
  let dig = '', pair = '', i = s + 3;
  const digit = tabs => {
    const t = r[i] + r[i + 1] + r[i + 2] + r[i + 3];
    if (t < 4.5 * m || t > 10.5 * m) return null;
    let best = null;
    tabs.forEach((tab, k) => tab.forEach((p, d) => {
      const e = p.reduce((s2, x, q) => s2 + Math.abs(r[i + q] * 7 / t - x), 0);
      if (!best || e < best[2]) best = [d, k, e];
    }));
    return best[2] <= 1.6 ? best : null;
  };
  for (let k = 0; k < half; k++, i += 4) { const a = digit(kind === 13 ? [EAN_L, EAN_G] : [EAN_L]); if (!a) return null; dig += a[0]; pair += a[1] ? 'G' : 'L'; }
  if (!stashes(i, 5)) return null;
  i += 5;
  for (let k = 0; k < half; k++, i += 4) { const b = digit([EAN_L]); if (!b) return null; dig += b[0]; }
  if (!stashes(i, 3)) return null;
  if (kind === 13) {  // o primeiro número não tem barras: é o desenho dos seis da esquerda
    const p0 = EAN_FIRST.indexOf(pair);
    if (p0 < 0) return null;
    dig = p0 + dig;
  }
  return validEan(dig) ? dig : null;
}
