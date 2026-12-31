// O app abre uma página da internet que a pessoa pediu. O endereço vem de fora, então ele só alcança a internet: um endereço da rede da casa (o
// roteador, o Home Assistant, um aparelho) é recusado, também quando um site de fora aponta ou desvia para ele. O nome é conferido na mesma consulta
// que abre a conexão (o lookup), sem intervalo para ele mudar no meio.
import dns from "node:dns";
import http from "node:http";
import https from "node:https";
import net from "node:net";
import zlib from "node:zlib";

export const MAX_PAGE = 4 * 1024 * 1024;
export const MAX_IMAGE = 8 * 1024 * 1024;
const MAX_REDIRECTS = 5;
const DUE_DATE = 20000;

const coded = (code, message) => Object.assign(new Error(message), { code });
const AT_HOME = "Esse endereço é da rede da casa. Cole o de um site da internet.";
const DID_NOT_OPEN = "O site não respondeu. Confira o endereço e tente de novo.";

const inside = new net.BlockList();
for (const [network, bits] of [
  ["0.0.0.0", 8], ["10.0.0.0", 8], ["100.64.0.0", 10], ["127.0.0.0", 8], ["169.254.0.0", 16], ["172.16.0.0", 12], ["192.0.0.0", 24], ["192.0.2.0", 24],
  ["192.168.0.0", 16], ["198.18.0.0", 15], ["198.51.100.0", 24], ["203.0.113.0", 24], ["224.0.0.0", 4], ["240.0.0.0", 4],
]) inside.addSubnet(network, bits, "ipv4");
// no IPv6, só o que é da internet passa (2000::/3), menos os que levam um IPv4 dentro (6to4 e Teredo) e os de exemplo
const outside6 = new net.BlockList();
outside6.addSubnet("2000::", 3, "ipv6");
for (const [network, bits] of [["2002::", 16], ["2001::", 32], ["2001:db8::", 32]]) inside.addSubnet(network, bits, "ipv6");

/** O IP é da internet (e não da rede da casa, do próprio computador ou reservado)? */
export function fromInternet(ip) {
  const v = net.isIP(ip);
  if (v === 4) return !inside.check(ip, "ipv4");
  return v === 6 && outside6.check(ip, "ipv6") && !inside.check(ip, "ipv6");
}

