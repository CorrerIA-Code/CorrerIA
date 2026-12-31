// Acompanhamento de voos nas Férias pela AirLabs (https://airlabs.co/docs/):
// - Chave em /data/segredos.json (600; nunca volta para a tela).
// - Voos acompanhados e cota mensal no banco (o voos do data/tables.js): as consultas daqui e o limite que a AirLabs diz em cada resposta.
// - Conferência automática só na janela do voo (véspera ao dia seguinte) para economizar cota e avisar atraso, portão e cancelamento.
import crypto from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { thousands } from "../services/kinds.js";
import { apiAddress } from "../shared/api-versions.js";
import { toIsoDay } from "../shared/dates.js";
import { fetchWithKey } from "../shared/key-domains.js";
import { PLENTY } from "../helpers/plenty.js";
import { NAME } from "../shared/text-sizes.js";

export const AIRLABS_BASE = process.env.AIRLABS_URL || "https://airlabs.co/api/{v}"; // a versão vem da tabela (shared/api-versions.js)
export const CACHE_MIN = 10;
const UNKNOWN_MIN = 60; // o voo de que a AirLabs ainda não diz a hora: de hora em hora, para a cota do mês não acabar com ele
export const MAX_FLIGHTS = PLENTY;

export const STATUSES = {
  scheduled: "Programado",
  active: "Em voo",
  "en-route": "Em voo",
  landed: "Pousou",
  cancelled: "Cancelado",
  diverted: "Desviado",
  unknown: "Sem informação",
};

const CODE_RE = /^[A-Z0-9]{2}\d{1,4}[A-Z]?$/;
const DATA_RE = /^\d{4}-\d{2}-\d{2}$/;

/** Normaliza o código IATA do voo (ex.: "la 3021" -> "LA3021"); vazio se inválido. */
export function cleanCode(v) {
  const s = String(v || "").toUpperCase().replace(/[\s-]+/g, "").trim();
  return CODE_RE.test(s) ? s : "";
}

/** Valida AAAA-MM-DD; vazio se inválido. */
export function cleanDate(v) {
  const s = String(v || "").trim().slice(0, 10);
  if (!DATA_RE.test(s)) return "";
  const [y, m, d] = s.split("-").map(Number);
  const dt = new Date(Date.UTC(y, m - 1, d));
  return dt.getUTCFullYear() === y && dt.getUTCMonth() === m - 1 && dt.getUTCDate() === d ? s : "";
}

/** Extrai HH:MM de "2026-12-20 14:30" ou ISO. */
export function timeOf(s) {
  const m = String(s || "").match(/(?:^|[\sT])(\d{2}:\d{2})(?:$|[:\sZ+-])/);
  return m ? m[1] : "";
}

