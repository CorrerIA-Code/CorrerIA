"""Abre no repositório as issues que o update.py deixou, uma só por mudança, e fecha a de um problema que passou. A marca escondida no fim do texto diz qual é, e a que já
existe, aberta ou fechada, não se repete. Uma novidade do mesmo assunto (follows: como começa a marca dele) entra na issue que ainda está aberta, sem abrir outra. python3 robot/issues.py saida/issues.json, com o GITHUB_TOKEN, o GITHUB_REPOSITORY e o ASSIGNEE da ação."""
import json
import os
import re
import sys
import urllib.error
import urllib.request

API = os.environ.get("GITHUB_API_URL") or "https://api.github.com"
BOT = "github-actions[bot]"  # o repositório é público: a marca escrita por outra pessoa não vale
MAX_PAGES, MAX_BYTES, MAX_BODY = 5, 20 * 1024 * 1024, 60_000


def ask(path, token, body=None, method=None):
    request = urllib.request.Request(f"{API}{path}", data=None if body is None else json.dumps(body).encode(), method=method,
                                     headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json", "User-Agent": "CorrerIA-tables", "X-GitHub-Api-Version": "2022-11-28"})
    with urllib.request.urlopen(request, timeout=30) as r:
        return json.loads(r.read(MAX_BYTES))


def known_marks(repository, token):
    """{marca: (o número da issue, se está aberta, o texto dela)}, das que o robô abriu."""
    marks = {}
    for page in range(1, MAX_PAGES + 1):
        found = ask(f"/repos/{repository}/issues?state=all&per_page=100&page={page}", token)
        for x in found:
            if (x.get("user") or {}).get("login") == BOT:
                marks |= {m: (int(x["number"]), x.get("state") == "open", x.get("body") or "") for m in re.findall(r"<!-- tables-robot (.+?) -->", x.get("body") or "")}
        if len(found) < 100:
            break
    return marks


def create(repository, token, issue, assignee):
    """Com o dono como responsável, para o GitHub avisar por e-mail; se o GitHub não aceitar o responsável, a issue nasce sem ele."""
    body = {"title": issue["title"][:200], "body": f"{issue['body'][:MAX_BODY]}\n\n<!-- tables-robot {issue['mark']} -->"}
    try:
        return ask(f"/repos/{repository}/issues", token, {**body, "assignees": [assignee]} if assignee else body)["number"]
    except urllib.error.HTTPError as e:
        if not assignee or e.code != 422:
            raise
        return ask(f"/repos/{repository}/issues", token, body)["number"]


def update(repository, token, number, body, issue):
    """A issue aberta ganha o título novo, um comentário (que avisa por e-mail) e a marca, para a mesma novidade não ser contada de novo."""
    ask(f"/repos/{repository}/issues/{number}/comments", token, {"body": issue["body"][:MAX_BODY]})
    ask(f"/repos/{repository}/issues/{number}", token, {"title": issue["title"][:200], "body": f"{body}\n<!-- tables-robot {issue['mark']} -->"}, "PATCH")


def main(path, env=os.environ):
    with open(path, encoding="utf-8") as f:
        issues = json.load(f)
    if not issues:
        return 0
    repository, token = env["GITHUB_REPOSITORY"], env["GITHUB_TOKEN"]
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", repository):
        raise SystemExit("o GITHUB_REPOSITORY não é um repositório")
    known, new = known_marks(repository, token), 0
    for x in issues:
        number, is_open, _ = known.get(x["mark"], (0, False, ""))
        before, body = next(((n, text) for mark, (n, still_open, text) in known.items() if still_open and x.get("follows") and mark.startswith(x["follows"])), (0, ""))
        if "close" in x:
            if is_open:
                ask(f"/repos/{repository}/issues/{number}/comments", token, {"body": x["close"]})
                ask(f"/repos/{repository}/issues/{number}", token, {"state": "closed"}, "PATCH")
                print(f"- issue {number}: fechada")
        elif not number and before:
            update(repository, token, before, body, x)
            print(f"- issue {before}: tem novidade")
        elif not number:
            print(f"- issue {int(create(repository, token, x, env.get('ASSIGNEE')))}")
            new += 1
    return new


if __name__ == "__main__":
    main(sys.argv[1])
