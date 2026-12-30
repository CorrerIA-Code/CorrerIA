"""O arquivo que umas versões de 29/12/2026 gravaram com o nome errado: volta para o nome dele, junto com o que já estava lá."""
import json
import os

from shared import safe_files


def join_choices(old, new):
    """Duas metades das mesmas escolhas: as listas somadas, a chave ligada em qualquer uma das duas e, no resto, o que se escreveu por último."""
    out = dict(old)
    for key, value in new.items():
        before = old.get(key)
        if isinstance(before, list) and isinstance(value, list):
            out[key] = before + [x for x in value if x not in before]
        elif isinstance(before, bool) and isinstance(value, bool):
            out[key] = before or value
        else:
            out[key] = value
    return out


def take_back(right, wrong, join=join_choices, mode=0o600, log=print):
    """right e wrong: o caminho certo e o errado. O errado só sai depois de tudo estar no certo; se um dos dois não abre, os dois ficam como
    estão. Devolve True quando trouxe."""
    if not os.path.exists(wrong):
        return False
    try:
        if not os.path.exists(right):
            safe_files.replace(wrong, right)
        else:
            old, new = safe_files.read_json(right), safe_files.read_json(wrong)
            if not isinstance(old, dict) or not isinstance(new, dict):
                raise ValueError("não é um dicionário")
            safe_files.write(right, json.dumps(join(old, new), ensure_ascii=False), mode)
            os.remove(wrong)
    except (OSError, ValueError) as e:
        log(f"{os.path.basename(wrong)}: não juntei ao {os.path.basename(right)} ({e}); os dois continuam na pasta.")
        return False
    log(f"{os.path.basename(wrong)}: de volta no {os.path.basename(right)}.")
    return True
