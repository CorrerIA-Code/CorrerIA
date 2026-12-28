"""A versão da casa tem uma falha grave que já
foi corrigida?

Uma vez por dia, o app lê as duas listas oficiais: a de alertas (alerts.home-assistant.io) e a de falhas corrigidas (os avisos de segurança do
home-assistant/core, no GitHub). O que sai daqui é só o pedido das duas páginas, sem nada da casa; a versão dela é comparada aqui. Sem internet, vale
o que já se sabia, e o app tenta de novo na hora seguinte.

Só conta o que a casa resolve atualizando o Home Assistant:
- da lista de alertas, os do próprio Home Assistant (os outros são de uma integração: um serviço que saiu do ar) com a versão
  que resolve;
- da lista de falhas, as graves e as críticas do Core (os celulares, o Supervisor e o sistema têm a versão deles), com a versão
  que corrige. As faixas são escritas à mão, cada uma de um jeito; a que não dá para entender fica de fora, sem alarme falso.

O arquivo, fora do backup, guarda o que veio e a versão já avisada: a mesma correção, nas duas listas, avisa uma vez só."""
import json
import re
import threading
import time
import urllib.request
from datetime import datetime

from ai import central as C

LISTAS = {"alertas": "https://alerts.home-assistant.io/alerts.json",
          "falhas": "https://api.github.com/repos/home-assistant/core/security-advisories?state=published&per_page=100"}
DIA_SEG = 24 * 3600
MAX_BYTES = 8_000_000
DE_DIA = range(8, 22)  # as horas em que o aviso sai: a correção é de hoje, e não das 3 da manhã
DO_CORE = {"home assistant core", "home assistant", "homeassistant", "home-assistant"}
VERSAO = r"(20\d\d)\.(\d{1,2})(?:\.(\d+))?((?:b|rc|\.?dev)\d*)?"
VERSAO_RE = re.compile(VERSAO)
SEGURANCA_RE = re.compile(r"secur|vulnerab|GHSA|CVE", re.I)


def versao(texto):
    """«2026.12.2» em (2026, 12, 2, 1), para comparar; a de teste (2026.12.2b1) vem antes da final. None no que não é uma versão."""
    m = VERSAO_RE.match(str(texto or "").strip())
    return (int(m[1]), int(m[2]), int(m[3] or 0), 0 if m[4] else 1) if m else None


def por_extenso(v):
    return f"{v[0]}.{v[1]}.{v[2]}"


def dos_alertas(lista):
    """[{de, corrigido, seguranca}] da lista de alertas."""
    out = []
    for a in lista if isinstance(lista, list) else []:
        ha = a.get("homeassistant") if isinstance(a, dict) else None
        do_ha = any(isinstance(i, dict) and i.get("package") == "homeassistant" for i in (a.get("integrations") or [] if isinstance(a, dict) else []))
        fim = versao(ha.get("resolved_in_version")) if isinstance(ha, dict) else None
        if do_ha and fim:
            de = versao(ha.get("affected_from_version") or ha.get("min"))
            out.append({"de": por_extenso(de) if de else "", "corrigido": por_extenso(fim), "seguranca": bool(SEGURANCA_RE.search(str(a.get("title") or "")))})
    return out


def faixa(vulneravel, corrigidas):
    """(desde qual versão, a que corrige), ou None sem entender. «< 2026.6.0» e «2026.6.0»; «2025.1.0 to 2025.10.1» e «2025.10.2
    and newer»; «2025.1.4<» e «>2026.06» (a seguinte a ela)."""
    fim, faixa_ = re.search(r"([>＞])?(=)?\s*" + VERSAO, str(corrigidas or "")), str(vulneravel or "")
    if not fim:
        return None
    v = versao(fim[0].lstrip(">＞= "))
    if fim[1] and not fim[2]:
        v = (v[0], v[1], v[2] + 1, 1)
    # o começo: a primeira de duas («X to Y», «>= X, < Y») ou a que vem com o sinal de maior; «< Y» não tem começo
    todas = [versao(m[0]) for m in VERSAO_RE.finditer(faixa_)]
    de = todas[0] if len(todas) > 1 or todas and not re.search(r"[<≤]=?\s*20\d\d", faixa_) else None
    return de, v


