// O Futebol da prévia: uma chave qualquer serve, com dois campeonatos e times inventados. Só na memória.
const LEAGUES = { BSA: "Brasileirão", PL: "Campeonato Inglês" };
const TEAMS = { BSA: ["Time Azul", "Time Verde", "Time Amarelo"], PL: ["Azul Real", "Verde City"] };
const DAY = 86400000;

class Games {
  constructor(prefs) {
    this.prefs = prefs; // () => as preferências do app
    this.key = "";
  }

  async teams(league) {
    return (TEAMS[league] || []).map((name, i) => ({ id: (league === "PL" ? 50 : 10) + i, nome: name }));
  }

  index() {
    const { football_on: on, football_team: team } = this.prefs();
    if (!on || !team || !this.key) return { on: false, jogos: [] };
    const at = (days, hour) => new Date(new Date().setHours(hour, 0, 0, 0)).getTime() + days * DAY;
    const game = (id, days, hour, home, outside, over = {}) => ({ id, quando: at(days, hour), hora: true, campeonato: LEAGUES[team.liga], casa: home, fora: outside, situacao: "vai", placar: null, ...over });
    return { on: true, time: team.nome, jogos: [game(1, -3, 16, team.nome, "Time Roxo", { situacao: "acabou", placar: [2, 1] }), game(2, 1, 19, "Time Cinza", team.nome), game(3, 5, 16, team.nome, "Time Laranja")] };
  }

  state() {
    const { football_on: on, football_team: team } = this.prefs();
    return { chave: this.key && `••••${this.key.slice(-4)}`, on: on === true, team: team || null, ligas: LEAGUES, saiu: "", erro: "", jogos: this.index().jogos.filter((m) => m.situacao === "vai").length };
  }
}

export const withFootball = (Base) => class extends Base {
  constructor() {
    super();
    this.football = new Games(() => this.prefs.app);
  }

  async footballState() {
    return this.football.state();
  }

  async footballKey(key) {
    this.football.key = key || "";
    this._pushHome();
    return this.football.state();
  }

  async footballTeams(league) {
    return this.football.teams(league);
  }
};
