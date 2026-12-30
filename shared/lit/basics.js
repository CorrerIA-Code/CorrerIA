// As contas miúdas que os três apps em Lit fazem igual: cores, datas, textos, fotos e tempos (sem nada da tela ao abrir).

// The palette of the family: the same 12 colors, in this order and with these names, in every app (the CronologIA's). The Cor do dia goes through
// the 11 without the Grafite.
export const PALETTE = [
  { id: "vermelho", label: "Vermelho", fill: "#FF5A4F", ink: "#C42A1F", claro: "#FF7268" }, // claro: a letra no tema escuro, que se lê também sobre o fundo clarinho da cor
  { id: "coral", label: "Coral", fill: "#FF8A65", ink: "#B23909" },
  { id: "laranja", label: "Laranja", fill: "#FFA23E", ink: "#A34A07" },
  { id: "ouro", label: "Ouro", fill: "#F2C14E", ink: "#8A6100" },
  { id: "verde", label: "Verde", fill: "#8BD45F", ink: "#3F7A17" },
  { id: "menta", label: "Menta", fill: "#4ED3A6", ink: "#0E7A57" },
  { id: "turquesa", label: "Turquesa", fill: "#3CCBDA", ink: "#0B7285" },
  { id: "azul", label: "Azul", fill: "#62B5FF", ink: "#0B67A8" },
  { id: "indigo", label: "Índigo", fill: "#8F9BFF", ink: "#3D4BC2" },
  { id: "lilas", label: "Lilás", fill: "#B99BFF", ink: "#6D3FD6" },
  { id: "rosa", label: "Rosa", fill: "#FF77A9", ink: "#BE185D" },
  { id: "grafite", label: "Grafite", fill: "#B5B9C2", ink: "#4E5560" },
];

export function hexToRgba(hex, alpha) {
  const h = hex.replace("#", "");
  const n = parseInt(h.length === 3 ? h.replace(/./g, (c) => c + c) : h, 16);
  return `rgba(${(n >> 16) & 255}, ${(n >> 8) & 255}, ${n & 255}, ${alpha})`;
}

// ---------- as escolhas em colunas (o CSS)
/**
 * As escolhas de `sel` em n colunas, sem vão no fim. As que sobram na última linha dividem a linha toda, e a que sobra sozinha fica com ela, como o
 * .sc-duas do no-clipping.js. As trilhas são o número que se divide certo por todas as sobras: 2 para duas colunas, 6 para três, 12 para quatro e 60
 * para cinco e para seis.
 */
export function inColumns(sel, n) {
  const trailList = { 1: 1, 2: 2, 3: 6, 4: 12, 5: 60, 6: 60 }[n];
  const ruleList = [`${sel} { grid-template-columns: repeat(${trailList}, minmax(0, 1fr)); }`, `${sel} > .pick { grid-column: span ${trailList / n}; }`];
  for (let k = n - 1; k > 0; k--) {
    const remain = Array.from({ length: k }, (_, j) => `${sel} > .pick:nth-child(${n}n + ${j + 1}):nth-last-child(${k - j})`);
    ruleList.push(`${remain.join(", ")} { grid-column: span ${trailList / k}; }`);
  }
  return ruleList.join(" ");
}

export const pad = (n) => String(n).padStart(2, "0");

export const ymd = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;

export const hm = (d) => `${pad(d.getHours())}:${pad(d.getMinutes())}`;

export function fromYmd(s) {
  const [y, m, d] = s.split("-").map(Number);
  return new Date(y, m - 1, d);
}

// ---------- text ----------

export const fold = (s) =>
  (s || "")
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .toLowerCase();

// Same length as the input, so indexes map back to the original string.
export const foldKeepLength = (s) =>
  Array.from(s || "", (ch) => {
    // an emoji (two code units) stays whole, so the length is kept
    if (ch.length !== 1) return ch;
    const f = ch.normalize("NFD")[0] || ch;
    return f.toLowerCase().length === 1 ? f.toLowerCase() : ch;
  }).join("");

/**
 * O que marcar no texto, [[de, até], …] em ordem: a frase procurada, onde ela está inteira; sem ela, cada palavra (uma de até
 * duas letras, só sozinha: «de» não marca «cidade»).
 */
