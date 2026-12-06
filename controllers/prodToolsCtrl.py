
import os
import json

from SAP_Operador.modules.utils.factories.utilsFactory import UtilsFactory
from SAP_Operador.factories.GUIFactory import GUIFactory
from SAP_Operador.factories.spatialVerificationFactory import SpatialVerificationFactory
from SAP_Operador.widgets.pomodoro import Pomodoro
from SAP_Operador.monitoring.canvas import Canvas
from SAP_Operador.monitoring.layer import Layer as LayerMonitoring, BUFFER_KEY as LAYER_BUFFER_KEY
from SAP_Operador.monitoring.screen import Screen as ScreenMonitoring, BUFFER_KEY as SCREEN_BUFFER_KEY
from SAP_Operador.monitoring import buffer as monitoringBuffer

from qgis.PyQt import QtCore, QtWidgets, sip
from qgis import core, gui, utils

# Tipos de monitoramento (microcontrole.tipo_monitoramento no backend):
# 1 = por feicao, 2 = por tela. Chega no campo `monitoramento` da atividade.
MONITORAMENTO_FEICAO = 1
MONITORAMENTO_TELA = 2


class ProdToolsCtrl(QtCore.QObject):

    iconRootPath = os.path.join(
        os.path.dirname(__file__),
        '..',
        'icons'
    )

    def __init__(
            self,
            sap=None,
            qgis=None,
            processingFactoryDsgTools=None,
            prodToolsSettings=None,
            toolFactoryDsgTools=None,
            pomodoro=None,
            guiFactory=None,
            spatialVerificationFactory=None,
            canvasMonitoring=None,
            messageFactory=None,
        ):
        super(ProdToolsCtrl, self).__init__()
        self.messageFactory = UtilsFactory().createMessageFactory() if messageFactory is None else messageFactory
        if sap is None:
            return
        self.sap = sap
        self.qgis = qgis
        self.pomodoro = Pomodoro() if pomodoro is None else pomodoro
        self.canvasMonitoring = Canvas() if canvasMonitoring is None else canvasMonitoring
        self.canvasMonitoring.changeStatus.connect(self.pomodoro.setWorkStatusText)
        self.processingFactoryDsgTools = processingFactoryDsgTools
        self.guiFactory = GUIFactory() if guiFactory is None else guiFactory
        self.spatialVerificationFactory = SpatialVerificationFactory() if spatialVerificationFactory is None else spatialVerificationFactory
        self.prodToolsSettings = prodToolsSettings
        self.toolFactoryDsgTools = toolFactoryDsgTools
        self.sapActivity = None
        self.productionTools = None
        self.changeStyleWidget = None
        self.nextStyleAction = None
        self.prevStyleAction = None
        self.qgis.on('ReadProject', self.readProjectCallback)
        self.qgis.on('NewProject', self.createProjectCallback)
        self.loadedLayerIds = []
        self.layersMonitoring = []
        self.screenMonitoring = None
        self.acquisitionMenu = None
        self.validateUserOperations = self.spatialVerificationFactory.createVerification(
            'ValidateUserOperations',
            self.qgis
        )

    def loadChangeStyleWidget(self):
        self.changeStyleWidget = self.guiFactory.getWidget('ChangeStyleWidget', controller=self)
        self.qgis.addWidgetToolBar(self.changeStyleWidget)
        self.changeStyleWidget.setEnabled(False)
        if not self.nextStyleAction:
            self.nextStyleAction = self.qgis.createAction(
                'Próximo estilo',
                os.path.join(self.iconRootPath, 'nextStyle.png'),
                lambda:''
            )
            self.changeStyleWidget.setNextAction(self.nextStyleAction)
            self.prodToolsSettings.addActionMenu(self.nextStyleAction)
        if not self.prevStyleAction:
            self.prevStyleAction = self.qgis.createAction(
                'Último estilo',
                os.path.join(self.iconRootPath, 'prevStyle.png'),
                lambda:''
            )
            self.changeStyleWidget.setPrevAction(self.prevStyleAction)
            self.prodToolsSettings.addActionMenu(self.prevStyleAction)
        return self.changeStyleWidget

    def closedDock(self):
        if self.changeStyleWidget and not sip.isdeleted(self.changeStyleWidget):
            self.changeStyleWidget.clearStyles()
            self.changeStyleWidget.setEnabled(False)
        if self.productionTools:
            self.productionTools.close()

    def getPomodoroWidget(self):
        return self.pomodoro

    def unload(self):
        self.stopMicrocontrole()
        self.removeDock()
        self.qgis.off('ReadProject', self.readProjectCallback)
        self.qgis.off('NewProject', self.createProjectCallback)

    def loadShortcuts(self):
        shortcuts = self.sapActivity.getShortcuts()
        for shortcut in shortcuts:
            self.qgis.cleanDuplicateShortcut(shortcut['ferramenta'], shortcut['atalho'] if shortcut['atalho'] else '')
        for shortcut in shortcuts:
            self.qgis.setActionShortcut(shortcut['ferramenta'], shortcut['atalho'] if shortcut['atalho'] else '')

    def loadChangeStyleTool(self, stylesName):
        self.changeStyleWidget.setEnabled(True)
        self.changeStyleWidget.clearStyles()
        if not stylesName:
            return
        self.changeStyleWidget.loadStyles(stylesName, stylesName[0])

    def changeMapLayerStyle(self, styleName):
        self.qgis.changeMapLayerStyles(styleName)

    def hasHiddenColumns(self):
        return self.qgis.hasHiddenColumns(self.sapActivity.getHiddenColumns())

    def areHiddenColumnsVisible(self):
        return self.qgis.areHiddenColumnsVisible()

    def setHiddenColumnsVisible(self, visible):
        self.qgis.setHiddenColumnsVisible(visible)

    def removeDock(self):
        if self.productionTools:
            self.qgis.removeDockWidget(self.productionTools)

    def getShortcutQgisDescription(self):
        return self.sapActivity.getShortcutsDescription()

    def getActivityDescription(self):
        return self.sapActivity.getDescription()

    def getActivityLineage(self):
        return self.sapActivity.getLineage()

    def getActivityNotes(self):
        return self.sapActivity.getNotes()

    def getActivityRequirements(self):
        return self.sapActivity.getRequirements()

    def getActivityEPSG(self):
        return self.sapActivity.getEPSG()

    def getProject(self):
        return self.sapActivity.getProject()

    def getLot(self):
        return self.sapActivity.getLot()

    def getBlock(self):
        return self.sapActivity.getBlock()

    def getProductType(self):
        return self.sapActivity.getProductType()

    def getScale(self):
        return self.sapActivity.getScale()

    def getUserName(self):
        return self.sapActivity.getUserName()

    def getActivityStyles(self):
        return self.sapActivity.getStylesName()

    def showReportErrorDialog(self):
        self.sap.showReportErrorDialog(
            self.resetProject
        )
        # Reportar problema pausa a atividade e limpa o projeto (resetProject):
        # antes de pausar, o diálogo chama saveBeforePause, e com o salvamento
        # recusado a atividade não pausa.
        dialog = getattr(self.sap, 'reportErrorDialog', None)
        if dialog is not None and hasattr(dialog, 'setBeforePause'):
            dialog.setBeforePause(self.saveBeforePause)

    def saveBeforePause(self):
        """Falhas que impedem pausar (lista vazia: pode pausar)."""
        modified = [
            layer.name()
            for layer in core.QgsProject.instance().mapLayers().values()
            if isinstance(layer, core.QgsVectorLayer) and layer.isModified()
        ]
        if modified:
            return ['camadas com alterações não salvas ({0}). Salve-as antes de reportar o problema.'.format(', '.join(sorted(modified)))]
        return []

    def resetProject(self):
        self.stopMicrocontrole()
        self.qgis.cleanProject()
        self.reload()

    def getActivityLayerNames(self):
        return [item["nome"] for item in self.sapActivity.getLayers()]

    def getActivityInputs(self):
        return self.sapActivity.getInputs()

    def frameLoaded(self, frameQuery):
        layers = self.qgis.getLoadedVectorLayers()
        for l in layers:
            if not( l.source() == frameQuery ):
                continue
            return True
        return False

    def setLoadedLayerIds(self, loadedLayerIds):
        self.loadedLayerIds = loadedLayerIds

    def getLoadedLayerIds(self):
        return self.loadedLayerIds

    def startMicrocontrole(self, loadedLayerIds):
        # Garante que nao sobra sinal ligado de uma atividade anterior.
        self.stopMicrocontrole()
        if not self.sapActivity:
            return
        user = self.microcontroleUser()
        self.flushPendingMicrocontrole(user)
        monitoringTypes = self.sapActivity.getMonitoringTypes()
        if not monitoringTypes:
            return
        # Uma subfase/lote pode ter feicao e/ou tela; arma cada tipo configurado.
        if MONITORAMENTO_FEICAO in monitoringTypes:
            for layerId in loadedLayerIds:
                layer = core.QgsProject.instance().mapLayer(layerId)
                if not isinstance(layer, core.QgsVectorLayer):
                    continue
                self.layersMonitoring.append(
                    LayerMonitoring(
                        layer,
                        self.sapActivity.getId(),
                        self.sap.sapApi,
                        user
                    )
                )
        if MONITORAMENTO_TELA in monitoringTypes:
            self.screenMonitoring = ScreenMonitoring(
                self.sapActivity.getId(),
                self.sap.sapApi,
                self.qgis,
                user
            )
            self.screenMonitoring.start()

    def microcontroleUser(self):
        """O login dono da atividade (o do pacote), ou o do último login desta sessão."""
        try:
            user = self.sapActivity.getUserName()
        except (KeyError, TypeError, AttributeError):
            user = None
        if not user:
            credentials = getattr(self.sap.sapApi, '_loginCredentials', None) or {}
            user = credentials.get('user')
        return user

    def flushPendingMicrocontrole(self, user):
        """Fila do microcontrole (4.5.0): a global de antes da chave por usuário
        e atividade sai uma vez (enviada ou descartada com log), e as filas das
        atividades anteriores deste usuário são reenviadas. A fila de outro
        usuário fica para o login dele."""
        api = self.sap.sapApi
        for base, sender in ((LAYER_BUFFER_KEY, api.saveLayerTrack), (SCREEN_BUFFER_KEY, api.saveScreenTrack)):
            try:
                monitoringBuffer.migrateLegacyBuffer(base, sender, self.qgis)
                monitoringBuffer.flushUserBuffers(base, user, sender, self.qgis)
            except Exception as error:
                core.QgsMessageLog.logMessage(
                    'Microcontrole: a fila guardada ({0}) não foi reenviada agora: {1}'.format(base, error),
                    monitoringBuffer.LOG_TAG, core.Qgis.MessageLevel.Warning
                )

    def stopMicrocontrole(self):
        # Isola cada camada: uma falha ao desconectar (ex.: camada ja destruida)
        # nao pode abortar o loop e deixar a tela e os timers ligados.
        for layerMonitoring in self.layersMonitoring:
            try:
                layerMonitoring.disconnect_all_signals()
            except RuntimeError:
                pass
        self.layersMonitoring = []
        if self.screenMonitoring:
            self.screenMonitoring.stop()
            self.screenMonitoring = None

    def getPathDest(self):
        return QtWidgets.QFileDialog.getExistingDirectory(
            self.productionTools if self.productionTools else utils.iface.mainWindow(),
            u"Selecione pasta de destino dos insumos:",
            options=QtWidgets.QFileDialog.Option.ShowDirsOnly
        )

    def loadActivityInputs(self, inputData):
        results = []
        if not inputData:
            self.showInfoMessageBox(None, 'Aviso', 'Selecione o(s) insumo(s)!')
            return

        # Tipos que copiam o arquivo para a máquina: 1 (cópia via rede) e 9
        # (download via HTTP). O operador escolhe a pasta uma vez.
        pathDest = None
        needPath = next((item for item in inputData if item["tipo_insumo_id"] in (1, 9)), None)
        if needPath:
            pathDest = self.getPathDest()
        for data in inputData:
            if data['tipo_insumo_id'] in [1, 9]:
                if not pathDest:
                    continue
                data['caminho_padrao'] = pathDest
            if data['tipo_insumo_id'] == 9:
                # O token do SAP só vai se a URL for do mesmo servidor
                # (HttpDownload.headersFor).
                data['autenticacao_sap'] = self.getSapAuth()
            result = self.qgis.loadInputData(data)
            results.append(result)
        return results

    def getSapAuth(self):
        """(servidor do SAP, token ou função que o lê); None sem SAP."""
        sapApi = getattr(self.sap, 'sapApi', None)
        if sapApi is None or not sapApi.getServer():
            return None
        return (sapApi.getServer(), sapApi.getToken)

    def getActivityRoutines(self):
        # Modelos do QGIS e estatística de regras. O FME saiu do SAP 3.0
        # (4.3.0): a chave `fme` que o servidor ainda mande é ignorada.
        return self.sapActivity.getQgisModels() + self.sapActivity.getRuleRoutines()

    def runRoutine(self, routineData):
        if not routineData:
            self.showInfoMessageBox(None, 'Aviso', 'Selecione uma rotina!')
            return
        if self.qgis.hasModifiedLayers():
            self.showHtmlMessageDialog(
                self.qgis.getMainWindow(),
                'Aviso',
                '''<p style="color:red">
                    Salve todas suas alterações antes de executar essa rotina!
                </p>'''
            )
            return
        rountineFunctions = {
            'rules': self.runRuleStatistics,
            'qgisModel': self.runQgisModel
        }
        rountineFunctions[routineData['routineType']](routineData)

    def runRuleStatistics(self, routineData):
        ruleStatistics = self.processingFactoryDsgTools.createProcessing('RuleStatistics', self)
        result = ruleStatistics.run({
            'rules': routineData['ruleStatistics'],
            'layers': self.sapActivity.getLayers()
        })
        self.htmlMessageDlg = self.messageFactory.createMessage('RuleMessageDialog')
        self.htmlMessageDlg.show(
            self.qgis.getMainWindow(),
            'Aviso',
            result,
            self.qgis
        )
        return result

    def runQgisModel(self, routineData):
        html = self.qgis.runProcessingModel(routineData)
        QtWidgets.QApplication.restoreOverrideCursor()
        self.showHtmlMessageDialog(
            self.qgis.getMainWindow(),
            'Aviso',
            html
        )

    def showHtmlMessageDialog(self, parent, title, message):
        self.htmlMessageDlg = self.messageFactory.createMessage('HtmlMessageDialog')
        self.htmlMessageDlg.show(parent, title, message)

    def showInfoMessageBox(self, parent, title, message):
        messageDlg = self.messageFactory.createMessage('InfoMessageBox')
        messageDlg.show(parent, title, message)

    def showErrorMessageBox(self, parent, title, message):
        messageDlg = self.messageFactory.createMessage('ErrorMessageBox')
        messageDlg.show(parent, title, message)

    def showWarningMessageBox(self, parent, title, message):
        messageDlg = self.messageFactory.createMessage('WarningMessageBox')
        messageDlg.show(parent, title, message)

    def zoomToFeature(self, layerId, layerSchema, layerName):
        self.qgis.zoomToFeature(layerId, layerSchema, layerName)

    def getSapMenus(self):
        return self.sapActivity.getMenus()

    def loadMenu(self):
        try:
            if self.acquisitionMenu:
                self.acquisitionMenu.removeMenuDock()
            customFeatureTool = self.toolFactoryDsgTools.getTool('CustomFeatureTool', self)
            self.acquisitionMenu = customFeatureTool.run( self.getSapMenus() )
        except Exception as e:
            self.showErrorMessageBox( None, 'Erro', str(e) )
