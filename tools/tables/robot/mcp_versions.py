"""As versões do MCP: compara as que o CorrerIA fala com a mais nova da especificação e a da extensão das telas. Não é tabela, porque uma versão nova pede código novo: só lembra
uma pessoa. Rascunho e candidata a lançamento não contam."""
import json
import re

import fetch

CODE = "https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/apps/correria/app/{}"
SPEC = "https://modelcontextprotocol.io/specification/versioning.md"
SPEC_CHANGES = "https://modelcontextprotocol.io/specification/{}/changelog"
SCREENS = "https://api.github.com/repos/modelcontextprotocol/ext-apps/contents/specification"
SCREENS_CHANGES = "https://github.com/modelcontextprotocol/ext-apps/tree/main/specification/{}"
DAY = r"20\d\d-[01]\d-[0-3]\d"


def ours(get):
    """{o quê: (a versão mais nova que o código fala, o arquivo)}."""
    found = {}
    for what, file, pattern in (("spec", "ai/mcp.py", rf'(?m)^VERSOES = \("({DAY})"'), ("client", "integrations/mcp_client.py", rf'(?m)^VERSAO_MCP = "({DAY})"'),
                                ("screens", "ai/chat_app.html", rf"protocolVersion: '({DAY})'")):
        m = re.search(pattern, get(CODE.format(file)))
        if not m:
            raise fetch.WrongPage(f"não achei a versão do MCP em {file}")
        found[what] = (m[1], file)
    return found


def newest_spec(get):
    m = re.search(rf"\*\*current\*\* protocol version is \[?\**({DAY})\b(?!-)", get(SPEC))
    if not m:
        raise fetch.WrongPage("a página das versões do MCP não diz mais qual é a de hoje")
    return m[1]


def newest_screens(get):
    """A pasta mais nova da especificação das telas: cada versão que saiu tem a dela, com o dia no nome."""
    try:
        days = [str(row["name"]) for row in json.loads(get(SCREENS)) if re.fullmatch(DAY, str(row["name"]))]
    except (ValueError, LookupError, TypeError) as e:
        raise fetch.WrongPage("a lista das versões da extensão das telas mudou de forma") from e
    if not days:
        raise fetch.WrongPage("a extensão das telas não mostra mais nenhuma versão com dia")
    return max(days)


def review(get=fetch.page):
    """(as issues, o resumo). Uma por versão nova: fechada, não volta."""
    mine, spec, screens = ours(get), newest_spec(get), newest_screens(get)
    issues = []
    for what, title, newest, changes in ((("spec", "client"), "a especificação", spec, SPEC_CHANGES), (("screens",), "a extensão das telas", screens, SCREENS_CHANGES)):
        behind = [mine[w] for w in what if mine[w][0] < newest]
        if behind:
            issues.append({"mark": f"mcp {what[0]} {newest}", "title": f"MCP: saiu {title} de {newest}",
                           "body": f"**O que mudou:** {changes.format(newest)}\n\n**A nossa:** " + ", ".join(f"{version} em `apps/correria/app/{file}`" for version, file in behind)
                                   + ".\n\nQuem já conecta continua com a de antes, enquanto os dois lados falarem uma igual.\n\n**O que fazer:** leia o que mudou, ensine o código a falar a nova e ponha a data dela na lista. "
                                     "Se for esperar, feche esta issue: esta versão não avisa de novo."})
    return issues, f"a especificação é a de {spec}, e a das telas, a de {screens}"
