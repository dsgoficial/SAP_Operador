from SAP_Operador.modules.sap.controllers.sapCtrl import SapCtrl
from SAP_Operador.modules.sap.factories.sapApiHttpSingleton import SapApiHttpSingleton
from SAP_Operador.modules.sap.factories.dataModelFactory import DataModelFactory
from SAP_Operador.modules.sap.factories.guiFactory import GUIFactory
from SAP_Operador.modules.utils.factories.utilsFactory import UtilsFactory
from SAP_Operador.modules.sap.api.sapHttp import VersioningConflict, avisoDoVersionamento
from SAP_Operador.modules.versionamento import andamento
from qgis.PyQt import QtCore, uic, QtWidgets

class RemoteSapCtrl(SapCtrl):
    
    def __init__(self, 
            qgis,
            messageFactory=None,
            sapApi=None,
            dataModelFactory=None,
            guiFactory=None,
        ):
        super(RemoteSapCtrl, self).__init__()
        self.qgis = qgis
        self.reportErrorDialog = None
        self.messageFactory = UtilsFactory().createMessageFactory() if messageFactory is None else messageFactory
        self.dataModelFactory = DataModelFactory() if dataModelFactory is None else dataModelFactory
        self.sapApi = SapApiHttpSingleton.getInstance() if sapApi is None else sapApi
        self.guiFactory = GUIFactory() if guiFactory is None else guiFactory
        self.activityDataModel = self.dataModelFactory.createDataModel('SapActivityHttp')
        # A sessão do último 409 de versionamento (finaliza ou atualizar) nesta
        # sessão do QGIS: {atividade_id, sessao_id, repo_id}, para "Conflitos pendentes".
        self.lastConflict = None

    def setupActivityDataModel(self, data):
        # O login e a senha do SAP não entram mais no pacote: serviam de
        # credencial do banco de produção do tipo 3, que saiu (4.4.0).
        self.activityDataModel.setData( data ) 
        self.markIntegration()

    def markIntegration(self):
        # A integração do lote na base (pacote com `versionamento.papel`
        # 'integracao', decisão do chefe da DGEO de 2026-12-07): a barra da
        # espera do 409 de andamento nomeia a base, porque o 409 do `atualizar`
        # não diz de onde vem o pull.
        andamento.set_integration(self.isIntegration())

    def isIntegration(self):
        """True quando a atividade aberta é a integração do lote na base."""
        return andamento.is_integration_package(self.activityDataModel.getVersioning())

    def pullParent(self):
        """De onde vem o pull da atividade aberta: 'a base' na integração do lote, 'o lote' nas demais."""
        return andamento.pull_parent(self.activityDataModel.getVersioning())

    def getUnsupportedReason(self, data):
        # O motivo de recusar o pacote (dado de produção que não é a base
        # versionada, de um servidor antigo), lido num modelo à parte para não
        # trocar o pacote da atividade aberta.
        candidate = self.dataModelFactory.createDataModel('SapActivityHttp')
        candidate.setData(data)
        return candidate.getUnsupportedReason()

    def refuseUnsupportedActivity(self, data):
        # True quando o pacote foi recusado; o operador vê o motivo, e o
        # plugin segue sem atividade aberta.
        reason = self.getUnsupportedReason(data)
        if not reason:
            return False
        self.showErrorMessageBox(
            self.qgis.getMainWindow(),
            'Atividade não atendida',
            '<p>{0}</p>'.format(reason)
        )
        return True

    def setupActivityDataModelExternally(self, data):
        self.activityDataModel.setData( data ) 
        self.markIntegration()

    def getActivityDataModel(self):
        return self.activityDataModel

    def showErrorMessageBox(self, parent, title, message):
        parent = self.qgis.getMainWindow() if not parent else parent
        errorMessageBox = self.messageFactory.createMessage('ErrorMessageBox')
        errorMessageBox.show(parent, title, message)

    def showQuestionMessageBox(self, parent, title, message):
        parent = self.qgis.getMainWindow() if not parent else parent
        questionMessageBox = self.messageFactory.createMessage('QuestionMessageBox')
        return questionMessageBox.show(parent, title, message)
    
    def showInfoMessageBox(self, parent, title, message):
        parent = self.qgis.getMainWindow() if not parent else parent
        infoMessageBox = self.messageFactory.createMessage('InfoMessageBox')
        infoMessageBox.show(parent, title, message)    
        
    def authUser(self, user, password, server):
        response = self.sapApi.loginUser(
            user, 
            password,
            self.qgis.getVersion(),
            self.qgis.getPluginsVersions()
        )
        return response['success']

    def setServer(self, server):
        self.sapApi.setServer(server)

    def getLoginCredentials(self):
        """(usuário, senha) do último login nesta sessão do QGIS, só em memória
        (`SapHttp._loginCredentials`); (None, None) sem login. A senha não vai
        para o projeto (D6, 4.5.0): o projeto reaberto pede o login de novo."""
        credentials = getattr(self.sapApi, '_loginCredentials', None) or {}
        return credentials.get('user'), credentials.get('password')

    def reAuthUser(self):
        user, password = self.getLoginCredentials()
        server = self.qgis.getSettingsVariable('productiontools:server')
        if not(user and password and server):
            return
        self.authUser(user, password, server)

    def initActivity(self):
        response = self.sapApi.initActivity()
        if not( response['success'] and 'dados' in response and response['dados'] ):
            self.showErrorMessageBox(
                self.qgis.getMainWindow(),
                'Aviso',
                response['message']
            )
            return None
        return response

    def getUserName(self):
        return self.activityDataModel.getUserName()

    def getActivity(self):
        response = self.sapApi.getActivity()
        if 'dados' in response and response['dados']:  
            if self.refuseUnsupportedActivity(response):
                return None
            self.setupActivityDataModel(response)
            #self.activityDataModel.setData(response)
            self.qgis.setProjectVariable(
                'productiontools:activityName', 
                self.activityDataModel.getDescription()
            )
            return self.activityDataModel
        if not self.showQuestionMessageBox(
                self.qgis.getMainWindow(),
                'Atenção',
                '<p>Deseja iniciar a próxima atividade?</p>'
            ):
            return None
        response = self.initActivity()
        if response:
            if self.refuseUnsupportedActivity(response):
                return None
            self.setupActivityDataModel(response)
            #self.activityDataModel.setData(response)
            return self.activityDataModel
        self.showInfoMessageBox(
            self.qgis.getMainWindow(),
            'Aviso',
            '''<p>Não há nenhum trabalho cadastrado para você.
                </p><p>Procure seu chefe de seção.</p>'''
        )
        

    def getCurrentActivity(self):
        response = self.sapApi.getActivity()
        if not( 'dados' in response and response['dados'] ):
            self.showErrorMessageBox(
                self.qgis.getMainWindow(),
                'Aviso',
                response['message']
            )
            return None
        return response

    def endActivity(self, data):
        # Versionado: um 409 com sessao_id abre a tela de conflitos; resolvidos,
        # "Finalizar de novo" chama o finaliza outra vez. Fechar a tela mantém a
        # atividade em execução.
        while True:
            try:
                return self.sapApi.endActivity(data)
            except VersioningConflict as conflict:
                if not self.resolveVersioningConflict(conflict.answer):
                    raise Exception(
                        'A atividade continua em execução: há conflitos de integração a resolver antes de finalizar.'
                    )

    def _versioningClient(self):
        """(cliente do repasse, seção `versionamento` do pacote) da atividade aberta."""
        from SAP_Operador.modules.versionamento import camadas
        from SAP_Operador.modules.versionamento.painel import connection_for
        versioning = self.activityDataModel.getVersioning()
        if not versioning:
            return None, None
        camadas.conectar(self.sapApi.getServer(), self.sapApi.getToken, self.sapApi._reAuth)
        serviceBase = camadas.base(versioning, self.sapApi.getServer())
        return connection_for(serviceBase).client, versioning

    def resolveVersioningConflict(self, answer, parent=None, retryLabel='Finalizar de novo'):
        """Abre a tela de conflitos da sessão do 409; True quando o operador pede para repetir
        (finalizar ou atualizar de novo). A sessão fica lembrada para "Conflitos pendentes"."""
        from SAP_Operador.modules.versionamento.painel import (
            ConflictDialog, ConflictPayload, SessionResolver, session_repository
        )
        payload = ConflictPayload(answer)
        client, versioning = self._versioningClient()
        if not (payload.valid and versioning):
            return False
        repo = session_repository(client, versioning['repo_id'], payload)
        self.lastConflict = {
            'atividade_id': self.activityDataModel.getId(), 'sessao_id': payload.session, 'repo_id': repo
        }
        self.conflictDialog = ConflictDialog(
            parent or self.qgis.getMainWindow(),
            SessionResolver(client, repo, payload.session, versioning['repo_id'], sap=self.sessionRoutes()),
            payload,
            retryLabel
        )
        return self.conflictDialog.exec() == QtWidgets.QDialog.DialogCode.Accepted

    def updateVersionedActivity(self, parent=None):
        """"Atualizar com o lote" ("Atualizar com a base" na integração do lote, decisão do
        chefe da DGEO de 2026-12-07): o pull do lote (ou da base, na integração) no clone
        da atividade (ou no lote), pela rota do SAP (`POST /api/versionamento/atividade/:id/atualizar`).
        O 409 com sessão abre a tela de conflitos; "Atualizar de novo" repete o pedido, e o
        SAP retoma a sessão resolvida. O 409 `operacao_em_andamento` do pull a camada HTTP
        espera sozinha, com a barra de progresso; chega aqui quando o operador para de
        esperar (`avisado`: a barra já avisou) ou quando a operação em andamento é a
        finalização da atividade. Ele e a recusa do serviço (`recusa_versionamento`) são
        aviso: a frase do SAP, com `erro` False e `aviso` True. Devolve {'atualizado',
        'mensagem', 'erro', 'aviso', 'avisado'}."""
        url = '{0}/versionamento/atividade/{1}/atualizar'.format(self.sapApi.getServer(), self.activityDataModel.getId())
        while True:
            try:
                response = self.sapApi.httpPostJson(url=url, postData={})
            except VersioningConflict as conflict:
                if self.resolveVersioningConflict(conflict.answer, parent, 'Atualizar de novo'):
                    continue
                return {
                    'atualizado': False, 'erro': True,
                    'mensagem': 'O clone não foi atualizado: há conflitos com {0} a decidir. '
                                'Use "Conflitos pendentes" para voltar a eles.'.format(self.pullParent())
                }
            except Exception as error:
                if avisoDoVersionamento(error) is not None:
                    return {'atualizado': False, 'erro': False, 'aviso': True, 'mensagem': str(error),
                            'avisado': bool(getattr(error, 'avisado', False))}
                return {'atualizado': False, 'erro': True, 'mensagem': 'O clone não foi atualizado: {0}'.format(error)}
            try:
                dados = (response.json() or {}).get('dados') or {}
            except ValueError:
                dados = {}
            return {
                'atualizado': True, 'erro': False, 'dados': dados,
                'mensagem': ('Lote atualizado com a base; as camadas da integração foram relidas.' if self.isIntegration() else
                             'Clone atualizado com o lote; as camadas da atividade foram relidas.')
            }

    def getStoredConflictSession(self):
        """A sessão com conflito que o SAP guarda no repositório da atividade
        (`versionamento.repositorio.sessao_id`), por
        `GET /api/versionamento/atividade/:id/sessao` (`dados`: {sessao_id, repo_id}
        ou null). None quando a rota não responde (servidor sem ela)."""
        url = '{0}/versionamento/atividade/{1}/sessao'.format(self.sapApi.getServer(), self.activityDataModel.getId())
        try:
            dados = (self.sapApi.httpGet(url=url).json() or {}).get('dados')
        except Exception as error:
            from qgis.core import QgsMessageLog, Qgis
            QgsMessageLog.logMessage(
                'Sessão guardada pelo SAP não lida ({0}); a procura segue pelo clone.'.format(error),
                'SAP Versionamento', Qgis.MessageLevel.Warning
            )
            return None
        return dados if isinstance(dados, dict) and dados.get('sessao_id') else None

    def sessionRoutes(self):
        """As rotas da sessão de conflito da atividade aberta pelo SAP (revisado, posição na
        fila, histórico), para o `SessionResolver`; a rota ausente cai no serviço."""
        sapApi = self.sapApi
        activityId = self.activityDataModel.getId()

        class SessionRoutes:
            def review(self, dataset, dsgId, reviewed, note):
                return sapApi.putSessionItemReview(activityId, dataset, dsgId, reviewed, note)

            def cursor(self, dataset, dsgId):
                return sapApi.putSessionCursor(activityId, dataset, dsgId)

            def decisions(self):
                return sapApi.getSessionDecisions(activityId)

            def items(self, params=None):
                return sapApi.getSessionItems(activityId, params)

        return SessionRoutes()

    def getConflictPreview(self):
        """Prévia de conflitos do finalizar (ensaio do merge, sem sessão)."""
        return self.sapApi.getConflictPreview(self.activityDataModel.getId())

    def getDivergence(self):
        """Quantas feições o lote mudou na área da atividade desde a última atualização."""
        return self.sapApi.getDivergence(self.activityDataModel.getId())

    def getLotId(self):
        """O lote da atividade: `atividade.lote_id` do pacote (ou `versionamento.lote_id`), ou None."""
        dados = (self.activityDataModel.getData() or {}).get('dados') or {}
        versioning = self.activityDataModel.getVersioning() or {}
        for source in (dados.get('atividade') or {}, versioning, dados):
            if source.get('lote_id') not in (None, ''):
                return source.get('lote_id')
        return None

    def getLotPresence(self):
        """UTs do lote com edição não integrada (GeoJSON 4326)."""
        lotId = self.getLotId()
        if lotId is None:
            raise ValueError(
                'O pacote desta atividade não traz o lote (lote_id): a presença no lote precisa do SAP 3.57.0 ou posterior.'
            )
        return self.sapApi.getLotPresence(lotId)

    def openPendingConflicts(self, parent=None):
        """"Conflitos pendentes": reabre a sessão com conflito da atividade (a que o SAP
        guarda, a do último 409 desta sessão do QGIS ou a de pull preparada no clone).
        Resolvida a sessão do pull, "Atualizar com o lote" ("Atualizar com a base" na
        integração do lote) a aplica; a do merge se aplica
        ao finalizar. Devolve {'atualizado', 'mensagem', 'erro'}."""
        from SAP_Operador.modules.versionamento.painel import ConflictDialog, SessionResolver, pending_session
        client, versioning = self._versioningClient()
        if not versioning:
            return {'atualizado': False, 'erro': True, 'mensagem': 'A atividade aberta não é de base versionada.'}
        candidates = []
        stored = self.getStoredConflictSession()
        if stored:
            candidates.append(stored)
        last = getattr(self, 'lastConflict', None)
        if last and last.get('atividade_id') == self.activityDataModel.getId():
            candidates.append(last)
        found = pending_session(client, versioning['repo_id'], candidates)
        if not found:
            return {'atualizado': False, 'erro': False, 'mensagem': 'Nenhuma sessão com conflito pendente nesta atividade.'}
        payload, repo, mode = found
        self.lastConflict = {'atividade_id': self.activityDataModel.getId(), 'sessao_id': payload.session, 'repo_id': repo}
        pull = mode == 'pull'
        self.conflictDialog = ConflictDialog(
            parent or self.qgis.getMainWindow(),
            SessionResolver(client, repo, payload.session, versioning['repo_id'], sap=self.sessionRoutes()),
            payload,
            andamento.pull_button_text(versioning) if pull else None
        )
        accepted = self.conflictDialog.exec() == QtWidgets.QDialog.DialogCode.Accepted
        if accepted and pull:
            return self.updateVersionedActivity(parent)
        return {
            'atualizado': False, 'erro': False,
            'mensagem': ('Decisões gravadas. Use "{0}" para aplicar a atualização.'.format(andamento.pull_button_text(versioning))
                         if pull else
                         'Decisões gravadas. Finalize a atividade para aplicar a integração.')
        }

    def getErrorsTypes(self):
        response = self.sapApi.getErrorsTypes()
        if not( 'dados' in response ):
            return []
        return response['dados']
    
    def showReportErrorDialog(self, callback):
        if self.reportErrorDialog:
            self.reportErrorDialog.close()
        self.reportErrorDialog = self.guiFactory.createReportErrorDialog(
            self,
            self.qgis
        )
        self.reportErrorDialog.loadErrorsTypes(
            self.getErrorsTypes()
        )
        self.reportErrorDialog.reported.connect(callback)
        return self.reportErrorDialog.show()

    #mostrar nova parte apenas quando etapaId 2 e 5
    def showEndActivityDialog(self, withoutCorrection, stepTypeId):
        activeObs = stepTypeId in [2, 4, 5]
        endActivityDialog = self.guiFactory.createEndActivityDialog(self, activeObs, stepTypeId)
        endActivityDialog.setWithoutCorrection(withoutCorrection)
        return endActivityDialog.exec() == QtWidgets.QDialog.DialogCode.Accepted
        
    def reportError(self, errorId, errorDescription, wkt):
        return self.sapApi.reportError(self.activityDataModel.getId(),  errorId, errorDescription, wkt)

    def hasActivityRecord(self):
        # A senha não está no projeto (D6): o registro é o usuário, o servidor e a atividade.
        return (
            self.qgis.getProjectVariable('productiontools:user')
            and
            self.qgis.getSettingsVariable('productiontools:server')
            and
            self.qgis.getProjectVariable('productiontools:activityName')
        )

    def hasValidAuthentication(self):
        user, password = self.getLoginCredentials()
        if not (user and password):
            return False
        return self.authUser(user, password, self.qgis.getSettingsVariable('productiontools:server'))

    def isValidActivity(self):
        response = self.getCurrentActivity()
        if not response:
            return True   
        if self.refuseUnsupportedActivity(response):
            return False
        self.setupActivityDataModel(response)
        return self.qgis.getProjectVariable('productiontools:activityName') == self.activityDataModel.getDescription()

    def incorrectEnding(self, description):
        return self.sapApi.incorrectEnding(description)

    def getRemotePluginsPath(self):
        return self.sapApi.getRemotePluginsPath()

    def getKeywordTypes(self):
        response = self.sapApi.getKeywordTypes()
        if not ('dados' in response):
            return []
        return response['dados']

    def saveEditionMetadata(self, metadados):
        return self.sapApi.saveEditionMetadata(metadados)

    def getEditionJson(self, versaoUuid):
        response = self.sapApi.getEditionJson(versaoUuid)
        if not ('dados' in response):
            return {}
        return response['dados']