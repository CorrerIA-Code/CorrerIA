// Quem entra no site: a senha de cada pessoa, os convites e os aparelhos conectados. Cada pessoa é um login do Home Assistant (o id
// dele vai nos pedidos aos apps, como o Home Assistant faz). As senhas ficam só em resumo (scrypt); os convites e as sessões, só pelo
// sha256: quem ler o arquivo não entra.
import crypto from "node:crypto";
import fs from "node:fs";
import net from "node:net";
import path from "node:path";
import { promisify } from "node:util";
import { NAME } from "./text-sizes.js";

const scrypt = promisify(crypto.scrypt);
/** O custo de cada senha (o que a OWASP recomenda). O p vai junto com a senha guardada: uma de antes (p 1) é refeita quando a pessoa entra. */
const P = 3, cost = (p = 1) => ({ N: 2 ** 15, r: 8, p, maxmem: 64 * 1024 * 1024 });
const DAY = 24 * 60 * 60 * 1000;
export const SESSION_DAYS = 90;
export const INVITATION_DAYS = 2;
export const PASSWORD_MIN = 10;
/** As senhas erradas antes de esperar: do mesmo nome na mesma rede; de uma rede, com qualquer nome; e de um nome, somando todas as redes. O último é
 *  alto: com um limite baixo, quem está longe deixaria a pessoa para fora só de errar o nome dela. */
export const ATTEMPTS = 5;
export const FROM_NETWORK = 20;
export const OF_NAME = 200;
export const WAITING = 15 * 60 * 1000;
export const CODE_MIN = 5; // o código que o celular da pessoa entrega ao relógio dela

const summary = (t) => crypto.createHash("sha256").update(String(t)).digest("hex");
const newItem = () => crypto.randomBytes(32).toString("base64url");
const fold = (t) => String(t || "").normalize("NFKD").replace(/\p{M}/gu, "").trim().toLowerCase();
const newId = () => crypto.randomBytes(16).toString("hex"); // no formato do Home Assistant
const isEqual = (a, b) => a.length === b.length && crypto.timingSafeEqual(a, b);

/** A rede de um endereço: no IPv6, uma casa só tem 2^64 deles. */
export function network(ip) {
  const v = String(ip || "").replace(/^::ffff:(?=\d+\.)/i, "");
  if (!net.isIPv6(v)) return v;
  const [a, b] = v.split("::"), src = (t) => (t ? t.split(":") : []), left = src(a), dir = src(b);
  const everything = b === undefined ? left : [...left, ...Array(Math.max(0, 8 - left.length - dir.length)).fill("0"), ...dir];
  return everything.slice(0, 4).map((x) => parseInt(x, 16).toString(16)).join(":");
}

export class Refusal extends Error {
  constructor(sentence, status = 400) {
    super(sentence);
    this.status = status;
  }
}

export class People {
  constructor(folder, { agora: now = () => Date.now() } = {}) {
    this.arq = path.join(folder, "pessoas.json");
    this.agora = now;
    this.erradas = new Map(); // "nome x" ou "ip x" → {n, ate}
    this.codigos = new Map(); // o resumo de cada código → {login, sessao, ate}: poucos minutos, só na memória
    let d = null;
    if (fs.existsSync(this.arq)) d = JSON.parse(fs.readFileSync(this.arq, "utf8")); // estragado: não abre (nunca começa do zero sozinho)
    this.d = { segredo: "", pessoas: [], convites: [], sessoes: [], daqui: [], ...(d || {}) };
    if (!this.d.segredo) {
      this.d.segredo = newItem();
      this._persist();
    }
  }

  _persist() {
    fs.mkdirSync(path.dirname(this.arq), { recursive: true });
    fs.writeFileSync(`${this.arq}.novo`, JSON.stringify(this.d), { mode: 0o600 });
    fs.renameSync(`${this.arq}.novo`, this.arq);
  }

  get segredo() {
    return this.d.segredo;
  }

  vazio() {
    return !this.d.pessoas.length;
  }

  doLogin(login) {
    return this.d.pessoas.find((p) => p.login === login) || null;
  }

  // ---- quem não está no Home Assistant, cadastrado só aqui
  /** Cadastra (sem o login) ou muda uma pessoa do site: {login, nome, admin}. outros: os nomes que já existem. Devolve o login. */
  cadastrar({ login = "", nome: name, admin = false }, otherItems = []) {
    const n = String(name || "").trim();
    if (!n || n.length > NAME) throw new Refusal("Escreva o nome da pessoa.");
    const before = this.d.daqui.find((p) => p.id === login);
    if (login && !before) throw new Refusal("Esta pessoa não está mais no site.");
    if ([...otherItems, ...this.d.daqui.filter((p) => p !== before).map((p) => p.nome)].some((x) => fold(x) === fold(n))) throw new Refusal("Já existe alguém com esse nome. Escolha outro.");
    const p = { id: before ? before.id : newId(), nome: n, admin: !!admin };
    this.d.daqui = before ? this.d.daqui.map((x) => (x === before ? p : x)) : [...this.d.daqui, p];
    this._persist();
    return p.id;
  }

