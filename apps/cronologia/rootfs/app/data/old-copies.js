// Num calendário que só cria e apaga (o do Google), a rotina que volta depois de feita muda de dia criando outra, e a de antes às vezes ficou lá. O
// app já esconde essas cópias (o afterCopies do services/kinds.js); aqui a pessoa as vê e as tira. Antes de apagar, cada calendário é lido de novo e
// a mesma conta é refeita: só sai o que continua sendo cópia. A rotina de verdade, as marcações e os pontos não mudam, e a cópia não vai para os
// Apagados.
import { afterCopies, occurrenceKey, parseKind, ymdOf } from "../services/kinds.js";
import { NO_ANSWER } from "./bring-back.js";

const DELETE = 2; // o que o calendário deixa fazer (supported_features)

/** As que o app esconde agora, nos calendários que deixam apagar: [{key, cal, summary, dia}], por nome e por dia. */
export function oldBackups(home) {
  const hiddenList = new Set((home.index || {}).copias || []);
  if (!hiddenList.size) return [];
  return [...home.occurrences()]
    .filter((o) => hiddenList.has(o.key) && o.raw.uid && home.features(o.cal) & DELETE)
    .map((o) => ({ key: o.key, cal: o.cal, summary: o.raw.summary || "", dia: ymdOf(new Date(o.start)) }))
    .sort((a, b) => a.summary.localeCompare(b.summary, "pt-BR") || a.dia.localeCompare(b.dia));
}

/** Tira do calendário as cópias destas chaves: {sairam, faltam, erro: o que a última recusa disse, ou null}. */
export async function removeCopies(home, keys, log) {
  const whichOnes = new Set(keys);
  const house = home.trocas.casa();
  const gap = [];
  for (const cal of new Set([...whichOnes].map((k) => k.split("|")[0]))) {
    if (!(home.features(cal) & DELETE)) continue;
    const readSet = (await house.ler(cal)).filter((raw) => !home.trocas.isSwapping(cal, raw));
    const backups = afterCopies(readSet.map((raw) => ({ cal, raw, k: parseKind(raw.description) })));
    const theyStay = new Set(readSet.filter((raw) => !backups.has(raw)).map((raw) => raw.uid));
    for (const raw of backups) if (raw.uid && !theyStay.has(raw.uid) && whichOnes.has(occurrenceKey(cal, raw))) gap.push({ cal, uid: raw.uid, summary: raw.summary });
  }
  let theyLeft = 0;
  let error = null;
  for (const { cal, uid, summary } of gap) {
    try {
      await house.mandar({ type: "calendar/event/delete", entity_id: cal, uid });
      theyLeft++;
    } catch (err) {
      log.warn(`Cópias antigas: «${summary}» continua em ${cal}: ${err.message}`);
      error = err;
      if (NO_ANSWER.has(err.code)) break; // a conexão caiu: as outras também não sairiam
    }
  }
  for (const cal of new Set(gap.map((x) => x.cal))) home.refreshCalendar(cal);
  log.info(`Cópias antigas: ${theyLeft} de ${gap.length} saíram do calendário`);
  return { sairam: theyLeft, faltam: gap.length - theyLeft, erro: error };
}
