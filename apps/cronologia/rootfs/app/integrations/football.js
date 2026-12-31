// Os jogos do time da casa na agenda, só para ver, pela football-data.org (na chave grátis, o placar atrasa; quando pede um tempo, ela diz quanto). Os campeonatos são os do plano da chave, e quem diz é ela. A chave
// fica no /data/segredos.json (600); o time, nas preferências; os jogos, no /data/football.json, que se busca de novo e não vai no Exportar.
// https://docs.football-data.org/general/v4/team.html
import fs from "node:fs";
import path from "node:path";
import { apiAddress } from "../shared/api-versions.js";
import { fetchWithKey } from "../shared/key-domains.js";

export const FOOTBALL_BASE = process.env.FOOTBALL_URL || "https://api.football-data.org/{v}"; // a versão vem da tabela (shared/api-versions.js)
const MIN = 60000;
const HOUR = 60 * MIN;
const DAY = 24 * HOUR;
const EVERY = 6 * HOUR;
const LIVE_EVERY = 10 * MIN; // o placar grátis chega com atraso: mais vezes não adianta
const RETRY = 15 * MIN;
const GAME = 2 * HOUR;
const [TEAMS_KEEP, LEAGUES_KEEP, MAX_LEAGUES] = [DAY, DAY, 100];
const [BACK, AHEAD] = [14, 90]; // dias de jogos para trás e para a frente

/** O nome daqui de cada campeonato, na ordem da tela. Um que não está aqui aparece com o nome de lá e o lugar; sem a lista da chave, valem estes. */
export const NAMES = {
  BSA: "Brasileirão",
  CL: "Champions League",
  PL: "Campeonato Inglês",
  PD: "Campeonato Espanhol",
  SA: "Campeonato Italiano",
  BL1: "Campeonato Alemão",
  FL1: "Campeonato Francês",
  PPL: "Campeonato Português",
  DED: "Campeonato Holandês",
  ELC: "Segunda divisão inglesa",
  WC: "Copa do Mundo",
  EC: "Eurocopa",
};
const OVER = new Set(["FINISHED", "AWARDED"]);
const LIVE = new Set(["IN_PLAY", "PAUSED", "EXTRA_TIME", "PENALTY_SHOOTOUT", "SUSPENDED"]);
const KEY_RE = /^[A-Za-z0-9]{16,64}$/;
const CODE_RE = /^[A-Z0-9]{2,8}$/;

const text = (v, max) => (typeof v === "string" ? v : "").replace(/\s+/g, " ").trim().slice(0, max);
const ymd = (ms) => new Date(ms).toISOString().slice(0, 10);
const goals = (v) => (Number.isInteger(v) && v >= 0 && v < 100 ? v : null);

/** Um time da lista ou de um jogo: {id, nome}. */
export function cleanTeam(t) {
  const name = t && (text(t.shortName, 40) || text(t.name, 60));
  return name && Number.isInteger(t.id) ? { id: t.id, nome: name } : null;
}

/** O time que a pessoa escolheu ({id, nome, liga}), ou null. */
export function cleanChoice(v) {
  return v && Number.isInteger(v.id) && v.id > 0 && text(v.nome, 60) && CODE_RE.test(v.liga) ? { id: v.id, nome: text(v.nome, 60), liga: v.liga } : null;
}

/** Os campeonatos da resposta: [{codigo, nome}], os conhecidos primeiro. */
export function cleanLeagues(answer) {
  const order = Object.keys(NAMES);
  const place = (c) => (order.includes(c.codigo) ? order.indexOf(c.codigo) : order.length);
  const all = (Array.isArray((answer || {}).competitions) ? answer.competitions : []).filter((c) => c && CODE_RE.test(c.code) && text(c.name, 60));
  const list = all.map((c) => ({ codigo: c.code, nome: NAMES[c.code] || [text(c.name, 60), text((c.area || {}).name, 30)].filter(Boolean).join(" · ") }));
  return [...new Map(list.map((c) => [c.codigo, c])).values()].sort((a, b) => place(a) - place(b) || a.nome.localeCompare(b.nome)).slice(0, MAX_LEAGUES);
}

/** As preferências do que aparece na agenda só para ver, desligadas de início: o que sai no OdisseIA, os jogos e o time deles. */
export const cleanShowOnly = (raw) => ({
  ...("odisseia_on" in raw ? { odisseia_on: raw.odisseia_on ? true : null } : {}),
  ...("football_on" in raw ? { football_on: raw.football_on ? true : null } : {}),
  ...("football_team" in raw ? { football_team: cleanChoice(raw.football_team) } : {}),
});

