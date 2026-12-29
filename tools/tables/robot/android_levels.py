"""O Android dos aplicativos do celular e do relógio: compara o targetSdk do repositório público com o Android mais novo e com o mínimo que o Google Play pede. Não é
tabela, porque o número é de cada versão do aplicativo: só lembra uma pessoa de conferir."""
import re

import fetch

APPS = {"phone": "celular", "watch": "relógio"}
BUILD = "https://raw.githubusercontent.com/CorrerIA-Code/CorrerIA/main/android/{}/build.gradle.kts"
VERSIONS = "https://developer.android.com/guide/topics/manifest/uses-sdk-element?hl=en"
REQUIRED = "https://developer.android.com/google/play/requirements/target-sdk?hl=en"
# o relógio tem a regra dele, na mesma frase
PLAY = {"phone": r"New apps and app updates must target Android \d{1,2} \(API level (\d{2,3})\)", "watch": r"except for Wear OS.{0,80}?which must target Android \d{1,2} \(API level (\d{2,3})\)"}


def read_targets(get):
    """{aplicativo: o targetSdk de hoje}."""
    targets = {}
    for app in APPS:
        m = re.search(r"\btargetSdk = (\d{2,3})\b", get(BUILD.format(app)))
        if not m:
            raise fetch.WrongPage(f"não achei o targetSdk do {APPS[app]}")
        targets[app] = int(m.group(1))
    return targets


def read_newest(get):
    """(a versão, o nível) do Android mais novo que já saiu: o que ainda está em teste não tem número na tabela."""
    rows = re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", get(VERSIONS))
    found = [(int(m.group(2)), m.group(1)) for row in rows if (m := re.match(r"Android (\d{1,2}(?:\.\d)?) (\d{2,3}) [A-Z]", fetch.plain(row)))]
    if len(found) < 5:
        raise fetch.WrongPage("não achei a tabela das versões do Android")
    level, version = max(found)
    return version, level


def read_required(get):
    """{aplicativo: o nível mínimo do Google Play}."""
    text, required = fetch.plain(get(REQUIRED)), {}
    for app, pattern in PLAY.items():
        m = re.search(pattern, text)
        if not m:
            raise fetch.WrongPage(f"não achei o mínimo do Google Play para o {APPS[app]}")
        required[app] = int(m.group(1))
    return required


def review(get=fetch.page):
    """(as issues, o resumo). Uma por Android novo e uma por mínimo novo: fechada, não volta."""
    targets, (version, newest), required = read_targets(get), read_newest(get), read_required(get)
    where = "**Onde:** o `targetSdk` e o `compileSdk` em " + " e ".join(f"`android/{app}/build.gradle.kts`" for app in APPS)
    issues = []
    behind = [app for app in APPS if targets[app] < newest]
    if behind:
        issues.append({"mark": f"android new {newest}", "title": f"Aplicativos: saiu o Android {version}",
                       "body": f"O Android {version} é o nível {newest}. " + " ".join(f"O aplicativo do {APPS[app]} mira o {targets[app]}." for app in behind) + f"\n\n{where}\n\n"
                               f"**O que fazer:** veja o que muda para quem mira o nível novo em https://developer.android.com/about/versions/{version}/behavior-changes-{version} e procure `targetSdk` nos comentários da "
                               "pasta `android/`: eles dizem o que o aplicativo precisa antes. Prove no Android novo e suba o número. Se for esperar, feche esta issue."})
    old = [app for app in APPS if targets[app] < required[app]]
    if old:
        issues.append({"mark": "android play " + " ".join(f"{app}-{required[app]}" for app in old), "title": "Aplicativos: o Android que miramos ficou velho para o Google",
                       "body": " ".join(f"O aplicativo do {APPS[app]} mira o nível {targets[app]}, e o Google Play pede o {required[app]}." for app in old) + f"\n\n{where}\n\n**A regra:** {REQUIRED}\n\n"
                               "**O que fazer:** suba o número e prove os aplicativos. Com um alvo velho, o Android novo avisa ou recusa a instalação."})
    return issues, f"o mais novo é o {newest}, o Google Play pede o {required['phone']}, e o celular mira o {targets['phone']}"
