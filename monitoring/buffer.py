import json
import re

from qgis import core
from qgis.PyQt import QtCore

from SAP_Operador.modules.qgis.qgisApi import QgisApi

# Teto do buffer offline: numa queda longa de rede, descarta os mais antigos
# em vez de crescer o QSettings sem limite.
MAX_BUFFER = 1000
LOG_TAG = 'SAP Operador'
# Status do SAP que NÃO recusam o payload, e sim a sessão ou o momento: 401
# (token vencido, o próximo login resolve), 403 (falta o perfil de operador:
# recusaria todos, e descartar um a um apagaria a fila inteira), 408 e 429.
TRANSIENT_CLIENT_STATUS = (401, 403, 408, 429)


def isServerRefusal(error):
    """True quando o SAP recusou ESTE payload (4xx: corpo inválido, grande
    demais, atividade inexistente) e repeti-lo daria a mesma recusa; False para
    a falta de rede, o 5xx e o que não tem status (J14/D9, 4.5.0)."""
    status = getattr(error, 'status', 0)
    if not isinstance(status, int) or not 400 <= status < 500:
        return False
    return status not in TRANSIENT_CLIENT_STATUS


def logDiscard(payload, error):
    """Registra no log do QGIS o payload que o SAP recusou e que sai da fila."""
    try:
        summary = json.dumps(payload, ensure_ascii=False)
    except (TypeError, ValueError):
        summary = repr(payload)
    if len(summary) > 500:
        summary = summary[:500] + '...'
    core.QgsMessageLog.logMessage(
        'Microcontrole: o SAP recusou um envio ({0} {1}), que foi descartado da fila: {2}'.format(
            getattr(error, 'status', ''), error, summary
        ),
        LOG_TAG,
        core.Qgis.MessageLevel.Warning
    )


def bufferKey(base, user, activityId):
    """Chave da fila de UMA atividade de UM usuário (4.5.0): `<base>:<usuario>:<atividade>`.
    Antes a fila era uma só por máquina (`base`), e o envio guardado de um
    operador saía no login do seguinte, misturado com a atividade dele."""
    return '{0}{1}'.format(userPrefix(base, user), keyPart(activityId))


def keyPart(value):
    return re.sub(r'[^0-9A-Za-z_.-]', '_', str(value if value not in (None, '') else 'sem_usuario'))


def userPrefix(base, user):
    return '{0}:{1}:'.format(base, keyPart(user))


def userKeys(base, user):
    """As chaves de fila deste usuário, de qualquer atividade."""
    prefix = userPrefix(base, user)
    return [key for key in QtCore.QSettings().allKeys() if key.startswith(prefix)]


def logMessage(text, level=core.Qgis.MessageLevel.Info):
    core.QgsMessageLog.logMessage(text, LOG_TAG, level)


def flushUserBuffers(base, user, sender, qgis=None):
    """Reenvia as filas das atividades anteriores DESTE usuário (o envio da
    atividade que já terminou não fica preso na chave dela); a fila que esvazia
    sai do QSettings. Devolve o total de envios que continuam guardados."""
    left = 0
    for key in userKeys(base, user):
        buffer = MonitoringBuffer(key, qgis)
        if buffer.flush(sender):
            buffer.clear()
        else:
            left += len(buffer._load())
    return left


def migrateLegacyBuffer(base, sender, qgis=None):
    """A fila global de antes da 4.5.0 (`base`, sem usuário nem atividade na
    chave) sai uma vez, nunca em silêncio: cada envio vai ao SAP (os payloads
    trazem `atividade_id`), o que o SAP recusa é descartado com registro no log
    (como no flush), e a chave antiga é apagada quando esvazia. Sem rede, o que
    resta fica nela para o próximo início de microcontrole. A fila antiga
    ilegível é descartada com o conteúdo no log. Devolve (enviados ou
    descartados, restantes)."""
    buffer = MonitoringBuffer(base, qgis)
    raw = buffer.qgis.getSettingsVariable(base)
    if raw in (None, ''):
        return 0, 0
    payloads = buffer._load()
    if not payloads:
        if str(raw).strip() not in ('[]', ''):
            logMessage(
                'Microcontrole: a fila antiga ({0}) estava ilegível e foi descartada: {1}'.format(base, str(raw)[:500]),
                core.Qgis.MessageLevel.Warning
            )
        buffer.clear()
        return 0, 0
    emptied = buffer.flush(sender)
    left = 0 if emptied else len(buffer._load())
    logMessage(
        'Microcontrole: fila antiga ({0}, de antes da chave por usuário e atividade): {1} envio(s) '
        'enviado(s) ou descartado(s) com registro, {2} guardado(s) para a próxima tentativa.'.format(
            base, len(payloads) - left, left
        ),
        core.Qgis.MessageLevel.Info if emptied else core.Qgis.MessageLevel.Warning
    )
    if emptied:
        buffer.clear()
    return len(payloads) - left, left


class MonitoringBuffer:
    """Buffer offline para os payloads de microcontrole.

    Guarda em QSettings os payloads que falharam ao serem enviados (sem rede)
    e os reenvia no proximo flush bem sucedido. Mantem por endpoint, usando a
    chave informada na criacao.
    """

    def __init__(self, key, qgis=None):
        self.key = key
        self.qgis = QgisApi() if qgis is None else qgis

    def _load(self):
        dumpData = self.qgis.getSettingsVariable(self.key)
        if not dumpData:
            return []
        try:
            data = json.loads(dumpData)
        except (ValueError, TypeError):
            return []
        return data if isinstance(data, list) else []

    def _save(self, payloads):
        self.qgis.setSettingsVariable(self.key, json.dumps(payloads))

    def add(self, payload):
        payloads = self._load()
        payloads.append(payload)
        if len(payloads) > MAX_BUFFER:
            payloads = payloads[-MAX_BUFFER:]
        self._save(payloads)

    def isEmpty(self):
        return not self._load()

    def clear(self):
        QtCore.QSettings().remove(self.key)

    def flush(self, sender):
        """Tenta reenviar os payloads bufferizados.

        sender e uma funcao que recebe um payload e levanta excecao em caso de
        falha. Os payloads enviados com sucesso sao removidos do buffer. A
        recusa do SAP a um payload (isServerRefusal) descarta SO aquele, com
        registro no log, e o reenvio segue; a falta de rede (ou o 5xx) para o
        reenvio e os restantes ficam guardados para o proximo flush. Antes, o
        payload recusado ficava na frente da fila e travava os seguintes ate o
        corte de MAX_BUFFER (J14/D9).
        """
        payloads = self._load()
        if not payloads:
            return True
        remaining = list(payloads)
        for payload in payloads:
            try:
                sender(payload)
            except Exception as error:
                if not isServerRefusal(error):
                    break
                logDiscard(payload, error)
            remaining.pop(0)
        self._save(remaining)
        return not remaining
