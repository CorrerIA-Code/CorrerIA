// Gravar um JSON sem nunca deixar um arquivo pela metade: escreve ao lado e troca o nome.
import fs from "node:fs";
import path from "node:path";

export function write(file, d) {
  fs.mkdirSync(path.dirname(file), { recursive: true });
  fs.writeFileSync(`${file}.novo`, JSON.stringify(d), { mode: 0o600 });
  fs.renameSync(`${file}.novo`, file);
}

/** O que está no arquivo; `seNao` quando ele não existe. Um arquivo estragado é erro: gravar por cima perderia o que há nele. */
export const read = (file, ifNot) => (fs.existsSync(file) ? JSON.parse(fs.readFileSync(file, "utf8")) : ifNot);
