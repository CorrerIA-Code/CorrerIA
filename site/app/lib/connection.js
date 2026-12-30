// A ligação com o Home Assistant: o endereço e o token que quem administra escreve na tela, guardados em ha.json com a base da casa. Base "ha":
// as pessoas, as listas, as agendas e a localização vêm dele. Base "site": são daqui, e ele, se ligado, traz só os aparelhos. Sem o arquivo, valem
// os do .env (HA_ENDERECO e HA_TOKEN). O token nunca volta para a tela, e mudar o endereço pede o token de novo: ninguém o leva a outro lugar.
import path from "node:path";
import { write, read } from "./safe-write.js";
import { Refusal } from "./people.js";

/** O que a pessoa escreveu ou colou → http(s)://máquina[:porta]; "" quando não é um endereço. */
export function addressOf(text) {
  const t = String(text || "").trim();
  try {
    const u = new URL(/^[a-z]+:\/\//i.test(t) ? t : `http://${t}`);
    return /^https?:$/.test(u.protocol) && !u.username && !u.password ? u.origin : "";
  } catch {
    return "";
  }
}

const SENTENCES = {
  token: "O Home Assistant não aceitou o token. Crie outro e cole aqui.",
  sem_poder: "Este token é de alguém que não administra o Home Assistant. Crie outro com quem administra.",
};
const NO_ANSWER = "O Home Assistant não respondeu neste endereço. Confira o endereço e se ele está ligado.";
const manages = (u) => u && u.id && u.is_active !== false && !u.system_generated && (u.is_owner || (u.group_ids || []).includes("system-admin"));

export class Connection {
  /** ponte: a Ponte, que usa a ligação; mudou(): chamado depois de uma ligação nova. */
  constructor(folder, { endereco: address = "", token = "", ponte: bridge, mudou: changed = () => {} }) {
    this.arq = path.join(folder, "ha.json");
    this.ponte = bridge;
    this.mudou = changed;
    const d = read(this.arq, { endereco: address.replace(/\/+$/, ""), token });
    bridge.ligar(d.endereco, d.token, d.base);
  }

  get endereco() {
    return this.ponte.ha;
  }

  get base() {
    return this.ponte.base;
  }

  _store(address, token, base) {
    write(this.arq, { endereco: address, token, base });
    this.ponte.ligar(address, token, base);
    this.mudou();
  }

  /** A base passa a ser o site, sem Home Assistant nenhum: a escolha do primeiro acesso, ou os aparelhos desligados. */
  soSite() {
    this._store("", "", "site");
  }

  /** Quem administra a casa nesse endereço, com esse token; a Recusa diz o que não deu certo. */
  async prove(ha, token) {
    try {
      return (await this.ponte.command({ type: "config/auth/list" }, 10000, { ha, token })).filter(manages).map((u) => String(u.id));
    } catch (e) {
      throw new Refusal(SENTENCES[e.tipo] || NO_ANSWER);
    }
  }

  /** {endereco, erro, base}: como está a ligação agora ("" é funcionando). */
  async estado() {
    const { ha, token } = this.ponte;
    const error = ha ? await this.prove(ha, token).then(() => "", (e) => e.message) : this.base === "site" ? "" : "Falta ligar o site ao Home Assistant.";
    return { endereco: ha, erro: error, base: this.base };
  }

  /** Testa e guarda. login: quem está mudando; com a base lá, tem que administrar também a casa nova (senão, ninguém mais entraria). */
  async salvar({ endereco: address, token }, login = null) {
    const ha = addressOf(address), t = String(token || "").trim();
    if (!ha) throw new Refusal("Escreva o endereço do Home Assistant, como http://192.168.1.10:8123.");
    if (!t) throw new Refusal("Cole o token do Home Assistant.");
    const who = await this.prove(ha, t);
    if (login && this.base === "ha" && !who.includes(login)) throw new Refusal("Você não administra o Home Assistant deste endereço. Confira o endereço.");
    this._store(ha, t, this.base);
  }
}
