"""Os dados no banco: gravar, ler e o que fazer com o que não abre."""
from shared import database
import contextlib
import json
import os
import threading
from shared import usage_estimate

from services import data_panel as copias
from data import backup
import settings
from shared import safe_files


class _UsoNoBanco(usage_estimate.Uso):
    """O Uso da IA do usage_estimate.py, no banco."""

    def ler(self):
        return ler_json(self.arquivo)

    def _guardar(self, u):
        _guardar_conta(self.arquivo, u)


USO = _UsoNoBanco(os.path.join(settings.DATA_DIR, "uso_ia.json"))  # Uso da IA: as chamadas da IA do WhatsApp e da tela


def _dos_dados(caminho):
    """Um dos arquivos que vão no backup (copias.ARQUIVOS), na pasta dos dados."""
    return os.path.basename(caminho) in copias.ARQUIVOS and os.path.dirname(os.path.abspath(caminho)) == os.path.abspath(settings.DATA_DIR)


# As conversas, as rondas e o Uso da IA moram no banco SQLite (database.py). O resto do código continua pedindo pelo nome do arquivo: o
# ler_json e o gravar_arquivo mandam para o banco os que estão aqui. As configurações e as IAs conectadas, com as chaves, ficam em arquivos
DOCS = {
    "conversas": {"arquivo": "conversas.json", "mapas": {"tela": "conversas_da_tela", "conversas": "conversas_do_whatsapp", "telegram": "conversas_do_telegram"}, "listas": {"registro": "registro"}, "principal": True},
    "rondas": {"arquivo": "rondas.json", "listas": {"historico": "rondas_feitas"}},
    "rondas_minhas": {"arquivo": "rondas_minhas.json", "mapas": {"rondas": "rondas_minhas"}},
    "ronda_pulos": {"arquivo": "ronda_pulos.json"},
    "uso_ia": {"arquivo": "uso_ia.json", "mapas": {"dias": "uso_ia_dias"}, "listas": {"ultimas": "uso_ia_ultimas"}},
    "custo_ia": {"arquivo": "custo_ia.json", "mapas": {"dias": "custo_ia_dias"}},
    "radio": {"arquivo": "radio.json", "listas": {"favoritas": "radios_favoritas"}},
    "rastreio": {"arquivo": "rastreio.json", "listas": {"encomendas": "encomendas_pelo_codigo"}},
    "paginas": {"arquivo": "paginas.json", "listas": {"paginas": "paginas_vigiadas"}},
    "assuntos": {"arquivo": "assuntos.json", "listas": {"assuntos": "assuntos_acompanhados", "novidades": "assuntos_novidades"}},
}
DO_BANCO = {d["arquivo"]: n for n, d in DOCS.items()}
_DA_LISTA = "FROM conversas_da_tela t, json_each(t.dados, '$.lista') x"
VISOES = {
    "v_conversas": "SELECT t.id AS quem, json_extract(x.value, '$.id') AS conversa, json_extract(x.value, '$.titulo') AS titulo, json_extract(x.value, '$.criada') AS criada_em, "
                   f"json_extract(x.value, '$.atualizada') AS mudou_em, json_array_length(x.value, '$.mensagens') AS mensagens {_DA_LISTA} ORDER BY mudou_em DESC",
    "v_mensagens": "SELECT t.id AS quem, json_extract(x.value, '$.id') AS conversa, json_extract(x.value, '$.titulo') AS titulo, json_extract(m.value, '$.papel') AS papel, "
                   f"json_extract(m.value, '$.texto') AS texto, json_extract(m.value, '$.em') AS em {_DA_LISTA}, json_each(x.value, '$.mensagens') m ORDER BY em",
    "v_mensagens_do_whatsapp": "SELECT c.id AS numero, json_extract(m.value, '$.papel') AS papel, json_extract(m.value, '$.texto') AS texto, json_extract(m.value, '$.em') AS em "
                               "FROM conversas_do_whatsapp c, json_each(c.dados) m ORDER BY em",
    "v_mensagens_do_telegram": "SELECT c.id AS conta, json_extract(m.value, '$.papel') AS papel, json_extract(m.value, '$.texto') AS texto, json_extract(m.value, '$.em') AS em "
                               "FROM conversas_do_telegram c, json_each(c.dados) m ORDER BY em",
    "v_registro": database.colunas("registro", [("em", "$.em"), ("tipo", "$.tipo"), ("quem", "$.quem"), ("texto", "$.texto"), ("app", "$.app"), ("canal", "$.canal")]),
    "v_rondas": database.colunas("rondas_feitas", [("em", "$.em"), ("ronda", "$.ronda"), ("comodo", "$.onde"), ("pessoa", "$.pessoa"), ("perguntas", "$.perguntas")]),
    "v_uso_ia": database.colunas("uso_ia_dias", [("dia", "id"), ("pedidos", "$.chamadas"), ("tokens", "$.tokens"), ("segundos", "$.segundos"), ("erros", "$.erros"), ("sem_limite", "$.cota")]),
    "v_encomendas": database.colunas("encomendas_pelo_codigo", [("encomenda", "$.produto"), ("codigo", "$.codigo"), ("transportadora", "$.transportadora"), ("situacao", "$.situacao"),
                                                             ("desde", "$.desde"), ("prevista", "$.data"), ("chegou", "$.chegou")], "WHERE json_extract(dados, '$.tirada') IS NOT 1"),
    "v_paginas": database.colunas("paginas_vigiadas", [("pagina", "$.nome"), ("link", "$.link"), ("olha", "$.olhar"), ("desde", "$.desde"), ("mudou_em", "$.mudancas[#-1].em"),
                                                    ("mudanca", "$.mudancas[#-1].frase"), ("antes", "$.mudancas[#-1].antes"), ("agora", "$.mudancas[#-1].agora")],
                                  "WHERE json_extract(dados, '$.apagada') IS 0"),
    "v_assuntos": database.colunas("assuntos_acompanhados", [("assunto", "$.assunto"), ("interessa", "$.interessa"), ("a_cada_dias", "$.cada"), ("hora", "$.hora"), ("desde", "$.desde"),
                                                             ("pausado", "$.pausado")], "WHERE json_extract(dados, '$.apagada') IS 0"),
    "v_novidades": "SELECT a.assunto, json_extract(n.dados, '$.nome') AS novidade, json_extract(n.dados, '$.porque') AS porque, json_extract(n.dados, '$.link') AS link, "
                   "json_extract(n.dados, '$.em') AS contada_em, json_extract(n.dados, '$.gosto') AS gosto FROM assuntos_novidades n "
                   "JOIN (SELECT id, json_extract(dados, '$.assunto') AS assunto FROM assuntos_acompanhados) a ON a.id = json_extract(n.dados, '$.assunto') ORDER BY contada_em",
    "v_radios": database.colunas("radios_favoritas", [("radio", "$.name"), ("pais", "$.country"), ("lugar", "$.state"), ("endereco", "$.url")]),
    "v_custo_ia": "SELECT d.id AS dia, t.key AS tipo, json_extract(t.value, '$.ia') AS ia, json_extract(t.value, '$.chamadas') AS pedidos, json_extract(t.value, '$.entrada') AS tokens_de_ida, "
                  "json_extract(t.value, '$.saida') AS tokens_de_volta, json_extract(t.value, '$.usd') AS custo_dolar FROM custo_ia_dias d, json_each(d.dados) t ORDER BY dia, tipo",
}


