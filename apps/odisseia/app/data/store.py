"""Os dados da casa no banco: abrir, ler, salvar, as versões anteriores."""
import json
import os
import re
import shutil
import time
from datetime import datetime

from shared import banco
from services import regras as R
from data import progress
from integrations import sensors
import settings
from shared import arquivos

# ---------------------------------------------------------------- os dados

# Um banco só, o /data/odisseia.db (banco.py). As chaves, as contas das lojas e o que vem da internet e se refaz sozinho continuam em arquivos
DOCS = {
    "dados": {"arquivo": "odisseia.json", "listas": {"titulos": "titulos"}, "mapas": {"categorias": "categorias"}, "principal": True,
              "nova": lambda d: not d.get("titulos")},  # as categorias já vêm prontas
    "andamento": {"arquivo": "andamento.json", "mapas": {"dias": "andamento"}},
    "conversa": {"arquivo": "conversa.json", "listas": {"mensagens": "conversa"}},
    "biblioteca": {"arquivo": "biblioteca.json", "mapas": {"lojas": "lojas_de_jogos"}},
    "uso_ia": {"arquivo": "uso_ia.json", "listas": {"ultimas": "uso_ia_pedidos"}, "mapas": {"dias": "uso_ia_dias"}},
}
_CATEGORIA = ("(SELECT json_extract(c.value, '$.nome') FROM categorias k, json_each(k.dados) c "
              "WHERE json_extract(c.value, '$.id') = json_extract(titulos.dados, '$.categoria') LIMIT 1)")
VISOES = {
    "v_titulos": banco.colunas("titulos", [
        ("id", "id"), ("tipo", "$.tipo"), ("nome", "$.nome"), ("nome_original", "$.original"), ("ano", "$.ano"), ("situacao", "$.situacao"),
        ("concluido_em", "$.visto_em"), ("quem", "$.quem"), ("categoria", _CATEGORIA), ("plataforma", "$.plataforma"), ("generos", "$.generos"),
        ("idade", "$.idade"), ("temporada", "$.temp"), ("episodio", "$.ep"), ("pagina", "$.pagina"), ("paginas", "$.paginas"), ("autores", "$.autores"),
        ("editora", "$.editora"), ("isbn", "$.isbn"), ("duracao_min", "$.duracao"), ("lancamento", "$.data"), ("terminar_ate", "$.terminar"),
        ("notas", "$.notas"), ("sinopse", "$.sinopse"), ("criado_em", "$.criado"), ("mudado_em", "$.atualizado")]),
    "v_categorias": "SELECT json_extract(c.value, '$.id') AS id, k.id AS tipo, json_extract(c.value, '$.nome') AS nome, json_extract(c.value, '$.cor') AS cor "
                    "FROM categorias k, json_each(k.dados) c ORDER BY k.ordem, c.key",
    "v_andamento": "SELECT a.id AS dia, CASE g.key WHEN 'ep' THEN 'episodios' ELSE 'paginas' END AS o_que, x.key AS titulo_id, "
                   "(SELECT json_extract(t.dados, '$.nome') FROM titulos t WHERE t.id = x.key) AS titulo, x.value AS quantos "
                   "FROM andamento a, json_each(a.dados) g, json_each(g.value) x ORDER BY a.id",
    "v_biblioteca": "SELECT l.id AS loja, json_extract(j.value, '$.nome') AS nome, json_extract(j.value, '$.min') AS minutos_jogados, "
                    "json_extract(j.value, '$.ult') AS jogado_em FROM lojas_de_jogos l, json_each(l.dados, '$.jogos') j ORDER BY l.ordem, j.key",
    "v_uso_ia": banco.colunas("uso_ia_dias", [("dia", "id"), ("pedidos", "$.chamadas"), ("tokens", "$.tokens"), ("segundos", "$.segundos"),
                                              ("erros", "$.erros"), ("sem_limite", "$.cota"), ("custo_dolar", "$.custo_usd")]),
}


def _ficou_de_fora(texto):
    """O banco e um odisseia.json de uma versão antiga, os dois com dados: o que não vale mais vai para as Versões anteriores."""
    arquivos.gravar(os.path.join(settings.VERSOES, f"odisseia-{datetime.now().strftime('%Y%m%d-%H%M%S')}-ficou-de-fora.json"), texto, 0o600)


