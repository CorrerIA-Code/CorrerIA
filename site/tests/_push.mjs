// O serviço de avisos de um navegador, de mentira: guarda os pedidos e abre o que veio cifrado, como o navegador faria (RFC 8291).
import crypto from "node:crypto";
import http from "node:http";

/** Um navegador que recebe: {assinatura (o toJSON do navegador), abrir(corpo) → o que o site mandou}. */
export function navegador(onde, nome = "a") {
  const par = crypto.createECDH("prime256v1"), auth = crypto.randomBytes(16);
  par.generateKeys();
  const hkdf = (chave, s, info, n) => Buffer.from(crypto.hkdfSync("sha256", chave, s, info, n));
  const abrir = (b) => {
    const sal = b.subarray(0, 16), n = b[20], dele = b.subarray(21, 21 + n), corpo = b.subarray(21 + n);
    const ikm = hkdf(par.computeSecret(dele), auth, Buffer.concat([Buffer.from("WebPush: info\0"), par.getPublicKey(), dele]), 32);
    const d = crypto.createDecipheriv("aes-128-gcm", hkdf(ikm, sal, "Content-Encoding: aes128gcm\0", 16), hkdf(ikm, sal, "Content-Encoding: nonce\0", 12));
    d.setAuthTag(corpo.subarray(-16));
    const t = Buffer.concat([d.update(corpo.subarray(0, -16)), d.final()]);
    if (t.at(-1) !== 2) throw new Error("faltou o fim");
    return JSON.parse(t.subarray(0, -1).toString("utf8"));
  };
  return { assinatura: { endpoint: `${onde}/${nome}`, expirationTime: null, keys: { p256dh: par.getPublicKey("base64url"), auth: auth.toString("base64url") } }, abrir };
}

export async function ligarPush() {
  const push = { veio: [], status: 201 };
  const s = http.createServer(async (req, res) => {
    const partes = [];
    for await (const p of req) partes.push(p);
    push.veio.push({ url: req.url, cab: req.headers, corpo: Buffer.concat(partes) });
    res.writeHead(push.status).end();
  });
  await new Promise((ok) => s.listen(0, "127.0.0.1", ok));
  push.url = `http://127.0.0.1:${s.address().port}`;
  push.fechar = () => (s.close(), s.closeAllConnections());
  return push;
}
