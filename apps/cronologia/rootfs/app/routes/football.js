// Os jogos do time: a chave da football-data.org e os times para escolher. O ligar e o time ficam nas preferências (cronologia/prefs/app).
import { football } from "../services/wiring.js";

export const footballRoutes = {
  async "cronologia/football/state"(id) {
    await football.refreshLeagues(); // no máximo uma vez por dia
    return this.result(id, football.state());
  },

  // Só quem administra (SO_QUEM_ADMINISTRA, no session.js)
  async "cronologia/football/key"(id, type, msg) {
    return this.result(id, await football.saveKey(msg.key));
  },

  async "cronologia/football/teams"(id, type, msg) {
    return this.result(id, await football.listTeams(String(msg.league || "")));
  },
};
