from collections import OrderedDict
from qgis.PyQt.QtWidgets import QMessageBox, QInputDialog, QLineEdit
from SAP_Operador.controllers.prodToolsCtrl import ProdToolsCtrl
from qgis import core, gui, utils

import os
import json
from qgis.PyQt import sip

from SAP_Operador.modules.versionamento import camadas
from SAP_Operador.modules.versionamento.regras import aplicarRegrasDeFormatacao
from SAP_Operador.modules.sap.api.sapHttp import FILA_VAZIA, SapHttpError, avisoDoVersionamento
from SAP_Operador.modules.sap.dataModels.sapLooseActivity import SapLooseActivity
from SAP_Operador.modules.qgis import contextoVersionado

# Estatística de Regras que ainda não rodou (D10, 4.5.0): o Finalizar fica
# barrado até ela rodar e dar zero (regra de 02SET25). Antes o estado era o
# número mágico 1, e a mensagem dizia "não possuir erros" a quem nunca a rodou.
RULE_STATISTICS_NOT_RUN = None
RULE_STATISTICS_NOT_RUN_TEXT = (
    'Rode a rotina de Estatística de Regras antes de finalizar: ela ainda não rodou nesta atividade.'
)
RULE_VIOLATIONS_TEXT = (
    'A atividade somente pode ser finalizada quando a rotina de Estatística de Regras não possuir erros: '
    'há {0} violação(ões) de regra.'
)


