#!/usr/bin/env python3
"""As falhas de uma rodada do GitHub, curtas: cada parte que falhou, o que ela disse e a linha do código. Pede o gh já conectado.

  python3 tools/ci_failures.py            a última rodada dos testes no main
  python3 tools/ci_failures.py <rodada>   uma rodada pelo número
  python3 tools/ci_failures.py --wait     espera a rodada acabar e então diz

A mesma causa no mesmo lugar aparece uma vez, com quantos testes ela derrubou. O registro inteiro de cada parte fica na pasta que o fim da saída diz."""
import collections
import concurrent.futures
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

GH = shutil.which("gh") or r"C:\Program Files\GitHub CLI\gh.exe"
REPO = "CorrerIA-Code/CorrerIA"
STAMP = re.compile(r"(?m)^\ufeff?\S+Z ")
UNITTEST = re.compile(r"^(?:FAIL|ERROR): (\S+) \(([^)\s]+)", re.M)
LINES = re.compile(r"^(?:XX .+|\s*FAIL .+|✗ .+|\s+✖ .+|not ok .+|##\[error\](?!Process completed).+)$", re.M)
CAUSE = re.compile(r"^(?:\w+\.)*\w*(?:Error|Exception|Exit|Timeout\w*)\b.*$", re.M)
DONE = re.compile(r"^\s*(?:✔|✖|ok|XX) .+$", re.M)  # um teste que acabou
STOPPED = ("cancelled", "timed_out")  # a parte que o GitHub parou no meio: não diz «failure», e o que não rodou parecia certo
PLACE = re.compile(r'File "[^"]*?/((?:apps|shared|site|tools|extras)/[^"]+)", line (\d+)')


def gh(*args):
    return subprocess.run([GH, *args], capture_output=True, text=True, encoding="utf-8", errors="replace", check=False).stdout


def run_info(run):
    return json.loads(gh("run", "view", run, "-R", REPO, "--json", "status,conclusion,jobs,displayTitle,headSha") or "{}")


def failures(log):
    """As falhas do registro de uma parte: [(o que falhou, a causa, onde)]."""
    log, out = STAMP.sub("", log), []
    for block in re.split(r"^={60,}\n", log, flags=re.M)[1:]:
        if m := UNITTEST.match(block):
            causes, places = CAUSE.findall(block), PLACE.findall(block)
            out.append((f"{m[2].rsplit('.', 1)[0]}.{m[1]}" if m[1] not in m[2] else m[2], (causes or [""])[-1][:220], ":".join(places[-1]) if places else ""))
    for line in LINES.findall(log):
        line = re.sub(r"\s+", " ", line).strip()
        if not re.search(r"\b0 (?:FAIL|failed|com falha)|FAIL_ON_ERROR", line):
            out.append((line[:260], "", ""))
    return list(dict.fromkeys(out))


def unfinished(log):
    """O que dizer de uma parte parada no meio: o último teste que acabou antes de ela travar."""
    done = DONE.findall(STAMP.sub("", log))
    return "PAROU NO MEIO: os testes não acabaram, e o que falta ninguém conferiu" + (f". O último que acabou: {' '.join(done[-1].split())[:160]}" if done else "")


def main(args):
    names = [a for a in args if not a.startswith("--")]
    run = names[0] if names else (json.loads(gh("run", "list", "-R", REPO, "-w", "tests.yml", "-b", "main", "-L", "1", "--json", "databaseId") or "[]") or [{}])[0].get("databaseId")
    if not run:
        print("Não achei a rodada. O gh está conectado? (gh auth status)")
        return 1
    run = str(run)
    info = run_info(run)
    if not info:  # sem a resposta, uma lista vazia pareceria tudo certo
        print(f"O GitHub não respondeu sobre a rodada {run}. O número está certo, e o gh, conectado? (gh auth status)")
        return 1
    while "--wait" in args and info.get("status") != "completed":
        time.sleep(60)
        info = run_info(run) or info
    jobs = info.get("jobs") or []
    print(f"{run} {info.get('displayTitle')} ({str(info.get('headSha'))[:9]}): " + ", ".join(f"{n} {k}" for k, n in collections.Counter(j["conclusion"] or j["status"] for j in jobs).most_common()))
    bad, folder = [j for j in jobs if j["conclusion"] in ("failure", *STOPPED)], tempfile.mkdtemp(prefix=f"ci-{run}-")
    with concurrent.futures.ThreadPoolExecutor(6) as pool:
        logs = list(pool.map(lambda j: gh("api", "--allow-escape-sequences", f"repos/{REPO}/actions/jobs/{j['databaseId']}/logs"), bad))
    found = collections.OrderedDict()
    for job, log in zip(bad, logs):
        with open(os.path.join(folder, f"{job['databaseId']}.txt"), "w", encoding="utf-8") as f:
            f.write(STAMP.sub("", log))
        said = failures(log) + ([(unfinished(log), "", "")] if job["conclusion"] in STOPPED else [])
        for what, cause, place in said or [("sem uma linha de falha conhecida: abra o registro", "", "")]:
            found.setdefault((cause, place) if cause else (what,), []).append((job["name"], what, cause, place))
    for group in found.values():
        _, what, cause, place = group[0]
        more = len({g[1] for g in group}) - 1
        print(f"\n[{'; '.join(dict.fromkeys(g[0] for g in group))}] {what}" + (f" e mais {more}" if more else "") + "".join(f"\n    {x}" for x in (cause, place) if x))
    if bad:
        print("\nOs registros: " + folder.replace(os.sep, "/"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
