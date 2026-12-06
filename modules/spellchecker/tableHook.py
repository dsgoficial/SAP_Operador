import logging

from qgis import core, gui
from qgis.PyQt import QtGui, QtWidgets, sip

from SAP_Operador.modules.spellchecker import layerEditor, layerVocabulary
from SAP_Operador.modules.spellchecker.factories.spellCheckerSingleton import SpellCheckerSingleton

logger = logging.getLogger('SAP_Operador.spellchecker')

FIELD_NAME = 'nome'
TABLE_CLASS_NAME = 'QgsAttributeTableView'
FUNCTION_NAME = 'sap_spell_error'
STYLE_NAME = 'SAP_Operador: ortografia'
STYLE_RULE = '{}("{}")'.format(FUNCTION_NAME, FIELD_NAME)
STYLE_BACKGROUND = '#f8d7da'
CONNECTED_PROPERTY = 'sapSpellCheckTable'


def sap_spell_error(value, feature, parent):
    """Função de expressão: True se o texto tem palavra fora do dicionário."""
    if not isinstance(value, str) or not value:
        return False
    checker = SpellCheckerSingleton.getInstance()
    if checker is None:
        return False
    return bool(checker.findMisspellings(value))


# referência mantida de propósito: se o objeto Python da função for coletado
# enquanto o QGIS ainda a usa, o QGIS falha (corrupção de memória)
_registeredFunction = None


def registerFunction():
    """Registra a função de expressão usada pelo estilo condicional da tabela."""
    global _registeredFunction
    unregisterFunction()
    _registeredFunction = core.qgsfunction(args='auto', group='SAP')(sap_spell_error)


def unregisterFunction():
    global _registeredFunction
    if core.QgsExpression.isFunctionName(FUNCTION_NAME):
        core.QgsExpression.unregisterFunction(FUNCTION_NAME)
    _registeredFunction = None


def applyConditionalStyle(layer):
    """Pinta de vermelho, na tabela de atributos, as células de `nome` com erro.

    Idempotente; retorna True se o estilo foi adicionado agora.
    """
    index = layer.fields().lookupField(FIELD_NAME)
    if index < 0:
        return False
    fieldName = layer.fields().field(index).name()
    conditional = layer.conditionalStyles()
    styles = conditional.fieldStyles(fieldName)
    if any(style.name() == STYLE_NAME for style in styles):
        return False
    style = core.QgsConditionalStyle(STYLE_RULE)
    style.setName(STYLE_NAME)
    style.setBackgroundColor(QtGui.QColor(STYLE_BACKGROUND))
    conditional.setFieldStyles(fieldName, styles + [style])
    return True


def isAttributeTableView(widget):
    return widget.metaObject().className() == TABLE_CLASS_NAME


class TableHook:
    """Integra o corretor à tabela de atributos: estilo condicional nas células
    de `nome` e sugestões no menu de contexto da célula."""

    def attach(self, view):
        """Liga o corretor à tabela (uma única vez por tabela)."""
        if view.property(CONNECTED_PROPERTY):
            return False
        table = sip.cast(view, gui.QgsAttributeTableView)
        table.willShowContextMenu.connect(
            lambda menu, index, v=table: self.handleContextMenu(v, menu, index)
        )
        view.setProperty(CONNECTED_PROPERTY, True)
        layer = self.getFilterModel(table).layer()
        layerVocabulary.learnLayer(layer, SpellCheckerSingleton.getInstance())
        if layer is not None and applyConditionalStyle(layer):
            view.viewport().update()
        return True

    def getFilterModel(self, table):
        # o PyQt devolve o tipo base (QSortFilterProxyModel); é preciso converter
        return sip.cast(table.model(), gui.QgsAttributeTableFilterModel)

    def getTarget(self, table, index):
        """Retorna (camada, id da feição) se a célula for do atributo `nome`."""
        model = self.getFilterModel(table)
        layer = model.layer()
        column = model.mapToSource(index).column()
        sourceModel = sip.cast(model.sourceModel(), gui.QgsAttributeTableModel)
        fieldIndex = sourceModel.fieldIdx(column)
        if layer is None or fieldIndex < 0 or layer.fields().field(fieldIndex).name().lower() != FIELD_NAME:
            return None
        return layer, model.rowToId(index)

    def resolveIndex(self, table, index):
        """Índice da célula sob o cursor, no modelo da própria tabela.

        O índice recebido do sinal do QGIS não coincide com o da tabela quando ela
        está ordenada ou filtrada (a linha chega no modelo de origem), então o
        índice é refeito pela posição do mouse, que ainda é a do clique direito.
        """
        position = table.viewport().mapFromGlobal(QtGui.QCursor.pos())
        under = table.indexAt(position)
        if under.isValid():
            return under
        return index

    def handleContextMenu(self, table, menu, index):
        try:
            index = self.resolveIndex(table, index)
            target = self.getTarget(table, index)
            checker = SpellCheckerSingleton.getInstance()
            if target is None or checker is None:
                return
            layer, featureId = target
            value = layer.getFeature(featureId)[FIELD_NAME]
            wrong = checker.findMisspellings(value) if isinstance(value, str) else []
            if not wrong:
                return
            first = menu.actions()[0] if menu.actions() else None
            for start, end, word in wrong:
                submenu = QtWidgets.QMenu('Sugestões para "{}"'.format(word), menu)
                suggestions = checker.suggest(word)
                if not suggestions:
                    submenu.addAction('(sem sugestões)').setEnabled(False)
                for suggestion in suggestions:
                    action = submenu.addAction(suggestion)
                    action.triggered.connect(
                        lambda checked=False, l=layer, f=featureId, s=start, e=end, t=suggestion, v=table:
                            self.applySuggestion(v, l, f, s, e, t)
                    )
                menu.insertMenu(first, submenu)
            menu.insertSeparator(first)
        except Exception:
            logger.exception('Falha ao montar o menu de sugestões da tabela')

    def applySuggestion(self, table, layer, featureId, start, end, suggestion):
        try:
            if layerEditor.replaceInFeature(layer, featureId, FIELD_NAME, start, end, suggestion, table) is not None:
                table.viewport().update()
        except Exception:
            logger.exception('Falha ao aplicar a sugestão na feição %s', featureId)
