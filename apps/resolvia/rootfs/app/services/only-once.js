// O mesmo pedido mandado duas vezes vale uma. A resposta de um item novo pode se perder no caminho (o celular sem sinal), e a tela manda de novo com
// o mesmo número: quem já entrou não entra em dobro, e a tela ouve a mesma resposta. O que não deu certo sai da conta: o pedido de novo tenta de
// verdade. Só na memória, os últimos 500.
const NUMBER = /^[a-z0-9]{8,40}$/;

export class Once {
  constructor(max = 500) {
    this.max = max;
    this.feitos = new Map();
  }

  /** Faz fn() uma vez para cada número (sem um número, sempre). Devolve o que ela devolveu. */
  faz(number, fn) {
    if (typeof number !== "string" || !NUMBER.test(number)) return fn();
    if (!this.feitos.has(number)) {
      const goes = Promise.resolve().then(fn);
      this.feitos.set(number, goes);
      goes.catch(() => this.feitos.delete(number));
      if (this.feitos.size > this.max) this.feitos.delete(this.feitos.keys().next().value);
    }
    return this.feitos.get(number);
  }
}
