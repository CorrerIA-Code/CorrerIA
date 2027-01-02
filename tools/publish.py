#!/usr/bin/env python3
"""Publica o commit de agora e diz numa linha como acabou: confere, manda para o release, espera o GitHub e confere que o main andou e que as versões baixam.

  python3 tools/publish.py                       publica este commit
  python3 tools/publish.py --pr texto.md         antes, abre o PR deste ramo: a 1ª linha do arquivo é o título, e o resto, o texto
  python3 tools/publish.py --watch               só espera a publicação deste commit, que já foi mandada

Leva de 40 minutos a uma hora: rode em segundo plano e espere ele acabar. Ele não escreve nada no meio do caminho, e para na primeira parte que falhar.
Pede o gh já conectado. Não repete uma parte que falhou: antes, é preciso saber por quê (a skill ci-failures). A parte em que a máquina do GitHub travou não falhou:
essa ele manda de novo, uma vez só."""
import json
import re
import subprocess
import sys
import time

import ci_failures
import ci_plan
import together

ROOT, REPO = ci_plan.ROOT, ci_failures.REPO
EVERY, TO_START, LONGEST, SILENT = 60, 5 * 60, 3 * 60 * 60, 15  # segundos entre as perguntas, até a rodada aparecer e no total; respostas perdidas seguidas
STOPPED = ("failure", "cancelled", "timed_out")
FROZEN = "maximum execution time"  # o aviso do GitHub na parte que passou do limite; o teste que trava para antes, no limite do passo, e sai como «failure»
VERSION = re.compile(r'^version:\s*"?([\d.]+)', re.M)


class Stop(Exception):
    """Não deu para publicar, e o porquê."""


def git(*args):
    return subprocess.run(["git", "-C", ROOT, *args], capture_output=True, text=True, encoding="utf-8", errors="replace", check=False)


def said(*args):
    return git(*args).stdout.strip()


def api(path, body=None, method=""):
    """A resposta do GitHub, ou None quando ele não respondeu."""
    call = [ci_failures.GH, "api", f"repos/{REPO}/{path}", *(["-X", method] if method else []), *(["--input", "-"] if body else [])]
    r = subprocess.run(call, input=json.dumps(body) if body else None, capture_output=True, text=True, encoding="utf-8", errors="replace", check=False)
    try:
        return json.loads(r.stdout or "{}") if r.returncode == 0 else None
    except ValueError:
        return None


def versions(commit):
    """{módulo ou extra: versão} naquele commit."""
    found = {name: VERSION.search(said("show", f"{commit}:{ci_plan.folder(app)}/config.yaml")) for app, name in {**ci_plan.NAMES, **ci_plan.EXTRAS}.items()}
    return {name: m[1] for name, m in found.items() if m}


def last_published(commit):
    """O commit da publicação de antes desta: com o main já no lugar novo, é ele que diz o que mudou."""
    done = (api("actions/workflows/release.yml/runs?branch=release&status=success&per_page=10") or {}).get("workflow_runs") or []
    return next((r["head_sha"] for r in done if r["head_sha"] != commit), "origin/main")


def ready():
    """Confere o que faria a publicação parar no meio, antes de mandar."""
    if said("status", "--porcelain"):
        raise Stop("há mudança sem commit")
    if git("fetch", "-q", "origin", "main").returncode:
        raise Stop("o GitHub não respondeu ao git fetch")
    if said("rev-parse", "HEAD") == said("rev-parse", "origin/main"):
        raise Stop("este commit já está no main")
    if git("merge-base", "--is-ancestor", "origin/main", "HEAD").returncode:
        raise Stop("o main andou: git pull --rebase, os testes do que mudou, e de novo")
    if said("diff", "--name-only", "origin/main", "HEAD", "--", ".github/workflows"):
        raise Stop("o commit muda uma ação (.github/workflows), e a ação não leva uma mudança dela mesma: o caminho está na skill release")
    if together.main([]):
        raise Stop("falta mudar algo junto (acima)")
    if said("ls-remote", "origin", "refs/heads/release"):
        raise Stop("há outra publicação em andamento: espere ela acabar, e confira o main")


def open_pull(file):
    with open(file, encoding="utf-8") as f:
        title, _, body = f.read().strip().partition("\n")
    branch = said("rev-parse", "--abbrev-ref", "HEAD")
    if branch in ("HEAD", "main", "release"):
        raise Stop("o PR sai de um ramo com nome: git switch -c <nome>")
    if git("push", "-q", "origin", f"HEAD:refs/heads/{branch}").returncode:
        raise Stop(f"o GitHub recusou o ramo {branch}")
    pull = api("pulls", {"title": title.lstrip("# ").strip(), "head": branch, "base": "main", "body": body.strip()})
    if not pull:
        raise Stop("o PR não abriu (já existe um deste ramo?)")
    return pull["html_url"]


