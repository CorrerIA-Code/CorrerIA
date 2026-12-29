// Gravar um JSON sem nunca deixar um arquivo pela metade: escreve ao lado e troca o nome.
import fs from "node:fs";
import path from "node:path";

export function gravar(arq, d) {
  fs.mkdirSync(path.dirname(arq), { recursive: true });
  fs.writeFileSync(`${arq}.novo`, JSON.stringify(d), { mode: 0o600 });
  fs.renameSync(`${arq}.novo`, arq);
}

/** O que está no arquivo; `seNao` quando ele não existe. Um arquivo estragado é erro: gravar por cima perderia o que há nele. */
export const ler = (arq, seNao) => (fs.existsSync(arq) ? JSON.parse(fs.readFileSync(arq, "utf8")) : seNao);
