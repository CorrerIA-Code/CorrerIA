// Pelo CorrerIA: o aparelho que marca a rotina, ou que diz a hora de fazer (o mesmo que o Opções › Aparelho da rotina, screens/routines/device-ui.js).
import { MODOS, VERBO, fraseDo } from "../services/device-rules.js";
import { foldText, parseKind } from "../services/kinds.js";

export const deviceTools = (obj) => [
  {
    nome: "aparelho_da_rotina",
    titulo: "O aparelho que marca a rotina",
    grava: true,
    descricao:
      "Liga uma rotina a um aparelho do Home Assistant: o robô terminou e ela aparece feita (modo marca), ou a lavadora terminou e ela aparece para fazer, com o aviso no celular (modo lembra). Sem aparelho, só lista os que servem; com aparelho que diz o estado por palavras, terminou aceita as que querem dizer que acabou (sem elas, a resposta lista as que ele já teve). tirar true desfaz.",
    entrada: obj(
      {
        rotina: { type: "string", description: "O id da rotina, de cronologia_cadastros." },
        aparelho: { type: "string", description: "O id ou o nome do aparelho." },
        quando: { type: "string", enum: Object.keys(VERBO), description: "O que o aparelho faz. Sem isto, terminou." },
        modo: { type: "string", enum: MODOS, description: "marca: a rotina aparece feita. lembra: a rotina só aparece no dia em que isso acontece. Sem isto, marca." },
        terminou: { type: "array", items: { type: "string" }, maxItems: 5, description: "Os estados do aparelho que querem dizer que terminou, quando o CronologIA não os conhece." },
        tirar: { type: "boolean" },
      },
      ["rotina"],
    ),
  },
];

const linhas = (aparelhos) => aparelhos.flatMap((a) => a.opcoes.map((o) => ({ ...o, aparelho: [a.nome, o.nome].filter(Boolean).join(" · ") })));
const nomes = (l) => l.slice(0, 30).map((o) => `${o.aparelho} (${o.id}, ${o.faz})`).join("; ");

/** A resposta da ferramenta. find(id): a rotina da agenda, {raw}; fail: o erro que volta para a IA. */
export async function routineDevice(a, { devices, find, fail }) {
  const { raw } = await find(a.rotina);
  const k = parseKind(raw.description);
  if (!k || k.kind !== "rotina") throw fail("rotina: o id de uma rotina da casa, de cronologia_cadastros.");
  if (a.tirar === true) {
    devices.guarda(raw, null);
    return `«${raw.summary}»: sem aparelho.`;
  }
  const [certos, outros] = [linhas(await devices.lista()), linhas(await devices.lista(true))];
  const quer = String(a.aparelho || "").trim();
  if (!quer) return `Dizem quando terminam, abrem ou desligam: ${nomes(certos) || "nenhum"}. Dizem o estado com palavras que o CronologIA não conhece (mande terminou): ${nomes(outros) || "nenhum"}.`;
  const faz = a.quando || "terminou";
  const acha = (l) => l.find((o) => o.id === quer && o.faz === faz) || l.find((o) => foldText(o.aparelho) === foldText(quer) && o.faz === faz);
  const o = acha(certos) || acha(outros);
  if (!o) throw fail(`«${quer.slice(0, 120)}» não diz quando ${VERBO[faz]}. Sem aparelho, esta ferramenta lista os que servem.`);
  let estados = [];
  if (o.palavras && (a.terminou !== undefined || !certos.includes(o))) {
    const teve = (await devices.estados(o.id)).map((x) => x.estado);
    estados = (Array.isArray(a.terminou) ? a.terminou : []).map((x) => teve.find((y) => foldText(y) === foldText(x))).filter(Boolean);
    if (!estados.length) throw fail(teve.length ? `terminou: diga qual destes estados de ${o.aparelho} quer dizer que acabou: ${teve.join(", ")}.` : `${o.aparelho}: nenhum estado encontrado. Use o aparelho uma vez antes.`);
  }
  const escolha = { id: o.id, faz, modo: a.modo || "marca", aparelho: o.aparelho, ...(estados.length ? { estados } : {}) };
  devices.guarda(raw, escolha);
  return `«${raw.summary}»: ${fraseDo(escolha)}${estados.length ? ` Terminou é: ${estados.join(", ")}.` : ""}`;
}