def _ficou_de_fora(texto):
    """O banco e um conversas.json de uma versão antiga, os dois com dados: o que não vale mais vai para as Versões anteriores."""
    z = copias.montar_zip(settings.DATA_DIR, settings.VERSAO, settings.agora_iso(), ler=lambda c: texto if os.path.basename(c) == "conversas.json" else _texto_do_dado(c))
    copias.guardar(backup.VERSOES_DIR, z, copias.MAX_VERSOES, motivo="antiga")


BANCO = database.Banco(settings.DATA_DIR, "correria", DOCS, VISOES, settings.VERSAO, settings.log, _ficou_de_fora)


def _doc(caminho):
    """O documento do banco que era este arquivo, ou None."""
    return DO_BANCO.get(os.path.basename(caminho)) if _dos_dados(caminho) else None


def _onde(caminho):
    """O arquivo em que este dado está agora: o banco ou ele mesmo."""
    return BANCO.arquivo if _doc(caminho) and os.path.exists(BANCO.arquivo) else caminho


def _texto_do_dado(caminho):
    """Um dos dados, como o arquivo de antes, para o .zip. OSError: não há, ou não abre."""
    doc = _doc(caminho)
    if not doc:
        with open(caminho, encoding="utf-8") as f:
            return f.read()
    try:
        return BANCO.texto(doc)
    except ValueError as e:
        raise OSError(str(e)) from e


