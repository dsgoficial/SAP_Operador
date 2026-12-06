import logging
import threading

from SAP_Operador.modules.spellchecker.spellCheckerCtrl import SpellCheckerCtrl

logger = logging.getLogger('SAP_Operador.spellchecker')


class SpellCheckerSingleton:
    """Carrega o dicionário pt-BR uma única vez (leva alguns segundos) e o reutiliza.

    `preload` inicia a carga em segundo plano; `getInstance` espera o fim da carga
    em andamento em vez de carregar de novo.
    """

    _instance = None
    _failed = False
    _lock = threading.Lock()

    @staticmethod
    def getInstance():
        """Retorna o corretor ou None se o dicionário não puder ser carregado."""
        with SpellCheckerSingleton._lock:
            if SpellCheckerSingleton._instance is None and not SpellCheckerSingleton._failed:
                try:
                    SpellCheckerSingleton._instance = SpellCheckerCtrl('pt-BR')
                except Exception:
                    SpellCheckerSingleton._failed = True
                    logger.exception('Falha ao carregar o dicionário pt-BR')
            return SpellCheckerSingleton._instance

    @staticmethod
    def preload():
        threading.Thread(
            target=SpellCheckerSingleton.getInstance,
            name='SAP_Operador-spellchecker-preload',
            daemon=True
        ).start()
