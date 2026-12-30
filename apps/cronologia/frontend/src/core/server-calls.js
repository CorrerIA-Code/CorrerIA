// Os pedidos ao servidor e as opções do app, pelos nomes que os arquivos iguais dos três apps (shared/lit) usam.
import { NO_CONNECTION, noResponse } from "../helpers/util.js";

export const ServerCalls = (Base) =>
  "_asks" in Base.prototype
    ? Base
    : class extends Base {
        /** Um pedido ao servidor, pelo nome que ele tem na Api (shared/connection.js). */
        _asks(what, ...args) {
          return this.api[what](...args);
        }
        _knows(what) {
          return !!(this.api && this.api[what]);
        }
        /** Guarda opções do app (null tira). false: não deu, e o aviso já apareceu. */
        _storesOptions(app) {
          return this._saveAppPrefs(app);
        }
        /** O que dizer de um erro; frase: sem nada do servidor; de: qual pedido («fala»). */
        _says(err, sentence = "", src = "") {
          return src === "fala" && noResponse(err) ? NO_CONNECTION : err.message || sentence;
        }
        _didNotWork(before, err) {
          return `${before} ${err.message}`;
        }
      };