def runs(commit):
    return (api(f"actions/runs?head_sha={commit}&per_page=50") or {}).get("workflow_runs") or []


def release_run(commit):
    """A rodada do release deste commit. Ela demora uns segundos para aparecer."""
    for _ in range(TO_START // 10):
        found = next((r["id"] for r in runs(commit) if r["head_branch"] == "release" and r["path"].endswith("release.yml")), None)
        if found:
            return found
        time.sleep(10)
    raise Stop("a publicação não começou: veja a aba Actions")


def drop_repeated(commit):
    """Os testes do PR são os mesmos da publicação, e as duas rodadas disputariam as máquinas."""
    for _ in range(6):
        found = [r["id"] for r in runs(commit) if r["event"] == "pull_request" and r["path"].endswith("tests.yml")]
        if found:
            for run in found:
                api(f"actions/runs/{run}/cancel", method="POST")
            return
        time.sleep(10)


def jobs(run):
    """As partes da rodada, ou None se o GitHub não respondeu inteiro."""
    found, page = [], 1
    while True:
        answer = api(f"actions/runs/{run}/jobs?per_page=100&page={page}")
        if answer is None:
            return None
        found += answer["jobs"]
        if len(found) >= answer["total_count"] or not answer["jobs"]:
            return found
        page += 1


def frozen(parts):
    """A máquina do GitHub parou de responder nalguma destas partes."""
    return any(FROZEN in (a.get("message") or "") for j in parts if j["conclusion"] in STOPPED for a in api(f"check-runs/{j['id']}/annotations") or [])


def wait(run):
    """Espera calado. Para na primeira parte que falhar: o resto não muda o que há para fazer."""
    start, lost, again = time.time(), 0, False
    while time.time() - start < LONGEST:
        info, parts = api(f"actions/runs/{run}"), jobs(run)
        lost = lost + 1 if info is None or parts is None else 0
        if lost >= SILENT:
            raise Stop(f"o GitHub parou de responder; a publicação segue por lá: rodada {run}, e o --watch volta a esperar")
        first = not info or info.get("run_attempt", 1) == 1
        if again and first:  # o GitHub ainda não recomeçou
            time.sleep(EVERY)
            continue
        bad = {j["name"]: j["conclusion"] for j in parts or [] if j["conclusion"] in STOPPED}
        if bad and first and "failure" not in bad.values() and frozen(parts):
            if info and info["status"] == "completed":  # antes disso, ele recusa
                again = api(f"actions/runs/{run}/rerun-failed-jobs", method="POST") is not None
            time.sleep(EVERY)
            continue
        if bad:  # com uma falha, o GitHub para as outras: elas não são o motivo
            raise Stop(f"falhou: {'; '.join([n for n, c in bad.items() if c == 'failure'] or bad)}. O motivo: python3 tools/ci_failures.py {run}")
        if info and info["status"] == "completed":
            if info["conclusion"] != "success":
                raise Stop(f"a rodada {run} acabou com {info['conclusion']}")
            return len([j for j in parts or [] if j["conclusion"] == "success"])
        time.sleep(EVERY)
    raise Stop(f"passou de {LONGEST // 3600} horas: rodada {run}")


def arrived(commit, before):
    """O main andou e cada versão nova baixa, como a casa baixaria. Devolve os módulos novos, «CorrerIA 1.2.3»."""
    git("fetch", "-q", "origin", "main")
    if git("merge-base", "--is-ancestor", commit, "origin/main").returncode:
        raise Stop("a rodada passou, mas o main não andou")
    now = versions(commit)
    try:
        missing = [x["name"] for x in ci_plan.images()]
    except OSError:
        raise Stop("o main andou, mas não consegui conferir se as versões baixam: python3 tools/ci_plan.py --missing") from None
    if missing:
        raise Stop(f"o main andou, mas ainda não baixa: {', '.join(missing)}")
    return [f"{name} {v}" for name, v in now.items() if before.get(name) != v]


def main(args):
    start, commit, link = time.time(), said("rev-parse", "HEAD"), ""
    try:
        if "--watch" in args:
            before = versions(last_published(commit))
        else:
            ready()
            before = versions("origin/main")
            link = open_pull(args[args.index("--pr") + 1]) if "--pr" in args else ""
            if git("push", "-q", "origin", "HEAD:refs/heads/release").returncode:
                raise Stop("o GitHub recusou o push no release")
        run = release_run(commit)
        if link:
            drop_repeated(commit)
        parts = wait(run)
        new = arrived(commit, before)
    except Stop as why:
        print(f"NÃO PUBLICADO: {why}" + (f". O PR: {link}" if link else ""))
        return 1
    print(f"PUBLICADO em {round((time.time() - start) / 60)} min, {parts} partes: {', '.join(new) or 'nenhuma versão nova'}. O main está em {commit[:9]}." + (f" {link}" if link else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
