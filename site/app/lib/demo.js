// A casa demo: com o nome demo e a senha 1234, a pessoa abre outros 8 apps, só com dados inventados: páginas prontas (demo/build.py), sem
// servidor atrás delas e sem ligação com o Home Assistant nem com os apps da casa. A senha é conhecida de todos: o que protege a casa de
// verdade é a separação, nunca a senha.
import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";

export const DEMO = { nome: "demo", senha: "1234" };
export const DEMO_DAYS = 1;
/** As sessões abertas ao mesmo tempo: passou disso, sai a mais antiga. */
export const DEMO_MAX = 200;
const IS_VALID = DEMO_DAYS * 24 * 60 * 60 * 1000;
const KINDS = { ".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8", ".json": "application/json; charset=utf-8", ".svg": "image/svg+xml",
  ".png": "image/png", ".jpg": "image/jpeg", ".woff": "font/woff", ".woff2": "font/woff2" };

/** As páginas prontas trazem o código nelas mesmas; e nada sai delas, nem por engano. */
export const DEMO_CSP = "default-src 'self' 'unsafe-inline' data: blob:; connect-src 'self' data: blob:; object-src 'none'; form-action 'none'; base-uri 'self'; frame-ancestors 'self'";

export class Demo {
  /** apps: os da casa inventada (montar com demo: true). pasta: onde estão as páginas prontas. As sessões ficam só na memória. */
  constructor({ apps, pasta: folder = "", agora: now = () => Date.now() }) {
    this.apps = apps;
    this.pasta = folder;
    this.agora = now;
    this.sessoes = new Map(); // a chave do cookie → {id, desde}
  }

  /** As páginas vieram com esta instalação? */
  static veio(folder) {
    return fs.existsSync(path.join(folder, "apps", "correria", "index.html"));
  }

  /** O arquivo de um app da casa inventada, {tipo, corpo}, ou null. */
  arquivo(app, filePath) {
    const name = decodeURIComponent(filePath).replace(/\/$/, "/index.html"), root = path.join(this.pasta, "apps", app.id), src = path.join(root, name), kind = KINDS[path.extname(name)];
    if (!kind || !src.startsWith(root + path.sep)) return null;
    try {
      return { tipo: kind, corpo: fs.readFileSync(src) };
    } catch {
      return null; // o que a página procura e a demonstração não tem
    }
  }

  /** A sessão nova (o que vai no cookie), ou null quando não é o nome e a senha do demo. */
  entrar(name, password) {
    if (String(name || "").trim().toLowerCase() !== DEMO.nome || String(password || "") !== DEMO.senha) return null;
    const key = `demo.${crypto.randomBytes(32).toString("base64url")}`;
    while (this.sessoes.size >= DEMO_MAX) this.sessoes.delete(this.sessoes.keys().next().value);
    this.sessoes.set(key, { id: `demo-${crypto.randomBytes(6).toString("hex")}`, desde: this.agora() });
    return key;
  }

  /** Quem está na tela, na casa demo: a Ana, que administra a casa inventada; null sem a sessão. */
  sessao(key) {
    const s = this.sessoes.get(key);
    if (!s) return null;
    if (s.desde + IS_VALID < this.agora()) {
      this.sessoes.delete(key);
      return null;
    }
    return { id: s.id, login: "u-ana", nome: "Ana", admin: true, demo: true };
  }

  sair(id) {
    for (const [key, s] of this.sessoes) if (s.id === id) this.sessoes.delete(key);
  }

  alive() {
    return [...this.sessoes.values()].map((s) => s.id);
  }
}