function monthOf(now = new Date()) {
  const d = now instanceof Date ? now : new Date(now);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`;
}

function addDays(ymd, n) {
  const [y, m, d] = ymd.split("-").map(Number);
  const dt = new Date(Date.UTC(y, m - 1, d + n));
  return `${dt.getUTCFullYear()}-${String(dt.getUTCMonth() + 1).padStart(2, "0")}-${String(dt.getUTCDate()).padStart(2, "0")}`;
}

function errorCode(code, message) {
  const e = new Error(message);
  e.code = code;
  return e;
}

/** Converte um registro da AirLabs (/flight ou /schedules) para o formato do app. */
export function normalizeStatus(raw, nowIso = new Date().toISOString()) {
  if (!raw || typeof raw !== "object") return null;
  const stRaw = String(raw.status || "").toLowerCase().trim();
  const situation = stRaw === "en-route" ? "active" : stRaw in STATUSES ? stRaw : "unknown";
  const delay = Math.max(0, Math.round(Number(raw.dep_delayed ?? raw.delayed ?? 0) || 0));
  const txt = (v, n = 24) => String(v == null ? "" : v).trim().slice(0, n);
  return {
    situacao: situation,
    situacao_txt: STATUSES[situation] || STATUSES.unknown,
    companhia: txt(raw.airline_iata || raw.airline_icao, 8).toUpperCase(),
    origem: txt(raw.dep_iata || raw.dep_icao, 8).toUpperCase(),
    destino: txt(raw.arr_iata || raw.arr_icao, 8).toUpperCase(),
    partida_prev: txt(raw.dep_time, 20),
    partida_est: txt(raw.dep_estimated, 20),
    partida_real: txt(raw.dep_actual, 20),
    terminal_partida: txt(raw.dep_terminal, 12),
    portao_partida: txt(raw.dep_gate, 12),
    atraso_min: delay,
    chegada_prev: txt(raw.arr_time, 20),
    chegada_est: txt(raw.arr_estimated, 20),
    chegada_real: txt(raw.arr_actual, 20),
    terminal_chegada: txt(raw.arr_terminal, 12),
    portao_chegada: txt(raw.arr_gate, 12),
    atualizado_em: nowIso,
  };
}

function writeAtomic(file, obj, mode = null) {
  fs.mkdirSync(path.dirname(file), { recursive: true });
  const tmp = `${file}.${process.pid}.${Math.random().toString(36).slice(2, 6)}.tmp`;
  fs.writeFileSync(tmp, JSON.stringify(obj, null, 2), mode ? { mode: mode } : undefined);
  fs.renameSync(tmp, file);
  if (mode) {
    try {
      fs.chmodSync(file, mode);
    } catch {
      /* sistemas sem permissão POSIX */
    }
  }
}

function readJson(file) {
  try {
    const d = JSON.parse(fs.readFileSync(file, "utf8"));
    return d && typeof d === "object" && !Array.isArray(d) ? d : {};
  } catch {
    return {};
  }
}

export class Flights {
  /** banco: o shared/database.js, com os voos; dir: a pasta /data, com a chave. */
  constructor({ dir, banco: bank, base = AIRLABS_BASE, log = { info() {}, warn() {} }, notify = null, fetchFn = (...a) => fetchWithKey("airlabs", ...a) } = {}) {
    this.dir = dir;
    this.base = String(base || AIRLABS_BASE).replace(/\/+$/, "");
    this.log = log;
    this.notify = notify;
    this.fetchFn = fetchFn;
    this.segredosArq = path.join(dir, "segredos.json");
    this.banco = bank;
    this.dados = null; // o que está no banco, depois da primeira leitura
    bank.aoRefazer.push(() => {
      try {
        if (this.dados) this._writeData(this.dados);
      } catch (err) {
        this.log.warn(`Não consegui gravar os voos: ${err.message}`);
      }
    });
  }

  chave() {
    const s = readJson(this.segredosArq);
    return String((s.airlabs && s.airlabs.key) || "").trim();
  }

  saveKey(key) {
    const s = readJson(this.segredosArq);
    const clean = String(key == null ? "" : key).trim();
    if (!clean) delete s.airlabs;
    else s.airlabs = { key: clean };
    writeAtomic(this.segredosArq, s, 0o600);
    return this.estado();
  }

  /** Uma cópia para mudar. O que não deu para ler é um erro: quem não leu não grava por cima. */
  _readData() {
    if (!this.dados) {
      const d = this.banco.lerSe("voos");
      this.dados = { voos: Array.isArray(d.voos) ? d.voos.filter((v) => v && v.id && v.codigo) : [], cota: d.cota && typeof d.cota === "object" ? d.cota : null };
    }
    return structuredClone(this.dados);
  }

  /** Para mostrar: o que não deu para ler agora fica vazio, e a próxima vez tenta de novo. */
  _state() {
    try {
      return this._readData();
    } catch (err) {
      this.log.warn(`Não consegui ler os voos: ${err.message}`);
      return { voos: [], cota: null };
    }
  }

  _writeData(d) {
    const newItem = { voos: d.voos || [], cota: d.cota || null };
    this.banco.gravar("voos", newItem);
    this.dados = structuredClone(newItem);
  }

  /** As consultas do mês, com o último limite que a AirLabs disse; null sem a chave ou antes de ela dizer. */
  cota(now = new Date()) {
    if (!this.chave()) return null;
    const month = monthOf(now);
    const c = this._state().cota;
    const limit = c ? Math.round(Number(c.limite)) || 0 : 0;
    if (limit <= 0) return null;
    const used = c && c.mes === month ? Math.max(0, Math.round(Number(c.usadas) || 0)) : 0;
    return { mes: month, usadas: used, limite: limit, restam: Math.max(0, limit - used), real: false };
  }

  _count(reqKey, now = new Date()) {
    const d = this._readData();
    const month = monthOf(now);
    const prev = d.cota || {};
    const said = reqKey && Number(reqKey.limits_by_month) > 0 ? Math.round(Number(reqKey.limits_by_month)) : 0;
    const limit = said || Number(prev.limite) || 0;
    const used = (prev.mes === month ? Number(prev.usadas) || 0 : 0) + 1;
    d.cota = { mes: month, usadas: used, limite: limit, restam: Math.max(0, limit - used), real: false };
    this._writeData(d);
    return d.cota;
  }

  listItems() {
    return this._state().voos.sort((a, b) => `${a.data}|${a.codigo}`.localeCompare(`${b.data}|${b.codigo}`));
  }

  estado(now = new Date()) {
    return { tem_chave: Boolean(this.chave()), cota: this.cota(now), voos: this.listItems() };
  }

  adicionar({ codigo: code, data, nota: note = "" } = {}) {
    const codeId = cleanCode(code);
    if (!codeId) throw errorCode("invalid_code", "Informe o código do voo (ex.: LA3021 ou G31234).");
    const dt = cleanDate(data);
    if (!dt) throw errorCode("invalid_date", "Informe a data do voo (AAAA-MM-DD).");
    const obs = String(note || "").trim().slice(0, NAME);
    const d = this._readData();
    const already = d.voos.find((v) => v.codigo === codeId && v.data === dt);
    if (already) {
      if (obs) already.nota = obs;
      this._writeData(d);
      return already;
    }
    if (d.voos.length >= MAX_FLIGHTS) throw errorCode("limit", `Limite de ${MAX_FLIGHTS} voos acompanhados atingido.`);
    const newItem = { id: `v${crypto.randomBytes(5).toString("hex")}`, codigo: codeId, data: dt, nota: obs, status: null, avisado: {} };
    d.voos.push(newItem);
    this._writeData(d);
    return newItem;
  }

  remover(idOrCode) {
    const target = String(idOrCode || "").trim();
    if (!target) return false;
    const low = target.toLowerCase();
    const codeId = cleanCode(target);
    const d = this._readData();
    const before = d.voos.length;
    d.voos = d.voos.filter((v) => v.id !== target && v.id.toLowerCase() !== low && (!codeId || v.codigo !== codeId));
    if (d.voos.length === before) return false;
    this._writeData(d);
    return true;
  }

  async _askFor(route, params = {}, now = new Date()) {
    const key = this.chave();
    if (!key) throw errorCode("no_key", "Cole a chave da AirLabs em Mais › Configurações › Integrações.");
    const qs = new URLSearchParams({ ...params, api_key: key });
    let r;
    try {
      r = await this.fetchFn(`${apiAddress("airlabs", this.base)}/${route}?${qs}`, {
        headers: { accept: "application/json", "user-agent": "CronologIA/1.0 (Home Assistant)" },
        signal: AbortSignal.timeout(15000),
      });
    } catch {
      throw errorCode("network", "Não consegui falar com a AirLabs agora. Tente de novo em instantes.");
    }
    const body = await r.json().catch(() => ({}));
    const err = body && body.error;
    const errCode = String((err && err.code) || "").toLowerCase();
    if (r.status === 401 || r.status === 403 || errCode === "unknown_api_key" || errCode === "expired_api_key") {
      throw errorCode("auth", "A AirLabs recusou a chave. Confira em airlabs.co.");
    }
    if (r.status === 429 || errCode.includes("limit")) {
      throw errorCode("quota", "O limite de consultas da AirLabs acabou por agora.");
    }
    if (!r.ok || err) {
      if (errCode === "not_found") {
        this._count(body.request && body.request.key, now);
        return null;
      }
      throw errorCode("api", (err && err.message) || `A AirLabs respondeu ${r.status}.`);
    }
    this._count(body.request && body.request.key, now);
    return body.response ?? null;
  }

  async testar(now = new Date()) {
    if (!this.chave()) return { ok: false, msg: "Cole a chave da AirLabs antes de testar." };
    try {
      await this._askFor("ping", {}, now);
      const c = this.cota(now);
      if (!c) return { ok: true, msg: "Pronta." };
      return { ok: true, msg: `Pronta: ${thousands(c.usadas)} de ${thousands(c.limite)} consultas usadas neste mês (restam ${thousands(c.restam)}).`, cota: c };
    } catch (e) {
      return { ok: false, msg: e.message || "Não deu para testar a AirLabs agora." };
    }
  }

  /** A situação do voo no dia dito (sem dia, o de agora). O mesmo número voa todo dia: a de outro dia só serve para dizer a rota. */
  async queryCode(code, { data = "", agora: now = new Date() } = {}) {
    const codeId = cleanCode(code);
    if (!codeId) throw errorCode("invalid_code", "Código de voo inválido (ex.: LA3021).");
    const iso = (now instanceof Date ? now : new Date(now)).toISOString();
    const live = await this._askFor("flight", { flight_iata: codeId }, now);
    const dt = cleanDate(data);
    const isOther = (x) => !!dt && !!x.dep_time && !String(x.dep_time).startsWith(dt);
    const found = !!live && typeof live === "object" && !Array.isArray(live) && !!(live.flight_iata || live.dep_iata || live.status);
    if (found && !isOther(live)) return normalizeStatus(live, iso);
    const itemList = await this._askFor("schedules", { flight_iata: codeId }, now);
    const all = [...(Array.isArray(itemList) ? itemList : []), ...(found ? [live] : [])].filter((x) => x && typeof x === "object");
    const item = (dt && all.find((x) => String(x.dep_time || "").startsWith(dt))) || all.find((x) => !isOther(x));
    if (item) return normalizeStatus(item, iso);
    const [other] = all;
    return other ? normalizeStatus({ status: "scheduled", airline_iata: other.airline_iata, airline_icao: other.airline_icao, dep_iata: other.dep_iata, dep_icao: other.dep_icao, arr_iata: other.arr_iata, arr_icao: other.arr_icao }, iso) : null;
  }

  _activeInDialog(v, now = new Date()) {
    const today = toIsoDay(now);
    const src = addDays(today, -1);
    const until = addDays(today, 1);
    if (v.data < src || v.data > until) return false;
    const st = v.status && v.status.situacao;
    // o cancelado de que nenhum celular recebeu o aviso continua, até ele chegar
    return st !== "landed" && (st !== "cancelled" || !(v.avisado && v.avisado.cancelado));
  }

  async _notifyIfChanged(v, newItem) {
    if (!newItem) return [];
    const av = v.avisado && typeof v.avisado === "object" ? v.avisado : {};
    const route = newItem.origem && newItem.destino ? ` (${newItem.origem} → ${newItem.destino})` : "";
    const sent = [];
    // true: avisado. O que nenhum celular recebeu (o Home Assistant reiniciando) não conta, e sai na próxima consulta
    const fire = async (title, msg, suffix) => {
      sent.push({ titulo: title, msg });
      try {
        if (this.notify) await this.notify(title, msg, `cronologia-voo-${v.id}-${suffix}`);
        return true;
      } catch (e) {
        this.log.warn(`Aviso do voo ${v.codigo}: ${e.message}`);
        return false;
      }
    };
    if (newItem.situacao === "cancelled" && !av.cancelado) {
      av.cancelado = await fire(`✈️ Voo ${v.codigo} cancelado`, `${v.codigo}${route} aparece como cancelado.`, "canc");
    }
    if (newItem.atraso_min >= 10 && newItem.atraso_min >= (Number(av.atraso) || 0) + 10) {
      const time = timeOf(newItem.partida_est || newItem.partida_prev);
      const extra = [time ? `nova partida ${time}` : "", newItem.portao_partida ? `Portão ${newItem.portao_partida}` : ""].filter(Boolean).join(" · ");
      if (await fire(`✈️ Voo ${v.codigo} atrasado`, `${v.codigo}${route} atrasou ${newItem.atraso_min} min${extra ? ` · ${extra}` : ""}.`, "atraso")) av.atraso = newItem.atraso_min;
    }
    if (newItem.portao_partida && newItem.portao_partida !== av.portao) {
      const changed = Boolean(av.portao);
      const time = timeOf(newItem.partida_est || newItem.partida_prev);
      const local = [newItem.terminal_partida ? `Terminal ${newItem.terminal_partida}` : "", `Portão ${newItem.portao_partida}`].filter(Boolean).join(", ");
      const title = changed ? `✈️ Mudou o portão do voo ${v.codigo}` : `✈️ Portão do voo ${v.codigo}`;
      if (await fire(title, `${v.codigo}${route}: embarque no ${local}${time ? ` · partida ${time}` : ""}.`, "portao")) av.portao = newItem.portao_partida;
    }
    v.avisado = av;
    return sent;
  }

  async refreshFlight(id, { forcar: force = false, agora: now = new Date() } = {}) {
    const d = this._readData();
    const v = d.voos.find((x) => x.id === id);
    if (!v) throw errorCode("not_found", "Voo não encontrado.");
    const ms = now instanceof Date ? now.getTime() : Date.parse(now);
    const last = Math.max(v.status && v.status.atualizado_em ? Date.parse(v.status.atualizado_em) : 0, Date.parse(v.procurado) || 0);
    const wait = v.status && v.status.partida_prev ? CACHE_MIN : UNKNOWN_MIN;
    if (!force && last && ms - last < wait * 60 * 1000) return { voo: v, alertas: [], cache: true };
    const st = await this.queryCode(v.codigo, { data: v.data, agora: now });
    const alerts = [];
    if (st) {
      v.status = st;
      alerts.push(...(await this._notifyIfChanged(v, st)));
    }
    v.procurado = new Date(ms).toISOString(); // também sem resposta
    const saved = this._readData(); // a consulta demora: a cota dela, e um voo posto ou tirado enquanto isso, ficam
    const i = saved.voos.findIndex((x) => x.id === id);
    if (i >= 0) saved.voos[i] = { ...saved.voos[i], procurado: v.procurado, ...(st ? { status: v.status, avisado: v.avisado } : {}) };
    this._writeData(saved);
    return { voo: v, alertas: alerts, cache: false };
  }

  async refreshAll({ forcar: force = false, soAtivos: activeOnly = false, agora: now = new Date() } = {}) {
    if (!this.chave()) return { atualizados: 0, alertas: [], voos: this.listItems() };
    const itemList = this.listItems().filter((v) => !activeOnly || this._activeInDialog(v, now));
    let refreshed = 0;
    const alerts = [];
    for (const v of itemList) {
      try {
        const r = await this.refreshFlight(v.id, { forcar: force, agora: now });
        if (!r.cache && r.voo.status) refreshed += 1;
        alerts.push(...r.alertas);
      } catch (e) {
        this.log.warn(`Voo ${v.codigo}: ${e.message}`);
        if (e.code === "auth" || e.code === "quota") break;
      }
    }
    return { atualizados: refreshed, alertas: alerts, voos: this.listItems() };
  }
}
