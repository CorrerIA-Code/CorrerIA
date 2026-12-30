// O manual do ResolvIA (o DOCS.md, lido na primeira pergunta), que responde ao «Como faço para…?» na Conversa e na ferramenta como_usar.
import { Manual } from "../shared/manual.js";

/** O manual diz «tarefa» e, na lista de compras, «item»; quem pergunta por «item» acha os trechos dos dois. */
class TaskManual extends Manual {
  procurar(text, ...limits) {
    return super.procurar(String(text || "").replace(/\bite(?:m|ns)\b/gi, "$& tarefa"), ...limits);
  }
}

export const MANUAL = new TaskManual("ResolvIA");
