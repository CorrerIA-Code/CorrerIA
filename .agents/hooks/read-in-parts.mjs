// Hook do Claude (PreToolUse em Read, Bash e PowerShell): barra a leitura inteira dos arquivos grandes de consulta
// (CHANGELOG.md, DOCS.md, docs/code-map, docs/technical.md), a do código com mais de 40 KB e a dos gerados
// pelo build. Ler só o trecho do assunto gasta uma fração dos tokens. Só módulos do Node.
// Saída 2 = barrado, e o texto do stderr vai para o Claude; qualquer outro problema deixa passar (saída 0).
import { statSync } from "node:fs";

const QUERY = /(^|[\\/])((CHANGELOG|DOCS|tecnico)\.md|docs[\\/](code-map)[\\/][^\\/]+\.md)$/i;
const GENERATED = /([\\/]rootfs[\\/]app[\\/]www[\\/]|[\\/]preview[\\/][^\\/]+\.html$|[\\/]frontend[\\/]vendor[\\/]|[\\/]shared[\\/]vendor[\\/]|[\\/]economia[\\/]app[\\/]www[\\/]index\.html$)/i;
const MINIMUM = 20 * 1024; // abaixo disso, ler inteiro sai barato
const TEXT = /\.(m?js|py|css|html|json|ya?ml|sh|txt|md)$/i;
const SOURCE_MAX = 40 * 1024; // código acima disso se lê em blocos

function kb(path) {
  try { return statSync(path).size; } catch { return 0; }
}

function block(text) {
  process.stderr.write(text + "\n");
  process.exit(2);
}

function checkFile(path, hasLimit) {
  if (!path || hasLimit) return;
  if (GENERATED.test(path)) {
    block(`${path} é gerado pelo build (linhas enormes, repete o código-fonte). Leia a fonte (frontend/src, ` +
      `apps/economia/web) ou, se precisa mesmo dele, um trecho: grep -n "palavra" e depois offset e limit.`);
  }
  const dimension = kb(path);
  if (QUERY.test(path) && dimension > MINIMUM) {
    block(`${path} tem ${Math.round(dimension / 1024)} KB: leia só o trecho do assunto. Ache a linha com ` +
      `grep -n "palavra" e leia com offset e limit (ou sed -n 'A,Bp'). CHANGELOG.md: só o topo (limit 40). ` +
      `docs/code-map: grep pelo arquivo ou pela função. ` +
      `Para ler tudo de propósito, passe limit.`);
  }
  if (TEXT.test(path) && dimension > SOURCE_MAX) {
    block(`${path} tem ${Math.round(dimension / 1024)} KB: código se lê em blocos. Ache a função com grep -n e leia ` +
      `100 a 300 linhas em volta (offset e limit, ou sed -n 'A,Bp'); não releia o que não mudou. Para ler tudo de ` +
      `propósito, passe limit.`);
  }
}

let inputData = "";
process.stdin.setEncoding("utf8");
process.stdin.on("data", (d) => { inputData += d; });
process.stdin.on("end", () => {
  let e;
  try { e = JSON.parse(inputData); } catch { process.exit(0); }
  const i = (e && e.tool_input) || {};
  if (e.tool_name === "Read") {
    checkFile(i.file_path, Boolean(i.limit));
  } else if (e.tool_name === "Bash" || e.tool_name === "PowerShell") {
    // cat/type/Get-Content de um arquivo inteiro, sem pipe depois (com | head, | grep… passa)
    const cmd = String(i.command || "");
    const re = /(?:^|[;&|(]\s*|\s)(?:cat|type|gc|Get-Content)\s+((?:[^;&|\n]*?\s)?["']?([^\s"';&|]+\.(?:md|html|js))["']?)\s*(?=$|[;&\n)])/gi;
    for (const m of cmd.matchAll(re)) {
      if (/-(TotalCount|Head|Tail|First|Last)\b/i.test(m[1])) continue;
      if (/[<>]/.test(m[1])) continue; // cat > arquivo, cat <<EOF: escreve, não lê
      let path = m[2].replace(/^\/([a-z])\//i, "$1:/"); // /c/… do Git Bash
      if (!/^([a-z]:|[\\/])/i.test(path) && e.cwd) path = `${e.cwd}/${path}`;
      checkFile(path, false);
    }
  }
  process.exit(0);
});
