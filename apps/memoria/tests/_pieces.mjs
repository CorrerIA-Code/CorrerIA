// As peças do servidor sem abrir porta nenhuma, para os testes: a casa numa pasta nova, o Home Assistant de mentira que diz quem são as pessoas, telas que
// só guardam o que recebem e pedidos que não passam pela rede. Um arquivo de teste por casa: as peças são as do processo.
import path from "node:path";
import { Readable } from "node:stream";
import { tmpDir } from "./_helpers.mjs";

export const person = (id, name, user) => ({ entity_id: `person.${id}`, attributes: { friendly_name: name, user_id: user } });

/** Abre a casa: as peças de services/ e a Session, mais dir, share, people (o módulo) e house (as pessoas, que o teste troca; asked conta as perguntas).
 *  inside(dir) põe na pasta o que já estava nela antes de abrir. */
export async function openPieces(env = {}, inside = () => {}) {
  const dir = tmpDir("memoria-pecas-");
  inside(dir);
  const share = path.join(dir, "share", "memoria");
  for (const k of ["SUPERVISOR_TOKEN", "HA_TOKEN", "MEMORIA_DEV_USER_ID"]) delete process.env[k];
  Object.assign(process.env, { MEMORIA_DEV: "1", DATA_DIR: dir, SHARE_DIR: share, MEMORIA_LIVRE: "9000000000000", MEMORIA_URL_INTERNA: "http://memoria.exemplo:8099", ...env });
  const load = (f) => import(`../rootfs/app/${f}.js`);
  const [context, wiring, people, settings, session] = [await load("services/context"), await load("services/wiring"), await load("services/people"), await load("services/settings"), await load("routes/session")];
  const house = { asked: 0, list: [person("beto", "Beto", "u-beto"), person("ana", "Ana", "u-ana"), { entity_id: "light.sala", attributes: {} }] };
  // as pessoas; e, para o que só quem administra faz, os logins: a Ana administra
  context.ha.sendNow = async (msg) => (msg.type === "get_states" ? (house.asked++, house.list) : msg.type === "config/auth/list" ? [{ id: "u-ana", is_active: true, group_ids: ["system-admin"] }, { id: "u-beto", is_active: true, group_ids: ["system-users"] }] : null);
  context.ha.send = context.ha.sendNow;
  context.ha.ready = true;
  context.sensor.changed = () => {};
  context.store.onText = (page, before, who) => context.historyLog.wroteOut(page, before, who); // como o server.js liga
  return { ...context, ...wiring, ...settings, ...session, people, house, dir, share };
}

/** Uma tela aberta por este login: asks(tipo, resto) devolve a resposta (ou o erro); asks.news(tipo), os avisos que chegaram. */
export async function openScreen(pieces, user) {
  const listeners = {};
  const got = [];
  const ws = { on: (kind, fn) => void (listeners[kind] = fn), send: (text) => void got.push(JSON.parse(text)) };
  const session = new pieces.Session(ws, user ? { "x-remote-user-id": user, "x-remote-user-name": user } : {});
  let n = 0;
  const asks = async (kind, rest = {}) => {
    const id = ++n;
    await session.onMessage(JSON.stringify({ id, type: kind === "unsubscribe_events" ? kind : `memoria/${kind}`, ...rest }));
    const answer = got.find((m) => m.id === id && m.type === "result");
    return answer.success ? answer.result : answer.error;
  };
  asks.news = (kind) => got.filter((m) => m.type === "event" && m.event.kind === kind).map((m) => m.event);
  await asks("subscribe");
  return asks;
}

/** Um pedido HTTP direto na função da rota: {status, body (o JSON ou o texto), headers}. */
export async function ask(route, { method = "GET", url = "/", headers = {}, body = null } = {}) {
  const req = Object.assign(Readable.from(body == null ? [] : [Buffer.isBuffer(body) ? body : Buffer.from(typeof body === "string" ? body : JSON.stringify(body))]), { method, url, headers, socket: {} });
  return new Promise((ok, failed) => {
    const out = { status: 0, headers: {} };
    const res = {
      headersSent: false,
      writeHead(status, h = {}) {
        Object.assign(out, { status, headers: h });
        this.headersSent = true;
        return this;
      },
      end(data = "") {
        const text = String(data);
        try {
          out.body = JSON.parse(text);
        } catch {
          out.body = text;
        }
        ok(out);
      },
    };
    Promise.resolve(route(req, res)).catch(failed);
  });
}
