import logging

from qgis import core

LOGGER_NAME = 'SAP_Operador.spellchecker'
LOG_TAG = 'SAP Operador'


class QgsMessageLogHandler(logging.Handler):
    """Encaminha o log do corretor ao painel de mensagens do QGIS (aba "SAP_Operador")."""

    LEVELS = {
        logging.DEBUG: core.Qgis.MessageLevel.Info,
        logging.INFO: core.Qgis.MessageLevel.Info,
        logging.WARNING: core.Qgis.MessageLevel.Warning,
        logging.ERROR: core.Qgis.MessageLevel.Critical,
        logging.CRITICAL: core.Qgis.MessageLevel.Critical,
    }

    def emit(self, record):
        try:
            core.QgsMessageLog.logMessage(
                'Corretor: {}'.format(self.format(record)),
                LOG_TAG,
                self.LEVELS.get(record.levelno, core.Qgis.MessageLevel.Info)
            )
        except Exception:
            self.handleError(record)


def install(level=logging.WARNING):
    logger = logging.getLogger(LOGGER_NAME)
    logger.setLevel(level)
    if not any(isinstance(h, QgsMessageLogHandler) for h in logger.handlers):
        handler = QgsMessageLogHandler()
        handler.setFormatter(logging.Formatter('%(message)s'))
        logger.addHandler(handler)
    return logger


def uninstall():
    logger = logging.getLogger(LOGGER_NAME)
    for handler in list(logger.handlers):
        if isinstance(handler, QgsMessageLogHandler):
            logger.removeHandler(handler)