BANCO = banco.Banco(settings.DATA_DIR, "odisseia", DOCS, VISOES, settings.VERSAO, settings.log, _ficou_de_fora)


class ErroDados(ValueError):
    """O banco existe e não abriu: nada é gravado por cima dele."""


class _NaoAbriu(dict):
    """A revisão: o que o ler devolve quando o banco existe e não abre (um erro do cartão, o arquivo cortado): a casa vazia, que o salvar não grava
    por cima dele. Antes, a gravação seguinte punha a lista vazia no lugar de tudo. Os dados que vêm de outro lugar (o Importar, o Restaurar) e o
    Começar do zero gravam: a cópia do ruim ficou ao lado."""


NAO_ABRIU = "Não consegui abrir os dados guardados, e nada foi gravado. Restaure um backup em Mais › Configurações › Dados."
VOLTOU_ARQ = os.path.join(settings.DATA_DIR, "voltou.json")  # A versão a que o app voltou sozinho, até alguém tocar em Entendi
_COPIA_RUIM = {"de": None}  # o arquivo ruim que já tem a cópia ao lado: (mtime, tamanho)


def _guardar_ruim(e):
    """Uma cópia do odisseia.db que não abriu, ao lado (odisseia.db.ruim-<quando>), uma vez para cada arquivo ruim.
    Devolve se a cópia está lá."""
    try:
        arq = BANCO.caminho()
        st = os.stat(arq)
        if _COPIA_RUIM["de"] != (st.st_mtime, st.st_size):
            destino = f"{arq}.ruim-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
            shutil.copy2(arq, destino)
            _COPIA_RUIM["de"] = (st.st_mtime, st.st_size)
            settings.log("Erro lendo os dados:", e, "· a cópia ficou em", destino)
        return True
    except OSError as e2:
        settings.log("Erro lendo os dados:", e, "· sem a cópia:", e2)
        return False


def _abrir(arq):
    with open(arq, encoding="utf-8") as f:
        bruto = json.load(f)
    if not isinstance(bruto, dict):
        raise ValueError("o arquivo não tem os dados do OdisseIA")
    return R.limpar_dados(bruto)


def _abrir_dados():
    return R.limpar_dados(BANCO.ler("dados"))


def _voltar(e):
    """Os dados estragaram (o arquivo cortado, vazio, outra coisa). A cópia dele fica ao lado, o que
    há de mais novo que abre (uma versão anterior ou a cópia do dia do banco) vira os dados de agora, e a tela conta a que dia voltou. Sem
    nada disso (ou sem a cópia do ruim), a casa vazia que o salvar não grava por cima."""
    with settings.TRAVA:
        try:
            return _abrir_dados()  # outro pedido, ao mesmo tempo, já voltou
        except (OSError, ValueError):
            pass
        if not _guardar_ruim(e):
            return _NaoAbriu(R.limpar_dados({}))
        for em, nome in BANCO.ordem_da_volta([(v["em"], v["nome"], "-ficou-de-fora" in v["nome"]) for v in versoes()]):
            try:
                d = _abrir(os.path.join(settings.VERSOES, nome)) if nome else R.limpar_dados(BANCO.da_copia("dados"))
                BANCO.repor("dados", d)
                arquivos.gravar(VOLTOU_ARQ, json.dumps({"em": em}))
            except (OSError, ValueError):
                continue
            settings.log("Dados: de volta à", nome or "cópia do dia,", em)
            return d
    return _NaoAbriu(R.limpar_dados({}))


def abrir_banco():
    """Ao ligar: na primeira vez, os arquivos de antes passam para o banco. Depois, a conferência: com um pedaço estragado que ainda deixa
    ler a lista, o banco é refeito com ela."""
    with settings.TRAVA:
        d = ler()
        try:
            ruim = BANCO.conferir()
        except OSError as e:  # não deu para olhar agora
            return settings.log("Banco: sem a conferência:", e)
        if ruim and not isinstance(d, _NaoAbriu) and _guardar_ruim(ruim):
            BANCO.repor("dados", d)
            settings.log("Banco: refeito,", ruim)
    return None


def nao_abriram():
    """O arquivo existe e não abre, e nenhuma versão boa: quem pede os números recebe o porquê, e não uma casa vazia."""
    return isinstance(ler(), _NaoAbriu)


