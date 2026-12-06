import logging

from qgis.PyQt import QtWidgets

logger = logging.getLogger('SAP_Operador.spellchecker')


def ensureEditable(layer, parent=None):
    """Garante que a camada esteja em edição, perguntando antes de ativá-la."""
    if layer.isEditable():
        return True
    answer = QtWidgets.QMessageBox.question(
        parent,
        'Edição desativada',
        'A camada "{}" não está em edição. Ativar a edição para aplicar a correção?'.format(layer.name())
    )
    if answer != QtWidgets.QMessageBox.StandardButton.Yes:
        return False
    return layer.startEditing()


def replaceInFeature(layer, featureId, fieldName, start, end, text, parent=None):
    """Troca o trecho [start, end) do atributo da feição por `text`.

    Retorna o novo valor do atributo ou None se não foi possível alterar.
    O valor atual é lido da camada, então vale também para edições ainda não salvas.
    """
    if not ensureEditable(layer, parent):
        return None
    index = layer.fields().lookupField(fieldName)
    current = layer.getFeature(featureId)[fieldName]
    if index < 0 or not isinstance(current, str):
        return None
    newValue = current[:start] + text + current[end:]
    if not layer.changeAttributeValue(featureId, index, newValue):
        logger.warning('Não foi possível alterar a feição %s da camada %s.', featureId, layer.name())
        return None
    return newValue
