"""O que o ajudante do Programar faz sozinho, o que espera o Sim da pessoa e o que ele recusa. Vai junto do coding_helper.py para o computador dela: só a biblioteca padrão."""
import json
import os
import re

_CMD = r"(?:^|[\s;&|(\"'`/\\])"
ENVIA = re.compile(_CMD + r"git(?:\.exe)?(?:\s+-[cC]\s+(?:\"[^\"]*\"|'[^']*'|\S+)|\s+--?[\w-]+(?:=\S+)?)*\s+push\b|" + _CMD + r"gh(?:\.exe)?\s+(?!auth\s+status|search\b|[\w-]+\s+(?:list|view|status|diff|checks|watch|download)\b|api\b(?!.*\s(?:-X|--method|-f|-F|--field|--raw-field|--input)\b))|"
                   r"\b(?:nuvem|pronto|publica\w*|deploy\w*|release)\.(?:py|sh|ps1|m?js)\b", re.I)
APAGA = re.compile(_CMD + r"(?:rm|rmdir|del|erase|rd|ri|unlink|shred|Remove-Item|Clear-Content)(?=\s)|\s-delete\b|\.(?:unlink|rmtree|remove|rmdir|rmSync|unlinkSync|rmdirSync|rm)\(|"
                   r"\bgit\b[^|;&\n]*\b(?:reset\s+--hard|clean\b|branch\s+(?:-D|--delete)|filter-(?:branch|repo)|stash\s+(?:drop|clear)|checkout\s+(?:--|\.)|restore\b)", re.I)
PUBLICA = re.compile(r"\b(?:npm|pnpm|yarn|bun|cargo|poetry|twine|gem|nuget|vsce|docker|podman)\b[^|;&\n]*\b(?:publish|push|upload|deploy)\b|"
                     + _CMD + r"(?:vercel|netlify|firebase|wrangler|fly|flyctl|heroku|az|aws|gcloud|kubectl|terraform|helm|ssh|scp|sftp|rsync|ftp)\s|"
                     r"\b(?:curl|wget|Invoke-WebRequest|iwr|Invoke-RestMethod|irm)\b[^|;&\n]*\s(?:-X|--request|-d|--data[\w-]*|--json|-F|--form|-T|--upload-file|--post-\w+|-Method|-Body|-InFile)\b", re.I)
SISTEMA = re.compile(_CMD + r"(?:shutdown|taskkill|Stop-Process|Stop-Computer|Restart-Computer|schtasks|diskpart|format|sudo|runas|Set-ExecutionPolicy|Set-ItemProperty|New-Service|sc)\s|\breg\s+(?:add|delete)|"
                     r"\s-enc\w*\s|\b(?:iex|Invoke-Expression)\b|base64\s+(?:-d|--decode)|\|\s*(?:sh|bash|zsh|pwsh|powershell|python3?|node)\b", re.I)
SENSIVEL = re.compile(r"[\\/](?:\.ssh|\.aws|\.gnupg|\.git[\\/]hooks|\.claude[\\/]settings[^\\/]*|\.correria-ajudante|\.git-credentials|\.netrc)(?:[\\/]|$)|[\\/]\.credentials|[\\/]\.env(?:\.\w+)?$", re.I)


# os mesmos arquivos no meio de um comando (o .env.exemplo pode), e o que vai para fora por ele
SENSIVEL_CMD = re.compile(r"(?:^|[\s\"'`=(<>@:,\\/])(?:\.env(?!\.(?:ex|sample|template))(?:\.\w+)?(?![\w-])|\.(?:ssh|aws|gnupg|netrc|git-credentials|correria-ajudante|credentials)(?![\w-])|id_(?:rsa|dsa|ecdsa|ed25519)\b)", re.I)
PARA_FORA = re.compile(_CMD + r"(?:curl|wget|Invoke-WebRequest|iwr|Invoke-RestMethod|irm)(?:\.exe)?\s([^|;&\n]*)", re.I)
DAQUI = re.compile(r"[\"']?https?://(?:localhost|127\.0\.0\.1|\[::1\])(?::\d+)?(?:/[^\s$`]*)?")


