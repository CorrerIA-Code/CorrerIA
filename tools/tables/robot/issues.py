"""Abre no repositório as issues que o update.py deixou, uma só por mudança: a marca escondida no fim do texto diz qual é, e a que já existe, aberta ou fechada,
não se repete. python3 robot/issues.py saida/issues.json, com o GITHUB_TOKEN e o GITHUB_REPOSITORY da ação."""
import json
import os
import re
import sys
import urllib.request

API = os.environ.get("GITHUB_API_URL") or "https://api.github.com"
MAX_PAGES, MAX_BYTES, MAX_BODY = 5, 20 * 1024 * 1024, 60_000


def ask(path, token, body=None):
    request = urllib.request.Request(f"{API}{path}", data=None if body is None else json.dumps(body).encode(),
                                     headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json", "User-Agent": "CorrerIA-tables", "X-GitHub-Api-Version": "2022-11-28"})
    with urllib.request.urlopen(request, timeout=30) as r:
        return json.loads(r.read(MAX_BYTES))


def known_marks(repository, token):
    marks = set()
    for page in range(1, MAX_PAGES + 1):
        found = ask(f"/repos/{repository}/issues?state=all&per_page=100&page={page}", token)
        marks |= {m for x in found for m in re.findall(r"<!-- tables-robot (.+?) -->", x.get("body") or "")}
        if len(found) < 100:
            break
    return marks


def main(path, env=os.environ):
    with open(path, encoding="utf-8") as f:
        issues = json.load(f)
    if not issues:
        return 0
    repository, token = env["GITHUB_REPOSITORY"], env["GITHUB_TOKEN"]
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", repository):
        raise SystemExit("o GITHUB_REPOSITORY não é um repositório")
    known = known_marks(repository, token)
    new = [x for x in issues if x["mark"] not in known]
    for x in new:
        number = ask(f"/repos/{repository}/issues", token, {"title": x["title"][:200], "body": f"{x['body'][:MAX_BODY]}\n\n<!-- tables-robot {x['mark']} -->"})["number"]
        print(f"- issue {int(number)}")
    return len(new)


if __name__ == "__main__":
    main(sys.argv[1])
