// Um Outlook de mentira para os testes (Microsoft Graph), com o que a documentação dele diz que ele confere e faz. Nenhuma conta de verdade.
// agendas: {id: {pode}}, eventos: Map(id → o compromisso, com tirados e mudados quando repete); pedidos: tudo o que chegou, em ordem.
// As repetições são contadas aqui, dia a dia, sem usar as contas do site; a hora da casa é a de São Paulo, 3 horas antes de Greenwich.
import http from "node:http";

export const ACESSO = "acesso-do-outlook";
const DIA = 86400000, SEMANA = ["sunday", "monday", "tuesday", "wednesday", "thursday", "friday", "saturday"], QUAL = ["first", "second", "third", "fourth"];
const FUSOS = { "E. South America Standard Time": 3, "America/Sao_Paulo": 3, UTC: 0 };
const falha = (codigo, razao) => Object.assign(new Error(razao), { resposta: [codigo, { error: { code: razao, message: razao } }] });
const dia = (ms) => new Date(ms).toISOString().slice(0, 10);
const doMes = (ms) => new Date(Date.UTC(new Date(ms).getUTCFullYear(), new Date(ms).getUTCMonth() + 1, 0)).getUTCDate();

/** Os dias em que a repetição cai, um a um. */
function* dias({ pattern: p, range: r }, ate) {
  const ini = Date.parse(r.startDate), d0 = new Date(ini), dom = ini - ((d0.getUTCDay() - SEMANA.indexOf(p.firstDayOfWeek || "sunday") + 7) % 7) * DIA;
  let n = 0;
  for (let t = ini; t <= ate && !(r.type === "endDate" && t > Date.parse(r.endDate)); t += DIA) {
    const d = new Date(t), meses = (d.getUTCFullYear() - d0.getUTCFullYear()) * 12 + d.getUTCMonth() - d0.getUTCMonth(), nome = SEMANA[d.getUTCDay()], anual = p.type.endsWith("Yearly");
    let cai;
    if (p.type === "daily") cai = ((t - ini) / DIA) % p.interval === 0;
    else if (p.type === "weekly") cai = p.daysOfWeek.includes(nome) && Math.floor((t - dom) / (7 * DIA)) % p.interval === 0;
    else {
      cai = anual ? d.getUTCMonth() + 1 === p.month && (d.getUTCFullYear() - d0.getUTCFullYear()) % p.interval === 0 : meses % p.interval === 0;
      if (cai && p.type.startsWith("absolute")) cai = d.getUTCDate() === Math.min(p.dayOfMonth, doMes(t));
      else if (cai) { // o n-ésimo dia do mês que é um destes
        const serve = [];
        for (let k = 1; k <= doMes(t); k++) if (p.daysOfWeek.includes(SEMANA[new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), k)).getUTCDay()])) serve.push(k);
        cai = (p.index === "last" ? serve.at(-1) : serve[QUAL.indexOf(p.index)]) === d.getUTCDate();
      }
    }
    if (!cai) continue;
    yield dia(t);
    if (r.type === "numbered" && ++n >= r.numberOfOccurrences) return;
  }
}

