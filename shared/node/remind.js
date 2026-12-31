// Lembrar alguém: a pessoa escolhe quem, e no celular dela aparece «Ana lembrou: Tirar o lixo», com Concluir e Mais tarde (daqui a 1 hora). O botão
// tocado volta como o evento mobile_app_notification_action do Home Assistant. Um lembrete por tarefa a cada hora, para não virar cobrança. Feita a
// tarefa em qualquer lugar, o aviso sai do celular. Arquivo igual no ResolvIA e no CronologIA: o que é uma tarefa e como se
// conclui, cada app diz.
import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { appTitle } from "./phones.js";

export const ONE_HOUR = 3600 * 1000;
const TRY_FOR = 30 * 60 * 1000; // o Mais tarde que nenhum celular recebeu sai de novo, de minuto em minuto, por este tempo
const STORES = 7 * 24 * ONE_HOUR; // depois disso, o botão de um aviso esquecido no celular não acha mais a tarefa
const pad = (n) => String(n).padStart(2, "0");
const clock = (ms) => `${pad(new Date(ms).getHours())}:${pad(new Date(ms).getMinutes())}`;
const coded = (code, message) => Object.assign(new Error(message), { code });
export const markOf = (key) => crypto.createHash("sha1").update(key).digest("hex").slice(0, 10);

export class Remember {
  /**
   * app: o nome («ResolvIA»). acha(chave) → {nome, mais} de uma tarefa que falta, null da feita ou apagada, undefined
   * quando ainda não dá para saber (a lista não chegou). icone: o do aviso no Android. conclui(chave, {id, name, user_id}): conclui por essa pessoa.
   * acabou: a frase para quem lembra de uma já feita. url(chave): a tela que o toque no aviso abre.
   */
  constructor({ app, ha, dir, icone: iconName, acha: finds, conclui: completes, acabou: ranOut, url = () => null, log, agora: now = Date.now }) {
    Object.assign(this, { app, ha, icone: iconName, acha: finds, conclui: completes, acabou: ranOut, url, log, agora: now });
    this.id = app.toLowerCase();
    this.arquivo = path.join(dir, "lembretes.json");
    this.mapa = {}; // chave → {em, titulo, pessoa: {id, name, user_id}, alvos, de_novo?, falhou?}
    try {
      const m = JSON.parse(fs.readFileSync(this.arquivo, "utf8"));
      if (m && typeof m === "object") for (const [k, r] of Object.entries(m)) if (r && Number.isFinite(r.em) && r.pessoa && Array.isArray(r.alvos)) this.mapa[k] = r;
    } catch {
      /* a primeira vez, ou um arquivo cortado: só se perdem os lembretes de agora */
    }
  }

  salva() {
    const tmp = `${this.arquivo}.tmp`;
    try {
      fs.writeFileSync(tmp, JSON.stringify(this.mapa), { mode: 0o600 });
      fs.renameSync(tmp, this.arquivo);
    } catch (err) {
      this.log.warn(`Lembretes: não consegui gravar (${err.message})`);
    }
  }

  zerar() {
    this.mapa = {};
    this.salva();
  }

  /** Manda o lembrete a uma pessoa {id, name, user_id, phones}. de: quem lembrou; titulo: outro começo do aviso. */
  async manda(key, person, { de: src = "", titulo: title = "" } = {}) {
    const a = this.acha(key);
    if (!a) throw coded("gone", this.acabou);
    if (!(person.phones || []).length) throw coded("no_phone", `${person.name} não tem celular ligado.`);
    const t = this.agora();
    const before = this.mapa[key];
    if (before && t - before.em < ONE_HOUR) throw coded("wait", `${before.pessoa.name} recebeu este lembrete às ${clock(before.em)}. Outro, só depois das ${clock(before.em + ONE_HOUR)}.`);
    const r = { em: t, titulo: title || (src ? `🔔 ${src} lembrou` : "🔔 Lembrete"), pessoa: { id: person.id, name: person.name, user_id: person.user_id || null }, alvos: person.phones };
    this.mapa[key] = r; // antes de mandar: dois toques seguidos mandam um só
    if (!(await this.avisa(key, r, a))) {
      if (before) this.mapa[key] = before;
      else delete this.mapa[key];
      throw coded("send_failed", "O lembrete não chegou ao celular. Tente de novo.");
    }
    this.salva();
    return { nome: a.nome, para: person.name };
  }

