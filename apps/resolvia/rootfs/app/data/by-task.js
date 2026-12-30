// Os mapas do que o app guarda de cada tarefa, {todo.x: {a chave da tarefa: valor}}: limpar o que veio do arquivo e pôr, trocar ou tirar o valor de uma.
// Não usa nada do Node.
import { taskKey } from "../helpers/task-key.js";

const isObject = (v) => !!v && typeof v === "object" && !Array.isArray(v);
export const isList = (id) => typeof id === "string" && /^todo\.[a-z0-9_]+$/.test(id);

/**
 * O mapa que veio do arquivo, só com as listas e os valores que servem. valueOf(v): o valor limpo, ou null, que sai; max: quantas tarefas por lista;
 * keyOf: como se escreve a chave.
 */
export function cleanByTask(raw, valueOf, { max = Infinity, keyOf = taskKey } = {}) {
  const out = {};
  for (const [id, tasks] of Object.entries(isObject(raw) ? raw : {})) {
    if (!isList(id) || !isObject(tasks)) continue;
    const map = {};
    for (const [k, v] of Object.entries(tasks).slice(0, max)) {
      const key = keyOf(k);
      const value = valueOf(v);
      if (key && value != null) map[key] = value;
    }
    if (Object.keys(map).length) out[id] = map;
  }
  return out;
}

/** O mapa com o valor de uma tarefa posto, trocado ou tirado (null); was: a chave do nome de antes, que sai. */
export function withTask(all, id, key, value, was = null) {
  if (!isList(id)) throw new Error("Not a to-do entity");
  if (!key) throw new Error("Task name required");
  const map = { ...((all && all[id]) || {}) };
  if (was != null && was !== key) delete map[was];
  if (value != null) map[key] = value;
  else delete map[key];
  const out = { ...(all || {}) };
  if (Object.keys(map).length) out[id] = map;
  else delete out[id];
  return out;
}
