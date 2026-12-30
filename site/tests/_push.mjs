// O serviço de avisos de um navegador, de mentira: guarda os pedidos e abre o que veio cifrado, como o navegador faria (RFC 8291).
import crypto from "node:crypto";
import http from "node:http";

/** Um navegador que recebe: {assinatura (o toJSON do navegador), abrir(corpo) → o que o site mandou}. */
export function browser(where, name = "a") {
  const pair = crypto.createECDH("prime256v1"), auth = crypto.randomBytes(16);
  pair.generateKeys();
  const hkdf = (key, s, info, n) => Buffer.from(crypto.hkdfSync("sha256", key, s, info, n));
  const open = (b) => {
    const salt = b.subarray(0, 16), n = b[20], dele = b.subarray(21, 21 + n), body = b.subarray(21 + n);
    const ikm = hkdf(pair.computeSecret(dele), auth, Buffer.concat([Buffer.from("WebPush: info\0"), pair.getPublicKey(), dele]), 32);
    const d = crypto.createDecipheriv("aes-128-gcm", hkdf(ikm, salt, "Content-Encoding: aes128gcm\0", 16), hkdf(ikm, salt, "Content-Encoding: nonce\0", 12));
    d.setAuthTag(body.subarray(-16));
    const t = Buffer.concat([d.update(body.subarray(0, -16)), d.final()]);
    if (t.at(-1) !== 2) throw new Error("faltou o fim");
    return JSON.parse(t.subarray(0, -1).toString("utf8"));
  };
  return { assinatura: { endpoint: `${where}/${name}`, expirationTime: null, keys: { p256dh: pair.getPublicKey("base64url"), auth: auth.toString("base64url") } }, abrir: open };
}

export async function enablePush() {
  const push = { veio: [], status: 201 };
  const s = http.createServer(async (req, res) => {
    const parts = [];
    for await (const p of req) parts.push(p);
    push.veio.push({ url: req.url, cab: req.headers, corpo: Buffer.concat(parts) });
    res.writeHead(push.status).end();
  });
  await new Promise((ok) => s.listen(0, "127.0.0.1", ok));
  push.url = `http://127.0.0.1:${s.address().port}`;
  push.fechar = () => (s.close(), s.closeAllConnections());
  return push;
}
