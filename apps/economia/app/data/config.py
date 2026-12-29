"""A configuração da casa: abrir, voltar de um arquivo que não abre e gravar com a revisão nova."""
import contextlib
import os
import time

from data import documents, files as data_files, versions
from helpers import dates
from integrations import correria_economia as correria, inventory, purchases
from services import price_history, restock
import settings
from shared import safe_files

# ---------- configuração com revisão ----------
def normalizar_listas_padrao(cfg):
    """Havendo listas prontas, exatamente uma fica marcada como padrão (nunca fica sem padrão)."""
    if not isinstance(cfg, dict):
        return
    listas = cfg.get("listas")
    if not isinstance(listas, list):
        return
    validas = [x for x in listas if isinstance(x, dict) and x.get("id") and x.get("nome")]
    if not validas:
        return
    escolhida = next((x for x in validas if x.get("padrao") is True), None) or validas[0]
    for x in validas:
        if x is escolhida:
            x["padrao"] = True
        else:
            x.pop("padrao", None)


def lista_padrao(cfg):
    """Devolve a lista pronta padrão (ou a primeira, para nunca ficar sem padrão)."""
    listas = [x for x in (cfg or {}).get("listas") or [] if isinstance(x, dict) and x.get("id") and x.get("nome")]
    if not listas:
        return None
    return next((x for x in listas if x.get("padrao") is True), None) or listas[0]


# Os dados que existem e não abrem (a luz que caiu, o cartão com defeito) não podem ser lidos como uma casa vazia: a gravação seguinte
# apagaria a lista, a Reposição, os cupons e o CEP. A cópia deles fica ao lado (.ruim-AAAAMMDD-HHMMSS, que nada apaga), a versão anterior
# mais nova que abre vira a de agora, e a tela conta (o voltou.json, até alguém tocar em Entendi). Sem nenhuma versão boa, NAO_ABRIU fica
# marcado: nada é gravado por cima até restaurar, importar ou começar do zero, e os outros apps recebem o erro, não uma lista vazia.
VOLTOU_ARQ = os.path.join(settings.DATA, "voltou.json")
NAO_ABRIU = {}  # {"visto": (data, tamanho)} do config.json que não abriu e já foi procurado nas versões
NAO_ABRIU_TXT = "Não consegui abrir os dados guardados, e nada foi gravado. Restaure um backup em Mais › Configurações › Dados."
# O mesmo com o banco (economia.db.ruim-…): o config volta ao mais novo entre as versões anteriores e a cópia do dia (economia-copia.db); os outros
# dados que não abrem, à cópia do dia ou, sem ela, recomeçam vazios


class DadosNaoAbriram(settings.ErroBusca):
    """Gravar por cima de um config.json que não abriu."""

    def __init__(self):
        super().__init__(NAO_ABRIU_TXT)


def _guardar_ruim(caminho, porque):
    return bool(safe_files.guardar_ruim(caminho, porque, settings.log))


def _abrir_config():
    """O config.json num dicionário; ValueError quando ele não é um objeto JSON inteiro (cortado, vazio, outra coisa)."""
    for k in range(5):
        try:
            return documents.BANCO.ler("config")
        except FileNotFoundError:
            raise
        except OSError:  # outro programa com o arquivo na mão (o antivírus do Windows): de novo, por um instante
            if k == 4:
                raise
            time.sleep(0.05)
    return None


def config_cru():
    """O config como está gravado; {} quando ele não existe. O que existe e não abre: o _voltar_versao."""
    try:
        v = _abrir_config()
    except FileNotFoundError:
        v = {}
    except (OSError, ValueError):
        return _voltar_versao()
    if NAO_ABRIU:
        NAO_ABRIU.clear()
    return v


def dados_nao_abriram():
    config_cru()
    return bool(NAO_ABRIU)


