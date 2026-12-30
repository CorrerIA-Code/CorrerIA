// As janelas de cadastro dos outros apps que se abrem daqui (a janela O que fazer de uma conversa gravada): o Novo compromisso e o Novo remédio da
// CronologIA e o Novo item do ResolvIA. Cada um diz no integracao.json o endereço da tela dele (tela) e que ela aceita o nome, o dia e a hora já
// escritos (janela_com). Sem isso, a janela abriria vazia: não vale.
import fs from "node:fs";
import path from "node:path";
import { SCREEN_RE } from "../shared/correria.js";

const screenOf = (root, app) => {
  try {
    const j = JSON.parse(fs.readFileSync(path.join(root, app, "integracao.json"), "utf8"));
    return Array.isArray(j.janela_com) && ["nome", "data", "hora"].every((k) => j.janela_com.includes(k)) && SCREEN_RE.test(j.tela || "") ? j.tela : "";
  } catch {
    return "";
  }
};

/** {cronologia, resolvia}: o endereço da tela de cada um, ou "" (sem o app, nunca aberto ou de antes). */
export const appsDialogs = (root) => ({ cronologia: screenOf(root, "cronologia"), resolvia: screenOf(root, "resolvia") });
