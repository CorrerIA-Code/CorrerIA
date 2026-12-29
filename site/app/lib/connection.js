// A ligação com o Home Assistant: o endereço e o token que quem administra escreve na tela, guardados em ha.json com a base da casa. Base "ha":
// as pessoas, as listas, as agendas e a localização vêm dele. Base "site": são daqui, e ele, se ligado, traz só os aparelhos. Sem o arquivo, valem
// os do .env (HA_ENDERECO e HA_TOKEN). O token nunca volta para a tela, e mudar o endereço pede o token de novo: ninguém o leva a outro lugar.
import path from "node:path";
import { gravar, ler } from "./safe-write.js";
import { Recusa } from "./people.js";

/** O que a pessoa escreveu ou colou → http(s)://máquina[:porta]; "" quando não é um endereço. */
export function enderecoDe(texto) {
  const t = String(texto || "").trim();
  try {
    const u = new URL(/^[a-z]+:\/\//i.test(t) ? t : `http://${t}`);
    return /^https?:$/.test(u.protocol) && !u.username && !u.password ? u.origin : "";
  } catch {
    return "";
  }
}

const FRASES = {
  token: "O Home Assistant não aceitou o token. Crie outro e cole aqui.",
  sem_poder: "Este token é de alguém que não administra o Home Assistant. Crie outro com quem administra.",
};
const SEM_RESPOSTA = "O Home Assistant não respondeu neste endereço. Confira o endereço e se ele está ligado.";
const administra = (u) => u && u.id && u.is_active !== false && !u.system_generated && (u.is_owner || (u.group_ids || []).includes("system-admin"));

export class Ligacao {
  /** ponte: a Ponte, que usa a ligação; mudou(): chamado depois de uma ligação nova. */
  constructor(pasta, { endereco = "", token = "", ponte, mudou = () => {} }) {
    this.arq = path.join(pasta, "ha.json");
    this.ponte = ponte;
    this.mudou = mudou;
    const d = ler(this.arq, { endereco: endereco.replace(/\/+$/, ""), token });
    ponte.ligar(d.endereco, d.token, d.base);
  }

  get endereco() {
    return this.ponte.ha;
  }

  get base() {
    return this.ponte.base;
  }

  _guardar(endereco, token, base) {
    gravar(this.arq, { endereco, token, base });
    this.ponte.ligar(endereco, token, base);
    this.mudou();
  }

  /** A base passa a ser o site, sem Home Assistant nenhum: a escolha do primeiro acesso, ou os aparelhos desligados. */
  soSite() {
    this._guardar("", "", "site");
  }

  /** Quem administra a casa nesse endereço, com esse token; a Recusa diz o que não deu certo. */
  async provar(ha, token) {
    try {
      return (await this.ponte.comando({ type: "config/auth/list" }, 10000, { ha, token })).filter(administra).map((u) => String(u.id));
    } catch (e) {
      throw new Recusa(FRASES[e.tipo] || SEM_RESPOSTA);
    }
  }

  /** {endereco, erro, base}: como está a ligação agora ("" é funcionando). */
  async estado() {
    const { ha, token } = this.ponte;
    const erro = ha ? await this.provar(ha, token).then(() => "", (e) => e.message) : this.base === "site" ? "" : "Falta ligar o site ao Home Assistant.";
    return { endereco: ha, erro, base: this.base };
  }

  /** Testa e guarda. login: quem está mudando; com a base lá, tem que administrar também a casa nova (senão, ninguém mais entraria). */
  async salvar({ endereco, token }, login = null) {
    const ha = enderecoDe(endereco), t = String(token || "").trim();
    if (!ha) throw new Recusa("Escreva o endereço do Home Assistant, como http://192.168.1.10:8123.");
    if (!t) throw new Recusa("Cole o token do Home Assistant.");
    const quem = await this.provar(ha, t);
    if (login && this.base === "ha" && !quem.includes(login)) throw new Recusa("Você não administra o Home Assistant deste endereço. Confira o endereço.");
    this._guardar(ha, t, this.base);
  }
}