def _voltar_versao():
    """O config.json que existe e não abriu: a versão anterior mais nova que abre, já gravada no lugar dele, ou {} (e aí nada
    é gravado por cima)."""
    with safe_files.trava(settings.CONFIG):
        try:
            v = _abrir_config()  # outro pedido, ao mesmo tempo, já voltou
            NAO_ABRIU.clear()
            return v
        except FileNotFoundError:
            NAO_ABRIU.clear()
            return {}
        except OSError as e:  # o cartão não leu desta vez: não é um arquivo estragado
            if not NAO_ABRIU:
                settings.log(f"dados: não consegui ler o config.json ({e})")
            NAO_ABRIU.setdefault("visto", None)
            return {}
        except ValueError as e:
            erro = e
        if os.path.exists(documents.BANCO.arquivo):
            if NAO_ABRIU.get("visto") != "banco":  # uma procura só; os outros dados seguem gravando nele, e a data não diz se este mudou
                _refazer_banco(erro)
            try:
                v = _abrir_config()
            except (OSError, ValueError):
                return {}
            NAO_ABRIU.clear()
            return v
        st = os.stat(settings.CONFIG)
        visto = (st.st_mtime_ns, st.st_size)
        if NAO_ABRIU.get("visto") == visto:
            return {}  # já procurou
        NAO_ABRIU["visto"] = visto
        if not _guardar_ruim(settings.CONFIG, f"não abriu ({erro})"):
            return {}
        for x in versions.listar_versoes():
            try:
                d = data_files.ler_json(os.path.join(settings.VERSOES, x["nome"]))
                if not isinstance(d, dict):
                    continue
                d.pop("_dados", None)
                d["rev"] = _rev_nova()
                data_files.gravar_json(settings.CONFIG, d)
                data_files.gravar_json(VOLTOU_ARQ, {"em": x["quando"], "versao": x["nome"]})
            except OSError as e:
                settings.log(f"dados: não consegui voltar à versão {x['nome']} ({e})")
                continue
            NAO_ABRIU.clear()
            # com a lista do Home Assistant, como na primeira vez: o que está lá e a versão não tem volta para a lista, em vez de
            # sair de lá como se alguém tivesse tirado
            safe_files.apagar(settings.SYNC_FILE)
            settings.log(f"dados: o config.json voltou à versão {x['nome']}")
            return d
        settings.log("dados: nenhuma versão anterior do config.json abre; nada é gravado por cima até restaurar, importar ou começar do zero")
        return {}


def _refazer(docs):
    """Um banco novo no lugar do de agora, com estes documentos; {}: não havia, e a cópia do dia não o traz de volta."""
    documents.BANCO.refazer(docs)
    price_history._BAIXAS.update(m=None, de={})
    for n in [n for n, d in docs.items() if not d]:
        with contextlib.suppress(OSError, ValueError):
            documents.BANCO.apagar(n)


def _refazer_banco(erro):
    """O banco que não abre, ou um pedaço dele. O que ainda se lê continua. O config volta ao mais novo que há dele, numa versão
    anterior ou na cópia do dia; sem nenhum que abra, nada muda, e o NAO_ABRIU fica marcado. Os outros ficam como na cópia do dia."""
    with documents.BANCO.trava:
        bons, ruins, volta = {}, [], None
        for n in documents.DOCS:
            try:
                bons[n] = documents.BANCO.ler(n)
            except FileNotFoundError:
                bons[n] = {}
            except OSError as e:  # o cartão não leu desta vez
                settings.log(f"dados: não consegui ler o banco ({e})")
                return
            except ValueError:
                ruins.append(n)
        if "config" in ruins:
            NAO_ABRIU["visto"] = "banco"
        if not _guardar_ruim(documents.BANCO.arquivo, f"não abriu ({erro})"):
            return None
        if "config" in ruins:
            for em, v in documents.BANCO.ordem_da_volta([(x["quando"], x["nome"], x["motivo"] == versions.MOTIVOS_VERSAO["antiga"]) for x in versions.listar_versoes()]):
                try:
                    d = data_files.ler_json(os.path.join(settings.VERSOES, v)) if v else documents.BANCO.da_copia("config")
                except (OSError, ValueError) as e:
                    settings.log(f"dados: não consegui voltar à {v or 'cópia do dia'} ({e})")
                    continue
                if isinstance(d, dict):
                    d.pop("_dados", None)
                    d["rev"] = _rev_nova()
                    bons["config"], volta = d, {"em": em, "versao": v or "a cópia do dia"}
                    break
            if not volta:
                settings.log("dados: nenhuma versão anterior abre; nada é gravado por cima até restaurar, importar ou começar do zero")
                return
        try:
            if volta:
                data_files.gravar_json(VOLTOU_ARQ, volta)  # antes de refazer: desligar no meio não tira o aviso
            _refazer(bons)
        except (OSError, ValueError) as e:
            if volta:
                esquecer_volta()
            settings.log(f"dados: não consegui refazer o banco ({e})")
            return
        if volta:
            NAO_ABRIU.clear()
            safe_files.apagar(settings.SYNC_FILE)  # como no _voltar_versao
        settings.log(f"dados: o banco foi refeito ({erro})" + (f", de volta ao de {volta['em']}" if volta else ""))
    return None


def abrir_dados():
    """Ao ligar, os arquivos de antes passam para o banco (na primeira vez), e um banco com um defeito que ainda deixa ler é refeito."""
    if dados_nao_abriram():
        return None
    try:
        ruim = documents.BANCO.conferir()
    except OSError as e:  # não deu para olhar agora
        settings.log(f"Banco: sem a conferência ({e})")
        return
    if ruim:
        _refazer_banco(ruim)
    return None


