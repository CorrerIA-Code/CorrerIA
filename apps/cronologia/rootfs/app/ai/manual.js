// O manual do CronologIA (o DOCS.md, lido na primeira pergunta), que responde ao «Como faço para…?» na Conversa e na ferramenta como_usar.
import { Manual } from "../shared/manual.js";

/** O manual diz «compromisso»; quem pergunta por «evento», como no Google Agenda, acha os mesmos trechos. */
class CalendarManual extends Manual {
  procurar(text, ...limits) {
    return super.procurar(String(text || "").replace(/\bevento(?=s?\b)/gi, "compromisso"), ...limits);
  }
}

export const MANUAL = new CalendarManual("CronologIA");