/** Um jogo da resposta: {id, quando, hora: tem horário certo, campeonato, casa, fora, situacao, placar}; null no cancelado e no que veio pela metade. */
export function cleanMatch(m) {
  const noTime = (m || {}).status === "SCHEDULED";
  // Sem a hora confirmada, ela vem 00:00 em UTC, e só o dia escrito vale: no Brasil ele virava o de antes
  const onlyDay = noTime && /^(\d{4})-(\d\d)-(\d\d)T00:00(:00)?Z$/.exec(m.utcDate);
  const when = onlyDay ? new Date(+onlyDay[1], onlyDay[2] - 1, +onlyDay[3], 12).getTime() : Date.parse((m || {}).utcDate);
  const [home, outside] = [cleanTeam(m && m.homeTeam), cleanTeam(m && m.awayTeam)];
  if (!Number.isInteger((m || {}).id) || !Number.isFinite(when) || !home || !outside || m.status === "CANCELLED") return null;
  const total = (m.score || {}).fullTime || {};
  const scoreboard = goals(total.home) == null || goals(total.away) == null ? null : [total.home, total.away];
  const situation = OVER.has(m.status) ? "acabou" : LIVE.has(m.status) ? "agora" : m.status === "POSTPONED" ? "adiado" : "vai";
  const league = m.competition || {};
  return { id: m.id, quando: when, hora: !noTime && situation !== "adiado", campeonato: NAMES[league.code] || text(league.name, 60), casa: home.nome, fora: outside.nome, situacao: situation, placar: situation === "vai" || situation === "adiado" ? null : scoreboard };
}

const wrongKey = () => Object.assign(new Error("A football-data.org não aceitou a chave. Confira se ela foi copiada inteira."), { wait: HOUR });

export class Football {
  /** settings(): {on, team}. onChange(): os jogos mudaram. */
  constructor({ dir, settings, log, onChange = () => {}, fetchFn = (...a) => fetchWithKey("football_data", ...a), base = FOOTBALL_BASE }) {
    Object.assign(this, { dir, settings, log, onChange, fetchFn, base });
    this.secrets = path.join(dir, "segredos.json");
    this.file = path.join(dir, "football.json");
    this.teams = new Map(); // campeonato -> {at, list}
    this.busy = null;
    const saved = this.readJson(this.file);
    this.data = { team: saved.team || null, at: Number(saved.at) || 0, matches: Array.isArray(saved.matches) ? saved.matches : [] };
    const kept = saved.leagues && Array.isArray(saved.leagues.list) ? saved.leagues.list.filter((c) => c && CODE_RE.test(c.codigo) && text(c.nome, 95)) : [];
    this.leagues = { at: kept.length ? Number(saved.leagues.at) || 0 : 0, list: kept }; // os do plano da chave
    this.leaguesTry = 0;
    this.nextTry = 0;
    this.error = "";
  }

  readJson(file) {
    try {
      const d = JSON.parse(fs.readFileSync(file, "utf8"));
      return d && typeof d === "object" && !Array.isArray(d) ? d : {};
    } catch {
      return {}; // não existe, ou se busca de novo
    }
  }

  writeJson(file, value) {
    fs.mkdirSync(path.dirname(file), { recursive: true });
    fs.writeFileSync(`${file}.tmp`, JSON.stringify(value), { mode: 0o600 });
    fs.renameSync(`${file}.tmp`, file);
  }

  key() {
    return text((this.readJson(this.secrets).football || {}).key, 80);
  }

  /** Testa antes de guardar; vazia, apaga a chave e os jogos. */
  async saveKey(value) {
    const key = String(value == null ? "" : value).replace(/\s+/g, "");
    let found = [];
    if (key) {
      if (!KEY_RE.test(key)) throw new Error("Essa chave parece incompleta. Copie de novo do e-mail da football-data.org.");
      found = await this.askLeagues(key);
    }
    const secrets = this.readJson(this.secrets);
    if (key) secrets.football = { key };
    else delete secrets.football;
    this.writeJson(this.secrets, secrets);
    this.forget();
    if (found.length) this.keepLeagues(found);
    if (key) await this.refresh();
    return this.state();
  }

  forget() {
    this.data = { team: null, at: 0, matches: [] };
    this.teams.clear();
    Object.assign(this, { nextTry: 0, error: "", leagues: { at: 0, list: [] }, leaguesTry: 0 });
    fs.rmSync(this.file, { force: true });
    this.onChange();
  }

  save() {
    this.writeJson(this.file, { ...this.data, leagues: this.leagues });
  }

  keepLeagues(list, now = Date.now()) {
    this.leagues = { at: now, list };
    this.save();
  }

  /** Os campeonatos que esta chave pode ver. Sem uma chave que valha, a football-data.org responde a lista inteira e diz «anonymous». */
  async askLeagues(key = this.key()) {
    let who = "";
    const answer = await this.ask("/competitions/", { key, heard: (r) => (who = r.headers.get("x-authenticated-client") || "") });
    if (who === "anonymous") throw wrongKey();
    return cleanLeagues(answer);
  }

  /** A lista de hoje, quando alguém abre o cartão. Sem resposta, fica a de antes. */
  async refreshLeagues(now = Date.now()) {
    if (!this.key() || now < this.leaguesTry || (this.leagues.list.length && now - this.leagues.at < LEAGUES_KEEP)) return;
    this.leaguesTry = now + RETRY;
    try {
      const list = await this.askLeagues();
      if (list.length) this.keepLeagues(list, now);
    } catch (err) {
      this.log.warn(`Futebol: não li os campeonatos. ${err.message}`);
    }
  }

