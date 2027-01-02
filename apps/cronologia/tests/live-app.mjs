// O servidor inteiro dentro do próprio teste, sem porta e sem outro processo: as peças de verdade (services/context.js e wiring.js), as rotas da tela e um
// Home Assistant inventado, com os calendários do modelo. Uma casa por arquivo de teste: as peças são uma só no processo.
import fs from "node:fs";
import path from "node:path";
import { Readable } from "node:stream";
import { after } from "node:test";
import { tmpDir } from "./helpers.mjs";
import { createCalendars } from "../frontend/preview/fake-calendars.js";

const REST = "http://casa.test/api";

/**
 * {call, home, store, model, sent, log, answers, site, people…}. call(tipo, mensagem, usuário): a resposta da rota, ou o erro com {code, message}.
 * answers[tipo] = (msg) => o que o Home Assistant responde. site(url, opções): a resposta de um endereço da internet (sem ela, a rede está fora).
 */
export async function liveApp({ cals = ["calendar.casa", "calendar.remedios"], share = {}, media = {}, env = {} } = {}) {
  const dir = tmpDir("cronologia-app-");
  const dirs = { data: path.join(dir, "data"), share: path.join(dir, "share"), media: path.join(dir, "media") };
  for (const d of Object.values(dirs)) fs.mkdirSync(d, { recursive: true });
  const write = (root, files) => {
    for (const [name, content] of Object.entries(files)) {
      fs.mkdirSync(path.dirname(path.join(root, name)), { recursive: true });
      fs.writeFileSync(path.join(root, name), typeof content === "string" || Buffer.isBuffer(content) ? content : JSON.stringify(content));
    }
  };
  write(dirs.share, share);
  write(dirs.media, media);
  delete process.env.SUPERVISOR_TOKEN;
  Object.assign(process.env, { DATA_DIR: dirs.data, SHARE_DIR: dirs.share, MEDIA_DIR: dirs.media, HA_REST_URL: REST, HA_WS_URL: "ws://casa.test/ws", HA_TOKEN: "dev", CRONOLOGIA_DEV: "", ...env });

  const model = createCalendars();
  for (const id of model.ids()) if (!cals.includes(id)) delete model.calendars[id];
  for (const id of cals) model.calendars[id] = { features: 7, ...model.calendars[id], events: [] };
  const app = { dirs, model, cals, sent: [], log: [], requests: [], answers: {}, subs: [], site: null, write: (files) => write(dirs.share, files) };
  for (const level of ["log", "error", "warn"]) {
    const original = console[level];
    console[level] = (...a) => app.log.push(a.join(" "));
    after(() => (console[level] = original));
  }
  const json = (body, status = 200) => new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });
  app.json = json;
  const network = globalThis.fetch;
  globalThis.fetch = async (address, options = {}) => {
    const url = new URL(String(address));
    app.requests.push({ url, options });
    const own = app.site && (await app.site(url, options));
    if (own) return own;
    const cal = url.href.startsWith(REST) && url.pathname.match(/\/calendars\/([^/]+)$/);
    if (cal) return json(model.occurrences(cal[1], Date.parse(url.searchParams.get("start")), Date.parse(url.searchParams.get("end"))).map((e) => ({ ...e, start: inRest(e.start), end: inRest(e.end) })));
    if (url.href.startsWith(REST)) return json({});
    throw new TypeError("fetch failed");
  };

  const context = await import("../rootfs/app/services/context.js");
  const wiring = await import("../rootfs/app/services/wiring.js");
  const calendars = await import("../rootfs/app/services/calendars.js");
  const { ROUTE_LIST, Session } = await import("../rootfs/app/routes/session.js");
  const { messagesLeft } = await import("../rootfs/app/services/alerts.js");
  const { sweep, findKey } = await import("../rootfs/app/services/attachments.js");
  const { RouteList } = await import("../rootfs/app/services/leave-notice.js");
  const { ha, store } = context;
  const { home } = wiring;
  app.quiet = { info() {}, warn() {}, error() {} };
  Object.assign(app, { context, wiring, calendars, ha, store, home });
  Object.assign(ha, { ready: true });
  ha.send = async (msg) => {
    app.sent.push(msg);
    if (app.answers[msg.type]) return app.answers[msg.type](msg);
    const { type, entity_id: cal, uid, event, recurrence_id: rid, recurrence_range: range } = msg;
    if (!type.startsWith("calendar/event/")) return null;
    const ev = event && { ...event, start: event.dtstart, end: event.dtend };
    if (type.endsWith("create")) model.create(cal, ev);
    else if (type.endsWith("delete")) model.remove(cal, { uid, recurrence_id: rid, recurrence_range: range });
    else model.update(cal, { uid, event: ev, recurrence_id: rid, recurrence_range: range });
    app.sync(cal);
    return null;
  };
  ha.sendNow = ha.send;
  ha.subscribe = (msg, onEvent, onError) => {
    const sub = { msg, onEvent, onError, ended: false, unsubscribe: () => (sub.ended = true) };
    app.subs.push(sub);
    return sub;
  };
  const occurrences = (msg) => model.occurrences(msg.entity_id, Date.parse(msg.start), Date.parse(msg.end));
  /** O Home Assistant diz a quem acompanha um calendário o que há nele agora. */
  app.sync = (cal) => {
    for (const s of app.subs) if (!s.ended && s.msg.type === "calendar/event/subscribe" && s.msg.entity_id === cal) s.onEvent({ events: occurrences(s.msg) });
  };
  // o que o server.js liga ao abrir
  store.anexos = context.files;
  Object.assign(home, { mirror: wiring.mirror, recados: messagesLeft, noites: wiring.nights, compras: wiring.purchases });
  const { house } = await import("../rootfs/app/services/swap-data.js");
  Object.assign(home.trocas, { casa: () => ({ ...house(), perto: calendars.readNearby, mandar: (msg) => ha.send(msg) }), anexos: context.files });
  Object.assign(home.agenda, { achar: findKey });
  Object.assign(home.sair, { achar: findKey, rotas: new RouteList({ shareDir: dirs.share, log: app.quiet, prazo: 200 }) });
  Object.assign(home.como, { achar: findKey });
  home.preparos.ligado = () => context.resolviaOn() && store.data.app.preparar_on === true;

  for (const id of cals) {
    calendars.setCalState(id, { entity_id: id, state: "off", attributes: { friendly_name: id, supported_features: model.calendars[id].features } });
    home.track(id);
    app.sync(id);
  }
  for (const t of home.tracked.values()) t.lido = true;
  home.rebuild();

  /** Uma tela aberta: o que chega nela, e o pedido dela, pelas mesmas rotas do servidor. */
  app.screen = (user = { id: "u-ana", name: "Ana" }) => {
    const heard = [];
    const on = {};
    const ws = { send: (text) => heard.push(JSON.parse(text)), on: (type, fn) => (on[type] ||= []).push(fn) };
    const session = new Session(ws, { "x-remote-user-id": user.id, "x-remote-user-display-name": user.name });
    let next = 0;
    const call = async (type, msg = {}) => {
      const id = ++next;
      await session.onMessage(JSON.stringify({ ...msg, id, type }));
      const answer = heard.find((m) => m.id === id && m.type !== "event");
      if (!answer) return undefined;
      if (answer.success === false) throw Object.assign(new Error(answer.error.message), answer.error);
      return answer.type === "pong" ? "pong" : answer.result;
    };
    return { call, heard, events: (id) => heard.filter((m) => m.type === "event" && (id == null || m.id === id)).map((m) => m.event), session, close: () => on.close.forEach((fn) => fn()) };
  };
  const { fromScreen } = await import("../rootfs/app/routes/http.js");
  /** Um pedido HTTP da tela: {status, headers, body (Buffer), json}. corpo: um objeto vai em JSON. */
  app.http = (method, address, { body = null, headers = {}, user = "u-ana" } = {}) =>
    new Promise((resolve) => {
      const raw = body == null || Buffer.isBuffer(body) || typeof body === "string" ? body : JSON.stringify(body);
      const req = Object.assign(Readable.from(raw == null || !raw.length ? [] : [Buffer.from(raw)]), { method, url: address, headers: { "x-remote-user-id": user, ...headers }, socket: { remoteAddress: "127.0.0.1" } });
      const res = {
        req,
        headersSent: false,
        on() {},
        setHeader() {},
        writeHead(status, more) {
          Object.assign(res, { headersSent: true, status, headers: more });
          return res;
        },
        end(content = "") {
          const out = Buffer.from(content);
          let json;
          if (/json/.test(String((res.headers || {})["Content-Type"] || (res.headers || {})["content-type"]))) json = JSON.parse(out.toString("utf8"));
          resolve({ status: res.status, headers: res.headers, body: out, json });
        },
      };
      fromScreen(req, res, new URL(address, "http://casa.test"));
    });
  const first = app.screen();
  app.call = first.call;
  app.routes = ROUTE_LIST;
  /** Um evento no calendário, como os da tela: o uid dele. */
  app.put = (cal, event) => {
    const before = new Set(model.calendars[cal].events.map((e) => e.uid));
    model.create(cal, { description: "", ...event });
    app.sync(cal);
    home.rebuild();
    return model.calendars[cal].events.find((e) => !before.has(e.uid)).uid;
  };
  app.stop = () => {
    store.flush({ version: false });
    globalThis.fetch = network;
    clearTimeout(sweep.timer);
    for (const t of home.tracked.values()) clearInterval(t.poll);
  };
  after(app.stop);
  return app;
}

const inRest = (v) => (String(v).length === 10 ? { date: v } : { dateTime: v });
