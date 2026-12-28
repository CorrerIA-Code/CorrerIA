// Os pedidos ao servidor e as opções do app, pelos nomes que os arquivos iguais dos três apps (shared/lit) usam.
import { SEM_CONEXAO, semResposta } from "../helpers/util.js";

export const ServerCalls = (Base) =>
  "_pede" in Base.prototype
    ? Base
    : class extends Base {
        /** Um pedido ao servidor, pelo nome que ele tem na Api (shared/connection.js). */
        _pede(oque, ...args) {
          return this.api[oque](...args);
        }
        _sabe(oque) {
          return !!(this.api && this.api[oque]);
        }
        /** Guarda opções do app (null tira). false: não deu, e o aviso já apareceu. */
        _guardaOpcoes(app) {
          return this._saveAppPrefs(app);
        }
        /** O que dizer de um erro; frase: sem nada do servidor; de: qual pedido («fala»). */
        _diz(err, frase = "", de = "") {
          return de === "fala" && semResposta(err) ? SEM_CONEXAO : err.message || frase;
        }
        _naoDeu(antes, err) {
          return `${antes} ${err.message}`;
        }
      };
