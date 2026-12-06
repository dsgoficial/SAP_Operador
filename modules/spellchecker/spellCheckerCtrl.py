import logging

from SAP_Operador.modules.spellchecker import contextFilter
from SAP_Operador.modules.spellchecker.factories.datasetFactory import DatasetFactory
from SAP_Operador.modules.spellchecker.suggester import suggest

logger = logging.getLogger('SAP_Operador.spellchecker')


class SpellCheckerCtrl:

    def __init__(self, dataset, datasetFactory=None):
        self.datasetFactory = DatasetFactory() if datasetFactory is None else datasetFactory
        self.dataset = self.datasetFactory.getDataset(dataset)
        # palavras ignoradas pelo operador (minúsculas); valem só nesta sessão do QGIS
        self.ignoredWords = set()
        self.options = contextFilter.ContextOptions()
        # nomes próprios recorrentes nas camadas (minúsculas); valem só se capitalizados
        self.properKnown = set()

    def addProperKnown(self, words):
        """Soma `words` (minúsculas) ao vocabulário aprendido das camadas."""
        self.properKnown.update(words)

    def ignoreWord(self, word):
        """Passa a aceitar `word` (sem diferenciar maiúsculas) até o QGIS ser fechado."""
        self.ignoredWords.add(word.lower())

    def isIgnored(self, word):
        return word.lower() in self.ignoredWords

    def hasWord(self, word):
        return self.dataset.hasWord(word)

    def isCorrect(self, word):
        """Palavra composta com hífen vale se inteira ou se todas as partes estiverem no dicionário."""
        word = word.lower()
        if word in self.ignoredWords or self.hasWord(word):
            return True
        if '-' in word:
            return all(self.hasWord(part) for part in word.split('-') if part)
        return False

    def findMisspellings(self, text):
        """Retorna [(início, fim, palavra)] das palavras de `text` a marcar como incorretas.

        Aplica o filtro de contexto (siglas, números, URLs, nomes próprios após
        genérico toponímico ou capitalizada e vocabulário aprendido da camada).
        """
        if not text:
            return []
        return contextFilter.findMisspelled(
            text, self.isCorrect, self.options,
            ignored=self.ignoredWords, properKnown=self.properKnown
        )

    def suggest(self, word, limit=8):
        """Sugestões para `word`, preservando a capitalização original (ex.: Avenda -> Avenida)."""
        try:
            suggestions = suggest(self.dataset.trie, word, limit=limit)
        except Exception:
            logger.exception('Falha ao gerar sugestões para "%s"', word)
            return []
        if word.isupper() and len(word) > 1:
            return [item.upper() for item in suggestions]
        if word[:1].isupper():
            return [item[:1].upper() + item[1:] for item in suggestions]
        return suggestions
