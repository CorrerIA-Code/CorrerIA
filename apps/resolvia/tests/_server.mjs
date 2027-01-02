// O servidor na memória do teste (não é um arquivo de teste): as peças de verdade (rootfs/app/services), sem porta e com um Home Assistant que o teste
// responde. É mais rápido do que o de tests/integration, e deixa ver cada pedido. Uma casa por arquivo de teste: as peças são únicas no processo, e leem as
// pastas ao abrir. Por isso um módulo do servidor que o teste usa direto vem com um await import depois do openServer, e nunca no alto do arquivo.
//
//   const s = await openServer();                s.store, s.lists, s.house…: os módulos; s.sent: o que foi pedido ao Home Assistant
//   s.list("todo.casa", "Casa", 127, [tarefas])  uma lista que existe lá, com o que há nela; s.show(id, tarefas): a lista mudou
//   s.live()                                     as listas passam a mudar com o que o servidor pede; s.tool("resumo", {…}): uma ferramenta do CorrerIA
//   s.answers.get_states = () => […]             a resposta a um tipo de pedido; s.calls("add_item"): os serviços das listas chamados
//   s.rest                                       os pedidos HTTP (os sensores): [{method, url, body}]
//   await s.screen({id, name})                   uma tela aberta por essa pessoa: ask(pedido, dados), a resposta; heard, o que ela recebeu sem pedir
//   await s.web("/relatorio", {method…})         um pedido HTTP ao servidor inteiro (whole): {status, type, body}
//   s.timers                                     de quanto em quanto tempo o servidor faz cada coisa: [{fn, ms, every}]
import { EventEmitter, once } from "node:events";
import fs from "node:fs";
import http from "node:http";
import path from "node:path";
import { fakeLog, tmpDir } from "./_helpers.mjs";

