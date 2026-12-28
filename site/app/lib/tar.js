// Lê um .tar sem carregar o arquivo na memória: um backup do Home Assistant passa fácil de alguns gigas. Entende os três jeitos de
// escrever um nome comprido ou com acento (ustar, o pax do Python, que é o do Home Assistant, e o do GNU).
const BLOCO = 512;

const texto = (b, i, n) => {
  const p = b.subarray(i, i + n), z = p.indexOf(0);
  return p.toString("utf8", 0, z < 0 ? n : z);
};

function numero(b, i, n) {
  if (b[i] & 0x80) return Number(b.subarray(i + 1, i + n).reduce((s, x) => s * 256n + BigInt(x), 0n)); // o do GNU, para tamanhos enormes
  return parseInt(texto(b, i, n).trim() || "0", 8) || 0;
}

/** Os pares «tamanho nome=valor» de um cabeçalho pax. */
function pax(b) {
  const r = {};
  for (let i = 0; i < b.length; ) {
    const e = b.indexOf(32, i), n = parseInt(b.toString("latin1", i, e), 10);
    if (e < 0 || !(n > 0)) break;
    const par = b.toString("utf8", e + 1, i + n - 1), k = par.indexOf("=");
    r[par.slice(0, k)] = par.slice(k + 1);
    i += n;
  }
  return r;
}

class Fita {
  constructor(fluxo) {
    this.de = fluxo[Symbol.asyncIterator]();
    this.resto = Buffer.alloc(0);
  }
  async mais() {
    const { value, done } = await this.de.next();
    if (done) return false;
    this.resto = this.resto.length ? Buffer.concat([this.resto, value]) : Buffer.from(value);
    return true;
  }
  async ler(n) {
    while (this.resto.length < n) if (!(await this.mais())) throw new Error("o arquivo acaba no meio"); // um tar inteiro acaba num bloco de zeros
    const b = this.resto.subarray(0, n);
    this.resto = this.resto.subarray(n);
    return b;
  }
  /** n bytes em pedaços. */
  async *corpo(n) {
    while (n > 0) {
      if (!this.resto.length && !(await this.mais())) throw new Error("o arquivo acaba no meio");
      const b = this.resto.subarray(0, Math.min(n, this.resto.length));
      this.resto = this.resto.subarray(b.length);
      n -= b.length;
      yield b;
    }
  }
}

/**
 * Cada coisa do tar, na ordem: {nome, tipo ("arquivo", "pasta" ou "outro"), tamanho, modo, quando (segundos), corpo()}. O corpo só pode ser lido
 * antes de pedir a próxima; o que não for lido é pulado.
 */
export async function* lerTar(fluxo) {
  const f = new Fita(fluxo);
  let extra = {};
  for (;;) {
    const h = await f.ler(BLOCO);
    if (h.every((x) => x === 0)) return;
    const soma = h.reduce((s, x, i) => s + (i >= 148 && i < 156 ? 32 : x), 0);
    if (soma !== numero(h, 148, 8)) throw new Error("não é um arquivo .tar");
    const tipo = String.fromCharCode(h[156] || 48), ustar = texto(h, 257, 5) === "ustar", antes = ustar && h[263] === 48 ? texto(h, 345, 155) : "";
    const cheio = (n) => (BLOCO - (n % BLOCO)) % BLOCO;
    if ("xgLK".includes(tipo)) {
      const n = numero(h, 124, 12), b = Buffer.concat(await Array.fromAsync(f.corpo(n)));
      await f.ler(cheio(n));
      if (tipo === "x") Object.assign(extra, pax(b));
      if (tipo === "L") extra.path = texto(b, 0, b.length);
      continue;
    }
    const tamanho = extra.size === undefined ? numero(h, 124, 12) : Number(extra.size);
    const nome = extra.path || (antes ? `${antes}/${texto(h, 0, 100)}` : texto(h, 0, 100));
    let falta = tamanho;
    async function* corpo() {
      for await (const b of f.corpo(falta)) {
        falta -= b.length;
        yield b;
      }
    }
    yield { nome, tipo: tipo === "0" || tipo === "7" ? "arquivo" : tipo === "5" ? "pasta" : "outro", tamanho, modo: numero(h, 100, 8) & 0o777, quando: Number(extra.mtime || numero(h, 136, 12)), corpo };
    for await (const _ of f.corpo(falta)); // o que ficou por ler
    await f.ler(cheio(tamanho));
    extra = {};
  }
}
