// A casa do site com contas de fora, para os testes do Google e do Outlook: a ponte de verdade, um app ligado por WebSocket e o relógio na mão.
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { build } from "../app/lib/apps.js";
import { Home } from "../app/lib/house.js";
import { Bridge } from "../app/lib/bridge.js";

process.env.TZ = "America/Sao_Paulo";
const KEY = "chave-de-teste-com-mais-de-24", MINUTE = 60000;
export const until = async (f, ms = 4000) => {
  for (const end = Date.now() + ms; !f(); await new Promise((ok) => setTimeout(ok, 5))) if (Date.now() > end) throw new Error(`não chegou: ${f}`);
};

/** enderecos: os de mentira. contas(): o que o CorrerIA traz. version(serviço): a versão da API dele. */
export async function openOutside(t, { enderecos: addresses, contas: accounts, version }) {
  const folder = fs.mkdtempSync(path.join(os.tmpdir(), "fora-")), logger = [], log = (...x) => logger.push(x.join(" "));
  const c = { hora: Date.parse("2026-12-28T12:00:00-03:00"), pasta: folder, registro: logger };
  c.casa = new Home(folder, { modo: () => c.ponte.modo(), site: "https://casa.exemplo", fora: { enderecos: addresses, version, agora: () => c.hora, log } });
  c.ponte = new Bridge({ base: "site", chave: KEY, apps: build({ segredo: "s" }), casa: c.casa, log });
  c.fora = c.casa.fora;
  await new Promise((ok) => c.ponte.servidor.listen(0, "127.0.0.1", ok));
  const where = `127.0.0.1:${c.ponte.servidor.address().port}`;
  t.after(() => {
    c.casa.fechar();
    c.ponte.ligar("", "");
    c.ponte.servidor.close();
    c.ponte.servidor.closeAllConnections();
    fs.rmSync(folder, { recursive: true, force: true });
  });
  c.pedir = async (method, path, d) => {
    const r = await fetch(`http://${where}/core/api${path}`, { method: method, headers: { authorization: `Bearer ${KEY}` }, body: d === undefined ? undefined : typeof d === "string" ? d : JSON.stringify(d) });
    return [r.status, await r.json()];
  };
  /** O CorrerIA traz as escolhidas e o acesso. */
  c.brings = async (d = accounts(c)) => (await c.pedir("POST", "/correria/agendas", { contas: d }))[1];
  c.parado = async () => { // ninguém lendo nem mudando
    for (let i = 0; i < 3; i++) {
      await new Promise((ok) => setTimeout(ok, 2));
      for (const v of c.fora.vivos.values()) await v.lendo, await v.fila;
    }
  };
  /** Passam uns minutos, e o site lê o que é hora de ler. */
  c.passes = async (min = 6) => {
    c.hora += min * MINUTE;
    c.fora.minute();
    await c.parado();
  };
  c.estado = (id) => c.fora.estado().itens.find((x) => x.id === id);
  c.between = (id, src, a) => c.casa.compromissos(id, src, a);
  c.view = (id, src = "2026-12-01", a = "2027-02-01") => c.between(id, src, a).map((e) => [e.start.slice(0, 16), e.summary]);
  // um app ligado
  const w = new WebSocket(`ws://${where}/core/websocket`), came = [];
  let n = 0, ready = false;
  w.addEventListener("message", (ev) => {
    const d = JSON.parse(ev.data);
    if (d.type === "auth_required") w.send(JSON.stringify({ type: "auth", access_token: KEY }));
    else if (d.type === "auth_ok") ready = true;
    else came.push(...[].concat(d));
  });
  await until(() => ready);
  c.veio = came;
  c.pede = async (type, d = {}) => {
    const id = ++n;
    w.send(JSON.stringify({ id, type, ...d }));
    await until(() => came.some((x) => x.id === id && x.type !== "event"), 25000);
    return came.find((x) => x.id === id && x.type !== "event");
  };
  c.faz = async (type, d) => {
    const r = await c.pede(type, d);
    if (!r.success) throw Object.assign(new Error(r.error.message), { codigo: r.error.code });
    return r.result;
  };
  const event = (kind) => (cal, uid, event, occasion, fromThere) => c.faz(`calendar/event/${kind}`, { entity_id: cal, uid, ...(event ? { event } : {}), ...(occasion ? { recurrence_id: occasion } : {}), ...(fromThere ? { recurrence_range: "THISANDFUTURE" } : {}) });
  c.muda = event("update");
  c.deletes = (cal, uid, occasion, fromThere) => event("delete")(cal, uid, null, occasion, fromThere);
  c.creates = (cal, event) => c.faz("calendar/event/create", { entity_id: cal, event });
  c.servico = (name, id, d = {}) => c.faz("call_service", { domain: "todo", service: name, target: { entity_id: id }, service_data: d });
  return c;
}
