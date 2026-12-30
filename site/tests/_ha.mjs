// Um Home Assistant de mentira para os testes do site: os logins da casa inventada, os serviços chamados e a pasta de mídia.
import http from "node:http";
import { accept } from "../app/lib/ws.js";

export const TOKEN = "token-da-casa-inventada";
export const NO_POWER = "token-de-quem-nao-administra";
export const LOGINS = [
  { id: "u-ana", name: "Ana", username: "ana", is_owner: true, is_active: true, system_generated: false, group_ids: ["system-admin"] },
  { id: "u-beto", name: "beto", username: "beto", is_owner: false, is_active: true, system_generated: false, group_ids: ["system-users"] },
  { id: "u-carla", name: "Carla", username: "carla", is_owner: false, is_active: true, system_generated: false, group_ids: ["system-users"] },
  { id: "u-velho", name: "Velho", username: "velho", is_owner: false, is_active: false, system_generated: false, group_ids: [] },
  { id: "u-supervisor", name: "Supervisor", is_owner: false, is_active: true, system_generated: true, group_ids: ["system-admin"] },
];

export async function connectHA(port = 0, where = "127.0.0.1") {
  const ha = { logins: LOGINS, servicos: [], subiu: [], saiu: [], comandos: [], pedidos: [], ligadas: new Set(), mudo: false, registro: [], itens: {}, eventos: {},
    estados: [{ entity_id: "person.ana", state: "home", attributes: { friendly_name: "Ana", user_id: "u-ana" } }] };
  const server = http.createServer(async (req, res) => {
    const parts = [];
    for await (const p of req) parts.push(p);
    const body = Buffer.concat(parts);
    ha.pedidos.push({ metodo: req.method, url: req.url, cab: req.headers, corpo: body });
    const answers = (status, d, hdr = {}) => {
      res.writeHead(status, { "content-type": "application/json", ...hdr });
      res.end(typeof d === "string" ? d : JSON.stringify(d));
    };
    if (req.headers.authorization !== `Bearer ${TOKEN}`) return answers(401, { message: "Unauthorized" });
    if (req.url === "/api/media_source/local_source/upload") {
      const t = body.toString("latin1");
      ha.subiu.push({ pasta: /name="media_content_id"\r\n\r\n([^\r]*)/.exec(t)[1], nome: /filename="([^"]*)"/.exec(t)[1], tipo: /Content-Type: ([^\r]*)/i.exec(t)[1] });
      return answers(200, { media_content_id: "x" });
    }
    const s = /^\/api\/services\/([^/]+)\/([^/?]+)/.exec(req.url);
    if (s) {
      ha.servicos.push({ dominio: s[1], servico: s[2], dados: JSON.parse(body.toString() || "{}"), midia: ha.subiu.length - ha.saiu.length });
      return answers(200, []);
    }
    if (req.url === "/api/states") return answers(200, ha.estados);
    if (req.url === "/api/services") return answers(200, [{ domain: "notify", services: { notify: {} } }]);
    const c = /^\/api\/calendars\/([^?]+)\?/.exec(req.url);
    if (c) return Array.isArray(ha.eventos[c[1]]) ? answers(200, ha.eventos[c[1]]) : answers(500, {});
    if (req.url === "/api/quebra") return req.socket.destroy();
    answers(200, { url: req.url, corpo: body.toString() }, { "set-cookie": "x=1", "x-do-ha": "sim" });
  });
  server.on("upgrade", (req, socket, head) => {
    const w = accept(req, socket, head);
    if (!w) return;
    let entered = false;
    ha.ligadas.add(w);
    w.on("fim", () => ha.ligadas.delete(w));
    w.enviar(JSON.stringify({ type: "auth_required", ha_version: "2026.12.1" }));
    w.on("mensagem", (m) => {
      if (typeof m !== "string") return w.enviar(Buffer.concat([Buffer.from([9]), m])); // o áudio volta com um byte na frente
      const d = JSON.parse(m);
      if (!entered) {
        entered = d.type === "auth" && [TOKEN, NO_POWER].includes(d.access_token) && d.access_token;
        w.enviar(JSON.stringify(entered ? { type: "auth_ok", ha_version: "2026.12.1" } : { type: "auth_invalid", message: "não" }));
        return entered || w.fechar();
      }
      ha.comandos.push({ ...d, mudo: ha.mudo, midia: ha.subiu.length - ha.saiu.length });
      if (ha.mudo) return;
      const ok = (result) => w.enviar(JSON.stringify({ id: d.id, type: "result", success: true, result }));
      if (d.type === "config/auth/list" && entered === NO_POWER) return w.enviar(JSON.stringify({ id: d.id, type: "result", success: false, error: { code: "unauthorized", message: "Unauthorized" } }));
      if (d.type === "config/auth/list") return ok(ha.logins);
      if (d.type === "get_states") return ok(ha.estados);
      if (/registry\/list$/.test(d.type)) return ok(ha.registro);
      if (d.type === "person/list") return ok({ storage: [{ id: "beto", name: "Beto", user_id: "u-beto" }], config: [] });
      if (d.type === "media_source/local_source/remove") ha.saiu.push(d.media_content_id);
      if (d.type === "todo/item/list") return ok({ items: ha.itens[d.entity_id] });
      if (d.type === "nao/existe") return w.enviar(JSON.stringify({ id: d.id, type: "result", success: false, error: { message: "Unknown command." } }));
      ok({ veio: d.type });
    });
  });
  await new Promise((ok) => server.listen(port, where, ok));
  ha.url = `http://127.0.0.1:${server.address().port}`;
  ha.fechar = () => {
    for (const w of ha.ligadas) w.fechar();
    server.close();
    server.closeAllConnections();
  };
  return ha;
}

if (process.argv[1].endsWith("_ha.mjs") && process.argv[2]) await connectHA(Number(process.argv[2]), "0.0.0.0"); // node tests/_ha.mjs 8123: sozinho, para o compose.test.yml