  /** {código: nome} para escolher: os do plano ou, antes de ler a lista, os que têm nome daqui. O do time escolhido fica, mesmo fora do plano. */
  options() {
    const { list } = this.leagues;
    const ligas = list.length ? Object.fromEntries(list.map((c) => [c.codigo, c.nome])) : { ...NAMES };
    const { team } = this.settings();
    const gone = !!team && !Object.hasOwn(ligas, team.liga);
    return { ligas: gone ? { ...ligas, [team.liga]: NAMES[team.liga] || team.liga } : ligas, saiu: gone && list.length ? NAMES[team.liga] || team.liga : "" };
  }

  async ask(route, { key = this.key(), params = {}, heard = () => {} } = {}) {
    let r, said;
    try {
      r = await this.fetchFn(`${apiAddress("football_data", this.base)}${route}${Object.keys(params).length ? `?${new URLSearchParams(params)}` : ""}`, { headers: { "X-Auth-Token": key, accept: "application/json" }, signal: AbortSignal.timeout(15000), redirect: "error" });
      heard(r);
      if (r.ok) return await r.json();
      said = await r.text();
    } catch {
      throw Object.assign(new Error("A football-data.org não respondeu. O CronologIA tenta de novo sozinho."), { wait: RETRY });
    }
    if (r.status === 429) throw Object.assign(new Error("A football-data.org pediu um tempo. O CronologIA tenta de novo sozinho."), { wait: Math.min(Math.max(Number(r.headers.get("x-requestcounter-reset")) || 60, 1), 3600) * 1000 });
    // O 403 é o que o plano da chave não tem; com «token» na resposta, e no 400, a errada é a chave
    if (r.status === 403 && !/token/i.test(said)) throw Object.assign(new Error("Esse campeonato não está no plano da sua chave da football-data.org. Escolha outro."), { wait: DAY });
    if ([400, 401, 403].includes(r.status)) throw wrongKey();
    throw Object.assign(new Error("A football-data.org não respondeu. O CronologIA tenta de novo sozinho."), { wait: RETRY });
  }

  /** Os times de um campeonato, em ordem: [{id, nome}]. */
  async listTeams(league) {
    if (!Object.hasOwn(this.options().ligas, league)) throw new Error("Escolha um campeonato da lista.");
    const kept = this.teams.get(league);
    if (kept && Date.now() - kept.at < TEAMS_KEEP) return kept.list;
    const answer = await this.ask(`/competitions/${league}/teams`);
    const list = (Array.isArray(answer.teams) ? answer.teams : []).map(cleanTeam).filter(Boolean).sort((a, b) => a.nome.localeCompare(b.nome));
    if (list.length) this.teams.set(league, { at: Date.now(), list });
    return list;
  }

  active() {
    const { on, team } = this.settings();
    return on && team && this.key() ? team : null;
  }

  /** Há um jogo acontecendo, ou que devia ter acabado: o placar pode ter mudado. */
  isLive(now) {
    return this.data.matches.some((m) => m.hora && m.situacao !== "acabou" && now >= m.quando && now < m.quando + 2 * GAME);
  }

  isDue(now) {
    const team = this.active();
    if (!team || now < this.nextTry) return false;
    return this.data.team !== team.id || now - this.data.at >= (this.isLive(now) ? LIVE_EVERY : EVERY);
  }

  /** Pergunta pelos jogos do time. Sem resposta, ficam os de antes. */
  async refresh(now = Date.now()) {
    const team = this.active();
    if (!team) return;
    try {
      const answer = await this.ask(`/teams/${team.id}/matches`, { params: { dateFrom: ymd(now - BACK * DAY), dateTo: ymd(now + AHEAD * DAY), limit: "100" } });
      const matches = (Array.isArray(answer.matches) ? answer.matches : []).map(cleanMatch).filter(Boolean).sort((a, b) => a.quando - b.quando);
      Object.assign(this, { data: { team: team.id, at: now, matches }, nextTry: 0, error: "" });
      this.save();
    } catch (err) {
      this.nextTry = now + (err.wait || RETRY);
      if (this.error !== err.message) this.log.warn(`Futebol: ${err.message}`);
      this.error = err.message;
    }
    this.onChange();
  }

  /** A cada minuto, e quando a escolha muda. */
  tick(now = Date.now()) {
    if (!this.busy && this.isDue(now)) this.busy = this.refresh(now).finally(() => (this.busy = null));
    return this.busy || Promise.resolve();
  }

  changed() {
    this.nextTry = 0;
    this.onChange();
    return this.tick();
  }

  /** Para o índice da casa: o time e os jogos; sem a chave, sem o time ou desligado, nada. */
  index() {
    const team = this.active();
    return team ? { on: true, time: team.nome, jogos: this.data.team === team.id ? this.data.matches : [] } : { on: false, jogos: [] };
  }

  /** Para o cartão das Integrações. */
  state() {
    const key = this.key();
    const { on, team } = this.settings();
    return { chave: key ? `••••${key.slice(-4)}` : "", on, team, ...this.options(), erro: key ? this.error : "", jogos: this.index().jogos.filter((m) => m.situacao === "vai").length };
  }
}
