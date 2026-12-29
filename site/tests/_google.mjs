// Um Google de mentira para os testes: o Google Agenda e o Google Tasks, com o que a documentação deles diz que eles conferem e fazem.
// Nenhuma conta de verdade. agendas: {id: {eventos: Map}}, listas: {id: [tarefas]}; pedidos: tudo o que chegou, em ordem.
import http from "node:http";
import { chaveDe, comFuso, deChave, ehDia, escrever, parede } from "../app/lib/calendar.js";
import { vezes } from "../app/lib/recurrence.js";

export const ACESSO = "acesso-de-uma-hora";
const falha = (codigo, razao, mais = {}) => Object.assign(new Error(razao), { resposta: [codigo, { error: { code: codigo, message: razao, errors: [{ reason: razao }], ...mais } }] });
const doPonto = (p) => p.date || escrever(parede(p.dateTime));
const emUTC = (t) => (ehDia(t) ? t.replace(/-/g, "") : `${chaveDe(new Date(comFuso(t)).toISOString().slice(0, 19))}Z`);
const pontoDe = (t, fuso) => (ehDia(t) ? { date: t } : { dateTime: comFuso(t), timeZone: fuso });
const NAO_COM_MARCA = ["iCalUID", "orderBy", "privateExtendedProperty", "q", "sharedExtendedProperty", "timeMin", "timeMax", "updatedMin"];

