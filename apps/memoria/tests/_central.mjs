// Um CorrerIA inventado, para o Gravar conversa: o central.json na pasta share e a rota que escreve o que ouviu, com as vozes. `falas` diz a
// resposta de cada parte; `status` diferente de 200 é uma falha.
import fs from "node:fs";
import http from "node:http";
import path from "node:path";

export async function hubWithVoices(share, { segundos: seconds = 390, falas: speeches = () => [{ voz: 0, texto: "Bom dia, Ana." }, { voz: 1, texto: "Bom dia, doutora." }] } = {}) {
  const s = { pedidos: [], status: 200, falas: speeches, espera: null };
  const srv = http.createServer((req, res) => {
    const parts = [];
    req.on("data", (d) => parts.push(d));
    req.on("end", async () => {
      const body = JSON.parse(Buffer.concat(parts).toString("utf8"));
      const bytes = Buffer.from(body.audio || "", "base64").length;
      s.pedidos.push({ url: req.url, chave: req.headers.authorization, app: req.headers["x-app"], vozes: body.vozes, bytes });
      if (s.espera) await s.espera;
      const out = s.status === 200 ? { vozes: s.falas(s.pedidos.length, bytes), modelo: "m", uso: { entrada: 100, saida: 20, custo_usd: 0.002 } } : { erro: s.erro || "O Google não respondeu.", codigo: s.codigo || "ia" };
      res.writeHead(s.status, { "content-type": "application/json" });
      res.end(JSON.stringify(out));
    });
  });
  await new Promise((ok) => srv.listen(0, "127.0.0.1", ok));
  s.url = `http://127.0.0.1:${srv.address().port}`;
  s.arquivo = path.join(share, "correria", "central.json");
  s.liga = (transcribe = { rota: "/api/central/transcrever", vozes: seconds }) => {
    fs.mkdirSync(path.dirname(s.arquivo), { recursive: true });
    fs.writeFileSync(s.arquivo, JSON.stringify({ versao: 1, url: s.url, ip_url: null, gerar: { rota: "/api/central/gerar" }, ia: [], transcrever: transcribe }));
  };
  s.liga();
  s.close = () => new Promise((ok) => (srv.closeAllConnections(), srv.close(ok)));
  return s;
}