export function brands(text, q) {
  const hay = foldKeepLength(text);
  const sentence = foldKeepLength(q).replace(/\s+/g, " ").trim();
  const finds = (t) => {
    const out = [];
    for (let at = t ? hay.indexOf(t) : -1; at !== -1; at = hay.indexOf(t, at + t.length)) out.push([at, at + t.length]);
    return out;
  };
  const whole = finds(sentence);
  if (whole.length) return whole;
  const letter = (c) => /[\p{L}\p{N}]/u.test(c || "");
  const out = [];
  for (const [src, until] of sentence.split(" ").flatMap(finds).sort((a, b) => a[0] - b[0])) {
    if (until - src < 3 && (letter(hay[src - 1]) || letter(hay[until]))) continue;
    const before = out[out.length - 1];
    if (before && src < before[1]) before[1] = Math.max(before[1], until);
    else out.push([src, until]);
  }
  return out;
}

export const clip = (s, n = 38) => (s && s.length > n ? s.slice(0, n - 1).trimEnd() + "…" : s || "");

export function greeting(name, now = new Date()) {
  const h = now.getHours();
  const hello = h >= 5 && h < 12 ? "Bom dia" : h >= 12 && h < 18 ? "Boa tarde" : "Boa noite";
  const first = (name || "").trim().split(/\s+/)[0];
  return first ? `${hello}, ${first}` : hello;
}

/** Quanto o aviso de baixo fica: o tempo de ler. */
export const noticeTime = (text, button = false) => Math.min(8000, Math.max(button ? 5000 : 2600, String(text).length * 55));

/** 1.222.0 (como no MemorIA): chama `fn` daqui a `ms`, contando só o tempo em que a tela responde. Devolve como cancelar. */
export function inTime(ms, fn) {
  let t = 0;
  const step = () => {
    if (ms <= 0) return fn();
    t = setTimeout(step, Math.min(200, ms));
    ms -= 200;
  };
  step();
  return () => clearTimeout(t);
}

// ---------- photos ----------

/** Shrink a photo before upload (keeps text readable, saves bandwidth). */
export async function prepareImage(file, max = 1800) {
  const toBase64 = (blob) =>
    new Promise((resolve, reject) => {
      const r = new FileReader();
      r.onload = () => resolve(String(r.result).split(",")[1] || "");
      r.onerror = () => reject(r.error);
      r.readAsDataURL(blob);
    });
  try {
    const bmp = await createImageBitmap(file, { imageOrientation: "from-image" });
    const scale = Math.min(1, max / Math.max(bmp.width, bmp.height));
    const canvas = document.createElement("canvas");
    canvas.width = Math.round(bmp.width * scale);
    canvas.height = Math.round(bmp.height * scale);
    canvas.getContext("2d").drawImage(bmp, 0, 0, canvas.width, canvas.height);
    if (bmp.close) bmp.close();
    const blob = await new Promise((resolve) => canvas.toBlob(resolve, "image/jpeg", 0.86));
    return { mime: "image/jpeg", data: await toBase64(blob), url: URL.createObjectURL(blob), blob };
  } catch {
    return { mime: file.type || "image/jpeg", data: await toBase64(file), url: URL.createObjectURL(file), blob: file };
  }
}

/**
 * 2.153.0 (o mesmo da CronologIA 1.183.0): a altura de dentro da janela de outro app num quadro da mesma origem: a última
 * .sheet (ou .janela-vazia) à vista, no Shadow DOM do app; se ela rola, o scrollHeight; senão, o fim do último filho mais o
 * padding e a borda de baixo. 0 sem como medir (outra origem, nada desenhado).
 */
export function visibleHeight(board) {
  let doc = null;
  try {
    doc = board && board.contentDocument;
  } catch {
    /* outra origem */
  }
  if (!doc || !doc.body) return 0;
  const host = [...doc.body.children].find((x) => x.shadowRoot);
  const sheets = [...(host ? host.shadowRoot : doc).querySelectorAll(".sheet, .janela-vazia")].filter((x) => x.getClientRects().length);
  const s = sheets[sheets.length - 1];
  if (!s) return 0;
  if (s.scrollHeight > s.clientHeight + 1) return s.scrollHeight;
  const r = s.getBoundingClientRect();
  const cs = getComputedStyle(s);
  let background = r.top;
  for (const k of s.children) {
    const b = k.getBoundingClientRect();
    if (b.height) background = Math.max(background, b.bottom);
  }
  return Math.ceil(background - r.top + (parseFloat(cs.paddingBottom) || 0) + (parseFloat(cs.borderBottomWidth) || 0));
}

/** Sem o Home Assistant (no site, com tudo guardado nele), o que depende dele some das Configurações. */
export const hasHA = () => window.appsDoSite.casa().ha;