/** O endereço que a pessoa colou, inteiro; sem o https, ele entra. Com usuário e senha ou outra porta, recusa. */
export function validAddress(v, { porta: port = false } = {}) {
  const s = String(v || "").trim();
  let u = null;
  try {
    u = new URL(/^[a-z][a-z0-9+.-]*:/i.test(s) && !/^[^/?#]*\.[^/?#]*:\d/.test(s) ? s : `https://${s}`);
  } catch {
    /* não é um endereço */
  }
  if (!u || /\s/.test(s) || !["http:", "https:"].includes(u.protocol) || u.username || u.password || (u.port && !port) || !(u.hostname.includes(".") || u.hostname.startsWith("[") || port)) {
    throw coded("endereco", "Cole o endereço inteiro da receita, como https://site.com.br/bolo.");
  }
  u.hash = "";
  return u;
}

/** O texto da página nas letras dela, como o navegador lê (no iso-8859-1, as aspas e o travessão são os do Windows). */
function textIn(data, letters) {
  try {
    return new TextDecoder(letters).decode(data);
  } catch {
    return data.toString("latin1");
  }
}

export class Pages {
  /** publico: quais IPs o app alcança; porta: aceitar outra porta (os testes usam um site inventado neste computador). */
  constructor({ publico: publicItem = fromInternet, porta: port = false, prazo: dueDate = DUE_DATE } = {}) {
    Object.assign(this, { publico: publicItem, porta: port, prazo: dueDate });
    this._lookup = (host, opts, cb) =>
      dns.lookup(host, { ...opts, all: true }, (err, itemList) => {
        if (err) return cb(err);
        const l = itemList.filter((x) => this.publico(x.address));
        if (!l.length) return cb(coded("casa", AT_HOME));
        return opts.all ? cb(null, l) : cb(null, l[0].address, l[0].family);
      });
  }

  /** Abre um endereço: {url (a do fim dos desvios), tipo, dados}. max: o tamanho, já descompactado. */
  async abre(address, { max = MAX_PAGE, aceita: isAccepted = "text/html,application/xhtml+xml" } = {}) {
    const signal = AbortSignal.timeout(this.prazo);
    let u = validAddress(address, { porta: this.porta });
    for (let i = 0; i <= MAX_REDIRECTS; i++) {
      const r = await this._asks(u, { max, aceita: isAccepted, sinal: signal });
      if (!r.para) return { url: u.href, tipo: r.tipo, dados: r.dados };
      u = validAddress(new URL(r.para, u).href, { porta: this.porta });
    }
    throw coded("site", DID_NOT_OPEN);
  }

  _asks(u, { max, aceita: isAccepted, sinal: signal }) {
    const ip = u.hostname.replace(/^\[|\]$/g, "");
    if (net.isIP(ip) && !this.publico(ip)) throw coded("casa", AT_HOME); // um IP escrito não passa pelo lookup
    return new Promise((resolve, reject) => {
      const failed = (err) => reject(err.code === "casa" || err.code === "grande" ? err : coded("site", DID_NOT_OPEN));
      const req = (u.protocol === "https:" ? https : http).get(
        u,
        { lookup: this._lookup, agent: false, signal: signal, headers: { "user-agent": "Mozilla/5.0 (compatible; MemorIA)", accept: isAccepted, "accept-language": "pt-BR,pt;q=0.9", "accept-encoding": "gzip, br, deflate" } },
        (res) => {
          const st = res.statusCode;
          if (st >= 300 && st < 400 && res.headers.location) {
            res.destroy();
            return resolve({ para: res.headers.location });
          }
          if (st < 200 || st >= 300) {
            res.destroy();
            return reject([404, 410].includes(st) ? coded("sumiu", "O site diz que essa página não existe. Confira o endereço.") : coded("barrou", "Este site não deixa o MemorIA ler a página."));
          }
          const manner = { gzip: zlib.createGunzip, "x-gzip": zlib.createGunzip, br: zlib.createBrotliDecompress, deflate: zlib.createInflate }[String(res.headers["content-encoding"] || "").trim().toLowerCase()];
          const body = manner ? res.pipe(manner()) : res;
          const parts = [];
          let n = 0;
          res.on("error", failed);
          body.on("error", failed);
          body.on("data", (c) => {
            n += c.length;
            if (n <= max) return parts.push(c);
            failed(coded("grande", "A página é grande demais."));
            return req.destroy();
          });
          body.on("end", () => resolve({ tipo: String(res.headers["content-type"] || "").toLowerCase(), dados: Buffer.concat(parts) }));
          return undefined;
        },
      );
      req.on("error", failed);
    });
  }

  /** A página, em texto: {url, html}. */
  async html(address) {
    const r = await this.abre(address);
    if (r.tipo && !/html|xml/.test(r.tipo)) throw coded("endereco", "Esse endereço não é de uma página. Cole o da página da receita.");
    const letters = (/charset=["']?([\w-]+)/.exec(r.tipo) || /<meta[^>]+charset=["']?([\w-]+)/i.exec(r.dados.subarray(0, 4096).toString("latin1")) || [])[1] || "utf-8";
    return { url: r.url, html: textIn(r.dados, letters) };
  }

  /** Uma imagem: {mime, data (base64)}; null quando não dá: a receita vale sem a foto. */
  async imagem(address, isAccepted = "image/jpeg,image/png,image/webp") {
    try {
      const r = await this.abre(address, { max: MAX_IMAGE, aceita: isAccepted });
      const mime = r.tipo.split(";")[0].trim();
      return /^image\/(jpeg|jpg|png|webp|avif)$/.test(mime) && r.dados.length ? { mime: mime.replace("jpg", "jpeg"), data: r.dados.toString("base64") } : null;
    } catch {
      return null;
    }
  }
}
