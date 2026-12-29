"""O robots.txt de um site: as regras que valem para qualquer programa (User-agent: *) e se um endereço pode ser aberto."""
import re

MAX_SIZE = 500_000  # o que o Google lê de um robots.txt


def parse_rules(text):
    """[("allow" | "disallow", o caminho)] do grupo que vale para todos."""
    groups, current, after_agent = [], None, False
    for line in str(text or "")[:MAX_SIZE].splitlines():
        clean = line.split("#", 1)[0].strip()
        if ":" not in clean:
            continue
        key, value = (x.strip() for x in clean.split(":", 1))
        key = key.lower()
        if key == "user-agent":
            if not after_agent:
                current = {"agents": [], "rules": []}
                groups.append(current)
            current["agents"].append(value.lower())
            after_agent = True
            continue
        after_agent = False
        if key in ("allow", "disallow") and current is not None:
            current["rules"].append((key, value))
    return [rule for group in groups if "*" in group["agents"] for rule in group["rules"]]


def refuses_ai(text):
    """O site escreveu que o conteúdo dele não vai para uma IA (o Content-Signal: ai-input=no)."""
    return bool(re.search(r"(?im)^\s*content-signal\s*:[^\n]*\bai-input\s*=\s*no\b", str(text or "")[:MAX_SIZE]))


def _matches(pattern, path):
    """O * e o $ do fim, sem expressão regular: uma regra com muitos * num endereço comprido prenderia o programa inteiro."""
    anchored = pattern.endswith("$")
    first, *rest = (pattern[:-1] if anchored else pattern).split("*")
    if not path.startswith(first):
        return False
    at = len(first)
    if not rest:
        return not anchored or at == len(path)
    for piece in rest[:-1]:
        found = path.find(piece, at)
        if found < 0:
            return False
        at = found + len(piece)
    return path.endswith(rest[-1]) and len(path) - len(rest[-1]) >= at if anchored else path.find(rest[-1], at) >= 0


def is_allowed(rules, path):
    """A regra mais comprida que serve decide; no empate, a que deixa."""
    best = None
    for kind, pattern in rules:
        if pattern and _matches(pattern, path) and (best is None or len(pattern) > best[0] or (len(pattern) == best[0] and kind == "allow")):
            best = (len(pattern), kind)
    return best is None or best[1] == "allow"