export async function ligarGoogle({ porPagina = 1000 } = {}) {
  const g = { agendas: {}, listas: {}, pedidos: [], conta: 0, falhas: [], antes: null, acesso: ACESSO, vence: 0, porPagina };
  const anota = (e) => Object.assign(e, { mudou: ++g.conta });

  /** Um evento como o Google guarda. */
  g.poe = (agenda, e) => {
    const a = (g.agendas[agenda] ||= { eventos: new Map(), pode: true });
    a.eventos.set(e.id, anota({ status: "confirmed", eventType: "default", ...structuredClone(e) }));
    return e.id;
  };
  g.tira = (agenda, id) => anota(Object.assign(g.agendas[agenda].eventos.get(id), { status: "cancelled" }));
  g.vivos = (agenda) => [...g.agendas[agenda].eventos.values()].filter((e) => e.status !== "cancelled" && !e.recurringEventId);

  /** As vezes de uma série, já com as mudadas; as canceladas só com `todas`. */
  g.vezes = (agenda, id, todas = false) => {
    const m = g.agendas[agenda].eventos.get(id), ini = doPonto(m.start), dura = parede(doPonto(m.end)) - parede(ini), dia = ehDia(ini);
    const regra = m.recurrence.find((l) => l.startsWith("RRULE:")), fora = m.recurrence.filter((l) => l.startsWith("EXDATE")).flatMap((l) => l.split(":")[1].split(","));
    const contas = regra ? [...vezes(parede(ini), regra.slice(6), Date.UTC(2030, 0, 1))].map((v) => escrever(v, dia)) : [ini];
    for (const l of m.recurrence.filter((x) => x.startsWith("RDATE"))) contas.push(...l.split(":")[1].split(",").map(deChave));
    const l = [];
    for (const t of contas) {
      if (fora.includes(chaveDe(t))) continue;
      const iid = `${id}_${emUTC(t)}`, x = g.agendas[agenda].eventos.get(iid), { recurrence, ...resto } = m;
      const v = x || { ...resto, id: iid, recurringEventId: id, originalStartTime: pontoDe(t, m.start.timeZone), start: pontoDe(t, m.start.timeZone), end: pontoDe(escrever(new Date(+parede(t) + dura), dia), m.start.timeZone) };
      if (todas || v.status !== "cancelled") l.push(v);
    }
    return l;
  };

  function confere(e, novo) {
    for (const p of [e.start, e.end]) {
      if (!p || !!p.date === !!p.dateTime) throw falha(400, "invalid");
      if (e.recurrence && p.dateTime && !p.timeZone) throw falha(400, "required");
    }
    if (!!e.start.date !== !!e.end.date) throw falha(400, "invalid");
    if (new Date(e.end.date || e.end.dateTime) < new Date(e.start.date || e.start.dateTime)) throw falha(400, "timeRangeEmpty");
    for (const l of e.recurrence || []) {
      if (!/^(RRULE|EXDATE|RDATE)/.test(l)) throw falha(400, "invalid");
      const fim = /UNTIL=([^;]+)/.exec(l);
      if (fim && !(e.start.date ? /^\d{8}$/ : /^\d{8}T\d{6}Z$/).test(fim[1])) throw falha(400, "invalid");
      if (/COUNT=/.test(l) && fim) throw falha(400, "invalid");
    }
    if (novo && !/^[a-v0-9]{5,1024}$/.test(e.id)) throw falha(400, "invalid");
  }
  const junta = (e, m) => { // PATCH: null tira, um objeto se junta, uma lista troca
    for (const [k, v] of Object.entries(m)) {
      if (v === null) delete e[k];
      else if (v && typeof v === "object" && !Array.isArray(v)) junta((e[k] ||= {}), v);
      else e[k] = v;
    }
    return e;
  };

  function agenda(metodo, [cal, , id, vezesDe], q, corpo) {
    const a = g.agendas[cal];
    if (!a) throw falha(404, "notFound");
    if (metodo !== "GET" && !a.pode) throw falha(403, "forbiddenForNonOrganizer");
    const pagina = (l) => {
      const de = Number(q.get("pageToken") || 0), ate = de + Math.min(g.porPagina, Number(q.get("maxResults") || 250));
      return { items: structuredClone(l.slice(de, ate)), ...(ate < l.length ? { nextPageToken: String(ate) } : { nextSyncToken: `marca-${g.conta}` }) };
    };
    if (!id && metodo === "GET") {
      const marca = q.get("syncToken");
      if (marca && NAO_COM_MARCA.some((k) => q.has(k))) throw falha(400, "invalid");
      if (marca && Number(marca.split("-")[1]) < g.vence) throw falha(410, "fullSyncRequired");
      const l = [...a.eventos.values()].filter((e) => (marca ? e.mudou > Number(marca.split("-")[1]) : e.status !== "cancelled" || (e.recurringEventId && a.eventos.get(e.recurringEventId).status !== "cancelled")));
      return pagina(l.map((e) => (e.status === "cancelled" ? { id: e.id, status: e.status, ...(e.recurringEventId ? { recurringEventId: e.recurringEventId, originalStartTime: e.originalStartTime } : {}) } : e)));
    }
    if (!id && metodo === "POST") {
      if (a.eventos.has(corpo.id)) throw falha(409, "duplicate");
      confere(corpo, true);
      g.poe(cal, corpo);
      return a.eventos.get(corpo.id);
    }
    if (vezesDe) return pagina(g.vezes(cal, id, q.get("showDeleted") === "true").filter((v) => (!q.has("timeMin") || new Date(v.end.date || v.end.dateTime) > new Date(q.get("timeMin"))) && (!q.has("timeMax") || new Date(v.start.date || v.start.dateTime) < new Date(q.get("timeMax")))));
    let e = a.eventos.get(id);
    if (!e && id.includes("_")) e = g.vezes(cal, id.split("_")[0], true).find((v) => v.id === id);
    if (!e) throw falha(404, "notFound");
    if (e.status === "cancelled" && metodo !== "GET") throw falha(410, "deleted");
    if (metodo === "GET") return e;
    if (metodo === "DELETE") return a.eventos.set(id, e), g.tira(cal, id), undefined;
    const novo = junta(structuredClone(e), corpo);
    confere(novo);
    if (e.recurrence && JSON.stringify(e.start) !== JSON.stringify(novo.start)) for (const [k, x] of a.eventos) if (x.recurringEventId === id) a.eventos.delete(k); // a hora mudou: as mudadas à mão se perdem
    a.eventos.set(id, anota(novo));
    return novo;
  }

  const posicoes = (l) => l.forEach((t, i) => (t.position = String(i).padStart(20, "0")));
  function tarefas(metodo, [lista, , id, move], q, corpo) {
    const l = g.listas[lista];
    if (!l) throw falha(404, "notFound");
    const acha = (x) => {
      const i = l.findIndex((t) => t.id === x);
      if (i < 0) throw falha(404, "notFound");
      return i;
    };
    const arruma = (t) => { // o prazo é só o dia, e a concluída some de quem não a pede
      if (t.due) t.due = `${t.due.slice(0, 10)}T00:00:00.000Z`;
      if (t.status === "completed") Object.assign(t, { completed: t.completed || new Date().toISOString(), hidden: true });
      else delete t.completed, delete t.hidden;
      return t;
    };
    if (!id && metodo === "GET") {
      const de = Number(q.get("pageToken") || 0), n = Math.min(100, g.porPagina, Number(q.get("maxResults") || 20));
      const v = l.filter((t) => (q.get("showCompleted") === "false" ? t.status !== "completed" : true) && (q.get("showHidden") === "true" || !t.hidden) && (!q.has("completedMin") || (t.completed && t.completed >= q.get("completedMin"))));
      return { items: v.slice(de, de + n), ...(de + n < v.length ? { nextPageToken: String(de + n) } : {}) };
    }
    const poe = (t, anterior) => {
      l.splice(anterior ? acha(anterior) + 1 : 0, 0, t);
      while (anterior && l[l.indexOf(t) + 1] && l[l.indexOf(t) + 1].parent === anterior) { // as de dentro ficam com a tarefa delas
        const i = l.indexOf(t);
        [l[i], l[i + 1]] = [l[i + 1], l[i]];
      }
      posicoes(l);
      return t;
    };
    if (!id && metodo === "POST") return poe(arruma({ id: `t${++g.conta}`, status: "needsAction", ...corpo }), q.get("previous"));
    const i = acha(id);
    if (move) {
      if (q.get("parent") && l.some((t) => t.parent === id)) throw falha(400, "invalid");
      const [t] = l.splice(i, 1);
      if (q.get("parent")) t.parent = q.get("parent");
      else delete t.parent;
      return poe(t, q.get("previous"));
    }
    if (metodo === "DELETE") return void l.splice(i, 1);
    if (metodo === "PATCH") return (l[i] = arruma(junta(l[i], corpo)));
    return l[i];
  }
  g.tarefa = (lista, t) => {
    const l = (g.listas[lista] ||= []);
    l.push({ id: `t${++g.conta}`, status: "needsAction", ...t });
    posicoes(l);
    return l.at(-1).id;
  };

  const servidor = http.createServer(async (req, res) => {
    const partes = [];
    for await (const p of req) partes.push(p);
    const u = new URL(req.url, "http://g"), corpo = partes.length ? JSON.parse(Buffer.concat(partes).toString("utf8")) : undefined;
    g.pedidos.push({ metodo: req.method, caminho: decodeURIComponent(u.pathname), q: Object.fromEntries(u.searchParams), corpo });
    let r;
    try {
      if (g.antes) await g.antes(req.method, u, corpo);
      const f = g.falhas.findIndex((x) => x.quando(req.method, u, corpo));
      if (f >= 0) {
        const [x] = g.falhas.splice(f, 1);
        if (x.depois) await responder();
        if (x.mudo) return req.socket.destroy();
        throw falha(x.codigo, x.razao || "erro", x.mais);
      }
      await responder();
    } catch (e) {
      if (!e.resposta) throw e;
      r = e.resposta;
    }
    async function responder() {
      if (req.headers.authorization !== `Bearer ${g.acesso}`) throw falha(401, "authError");
      const c = /^\/calendar\/v3\/calendars\/(.+)$/.exec(u.pathname), t = /^\/tasks\/v1\/lists\/(.+)$/.exec(u.pathname);
      if (!c && !t) throw falha(404, "notFound");
      const p = (c || t)[1].split("/").map(decodeURIComponent);
      r = [200, (c ? agenda : tarefas)(req.method, p, u.searchParams, corpo)];
    }
    res.writeHead(r[1] === undefined ? 204 : r[0], { "content-type": "application/json", ...(r[0] === 429 ? { "retry-after": "30" } : {}) });
    res.end(r[1] === undefined ? undefined : JSON.stringify(r[1]));
  });
  await new Promise((ok) => servidor.listen(0, "127.0.0.1", ok));
  g.url = `http://127.0.0.1:${servidor.address().port}`;
  /** Falha o próximo pedido em que `quando` der certo: codigo (e razao), ou mudo (não responde; depois: tinha feito). */
  g.falha = (quando, d) => g.falhas.push({ quando, ...d });
  g.fechar = () => (servidor.close(), servidor.closeAllConnections());
  return g;
}
