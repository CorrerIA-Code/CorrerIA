// Hook do Claude (PreToolUse em Read, Bash e PowerShell) e do Antigravity (read_file e run_command, pelo .agents/hooks.json): barra a leitura inteira dos arquivos grandes de consulta
// (CHANGELOG.md, DOCS.md, docs/code-map, docs/technical.md), a do código com mais de 16 KB, um trecho de mais de 400 linhas, a dos gerados
// pelo build e a procura solta, que traz tudo o que achou. O tools/peek.py faz as duas coisas com tamanho certo. Só módulos do Node.
// No Claude, saída 2 = barrado, e o texto do stderr vai para ele. No Antigravity, a saída é sempre 0, e a resposta vai escrita em JSON: com outra
// saída, ele deixa passar. Qualquer outro problema deixa passar nos dois.
import { statSync } from "node:fs";
import { resolve } from "node:path";

const QUERY = /(^|[\\/])((CHANGELOG|DOCS|tecnico)\.md|docs[\\/](code-map)[\\/][^\\/]+\.md)$/i;
const GENERATED = /([\\/]rootfs[\\/]app[\\/]www[\\/]|[\\/]preview[\\/][^\\/]+\.html$|[\\/]frontend[\\/]vendor[\\/]|[\\/]shared[\\/]vendor[\\/]|[\\/]economia[\\/]app[\\/]www[\\/]index\.html$)/i;
const MINIMUM = 20 * 1024; // abaixo disso, ler inteiro sai barato
const TEXT = /\.(m?js|py|css|html|json|ya?ml|sh|txt|md)$/i;
const SOURCE_MAX = 16 * 1024; // código acima disso se lê em blocos
const PART_MAX = 400; // linhas de uma vez
const PEEK = "python3 tools/peek.py";

function kb(path) {
  try { return statSync(path).size; } catch { return 0; }
}

let antigravity = false; // quem está perguntando

function block(text) {
  if (antigravity) {
    process.stdout.write(JSON.stringify({ decision: "deny", reason: text.replace("offset e limit", "StartLine e EndLine").replace("(limit 40)", "(EndLine 40)").replace("passe limit", "passe StartLine e EndLine") }));
    process.exit(0);
  }
  process.stderr.write(text + "\n");
  process.exit(2);
}

/** O pedido do Antigravity nas palavras do Claude: {toolCall: {name, args}, cwd}. */
function fromAntigravity({ toolCall, cwd, workspacePaths }) {
  const { name, args = {} } = toolCall, folder = cwd || workspacePaths?.[0] || "";
  if (name === "run_command") return { tool_name: "Bash", cwd: folder, tool_input: { command: args.CommandLine } };
  const limit = args.EndLine ? args.EndLine - (args.StartLine || 1) + 1 : 0;
  return { tool_name: name === "read_file" ? "Read" : "", cwd: folder, tool_input: { file_path: args.Path && resolve(folder, String(args.Path)), limit } };
}

function checkFile(path, hasLimit) {
  if (!path || hasLimit && hasLimit <= PART_MAX) return;
  if (hasLimit && !GENERATED.test(path)) {
    block(`${hasLimit} linhas de uma vez é muito: peça até ${PART_MAX}, ou só a função, com ${PEEK} <arquivo> <palavra>.`);
  }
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
    block(`${path} tem ${Math.round(dimension / 1024)} KB: código se lê em pedaços. O índice: ${PEEK} <arquivo>; só as funções do assunto: ` +
      `${PEEK} <arquivo> <palavra>. Ou offset e limit, até ${PART_MAX} linhas; não releia o que não mudou.`);
  }
}

// A procura em pastas sem um fim (| head) nem um resumo (-l, -c, -m): uma palavra comum num módulo passa de 100 mil letras
function checkSearch(command) {
  for (const part of command.split(/&&|\|\||[;\n]/)) {
    const [first, ...rest] = part.split("|");
    const loose = /(?:^|[\s(])(?:git\s+(?:-C\s+\S+\s+)?grep|rg)\s/.test(first) || /(?:^|[\s(])grep\s(?:[^|]*\s)?-(?:[a-zA-Z]*[rR]|-recursive)/.test(first);
    const short = /\s-(?:[a-zA-Z]*[lcqL]\b|m\s*\d|-count|-files-with|-max-count|-quiet)/.test(first) || />/.test(first) || rest.some((x) => /^\s*(?:head|tail|wc|sort|uniq|awk|xargs|grep|while)\b/.test(x));
    if (loose && !short) {
      block(`Esta procura traz tudo o que achar. ${PEEK} apps/<módulo> <palavra> diz os arquivos e as primeiras linhas; ` +
        `ou feche com | head -n 30, ou peça só os nomes, com -l.`);
    }
  }
}

let inputData = "";
process.stdin.setEncoding("utf8");
process.stdin.on("data", (d) => { inputData += d; });
process.stdin.on("end", () => {
  let e;
  try { e = JSON.parse(inputData); } catch { process.exit(0); }
  if (e?.toolCall) {
    antigravity = true;
    e = fromAntigravity(e);
  }
  const i = (e && e.tool_input) || {};
  if (e.tool_name === "Read") {
    checkFile(i.file_path, Number(i.limit) || 0);
  } else if (e.tool_name === "Bash" || e.tool_name === "PowerShell") {
    // cat/type/Get-Content de um arquivo inteiro, sem pipe depois (com | head, | grep… passa)
    const cmd = String(i.command || "");
    checkSearch(cmd);
    const re = /(?:^|[;&|(]\s*|\s)(?:cat|type|gc|Get-Content)\s+((?:[^;&|\n]*?\s)?["']?([^\s"';&|]+\.(?:md|html|m?js|py|css))["']?)\s*(?=$|[;&\n)])/gi;
    for (const m of cmd.matchAll(re)) {
      if (/-(TotalCount|Head|Tail|First|Last)\b/i.test(m[1])) continue;
      if (/[<>]/.test(m[1])) continue; // cat > arquivo, cat <<EOF: escreve, não lê
      let path = m[2].replace(/^\/([a-z])\//i, "$1:/"); // /c/… do Git Bash
      if (!/^([a-z]:|[\\/])/i.test(path) && e.cwd) path = `${e.cwd}/${path}`;
      checkFile(path, false);
    }
  }
  if (antigravity) process.stdout.write("{}"); // segue como sempre: quem aprova é a pessoa
  process.exit(0);
});
