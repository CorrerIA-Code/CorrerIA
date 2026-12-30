"""Os códigos dos aplicativos com que o CorrerIA e o OdisseIA entram na Amazon (amazon-app.json) e nas lojas de jogos
(store-codes.json), lidos dos projetos abertos de onde vieram. Só entra o que tem o
formato certo: um código novo, com dois projetos de acordo; uma versão, com um só, e nunca para trás. O resto vira issue. Um endereço de site nunca vem daqui."""
import copy
import json
import re
from typing import NamedTuple

import fetch

RAW = "https://raw.githubusercontent.com/"
FILE_BYTES = 2 * 1024 * 1024
ALEXA = "chemelli74/aioamazondevices/main/src/aioamazondevices/const/http.py"
KINDLE = "silvercj/ha-kindle-reading/main/custom_components/kindle_reading/api.py"
EPIC = "legendary-gl/legendary/master/legendary/api/egs.py"
GOG = "Heroic-Games-Launcher/heroic-gogdl/main/gogdl/auth.py"
NILE, NILE_LIBRARY = "imLinguin/nile/main/nile/api/authorization.py", "imLinguin/nile/main/nile/api/library.py"
LUTRIS = "lutris/lutris/master/lutris/"
LUTRIS_EPIC, LUTRIS_GOG, LUTRIS_AMAZON, LUTRIS_EA = (f"{LUTRIS}services/{name}.py" for name in ("egs", "gog", "amazon", "ea_app"))
LUTRIS_UBISOFT = f"{LUTRIS}util/ubisoft/consts.py"
XBOX = "justin-delano/PlayniteAchievements/main/source/Providers/Xbox/XboxSessionManager.cs"
XBOX_PLUGIN = "Lacro59/playnite-plugincommon/master/CommonPlayniteShared/PluginLibrary/XboxLibrary/Services/XboxAccountClient.cs"
EA = "melcom-creations/galaxy-integration-ea/main/src/http_client.py"
PSN, PSN_QUERIES = "achievements-app/psn-api/main/src/authenticate/exchangeAccessCodeForAuthTokens.ts", "achievements-app/psn-api/main/src/graphql/operationHashes.ts"
PSNAWP = "isFakeAccount/psnawp/master/src/psnawp_api/core/authenticator.py"
HEX, UUID = r"[0-9a-f]{%d}", r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}"
VERSION = r"\d{1,6}(?:\.\d{1,8}){1,3}"
DEVICE = r"A[0-9A-Z]{9,15}"


class Code(NamedTuple):
    shape: str  # o formato inteiro do código
    sources: tuple  # ((o arquivo no GitHub, a expressão que acha o código), …)
    alone: bool = False  # um projeto só basta: a versão, que só anda para a frente, ou o que não abre nada se vier errado


def constant(name):
    """name = "valor", em Python, C# ou TypeScript, com qualquer uma das aspas."""
    return rf'(?m)^[^"\'\n]{{0,60}}\b{name}\s*=\s*["\']([^"\'\n]{{1,200}})["\']'


def key(name):
    """"name": "valor", num dicionário."""
    return rf'"{name}":\s*"([^"\n]{{1,200}})"'


CODES = {
    "amazon-app": {
        "aparelho": Code(DEVICE, ((ALEXA, constant("AMAZON_DEVICE_TYPE")),)),
        "versao": Code(VERSION, ((ALEXA, constant("AMAZON_APP_VERSION")),), True),
        "ios": Code(VERSION, ((ALEXA, constant("AMAZON_CLIENT_OS")),), True),
        "mapa": Code(VERSION, ((ALEXA, constant("AMAZON_MAP_SDK_VERSION")),), True),
        "chrome": Code(VERSION, ((ALEXA, r'"Browser": "[^"\n]{1,200} Chrome/([\d.]{1,40}) '),), True),
        "kindle": Code(r"\d{6,12}", ((KINDLE, constant("CLIENT_VERSION")),), True),
    },
    "store-codes": {
        "epic.cliente": Code(HEX % 32, ((EPIC, constant("_user_basic")), (LUTRIS_EPIC, r'HTTPBasicAuth\(\s*"([^"\n]{1,80})"'))),
        "epic.segredo": Code(HEX % 32, ((EPIC, constant("_pw_basic")), (LUTRIS_EPIC, r'HTTPBasicAuth\(\s*"[^"\n]{1,80}",\s*"([^"\n]{1,80})"'))),
        "gog.cliente": Code(r"\d{10,25}", ((GOG, constant("CLIENT_ID")), (LUTRIS_GOG, constant("client_id")))),
        "gog.segredo": Code(HEX % 64, ((GOG, constant("CLIENT_SECRET")), (LUTRIS_GOG, constant("client_secret")))),
        "xbox.cliente": Code(UUID, ((XBOX, constant("ClientId")), (XBOX_PLUGIN, constant("client_id")))),
        "amazon.aparelho": Code(DEVICE, ((NILE, key("device_type")), (LUTRIS_AMAZON, key("device_type")))),
        "amazon.versao": Code(VERSION, ((NILE, key("app_version")), (LUTRIS_AMAZON, key("app_version")))),
        "amazon.sistema": Code(VERSION, ((NILE, key("os_version")), (LUTRIS_AMAZON, key("os_version")))),
        "amazon.programa": Code(VERSION, ((NILE_LIBRARY, r"agslauncher\.win/([\d.]{1,40})\""), (LUTRIS_AMAZON, r"agslauncher\.win/([\d.]{1,40})\""))),
        "amazon.chave": Code(UUID, ((NILE_LIBRARY, key("keyId")), (LUTRIS_AMAZON, key("keyId")))),
        "ea.cliente": Code(r"[A-Z][A-Z0-9_]{3,40}", ((LUTRIS_EA, key("client_id")),)),
        "ea.consulta": Code(r"[A-Z][A-Z0-9-]{3,40}", ((EA, key("x-client-id")),)),
        "ubisoft.aplicativo": Code(UUID, ((LUTRIS_UBISOFT, constant("CLUB_APPID")),)),
        "psn.acesso": Code(r"[A-Za-z0-9+/]{40,120}={0,2}", ((PSN, r'"Basic ([^"\n]{1,200})"'), (PSNAWP, r'"Basic ([^"\n]{1,200})"'))),
        # só o psn-api tem a consulta: uma errada não abre nada, só não traz os jogos
        "psn.compras": Code(HEX % 64, ((PSN_QUERIES, r'getPurchasedGameListHash\s*=\s*"([^"\n]{1,100})"'),), True),
    },
}
PAIRS = (("epic.cliente", "epic.segredo"), ("gog.cliente", "gog.segredo"))  # um só vale com o outro: mudam juntos ou não mudam
NAMES = {"amazon-app": "Entrada na Amazon", "store-codes": "Entrada nas lojas de jogos"}