class RemoteProdToolsDockCtrl(ProdToolsCtrl):

    def __init__(
            self,
            sap,
            qgis,
            processingFactoryDsgTools,
            prodToolsSettings,
            toolFactoryDsgTools,
            pomodoro=None,
            guiFactory=None,
            spatialVerificationFactory=None,
            canvasMonitoring=None,
        ):
        super(RemoteProdToolsDockCtrl, self).__init__(
            sap=sap,
            qgis=qgis,
            processingFactoryDsgTools=processingFactoryDsgTools,
            prodToolsSettings=prodToolsSettings,
            toolFactoryDsgTools=toolFactoryDsgTools,
            pomodoro=pomodoro,
            guiFactory=guiFactory,
            spatialVerificationFactory=spatialVerificationFactory,
            canvasMonitoring=canvasMonitoring,
        )
        self.workflowToolbox = None
        # Sessão de quem abriu a atividade por outro plugin (o SAP Gerente, em
        # "Abrir Atividade do Operador"): servidor, token e novo login dele, e
        # se abre só para ver. None no fluxo do próprio operador.
        self.externalSession = None
        # O cartão da produção avulsa aberto (SapLooseActivity, 4.17.0). Com ele, a
        # `sapActivity` é None: nada do que é da base tem atividade em que agir.
        self.looseActivity = None

        # A Estatística de Regras ainda não rodou: o Finalizar fica barrado (D10).
        self.total_rule_violations = RULE_STATISTICS_NOT_RUN

    def authUser(self, username, password, server):
        self.sap.setServer(server)
        #self.prodToolsSettings.checkPluginUpdates()
        self.qgis.setProjectVariable('productiontools:user', username)
        # D6 (4.5.0): a senha fica só na memória (SapHttp._loginCredentials) e
        # nunca no projeto; a variável de um projeto antigo sai aqui.
        self.qgis.removeProjectVariable('productiontools:password')
        self.qgis.setSettingsVariable('productiontools:server', server)
        # Login (de outro usuário ou do mesmo): a estatística volta a "não rodada".
        self.resetRuleStatistics()
        return self.sap.authUser(username, password, server)

    def getRememberedPassword(self):
        """Senha do login desta sessão do QGIS (memória), ou ''. O projeto não a guarda."""
        return self.sap.getLoginCredentials()[1] or ''

    def checkPluginUpdates(self, server):
        self.sap.setServer(server)
        return self.prodToolsSettings.checkPluginUpdates()

    def reload(self):
        try:
            self.prodToolsSettings.checkPluginUpdates()
            if self.productionTools is None:
                return
            wasLoose = self.looseActivity is not None
            # O cartão da avulsa só sai com a resposta: se o SAP falhar, dá para pedir de novo.
            if not wasLoose:
                self.removeDock()
            activity = self.sap.getActivity()
            if isinstance(activity, SapLooseActivity):
                self.showLooseActivity(activity)
                return True
            if wasLoose:
                self.removeDock()
            self.looseActivity = None
            self.sapActivity = activity
            self.resetRuleStatistics(self.sapActivity)
            if self.sapActivity is None:
                return
            if wasLoose:
                # O que o login liga na base e a avulsa deixou desligado.
                self.loadChangeStyleTool(self.sapActivity.getStylesName())
                self.processingFactoryDsgTools.createProcessing('GenericSelectionToolParameters', self).run({})
            self.loadShortcuts()
            self.productionTools = self.guiFactory.makeRemoteProductionToolsDock(self, self.sap, self.productionTools)
            if self.workflowToolbox is None:
                self.loadDsgToolsworkflowToolbox()
            self.workflowToolbox.refreshToolboxObject()
            self.qgis.addDockWidget(self.productionTools, side='left')
        except Exception as e:
            error_message = str(e)
            # Fila vazia (D8, 4.5.0): o SAP responde 400 com `success` true e
            # `codigo: 'fila_vazia'`; a decisão é pelo código, nunca pela frase.
            if getattr(e, 'codigo', None) == FILA_VAZIA:
                QMessageBox.information(
                    self.qgis.getMainWindow(),
                    "Informação",
                    "Não há atividades disponíveis para iniciar no momento.",
                    QMessageBox.StandardButton.Ok
                )
                self.cleanupAfterNoActivities()
                if self.looseActivity is not None:
                    # O projeto aberto durante a avulsa é da pessoa: não se limpa.
                    self.looseActivity = None
                    self.removeDock()
                else:
                    self.closeOperatorWindow()
            elif avisoDoVersionamento(e) is not None:
                # O início da próxima atividade que continua no servidor (o
                # operador parou de esperar a barra, que já avisou) ou que o
                # serviço recusou: aviso com a frase do SAP, não "erro inesperado".
                if avisoDoVersionamento(e):
                    QMessageBox.warning(self.qgis.getMainWindow(), "Aviso", avisoDoVersionamento(e),
                                        QMessageBox.StandardButton.Ok)
            else:
                QMessageBox.warning(
                    self.qgis.getMainWindow(),
                    "Erro",
                    f"Ocorreu um erro inesperado: {error_message}",
                    QMessageBox.StandardButton.Ok
                )
            return False
        return True

    def cleanupAfterNoActivities(self):
        self.resetRuleStatistics()
        if hasattr(self, 'validateUserOperations') and self.validateUserOperations:
            self.validateUserOperations.stop()
        if hasattr(self, 'canvasMonitoring') and self.canvasMonitoring:
            self.canvasMonitoring.stop()
        self.stopMicrocontrole()
        if hasattr(self, 'changeStyleWidget') and self.changeStyleWidget and not sip.isdeleted(self.changeStyleWidget):
            self.changeStyleWidget.setEnabled(False)

    def closeOperatorWindow(self):
        if hasattr(self, 'productionTools') and self.productionTools:
            self.removeDock()
        if self.qgis:
            self.qgis.cleanProject()

    def loadDockWidget(self, sapActivity=None):
        # A atividade do próprio operador: a sessão de outro plugin não vale mais.
        self.externalSession = None
        # Atualização do plugin: conferida aqui, já com o token do login (o
        # `/plugin_path` do SAP 3.0 exige operador). Com atualização, o QGIS
        # fecha em seguida, e a atividade não chega a ser pedida.
        if sapActivity is None and self.prodToolsSettings.checkPluginUpdates() is True:
            return None
        activity = self.sap.getActivity() if sapActivity is None else sapActivity
        if isinstance(activity, SapLooseActivity):
            return self.showLooseActivity(activity)
        self.closeLooseActivity()
        self.sapActivity = activity
        self.resetRuleStatistics(self.sapActivity)
        if not self.sapActivity:
            return
        self.loadShortcuts()
        self.loadChangeStyleTool( self.sapActivity.getStylesName() )
        self.productionTools = self.guiFactory.makeRemoteProductionToolsDock(self, self.sap)
        self.qgis.addDockWidget(self.productionTools, side='left')
        #self.prodToolsSettings.checkPluginUpdates()

        genericSelectionToolParameters = self.processingFactoryDsgTools.createProcessing('GenericSelectionToolParameters', self)
        genericSelectionToolParameters.run({})
        # Outra UT viva do lote tocando a minha: a presença carrega sozinha (2026-12-11).
        self.autoLotPresence()

        return self.productionTools

    # Produção avulsa (4.17.0, SAP 3.81.0): sem banco, camada nem projeto, só o cartão com
    # Pausar e Finalizar. O contrato está em docs/avulsa.md do SAP 3.0.

    def getLooseActivity(self):
        return self.looseActivity

    def showLooseActivity(self, activity):
        """O painel com o cartão da avulsa; o que era da base sai antes."""
        if self.looseActivity is None:
            self.leaveBaseActivity()
        self.externalSession = None
        self.sapActivity = None
        self.looseActivity = activity
        self.removeDock()
        self.productionTools = self.guiFactory.makeLooseProductionToolsDock(self, self.productionTools)
        self.qgis.addDockWidget(self.productionTools, side='left')
        return self.productionTools

    def updateLooseActivity(self, activity):
        """Refaz o cartão no painel aberto; None (não é mais da pessoa) o fecha."""
        if activity is None:
            self.closeLooseActivity()
            return
        self.looseActivity = activity
        self.guiFactory.makeLooseProductionToolsDock(self, self.productionTools)

    def closeLooseActivity(self):
        if self.looseActivity is None:
            return
        self.looseActivity = None
        self.productionTools.close()

    def closedDock(self):
        self.looseActivity = None
        super().closedDock()

    def leaveBaseActivity(self):
        """Desliga o que a atividade da base deixou: monitoramento, estilos, menu, janelas e
        camadas. Edição não salva não se descarta: as camadas ficam, com o aviso."""
        self.cleanupAfterNoActivities()
        if self.changeStyleWidget and not sip.isdeleted(self.changeStyleWidget):
            self.changeStyleWidget.clearStyles()
        if self.acquisitionMenu:
            self.acquisitionMenu.removeMenuDock()
            self.acquisitionMenu = None
        if self.workflowToolbox is not None:
            self.workflowToolbox.refreshToolboxObject()
            self.workflowToolbox = None
        panel = getattr(self, 'versioningPanel', None)
        if panel is not None and not sip.isdeleted(panel):
            panel.close()
        if not self.sapActivity:
            return
        if self.qgis.hasModifiedLayers():
            self.showWarningMessageBox(
                self.qgis.getMainWindow(),
                'Aviso',
                'As camadas da atividade anterior ficaram no projeto, porque há alterações não salvas.'
            )
            return
        self.qgis.cleanProject()

    def pauseLooseActivity(self):
        activity = self.sendLooseActivity('Pausar atividade', self.sap.pauseLooseActivity)
        if activity is not None:
            self.updateLooseActivity(activity)

    def endLooseActivity(self):
        activity = self.sendLooseActivity('Finalizar atividade', self.sap.endLooseActivity)
        if activity is None:
            return
        self.updateLooseActivity(activity)
        # A próxima, como depois do Finalizar da base, sem limpar o projeto: o plugin não pôs
        # nada nele.
        self.reload()

    def sendLooseActivity(self, title, send):
        """Pede a observação e envia; devolve o cartão novo. None quando a pessoa desistiu ou o
        SAP recusou: a recusa quer dizer que a atividade mudou por fora, e o cartão se relê."""
        note, accepted = QInputDialog.getMultiLineText(self.productionTools, title, 'Observação (opcional):')
        if not accepted:
            return None
        activityId = self.looseActivity.getId()
        try:
            return send(activityId, note.strip())
        except SapHttpError as error:
            if error.status not in (403, 404, 409):
                raise
            self.showWarningMessageBox(self.productionTools, 'Aviso', str(error))
        self.updateLooseActivity(self.sap.rereadLooseActivity(activityId))
        return None

    @staticmethod
    def normalizeExternalSession(session):
        """A sessão que outro plugin entrega, conferida: {'servidor', 'token',
        'reautenticar', 'somente_leitura'}; None sem sessão. ValueError, com o
        motivo, quando falta o servidor ou o token."""
        if session is None:
            return None
        if not isinstance(session, dict):
            raise ValueError('A sessão entregue pelo outro plugin não é um dicionário.')
        server = str(session.get('servidor') or '').strip()
        token = session.get('token')
        if not server:
            raise ValueError('A sessão entregue pelo outro plugin veio sem o servidor do SAP.')
        if not (callable(token) or (isinstance(token, str) and token.strip())):
            raise ValueError('A sessão entregue pelo outro plugin veio sem o token do SAP.')
        reauth = session.get('reautenticar')
        return {
            'servidor': server,
            'token': token,
            'reautenticar': reauth if callable(reauth) else None,
            'somente_leitura': bool(session.get('somente_leitura')),
        }

    def isReadOnly(self):
        """Atividade aberta só para ver ("Abrir Atividade do Operador" no SAP Gerente)."""
        return bool(self.externalSession and self.externalSession.get('somente_leitura'))

    def loadDockWidgetExternally(self, sapActivity, sap, session=None):
        # O pacote que outro plugin entrega passa pela mesma recusa do login.
        if sap.refuseUnsupportedActivity(sapActivity.getData()):
            return None
        try:
            self.externalSession = self.normalizeExternalSession(session)
        except ValueError as error:
            self.externalSession = None
            self.showErrorMessageBox(None, 'Atividade não aberta', str(error))
            return None
        if self.externalSession:
            # As camadas versionadas falam com o SAP pela sessão de quem abriu,
            # e não pelo login deste plugin, que pode não existir.
            camadas.conectar(
                self.externalSession['servidor'],
                self.externalSession['token'],
                self.externalSession['reautenticar']
            )
        self.closeLooseActivity()
        self.sapActivity = sapActivity
        self.resetRuleStatistics(self.sapActivity)
        self.loadShortcuts()
        self.loadChangeStyleTool( self.sapActivity.getStylesName() )
        self.productionTools = self.guiFactory.makeRemoteProductionToolsDock(self, sap)
        if self.isReadOnly():
            self.hideWritingActions(self.productionTools)
        self.qgis.addDockWidget(self.productionTools, side='left')
        #self.prodToolsSettings.checkPluginUpdates()

        genericSelectionToolParameters = self.processingFactoryDsgTools.createProcessing('GenericSelectionToolParameters', self)
        genericSelectionToolParameters.run({})

        return self.productionTools

    def hideWritingActions(self, productionTools):
        # Só para ver: saem do painel as ações que gravam no SAP ou no clone,
        # "Finalizar", "Reportar problema" e "Editar metadados". O painel do
        # versionamento abre só com o histórico (showVersioningPanel).
        info = productionTools.getActivityWidget('Atividade:')
        if info is not None:
            info.hideButtons(True)
        metadata = productionTools.getActivityWidget('Metadados de Edição:')
        if metadata is not None and hasattr(metadata, 'editBtn'):
            metadata.editBtn.setVisible(False)
        # O menu de aquisição cria feições e a ferramenta de revisão grava a
        # grade: os dois botões saem. As rotinas nem entram no painel
        # (getActivityRoutines vazio só para ver).
        data = productionTools.getActivityWidget('Dados:')
        for buttonName in ('loadMenuBtn', 'loadReviewToolBtn'):
            button = getattr(data, buttonName, None) if data is not None else None
            if button is not None:
                button.setVisible(False)

    def getActivityRoutines(self):
        # Rotinas (modelos do QGIS e estatística de regras) são do trabalho do
        # operador: só para ver, o painel não as oferece.
        if self.isReadOnly():
            return []
        return super().getActivityRoutines()

    def loadMenu(self):
        if self.refuseReadOnly('Menu de aquisição'):
            return
        return super().loadMenu()

    def runRoutine(self, routineData):
        if self.refuseReadOnly('Rotinas'):
            return
        return super().runRoutine(routineData)

    def refuseReadOnly(self, action):
        """True (com o aviso) quando a atividade está aberta só para ver."""
        if not self.isReadOnly():
            return False
        self.showInfoMessageBox(
            self.productionTools,
            'Aviso',
            '{0}: a atividade do operador está aberta só para ver. Para corrigir, pause a atividade ou transfira-a.'.format(action)
        )
        return True

    def showReportErrorDialog(self):
        if self.refuseReadOnly('Reportar problema'):
            return
        return super().showReportErrorDialog()

    def saveBeforePause(self):
        # Como no Finalizar: as camadas versionadas gravam no clone antes da
        # pausa, porque o resetProject descarta o que estiver só na edição.
        if self.isVersionedActivity():
            failed = self.saveVersionedLayers()
            if failed:
                return failed
        return super().saveBeforePause()

    def getSapAuth(self):
        # Aberta por outro plugin, o SAP é o da sessão dele.
        if self.externalSession:
            return (self.externalSession['servidor'], self.externalSession['token'])
        return super().getSapAuth()

    def showEndActivityDialog(self, conflictsResolved=False):
        """O Finalizar. `conflictsResolved`: chamado pelo "Finalizar" do painel de conflitos
        numa sessão de merge reaberta (zero pendente relido), sem repetir a prévia."""
        if self.refuseReadOnly('Finalizar'):
            return
        if self.isVersionedActivity():
            failed = self.saveVersionedLayers()
            if failed:
                self.showErrorMessageBox(
                    self.productionTools,
                    'Aviso',
                    'Salvamento recusado antes de finalizar: {0}'.format('<br>'.join(failed))
                )
                return
        if self.qgis.hasModifiedLayers():
            self.showInfoMessageBox(
                self.productionTools,
                'Aviso',
                'Salve todas suas alterações antes de finalizar!'
            )
            return
        # Adicção da verificação de etapa, se for revisão, não cobra Workflow
        if self.sapActivity.getStepTypeId() != 2 and len(self.getDSGToolsQAWorkflows()) > 0 and (self.workflowToolbox is None or not self.workflowToolbox.allWorkflowsAreFinishedWithoutFlags()):
            self.showInfoMessageBox(
                self.productionTools,
                'Aviso',
                'Rode todos os processos de validação do DSGTools e corrija as flags antes de finalizar!'
            )
            return
        # Verifica se a rotina de Estatística de Regras rodou e não possui erros e (02SET25) confere se não é a etapa de revisão:
        ruleRefusal = self.ruleStatisticsRefusal()
        if ruleRefusal and self.sapActivity.getStepTypeId() != 2:
            self.showInfoMessageBox(
                self.productionTools,
                'Aviso',
                ruleRefusal
            )
            return

        stepTypeId = self.sapActivity.getStepTypeId()
        noteLayers = self.sapActivity.getNoteLayers()
        try:
            checkStep = self.qgis.checkModifiedLayersByStepId(
                stepTypeId,
                noteLayers
            )
        except Exception as e:
            self.showErrorMessageBox( self.productionTools, 'Erro', str(e) )
            return
        if stepTypeId == 3 and not checkStep:
            self.showInfoMessageBox(
                self.productionTools,
                'Aviso',
                'Existem apontamentos não resolvidos!'
            )
            return
        withoutCorrection = stepTypeId == 2 and checkStep
        # Prévia de conflitos (obra F4): o ensaio do merge diz quantos conflitos a
        # integração vai trazer; o operador atualiza antes ou finaliza assim mesmo.
        if (self.isVersionedActivity() and not self.externalSession and not conflictsResolved
                and not self.confirmConflictPreview()):
            return
        # O finaliza que o painel de conflitos conclui depois (2026-12-11) limpa o projeto
        # como o desta tela.
        self.sap.afterEndActivity = lambda message: self.resetProject()
        result = self.sap.showEndActivityDialog(withoutCorrection, stepTypeId)
        if not result:
            return
        self.resetProject()
        # "Composto automaticamente" (2026-12-11): o que o serviço compôs sem conflito no
        # finaliza, quando o SAP mandou; sem, nada a mais, como antes.
        self.sap.showFinishComposed()
        # A subida do modelo do clone antes de integrar (fase 1 da evolução do modelo),
        # quando houve e a janela das composições não a disse.
        self.sap.showFinishModel(self.productionTools)

    def setScaleVariables(self):
        # O SAP 3.0 manda denominador_escala null quando as folhas da unidade de
        # trabalho têm escalas diferentes ou nenhuma: sem ela, as variáveis de
        # projeto não são definidas, em vez de o carregamento falhar no int('-').
        scaleDenominator = self.sapActivity.getScaleDenominator()
        if scaleDenominator is None:
            return
        self.qgis.setProjectVariable('escala', scaleDenominator, encrypt=False)
        self.qgis.setProjectVariable('productiontools_scale', scaleDenominator, encrypt=False)

    def loadActivityLayers(self):
        self._loadAndConfigureLayers(self.getActivityLayerNames())

    def loadActivityLayersByNames(self, names):
        if len(names) == 0:
            self.showInfoMessageBox(None, 'Aviso', 'Sem camadas a serem carregadas!')
            return
        layerNames = [ l for l in self.getActivityLayerNames() if l in names]
        self._loadAndConfigureLayers(layerNames)

    def isVersionedActivity(self):
        return bool(self.sapActivity) and self.sapActivity.isVersioned()

    def getVersioningServiceBase(self):
        # Registra (ou renova) a conexão do provedor com o repasse do SAP, com o
        # token do SAP lido a cada pedido e o novo login num 401. Aberta por
        # outro plugin com a sessão dele, a conexão é a dessa sessão.
        if self.externalSession:
            server = self.externalSession['servidor']
            camadas.conectar(server, self.externalSession['token'], self.externalSession['reautenticar'])
            return camadas.base(self.sapActivity.getVersioning(), server)
        sapApi = self.sap.sapApi
        camadas.conectar(sapApi.getServer(), sapApi.getToken, sapApi._reAuth)
        return camadas.base(self.sapActivity.getVersioning(), sapApi.getServer())

    def _loadVersionedLayers(self, layerNames):
        # Tipo 4: as classes abrem pelo provedor dsgversioning, do clone que o
        # SAP criou para a atividade (já recortado pela unidade de trabalho).
        serviceBase = self.getVersioningServiceBase()
        layers = [ l for l in self.sapActivity.getLayers() if l['nome'] in layerNames ]
        loadedLayerIds, missing = camadas.abrirCamadas(
            serviceBase, self.sapActivity.getVersioning(), layers, somenteLeitura=self.isReadOnly()
        )
        loadedLayers = core.QgsProject.instance().mapLayers()
        gaps = []
        for layerData in layers:
            layer = next(
                (loadedLayers[i] for i in loadedLayerIds if camadas.tabelaDaCamada(loadedLayers[i]) == (layerData['schema'], layerData['nome'])),
                None
            )
            if layer is None or not layerData.get('filter'):
                continue
            if not camadas.aplicarFiltro(layer, layerData['filter']):
                gaps.append(layerData['nome'])
        self.qgis.groupLayers(loadedLayerIds, self.sapActivity.getLayersGroupName())
        self.versioningGaps = {'missing': missing, 'unfiltered': gaps}
        if missing:
            self.showErrorMessageBox(
                None,
                'Aviso',
                'Camadas não carregadas pelo versionamento: {0}'.format(
                    '; '.join('{0} ({1})'.format(name, reason) for name, reason in missing)
                )
            )
        return loadedLayerIds

    # O contexto e a exceção de escopo (4.15.0, SAP 3.68.0) ----------------------------

    def getVersioningContext(self):
        """O `versionamento.contexto` do pacote, lido (`contextoVersionado.normalizarContexto`),
        ou None: atividade não versionada, SAP anterior à 3.68.0 ou sem o clone do lote."""
        if not self.isVersionedActivity():
            return None
        return contextoVersionado.normalizarContexto((self.sapActivity.getVersioning() or {}).get('contexto'))

    def isOwnActivity(self):
        """A atividade do próprio operador, pelo login deste plugin: nem só para ver, nem aberta
        por outro plugin (os gestos que chamam o SAP pelo login deste plugin só valem nela)."""
        return (not self.isReadOnly() and not self.externalSession and
                self.sap.getActivityDataModel() is self.sapActivity)

    def canReleaseLayer(self):
        """"Liberar camada" aparece: atividade versionada com contexto, do próprio operador.
        Em campo o painel é o do modo local, que não tem a ação."""
        return bool(self.sapActivity) and self.isOwnActivity() and self.getVersioningContext() is not None

    def releasedClasses(self, reread=False):
        """As classes liberadas por exceção de escopo nesta atividade ({schema, nome, dataset}):
        as do pacote (`versionamento.excecoes`), as que o SAP lista (`GET .../excecao_escopo`,
        lida uma vez por atividade, relida com `reread`) e as liberadas nesta sessão do QGIS."""
        atividade = self.sapActivity.getId() if self.sapActivity else None
        guardadas = getattr(self, 'scopeExceptions', None)
        if guardadas is None or guardadas.get('atividade') != atividade:
            guardadas = {'atividade': atividade, 'classes': [], 'lidas': False, 'pendentes': []}

        def somar(entradas):
            for entrada in entradas:
                if not any(contextoVersionado.mesmaClasse(entrada, c) for c in guardadas['classes']):
                    guardadas['classes'].append(entrada)
        if self.sapActivity:
            somar(contextoVersionado.classesDasExcecoes((self.sapActivity.getVersioning() or {}).get('excecoes')))
        if (reread or not guardadas['lidas']) and self.isOwnActivity():
            resposta = self.sap.getScopeExceptions()
            if resposta is not None:
                somar(contextoVersionado.classesDasExcecoes(resposta))
                guardadas['lidas'] = True
        self.scopeExceptions = guardadas
        return list(guardadas['classes'])

    def _rememberReleased(self, entradas, pendente=False):
        """Guarda as classes como liberadas nesta atividade. `pendente`: o SAP gravou a exceção
        e a classe ainda não chegou ao clone; o "Atualizar com o lote" seguinte abre a camada
        dela (`openPendingReleased`)."""
        self.releasedClasses()
        pendentes = self.scopeExceptions.setdefault('pendentes', [])
        for entrada in entradas or []:
            if not any(contextoVersionado.mesmaClasse(entrada, c) for c in self.scopeExceptions['classes']):
                self.scopeExceptions['classes'].append(entrada)
            if pendente and not any(contextoVersionado.mesmaClasse(entrada, c) for c in pendentes):
                pendentes.append(entrada)

    def pendingReleased(self):
        """As classes liberadas cuja camada ainda espera o "Atualizar com o lote"."""
        guardadas = getattr(self, 'scopeExceptions', None)
        atividade = self.sapActivity.getId() if self.sapActivity else None
        if not guardadas or guardadas.get('atividade') != atividade:
            return []
        return list(guardadas.get('pendentes') or [])

    def _releasedOpened(self, entrada):
        guardadas = getattr(self, 'scopeExceptions', None) or {}
        guardadas['pendentes'] = [c for c in guardadas.get('pendentes') or []
                                  if not contextoVersionado.mesmaClasse(entrada, c)]

    def _filterReleasedContext(self, entrada):
        """A camada de contexto da classe liberada passa a esconder a área de edição. Devolve
        o resultado do filtro (False quando não se aplicou), ou None sem camada de contexto."""
        contexto = self.getVersioningContext()
        if contexto is None:
            return None
        camada = contextoVersionado.camadaDoContexto(entrada, contexto['repo_id'])
        if camada is None:
            return None
        geometria, crs = contextoVersionado.geometriaDaArea(
            contexto.get('area_edicao'), self.sapActivity.getWorkUnitGeometry())
        return contextoVersionado.aplicarFiltroDaArea(camada, geometria, crs)

    def openPendingReleased(self, answer):
        """Depois do "Atualizar com o lote" que atualizou: abre, editável, a camada de cada
        classe liberada que esperava a entrega ao clone (a liberação registrada no SAP com a
        ampliação do clone para depois), e a frase vai na mensagem da resposta. Devolve a
        resposta."""
        if not isinstance(answer, dict) or not answer.get('atualizado') or not self.sapActivity:
            return answer
        pendentes = self.pendingReleased()
        if not pendentes:
            return answer
        serviceBase = self.getVersioningServiceBase()
        abertas, faltaram = [], []
        for entrada in pendentes:
            try:
                layer, motivo = self._openReleasedLayer(entrada, serviceBase)
            except Exception as error:
                layer, motivo = None, str(error)
            if layer is None:
                faltaram.append('{0} ({1})'.format(entrada['nome'], motivo))
                continue
            self._releasedOpened(entrada)
            self._filterReleasedContext(entrada)
            abertas.append(layer.name())
        partes = []
        if abertas:
            partes.append('A camada liberada {0} abriu editável no grupo da atividade.'.format(', '.join(abertas)))
        if faltaram:
            partes.append('A camada liberada ainda não abriu: {0}. Ela abre no próximo "Atualizar com o lote".'.format(
                '; '.join(faltaram)))
        if abertas and getattr(self, 'acquisitionMenu', None):
            self.loadMenu()
        return dict(answer, mensagem='{0} {1}'.format(answer.get('mensagem') or '', ' '.join(partes)).strip(),
                    liberadasAbertas=abertas)

    def _contextGroup(self):
        """O grupo "Contexto (somente leitura)" logo abaixo do grupo das camadas da atividade."""
        root = core.QgsProject.instance().layerTreeRoot()
        group = root.findGroup(contextoVersionado.GRUPO)
        if group is not None:
            return group
        activity = root.findGroup(self.sapActivity.getLayersGroupName())
        index = 0
        for position, node in enumerate(root.children()):
            if activity is not None and node == activity:
                index = position + 1
                break
        return root.insertGroup(index, contextoVersionado.GRUPO)

    def loadContextLayers(self):
        """Carrega o contexto da atividade (`versionamento.contexto`): as classes do clone do
        LOTE, somente leitura pelo endereço, no grupo "Contexto (somente leitura)", com o
        snapping ligado a elas; a camada de contexto de classe editável (e da liberada por
        exceção) esconde as feições da área de edição, que estão na camada editável. Também
        reabre, editável, a camada das classes já liberadas que não está no projeto. Devolve os
        ids das camadas de contexto abertas agora; [] sem contexto.

        Não na atividade aberta só para ver: o SAP só repassa a leitura do clone do lote ao
        operador que executa a atividade, e o gerente que a abre para ver receberia a recusa."""
        contexto = self.getVersioningContext()
        if contexto is None or self.isReadOnly():
            return []
        serviceBase = self.getVersioningServiceBase()
        liberadas = self.releasedClasses() if self.isOwnActivity() else []
        geometria, crs = contextoVersionado.geometriaDaArea(
            contexto.get('area_edicao'), self.sapActivity.getWorkUnitGeometry())
        relato = contextoVersionado.abrirContexto(serviceBase, contexto, contexto['editaveis'] + liberadas, geometria, crs)
        if relato['abertas']:
            self._contextGroup()
            self.qgis.groupLayers(relato['abertas'], contextoVersionado.GRUPO)
            defaultStyle = self.getActivityStyles()[0] if self.getActivityStyles() else None
            if defaultStyle:
                self.qgis.loadMapLayerStyles(relato['abertas'], self.sapActivity.getLayerStyles(), defaultStyle)
        for entrada in liberadas:
            if self._openReleasedLayer(entrada, serviceBase)[0] is not None:
                self._releasedOpened(entrada)
        versioning = self.sapActivity.getVersioning() or {}
        from SAP_Operador.modules.versionamento import painel
        atividade = painel.repo_layers(serviceBase, versioning.get('repo_id'))
        relato['snapping'] = contextoVersionado.ligarSnapping(
            contextoVersionado.camadasDoContexto(contexto['repo_id']), atividade)
        self.contextReport = relato
        avisos = []
        if relato['faltaram']:
            avisos.append('Camadas do contexto não carregadas: {0}.'.format(
                '; '.join('{0} ({1})'.format(nome, motivo) for nome, motivo in relato['faltaram'])))
        if relato['sem_filtro']:
            avisos.append('O filtro da área de edição não se aplicou a {0}: dentro da unidade de trabalho a '
                          'feição aparece também no contexto.'.format(', '.join(relato['sem_filtro'])))
        if avisos:
            self.showWarningMessageBox(self.productionTools, 'Contexto', ' '.join(avisos))
        return relato['abertas']

    def _openReleasedLayer(self, entrada, serviceBase=None):
        """Abre, editável, a camada da classe liberada por exceção, do clone da ATIVIDADE (ela
        chegou pelo `clone_extend`). Não abre de novo quando a camada dessa classe já está no
        projeto. Devolve (camada ou None, motivo quando não abriu)."""
        serviceBase = serviceBase or self.getVersioningServiceBase()
        versioning = dict(self.sapActivity.getVersioning() or {})
        from SAP_Operador.modules.versionamento import painel
        for layer in painel.repo_layers(serviceBase, versioning.get('repo_id')):
            if contextoVersionado.mesmaClasse(painel.layer_dataset(layer), entrada) or \
                    contextoVersionado.mesmaClasse(camadas.tabelaDaCamada(layer)[1], entrada):
                return layer, None
        # O dataset da classe no clone da atividade: o do pacote, quando o pacote relido já a
        # traz, ou o do clone do lote (o `clone_extend` copia a classe com o mesmo nome).
        datasets = list(versioning.get('datasets') or [])
        doPacote = next((contextoVersionado.entradaDeClasse(d) for d in datasets
                         if contextoVersionado.mesmaClasse(d, entrada)), None)
        dataset = (doPacote or entrada)['dataset']
        versioning['datasets'] = [{'schema': entrada['schema'], 'nome': entrada['nome'], 'dataset': dataset}] + datasets
        ids, missing = camadas.abrirCamadas(serviceBase, versioning, [{'schema': entrada['schema'], 'nome': entrada['nome']}])
        if not ids:
            return None, '; '.join(motivo for _nome, motivo in missing) or 'a camada não abriu'
        layer = core.QgsProject.instance().mapLayer(ids[0])
        layer.setCustomProperty(contextoVersionado.PROPRIEDADE_EXCECAO, entrada['dataset'])
        self.qgis.groupLayers(ids, self.sapActivity.getLayersGroupName())
        defaultStyle = self.getActivityStyles()[0] if self.getActivityStyles() else None
        if defaultStyle:
            self.qgis.loadMapLayerStyles(ids, self.sapActivity.getLayerStyles(), defaultStyle)
        self.qgis.setPrimaryKeyReadOnly(ids, True)
        self.qgis.setHiddenColumns(ids, self.sapActivity.getHiddenColumns())
        # O verificador da moldura acompanha a camada liberada como as da atividade: a feição
        # adquirida fora da unidade de trabalho sai (a margem é só leitura).
        validate = getattr(self, 'validateUserOperations', None)
        if validate is not None:
            traced = list(validate.getTraceableLayerIds() or [])
            if layer.id() not in traced:
                validate.setTraceableLayerIds(traced + [layer.id()])
                validate.updateTrackList()
        return layer, None

    def showReleaseLayerDialog(self):
        """"Liberar camada": o diálogo com as classes do contexto que a atividade não edita."""
        if self.refuseReadOnly('Liberar camada'):
            return None
        if not self.canReleaseLayer():
            self.showInfoMessageBox(self.productionTools, 'Aviso',
                                    'Liberar camada: esta atividade não traz o contexto do lote (o SAP 3.68.0 o manda), '
                                    'ou não é a sua atividade em execução.')
            return None
        classes = contextoVersionado.classesLiberaveis(self.getVersioningContext(), self.releasedClasses())
        if not classes:
            self.showInfoMessageBox(self.productionTools, 'Aviso',
                                    'Liberar camada: todas as classes do contexto já são editáveis nesta atividade.')
            return None
        from SAP_Operador.modules.sap.widgets.releaseLayerDialog import ReleaseLayerDialog
        dialog = getattr(self, 'releaseLayerDialog', None)
        if dialog is not None:
            try:
                dialog.close()
            except RuntimeError:
                pass
        self.releaseLayerDialog = ReleaseLayerDialog(
            classes, self.releaseLayer, contextoVersionado.JUSTIFICATIVA_MINIMA, self.productionTools)
        self.releaseLayerDialog.show()
        return self.releaseLayerDialog

    def releaseLayer(self, entrada, justificativa):
        """Libera a classe do contexto nesta atividade (exceção de escopo): o SAP grava a
        exceção e amplia o clone da atividade com a classe; a camada dela abre editável, do
        clone da atividade, e a de contexto da mesma classe passa a esconder a área de edição.
        Devolve {'liberada', 'erro', 'aviso', 'mensagem'} e mostra a mensagem."""
        if self.refuseReadOnly('Liberar camada'):
            return {'liberada': False, 'erro': False, 'aviso': True,
                    'mensagem': 'Liberar camada: a atividade está aberta só para ver.'}
        entrada = contextoVersionado.entradaDeClasse(entrada)
        justificativa = str(justificativa or '').strip()
        if not self.canReleaseLayer() or entrada is None:
            answer = {'liberada': False, 'erro': True, 'aviso': False,
                      'mensagem': 'Liberar camada: esta atividade não traz o contexto do lote, ou a classe não se leu.'}
        elif len(justificativa) < contextoVersionado.JUSTIFICATIVA_MINIMA:
            # A mesma régua do SAP: nada vai ao servidor com a justificativa curta.
            answer = {'liberada': False, 'erro': True, 'aviso': False,
                      'mensagem': 'Escreva a justificativa da liberação, com pelo menos {0} caracteres. Nada foi '
                                  'liberado.'.format(contextoVersionado.JUSTIFICATIVA_MINIMA)}
        else:
            answer = self.sap.releaseScopeException(entrada['dataset'], justificativa)
        if answer.get('registrada') and not answer.get('liberada'):
            # O SAP gravou a exceção e a entrega da classe ao clone ficou para depois (409
            # `operacao_em_andamento`, ou a ampliação que falhou com `dados.excecao`): a classe
            # fica liberada aqui, sai do diálogo, e a camada abre no "Atualizar com o lote".
            self._rememberReleased([entrada], pendente=True)
            self.showWarningMessageBox(self.productionTools, 'Liberar camada', answer.get('mensagem'))
            return answer
        if not answer.get('liberada'):
            show = self.showWarningMessageBox if answer.get('aviso') else self.showErrorMessageBox
            show(self.productionTools, 'Liberar camada', answer.get('mensagem') or 'A camada não foi liberada.')
            return answer
        dados = answer.get('dados') or {}
        self._rememberReleased([entrada] + contextoVersionado.classesDasExcecoes(dados))
        # O pacote relido traz o que o SAP passou a dizer da classe (estilo, menu), e o
        # `permissoes` da resposta, no formato do Atualizar, trava ou libera as camadas abertas.
        self.sap.refreshActivityPackage()
        escrita = self.sap.applyWriteLoss(dados, 'atualizar')
        serviceBase = self.getVersioningServiceBase()
        layer, motivo = self._openReleasedLayer(entrada, serviceBase)
        if layer is None:
            self._rememberReleased([entrada], pendente=True)
        else:
            self._releasedOpened(entrada)
        filtrada = self._filterReleasedContext(entrada)
        partes = ['A classe {0} foi liberada nesta atividade.'.format(entrada['nome'])]
        if layer is not None:
            partes.append('A camada {0}, do clone da atividade, abriu editável no grupo da atividade; fora da unidade '
                          'de trabalho a classe segue no contexto, somente leitura.'.format(layer.name()))
        else:
            partes.append('A camada dela não abriu do clone da atividade ({0}): ela abre no próximo "Atualizar com o '
                          'lote", que entrega a classe ao clone.'.format(motivo))
        if dados.get('aviso'):
            # O SAP diz quando a classe ainda não chegou ao clone (`recebida` falso).
            partes.append(str(dados['aviso']))
        if filtrada is False:
            partes.append('O filtro da área de edição não se aplicou à camada de contexto dela: dentro da unidade '
                          'de trabalho a feição aparece nas duas.')
        partes.append('A edição desta classe vai à reconfirmação: a conclusão não a atesta, e cada feição que você '
                      'editar nela entra na fila de reconfirmação, marcada "editada fora do escopo".')
        if escrita.get('texto'):
            partes.append(escrita['texto'])
        answer = dict(answer, mensagem=' '.join(partes), camada=layer)
        if getattr(self, 'acquisitionMenu', None):
            self.loadMenu()
        self.showInfoMessageBox(self.productionTools, 'Camada liberada', answer['mensagem'])
        return answer

    def _loadAndConfigureLayers(self, layerNames):
        # Só a base versionada (4.4.0): o pacote de outro tipo já é recusado ao
        # abrir a atividade, e aqui de novo, sem carregar nada.
        reason = self.sapActivity.getUnsupportedReason()
        if reason:
            self.showErrorMessageBox(None, 'Atividade não atendida', reason)
            return
        self.setScaleVariables()
        loadedLayerIds = self._loadVersionedLayers(layerNames)

        defaultStyle = self.getActivityStyles()[0] if self.getActivityStyles() else None
        if defaultStyle:
            self.qgis.loadMapLayerStyles(
                loadedLayerIds,
                self.sapActivity.getLayerStyles(),
                defaultStyle
            )
            #self.changeStyleWidget.loadStyles(self.getActivityStyles(), defaultStyle)

        # Os domínios vêm do modelo do repositório: o provedor já entrega cada
        # campo de domínio com o editor ValueMap dos rótulos.

        assignMeasureColumnToLayers = self.processingFactoryDsgTools.createProcessing('AssignMeasureColumnToLayers', self)
        assignMeasureColumnToLayers.run({'layerIds': loadedLayerIds})

        alias = self.sapActivity.getLayerALiases()
        if alias:
            assignAliasesToLayers = self.processingFactoryDsgTools.createProcessing('AssignAliasesToLayers', self)
            assignAliasesToLayers.run({
                'aliases': alias,
                'layerIds': loadedLayerIds
            })

        assignActionsToLayers = self.processingFactoryDsgTools.createProcessing('AssignActionsToLayers', self)
        assignActionsToLayers.run({
            'actions': self.sapActivity.getLayerActions(),
            'layerIds': loadedLayerIds
        })
        rules = self.sapActivity.getRules()
        if rules:
            # O algoritmo do DsgTools descarta provedor diferente de postgres: as
            # regras de formatação da camada versionada se aplicam aqui, com a
            # mesma semântica.
            aplicarRegrasDeFormatacao(self.qgis.getLayerFromIds(loadedLayerIds), rules[0]['regra'])
        else:
            # Caso não seja carregada nenhuma regra, o total de violações de regras é tornado 0.
            self.total_rule_violations = 0

        frameQuery = self.sapActivity.getFrameQuery()
        if not self.frameLoaded( frameQuery ):
            self.qgis.loadInputData({
                'query': self.sapActivity.getFrameQuery(),
                'epsg': self.sapActivity.getEPSG(),
                'nome': 'moldura',
                'tipo_insumo_id': 100,
                'qml': self.sapActivity.getFrameQml()
            })

        self.qgis.loadLayerActions(loadedLayerIds)

        self.qgis.setPrimaryKeyReadOnly( loadedLayerIds, True )
        self.qgis.setHiddenColumns( loadedLayerIds, self.sapActivity.getHiddenColumns() )

        if self.sapActivity.getStepTypeId() == 3:
            mapLayerIdNote = {}
            noteLayers = self.sapActivity.getNoteLayers()
            for layerNote in noteLayers:
                layerId = next(filter(lambda layerId: layerNote['nome'] in layerId, loadedLayerIds) , None)
                mapLayerIdNote[layerId] = layerNote
            noteLayerIds = mapLayerIdNote.keys()
            loadedNotelayers = self.qgis.getLayerFromIds(noteLayerIds)
            for layer in loadedNotelayers:
                note = mapLayerIdNote[layer.id()]
                # Os dois campos livres ficam na camada: o campo que a subida do modelo
                # acrescentar depois nasce somente leitura como os outros (4.11.0).
                from SAP_Operador.modules.versionamento.provider import FREE_FIELDS_PROPERTY
                layer.setCustomProperty(FREE_FIELDS_PROPERTY, json.dumps(
                    [note['atributo_justificativa_apontamento'], note['atributo_situacao_correcao']]))
                self.qgis.setFieldsReadOnly(
                    [layer.id()],
                    [
                        n
                        for n in layer.fields().names()
                        if not(n == note['atributo_justificativa_apontamento'] or n == note['atributo_situacao_correcao'])
                    ],
                    True
                )

        if self.sapActivity.getStepTypeId() == 2:
            self.qgis.loadDefaultFieldValue(
                loadedLayerIds,
                [
                    {
                        'name': 'subfase_id',
                        'value': self.sapActivity.getSubphaseId()
                    }
                ]
            )
            self.qgis.setFieldsReadOnly( loadedLayerIds, ['subfase_id'], True )

        readOnly = self.isReadOnly()
        if not readOnly:
            self.prodToolsSettings.initSaveTimer()

        # A moldura em EWKT, com o EPSG da unidade de trabalho: o verificador a
        # leva ao SRC da camada antes de comparar (4.5.0).
        self.validateUserOperations.setWorkspaceWkt( self.sapActivity.getWorkUnitGeometry() )
        self.validateUserOperations.setTraceableLayerIds( loadedLayerIds )
        self.validateUserOperations.start()
        self.canvasMonitoring.start()
        if readOnly:
            # Só para ver: o microcontrole grava no SAP em nome da atividade do
            # operador, e a ferramenta de revisão grava a grade nova no clone.
            # Nenhum dos dois liga para quem só olha.
            self.stopMicrocontrole()
        else:
            self.startMicrocontrole(loadedLayerIds)
            self.loadReviewTool()

        # 4.15.0 (SAP 3.68.0): o contexto, somente leitura, do clone do lote, e as camadas das
        # classes liberadas por exceção de escopo (depois do verificador da moldura, que passa
        # a acompanhar também a camada liberada).
        self.loadContextLayers()

        loadThemes = self.processingFactoryDsgTools.createProcessing('LoadThemes', self)
        for theme in self.sapActivity.getThemes():
            loadThemes.run({'themes': theme['definicao_tema']})
        self.sortLayersOnMolduraGroup()

    def sortLayersOnMolduraGroup(self):
        utils.iface.mapCanvas().freeze(True)
        rootNode = core.QgsProject.instance().layerTreeRoot()
        oldGroup = rootNode.findGroup('MOLDURA_E_INSUMOS')
        newGroup = rootNode.addGroup('MOLDURA_E_INSUMOS')
        auxDict = OrderedDict(
            {
                core.QgsWkbTypes.GeometryType.PointGeometry: [],
                core.QgsWkbTypes.GeometryType.LineGeometry: [],
                core.QgsWkbTypes.GeometryType.PolygonGeometry: [],
            }
        )
        rasterList = []
        for layerTreeView in oldGroup.children():
            lyr = layerTreeView.layer()
            if isinstance(lyr, core.QgsRasterLayer):
                rasterList.append(layerTreeView)
                continue
            if lyr.name() in ("moldura"):
                idx = -1
                myClone = layerTreeView.clone()
                newGroup.insertChildNode(idx, myClone)
                oldGroup.removeChildNode(layerTreeView)
                continue
            auxDict[lyr.geometryType()].append(layerTreeView)
        for geomType, layerTreeViewList in auxDict.items():
            for layerTreeView in sorted(layerTreeViewList, key=lambda x: x.layer().name(), reverse=False):
                myClone = layerTreeView.clone()
                newGroup.insertChildNode(-1, myClone)
                oldGroup.removeChildNode(layerTreeView)
        for rasterNode in sorted(rasterList, key=lambda x: x.layer().name().lower(), reverse=False):
            myClone = rasterNode.clone()
            newGroup.insertChildNode(-1, myClone)
            oldGroup.removeChildNode(rasterNode)
        rootNode.removeChildNode(oldGroup)
        utils.iface.mapCanvas().freeze(False)

    def resetRuleStatistics(self, activity=None):
        """A atividade corrente mudou (início, próxima atividade, fila vazia,
        atividade aberta por outro plugin, projeto aberto ou novo, login): a
        Estatística de Regras volta a "não rodada" (RULE_STATISTICS_NOT_RUN).
        Antes, a rodada com zero numa atividade liberava o Finalizar da
        seguinte na mesma sessão do QGIS. A atividade sem regras não tem o que
        rodar e começa em 0, como na carga das camadas."""
        self.total_rule_violations = RULE_STATISTICS_NOT_RUN
        if not activity:
            return
        try:
            rules = activity.getRules()
        except (KeyError, TypeError, AttributeError):
            return
        if not rules:
            self.total_rule_violations = 0

    def ruleStatisticsRefusal(self):
        """O motivo de a Estatística de Regras barrar o Finalizar, ou None: não
        rodou nesta atividade (RULE_STATISTICS_NOT_RUN) ou achou violações (D10)."""
        if not hasattr(self, 'total_rule_violations'):
            return None
        if self.total_rule_violations is RULE_STATISTICS_NOT_RUN:
            return RULE_STATISTICS_NOT_RUN_TEXT
        if self.total_rule_violations > 0:
            return RULE_VIOLATIONS_TEXT.format(self.total_rule_violations)
        return None

    def runRuleStatistics(self, routineData):
        result = super().runRuleStatistics(routineData)
        # Calcula quantas violações de regras tem e armazena em self.total_rule_violations
        self.total_rule_violations = sum(
            len(v) for k, v in result.items()
            if 'atributo incorreto' in k.lower() or 'preencher atributo' in k.lower()
        )
        return result

    def reconnectVersionedLayers(self):
        # Projeto reaberto: as camadas do provedor abrem antes do login e ficam
        # inválidas (o token não vai para o projeto). Com o login refeito, a
        # conexão se registra e cada camada inválida reabre pela mesma fonte.
        activity = self.sap.getActivityDataModel()
        if not (activity and activity.getData() and activity.isVersioned()):
            return []
        # Projeto reaberto é sempre do próprio operador: a sessão de outro
        # plugin não sobrevive ao projeto.
        self.externalSession = None
        sapApi = self.sap.sapApi
        camadas.conectar(sapApi.getServer(), sapApi.getToken, sapApi._reAuth)
        from SAP_Operador.modules.versionamento import provider as versioningProvider
        reopened = []
        for layer in self.qgis.getLoadedVectorLayers():
            if camadas.ehVersionada(layer) and not layer.isValid():
                layer.setDataSource(layer.source(), layer.name(), layer.providerType())
                # 4.14.0: a camada cuja classe perdeu a escrita no clone volta somente leitura.
                versioningProvider.reapply_lost_write(layer)
                reopened.append(layer.id())
        # O salvamento que ficou sem resposta (QGIS fechado depois do envio):
        # o operador sabe se ele chegou antes de redesenhar (J3).
        camadas.conferirSalvamentosPendentes(
            camadas.base(activity.getVersioning(), sapApi.getServer()), activity.getVersioning().get('repo_id')
        )
        return reopened

    def askProjectPassword(self, user, server):
        """Projeto reaberto (D6): a senha não está nele. Vale a do login desta sessão do
        QGIS, do mesmo usuário; sem ela, o login é pedido de novo. None quando cancelado."""
        rememberedUser, rememberedPassword = self.sap.getLoginCredentials()
        if rememberedPassword and rememberedUser == user:
            return rememberedPassword
        password, accepted = QInputDialog.getText(
            self.qgis.getMainWindow(),
            'SAP Operador · entrar de novo',
            'O projeto não guarda a senha do SAP. Senha de {0}:'.format(user),
            QLineEdit.EchoMode.Password
        )
        return password if accepted and password else None

    def readProjectCallback(self):
        if self.looseActivity is not None:
            # A avulsa não tem projeto: abrir um não fecha o cartão nem confere atividade.
            self.qgis.removeProjectVariable('productiontools:password')
            return
        if self.productionTools:
            self.productionTools.close()
        # Projeto reaberto: a estatística rodada antes, nesta sessão do QGIS, não vale.
        self.resetRuleStatistics()

        # D6 (4.5.0): a senha de um projeto antigo sai do projeto ao abri-lo.
        self.qgis.removeProjectVariable('productiontools:password')
        user = self.qgis.getProjectVariable('productiontools:user')
        server = self.qgis.getSettingsVariable('productiontools:server')
        if not(user and server):
            return
        password = self.askProjectPassword(user, server)
        if not password:
            self.showInfoMessageBox(
                self.qgis.getMainWindow(),
                'Aviso',
                'Sem a senha, as camadas da atividade ficam fechadas. Entre pelo botão do SAP Operador para reabri-las.'
            )
            return

        self.sap.setServer(server)
        # A atualização do plugin é conferida pelo UpdaterCtrl depois deste
        # evento (checkUpdatesAfterEvent), já com o token do login abaixo.
        self.sap.authUser(user, password, server)


        if self.sap.isValidActivity():
            self.resetRuleStatistics(self.sap.getActivityDataModel())
            self.reconnectVersionedLayers()
            self.prodToolsSettings.initSaveTimer()
            self.canvasMonitoring.start()
            return
        self.qgis.cleanProject()
        self.showInfoMessageBox(
            self.qgis.getMainWindow(),
            'Aviso',
            '''
            <p style="color:red">
                Esse projeto não pode ser acessado. Carregue um novo projeto.
            </p>
            '''
        )

    def createProjectCallback(self):
        if self.productionTools and self.looseActivity is None:
            self.productionTools.close()
        self.resetRuleStatistics()
        self.canvasMonitoring.stop()
        self.stopMicrocontrole()

    def getDSGToolsQAWorkflows(self):
        return self.sapActivity.getWorkflows()

    def loadReviewTool(self):
        # A ferramenta grava a grade nova no clone: não liga só para ver.
        if self.refuseReadOnly('Ferramenta de revisão'):
            return
        frameQuery = self.sapActivity.getFrameQuery()
        if not self.frameLoaded(frameQuery):
            self.qgis.loadInputData({
                'query': self.sapActivity.getFrameQuery(),
                'epsg': self.sapActivity.getEPSG(),
                'nome': 'moldura',
                'tipo_insumo_id': 100,
                'qml': self.sapActivity.getFrameQml()
            })
        self._loadVersionedReviewTool()

    def _createReviewGrid(self):
        # A grade nova sobre a moldura da unidade de trabalho; quem a grava na
        # camada é o ReviewToolBar (no versionado, pelo provedor).
        createReviewGrid = self.processingFactoryDsgTools.createProcessing('CreateReviewGrid', self)
        scaleDenominator = self.sapActivity.getScaleDenominator()
        frameLyr = core.QgsProject.instance().mapLayersByName('moldura')[0]

        # Determine grid size based on scale. Sem escala (denominador_escala null
        # no SAP 3.0), vale a grade das escalas menores que 1:10.000.
        if scaleDenominator is not None and scaleDenominator <= 10000:
            param = {
                'input': frameLyr,
                'x_grid_size': (0.001) if frameLyr.crs().isGeographic() else (1e2),
                'y_grid_size': (0.001) if frameLyr.crs().isGeographic() else (1e2)
            }
        else:
            param = {
                'input': frameLyr,
                'x_grid_size': (0.01) if frameLyr.crs().isGeographic() else (1e3),
                'y_grid_size': (0.008) if frameLyr.crs().isGeographic() else (800)
            }

        param.update({
            'related_task_id': self.sapActivity.getId(),
            'unit_work_id': self.sapActivity.getWorkUnitId(),
            'step_id': self.sapActivity.getStepId()
        })

        result = createReviewGrid.run(param)
        return result['OUTPUT']

    # As etapas que revisam (dominio.tipo_etapa do SAP): Revisão, Correção,
    # Revisão/Correção e Revisão final. Execução e Integração não esperam a grade.
    REVIEW_STEP_TYPES = (2, 3, 4, 5)

    def _warnReviewGrid(self, text):
        # Aviso sem caixa modal: a ferramenta de revisão carrega junto com as
        # camadas, também nas atividades que não revisam. Fora das etapas que
        # revisam a falta da grade não é aviso: fica só no log (o SAP Operador
        # não versionado sai calado sem a camada em qualquer etapa).
        self.reviewGridGap = text
        try:
            reviewStep = self.sapActivity.getStepTypeId() in self.REVIEW_STEP_TYPES
        except Exception:
            reviewStep = True
        core.QgsMessageLog.logMessage(
            text, camadas.LOG_TAG, core.Qgis.MessageLevel.Warning if reviewStep else core.Qgis.MessageLevel.Info
        )
        if not reviewStep:
            return
        try:
            utils.iface.messageBar().pushMessage('SAP Operador', text, level=core.Qgis.MessageLevel.Warning, duration=10)
        except Exception:
            pass

    def _loadVersionedReviewTool(self):
        # A grade de revisão do versionado mora na classe aux_grid_revisao_a do
        # repositório da atividade (o clone que o SAP criou, com as camadas da
        # subfase): ela abre pelo provedor, filtrada por unidade de trabalho e
        # etapa, e a grade nova é gravada pelo provedor, pelas rotas do SAP,
        # com a cobrança do modelo e da permissão da etapa. Na finalização ela
        # sobe ao lote com o resto do clone.
        self.reviewGridGap = None
        gridLayer = next(
            (l for l in self.qgis.getLoadedVectorLayers() if camadas.ehVersionada(l) and camadas.tabelaDaCamada(l)[1] == 'aux_grid_revisao_a'),
            None
        )
        if gridLayer is None:
            versioning = self.sapActivity.getVersioning()
            gridData = next((d for d in versioning.get('datasets') or [] if d.get('nome') == 'aux_grid_revisao_a'), None)
            if gridData is None:
                self._warnReviewGrid(
                    'Ferramenta de revisão não carregada: o repositório desta atividade não tem a classe '
                    'aux_grid_revisao_a, onde a grade de revisão da base versionada é gravada. Para revisar com '
                    'a grade, a camada aux_grid_revisao_a precisa estar entre as camadas da subfase.'
                )
                return
            loadedLayerIds, missing = camadas.abrirCamadas(
                self.getVersioningServiceBase(), versioning, [{'schema': gridData.get('schema'), 'nome': 'aux_grid_revisao_a'}]
            )
            if not loadedLayerIds:
                self._warnReviewGrid(
                    'Ferramenta de revisão não carregada: a grade de revisão não abriu pelo versionamento ({0}).'.format(
                        '; '.join(reason for _, reason in missing) or 'camada inválida'
                    )
                )
                return
            gridLayer = core.QgsProject.instance().mapLayer(loadedLayerIds[0])
            self.qgis.groupLayers(loadedLayerIds, self.sapActivity.getLayersGroupName())
        fields = [field.name() for field in gridLayer.fields()]
        if 'unidade_trabalho_id' in fields and 'etapa_id' in fields:
            filter_expr = f'unidade_trabalho_id = {self.sapActivity.getWorkUnitId()} AND etapa_id = {self.sapActivity.getStepId()}'
        else:
            filter_expr = f'atividade_id = {self.sapActivity.getId()}'
        camadas.aplicarFiltro(gridLayer, filter_expr)
        reviewToolBar = self.toolFactoryDsgTools.getTool('ReviewToolBar', self)
        if gridLayer.featureCount() != 0:
            reviewToolBar.run(gridLayer)
            return
        reviewToolBar.run(gridLayer, outputLayer=self._createReviewGrid())

    def showVersioningPanel(self):
        if not self.isVersionedActivity():
            return
        from SAP_Operador.modules.versionamento.painel import VersioningPanel
        # "Atualizar com o lote" e "Conflitos pendentes" chamam o SAP pelo login
        # deste plugin, na atividade do próprio operador: só para ver, ou aberta
        # por outro plugin, os dois botões não aparecem.
        own = not self.isReadOnly() and not self.externalSession and self.sap.getActivityDataModel() is self.sapActivity
        self.versioningPanel = VersioningPanel(
            self.qgis.getMainWindow(),
            utils.iface,
            self.getVersioningServiceBase(),
            self.sapActivity.getVersioning(),
            conflicts=(lambda: self.sap.openPendingConflicts(
                self.versioningPanel, onSettled=self.settleVersioningPanel,
                onFinish=lambda: self.showEndActivityDialog(conflictsResolved=True))) if own else None,
            somenteLeitura=self.isReadOnly(),
            pull=(lambda: self.openPendingReleased(
                self.sap.updateVersionedActivity(self.versioningPanel, onSettled=self.settleVersioningPanel))) if own else None,
            divergence=self.sap.getDivergence if own else None,
            presence=self.sap.getLotPresence if own else None,
            changed=(lambda: self.showChangedAround()[1]) if own else None,
            # Gestos de exceção da obra do metadado de qualidade (4.9.0): só na atividade
            # do próprio operador, que é a que a conclusão atesta.
            atividade_id=self.sapActivity.getId() if own else None
        )
        if own:
            self.startDivergenceWatch()
        self.versioningPanel.show()
        return self.versioningPanel

    def startDivergenceWatch(self):
        """Aviso de divergência com o lote depois de cada salvamento: os avisos de
        salvamento do provedor (um por camada) viram um pedido só ao SAP, com
        intervalo mínimo, sem relógio fixo (`conflitos.atividade.DivergenceWatch`)."""
        if getattr(self, 'divergenceWatch', None) is not None:
            return self.divergenceWatch
        from SAP_Operador.modules.versionamento import provider as versioningProvider
        from SAP_Operador.modules.versionamento.conflitos.atividade import DivergenceWatch
        self.divergenceWatch = DivergenceWatch(self.sap.getDivergence, self.showDivergence)
        self.lastDivergenceShown = None

        def saved(source, kind, message):
            if kind == 'saved' and self.isVersionedActivity() and not self.isReadOnly() and not self.externalSession:
                self.divergenceWatch.request()
        self._divergenceSlot = saved
        versioningProvider.events.saveReport.connect(saved)
        return self.divergenceWatch

    def showDivergence(self, answer):
        """Mostra a divergência no painel aberto e, quando o número muda, na barra de mensagens."""
        from SAP_Operador.modules.versionamento.conflitos.atividade import divergence_count, divergence_text
        panel = getattr(self, 'versioningPanel', None)
        if panel is not None:
            try:
                panel.show_divergence(answer)
            except RuntimeError:
                pass
        count = divergence_count(answer)
        if count <= 0 or count == self.lastDivergenceShown:
            self.lastDivergenceShown = count
            return
        self.lastDivergenceShown = count
        try:
            bar = utils.iface.messageBar()
            widget = bar.createMessage('Versionamento', divergence_text(answer))
            from qgis.PyQt.QtWidgets import QPushButton
            # "Ver no mapa" (2026-12-11): "Mudou no lote ao redor" no mapa principal, sem conflito.
            show = QPushButton('Ver no mapa')
            show.setObjectName('dsgDivergenceMap')
            show.setToolTip('Desenha "Mudou no lote ao redor" no mapa principal, sem abrir conflito.')
            show.clicked.connect(lambda _=False: self.showChangedAround())
            widget.layout().addWidget(show)
            button = QPushButton('Abrir o versionamento')
            button.setObjectName('dsgDivergenceOpen')
            button.clicked.connect(lambda _=False: self.showVersioningPanel())
            widget.layout().addWidget(button)
            self.divergenceBarWidget = widget
            bar.pushWidget(widget, core.Qgis.MessageLevel.Warning, 0)
        except Exception as error:
            core.QgsMessageLog.logMessage('Aviso de divergência não mostrado na barra: {0}'.format(error),
                                          'SAP Versionamento', core.Qgis.MessageLevel.Warning)

    def showChangedAround(self):
        """"Ver no mapa": o que o lote mudou ao redor da UT (`divergencia/feicoes`) no mapa
        principal, no grupo "Mudou no lote ao redor", sem conflito nenhum; o mesmo botão de
        novo troca as camadas. Devolve (linhas, frase); a frase vai à barra de mensagens."""
        from SAP_Operador.modules.versionamento.conflitos import atividade, mapa
        from SAP_Operador.modules.versionamento.painel import connection_for
        try:
            client = connection_for(self.getVersioningServiceBase()).client
            if getattr(self, 'changedContext', None) is None:
                self.changedContext = mapa.MainMapContext(utils.iface.mapCanvas())
            rows, text = atividade.show_changed_around(client, self.sap.conflictContext(), self.changedContext, utils.iface)
        except Exception as error:
            rows, text = None, 'O que mudou no lote ao redor não foi lido: {0}'.format(error)
        try:
            utils.iface.messageBar().pushMessage(
                'Versionamento', text, core.Qgis.MessageLevel.Info if rows is not None else core.Qgis.MessageLevel.Warning, 8
            )
        except Exception:
            pass
        return rows, text

    def autoLotPresence(self):
        """Ao iniciar a atividade (2026-12-11): a "Presença no lote" carrega sozinha quando
        outra UT viva do lote toca a minha, com o aviso discreto na barra ("Sd Souza está
        editando a UT vizinha."), sem janela e sem trocar a camada ativa. Rota ausente, pacote
        sem lote ou sem UT: nada na tela, o motivo no log. Devolve os nomes, ou []."""
        if not self.isVersionedActivity() or self.isReadOnly() or self.externalSession:
            return []
        from SAP_Operador.modules.versionamento.conflitos import atividade
        try:
            answer = self.sap.getLotPresence()
            names = atividade.presence_neighbours(answer, self.sap.conflictContext())
            if not names:
                return []
            atividade.show_presence_quietly(answer, utils.iface)
        except Exception as error:
            core.QgsMessageLog.logMessage('Presença no lote não lida ao iniciar: {0}'.format(error),
                                          'SAP Versionamento', core.Qgis.MessageLevel.Info)
            return []
        try:
            utils.iface.messageBar().pushMessage('Versionamento', atividade.presence_text(names), core.Qgis.MessageLevel.Info, 10)
        except Exception:
            pass
        return names

    def confirmConflictPreview(self):
        """Antes de finalizar: a prévia de conflitos do SAP. True segue para o finalizar;
        "Atualizar com o lote antes" atualiza e para; cancelar para."""
        from SAP_Operador.modules.versionamento.conflitos.atividade import conflict_preview_decision, PreviewDialog
        choice = conflict_preview_decision(self.sap.getConflictPreview, self.productionTools, PreviewDialog)
        if choice == 'finish':
            return True
        if choice == 'update':
            self.settleUpdate(self.sap.updateVersionedActivity(self.productionTools, onSettled=self.settleUpdate))
        return False

    def settleUpdate(self, answer):
        """A resposta do "Atualizar com o lote antes" da prévia (a imediata e a que o painel
        de conflitos entrega depois): relê as camadas quando atualizou e diz o resultado."""
        answer = answer if isinstance(answer, dict) else {}
        if answer.get('atualizado'):
            from SAP_Operador.modules.versionamento import painel, evolucao
            # A classe liberada que esperava a entrega ao clone abre agora (4.15.0).
            answer = self.openPendingReleased(answer)
            # 4.13.0 (fase 4): o destino das classes que a subida mexeu, para a camada
            # aberta seguir a classe renomeada ou sair do projeto.
            painel.record_answer_fates(self.getVersioningServiceBase(), self.sapActivity.getVersioning().get('repo_id'),
                                       answer.get('dados'), answer.get('classesMexidas'))
            relidas = painel.reload_layers(painel.repo_layers(self.getVersioningServiceBase(), self.sapActivity.getVersioning().get('repo_id')))
            # As camadas que ganharam campo com a subida do modelo (fase 2).
            campos = evolucao.texto_campos_relidos(relidas)
            if campos:
                answer = dict(answer, mensagem='{0} {1}'.format(answer.get('mensagem') or '', campos).strip())
            # A classe recebida no Atualizar (P12): o menu de aquisição aberto se refaz
            # com os botões dela, do pacote relido.
            # 4.14.0: também quando a classe perdeu a escrita ou voltou à subfase.
            escrita = answer.get('permissoes') or {}
            if (answer.get('classesRecebidas') or answer.get('classesMexidas') or escrita.get('classes') or
                    escrita.get('liberadas')) and getattr(self, 'acquisitionMenu', None):
                self.loadMenu()
            # 4.13.0 (fase 4): as feições da classe dividida, fundida ou transferida mudaram
            # de camada; a camada de destino carrega, com o estilo do pacote relido, quando
            # a de origem estava aberta.
            destinos = self.classDestinationsToLoad(answer.get('classesMexidas'), relidas)
            if destinos:
                self.loadActivityLayersByNames(destinos)
                answer = dict(answer, mensagem='{0} {1}'.format(
                    answer.get('mensagem') or '', evolucao.texto_camadas_carregadas(destinos)).strip())
        # `avisado`: o operador parou de esperar a barra, que já avisou; `compostasMostradas`:
        # a janela "Composto automaticamente" já disse a mensagem.
        if not answer.get('avisado') and not answer.get('compostasMostradas'):
            show = (self.showErrorMessageBox if answer.get('erro') else
                    self.showWarningMessageBox if answer.get('aviso') else self.showInfoMessageBox)
            show(self.productionTools, 'Aviso', answer.get('mensagem') or 'Atualização pedida.')
        return answer

    def classDestinationsToLoad(self, mexidas, relidas):
        """As camadas de destino (nomes do pacote) das classes que saíram com a camada
        aberta (`relidas`), ainda não carregadas."""
        if not mexidas: return []
        abertas = {str(r.get('classe', {}).get('de') or '').split('.')[-1]
                   for r in (relidas or {}).values() if isinstance(r, dict) and isinstance(r.get('classe'), dict)}
        carregadas = {l.name() for l in core.QgsProject.instance().mapLayers().values()}
        pacote = self.getActivityLayerNames()
        nomes = []
        for classe, destino in mexidas.items():
            if destino.get('acao') == 'renomeada' or classe.split('.')[-1] not in abertas: continue
            for para in destino.get('para') or []:
                nome = str(para).split('.')[-1]
                if nome in pacote and nome not in carregadas and nome not in nomes: nomes.append(nome)
        return nomes

    def settleVersioningPanel(self, answer):
        """A resposta que o painel de conflitos entrega depois (atualizou, ou fechou com
        pendente) no painel do versionamento, quando ele ainda está aberto."""
        panel = getattr(self, 'versioningPanel', None)
        answer = self.openPendingReleased(answer)
        try:
            if panel is not None:
                return panel.settle(answer, None)
        except RuntimeError:
            pass
        return answer

    def saveVersionedLayers(self):
        # Finalização do versionado: salva tudo antes de chamar o finaliza. As
        # camadas do provedor gravam no clone pelo serviço; outras camadas
        # modificadas continuam cobradas pelo aviso de sempre.
        failed = []
        for layer in self.qgis.getLoadedVectorLayers():
            if not (camadas.ehVersionada(layer) and layer.isEditable() and layer.isModified()):
                continue
            if not layer.commitChanges(False):
                failed.append('{0}: {1}'.format(layer.name(), ' '.join(layer.commitErrors())))
        return failed

    def loadDsgToolsworkflowToolbox(self):
        if self.workflowToolbox is not None:
            return
        self.workflowToolbox = self.toolFactoryDsgTools.getTool('WorkflowToolBox', self)
        self.workflowToolbox.run(self.getDSGToolsQAWorkflows())

    # Ferramentas de Edição na atividade de Edição (4.6.0) ---------------------------
    # Decisão do chefe da DGEO de 2026-12-07 ("Botão na atividade"): "Gerar carta" e
    # "Ferramentas de edição" chamam a Ferramentas de Edição instalada, com a sessão
    # deste plugin; o contrato e as mensagens estão em modules/qgis/ferramentasEdicao.py.

    def canUseEditionTools(self):
        """Atividade de Edição (`tipo_fase_id` 4) em execução do próprio operador.
        Só para ver, ou aberta por outro plugin, não: a Ferramentas lê a atividade em
        execução de quem está logado (`/distribuicao/verifica`), que não é a aberta."""
        from SAP_Operador.modules.qgis import ferramentasEdicao
        if not self.sapActivity or self.isReadOnly() or self.externalSession:
            return False
        if self.sap.getActivityDataModel() is not self.sapActivity:
            return False
        return ferramentasEdicao.ehAtividadeDeEdicao(self.sapActivity.getPhaseTypeId())

    def getEditionToolsSession(self):
        """A sessão que vai à Ferramentas: o servidor, o token lido a cada pedido e o
        novo login deste plugin (o mesmo contrato da sessão do SAP Gerente)."""
        sapApi = self.sap.sapApi
        try:
            user = self.sapActivity.getUserName()
        except (KeyError, TypeError):
            user = None
        return {
            'servidor': sapApi.getServer(),
            'token': sapApi.getToken,
            'reautenticar': sapApi._reAuth,
            'usuario': user,
        }

    def getEditionToolsLot(self):
        """{'id', 'nome', 'projeto'} do lote da atividade (`atividade.lote_id` do pacote)."""
        name = self.sapActivity.getLot()
        project = self.sapActivity.getProject()
        return {
            'id': self.sap.getLotId(),
            'nome': None if name == '-' else name,
            'projeto': None if project == '-' else project,
        }

    def _editionToolsPlugin(self):
        from SAP_Operador.modules.qgis import ferramentasEdicao
        if not self.canUseEditionTools():
            return None, ferramentasEdicao.resposta(
                False, 'A Ferramentas de Edição só se chama da atividade de Edição em execução.'
            )
        plugin, reason = ferramentasEdicao.acharPlugin()
        if plugin is None:
            return None, ferramentasEdicao.resposta(False, reason)
        return plugin, None

    def openEditionChart(self, parent=None):
        """"Gerar carta": a exportação da Ferramentas com o lote e as folhas da UT
        marcadas; o operador escolhe a saída e confirma lá. {'ok', 'mensagem', 'avisado'}."""
        from SAP_Operador.modules.qgis import ferramentasEdicao
        plugin, refusal = self._editionToolsPlugin()
        if plugin is None:
            return refusal
        lot = self.getEditionToolsLot()
        if lot['id'] is None:
            return ferramentasEdicao.resposta(False, (
                'O pacote desta atividade não traz o lote (lote_id): a carta precisa do SAP 3.57.0 ou posterior.'
            ))
        sheets = ferramentasEdicao.folhasDaAtividade(self.sapActivity.getEditionMetadata())
        if not sheets:
            return ferramentasEdicao.resposta(False, (
                'Nenhuma folha associada a esta unidade de trabalho (metadado_edicao vazio): não há carta a gerar.'
            ))
        # A conexão do provedor com o token deste login, antes de a carta ler o
        # clone: o operador pode não ter carregado camada nenhuma ainda.
        self.getVersioningServiceBase()
        return ferramentasEdicao.chamar(
            plugin, 'abrirCartaDaAtividade', self.getEditionToolsSession(), lot, sheets, parent
        )

    def showEditionTools(self, parent=None):
        """"Ferramentas de edição": mostra a barra da Ferramentas, sem rodar nada."""
        from SAP_Operador.modules.qgis import ferramentasEdicao
        plugin, refusal = self._editionToolsPlugin()
        if plugin is None:
            return refusal
        return ferramentasEdicao.chamar(plugin, 'mostrarFerramentasDeEdicao', parent)
