// Um Outlook de mentira para os testes (Microsoft Graph), com o que a documentação dele diz que ele confere e faz. Nenhuma conta de verdade.
// agendas: {id: {pode}}, eventos: Map(id → o compromisso, com tirados e mudados quando repete); pedidos: tudo o que chegou, em ordem.
// As repetições são contadas aqui, dia a dia, sem usar as contas do site; a hora da casa é a de São Paulo, 3 horas antes de Greenwich.
import http from "node:http";

export const ACCESS = "acesso-do-outlook";
const DAY = 86400000, WEEK = ["sunday", "monday", "tuesday", "wednesday", "thursday", "friday", "saturday"], WHICH = ["first", "second", "third", "fourth"];
const TIMEZONES = { "E. South America Standard Time": 3, "America/Sao_Paulo": 3, UTC: 0 };
const failure = (code, ratio) => Object.assign(new Error(ratio), { resposta: [code, { error: { code: ratio, message: ratio } }] });
const day = (ms) => new Date(ms).toISOString().slice(0, 10);
const ofMonth = (ms) => new Date(Date.UTC(new Date(ms).getUTCFullYear(), new Date(ms).getUTCMonth() + 1, 0)).getUTCDate();

/** Os dias em que a repetição cai, um a um. */
function* days({ pattern: p, range: r }, until) {
  const ini = Date.parse(r.startDate), d0 = new Date(ini), dom = ini - ((d0.getUTCDay() - WEEK.indexOf(p.firstDayOfWeek || "sunday") + 7) % 7) * DAY;
  let n = 0;
  for (let t = ini; t <= until && !(r.type === "endDate" && t > Date.parse(r.endDate)); t += DAY) {
    const d = new Date(t), months = (d.getUTCFullYear() - d0.getUTCFullYear()) * 12 + d.getUTCMonth() - d0.getUTCMonth(), name = WEEK[d.getUTCDay()], yearly = p.type.endsWith("Yearly");
    let falls;
    if (p.type === "daily") falls = ((t - ini) / DAY) % p.interval === 0;
    else if (p.type === "weekly") falls = p.daysOfWeek.includes(name) && Math.floor((t - dom) / (7 * DAY)) % p.interval === 0;
    else {
      falls = yearly ? d.getUTCMonth() + 1 === p.month && (d.getUTCFullYear() - d0.getUTCFullYear()) % p.interval === 0 : months % p.interval === 0;
      if (falls && p.type.startsWith("absolute")) falls = d.getUTCDate() === Math.min(p.dayOfMonth, ofMonth(t));
      else if (falls) { // o n-ésimo dia do mês que é um destes
        const serve = [];
        for (let k = 1; k <= ofMonth(t); k++) if (p.daysOfWeek.includes(WEEK[new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), k)).getUTCDay()])) serve.push(k);
        falls = (p.index === "last" ? serve.at(-1) : serve[WHICH.indexOf(p.index)]) === d.getUTCDate();
      }
    }
    if (!falls) continue;
    yield day(t);
    if (r.type === "numbered" && ++n >= r.numberOfOccurrences) return;
  }
}

