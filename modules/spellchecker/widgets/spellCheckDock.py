import logging

from qgis import core
from qgis.PyQt import QtCore, QtGui, QtWidgets
from qgis.utils import iface

from SAP_Operador.modules.spellchecker import layerEditor, layerVocabulary
from SAP_Operador.modules.spellchecker.factories.spellCheckerSingleton import SpellCheckerSingleton
from SAP_Operador.modules.spellchecker.formHook import FIELD_NAME

logger = logging.getLogger('SAP_Operador.spellchecker')

PROCESS_EVENTS_EVERY = 200
FID_ROLE = QtCore.Qt.ItemDataRole.UserRole


class SpellCheckDock(QtWidgets.QDockWidget):
    """Revisão ortográfica em lote do atributo `nome` de uma camada.

    Lista as feições com palavras fora do dicionário; seleção da linha seleciona
    e centraliza a feição, e o botão direito oferece sugestões de correção.
    """

    def __init__(self, parent=None):
        super(SpellCheckDock, self).__init__('Verificador de nomes', parent)
        self.setObjectName('SAPSpellCheckDock')
        self.cancelRequested = False
        self.running = False
        self.layer = None
        self.buildUi()

    def buildUi(self):
        content = QtWidgets.QWidget(self)
        layout = QtWidgets.QVBoxLayout(content)

        layerRow = QtWidgets.QHBoxLayout()
        self.layerCmb = QtWidgets.QComboBox(content)
        self.layerCmb.setToolTip('Camadas vetoriais com o atributo "{}".'.format(FIELD_NAME))
        self.refreshBtn = QtWidgets.QToolButton(content)
        self.refreshBtn.setText('↻')
        self.refreshBtn.setToolTip('Atualizar a lista de camadas')
        self.refreshBtn.clicked.connect(self.refreshLayers)
        layerRow.addWidget(self.layerCmb, 1)
        layerRow.addWidget(self.refreshBtn)
        layout.addLayout(layerRow)

        self.selectedOnlyCkb = QtWidgets.QCheckBox('Apenas feições selecionadas', content)
        layout.addWidget(self.selectedOnlyCkb)

        buttonRow = QtWidgets.QHBoxLayout()
        self.runBtn = QtWidgets.QPushButton('Verificar', content)
        self.runBtn.clicked.connect(self.run)
        self.cancelBtn = QtWidgets.QPushButton('Cancelar', content)
        self.cancelBtn.setEnabled(False)
        self.cancelBtn.clicked.connect(self.cancel)
        buttonRow.addWidget(self.runBtn)
        buttonRow.addWidget(self.cancelBtn)
        layout.addLayout(buttonRow)

        self.progress = QtWidgets.QProgressBar(content)
        self.progress.setVisible(False)
        layout.addWidget(self.progress)

        self.table = QtWidgets.QTableWidget(0, 3, content)
        self.table.setHorizontalHeaderLabels(['ID', 'Nome', 'Palavras incorretas'])
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QtWidgets.QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setContextMenuPolicy(QtCore.Qt.ContextMenuPolicy.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self.showContextMenu)
        self.table.itemSelectionChanged.connect(self.handleSelectionChanged)
        self.table.itemDoubleClicked.connect(self.openForm)
        layout.addWidget(self.table, 1)

        self.statusLbl = QtWidgets.QLabel('', content)
        self.statusLbl.setWordWrap(True)
        layout.addWidget(self.statusLbl)
        self.setWidget(content)

    def showEvent(self, event):
        super(SpellCheckDock, self).showEvent(event)
        self.refreshLayers()

    def refreshLayers(self):
        previousId = self.layerCmb.currentData()
        self.layerCmb.clear()
        for layer in core.QgsProject.instance().mapLayers().values():
            if not isinstance(layer, core.QgsVectorLayer) or not layer.isValid():
                continue
            if layer.fields().lookupField(FIELD_NAME) < 0:
                continue
            self.layerCmb.addItem(layer.name(), layer.id())
        index = self.layerCmb.findData(previousId)
        if index >= 0:
            self.layerCmb.setCurrentIndex(index)
        self.runBtn.setEnabled(self.layerCmb.count() > 0)
        if self.layerCmb.count() == 0:
            self.setStatus('Nenhuma camada carregada possui o atributo "{}".'.format(FIELD_NAME))

    def setStatus(self, message):
        self.statusLbl.setText(message)

    def getLayer(self):
        return core.QgsProject.instance().mapLayer(self.layerCmb.currentData())

    def cancel(self):
        self.cancelRequested = True

    def setRunning(self, running):
        self.running = running
        self.runBtn.setEnabled(not running)
        self.cancelBtn.setEnabled(running)
        self.layerCmb.setEnabled(not running)
        self.progress.setVisible(running)

    def run(self):
        if self.running:
            return
        layer = self.getLayer()
        if layer is None:
            self.setStatus('Selecione uma camada.')
            return
        self.setStatus('Carregando o dicionário...')
        QtWidgets.QApplication.processEvents()
        checker = SpellCheckerSingleton.getInstance()
        if checker is None:
            self.setStatus('Não foi possível carregar o dicionário pt-BR. Veja o painel de mensagens do QGIS.')
            return
        self.layer = layer
        self.cancelRequested = False
        self.table.setRowCount(0)
        self.setRunning(True)
        try:
            total, errors = self.scan(layer, checker)
        except Exception:
            logger.exception('Falha ao verificar a camada %s', layer.name())
            self.setStatus('Falha ao verificar a camada; veja o painel de mensagens do QGIS.')
            return
        finally:
            self.setRunning(False)
        sufix = ' (cancelado)' if self.cancelRequested else ''
        self.setStatus('{} feição(ões) verificada(s), {} com palavras incorretas{}.'.format(total, errors, sufix))

    def scan(self, layer, checker):
        layerVocabulary.learnLayer(layer, checker)
        request = core.QgsFeatureRequest()
        request.setFlags(core.QgsFeatureRequest.Flag.NoGeometry)
        request.setSubsetOfAttributes([FIELD_NAME], layer.fields())
        count = layer.featureCount()
        if self.selectedOnlyCkb.isChecked():
            request.setFilterFids(layer.selectedFeatureIds())
            count = layer.selectedFeatureCount()
        self.progress.setRange(0, max(count, 1))
        self.progress.setValue(0)
        total = 0
        errors = 0
        self.table.setUpdatesEnabled(False)
        try:
            for feature in layer.getFeatures(request):
                if self.cancelRequested:
                    break
                total += 1
                value = feature[FIELD_NAME]
                if isinstance(value, str) and value:
                    wrong = checker.findMisspellings(value)
                    if wrong:
                        errors += 1
                        self.addRow(feature.id(), value, wrong)
                if total % PROCESS_EVENTS_EVERY == 0:
                    self.progress.setValue(total)
                    QtWidgets.QApplication.processEvents()
        finally:
            self.table.setUpdatesEnabled(True)
            self.progress.setValue(total)
        return total, errors

    def addRow(self, featureId, value, wrong):
        row = self.table.rowCount()
        self.table.insertRow(row)
        idItem = QtWidgets.QTableWidgetItem(str(featureId))
        idItem.setData(FID_ROLE, featureId)
        self.table.setItem(row, 0, idItem)
        self.table.setItem(row, 1, QtWidgets.QTableWidgetItem(value))
        self.table.setItem(row, 2, QtWidgets.QTableWidgetItem('; '.join(word for _, _, word in wrong)))

    def getRowFeatureId(self, row):
        item = self.table.item(row, 0)
        return None if item is None else item.data(FID_ROLE)

    def handleSelectionChanged(self):
        row = self.table.currentRow()
        featureId = self.getRowFeatureId(row) if row >= 0 else None
        if featureId is None or self.layer is None:
            return
        try:
            self.layer.selectByIds([featureId])
            iface.mapCanvas().zoomToSelected(self.layer)
        except Exception:
            logger.exception('Falha ao centralizar a feição %s', featureId)

    def openForm(self, item):
        featureId = self.getRowFeatureId(item.row())
        if featureId is None or self.layer is None:
            return
        feature = self.layer.getFeature(featureId)
        if feature.isValid():
            iface.openFeatureForm(self.layer, feature)

    def showContextMenu(self, point):
        row = self.table.rowAt(point.y())
        if row < 0 or self.layer is None:
            return
        featureId = self.getRowFeatureId(row)
        checker = SpellCheckerSingleton.getInstance()
        if featureId is None or checker is None:
            return
        value = self.layer.getFeature(featureId)[FIELD_NAME]
        wrong = checker.findMisspellings(value) if isinstance(value, str) else []
        menu = QtWidgets.QMenu(self.table)
        if not wrong:
            menu.addAction('Nenhuma palavra incorreta nesta feição').setEnabled(False)
        for start, end, word in wrong:
            submenu = menu.addMenu('"{}"'.format(word))
            suggestions = checker.suggest(word)
            if not suggestions:
                submenu.addAction('(sem sugestões)').setEnabled(False)
            for suggestion in suggestions:
                action = submenu.addAction(suggestion)
                action.triggered.connect(
                    lambda checked=False, f=featureId, s=start, e=end, t=suggestion, r=row:
                        self.applySuggestion(f, s, e, t, r)
                )
            submenu.addSeparator()
            ignore = submenu.addAction('Ignorar "{}" (até fechar o QGIS)'.format(word))
            ignore.triggered.connect(lambda checked=False, w=word: self.ignoreWord(w))
        menu.exec(self.table.viewport().mapToGlobal(point))
        menu.deleteLater()

    def ignoreWord(self, word):
        """Ignora a palavra em toda a sessão e tira da lista as feições que ficam sem erro."""
        checker = SpellCheckerSingleton.getInstance()
        if checker is None:
            return
        checker.ignoreWord(word)
        released = 0
        for row in range(self.table.rowCount() - 1, -1, -1):
            if not checker.findMisspellings(self.table.item(row, 1).text()):
                self.table.removeRow(row)
                released += 1
                continue
            wrong = checker.findMisspellings(self.table.item(row, 1).text())
            self.table.item(row, 2).setText('; '.join(item for _, _, item in wrong))
        self.setStatus(
            '"{}" ignorada até fechar o QGIS; {} feição(ões) saíram da lista.'.format(word, released)
        )

    def applySuggestion(self, featureId, start, end, suggestion, row):
        try:
            newValue = layerEditor.replaceInFeature(
                self.layer, featureId, FIELD_NAME, start, end, suggestion, self
            )
            if newValue is None:
                self.setStatus('Correção da feição {} não aplicada.'.format(featureId))
                return
            self.refreshRow(row, featureId, newValue)
            self.setStatus('Feição {} corrigida. Salve as edições da camada para gravar.'.format(featureId))
        except Exception:
            logger.exception('Falha ao aplicar a sugestão na feição %s', featureId)
            self.setStatus('Falha ao aplicar a correção; veja o painel de mensagens do QGIS.')

    def refreshRow(self, row, featureId, value):
        checker = SpellCheckerSingleton.getInstance()
        wrong = checker.findMisspellings(value) if checker is not None else []
        if not wrong:
            self.table.removeRow(row)
            return
        self.table.item(row, 1).setText(value)
        self.table.item(row, 2).setText('; '.join(word for _, _, word in wrong))