export async function ligarOutlook({ porPagina = 1000 } = {}) {
  const g = { agendas: {}, eventos: new Map(), pedidos: [], falhas: [], convites: [], acesso: ACESSO, porPagina, conta: 0, abertos: 0, maxAbertos: 0, demora: 1, esquece: true, transacoes: new Set() };
  /** {dateTime, timeZone} → ms de Greenwich; o dia todo fica à meia-noite sem fuso. */
  const ms = (p, todo) => {
    if (!(p.timeZone in FUSOS)) throw falha(400, "TimeZoneNotSupportedException");
    if (!/^\d{4}-\d\d-\d\dT\d\d:\d\d(:\d\d(\.\d+)?)?$/.test(p.dateTime)) throw falha(400, "RequestBodyRead");
    return Date.parse(`${p.dateTime.slice(0, 19)}Z`) + (todo ? 0 : FUSOS[p.timeZone] * 3600000);
  };
  const local = (t, todo) => dia(t - (todo ? 0 : 3 * 3600000));

  function confere(e) {
    if (e.fim < e.ini) throw falha(400, "ErrorPropertyValidationFailure");
    if (e.isAllDay && (e.ini % DIA || e.fim % DIA || e.fim === e.ini)) throw falha(400, "ErrorInvalidRequest");
    const r = e.recurrence;
    if (!r) return e;
    const p = r.pattern, quer = { daily: [], weekly: ["daysOfWeek"], absoluteMonthly: ["dayOfMonth"], relativeMonthly: ["daysOfWeek", "index"], absoluteYearly: ["dayOfMonth", "month"], relativeYearly: ["daysOfWeek", "index", "month"] }[p.type];
    if (!quer || !(p.interval >= 1) || quer.some((k) => !p[k]) || (p.daysOfWeek || []).some((d) => !SEMANA.includes(d))) throw falha(400, "ErrorInvalidRecurrencePattern");
    if (r.range.startDate !== local(e.ini, e.isAllDay)) throw falha(400, "ErrorInvalidRecurrenceRange");
    if (!["noEnd", "numbered", "endDate"].includes(r.range.type) || (r.range.type === "endDate" && !(r.range.endDate >= r.range.startDate)) || (r.range.type === "numbered" && !(r.range.numberOfOccurrences >= 1))) throw falha(400, "ErrorInvalidRecurrenceRange");
    return e;
  }
  function junta(e, c) {
    for (const k of ["subject", "location", "recurrence", "attendees", "categories", "showAs", "reminderMinutesBeforeStart", "isReminderOn", "sensitivity", "importance"]) if (c[k] !== undefined) e[k] = structuredClone(c[k]);
    if (c.isAllDay !== undefined) e.isAllDay = c.isAllDay;
    if (c.start) e.ini = ms(c.start, e.isAllDay);
    if (c.end) e.fim = ms(c.end, e.isAllDay);
    if (c.body) e.html = c.body.contentType === "text" ? c.body.content.replace(/&/g, "&amp;").replace(/\n/g, "<br>") : c.body.content;
    e.changeKey = `ck${++g.conta}`;
    return e;
  }
  /** Um compromisso como a pessoa pôs no Outlook. */
  g.poe = (agenda, c) => {
    const id = c.id || `AAMk/${++g.conta}+x=`, e = confere(junta({ id, agenda, html: "", isAllDay: false, responseStatus: { response: "organizer" }, tirados: new Set(), mudados: new Map() }, c));
    Object.assign(e, c.mais || {});
    g.eventos.set(id, e);
    return id;
  };
  g.vivos = (agenda) => [...g.eventos.values()].filter((e) => e.agenda === agenda);

  /** As vezes de uma série até `ate`, já com as mudadas. */
  g.vezes = (m, ate = Date.UTC(2030, 0, 1)) => [...dias(m.recurrence, ate)].filter((d) => !m.tirados.has(d)).map((d) => {
    const ini = Date.parse(d) + (m.ini - Date.parse(local(m.ini, m.isAllDay))), { recurrence, tirados, mudados, ...resto } = m;
    return { ...resto, id: `${m.id}_oc${d.replace(/-/g, "")}`, type: "occurrence", seriesMasterId: m.id, ini, fim: ini + m.fim - m.ini, original: ini, d, ...(m.mudados.has(d) ? { ...m.mudados.get(d), type: "exception" } : {}) };
  });

  /** Como o Graph devolve. */
  function saida(e, q, prefere) {
    const texto = /outlook\.body-content-type="text"/.test(prefere), p = (t) => ({ dateTime: `${new Date(t).toISOString().slice(0, 19)}.0000000`, timeZone: "UTC" });
    const s = {
      id: e.id, changeKey: e.changeKey, type: e.type || (e.recurrence ? "seriesMaster" : "singleInstance"), subject: e.subject || "", isAllDay: e.isAllDay, isCancelled: !!e.isCancelled, responseStatus: e.responseStatus,
      body: { contentType: texto ? "text" : "html", content: texto ? e.html.replace(/<br>/g, "\r\n").replace(/<[^>]+>/g, "").replace(/&amp;/g, "&") + (e.html ? "\r\n" : "") : `<html><body>${e.html}</body></html>` },
      location: { displayName: "", locationType: "default", ...e.location }, start: p(e.ini), end: p(e.fim), recurrence: e.recurrence || null, attendees: e.attendees || [], categories: e.categories || [], showAs: e.showAs || "busy",
      transactionId: e.transactionId || null, ...(e.seriesMasterId ? { seriesMasterId: e.seriesMasterId, originalStart: `${new Date(e.original).toISOString().slice(0, 19)}Z` } : {}),
    };
    const quais = q.get("$select");
    return quais ? Object.fromEntries(["id", ...quais.split(",")].filter((k) => k in s).map((k) => [k, s[k]])) : s;
  }

  function responder(req, u, corpo) {
    if (req.headers.authorization !== `Bearer ${g.acesso}`) throw falha(401, "InvalidAuthenticationToken");
    const metodo = req.method, q = u.searchParams, prefere = req.headers.prefer || "", partes = u.pathname.replace(/^\/v1\.0\/me\//, "").split("/").map(decodeURIComponent);
    const lista = (l) => {
      const n = Number(q.get("$top") || 10), de = Number(q.get("$skip") || 0), ate = de + Math.min(n, g.porPagina);
      if (!(n >= 1 && n <= 1000)) throw falha(400, "ErrorInvalidRequest");
      const mais = new URL(u);
      mais.searchParams.set("$skip", ate);
      return { value: l.slice(de, ate).map((e) => saida(e, q, prefere)), ...(ate < l.length ? { "@odata.nextLink": `${g.url}${mais.pathname.slice(5)}${mais.search}` } : {}) };
    };
    const janela = (l) => {
      const a = Date.parse(q.get("startDateTime")), b = Date.parse(q.get("endDateTime"));
      if (!(b > a) || b - a > 1825 * DIA) throw falha(400, "ErrorInvalidRequest");
      return l(b).filter((e) => (e.ini < b && e.fim > a) || (e.ini === e.fim && e.ini >= a && e.ini < b)).sort((x, y) => x.ini - y.ini);
    };
    if (partes[0] === "calendars") {
      const a = g.agendas[partes[1]];
      if (!a) throw falha(404, "ErrorItemNotFound");
      if (partes[2] === "calendarView") return lista(janela((b) => g.vivos(partes[1]).flatMap((e) => (e.recurrence ? g.vezes(e, b) : [e]))));
      if (!a.pode) throw falha(403, "ErrorAccessDenied");
      if (g.transacoes.has(corpo.transactionId)) throw falha(409, "ErrorDuplicateTransactionId");
      g.transacoes.add(corpo.transactionId);
      const id = g.poe(partes[1], { ...corpo, mais: { transactionId: corpo.transactionId } });
      if ((corpo.attendees || []).length) g.convites.push(id);
      return saida(g.eventos.get(id), q, prefere);
    }
    const [id, oc] = partes[1].split("_oc"), m = g.eventos.get(id), d = oc && `${oc.slice(0, 4)}-${oc.slice(4, 6)}-${oc.slice(6)}`;
    const e = m && oc ? g.vezes(m).find((x) => x.d === d) : m;
    if (!e) throw falha(404, "ErrorItemNotFound");
    if (partes[2] === "instances") return lista(janela((b) => g.vezes(m, b)));
    if (metodo === "GET") return saida(e, q, prefere);
    if (!g.agendas[m.agenda].pode) throw falha(403, "ErrorAccessDenied");
    if (metodo === "DELETE") return oc ? (m.tirados.add(d), m.mudados.delete(d), m.changeKey = `ck${++g.conta}`, undefined) : void g.eventos.delete(id);
    if (!oc) {
      const novo = confere(junta({ ...m }, corpo));
      if (g.esquece && ("recurrence" in corpo || corpo.start)) Object.assign(novo, { tirados: new Set(), mudados: new Map() }); // o pior caso: a repetição mudou, e os dias mudados e tirados voltam a ser como os outros
      g.eventos.set(id, novo);
      return saida(novo, q, prefere);
    }
    const { recurrence, tirados, mudados, ...base } = m, novo = confere(junta({ ...base, ini: e.ini, fim: e.fim, ...(m.mudados.get(d) || {}) }, corpo)), l = g.vezes(m), i = l.findIndex((x) => x.d === d), em = local(novo.ini, novo.isAllDay);
    if ((l[i - 1] && em <= local(l[i - 1].ini, m.isAllDay)) || (l[i + 1] && em >= local(l[i + 1].ini, m.isAllDay))) throw falha(400, "ErrorOccurrenceCrossingBoundary");
    m.mudados.set(d, Object.fromEntries(["subject", "location", "html", "ini", "fim", "isAllDay", "changeKey"].map((k) => [k, novo[k]])));
    m.changeKey = `ck${++g.conta}`;
    return saida(g.vezes(m).find((x) => x.d === d), q, prefere);
  }

  const servidor = http.createServer(async (req, res) => {
    const partes = [];
    for await (const p of req) partes.push(p);
    const u = new URL(req.url, "http://g"), corpo = partes.length ? JSON.parse(Buffer.concat(partes).toString("utf8")) : undefined;
    g.pedidos.push({ metodo: req.method, caminho: decodeURIComponent(u.pathname), q: Object.fromEntries(u.searchParams), corpo });
    g.maxAbertos = Math.max(g.maxAbertos, ++g.abertos);
    await new Promise((ok) => setTimeout(ok, g.demora));
    let r;
    try {
      const f = g.falhas.findIndex((x) => x.quando(req.method, u, corpo));
      if (f >= 0) {
        const [x] = g.falhas.splice(f, 1);
        if (x.depois) responder(req, u, corpo);
        if (x.mudo) return req.socket.destroy();
        throw falha(x.codigo, x.razao || "erro");
      }
      r = [200, responder(req, u, corpo)];
    } catch (e) {
      if (!e.resposta) throw e;
      r = e.resposta;
    } finally {
      g.abertos--;
    }
    res.writeHead(r[1] === undefined ? 204 : r[0], { "content-type": "application/json", ...(r[0] === 429 ? { "retry-after": "120" } : {}) });
    res.end(r[1] === undefined ? undefined : JSON.stringify(r[1]));
  });
  await new Promise((ok) => servidor.listen(0, "127.0.0.1", ok));
  g.url = `http://127.0.0.1:${servidor.address().port}/v1.0`;
  g.falha = (quando, d) => g.falhas.push({ quando, ...d });
  g.fechar = () => (servidor.close(), servidor.closeAllConnections());
  return g;
}
