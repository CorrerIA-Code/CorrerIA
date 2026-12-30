// Um Google de mentira para os testes: o Google Agenda e o Google Tasks, com o que a documentação deles diz que eles conferem e fazem.
// Nenhuma conta de verdade. agendas: {id: {eventos: Map}}, listas: {id: [tarefas]}; pedidos: tudo o que chegou, em ordem.
import http from "node:http";
import { keyOf, withTimeZone, fromKey, isDay, writeOut, wall } from "../app/lib/calendar.js";
import { times } from "../app/lib/recurrence.js";

export const ACCESS = "acesso-de-uma-hora";
const failure = (code, ratio, more = {}) => Object.assign(new Error(ratio), { resposta: [code, { error: { code: code, message: ratio, errors: [{ reason: ratio }], ...more } }] });
const ofPoint = (p) => p.date || writeOut(wall(p.dateTime));
const inUTC = (t) => (isDay(t) ? t.replace(/-/g, "") : `${keyOf(new Date(withTimeZone(t)).toISOString().slice(0, 19))}Z`);
const pointOf = (t, timezone) => (isDay(t) ? { date: t } : { dateTime: withTimeZone(t), timeZone: timezone });
const NOT_WITH_MARK = ["iCalUID", "orderBy", "privateExtendedProperty", "q", "sharedExtendedProperty", "timeMin", "timeMax", "updatedMin"];

