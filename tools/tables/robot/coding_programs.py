"""O Programar do CorrerIA abre o Claude Code, o Antigravity ou o Codex no computador da pessoa. Toda semana: a versão de agora de cada um ainda tem as opções e os campos que o ajudante usa? E o
Claude Code ganhou alguma ferramenta? Não é tabela: o ajudante decide o que roda no computador, e só aprende uma coisa nova com código novo. O que ele não conhece, ele recusa."""
import json
import re

import fetch
import watch

HELPER = "`apps/correria/app/integrations/coding_helper.py`"
NPM = "https://registry.npmjs.org/{}/latest"
AGY_RELEASES = "https://antigravity.google/api/releases.json"
TOOLS = "https://code.claude.com/docs/en/tools-reference.md"
CODEX = "https://raw.githubusercontent.com/openai/codex/main/codex-rs"

# (o programa, a fonte oficial, o que o ajudante usa dele). Num par, o nome no ajudante e como ele está escrito na fonte
SOURCES = (
    ("Claude Code", "https://code.claude.com/docs/en/cli-reference.md",
     ("--output-format", "--input-format", "stream-json", "--verbose", "--permission-mode", "--settings", "--permission-prompt-tool", "--append-system-prompt", "--resume", "--strict-mcp-config",
      "claude auth login", ("auth", "claude auth status"))),
    ("Claude Code", "https://cdn.jsdelivr.net/npm/@anthropic-ai/claude-agent-sdk@latest/sdk.d.ts",
     ("can_use_tool", "tool_name", "request_id", "control_request", "control_response", "updatedInput", "behavior", "get_usage", "skip_behaviors", "rate_limits_available", "rate_limits", "five_hour",
      "seven_day", "utilization", "resets_at", "rate_limit_event", "rate_limit_info", "rateLimitType", "resetsAt", "parent_tool_use_id", "is_error", "session_id")),
    ("Claude Code", "https://cdn.jsdelivr.net/npm/@anthropic-ai/claude-code@latest/sdk-tools.d.ts", ("command", "file_path", "notebook_path", "pattern")),
    ("Codex", f"{CODEX}/exec/src/exec_events.rs",
     ("thread_id", "item.completed", "turn.completed", "turn.failed", "changes", "path", ("agent_message", "AgentMessage"), ("command_execution", "CommandExecution"), ("file_change", "FileChange"))),
    ("Codex", f"{CODEX}/exec/src/cli.rs", (("--json", "json"), ("--skip-git-repo-check", "skip-git-repo-check"), ("resume", "Resume"))),
    ("Codex", f"{CODEX}/utils/cli/src/shared_options.rs", (("--sandbox", 'long = "sandbox"'), ("-C", "short = 'C'"))),
    ("Codex", f"{CODEX}/app-server-protocol/schema/json/v2/GetAccountRateLimitsResponse.json", ("rateLimits", "primary", "secondary", "usedPercent", "windowDurationMins", "resetsAt")),
    ("Antigravity", "https://antigravity.google/docs/cli/headless.md", ("--output-format", "stream-json", "--conversation", "conversation_id", "step_update", "step_type", "tool_info", "SUCCESS", "/usage")),
)
# As ferramentas do Claude Code que alguém já olhou, também as que o ajudante recusa de propósito
SEEN = frozenset("""
    Agent Artifact AskUserQuestion Bash BashOutput CodeHost CronCreate CronDelete CronList Edit EndConversation EnterPlanMode EnterWorktree ExitPlanMode ExitWorktree Glob Grep
    KillShell LS LSP ListAgents ListConnectors ListMcpResourcesTool ListPlugins ListSkills McpEvents Monitor MultiEdit NotebookEdit NotebookRead PowerShell PushNotification REPL Read
    ReadMcpResourceDirTool ReadMcpResourceTool ReadNotifications RemoteTrigger ReportFindings ScheduleWakeup SearchMcpRegistry SearchPlugins SearchSkills SendFeedback SendMessage
    SendUserFile ShareOnboardingGuide Skill SubagentHandback SuggestConnectors SuggestPluginInstall SuggestSkills Task TaskCreate TaskGet TaskList TaskOutput TaskStop
    TaskUpdate TodoWrite ToolSearch WaitForMcpServers WebFetch WebSearch Workflow Write
""".split())


def versions(get):
    """A versão mais nova de cada um, para a issue dizer."""
    found = {}
    try:
        for name, package in (("Claude Code", "@anthropic-ai/claude-code"), ("Codex", "@openai/codex")):
            found[name] = str(json.loads(get(NPM.format(package)))["version"])
        found["Antigravity"] = str(json.loads(get(AGY_RELEASES))["latest"]["cli"]["version"])
    except (ValueError, LookupError, TypeError) as e:
        raise fetch.WrongPage(f"a lista das versões mudou de forma: {type(e).__name__} {e}") from e
    return found


def review(get=fetch.page):
    """(as issues, o resumo). Uma por programa que perdeu um nome, e uma pelas ferramentas novas: fechada, não volta."""
    newest, gone, issues = versions(get), {}, []
    for program, source, names in SOURCES:
        text = get(source)
        gone.setdefault(program, []).extend(f"`{used}`, em {source}" for used, there in (n if isinstance(n, tuple) else (n, n) for n in names) if there not in text)
    for program, lost in gone.items():
        if lost:
            issues.append({"mark": f"coding {program.split()[0].lower()} {watch.fingerprint(' '.join(lost))[:16]}", "title": f"Programar: o {program} {newest[program]} mudou algo que o ajudante usa",
                           "body": "A fonte oficial não tem mais:\n\n" + "\n".join(f"- {x}" for x in lost) + f"\n\n**Onde:** {HELPER}\n\n**O que fazer:** veja o que entrou no lugar, ensine o ajudante sem perder o de antes "
                                   "e suba a `VERSAO` dele: a tela pede para baixar de novo. Até lá, a cota fica em branco com um aviso, e o pedido de permissão que ele não entende é recusado."})
    table = re.search(r"(?s)\n\| Tool +\|.*?(?=\n\n)", get(TOOLS))  # a primeira da página: a lista das ferramentas
    tools = set(re.findall(r"(?m)^\| +`([A-Za-z]+)`", table[0] if table else ""))
    if not {"Bash", "Edit", "Read"} <= tools:
        raise fetch.WrongPage("a página das ferramentas do Claude Code não lista mais Bash, Edit e Read")
    new = sorted(tools - SEEN)
    if new:
        issues.append({"mark": f"coding tools {' '.join(new)}", "title": f"Programar: o Claude Code ganhou {'a ferramenta' if len(new) == 1 else 'as ferramentas'} {', '.join(new)}",
                       "body": f"**O que elas fazem:** {TOOLS}\n\n**Onde:** `CHECKED`, `HARMLESS` e `OTHER_SERVICE`, em `apps/correria/app/integrations/coding_permissions.py`, e `SEEN`, em `robot/coding_programs.py`\n\n**O que fazer:** hoje o ajudante recusa cada uma. "
                               "A que mexe em arquivo ou roda comando entra em `CHECKED`, com o campo que diz em quê; a que não mexe em nada, em `HARMLESS`. A que publica, agenda ou manda algo para fora continua recusada. "
                               "Em todos os casos, ponha o nome em `SEEN`."})
    return issues, ", ".join(f"{name} {version}" for name, version in newest.items()) + f"; {len(tools)} ferramentas no Claude Code"