export async function connectOutlook({ porPagina: perPage = 1000 } = {}) {
  const g = { agendas: {}, eventos: new Map(), pedidos: [], falhas: [], convites: [], acesso: ACCESS, porPagina: perPage, conta: 0, abertos: 0, maxAbertos: 0, demora: 1, esquece: true, transacoes: new Set() };
  /** {dateTime, timeZone} → ms de Greenwich; o dia todo fica à meia-noite sem fuso. */
  const ms = (p, todo) => {
    if (!(p.timeZone in TIMEZONES)) throw failure(400, "TimeZoneNotSupportedException");
    if (!/^\d{4}-\d\d-\d\dT\d\d:\d\d(:\d\d(\.\d+)?)?$/.test(p.dateTime)) throw failure(400, "RequestBodyRead");
    return Date.parse(`${p.dateTime.slice(0, 19)}Z`) + (todo ? 0 : TIMEZONES[p.timeZone] * 3600000);
  };
  const local = (t, todo) => day(t - (todo ? 0 : 3 * 3600000));

  function checks(e) {
    if (e.fim < e.ini) throw failure(400, "ErrorPropertyValidationFailure");
    if (e.isAllDay && (e.ini % DAY || e.fim % DAY || e.fim === e.ini)) throw failure(400, "ErrorInvalidRequest");
    const r = e.recurrence;
    if (!r) return e;
    const p = r.pattern, wants = { daily: [], weekly: ["daysOfWeek"], absoluteMonthly: ["dayOfMonth"], relativeMonthly: ["daysOfWeek", "index"], absoluteYearly: ["dayOfMonth", "month"], relativeYearly: ["daysOfWeek", "index", "month"] }[p.type];
    if (!wants || !(p.interval >= 1) || wants.some((k) => !p[k]) || (p.daysOfWeek || []).some((d) => !WEEK.includes(d))) throw failure(400, "ErrorInvalidRecurrencePattern");
    if (r.range.startDate !== local(e.ini, e.isAllDay)) throw failure(400, "ErrorInvalidRecurrenceRange");
    if (!["noEnd", "numbered", "endDate"].includes(r.range.type) || (r.range.type === "endDate" && !(r.range.endDate >= r.range.startDate)) || (r.range.type === "numbered" && !(r.range.numberOfOccurrences >= 1))) throw failure(400, "ErrorInvalidRecurrenceRange");
    return e;
  }
  function merge(e, c) {
    for (const k of ["subject", "location", "recurrence", "attendees", "categories", "showAs", "reminderMinutesBeforeStart", "isReminderOn", "sensitivity", "importance"]) if (c[k] !== undefined) e[k] = structuredClone(c[k]);
    if (c.isAllDay !== undefined) e.isAllDay = c.isAllDay;
    if (c.start) e.ini = ms(c.start, e.isAllDay);
    if (c.end) e.fim = ms(c.end, e.isAllDay);
    if (c.body) e.html = c.body.contentType === "text" ? c.body.content.replace(/&/g, "&amp;").replace(/\n/g, "<br>") : c.body.content;
    e.changeKey = `ck${++g.conta}`;
    return e;
  }
  /** Um compromisso como a pessoa pôs no Outlook. */
  g.put = (calendar, c) => {
    const id = c.id || `AAMk/${++g.conta}+x=`, e = checks(merge({ id, agenda: calendar, html: "", isAllDay: false, responseStatus: { response: "organizer" }, tirados: new Set(), mudados: new Map() }, c));
    Object.assign(e, c.mais || {});
    g.eventos.set(id, e);
    return id;
  };
  g.vivos = (calendar) => [...g.eventos.values()].filter((e) => e.agenda === calendar);

  /** As vezes de uma série até `ate`, já com as mudadas. */
  g.vezes = (m, until = Date.UTC(2030, 0, 1)) => [...days(m.recurrence, until)].filter((d) => !m.tirados.has(d)).map((d) => {
    const ini = Date.parse(d) + (m.ini - Date.parse(local(m.ini, m.isAllDay))), { recurrence, tirados: removedItems, mudados: changedItems, ...rest } = m;
    return { ...rest, id: `${m.id}_oc${d.replace(/-/g, "")}`, type: "occurrence", seriesMasterId: m.id, ini, fim: ini + m.fim - m.ini, original: ini, d, ...(m.mudados.has(d) ? { ...m.mudados.get(d), type: "exception" } : {}) };
  });

  /** Como o Graph devolve. */
  function exit(e, q, prefers) {
    const text = /outlook\.body-content-type="text"/.test(prefers), p = (t) => ({ dateTime: `${new Date(t).toISOString().slice(0, 19)}.0000000`, timeZone: "UTC" });
    const s = {
      id: e.id, changeKey: e.changeKey, type: e.type || (e.recurrence ? "seriesMaster" : "singleInstance"), subject: e.subject || "", isAllDay: e.isAllDay, isCancelled: !!e.isCancelled, responseStatus: e.responseStatus,
      body: { contentType: text ? "text" : "html", content: text ? e.html.replace(/<br>/g, "\r\n").replace(/<[^>]+>/g, "").replace(/&amp;/g, "&") + (e.html ? "\r\n" : "") : `<html><body>${e.html}</body></html>` },
      location: { displayName: "", locationType: "default", ...e.location }, start: p(e.ini), end: p(e.fim), recurrence: e.recurrence || null, attendees: e.attendees || [], categories: e.categories || [], showAs: e.showAs || "busy",
      transactionId: e.transactionId || null, ...(e.seriesMasterId ? { seriesMasterId: e.seriesMasterId, originalStart: `${new Date(e.original).toISOString().slice(0, 19)}Z` } : {}),
    };
    const whichOnes = q.get("$select");
    return whichOnes ? Object.fromEntries(["id", ...whichOnes.split(",")].filter((k) => k in s).map((k) => [k, s[k]])) : s;
  }

  function answer(req, u, body) {
    if (req.headers.authorization !== `Bearer ${g.acesso}`) throw failure(401, "InvalidAuthenticationToken");
    const method = req.method, q = u.searchParams, prefers = req.headers.prefer || "", parts = u.pathname.replace(/^\/v1\.0\/me\//, "").split("/").map(decodeURIComponent);
    const itemList = (l) => {
      const n = Number(q.get("$top") || 10), src = Number(q.get("$skip") || 0), until = src + Math.min(n, g.porPagina);
      if (!(n >= 1 && n <= 1000)) throw failure(400, "ErrorInvalidRequest");
      const more = new URL(u);
      more.searchParams.set("$skip", until);
      return { value: l.slice(src, until).map((e) => exit(e, q, prefers)), ...(until < l.length ? { "@odata.nextLink": `${g.url}${more.pathname.slice(5)}${more.search}` } : {}) };
    };
    const dialog = (l) => {
      const a = Date.parse(q.get("startDateTime")), b = Date.parse(q.get("endDateTime"));
      if (!(b > a) || b - a > 1825 * DAY) throw failure(400, "ErrorInvalidRequest");
      return l(b).filter((e) => (e.ini < b && e.fim > a) || (e.ini === e.fim && e.ini >= a && e.ini < b)).sort((x, y) => x.ini - y.ini);
    };
    if (parts[0] === "calendars") {
      const a = g.agendas[parts[1]];
      if (!a) throw failure(404, "ErrorItemNotFound");
      if (parts[2] === "calendarView") return itemList(dialog((b) => g.vivos(parts[1]).flatMap((e) => (e.recurrence ? g.vezes(e, b) : [e]))));
      if (parts[2] === "events" && method === "GET") { // os avulsos e as séries, sem as vezes
        const before = /^start\/dateTime (lt|ge) '([\d:T-]{19})'$/.exec(q.get("$filter"));
        if (!before) throw failure(400, "ErrorInvalidUrlQueryFilter");
        return itemList(g.vivos(parts[1]).filter((e) => (e.ini < Date.parse(`${before[2]}Z`)) === (before[1] === "lt")));
      }
      if (!a.pode) throw failure(403, "ErrorAccessDenied");
      if (g.transacoes.has(body.transactionId)) throw failure(409, "ErrorDuplicateTransactionId");
      g.transacoes.add(body.transactionId);
      const id = g.put(parts[1], { ...body, mais: { transactionId: body.transactionId } });
      if ((body.attendees || []).length) g.convites.push(id);
      return exit(g.eventos.get(id), q, prefers);
    }
    const [id, oc] = parts[1].split("_oc"), m = g.eventos.get(id), d = oc && `${oc.slice(0, 4)}-${oc.slice(4, 6)}-${oc.slice(6)}`;
    const e = m && oc ? g.vezes(m).find((x) => x.d === d) : m;
    if (!e) throw failure(404, "ErrorItemNotFound");
    if (parts[2] === "instances") return itemList(dialog((b) => g.vezes(m, b)));
    if (method === "GET") return exit(e, q, prefers);
    if (!g.agendas[m.agenda].pode) throw failure(403, "ErrorAccessDenied");
    if (method === "DELETE") return oc ? (m.tirados.add(d), m.mudados.delete(d), m.changeKey = `ck${++g.conta}`, undefined) : void g.eventos.delete(id);
    if (!oc) {
      const newItem = checks(merge({ ...m }, body));
      if (g.esquece && ("recurrence" in body || body.start)) Object.assign(newItem, { tirados: new Set(), mudados: new Map() }); // o pior caso: a repetição mudou, e os dias mudados e tirados voltam a ser como os outros
      g.eventos.set(id, newItem);
      return exit(newItem, q, prefers);
    }
    const { recurrence, tirados: removedItems, mudados: changedItems, ...base } = m, newItem = checks(merge({ ...base, ini: e.ini, fim: e.fim, ...(m.mudados.get(d) || {}) }, body)), l = g.vezes(m), i = l.findIndex((x) => x.d === d), at = local(newItem.ini, newItem.isAllDay);
    if ((l[i - 1] && at <= local(l[i - 1].ini, m.isAllDay)) || (l[i + 1] && at >= local(l[i + 1].ini, m.isAllDay))) throw failure(400, "ErrorOccurrenceCrossingBoundary");
    m.mudados.set(d, Object.fromEntries(["subject", "location", "html", "ini", "fim", "isAllDay", "changeKey"].map((k) => [k, newItem[k]])));
    m.changeKey = `ck${++g.conta}`;
    return exit(g.vezes(m).find((x) => x.d === d), q, prefers);
  }

  const server = http.createServer(async (req, res) => {
    const parts = [];
    for await (const p of req) parts.push(p);
    const u = new URL(req.url, "http://g"), body = parts.length ? JSON.parse(Buffer.concat(parts).toString("utf8")) : undefined;
    g.pedidos.push({ metodo: req.method, caminho: decodeURIComponent(u.pathname), q: Object.fromEntries(u.searchParams), corpo: body });
    g.maxAbertos = Math.max(g.maxAbertos, ++g.abertos);
    await new Promise((ok) => setTimeout(ok, g.demora));
    let r;
    try {
      const f = g.falhas.findIndex((x) => x.quando(req.method, u, body));
      if (f >= 0) {
        const [x] = g.falhas.splice(f, 1);
        if (x.depois) answer(req, u, body);
        if (x.mudo) return req.socket.destroy();
        throw failure(x.codigo, x.razao || "erro");
      }
      r = [200, answer(req, u, body)];
    } catch (e) {
      if (!e.resposta) throw e;
      r = e.resposta;
    } finally {
      g.abertos--;
    }
    res.writeHead(r[1] === undefined ? 204 : r[0], { "content-type": "application/json", ...(r[0] === 429 ? { "retry-after": "120" } : {}) });
    res.end(r[1] === undefined ? undefined : JSON.stringify(r[1]));
  });
  await new Promise((ok) => server.listen(0, "127.0.0.1", ok));
  g.url = `http://127.0.0.1:${server.address().port}/v1.0`;
  g.falha = (when, d) => g.falhas.push({ quando: when, ...d });
  g.fechar = () => (server.close(), server.closeAllConnections());
  return g;
}
