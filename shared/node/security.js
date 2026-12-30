// A Content-Security-Policy das páginas, igual nos apps em Node (tools/iguais.py confere as cópias; nos apps em
// Python, o security.py faz a mesma conta). Só os scripts do próprio app rodam: um <script> escrito dentro da página e
// um onclick="..." entram pelo hash do texto deles, calculado aqui a cada página; um script que alguém conseguisse pôr na
// página não tem o hash e não roda.
import { createHash } from "node:crypto";

const SCRIPT = /<script\b([^>]*)>([\s\S]*?)<\/script[^>]*>/gi;
const SRC = /\bsrc\s*=/i;
const KIND = /\btype\s*=\s*["']?([^"'\s>]+)/i;
const WHEEL = new Set(["text/javascript", "application/javascript", "module"]);
const ATTRIBUTE = /\son[a-z]+\s*=\s*(?:"([^"]*)"|'([^']*)')/gi;
const NAMES = { amp: "&", lt: "<", gt: ">", quot: '"', apos: "'", nbsp: " " };

/** O texto do atributo como o navegador lê: as entidades (&amp;, &#39;, &#x27;) viram a letra. */
export function undo(s) {
  return s.replace(/&(#x[0-9a-f]+|#[0-9]+|[a-z]+);/gi, (m, e) => {
    if (e[0] === "#") {
      const n = e[1] === "x" || e[1] === "X" ? parseInt(e.slice(2), 16) : parseInt(e.slice(1), 10);
      return n > 0 && n <= 0x10ffff ? String.fromCodePoint(n) : m;
    }
    return NAMES[e.toLowerCase()] ?? m;
  });
}

// O navegador lê a página com as quebras de linha em \n (o \r\n de um arquivo do Windows também)
const hash = (t) => "'sha256-" + createHash("sha256").update(t.replace(/\r\n?/g, "\n"), "utf8").digest("base64") + "'";

const stored = new Map();
function hashes(body) {
  if (stored.has(body)) return stored.get(body);
  const scripts = new Set();
  const attributes = new Set();
  for (const m of body.matchAll(SCRIPT)) {
    const kind = KIND.exec(m[1]);
    if (SRC.test(m[1]) || (kind && !WHEEL.has(kind[1].toLowerCase()))) continue;
    scripts.add(hash(m[2]));
  }
  for (const m of body.matchAll(ATTRIBUTE)) attributes.add(hash(undo(m[1] ?? m[2])));
  const r = [[...scripts], [...attributes]];
  stored.set(body, r);
  if (stored.size > 8) stored.delete(stored.keys().next().value);
  return r;
}

/** A política da página `corpo` (texto ou Buffer). `img` e `connect` somam origens (o WebSocket: "ws: wss:"). */
export function csp(body = "", { img = "", connect = "" } = {}) {
  const [scripts, attributes] = hashes(Buffer.isBuffer(body) ? body.toString("utf8") : String(body || ""));
  const scriptSrc = ["'self'", ...scripts, ...(attributes.length ? ["'unsafe-hashes'", ...attributes] : [])].join(" ");
  return `default-src 'self'; script-src ${scriptSrc}; style-src 'self' 'unsafe-inline'; ` +
    `img-src 'self' blob: data:${img ? " " + img : ""}; font-src 'self' data:; media-src 'self' blob:; ` +
    `connect-src 'self' blob: data:${connect ? " " + connect : ""}; frame-ancestors 'self'; ` +
    "object-src 'none'; base-uri 'none'; form-action 'self'";
}
