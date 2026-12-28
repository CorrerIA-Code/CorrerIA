// Os pedidos ao servidor e as opções do app, pelos nomes que os arquivos iguais dos três apps (shared/lit) usam.
import { naoDeu, porque } from "../helpers/util.js";

/** O servidor do ResolvIA fica no hass.resolvia (api/app-hass.js); estes vão pelo WebSocket. */
const PELO_WS = {
  aiUsage: () => ({ type: "resolvia/ai/usage" }),
  novidades: () => ({ type: "resolvia/novidades" }),
  memoriaIa: (acao, payload) => ({ type: `resolvia/memoria_ia/${acao}`, ...payload }),
};

export const ServerCalls = (Base) =>
  "_pede" in Base.prototype
    ? Base
    : class extends Base {
        /** Um pedido ao servidor, pelo nome que ele tem no hass.resolvia ou nos dados dele. */
        _pede(oque, ...args) {
          if (PELO_WS[oque]) return this.hass.callWS(PELO_WS[oque](...args));
          const srv = this.hass.resolvia;
          return (srv[oque] ? srv : srv.data)[oque](...args);
        }
        _sabe(oque) {
          const srv = this.hass && this.hass.resolvia;
          return !!srv && !!(PELO_WS[oque] || srv[oque] || (srv.data && srv.data[oque]));
        }
        /** Guarda opções do app (null tira). */
        _guardaOpcoes(app) {
          return this._saveAppPrefs(app);
        }
        /** O que dizer de um erro; frase: sem nada do servidor. */
        _diz(err, frase) {
          return porque(err, frase);
        }
        _naoDeu(antes, err) {
          return naoDeu(antes, err);
        }
      };