def _tirar_dado(caminho):
    doc = _doc(caminho)
    if doc:
        BANCO.apagar(doc)
    else:
        safe_files.apagar(caminho)


def _guardar_conta(caminho, d):
    """O Uso da IA e o custo, sem a versão automática de antes de cada mudança. OSError: não gravou, e quem chama segue com a resposta."""
    if nao_abriu(caminho):
        raise OSError(NAO_ABRIU_TXT)
    try:
        _gravar(caminho, d)
    except ValueError as e:
        raise OSError(str(e)) from e


def baixar_banco():
    """Dados › Exportar › Banco de dados (SQLite): uma cópia do correria.db. As chaves nunca ficam nele."""
    conferir_dados()
    if NAO_ABRIRAM:
        raise copias.ErroDados(NAO_ABRIU_TXT)
    return BANCO.baixar()


def gravar_arquivo(caminho, conteudo):
    """conteudo: o texto do arquivo; nos do banco, também o dicionário."""
    if _dos_dados(caminho):
        if nao_abriu(caminho):
            raise copias.ErroDados(NAO_ABRIU_TXT)  # Nunca por cima do que não abriu
        backup.versao_automatica()  # A cópia de antes desta mudança, de 10 em 10 minutos de uso
    _gravar(caminho, conteudo)


def _gravar(caminho, conteudo):
    doc = _doc(caminho)
    if doc:
        _gravar_no_banco(doc, caminho, json.loads(conteudo) if isinstance(conteudo, str) else conteudo)
    else:
        safe_files.gravar(caminho, conteudo, 0o600)


def _gravar_no_banco(doc, caminho, d):
    try:
        try:
            BANCO.gravar(doc, d)
        except database.Estragou as e:  # estragou desde a última leitura
            _refazer_banco(e)
            if nao_abriu(caminho):
                raise copias.ErroDados(NAO_ABRIU_TXT) from e
            BANCO.gravar(doc, d)
    except database.Estragou as e:  # para quem grava, é o disco com defeito
        raise OSError(str(e)) from e


def _abrir_json(caminho):
    """O que há no arquivo (ou no banco); ValueError quando não é um objeto JSON inteiro (cortado, vazio, outra coisa)."""
    if _doc(caminho):
        return BANCO.ler(_doc(caminho))
    with open(caminho, encoding="utf-8") as f:
        v = json.load(f)
    if not isinstance(v, dict):
        raise ValueError("não tem os dados do CorrerIA")
    return v


def ler_json(caminho):
    """O arquivo num dicionário; {} quando ele não existe. Um dos dados que existe e não abre: o _voltar_versao."""
    try:
        v = _abrir_json(caminho)
    except FileNotFoundError:
        v = {}
    except (OSError, ValueError):
        return _voltar_versao(caminho) if _dos_dados(caminho) else {}
    if NAO_ABRIRAM and _dos_dados(caminho):
        NAO_ABRIRAM.discard(os.path.basename(caminho))
    return v


# Um arquivo que existe e não abre (a luz que caiu no meio, o cartão com defeito) não pode ser lido como vazio: a gravação seguinte apagaria
# o WhatsApp, as chaves e as conversas. A cópia dele fica ao lado (<arquivo>.ruim-AAAAMMDD-HHMMSS, que nada apaga), o da versão anterior
# mais nova que abre vira o de agora, e a tela conta (voltou.json, até alguém tocar em Entendi). Sem nenhuma versão boa, o nome dele fica em
# NAO_ABRIRAM: nada é gravado por cima até importar, restaurar ou começar do zero.
VOLTOU_ARQ = os.path.join(settings.DATA_DIR, "voltou.json")
NAO_ABRIRAM = set()
NAO_ABRIU_TXT = "Não consegui abrir os dados guardados, e nada foi gravado. Restaure um backup em Mais › Configurações › Dados."
_RUINS = {}  # o arquivo ruim que já foi copiado e procurado nas versões: {nome: (data, tamanho)}
SO_CONTAS = ("uso_ia.json", "custo_ia.json", "youtube.json", "ronda_pulos.json", "planilhas.json", "emails_gov.json", "agendas.json", "rastreio.json", "paginas.json", "assuntos.json")  # sem versão boa, recomeçam (a cópia fica ao lado)
DE_QUE = {"config.json": "das configurações", "conversas.json": "das conversas", "rondas.json": "das rondas", "rondas_minhas.json": "das rondas", "ronda_pulos.json": "das rondas",
          "mcp.json": "das IAs conectadas", "uso_ia.json": "do Uso da IA", "custo_ia.json": "do Uso da IA",
          "planilhas.json": "das planilhas do Google", "emails_gov.json": "dos e-mails do governo", "agendas.json": "das agendas do Google e do Outlook",
          "rastreio.json": "das encomendas acompanhadas pelo código", "paginas.json": "das páginas vigiadas", "assuntos.json": "dos assuntos acompanhados"}


