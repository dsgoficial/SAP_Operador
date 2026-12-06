import json

from qgis import core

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