def voltou_a():
    """Quando era a versão a que o app voltou sozinho, para o aviso do Agora; vazio sem aviso."""
    try:
        with open(VOLTOU_ARQ, encoding="utf-8") as f:
            return str(json.load(f)["em"])
    except (OSError, ValueError, TypeError, KeyError):
        return ""


def esquecer_volta():
    """O Entendi do aviso, ou os dados trocados por outros (Importar, Restaurar, Começar do zero)."""
    try:
        os.remove(VOLTOU_ARQ)
    except OSError:
        pass


def ler():
    try:
        return _abrir_dados()
    except FileNotFoundError:
        # Numa casa nova, o Marcar quem vê começa desligado (como o De quem é do ResolvIA); uma casa que já usava, sem a chave gravada, fica como
        # estava (ligado)
        d = R.limpar_dados({})
        d["ajustes"]["quem"] = False
        return d
    except OSError as e:  # o cartão não leu desta vez: nada muda no arquivo
        _guardar_ruim(e)
        return _NaoAbriu(R.limpar_dados({}))
    except ValueError as e:
        return _voltar(e)


# Antes, uma por dia e as 5 últimas. As 3 automáticas e, à parte, as 3 de antes de uma mudança (uma automática nunca tira a de antes)
VERSAO_A_CADA = 600
MAX_VERSOES = 3
_versao_auto = {"em": 0.0}
MOTIVOS = {"automatica": "automática", "do dia": "automática", "antes de comecar do zero": "antes de começar do zero",
           "antes de apagar tudo": "antes de começar do zero", "antes de trazer o que ja vi": "antes de importar o que já vi",
           "antes de desfazer o que ja vi": "antes de desfazer a importação", "ficou de fora": "de quando o app estava numa versão antiga"}


def salvar(d, andou=True, por_cima=False):
    """Grava com a revisão nova. A cada 10 minutos de uso, a versão de antes vai para as Versões anteriores. andou=False: o que mudou não foi visto
    hoje (o Importar o que já vi põe cada episódio no dia dele). por_cima: o que havia não abriu, e a pessoa trouxe outro (Importar, Restaurar) ou
    começou do zero."""
    ha = BANCO.existe("dados")
    if isinstance(d, _NaoAbriu) and ha:
        raise ErroDados(NAO_ABRIU)
    d["rev"] = d.get("rev", 0) + 1
    if ha and time.time() - _versao_auto["em"] >= VERSAO_A_CADA:
        _versao_auto["em"] = time.time()
        guardar_versao("automatica")
    if andou:
        progress.prog_registrar(d)  # O que andou vai para o log do andamento (antes de gravar: a lista de antes ainda está no disco)
    if por_cima:
        BANCO.repor("dados", d)
    else:
        BANCO.gravar("dados", d)
    sensors.sensores_depois(d)
    return d


def versoes():
    """As versões anteriores: [{nome, em, tamanho, motivo}], a mais nova primeiro."""
    out = []
    try:
        nomes = os.listdir(settings.VERSOES)
    except OSError:
        return out
    for n in nomes:
        m = re.match(r"^odisseia-(\d{8})-(\d{6})-([a-z-]+)\.json$", n)
        if not m:
            continue
        em = f"{m.group(1)[:4]}-{m.group(1)[4:6]}-{m.group(1)[6:]}T{m.group(2)[:2]}:{m.group(2)[2:4]}:{m.group(2)[4:]}"
        motivo = m.group(3).replace("-", " ").strip()
        out.append({"nome": n, "em": em, "tamanho": os.path.getsize(os.path.join(settings.VERSOES, n)), "motivo": MOTIVOS.get(motivo, motivo)})
    return sorted(out, key=lambda v: v["nome"], reverse=True)


def guardar_versao(motivo):
    """Uma cópia dos dados de agora, em JSON (ficam as 3 últimas automáticas e as 3 últimas de antes de uma mudança)."""
    try:
        dado = BANCO.texto("dados")
    except (OSError, ValueError):
        return
    nome = f"odisseia-{datetime.now().strftime('%Y%m%d-%H%M%S')}-{re.sub(r'[^a-z]+', '-', motivo)}.json"
    arquivos.gravar(os.path.join(settings.VERSOES, nome), dado, 0o600)
    automatica = MOTIVOS.get(motivo) == "automática"
    for v in [v for v in versoes() if (v["motivo"] == "automática") == automatica][MAX_VERSOES:]:
        try:
            os.remove(os.path.join(settings.VERSOES, v["nome"]))
        except OSError:
            pass