  apagar(login) {
    if (!this.d.daqui.some((p) => p.id === login)) throw new Refusal("Esta pessoa não está mais no site.");
    this.d.daqui = this.d.daqui.filter((p) => p.id !== login);
    this.tirar(login);
  }

  // ---- convites
  /** O endereço secreto com que a pessoa cria a senha dela. login null: o primeiro, de quem administra. */
  convidar(login = null, name = "") {
    const key = newItem();
    this._clear();
    this.d.convites = this.d.convites.filter((c) => c.login !== login);
    this.d.convites.push({ chave: summary(key), login, nome: name, ate: login ? this.agora() + INVITATION_DAYS * DAY : null });
    this._persist();
    return key;
  }

  convite(key) {
    this._clear();
    const r = summary(key);
    return this.d.convites.find((c) => c.chave === r) || null;
  }

  /** Cria a senha com um convite (ou troca, para quem já entra). O convite vale uma vez. */
  async accept(key, { login, nome: name, senha: password }) {
    const c = this.convite(key);
    if (!c) throw new Refusal("Este convite não vale mais. Peça outro a quem administra o site.", 410);
    const owner = c.login || login;
    if (!owner) throw new Refusal("Escolha quem é você.");
    const inputData = String(name || "").trim();
    if (!inputData || inputData.length > NAME) throw new Refusal("Escreva o nome para entrar.");
    if (this.d.pessoas.some((p) => p.login !== owner && fold(p.nome) === fold(inputData))) throw new Refusal("Já existe alguém com esse nome. Escolha outro.");
    const stored = await this._password(password);
    if (!this.convite(key)) throw new Refusal("Este convite não vale mais. Peça outro a quem administra o site.", 410); // usado enquanto a senha era feita
    this.d.convites = this.d.convites.filter((x) => x !== c && x.chave !== c.chave);
    this.d.pessoas = this.d.pessoas.filter((p) => p.login !== owner);
    this.d.sessoes = this.d.sessoes.filter((s) => s.login !== owner); // uma senha nova desconecta os aparelhos de antes
    this.d.pessoas.push({ login: owner, nome: inputData, senha: stored, desde: this.agora() });
    this._persist();
    return owner;
  }

  /** O primeiro acesso com a base no site: quem abre o convite se cadastra e administra. Devolve o login. */
  async primeira(key, { nome: name, senha: password }) {
    const id = await this.accept(key, { login: newId(), nome: name, senha: password });
    this.d.daqui.push({ id, nome: this.doLogin(id).nome, admin: true });
    this._persist();
    return id;
  }

  async _password(password) {
    const s = String(password || "");
    if (s.length < PASSWORD_MIN) throw new Refusal(`A senha precisa de pelo menos ${PASSWORD_MIN} letras ou números.`);
    if (s.length > 200) throw new Refusal("A senha é comprida demais.");
    const salt = crypto.randomBytes(16);
    return { sal: salt.toString("base64"), chave: (await scrypt(s.normalize("NFKC"), salt, 32, cost(P))).toString("base64"), p: P };
  }

  async _checks(stored, password) {
    const salt = Buffer.from(stored.sal, "base64");
    return isEqual(await scrypt(String(password || "").slice(0, 200).normalize("NFKC"), salt, 32, cost(stored.p)), Buffer.from(stored.chave, "base64"));
  }

  // ---- entrar
  _waits(limits) {
    const now = this.agora();
    for (const [k, v] of this.erradas) if (v.ate < now) this.erradas.delete(k);
    return Object.entries(limits).some(([k, n]) => (this.erradas.get(k)?.n || 0) >= n);
  }

  /** Confere o nome e a senha e devolve a sessão nova (o que vai no cookie). */
  async entrar({ nome: name, senha: password, ip, aparelho: device }) {
    const who = `nome ${fold(name).slice(0, NAME)}`, where = `rede ${network(ip)}`;
    const limits = { [`${who} ${where}`]: ATTEMPTS, [where]: FROM_NETWORK, [who]: OF_NAME }, keys = Object.keys(limits);
    if (this._waits(limits)) throw new Refusal("Muitas tentativas. Espere 15 minutos e tente de novo.", 429);
    // conta antes de conferir: pedidos ao mesmo tempo não passam do limite
    for (const k of keys) this.erradas.set(k, { n: (this.erradas.get(k)?.n || 0) + 1, ate: this.agora() + WAITING });
    const p = this.d.pessoas.find((x) => fold(x.nome) === fold(name));
    // sem a pessoa, a conta é feita do mesmo jeito: o tempo da resposta não diz quem existe
    const right = await this._checks(p ? p.senha : { sal: "AAAAAAAAAAAAAAAAAAAAAA==", chave: "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=", p: P }, password);
    if (!p || !right || !this.d.pessoas.includes(p)) throw new Refusal("Nome ou senha errados.", 401);
    for (const k of keys) this.erradas.delete(k);
    if (p.senha.p !== P) p.senha = await this._password(password);
    return this.openSession(p.login, device);
  }

