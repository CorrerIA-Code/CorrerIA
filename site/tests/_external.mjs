// A casa do site com contas de fora, para os testes do Google e do Outlook: a ponte de verdade, um app ligado por WebSocket e o relógio na mão.
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { montar } from "../app/lib/apps.js";
import { Casa } from "../app/lib/house.js";
import { Ponte } from "../app/lib/bridge.js";

process.env.TZ = "America/Sao_Paulo";
const CHAVE = "chave-de-teste-com-mais-de-24", MINUTO = 60000;
export const ate = async (f, ms = 4000) => {
  for (const fim = Date.now() + ms; !f(); await new Promise((ok) => setTimeout(ok, 5))) if (Date.now() > fim) throw new Error(`não chegou: ${f}`);
};

/** enderecos: os de mentira. contas(): o que o CorrerIA traz. version(serviço): a versão da API dele. */
export async function abrirFora(t, { enderecos, contas, version }) {
  const pasta = fs.mkdtempSync(path.join(os.tmpdir(), "fora-")), registro = [], log = (...x) => registro.push(x.join(" "));
  const c = { hora: Date.parse("2026-12-28T12:00:00-03:00"), pasta, registro };
  c.casa = new Casa(pasta, { modo: () => c.ponte.modo(), site: "https://casa.exemplo", fora: { enderecos, version, agora: () => c.hora, log } });
  c.ponte = new Ponte({ base: "site", chave: CHAVE, apps: montar({ segredo: "s" }), casa: c.casa, log });
  c.fora = c.casa.fora;
  await new Promise((ok) => c.ponte.servidor.listen(0, "127.0.0.1", ok));
  const onde = `127.0.0.1:${c.ponte.servidor.address().port}`;
  t.after(() => {
    c.casa.fechar();
    c.ponte.ligar("", "");
    c.ponte.servidor.close();
    c.ponte.servidor.closeAllConnections();
    fs.rmSync(pasta, { recursive: true, force: true });
  });
  c.pedir = async (metodo, caminho, d) => {
    const r = await fetch(`http://${onde}/core/api${caminho}`, { method: metodo, headers: { authorization: `Bearer ${CHAVE}` }, body: d === undefined ? undefined : typeof d === "string" ? d : JSON.stringify(d) });
    return [r.status, await r.json()];
  };
  /** O CorrerIA traz as escolhidas e o acesso. */
  c.traz = async (d = contas(c)) => (await c.pedir("POST", "/correria/agendas", { contas: d }))[1];
  c.parado = async () => { // ninguém lendo nem mudando
    for (let i = 0; i < 3; i++) {
      await new Promise((ok) => setTimeout(ok, 2));
      for (const v of c.fora.vivos.values()) await v.lendo, await v.fila;
    }
  };
  /** Passam uns minutos, e o site lê o que é hora de ler. */
  c.passa = async (min = 6) => {
    c.hora += min * MINUTO;
    c.fora.minuto();
    await c.parado();
  };
  c.estado = (id) => c.fora.estado().itens.find((x) => x.id === id);
  c.entre = (id, de, a) => c.casa.compromissos(id, de, a);
  c.ver = (id, de = "2026-12-01", a = "2027-02-01") => c.entre(id, de, a).map((e) => [e.start.slice(0, 16), e.summary]);
  // um app ligado
  const w = new WebSocket(`ws://${onde}/core/websocket`), veio = [];
  let n = 0, pronta = false;
  w.addEventListener("message", (ev) => {
    const d = JSON.parse(ev.data);
    if (d.type === "auth_required") w.send(JSON.stringify({ type: "auth", access_token: CHAVE }));
    else if (d.type === "auth_ok") pronta = true;
    else veio.push(...[].concat(d));
  });
  await ate(() => pronta);
  c.veio = veio;
  c.pede = async (type, d = {}) => {
    const id = ++n;
    w.send(JSON.stringify({ id, type, ...d }));
    await ate(() => veio.some((x) => x.id === id && x.type !== "event"), 25000);
    return veio.find((x) => x.id === id && x.type !== "event");
  };
  c.faz = async (type, d) => {
    const r = await c.pede(type, d);
    if (!r.success) throw Object.assign(new Error(r.error.message), { codigo: r.error.code });
    return r.result;
  };
  const evento = (tipo) => (cal, uid, event, vez, dali) => c.faz(`calendar/event/${tipo}`, { entity_id: cal, uid, ...(event ? { event } : {}), ...(vez ? { recurrence_id: vez } : {}), ...(dali ? { recurrence_range: "THISANDFUTURE" } : {}) });
  c.muda = evento("update");
  c.apaga = (cal, uid, vez, dali) => evento("delete")(cal, uid, null, vez, dali);
  c.cria = (cal, event) => c.faz("calendar/event/create", { entity_id: cal, event });
  c.servico = (nome, id, d = {}) => c.faz("call_service", { domain: "todo", service: nome, target: { entity_id: id }, service_data: d });
  return c;
}
