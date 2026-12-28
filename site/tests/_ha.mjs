// Um Home Assistant de mentira para os testes do site: os logins da casa inventada, os serviços chamados e a pasta de mídia.
import http from "node:http";
import { aceitar } from "../app/lib/ws.js";

export const TOKEN = "token-da-casa-inventada";
export const SEM_PODER = "token-de-quem-nao-administra";
export const LOGINS = [
  { id: "u-ana", name: "Ana", username: "ana", is_owner: true, is_active: true, system_generated: false, group_ids: ["system-admin"] },
  { id: "u-beto", name: "beto", username: "beto", is_owner: false, is_active: true, system_generated: false, group_ids: ["system-users"] },
  { id: "u-carla", name: "Carla", username: "carla", is_owner: false, is_active: true, system_generated: false, group_ids: ["system-users"] },
  { id: "u-velho", name: "Velho", username: "velho", is_owner: false, is_active: false, system_generated: false, group_ids: [] },
  { id: "u-supervisor", name: "Supervisor", is_owner: false, is_active: true, system_generated: true, group_ids: ["system-admin"] },
];

export async function ligarHA(porta = 0, onde = "127.0.0.1") {
  const ha = { logins: LOGINS, servicos: [], subiu: [], saiu: [], comandos: [], pedidos: [], ligadas: new Set(), mudo: false, registro: [], itens: {}, eventos: {},
    estados: [{ entity_id: "person.ana", state: "home", attributes: { friendly_name: "Ana", user_id: "u-ana" } }] };
  const servidor = http.createServer(async (req, res) => {
    const partes = [];
    for await (const p of req) partes.push(p);
    const corpo = Buffer.concat(partes);
    ha.pedidos.push({ metodo: req.method, url: req.url, cab: req.headers, corpo });
    const responde = (status, d, cab = {}) => {
      res.writeHead(status, { "content-type": "application/json", ...cab });
      res.end(typeof d === "string" ? d : JSON.stringify(d));
    };
    if (req.headers.authorization !== `Bearer ${TOKEN}`) return responde(401, { message: "Unauthorized" });
    if (req.url === "/api/media_source/local_source/upload") {
      const t = corpo.toString("latin1");
      ha.subiu.push({ pasta: /name="media_content_id"\r\n\r\n([^\r]*)/.exec(t)[1], nome: /filename="([^"]*)"/.exec(t)[1], tipo: /Content-Type: ([^\r]*)/i.exec(t)[1] });
      return responde(200, { media_content_id: "x" });
    }
    const s = /^\/api\/services\/([^/]+)\/([^/?]+)/.exec(req.url);
    if (s) {
      ha.servicos.push({ dominio: s[1], servico: s[2], dados: JSON.parse(corpo.toString() || "{}"), midia: ha.subiu.length - ha.saiu.length });
      return responde(200, []);
    }
    if (req.url === "/api/states") return responde(200, ha.estados);
    if (req.url === "/api/services") return responde(200, [{ domain: "notify", services: { notify: {} } }]);
    const c = /^\/api\/calendars\/([^?]+)\?/.exec(req.url);
    if (c) return Array.isArray(ha.eventos[c[1]]) ? responde(200, ha.eventos[c[1]]) : responde(500, {});
    if (req.url === "/api/quebra") return req.socket.destroy();
    responde(200, { url: req.url, corpo: corpo.toString() }, { "set-cookie": "x=1", "x-do-ha": "sim" });
  });
  servidor.on("upgrade", (req, socket, head) => {
    const w = aceitar(req, socket, head);
    if (!w) return;
    let entrou = false;
    ha.ligadas.add(w);
    w.on("fim", () => ha.ligadas.delete(w));
    w.enviar(JSON.stringify({ type: "auth_required", ha_version: "2026.12.1" }));
    w.on("mensagem", (m) => {
      if (typeof m !== "string") return w.enviar(Buffer.concat([Buffer.from([9]), m])); // o áudio volta com um byte na frente
      const d = JSON.parse(m);
      if (!entrou) {
        entrou = d.type === "auth" && [TOKEN, SEM_PODER].includes(d.access_token) && d.access_token;
        w.enviar(JSON.stringify(entrou ? { type: "auth_ok", ha_version: "2026.12.1" } : { type: "auth_invalid", message: "não" }));
        return entrou || w.fechar();
      }
      ha.comandos.push({ ...d, mudo: ha.mudo, midia: ha.subiu.length - ha.saiu.length });
      if (ha.mudo) return;
      const ok = (result) => w.enviar(JSON.stringify({ id: d.id, type: "result", success: true, result }));
      if (d.type === "config/auth/list" && entrou === SEM_PODER) return w.enviar(JSON.stringify({ id: d.id, type: "result", success: false, error: { code: "unauthorized", message: "Unauthorized" } }));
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
  await new Promise((ok) => servidor.listen(porta, onde, ok));
  ha.url = `http://127.0.0.1:${servidor.address().port}`;
  ha.fechar = () => {
    for (const w of ha.ligadas) w.fechar();
    servidor.close();
    servidor.closeAllConnections();
  };
  return ha;
}

if (process.argv[1].endsWith("_ha.mjs") && process.argv[2]) await ligarHA(Number(process.argv[2]), "0.0.0.0"); // node tests/_ha.mjs 8123: sozinho, para o compose.teste.yml
