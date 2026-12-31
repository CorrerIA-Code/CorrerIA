"""O que o app guarda: os backups da pasta share e as Versões anteriores (quantas, de quanto em quanto tempo e quanto deixar livre no disco) e, por quantos
dias, o Uso da IA, os Apagados e o histórico dos gráficos. É o que cada casa escolhe em Configurações › Dados (o house_numbers.py diz como um número se guarda; 0 é o Sem limite)."""
import re
import shutil

from shared.house_numbers import Number, get

NUMBERS = {
    "backup_dias": Number(7, 1, 90, "De quantos em quantos dias criar o backup sozinho", ("dia", "dias")),
    "backup_guardar": Number(10, 1, 1000, "Quantos backups ficam na pasta share", ("backup", "backups"), "Todos"),
    "backup_livre": Number(2000, 500, 20_000, "Quanto espaço o backup sozinho deixa livre", ("MB", "MB")),
    "versoes_guardar": Number(3, 1, 1000, "Quantas Versões anteriores ficam, das automáticas e das de antes de uma mudança", ("versão", "versões"), "Todas"),
    "uso_ia_dias": Number(120, 30, 7300, "Por quantos dias o Uso da IA fica guardado", ("dia", "dias"), "Sempre"),
}
# Só dos módulos que têm os Apagados e o histórico dos gráficos
DELETED_NUMBERS = {"apagados_dias": Number(30, 7, 7300, "Por quantos dias os apagados ficam em Dados › Apagados", ("dia", "dias"), "Sempre")}
PHOTO_NUMBERS = {"foto_lado": Number(1600, 1200, 2400, "O lado maior das fotos novas", ("pixel", "pixels"))}
VOICE_NUMBERS = {"falar_minutos": Number(2, 1, 5, "Por quantos minutos o microfone ouve de uma vez", ("minuto", "minutos"))}
HISTORY_NUMBERS = {"historico_dias": Number(0, 400, 7300, "Por quantos dias fica o histórico dos gráficos", ("dia", "dias"), "Sempre")}
TIGHT = 1_000_000_000  # com menos que isto livre, o Todas não enche o disco: as versões mais velhas saem


def how_many(settings, key, folder):
    """Quantas cópias ficam em folder (0: todas). Com o Todas e o disco no fim, o número de início."""
    keep = get(NUMBERS, settings, key)
    return keep or (NUMBERS[key].start if is_low(folder, TIGHT) else 0)


def _second(name):
    """O dia e a hora no nome de uma cópia (AAAAMMDD-HHMMSS ou AAAA-MM-DD-HHMMSS), ou ""."""
    found = re.search(r"\d{4}-?\d{2}-?\d{2}-\d{6}", str(name))
    return found[0] if found else ""


def surplus(newest_first, keep, made=None):
    """As cópias que saem: as que passam de keep; com 0, nenhuma. made: a que acabou de ser feita, que nunca sai. As que têm a data depois dela são de quando o
    relógio estava adiantado, e são as primeiras a sair; as do mesmo segundo são de agora também."""
    if made in newest_first:
        i, now = newest_first.index(made), _second(made)
        same = [name for name in newest_first[:i] if now and _second(name) == now]
        newest_first = [made, *same, *newest_first[i + 1:], *(name for name in newest_first[:i] if name not in same)]
    return newest_first[keep:] if keep else []


def is_recent(at, now, seconds):
    """Foi há menos de tantos segundos? Uma data no futuro (o relógio estava adiantado e foi acertado) não segura a próxima cópia por meses."""
    return abs(now - at) < seconds


def usage_days(settings):
    """Por quantos dias o Uso da IA fica guardado (0: sempre)."""
    return get(NUMBERS, settings, "uso_ia_dias")


def days(settings):
    """De quantos em quantos dias o backup sozinho é criado."""
    return get(NUMBERS, settings, "backup_dias")


def is_low(folder, free):
    """Menos de free bytes livres. Sem a resposta do sistema, vale que há espaço."""
    try:
        return shutil.disk_usage(folder).free < free
    except OSError:
        return False


def spare(settings):
    """Os bytes que o backup sozinho deixa livres."""
    return get(NUMBERS, settings, "backup_livre") * 1_000_000
