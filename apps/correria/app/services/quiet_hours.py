"""O «Não avisar entre»: as horas em que a casa dorme, um campo só para o CorrerIA e o CronologIA (que o lê no share/correria/casa.json). O aviso que pode esperar
sai quando elas acabam; o urgente passa sempre."""
from datetime import timedelta

from integrations.house_speakers import in_silence

FROM, UNTIL = "22:00", "07:00"


def span():
    """(de, até); os dois vazios: avisa a qualquer hora."""
    from services import config  # aqui dentro: o config usa as horas de início daqui
    c = config.load_config()
    return c["quieto_de"], c["quieto_ate"]


def is_quiet(moment):
    return in_silence(moment, *span())


def awake_hours():
    """Quantas horas do dia não são de silêncio."""
    start, end = ((int(x[:2]) * 60 + int(x[3:])) if x else 0 for x in span())
    return 24 - ((end - start) % 1440) / 60


def next_awake(moment):
    """O fim do silêncio em que este momento está; fora dele, o próprio momento."""
    if not is_quiet(moment):
        return moment
    end = span()[1]
    wakes = moment.replace(hour=int(end[:2]), minute=int(end[3:]), second=0, microsecond=0)
    return wakes if wakes > moment else wakes + timedelta(days=1)
