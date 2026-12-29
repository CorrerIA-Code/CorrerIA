// Quem entra no site: a senha de cada pessoa, os convites e os aparelhos conectados. Cada pessoa é um login do Home Assistant (o id
// dele vai nos pedidos aos apps, como o Home Assistant faz). As senhas ficam só em resumo (scrypt); os convites e as sessões, só pelo
// sha256: quem ler o arquivo não entra.
import crypto from "node:crypto";
import fs from "node:fs";
import net from "node:net";
import path from "node:path";
import { promisify } from "node:util";

const scrypt = promisify(crypto.scrypt);
/** O custo de cada senha (o que a OWASP recomenda). O p vai junto com a senha guardada: uma de antes (p 1) é refeita quando a pessoa entra. */
const P = 3, custo = (p = 1) => ({ N: 2 ** 15, r: 8, p, maxmem: 64 * 1024 * 1024 });
const DIA = 24 * 60 * 60 * 1000;
export const SESSAO_DIAS = 90;
export const CONVITE_DIAS = 2;
export const SENHA_MIN = 10;
/** As senhas erradas antes de esperar: do mesmo nome na mesma rede; de uma rede, com qualquer nome; e de um nome, somando todas as redes. O último é
 *  alto: com um limite baixo, quem está longe deixaria a pessoa para fora só de errar o nome dela. */
export const TENTATIVAS = 5;
export const DA_REDE = 20;
export const DO_NOME = 200;
export const ESPERA = 15 * 60 * 1000;
export const CODIGO_MIN = 5; // o código que o celular da pessoa entrega ao relógio dela

const resumo = (t) => crypto.createHash("sha256").update(String(t)).digest("hex");
const novo = () => crypto.randomBytes(32).toString("base64url");
const dobrar = (t) => String(t || "").normalize("NFKD").replace(/\p{M}/gu, "").trim().toLowerCase();
const idNovo = () => crypto.randomBytes(16).toString("hex"); // no formato do Home Assistant
const igual = (a, b) => a.length === b.length && crypto.timingSafeEqual(a, b);

/** A rede de um endereço: no IPv6, uma casa só tem 2^64 deles. */
export function rede(ip) {
  const v = String(ip || "").replace(/^::ffff:(?=\d+\.)/i, "");
  if (!net.isIPv6(v)) return v;
  const [a, b] = v.split("::"), de = (t) => (t ? t.split(":") : []), esq = de(a), dir = de(b);
  const tudo = b === undefined ? esq : [...esq, ...Array(Math.max(0, 8 - esq.length - dir.length)).fill("0"), ...dir];
  return tudo.slice(0, 4).map((x) => parseInt(x, 16).toString(16)).join(":");
}

export class Recusa extends Error {
  constructor(frase, status = 400) {
    super(frase);
    this.status = status;
  }
}

export class Pessoas {
  constructor(pasta, { agora = () => Date.now() } = {}) {
    this.arq = path.join(pasta, "pessoas.json");
    this.agora = agora;
    this.erradas = new Map(); // "nome x" ou "ip x" → {n, ate}
    this.codigos = new Map(); // o resumo de cada código → {login, sessao, ate}: poucos minutos, só na memória
    let d = null;
    if (fs.existsSync(this.arq)) d = JSON.parse(fs.readFileSync(this.arq, "utf8")); // estragado: não abre (nunca começa do zero sozinho)
    this.d = { segredo: "", pessoas: [], convites: [], sessoes: [], daqui: [], ...(d || {}) };
    if (!this.d.segredo) {
      this.d.segredo = novo();
      this._gravar();
    }
  }