def nao_abriu(caminho):
    return os.path.basename(caminho) in NAO_ABRIRAM


def _guardar_ruim(caminho, erro):
    return bool(safe_files.guardar_ruim(_onde(caminho), f"não abriu ({erro})", settings.log))


def _voltar_versao(caminho):
    """O arquivo dos dados que existe e não abriu: o da última versão boa, já gravado, ou {} (e aí nada é gravado por cima)."""
    nome = os.path.basename(caminho)
    with safe_files.trava(caminho):
        try:
            v = _abrir_json(caminho)  # outro pedido, ao mesmo tempo, já voltou
            NAO_ABRIRAM.discard(nome)
            return v
        except FileNotFoundError:
            NAO_ABRIRAM.discard(nome)
            return {}
        except OSError as e:  # o cartão não leu desta vez: não é um arquivo estragado
            if nome not in NAO_ABRIRAM:
                settings.log(f"Dados: não consegui ler o {nome} ({e}).")
            NAO_ABRIRAM.add(nome)
            return {}
        except ValueError as e:
            erro = e
        st = os.stat(_onde(caminho))
        if nome in NAO_ABRIRAM and _RUINS.get(nome) in ("banco", (st.st_mtime_ns, st.st_size)):
            return {}  # já procurou
        if _onde(caminho) != caminho:
            _refazer_banco(erro)
            _RUINS[nome] = "banco"  # os outros documentos seguem gravando nele: a data não diz se este mudou
            try:
                return _abrir_json(caminho)
            except (OSError, ValueError):
                return {}
        NAO_ABRIRAM.add(nome)
        if not _guardar_ruim(caminho, erro):
            return {}
        _RUINS[nome] = (st.st_mtime_ns, st.st_size)
        for x in copias.listar(backup.VERSOES_DIR):
            try:
                texto = copias.um_arquivo(copias.abrir(backup.VERSOES_DIR, x["nome"]), nome)
                if texto is None:
                    continue
                _gravar(caminho, texto)
                antes = ler_json(VOLTOU_ARQ)
                _gravar(VOLTOU_ARQ, json.dumps({"em": x["em"], "arquivos": sorted({nome, *(antes.get("arquivos") or [] if antes.get("em") == x["em"] else [])})}))
            except (OSError, copias.ErroDados) as e:
                settings.log(f"Dados: não consegui voltar o {nome} à versão {x['nome']} ({e}).")
                continue
            NAO_ABRIRAM.discard(nome)
            settings.log(f"Dados: o {nome} voltou à versão {x['nome']}.")
            return json.loads(texto)
        if nome in SO_CONTAS:
            NAO_ABRIRAM.discard(nome)
            safe_files.apagar(caminho)
        else:
            settings.log(f"Dados: nenhuma versão anterior do {nome} abre. Nada é gravado por cima até restaurar, importar ou começar do zero.")
        return {}