  /** O aviso em cada celular da pessoa; devolve em quantos chegou. */
  async avisa(key, r, a) {
    const h = markOf(key);
    const url = this.url(key);
    const name = this.id.toUpperCase();
    return this.envia(r.alvos, {
      title: appTitle(this.app, r.titulo),
      message: [a.nome, a.mais].filter(Boolean).join("\n"),
      data: {
        tag: `${this.id}-lembrete-${h}`,
        group: `${this.id}-lembretes`,
        channel: "Lembretes",
        notification_icon: this.icone,
        importance: "high",
        priority: "high",
        ttl: 0,
        actions: [
          { action: `${name}_LEMBRETE_FEITO_${h}`, title: "Concluir" },
          { action: `${name}_LEMBRETE_DEPOIS_${h}`, title: "Mais tarde (1 h)" },
        ],
        ...(url ? { url, clickAction: url } : {}),
      },
    });
  }

  async envia(targets, service_data) {
    let were = 0;
    for (const service of targets) {
      try {
        await this.ha.send({ type: "call_service", domain: "notify", service, service_data });
        were++;
        this.log.info(`Lembrete para notify.${service}`);
      } catch (err) {
        this.log.warn(`Lembrete para notify.${service}: ${err.message}`);
      }
    }
    return were;
  }

  /** Um botão do aviso tocado no celular; devolve se era deste app. */
  async chegou(data) {
    const m = /^([A-Z]+)_LEMBRETE_(FEITO|DEPOIS)_([a-f0-9]{10})$/.exec((data && data.action) || "");
    if (!m || m[1] !== this.id.toUpperCase()) return false;
    const key = Object.keys(this.mapa).find((k) => markOf(k) === m[3]);
    if (!key) {
      this.log.warn("Botão de um lembrete que não está mais guardado");
      return true;
    }
    const r = this.mapa[key];
    if (m[2] === "DEPOIS") {
      r.de_novo = this.agora() + ONE_HOUR;
      this.salva();
      return true;
    }
    const a = this.acha(key);
    try {
      if (a !== null) await this.conclui(key, r.pessoa);
      await this.tira(key);
    } catch (err) {
      this.log.warn(`Concluir pelo celular: ${err.message}`);
      const url = this.url(key);
      await this.envia(r.alvos, {
        title: appTitle(this.app, "Não consegui concluir"),
        message: `${(a && a.nome) || "A tarefa"} continua pendente. Abra o ${this.app} para concluir.`,
        data: { tag: `${this.id}-lembrete-${m[3]}`, channel: "Lembretes", notification_icon: this.icone, ...(url ? { url, clickAction: url } : {}) },
      });
    }
    return true;
  }

  /** O aviso sai dos celulares, e o lembrete, da memória. */
  async tira(key) {
    const r = this.mapa[key];
    if (!r) return;
    delete this.mapa[key];
    this.salva();
    for (const service of r.alvos)
      await this.ha.send({ type: "call_service", domain: "notify", service, service_data: { message: "clear_notification", data: { tag: `${this.id}-lembrete-${markOf(key)}` } } }).catch(() => {});
  }

  /** De minuto em minuto: o Mais tarde que deu a hora, e os de tarefas já feitas, que saem do celular. */
  async tick() {
    if (!this.ha.ready) return;
    const t = this.agora();
    for (const [key, r] of Object.entries(this.mapa)) {
      const a = this.acha(key);
      if (a === null || t - r.em > STORES) await this.tira(key);
      else if (a && r.de_novo && t >= r.de_novo) {
        const { em: sentAt, de_novo: due } = r;
        delete r.de_novo; // antes de mandar: a volta seguinte não manda outro
        r.em = t;
        this.salva();
        const got = await this.avisa(key, r, a);
        if (got) delete r.falhou;
        else {
          r.falhou ||= t;
          if (t - r.falhou < TRY_FOR) Object.assign(r, { em: sentAt, de_novo: due });
          else delete r.falhou;
        }
        this.salva();
      }
    }
  }
}
