// O que o app guarda: os backups da pasta share e as Versões anteriores (quantas, de quanto em quanto tempo e quanto deixar livre no disco) e, por quantos
// dias, o Uso da IA, os Apagados e o histórico dos gráficos. É o que cada casa escolhe em Configurações › Dados. O gêmeo do shared/python/kept_copies.py.
import fs from "node:fs";
import { get, valid } from "./house-numbers.js";

export const COPY_NUMBERS = {
  backup_dias: { start: 7, low: 1, high: 90, label: "De quantos em quantos dias criar o backup sozinho", unit: ["dia", "dias"] },
  backup_guardar: { start: 10, low: 1, high: 1000, label: "Quantos backups ficam na pasta share", unit: ["backup", "backups"], unlimited: "Todos" },
  backup_livre: { start: 2000, low: 500, high: 20000, label: "Quanto espaço o backup sozinho deixa livre", unit: ["MB", "MB"] },
  versoes_guardar: { start: 3, low: 1, high: 1000, label: "Quantas Versões anteriores ficam, das automáticas e das de antes de uma mudança", unit: ["versão", "versões"], unlimited: "Todas" },
  uso_ia_dias: { start: 120, low: 30, high: 7300, label: "Por quantos dias o Uso da IA fica guardado", unit: ["dia", "dias"], unlimited: "Sempre" },
  apagados_dias: { start: 30, low: 7, high: 7300, label: "Por quantos dias os apagados ficam em Dados › Apagados", unit: ["dia", "dias"], unlimited: "Sempre" },
  historico_dias: { start: 0, low: 400, high: 7300, label: "Por quantos dias fica o histórico dos gráficos", unit: ["dia", "dias"], unlimited: "Sempre" },
  falar_minutos: { start: 2, low: 1, high: 5, label: "Por quantos minutos o microfone ouve de uma vez", unit: ["minuto", "minutos"] },
};
/** Com as fotos, dos módulos que as guardam. */
export const WITH_PHOTOS = { ...COPY_NUMBERS, foto_lado: { start: 1600, low: 1200, high: 2400, label: "O lado maior das fotos novas", unit: ["pixel", "pixels"] } };
const TIGHT = 1e9; // com menos que isto livre, o Todas não enche o disco: as cópias mais velhas saem

/** Os bytes livres onde fica a pasta. */
export const freeIn = (dir) => {
  const { bavail, bsize } = fs.statfsSync(dir);
  return bavail * bsize;
};
const isTight = (dir, free) => {
  try {
    return free(dir) < TIGHT;
  } catch {
    return false; // sem a resposta do sistema, vale que há espaço
  }
};
/** Os números que vieram num pedido, como ficam guardados (null: o de início). */
export const sentNumbers = (raw) => Object.fromEntries(Object.keys(COPY_NUMBERS).filter((key) => key in raw).map((key) => [key, valid(COPY_NUMBERS[key], raw[key])]));
/** Quantas cópias ficam em dir (Infinity: todas). Com o Todas e o disco no fim, o número de início. */
export const howMany = (options, key, dir, free = freeIn) => get(COPY_NUMBERS, options, key) || (isTight(dir, free) ? COPY_NUMBERS[key].start : Infinity);
/** Por quantos dias guardar (Infinity: sempre). */
export const daysOf = (options, key) => get(COPY_NUMBERS, options, key) || Infinity;
/** De quantos em quantos dias o backup sozinho é criado, e os bytes que ele deixa livres. */
export const everyDays = (options) => get(COPY_NUMBERS, options, "backup_dias");
export const spare = (options) => get(COPY_NUMBERS, options, "backup_livre") * 1e6;