def baixar_banco():
    """Dados › Exportar › Banco de dados (SQLite): uma cópia do economia.db, sem as chaves (que nunca ficam nele)."""
    if dados_nao_abriram():
        raise DadosNaoAbriram()
    return documents.BANCO.baixar()


def _rev_nova():
    """Uma revisão maior que a de qualquer página aberta (a do arquivo que não abriu não se sabe): os segundos de agora."""
    return int(time.time())


def _rev_atual():
    cfg = ler_config()
    return _rev_nova() if NAO_ABRIU else int(cfg.get("rev") or 0)


def dados_aviso():
    """O que a tela conta do arquivo dos dados que estragou: {nao_abriu}, {voltou: de quando é a versão} ou {}."""
    if dados_nao_abriram():
        return {"nao_abriu": True}
    v = data_files.ler_json(VOLTOU_ARQ)
    return {"voltou": str(v["em"])} if isinstance(v, dict) and v.get("em") else {}


def esquecer_volta():
    """O Entendi do aviso, ou os dados trocados por outros (Importar, Restaurar, Começar do zero)."""
    safe_files.apagar(VOLTOU_ARQ)


def ler_config():
    cfg = config_cru()
    normalizar_listas_padrao(cfg)
    return cfg


def _por_ou_tirar(doc, d):
    if d:
        documents.BANCO.gravar(doc, d)
    else:
        documents.BANCO.apagar(doc)


def _trocar_tudo(cfg, dados=None):
    """O config e, no restaurar e no começar do zero, os outros dados ({arquivo: o que entra, ou None: sai}), tudo ou nada: num banco
    novo, que só então toma o lugar do de agora. O que não vem em dados continua como está."""
    novos = {**{documents.DO_BANCO[a]: documents._limpo(d) if isinstance(d, dict) else {} for a, d in (dados or {}).items()}, "config": documents._limpo(cfg)}
    with documents.BANCO.trava:
        if os.path.exists(documents.BANCO.arquivo):
            for n in documents.DOCS:
                if n not in novos:
                    try:
                        novos[n] = documents.BANCO.ler(n)
                    except FileNotFoundError:
                        novos[n] = {}
                    except ValueError:  # fica como na cópia do dia
                        pass
            _refazer(novos)
        else:  # uma casa nova, ou os dados que não passaram para o banco: um por um
            antes = {}
            try:
                for n, d in novos.items():
                    if n != "config":  # por último: se ele não grava, os outros voltam
                        try:
                            antes[n] = documents.BANCO.ler(n)
                        except (FileNotFoundError, ValueError):
                            antes[n] = {}
                        _por_ou_tirar(n, d)
                documents.BANCO.gravar("config", novos["config"])
            except BaseException:
                for n, d in antes.items():
                    try:
                        _por_ou_tirar(n, d)
                    except (OSError, ValueError) as e:
                        settings.log(f"não deu para voltar o {documents.DOCS[n]['arquivo']}: {e}")
                raise
            price_history._BAIXAS.update(m=None, de={})


def gravar_config(cfg, por=None, troca=False, dados=None):
    """Grava com a revisão nova. por: quem mudou de fora da tela (o CorrerIA), para o aviso da página. troca: os dados inteiros
    vieram de outro lugar (restaurar, importar, começar do zero), o único jeito de gravar por cima de um que não abriu; dados: os
    outros que vão junto (o _trocar_tudo)."""
    if not troca and dados_nao_abriram():
        raise DadosNaoAbriram()
    normalizar_listas_padrao(cfg)
    if not restock.repor_ligado(cfg, "inventario"):
        inventory._inv_esquece()
    cfg["rev"] = int(cfg.get("rev") or 0) + 1
    cfg.pop("mudou_por", None)
    if por:
        cfg["mudou_por"] = por
    cfg["atualizado_em"] = dates.agora()
    if troca:
        _trocar_tudo(cfg, dados)
        esquecer_volta()
    else:
        data_files.gravar_json(settings.CONFIG, cfg)
    NAO_ABRIU.clear()
    correria.correria_conferir(cfg)
    purchases.integracao_conferir(cfg)
    return cfg


def nome_item(i):
    return str((i.get("produto") if isinstance(i, dict) else i) or "").strip()


def qtd_item(i):
    """Quantas unidades do item (Minha lista: o − e o + de cada item; 1 de começo, até 99)."""
    try:
        n = int(round(float(i.get("qtd")))) if isinstance(i, dict) and i.get("qtd") is not None else 1
    except (TypeError, ValueError):
        return 1
    return n if 1 <= n <= 99 else 1
