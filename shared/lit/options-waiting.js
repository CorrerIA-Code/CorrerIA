// As opções que a tela já mostra e o servidor ainda não confirmou (as Configurações do ResolvIA e do MemorIA). Sem conexão, duas chaves tocadas em
// seguida esperam juntas: cada uma que não foi guardada volta sozinha ao que era, sem levar a outra nem a trazer de volta.

export class OptionsWaiting {
  constructor() {
    this.requests = [];
  }

  /** Antes de mandar. options: as de agora; where: de quem são (o app, uma lista). Devolve o pedido, para o ends ou o putsBack. */
  starts(options, changes = {}, where = "app") {
    const request = { where, before: Object.fromEntries(Object.keys(changes).map((k) => [k, (options || {})[k]])) };
    this.requests.push(request);
    return request;
  }

  /** O servidor respondeu: o pedido não espera mais. */
  ends(request) {
    this.requests = this.requests.filter((r) => r !== request);
  }

  /** Não foi guardado: as opções sem ele. A chave que um pedido de depois também muda fica com o valor dele. */
  putsBack(request, options) {
    const later = this.requests.slice(this.requests.indexOf(request) + 1).filter((r) => r.where === request.where);
    this.ends(request);
    const out = { ...options };
    for (const [k, v] of Object.entries(request.before)) {
      const next = later.find((r) => k in r.before);
      if (next) next.before[k] = v;
      else if (v === undefined) delete out[k];
      else out[k] = v;
    }
    return out;
  }
}