/** before(pastas): o que já havia nelas antes de o app abrir; env: as variáveis do processo; whole: o server.js inteiro, e não só as peças. */
export async function openServer({ env = {}, before = () => {}, whole = false } = {}) {
  const root = tmpDir("resolvia-server-");
  const dirs = { data: path.join(root, "data"), share: path.join(root, "share"), media: path.join(root, "media") };
  for (const d of Object.values(dirs)) fs.mkdirSync(d);
  const nowhere = "http://127.0.0.1:9";
  Object.assign(process.env, { DATA_DIR: dirs.data, SHARE_DIR: dirs.share, MEDIA_DIR: dirs.media, HA_TOKEN: "teste", HA_WS_URL: "ws://127.0.0.1:9", HA_REST_URL: nowhere, TABELAS_URL: nowhere, BRASILAPI_URL: nowhere, RESOLVIA_DEV: "1", ...env });
  before(dirs);
  const rest = [];
  globalThis.fetch = async (url, { method = "GET", body } = {}) => {
    rest.push({ method, url: String(url).replace(nowhere, ""), body: body ? JSON.parse(body) : null });
    return Response.json({});
  };
  const { log } = await import("../rootfs/app/shared/http.js");
  const said = Object.assign(log, fakeLog());

  const timers = [];
  const servers = [];
  const real = { setInterval, setTimeout, listen: http.Server.prototype.listen };
  if (whole) {
    for (const [name, every] of [["setInterval", true], ["setTimeout", false]]) globalThis[name] = (fn, ms, ...more) => (timers.push({ fn, ms, every }), real[name](() => {}, 2 ** 30, ...more).unref());
    http.Server.prototype.listen = function () {
      servers.push(this);
    };
  }
  const { HAClient } = await import("../rootfs/app/shared/ha.js");
  const subs = [];
  HAClient.prototype.start = () => {};
  HAClient.prototype.subscribe = (msg, tell, refused) => {
    const sub = { msg, tell, refused };
    subs.push(sub);
    return { ready: Promise.resolve(), unsubscribe: () => void subs.splice(subs.indexOf(sub), 1) };
  };
  if (whole) await import("../rootfs/app/server.js");
  const wiring = await import("../rootfs/app/services/wiring.js"); // antes das outras: elas se importam em volta
  const [context, lists, house, snapshots, alerts, copies, presence, points] = await Promise.all(["services/context", "services/lists", "services/house", "services/snapshots", "services/alerts", "services/copies", "integrations/presence", "services/points"].map((x) => import(`../rootfs/app/${x}.js`)));
  globalThis.setTimeout = real.setTimeout;
  globalThis.setInterval = (...x) => real.setInterval(...x).unref(); // o que o servidor repete não segura o teste
  http.Server.prototype.listen = real.listen;

  const { ha, store } = context;
  const answers = {};
  const sent = [];
  ha.ready = true;
  ha.send = ha.sendNow = async (msg) => {
    sent.push(structuredClone(msg));
    const answer = answers[msg.type];
    return typeof answer === "function" ? answer(msg) : (answer ?? {});
  };
  const show = (id, items) => {
    for (const s of subs.filter((x) => x.msg.type === "todo/item/subscribe" && x.msg.entity_id === id)) s.tell({ items });
  };
  return {
    context, lists, house, snapshots, alerts, copies, presence, points, wiring, ha, store, dirs, answers, sent, rest, subs, timers, servers, said,
    show,
    state: (id, name, features, state = "1", more = {}) => lists.setTodoState(id, { entity_id: id, state, attributes: { friendly_name: name, supported_features: features, ...more } }),
    list(id, name, features, items) {
      this.state(id, name, features, String(items.filter((i) => i.status !== "completed").length));
      lists.syncItemSubs();
      show(id, items);
    },
    /** A partir daqui o Home Assistant faz o que pedem às listas: cria, muda e apaga as tarefas, e conta a mudança antes de responder. */
    live() {
      let n = 0;
      const inList = (id) => structuredClone(context.rawItems.get(id) || []);
      const put = (item, d) => {
        if ("due_date" in d) item.due = d.due_date || undefined;
        if ("due_datetime" in d) item.due = d.due_datetime ? new Date(d.due_datetime.replace(" ", "T")).toISOString() : undefined;
        if ("description" in d) item.description = d.description || undefined;
        return Object.assign(item, d.rename && { summary: d.rename }, d.status && { status: d.status });
      };
      answers["todo/item/list"] = ({ entity_id: id }) => ({ items: inList(id) });
      answers.call_service = ({ domain, service, service_data: d, target }) => {
        if (domain !== "todo") return {};
        const id = [target.entity_id].flat()[0];
        const items = inList(id);
        const named = (k) => items.find((i) => i.uid === k) || items.find((i) => i.summary === k);
        if (service === "add_item") items.push(put({ uid: `n${++n}`, summary: d.item, status: "needs_action" }, d));
        if (service === "update_item") put(named(d.item), d);
        const gone = service === "remove_item" ? [d.item].flat().map(named) : [];
        const left = items.filter((i) => !gone.includes(i));
        const raw = context.rawStates.get(id);
        lists.setTodoState(id, { ...raw, state: String(left.filter((i) => i.status !== "completed").length) });
        show(id, left);
        return {};
      };
    },
    /** Uma ferramenta do CorrerIA, como ele a chama; a resposta em JSON já vem lida. */
    async tool(name, args = {}, person = null) {
      const text = await wiring.tools.callFn(name, args, { pessoa: person });
      return /^[{[]/.test(text) ? JSON.parse(text) : text;
    },
    /** Um evento do Home Assistant, a quem o acompanha. */
    fire: (event_type, data) => subs.filter((x) => x.msg.event_type === event_type).map((x) => x.tell({ data })),
    calls: (service) => sent.filter((m) => m.type === "call_service" && m.service === service).map((m) => ({ ...m.service_data, on: [m.target?.entity_id].flat()[0] })),
    async screen({ id = "u-ana", name = "Ana" } = {}) {
      const { Session } = await import("../rootfs/app/routes/session.js");
      const [ws, waiting, heard] = [new EventEmitter(), new Map(), []];
      ws.send = (text) => ((m) => (waiting.has(m.id) && m.type === "result" ? waiting.get(m.id)(m) : heard.push(m)))(JSON.parse(text));
      const session = new Session(ws, { "x-remote-user-id": id, "x-remote-user-name": name });
      let n = 0;
      const ask = async (type, data = {}) => {
        const answered = new Promise((r) => waiting.set(++n, r));
        ws.emit("message", JSON.stringify({ ...data, type, id: n }));
        const m = await answered;
        waiting.delete(m.id);
        if (!m.success) throw Object.assign(new Error(m.error.message), { code: m.error.code });
        return m.result;
      };
      return { ask, heard, session, close: () => ws.emit("close") };
    },
    async web(where, { method = "GET", headers = {}, body = "" } = {}) {
      const [server] = servers;
      if (!server.listening) await once(server.listen(0, "127.0.0.1").unref(), "listening");
      const req = http.request({ port: server.address().port, path: where, method, headers, agent: false }).end(body);
      const [res] = await once(req, "response");
      const chunks = await res.toArray();
      const type = String(res.headers["content-type"] || "");
      const text = Buffer.concat(chunks).toString(/pdf|image/.test(type) ? "latin1" : "utf8");
      return { status: res.statusCode, type, headers: res.headers, body: type.includes("json") ? JSON.parse(text) : text };
    },
    writeShare(file, data) {
      fs.mkdirSync(path.dirname(path.join(dirs.share, file)), { recursive: true });
      fs.writeFileSync(path.join(dirs.share, file), JSON.stringify(data));
    },
    published: () => JSON.parse(fs.readFileSync(path.join(dirs.share, "resolvia", "integracao.json"), "utf8")),
  };
}

export const open = (uid, summary, more = {}) => ({ uid, summary, status: "needs_action", ...more });
export const done = (uid, summary, more = {}) => ({ uid, summary, status: "completed", ...more });
