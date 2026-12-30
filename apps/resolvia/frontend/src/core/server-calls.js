// Os pedidos ao servidor e as opções do app, pelos nomes que os arquivos iguais dos três apps (shared/lit) usam.
import { failedMsg, why } from "../helpers/util.js";

/** O servidor do ResolvIA fica no hass.resolvia (api/app-hass.js); estes vão pelo WebSocket. */
const VIA_WS = {
  aiUsage: () => ({ type: "resolvia/ai/usage" }),
  novidades: () => ({ type: "resolvia/novidades" }),
  memoriaIa: (action, payload) => ({ type: `resolvia/memoria_ia/${action}`, ...payload }),
};

export const ServerCalls = (Base) =>
  "_asks" in Base.prototype
    ? Base
    : class extends Base {
        /** Um pedido ao servidor, pelo nome que ele tem no hass.resolvia ou nos dados dele. */
        _asks(what, ...args) {
          if (VIA_WS[what]) return this.hass.callWS(VIA_WS[what](...args));
          const srv = this.hass.resolvia;
          return (srv[what] ? srv : srv.data)[what](...args);
        }
        _knows(what) {
          const srv = this.hass && this.hass.resolvia;
          return !!srv && !!(VIA_WS[what] || srv[what] || (srv.data && srv.data[what]));
        }
        /** Guarda opções do app (null tira). */
        _storesOptions(app) {
          return this._saveAppPrefs(app);
        }
        /** O que dizer de um erro; frase: sem nada do servidor. */
        _says(err, sentence) {
          return why(err, sentence);
        }
        _didNotWork(before, err) {
          return failedMsg(before, err);
        }
      };