def project(path):
    """O projeto de um arquivo: dono/nome."""
    return "/".join(path.split("/")[:2])


def projects(name):
    """{o nome no registro da rodada: a página} dos projetos de uma tabela."""
    return {f"Projeto {where}": f"https://github.com/{where}" for where in sorted({project(path) for code in CODES[name].values() for path, _ in code.sources})}


def is_older(new, old):
    """A versão nova é menor que a de agora? Só para o que é número com pontos."""
    if not re.fullmatch(r"\d+(?:\.\d+)*", new) or not re.fullmatch(r"\d+(?:\.\d+)*", old):
        return False
    return [int(x) for x in new.split(".")] < [int(x) for x in old.split(".")]


def _place(data, field):
    """O dicionário e a chave de «epic.cliente» ou de «versao»."""
    *parents, key = field.split(".")
    for parent in parents:
        data = data[parent]
    return data, key


def _find(code, read):
    """({valor: [os projetos]}, [os projetos que não têm mais o código onde ele ficava])."""
    found, lost = {}, []
    for path, pattern in code.sources:
        m = re.search(pattern, read(path))
        if m and re.fullmatch(code.shape, m.group(1)):
            found.setdefault(m.group(1), []).append(project(path))
        else:
            lost.append(project(path))
    return found, lost


def _doubt(name, field, value, text):
    return {"mark": f"{name} {field} {value}"[:200], "title": f"{NAMES[name]}: conferir {field}", "body": text}


def update(name, table, today, get=fetch.download):
    """(a tabela nova ou None, [o que mudou], [as dúvidas, cada uma uma issue], {projeto: por que não respondeu})."""
    data, changed, doubts, failed, files, unsure = copy.deepcopy(table["data"]), {}, [], {}, {}, set()

    def read(path):
        """O texto do arquivo; "" quando ele não existe mais; None quando o GitHub não respondeu."""
        if path not in files:
            try:
                files[path] = get(RAW + path, FILE_BYTES).decode("utf-8", "replace")
            except fetch.FetchError as e:
                files[path] = "" if str(e).endswith(" 404") else None
                if files[path] is None:
                    failed[project(path)] = str(e)
        return files[path]

    for field, code in CODES[name].items():
        if None in [read(path) for path, _ in code.sources]:
            unsure.add(field)
            continue
        found, lost = _find(code, read)
        place, key = _place(data, field)
        old = place[key]
        doubts += [_doubt(name, field, f"lost {where}", f"O projeto https://github.com/{where} não tem mais o código `{field}` onde ele ficava, ou ele mudou de formato. A tabela continua com `{old}`.") for where in lost]
        unsure |= {field} if lost else set()
        new = [value for value in found if value != old]
        if not new:
            continue
        agreed = len(new) == 1 and not lost and old not in found and (code.alone or len(code.sources) > 1) and not is_older(new[0], old)
        if agreed:
            place[key] = new[0]
            if "desde" in place:
                place["desde"] = today
            changed[field] = f"{field} {new[0]}" if len(new[0]) <= 20 else field
        else:
            unsure.add(field)
            said = "\n".join(f"- `{value}`, em {', '.join('https://github.com/' + p for p in found[value])}" for value in new)
            doubts.append(_doubt(name, field, " ".join(sorted(new)), f"A tabela diz `{old}`, e quem usa o mesmo código diz outro:\n\n{said}"))
    for pair in PAIRS:
        half = [field for field in pair if field in changed]
        if half and unsure & set(pair):
            parent = half[0].split(".")[0]
            data[parent] = copy.deepcopy(table["data"][parent])
            doubts += [_doubt(name, field, "pair", f"Só o `{field}` mudou nos projetos, e o par dele ({' e '.join(f'`{x}`' for x in pair)}) não ficou claro. Os dois continuam como estavam.") for field in half]
            changed = {field: said for field, said in changed.items() if field not in half}
    return ({**table, "updated": today, "data": data} if data != table["data"] else None), list(changed.values()), doubts, failed


def dump(table):
    return json.dumps(table, ensure_ascii=False, indent=1) + "\n"