  _gravar() {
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
  cadastrar({ login = "", nome, admin = false }, outros = []) {
    const n = String(nome || "").trim();
    if (!n || n.length > 60) throw new Recusa("Escreva o nome da pessoa.");
    const antes = this.d.daqui.find((p) => p.id === login);
    if (login && !antes) throw new Recusa("Esta pessoa não está mais no site.");
    if ([...outros, ...this.d.daqui.filter((p) => p !== antes).map((p) => p.nome)].some((x) => dobrar(x) === dobrar(n))) throw new Recusa("Já existe alguém com esse nome. Escolha outro.");
    const p = { id: antes ? antes.id : idNovo(), nome: n, admin: !!admin };
    this.d.daqui = antes ? this.d.daqui.map((x) => (x === antes ? p : x)) : [...this.d.daqui, p];
    this._gravar();
    return p.id;
  }

  apagar(login) {
    if (!this.d.daqui.some((p) => p.id === login)) throw new Recusa("Esta pessoa não está mais no site.");
    this.d.daqui = this.d.daqui.filter((p) => p.id !== login);
    this.tirar(login);
  }

  // ---- convites
  /** O endereço secreto com que a pessoa cria a senha dela. login null: o primeiro, de quem administra. */
  convidar(login = null, nome = "") {
    const chave = novo();
    this._limpar();
    this.d.convites = this.d.convites.filter((c) => c.login !== login);
    this.d.convites.push({ chave: resumo(chave), login, nome, ate: login ? this.agora() + CONVITE_DIAS * DIA : null });
    this._gravar();
    return chave;
  }

  convite(chave) {
    this._limpar();
    const r = resumo(chave);
    return this.d.convites.find((c) => c.chave === r) || null;
  }

  /** Cria a senha com um convite (ou troca, para quem já entra). O convite vale uma vez. */
  async aceitar(chave, { login, nome, senha }) {
    const c = this.convite(chave);
    if (!c) throw new Recusa("Este convite não vale mais. Peça outro a quem administra o site.", 410);
    const dono = c.login || login;
    if (!dono) throw new Recusa("Escolha quem é você.");
    const entrada = String(nome || "").trim();
    if (!entrada || entrada.length > 60) throw new Recusa("Escreva o nome para entrar.");
    if (this.d.pessoas.some((p) => p.login !== dono && dobrar(p.nome) === dobrar(entrada))) throw new Recusa("Já existe alguém com esse nome. Escolha outro.");
    const guardada = await this._senha(senha);
    if (!this.convite(chave)) throw new Recusa("Este convite não vale mais. Peça outro a quem administra o site.", 410); // usado enquanto a senha era feita
    this.d.convites = this.d.convites.filter((x) => x !== c && x.chave !== c.chave);
    this.d.pessoas = this.d.pessoas.filter((p) => p.login !== dono);
    this.d.sessoes = this.d.sessoes.filter((s) => s.login !== dono); // uma senha nova desconecta os aparelhos de antes
    this.d.pessoas.push({ login: dono, nome: entrada, senha: guardada, desde: this.agora() });
    this._gravar();
    return dono;
  }

  /** O primeiro acesso com a base no site: quem abre o convite se cadastra e administra. Devolve o login. */
  async primeira(chave, { nome, senha }) {
    const id = await this.aceitar(chave, { login: idNovo(), nome, senha });
    this.d.daqui.push({ id, nome: this.doLogin(id).nome, admin: true });
    this._gravar();
    return id;
  }

  async _senha(senha) {
    const s = String(senha || "");
    if (s.length < SENHA_MIN) throw new Recusa(`A senha precisa de pelo menos ${SENHA_MIN} letras ou números.`);
    if (s.length > 200) throw new Recusa("A senha é comprida demais.");
    const sal = crypto.randomBytes(16);
    return { sal: sal.toString("base64"), chave: (await scrypt(s.normalize("NFKC"), sal, 32, custo(P))).toString("base64"), p: P };
  }

  async _confere(guardada, senha) {
    const sal = Buffer.from(guardada.sal, "base64");
    return igual(await scrypt(String(senha || "").slice(0, 200).normalize("NFKC"), sal, 32, custo(guardada.p)), Buffer.from(guardada.chave, "base64"));
  }

  // ---- entrar
  _espera(limites) {
    const agora = this.agora();
    for (const [k, v] of this.erradas) if (v.ate < agora) this.erradas.delete(k);
    return Object.entries(limites).some(([k, n]) => (this.erradas.get(k)?.n || 0) >= n);
  }

  /** Confere o nome e a senha e devolve a sessão nova (o que vai no cookie). */
  async entrar({ nome, senha, ip, aparelho }) {
    const quem = `nome ${dobrar(nome).slice(0, 60)}`, onde = `rede ${rede(ip)}`;
    const limites = { [`${quem} ${onde}`]: TENTATIVAS, [onde]: DA_REDE, [quem]: DO_NOME }, chaves = Object.keys(limites);
    if (this._espera(limites)) throw new Recusa("Muitas tentativas. Espere 15 minutos e tente de novo.", 429);
    // conta antes de conferir: pedidos ao mesmo tempo não passam do limite
    for (const k of chaves) this.erradas.set(k, { n: (this.erradas.get(k)?.n || 0) + 1, ate: this.agora() + ESPERA });
    const p = this.d.pessoas.find((x) => dobrar(x.nome) === dobrar(nome));
    // sem a pessoa, a conta é feita do mesmo jeito: o tempo da resposta não diz quem existe
    const certa = await this._confere(p ? p.senha : { sal: "AAAAAAAAAAAAAAAAAAAAAA==", chave: "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=", p: P }, senha);
    if (!p || !certa || !this.d.pessoas.includes(p)) throw new Recusa("Nome ou senha errados.", 401);
    for (const k of chaves) this.erradas.delete(k);
    if (p.senha.p !== P) p.senha = await this._senha(senha);
    return this.abrirSessao(p.login, aparelho);
  }

  /** O código que põe o relógio da pessoa na casa: vale poucos minutos, uma vez, e um por pessoa. sessao: a de quem pediu. */
  codigo({ login, id: sessao }) {
    const c = novo(), agora = this.agora();
    for (const [k, v] of this.codigos) if (v.login === login || v.ate < agora) this.codigos.delete(k);
    this.codigos.set(resumo(c), { login, sessao, ate: agora + CODIGO_MIN * 60000 });
    return c;
  }

  /** Troca o código por uma sessão que só serve para `so`. Quem pediu o código e saiu (ou foi tirado) no meio não deixa ninguém entrar. */
  comCodigo(codigo, ip, aparelho, so) {
    const k = `codigo ${rede(ip)}`, r = resumo(codigo), c = this.codigos.get(r);
    if (this._espera({ [k]: TENTATIVAS })) throw new Recusa("Muitas tentativas. Espere 15 minutos e tente de novo.", 429);
    this.codigos.delete(r);
    if (!c || c.ate < this.agora() || !this.d.sessoes.some((s) => s.id === c.sessao && s.login === c.login)) {
      this.erradas.set(k, { n: (this.erradas.get(k)?.n || 0) + 1, ate: this.agora() + ESPERA });
      throw new Recusa("Este código não vale mais. Ligue o relógio de novo pelo celular.", 410);
    }
    this.erradas.delete(k);
    return this.abrirSessao(c.login, aparelho, so);
  }

  /** so: a sessão que só abre um pedaço do site ("relogio"). */
  abrirSessao(login, aparelho = "", so = "") {
    const chave = novo();
    this._limpar();
    this.d.sessoes.push({ id: crypto.randomBytes(6).toString("hex"), chave: resumo(chave), login, aparelho: String(aparelho).slice(0, 60), desde: this.agora(), vista: this.agora(), ...(so ? { so } : {}) });
    this._gravar();
    return chave;
  }

  /** A sessão do cookie: {id, login, nome}; null sem ela. Usada, ela vale mais 90 dias. A que só abre um pedaço do site só aparece para quem
   *  pede por ela, e a do cookie não serve no lugar dela. */
  sessao(chave, so = "") {
    if (!chave) return null;
    const r = resumo(chave), s = this.d.sessoes.find((x) => x.chave === r);
    if (!s || (s.so || "") !== so || s.vista + SESSAO_DIAS * DIA < this.agora()) return null;
    const p = this.doLogin(s.login);
    if (!p) return null;
    if (this.agora() - s.vista > DIA) {
      s.vista = this.agora();
      this._gravar();
    }
    return { id: s.id, login: s.login, nome: p.nome };
  }

  aparelhos(login) {
    this._limpar();
    return this.d.sessoes.filter((s) => s.login === login).map(({ id, aparelho, desde, vista, so }) => ({ id, aparelho, desde, vista, ...(so ? { so } : {}) }));
  }

  /** Desconecta um aparelho da pessoa ou, sem o id, todos (menos o `menos`). */
  sair(login, id = null, menos = null) {
    const antes = this.d.sessoes.length;
    this.d.sessoes = this.d.sessoes.filter((s) => s.login !== login || (id ? s.id !== id : s.id === menos));
    if (this.d.sessoes.length !== antes) this._gravar();
    return antes - this.d.sessoes.length;
  }

  async trocarSenha(login, atual, nova, ficar) {
    const p = this.doLogin(login), k = `troca ${login}`;
    if (this._espera({ [k]: TENTATIVAS })) throw new Recusa("Muitas tentativas. Espere 15 minutos e tente de novo.", 429);
    this.erradas.set(k, { n: (this.erradas.get(k)?.n || 0) + 1, ate: this.agora() + ESPERA });
    if (!p || !(await this._confere(p.senha, atual))) throw new Recusa("A senha de agora não confere.", 401);
    this.erradas.delete(k);
    p.senha = await this._senha(nova);
    this.d.sessoes = this.d.sessoes.filter((s) => s.login !== login || s.id === ficar);
    this._gravar();
  }

  /** Tira o acesso: a senha, os convites e os aparelhos. */
  tirar(login) {
    this.d.pessoas = this.d.pessoas.filter((p) => p.login !== login);
    this.d.convites = this.d.convites.filter((c) => c.login !== login);
    this.d.sessoes = this.d.sessoes.filter((s) => s.login !== login);
    this._gravar();
  }

  _limpar() {
    const agora = this.agora();
    this.d.convites = this.d.convites.filter((c) => !c.ate || c.ate > agora);
    this.d.sessoes = this.d.sessoes.filter((s) => s.vista + SESSAO_DIAS * DIA > agora && this.d.pessoas.some((p) => p.login === s.login));
  }
}
