/* Ler um código de barras numa imagem, sem o leitor do navegador. */
/* O EAN-13 (e o UPC-A) e o EAN-8: linhas que atravessam a imagem (deitadas e em pé, nos dois sentidos), as larguras das barras e o
   dígito do fim; vale o número que duas linhas leem igual. tipos: [13, 8] ou só um; lados: os tamanhos em que a imagem é lida */
export const EAN_L = ['3211', '2221', '2122', '1411', '1132', '1231', '1114', '1312', '1213', '3112'].map(x => x.split('').map(Number));
export const EAN_G = EAN_L.map(p => p.slice().reverse());
export const EAN_PRIMEIRO = ['LLLLLL', 'LLGLGG', 'LLGGLG', 'LLGGGL', 'LGLLGG', 'LGGLLG', 'LGGGLL', 'LGLGLG', 'LGLGGL', 'LGGLGL'];
export function eanValido(e) {
  if (!/^(\d{8}|\d{13}|\d{14})$/.test(e || '')) return false;
  const d = e.split('').map(Number), fim = d.pop(), s = d.reverse().reduce((t, x, k) => t + x * (k % 2 ? 1 : 3), 0);
  return (10 - s % 10) % 10 === fim;
}
export function decodificaEAN(img, { lados = [1100, 640, 2200], tipos = [13, 8] } = {}) {
  const votos = {}, larg = img.naturalWidth || img.width, alt = img.naturalHeight || img.height;
  let lido = null;
  for (const lado of lados) {  // o tamanho médio primeiro; o grande pega o código pequeno na foto
    if (lido) break;
    const fat = Math.min(1, lado / Math.max(larg, alt)), W = Math.max(1, Math.round(larg * fat)), H = Math.max(1, Math.round(alt * fat));
    const cv = document.createElement('canvas');
    cv.width = W;
    cv.height = H;
    const cx = cv.getContext('2d');
    cx.drawImage(img, 0, 0, W, H);
    const px = cx.getImageData(0, 0, W, H).data, cinza = new Float32Array(W * H);
    for (let i = 0, j = 0; i < cinza.length; i++, j += 4) cinza[i] = 0.299 * px[j] + 0.587 * px[j + 1] + 0.114 * px[j + 2];
    for (let f = 0.2; f <= 0.81; f += 0.04) {
      const y = Math.round(H * f), x = Math.round(W * f), lin = new Float32Array(W), col = new Float32Array(H);
      for (let k = 0; k < W; k++) lin[k] = (cinza[Math.max(0, y - 1) * W + k] + cinza[y * W + k] + cinza[Math.min(H - 1, y + 1) * W + k]) / 3;
      for (let k = 0; k < H; k++) col[k] = (cinza[k * W + Math.max(0, x - 1)] + cinza[k * W + x] + cinza[k * W + Math.min(W - 1, x + 1)]) / 3;
      for (const v of [lin, col]) {
        const c = linhaEAN(v, tipos) || linhaEAN(Array.from(v).reverse(), tipos);
        if (c) votos[c] = (votos[c] || 0) + 1;
      }
    }
    lido = Object.keys(votos).find(c => votos[c] >= 2) || null;
  }
  const cods = Object.keys(votos).sort((a, b) => votos[b] - votos[a]);
  // uma linha só pode ser acaso do dígito do fim: vale se nenhuma outra leitura discorda
  return cods.length && (votos[cods[0]] >= 2 || cods.length === 1) ? cods[0] : null;
}
export function linhaEAN(v, tipos) {
  const n = v.length, w = Math.max(8, Math.round(n / 14)), sv = new Float32Array(n), bar = new Uint8Array(n);
  for (let i = 0; i < n; i++) sv[i] = (v[Math.max(0, i - 1)] + v[i] + v[Math.min(n - 1, i + 1)]) / 3;
  for (let i = 0; i < n; i++) {  // o limiar de cada ponto: o meio entre o mais claro e o mais escuro em volta
    let mn = 255, mx = 0;
    for (let j = Math.max(0, i - w); j <= Math.min(n - 1, i + w); j += 2) { mn = Math.min(mn, sv[j]); mx = Math.max(mx, sv[j]); }
    bar[i] = mx - mn > 35 && sv[i] < (mn + mx) / 2 ? 1 : 0;
  }
  const r = [], cor = [];
  let ini = 0;
  for (let i = 1; i <= n; i++) if (i === n || bar[i] !== bar[i - 1]) { r.push(i - ini); cor.push(bar[ini]); ini = i; }
  for (let s = 1; s < r.length; s++) if (cor[s]) for (const t of tipos) {
    const c = s + (t === 13 ? 59 : 43) <= r.length && eanCorridas(r, s, t);
    if (c) return c;
  }
  return null;
}
export function eanCorridas(r, s, tipo) {
  const m = (r[s] + r[s + 1] + r[s + 2]) / 3;
  const guarda = (i, k) => r.slice(i, i + k).every(x => x / m >= 0.4 && x / m <= 2.2);
  if (!guarda(s, 3) || r[s - 1] < 2.5 * m) return null;
  const metade = tipo === 13 ? 6 : 4;
  let dig = '', par = '', i = s + 3;
  const digito = tabs => {
    const t = r[i] + r[i + 1] + r[i + 2] + r[i + 3];
    if (t < 4.5 * m || t > 10.5 * m) return null;
    let melhor = null;
    tabs.forEach((tab, k) => tab.forEach((p, d) => {
      const e = p.reduce((s2, x, q) => s2 + Math.abs(r[i + q] * 7 / t - x), 0);
      if (!melhor || e < melhor[2]) melhor = [d, k, e];
    }));
    return melhor[2] <= 1.6 ? melhor : null;
  };
  for (let k = 0; k < metade; k++, i += 4) { const a = digito(tipo === 13 ? [EAN_L, EAN_G] : [EAN_L]); if (!a) return null; dig += a[0]; par += a[1] ? 'G' : 'L'; }
  if (!guarda(i, 5)) return null;
  i += 5;
  for (let k = 0; k < metade; k++, i += 4) { const b = digito([EAN_L]); if (!b) return null; dig += b[0]; }
  if (!guarda(i, 3)) return null;
  if (tipo === 13) {  // o primeiro número não tem barras: é o desenho dos seis da esquerda
    const p0 = EAN_PRIMEIRO.indexOf(par);
    if (p0 < 0) return null;
    dig = p0 + dig;
  }
  return eanValido(dig) ? dig : null;
}