def _refazer_banco(erro):
    """O banco que não abre, ou um pedaço dele. Cada documento ruim volta ao mais novo que há dele, numa versão anterior ou na cópia
    do dia, e os bons continuam; o que nenhuma delas tem não existia. Sem versão nem cópia que abra, nada muda, e os ruins ficam em
    NAO_ABRIRAM; só as contas (SO_CONTAS) recomeçam."""
    with BANCO.trava:
        bons, ruins = {}, []
        for n in DOCS:
            try:
                bons[n] = BANCO.ler(n)
            except FileNotFoundError:
                pass  # este nunca foi gravado
            except OSError as e:  # o cartão não leu desta vez
                settings.log(f"Dados: não consegui ler o banco ({e}).")
                return
            except ValueError:
                ruins.append(n)
        nomes = {n: DOCS[n]["arquivo"] for n in ruins}
        NAO_ABRIRAM.update(nomes.values())
        if not _guardar_ruim(BANCO.arquivo, erro):
            return
        voltam, de, abriu = {}, {}, ""
        versoes = [(x["em"], x["nome"], x["motivo"] == copias.MOTIVOS["antiga"]) for x in copias.listar(backup.VERSOES_DIR)] if ruins else []
        for em, v in BANCO.ordem_da_volta(versoes) if ruins else ():
            try:
                z = copias.abrir(backup.VERSOES_DIR, v) if v else b""
                for n in [n for n in ruins if n not in voltam]:
                    with contextlib.suppress(FileNotFoundError):
                        texto = copias.um_arquivo(z, nomes[n]) if v else json.dumps(BANCO.da_copia(n))
                        if texto is not None:
                            voltam[n], de[n], abriu = json.loads(texto), em, abriu or em
            except (OSError, ValueError) as e:
                settings.log(f"Dados: não consegui voltar à {v or 'cópia do dia'} ({e}).")
        for n in [n for n in ruins if n not in voltam]:
            if nomes[n] not in SO_CONTAS:
                if not abriu:
                    settings.log("Dados: nenhuma versão anterior abre. Nada é gravado por cima até restaurar, importar ou começar do zero.")
                    return
                de[n] = abriu
            voltam[n] = {}
        em = min(de.values()) if de else ""
        try:
            if em:  # antes de refazer: desligar no meio não tira o aviso
                antes = ler_json(VOLTOU_ARQ)
                outros = antes.get("arquivos") or [] if antes.get("em") == em else []
                _gravar(VOLTOU_ARQ, json.dumps({"em": em, "arquivos": sorted({*outros, *(nomes[n] for n in de)})}))
            BANCO.refazer({**bons, **voltam})
        except (OSError, ValueError) as e:
            settings.log(f"Dados: não consegui refazer o banco ({e}).")
            esquecer_volta()
            return
        NAO_ABRIRAM.difference_update(nomes.values())
        settings.log(f"Dados: o banco foi refeito ({erro})" + (f", de volta ao de {em}." if em else "."))


def _banco_inteiro():
    """Antes de trocar ou apagar os dados: um banco que não abre dá lugar a um novo, com o que ainda se lê (a cópia dele fica ao lado)."""
    with BANCO.trava:
        bons, ruim = {}, BANCO.conferir()
        for n in DOCS if os.path.exists(BANCO.arquivo) else ():
            try:
                bons[n] = BANCO.ler(n)
            except FileNotFoundError:
                pass  # este nunca foi gravado
            except ValueError as e:
                ruim = ruim or str(e) or "não abre"
        if ruim and _guardar_ruim(BANCO.arquivo, ruim):
            BANCO.refazer(bons)


def abrir_dados():
    """Ao ligar: os arquivos de antes passam para o banco (na primeira vez), e um banco com um defeito que ainda deixa ler é refeito."""
    conferir_dados()
    try:
        ruim = BANCO.conferir()
    except OSError as e:  # não deu para olhar agora
        settings.log(f"Banco: sem a conferência ({e}).")
        return
    if ruim and not NAO_ABRIRAM:
        _refazer_banco(ruim)
    return None


def conferir_dados():
    """Abre todos os arquivos dos dados: no começo, antes de qualquer gravação (os que outros módulos leem também), e antes de
    cada cópia, que assim só leva o que abre."""
    for nome in copias.ARQUIVOS:
        ler_json(os.path.join(settings.DATA_DIR, nome))


def dados_aviso():
    """O que a tela conta de um arquivo dos dados que estragou: {nao_abriu}, {voltou: de quando é a versão, de: qual arquivo} ou {}."""
    if NAO_ABRIRAM:
        return {"nao_abriu": True}
    v = ler_json(VOLTOU_ARQ)
    de = {DE_QUE.get(n, "dos dados") for n in v.get("arquivos") or []}
    return {"voltou": str(v["em"]), "de": de.pop() if len(de) == 1 else "dos dados"} if v.get("em") else {}


def esquecer_volta():
    """O Entendi do aviso, ou os dados trocados por outros (Importar, Restaurar, Começar do zero)."""
    safe_files.apagar(VOLTOU_ARQ)


TRAVA_BACKUP = threading.RLock()  # Um backup de cada vez
