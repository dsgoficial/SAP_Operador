import logging
import time

from qgis import core

from SAP_Operador.modules.spellchecker import contextFilter

logger = logging.getLogger('SAP_Operador.spellchecker')

FIELD_NAME = 'nome'

# camada -> (nº de feições, vocabulário já somado ao corretor); evita reler a camada
_learned = {}


def learnLayer(layer, checker):
    """Soma ao corretor as palavras capitalizadas recorrentes de `nome` da camada.

    Um nome desconhecido que se repete em N feições (padrão 10) deixa de ser
    marcado; erros isolados continuam aparecendo. Roda uma vez por camada e
    contagem de feições. Retorna a quantidade de palavras aprendidas agora.
    """
    if layer is None or checker is None or checker.options.vocabularyMinCount <= 0:
        return 0
    try:
        if layer.fields().lookupField(FIELD_NAME) < 0:
            return 0
        key = layer.id()
        count = layer.featureCount()
        if _learned.get(key) == count:
            return 0
        started = time.monotonic()
        request = core.QgsFeatureRequest()
        request.setFlags(core.QgsFeatureRequest.Flag.NoGeometry)
        request.setSubsetOfAttributes([FIELD_NAME], layer.fields())
        request.setLimit(checker.options.vocabularyMaxFeatures)
        texts = (
            feature[FIELD_NAME]
            for feature in layer.getFeatures(request)
            if isinstance(feature[FIELD_NAME], str)
        )
        vocabulary = contextFilter.buildVocabulary(texts, checker.isCorrect, checker.options)
        checker.addProperKnown(vocabulary)
        _learned[key] = count
        logger.debug(
            'Vocabulário da camada "%s": %d palavras em %.2fs',
            layer.name(), len(vocabulary), time.monotonic() - started
        )
        return len(vocabulary)
    except Exception:
        logger.exception('Falha ao montar o vocabulário da camada')
        return 0