def para_fora(c):
    """Este comando fala com um endereço que não é o deste computador?"""
    return any("$" in m.group(1) or "`" in m.group(1) or any("." in x or "://" in x for x in m.group(1).split() if not x.startswith("-") and not DAQUI.fullmatch(x)) or not DAQUI.search(m.group(1))
               for m in PARA_FORA.finditer(c))


def dentro(caminho, pasta):
    """Este arquivo fica na pasta do projeto?"""
    c, p = (os.path.normcase(os.path.realpath(x)) for x in (os.path.join(pasta, caminho), pasta))
    return c == p or c.startswith(p.rstrip(os.sep) + os.sep)


# As ferramentas do Claude Code que o ajudante sabe conferir, com o campo que diz em que cada uma mexe
CHECKED = {"Bash": "command", "PowerShell": "command", "Monitor": "command", "Edit": "file_path", "Write": "file_path", "MultiEdit": "file_path", "NotebookEdit": "notebook_path",
           "Read": "file_path", "Grep": "pattern", "Glob": "pattern", "LS": "path"}
# As que não mexem em nada por conta própria: o que elas pedem dentro passa por aqui de novo
HARMLESS = {"WebSearch", "WebFetch", "TodoWrite", "TaskCreate", "TaskGet", "TaskList", "TaskUpdate", "TaskOutput", "TaskStop", "Task", "Agent", "Skill", "ToolSearch", "EnterPlanMode",
            "ExitPlanMode", "NotebookRead", "LSP", "BashOutput", "KillShell"}
OTHER_SERVICE = {"ListMcpResourcesTool", "ReadMcpResourceTool", "ReadMcpResourceDirTool"}


def understands(ferramenta, args):
    """O ajudante sabe o que esta ferramenta faz e achou o campo que diz em quê? Sem isso não há o que conferir, e a resposta é não."""
    field = CHECKED.get(ferramenta)
    if field:
        return isinstance(args.get(field), str) and bool(args[field].strip())
    return ferramenta in HARMLESS or ferramenta in OTHER_SERVICE or ferramenta.startswith("mcp__")


def precisa_do_sim(ferramenta, args, pasta, enviar=False):
    """O que perguntar antes desta ação do Claude Code: (o motivo, o que vai rodar); None quando pode fazer. enviar: a pessoa já disse
    que este pedido pode ir para o GitHub."""
    if CHECKED.get(ferramenta) == "command":
        c = str(args.get("command") or "")
        for rx, motivo in ((APAGA, "apagar"), (PUBLICA, "publicar"), (SISTEMA, "mexer no computador"), (ENVIA, "enviar para o GitHub"),
                           (SENSIVEL_CMD, "ler um arquivo protegido")):
            if rx.search(c) and not (enviar and rx is ENVIA):
                return motivo, c
        return ("usar a internet", c) if para_fora(c) else None
    alvo = str(args.get("file_path") or args.get("notebook_path") or args.get("path") or "")
    if ferramenta in ("Edit", "Write", "MultiEdit", "NotebookEdit"):
        return ("mudar um arquivo fora do projeto", alvo) if not dentro(alvo, pasta) or SENSIVEL.search(os.path.join(pasta, alvo)) else None
    if ferramenta in ("Read", "Grep", "Glob", "LS"):
        return ("ler um arquivo protegido", alvo) if alvo and SENSIVEL.search(os.path.join(pasta, alvo)) else None
    if ferramenta.startswith("mcp__") or ferramenta in OTHER_SERVICE:
        return "usar outro serviço", " ".join(ferramenta.split("__")[1:] or [ferramenta]) + " " + json.dumps(args, ensure_ascii=False)
    return None