export async function connectGoogle({ porPagina: perPage = 1000 } = {}) {
  const g = { agendas: {}, listas: {}, pedidos: [], conta: 0, falhas: [], antes: null, acesso: ACCESS, vence: 0, porPagina: perPage };
  const notesDown = (e) => Object.assign(e, { mudou: ++g.conta });

  /** Um evento como o Google guarda. */
  g.put = (calendar, e) => {
    const a = (g.agendas[calendar] ||= { eventos: new Map(), pode: true });
    a.eventos.set(e.id, notesDown({ status: "confirmed", eventType: "default", ...structuredClone(e) }));
    return e.id;
  };
  g.tira = (calendar, id) => notesDown(Object.assign(g.agendas[calendar].eventos.get(id), { status: "cancelled" }));
  g.vivos = (calendar) => [...g.agendas[calendar].eventos.values()].filter((e) => e.status !== "cancelled" && !e.recurringEventId);

  /** As vezes de uma série, já com as mudadas; as canceladas só com `todas`. */
  g.vezes = (calendar, id, everyOne = false) => {
    const m = g.agendas[calendar].eventos.get(id), ini = ofPoint(m.start), lasts = wall(ofPoint(m.end)) - wall(ini), day = isDay(ini);
    const ruleDef = m.recurrence.find((l) => l.startsWith("RRULE:")), outside = m.recurrence.filter((l) => l.startsWith("EXDATE")).flatMap((l) => l.split(":")[1].split(","));
    const accounts = ruleDef ? [...times(wall(ini), ruleDef.slice(6), Date.UTC(2030, 0, 1))].map((v) => writeOut(v, day)) : [ini];
    for (const l of m.recurrence.filter((x) => x.startsWith("RDATE"))) accounts.push(...l.split(":")[1].split(",").map(fromKey));
    const l = [];
    for (const t of accounts) {
      if (outside.includes(keyOf(t))) continue;
      const iid = `${id}_${inUTC(t)}`, x = g.agendas[calendar].eventos.get(iid), { recurrence, ...rest } = m;
      const v = x || { ...rest, id: iid, recurringEventId: id, originalStartTime: pointOf(t, m.start.timeZone), start: pointOf(t, m.start.timeZone), end: pointOf(writeOut(new Date(+wall(t) + lasts), day), m.start.timeZone) };
      if (everyOne || v.status !== "cancelled") l.push(v);
    }
    return l;
  };

  function checks(e, newItem) {
    for (const p of [e.start, e.end]) {
      if (!p || !!p.date === !!p.dateTime) throw failure(400, "invalid");
      if (e.recurrence && p.dateTime && !p.timeZone) throw failure(400, "required");
    }
    if (!!e.start.date !== !!e.end.date) throw failure(400, "invalid");
    if (new Date(e.end.date || e.end.dateTime) < new Date(e.start.date || e.start.dateTime)) throw failure(400, "timeRangeEmpty");
    for (const l of e.recurrence || []) {
      if (!/^(RRULE|EXDATE|RDATE)/.test(l)) throw failure(400, "invalid");
      const end = /UNTIL=([^;]+)/.exec(l);
      if (end && !(e.start.date ? /^\d{8}$/ : /^\d{8}T\d{6}Z$/).test(end[1])) throw failure(400, "invalid");
      if (/COUNT=/.test(l) && end) throw failure(400, "invalid");
    }
    if (newItem && !/^[a-v0-9]{5,1024}$/.test(e.id)) throw failure(400, "invalid");
  }
  const merge = (e, m) => { // PATCH: null tira, um objeto se junta, uma lista troca
    for (const [k, v] of Object.entries(m)) {
      if (v === null) delete e[k];
      else if (v && typeof v === "object" && !Array.isArray(v)) merge((e[k] ||= {}), v);
      else e[k] = v;
    }
    return e;
  };

  function calendar(method, [cal, , id, timesOf], q, body) {
    const a = g.agendas[cal];
    if (!a) throw failure(404, "notFound");
    if (method !== "GET" && !a.pode) throw failure(403, "forbiddenForNonOrganizer");
    const page = (l) => {
      const src = Number(q.get("pageToken") || 0), until = src + Math.min(g.porPagina, Number(q.get("maxResults") || 250));
      return { items: structuredClone(l.slice(src, until)), ...(until < l.length ? { nextPageToken: String(until) } : { nextSyncToken: `marca-${g.conta}` }) };
    };
    if (!id && method === "GET") {
      const brand = q.get("syncToken");
      if (brand && NOT_WITH_MARK.some((k) => q.has(k))) throw failure(400, "invalid");
      if (brand && Number(brand.split("-")[1]) < g.vence) throw failure(410, "fullSyncRequired");
      const l = [...a.eventos.values()].filter((e) => (brand ? e.mudou > Number(brand.split("-")[1]) : e.status !== "cancelled" || (e.recurringEventId && a.eventos.get(e.recurringEventId).status !== "cancelled")));
      return page(l.map((e) => (e.status === "cancelled" ? { id: e.id, status: e.status, ...(e.recurringEventId ? { recurringEventId: e.recurringEventId, originalStartTime: e.originalStartTime } : {}) } : e)));
    }
    if (!id && method === "POST") {
      if (a.eventos.has(body.id)) throw failure(409, "duplicate");
      checks(body, true);
      g.put(cal, body);
      return a.eventos.get(body.id);
    }
    if (timesOf) return page(g.vezes(cal, id, q.get("showDeleted") === "true").filter((v) => (!q.has("timeMin") || new Date(v.end.date || v.end.dateTime) > new Date(q.get("timeMin"))) && (!q.has("timeMax") || new Date(v.start.date || v.start.dateTime) < new Date(q.get("timeMax")))));
    let e = a.eventos.get(id);
    if (!e && id.includes("_")) e = g.vezes(cal, id.split("_")[0], true).find((v) => v.id === id);
    if (!e) throw failure(404, "notFound");
    if (e.status === "cancelled" && method !== "GET") throw failure(410, "deleted");
    if (method === "GET") return e;
    if (method === "DELETE") return a.eventos.set(id, e), g.tira(cal, id), undefined;
    const newItem = merge(structuredClone(e), body);
    checks(newItem);
    if (e.recurrence && JSON.stringify(e.start) !== JSON.stringify(newItem.start)) for (const [k, x] of a.eventos) if (x.recurringEventId === id) a.eventos.delete(k); // a hora mudou: as mudadas à mão se perdem
    a.eventos.set(id, notesDown(newItem));
    return newItem;
  }

  const positions = (l) => l.forEach((t, i) => (t.position = String(i).padStart(20, "0")));
  function tasks(method, [itemList, , id, move], q, body) {
    const l = g.listas[itemList];
    if (!l) throw failure(404, "notFound");
    const finds = (x) => {
      const i = l.findIndex((t) => t.id === x);
      if (i < 0) throw failure(404, "notFound");
      return i;
    };
    const tidies = (t) => { // o prazo é só o dia, e a concluída some de quem não a pede
      if (t.due) t.due = `${t.due.slice(0, 10)}T00:00:00.000Z`;
      if (t.status === "completed") Object.assign(t, { completed: t.completed || new Date().toISOString(), hidden: true });
      else delete t.completed, delete t.hidden;
      return t;
    };
    if (!id && method === "GET") {
      const src = Number(q.get("pageToken") || 0), n = Math.min(100, g.porPagina, Number(q.get("maxResults") || 20));
      const v = l.filter((t) => (q.get("showCompleted") === "false" ? t.status !== "completed" : true) && (q.get("showHidden") === "true" || !t.hidden) && (!q.has("completedMin") || (t.completed && t.completed >= q.get("completedMin"))) && (!q.has("completedMax") || (t.completed && t.completed < q.get("completedMax"))));
      return { items: v.slice(src, src + n), ...(src + n < v.length ? { nextPageToken: String(src + n) } : {}) };
    }
    const put = (t, previous) => {
      l.splice(previous ? finds(previous) + 1 : 0, 0, t);
      while (previous && l[l.indexOf(t) + 1] && l[l.indexOf(t) + 1].parent === previous) { // as de dentro ficam com a tarefa delas
        const i = l.indexOf(t);
        [l[i], l[i + 1]] = [l[i + 1], l[i]];
      }
      positions(l);
      return t;
    };
    if (!id && method === "POST") return put(tidies({ id: `t${++g.conta}`, status: "needsAction", ...body }), q.get("previous"));
    const i = finds(id);
    if (move) {
      if (q.get("parent") && l.some((t) => t.parent === id)) throw failure(400, "invalid");
      const [t] = l.splice(i, 1);
      if (q.get("parent")) t.parent = q.get("parent");
      else delete t.parent;
      return put(t, q.get("previous"));
    }
    if (method === "DELETE") return void l.splice(i, 1);
    if (method === "PATCH") return (l[i] = tidies(merge(l[i], body)));
    return l[i];
  }
  g.tarefa = (itemList, t) => {
    const l = (g.listas[itemList] ||= []);
    l.push({ id: `t${++g.conta}`, status: "needsAction", ...t });
    positions(l);
    return l.at(-1).id;
  };

  const server = http.createServer(async (req, res) => {
    const parts = [];
    for await (const p of req) parts.push(p);
    const u = new URL(req.url, "http://g"), body = parts.length ? JSON.parse(Buffer.concat(parts).toString("utf8")) : undefined;
    g.pedidos.push({ metodo: req.method, caminho: decodeURIComponent(u.pathname), q: Object.fromEntries(u.searchParams), corpo: body });
    let r;
    try {
      if (g.antes) await g.antes(req.method, u, body);
      const f = g.falhas.findIndex((x) => x.quando(req.method, u, body));
      if (f >= 0) {
        const [x] = g.falhas.splice(f, 1);
        if (x.depois) await answer();
        if (x.mudo) return req.socket.destroy();
        throw failure(x.codigo, x.razao || "erro", x.mais);
      }
      await answer();
    } catch (e) {
      if (!e.resposta) throw e;
      r = e.resposta;
    }
    async function answer() {
      if (req.headers.authorization !== `Bearer ${g.acesso}`) throw failure(401, "authError");
      const c = /^\/calendar\/v3\/calendars\/(.+)$/.exec(u.pathname), t = /^\/tasks\/v1\/lists\/(.+)$/.exec(u.pathname);
      if (!c && !t) throw failure(404, "notFound");
      const p = (c || t)[1].split("/").map(decodeURIComponent);
      r = [200, (c ? calendar : tasks)(req.method, p, u.searchParams, body)];
    }
    res.writeHead(r[1] === undefined ? 204 : r[0], { "content-type": "application/json", ...(r[0] === 429 ? { "retry-after": "30" } : {}) });
    res.end(r[1] === undefined ? undefined : JSON.stringify(r[1]));
  });
  await new Promise((ok) => server.listen(0, "127.0.0.1", ok));
  g.url = `http://127.0.0.1:${server.address().port}`;
  /** Falha o próximo pedido em que `quando` der certo: codigo (e razao), ou mudo (não responde; depois: tinha feito). */
  g.falha = (when, d) => g.falhas.push({ quando: when, ...d });
  g.fechar = () => (server.close(), server.closeAllConnections());
  return g;
}