def das_falhas(lista):
    """[{de, corrigido, seguranca}] da lista de falhas corrigidas."""
    out = []
    for a in lista if isinstance(lista, list) else []:
        if not isinstance(a, dict) or a.get("severity") not in ("high", "critical") or a.get("withdrawn_at") or a.get("state") != "published":
            continue
        for x in a.get("vulnerabilities") or []:
            p = (x.get("package") if isinstance(x, dict) else None) or {}
            onde, nome = str(p.get("ecosystem") or "").lower(), str(p.get("name") or "").strip().lower()
            if not (onde in ("", "pip", "other") and nome in DO_CORE or not nome and onde in DO_CORE):
                continue
            f = faixa(x.get("vulnerable_version_range"), x.get("patched_versions"))
            if f:
                out.append({"de": por_extenso(f[0]) if f[0] else "", "corrigido": por_extenso(f[1]), "seguranca": True})
    return out


LER = {"alertas": dos_alertas, "falhas": das_falhas}


def atinge(da_casa, itens):
    """O que a casa tem de atualizar: {corrigido (a mais nova das que resolvem), seguranca}, ou None."""
    v = versao(da_casa)
    pega = [x for x in itens if v and (not x["de"] or v >= versao(x["de"])) and v < versao(x["corrigido"])]
    return {"corrigido": max((x["corrigido"] for x in pega), key=versao), "seguranca": any(x["seguranca"] for x in pega)} if pega else None


def frase(u):
    """O porquê, para o aviso no celular e para quem pergunta à IA."""
    return f"A {u['corrigido']} corrige {'uma falha de segurança' if u['seguranca'] else 'um problema'} grave da versão da casa."


def baixar(url):
    # nada da casa no pedido: nem a versão dela, nem o nome do app
    req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read(MAX_BYTES))


class Alertas:
    def __init__(self, arq, log=print, baixar=baixar, relogio=time.time, agora=datetime.now):
        self.arq, self.log, self.baixar, self.relogio, self.agora = arq, log, baixar, relogio, agora
        self.trava, self.calado = threading.Lock(), set()

    def _ler(self):
        """{alertas, falhas: [os itens], alertas_em, falhas_em, avisado}, só com o que vale (o arquivo pode ter estragado)."""
        d = C._ler_json(self.arq)
        serve = lambda x: isinstance(x, dict) and versao(x.get("corrigido")) and (not x.get("de") or versao(x["de"]))  # noqa: E731
        out = {"avisado": d["avisado"] if versao(d.get("avisado")) else ""}
        for k in LISTAS:
            em = d.get(f"{k}_em")
            out[k] = [{"de": str(x.get("de") or ""), "corrigido": str(x["corrigido"]), "seguranca": x.get("seguranca") is True} for x in d.get(k) or [] if serve(x)] if isinstance(d.get(k), list) else []
            out[f"{k}_em"] = em if isinstance(em, (int, float)) and not isinstance(em, bool) else 0
        return out

    def _gravar(self, d):
        try:
            C._gravar_json(self.arq, d)
        except OSError as e:
            self.log("Correção urgente do Home Assistant: não consegui guardar:", e)

    def conferir(self):
        """Lê de novo as listas com mais de um dia. O que falhou fica como estava, para a próxima hora."""
        with self.trava:
            d, mudou = self._ler(), False
            for k, url in LISTAS.items():
                if 0 <= self.relogio() - d[f"{k}_em"] < DIA_SEG:
                    continue
                try:
                    lista = self.baixar(url)
                    if not isinstance(lista, list):
                        raise ValueError("a lista mudou de formato")
                    d.update({k: LER[k](lista), f"{k}_em": self.relogio()})
                    mudou = True
                    self.calado.discard(k)
                except Exception as e:  # noqa: BLE001 (sem internet, o site fora do ar ou com outro formato)
                    if k not in self.calado:  # uma vez só, até voltar
                        self.log(f"Correção urgente do Home Assistant: não consegui ler a lista de {k}:", str(e) or type(e).__name__)
                    self.calado.add(k)
            if mudou:
                self._gravar(d)

    def para(self, da_casa):
        """{corrigido, seguranca} da correção que falta nesta versão, ou None."""
        d = self._ler()
        return atinge(da_casa, d["alertas"] + d["falhas"])

    def avisar(self, u, mandar):
        """Uma vez por correção: a mesma versão (ou uma mais velha) não avisa de novo. mandar diz se algum celular recebeu; se nenhum, fica para a
        próxima hora."""
        with self.trava:
            d = self._ler()
            if not u or self.agora().hour not in DE_DIA or d["avisado"] and versao(u["corrigido"]) <= versao(d["avisado"]) or not mandar():
                return False
            self._gravar({**d, "avisado": u["corrigido"]})
            return True