  /** O código que põe o relógio da pessoa na casa: vale poucos minutos, uma vez, e um por pessoa. sessao: a de quem pediu. */
  codigo({ login, id: session }) {
    const c = newItem(), now = this.agora();
    for (const [k, v] of this.codigos) if (v.login === login || v.ate < now) this.codigos.delete(k);
    this.codigos.set(summary(c), { login, sessao: session, ate: now + CODE_MIN * 60000 });
    return c;
  }

  /** Troca o código por uma sessão que só serve para `so`. Quem pediu o código e saiu (ou foi tirado) no meio não deixa ninguém entrar. */
  withCode(code, ip, device, so) {
    const k = `codigo ${network(ip)}`, r = summary(code), c = this.codigos.get(r);
    if (this._waits({ [k]: ATTEMPTS })) throw new Refusal("Muitas tentativas. Espere 15 minutos e tente de novo.", 429);
    this.codigos.delete(r);
    if (!c || c.ate < this.agora() || !this.d.sessoes.some((s) => s.id === c.sessao && s.login === c.login)) {
      this.erradas.set(k, { n: (this.erradas.get(k)?.n || 0) + 1, ate: this.agora() + WAITING });
      throw new Refusal("Este código não vale mais. Ligue o relógio de novo pelo celular.", 410);
    }
    this.erradas.delete(k);
    return this.openSession(c.login, device, so);
  }

  /** so: a sessão que só abre um pedaço do site ("relogio"). */
  openSession(login, device = "", so = "") {
    const key = newItem();
    this._clear();
    this.d.sessoes.push({ id: crypto.randomBytes(6).toString("hex"), chave: summary(key), login, aparelho: String(device).slice(0, 60), desde: this.agora(), vista: this.agora(), ...(so ? { so } : {}) });
    this._persist();
    return key;
  }

  /** A sessão do cookie: {id, login, nome}; null sem ela. Usada, ela vale mais 90 dias. A que só abre um pedaço do site só aparece para quem
   *  pede por ela, e a do cookie não serve no lugar dela. */
  sessao(key, so = "") {
    if (!key) return null;
    const r = summary(key), s = this.d.sessoes.find((x) => x.chave === r);
    if (!s || (s.so || "") !== so || s.vista + SESSION_DAYS * DAY < this.agora()) return null;
    const p = this.doLogin(s.login);
    if (!p) return null;
    if (this.agora() - s.vista > DAY) {
      s.vista = this.agora();
      this._persist();
    }
    return { id: s.id, login: s.login, nome: p.nome };
  }

  aparelhos(login) {
    this._clear();
    return this.d.sessoes.filter((s) => s.login === login).map(({ id, aparelho: device, desde: since, vista: sight, so }) => ({ id, aparelho: device, desde: since, vista: sight, ...(so ? { so } : {}) }));
  }

  /** Desconecta um aparelho da pessoa ou, sem o id, todos (menos o `menos`). */
  sair(login, id = null, less = null) {
    const before = this.d.sessoes.length;
    this.d.sessoes = this.d.sessoes.filter((s) => s.login !== login || (id ? s.id !== id : s.id === less));
    if (this.d.sessoes.length !== before) this._persist();
    return before - this.d.sessoes.length;
  }

  async changePassword(login, current, newOne, stay) {
    const p = this.doLogin(login), k = `troca ${login}`;
    if (this._waits({ [k]: ATTEMPTS })) throw new Refusal("Muitas tentativas. Espere 15 minutos e tente de novo.", 429);
    this.erradas.set(k, { n: (this.erradas.get(k)?.n || 0) + 1, ate: this.agora() + WAITING });
    if (!p || !(await this._checks(p.senha, current))) throw new Refusal("A senha de agora não confere.", 401);
    this.erradas.delete(k);
    p.senha = await this._password(newOne);
    this.d.sessoes = this.d.sessoes.filter((s) => s.login !== login || s.id === stay);
    this._persist();
  }

  /** Tira o acesso: a senha, os convites e os aparelhos. */
  tirar(login) {
    this.d.pessoas = this.d.pessoas.filter((p) => p.login !== login);
    this.d.convites = this.d.convites.filter((c) => c.login !== login);
    this.d.sessoes = this.d.sessoes.filter((s) => s.login !== login);
    this._persist();
  }

  _clear() {
    const now = this.agora();
    this.d.convites = this.d.convites.filter((c) => !c.ate || c.ate > now);
    this.d.sessoes = this.d.sessoes.filter((s) => s.vista + SESSION_DAYS * DAY > now && this.d.pessoas.some((p) => p.login === s.login));
  }
}
