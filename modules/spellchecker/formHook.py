import logging

from qgis import gui
from qgis.PyQt import QtCore, QtWidgets, sip

from SAP_Operador.modules.spellchecker import layerVocabulary, tableHook
from SAP_Operador.modules.spellchecker.factories.spellCheckerSingleton import SpellCheckerSingleton
from SAP_Operador.modules.spellchecker.widgets.spellCheckHelper import PROPERTY_NAME, SpellCheckHelper

logger = logging.getLogger('SAP_Operador.spellchecker')

FIELD_NAME = 'nome'
SCAN_INTERVAL_MS = 700
FORM_CLASS_NAME = 'QgsAttributeForm'


def findAttributeForm(widget):
    """Retorna o QgsAttributeForm que contém o widget, ou None.

    A comparação é pelo nome da classe Qt, pois nem toda versão do QGIS/PyQt
    resolve o tipo Python do formulário em findChildren/isinstance.
    """
    parent = widget.parentWidget()
    while parent is not None:
        if parent.metaObject().className() == FORM_CLASS_NAME:
            return parent
        parent = parent.parentWidget()
    return None


def isInsideAttributeForm(widget):
    return findAttributeForm(widget) is not None


def getFormLayer(widget):
    """Camada do formulário de atributos que contém o widget, ou None."""
    form = findAttributeForm(widget)
    if form is None:
        return None
    try:
        return sip.cast(form, gui.QgsAttributeForm).layer()
    except Exception:
        logger.exception('Falha ao obter a camada do formulário')
        return None


class FormWatcher(QtCore.QObject):
    """Ativa o corretor no campo `nome` de todo formulário de atributos aberto
    (janela de formulário, aba do formulário na tabela de atributos, resultado
    da ferramenta Identificar).

    O QGIS não avisa quando um formulário é criado e a função de inicialização
    da camada exigiria macros Python habilitadas no projeto, então o monitor
    procura, a cada SCAN_INTERVAL_MS, widgets com o nome do campo (o QGIS dá ao
    widget de edição o nome do atributo) dentro de formulários. A busca por nome
    é feita em C++ e custa poucos milissegundos. `SpellCheckHelper.attach` é
    idempotente.
    """

    def __init__(self, parent=None):
        super(FormWatcher, self).__init__(parent)
        self.timer = QtCore.QTimer(self)
        self.timer.setInterval(SCAN_INTERVAL_MS)
        self.timer.timeout.connect(self.scan)
        self.tableHook = tableHook.TableHook()

    def start(self):
        self.timer.start()

    def stop(self):
        self.timer.stop()

    def scan(self):
        try:
            for window in QtWidgets.QApplication.topLevelWidgets():
                try:
                    if not window.isVisible():
                        continue
                    for widget in window.findChildren(QtWidgets.QWidget, FIELD_NAME):
                        self.attachToWidget(widget)
                    for view in window.findChildren(QtWidgets.QTableView):
                        if tableHook.isAttributeTableView(view):
                            self.tableHook.attach(view)
                except RuntimeError:
                    # janela destruída pelo Qt entre a listagem e o acesso
                    logger.debug('Janela removida durante a varredura; ignorada')
        except Exception:
            logger.exception('Falha ao procurar formulários de atributos')

    def attachToWidget(self, widget):
        if not isinstance(widget, SpellCheckHelper.SUPPORTED):
            return
        if not isInsideAttributeForm(widget):
            return
        if not widget.property(PROPERTY_NAME):
            layerVocabulary.learnLayer(getFormLayer(widget), SpellCheckerSingleton.getInstance())
        SpellCheckHelper.attach(widget)
