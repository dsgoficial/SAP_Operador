from SAP_Operador.modules.sap.controllers.sapCtrl import SapCtrl
from SAP_Operador.modules.sap.factories.sapApiHttpSingleton import SapApiHttpSingleton
from SAP_Operador.modules.sap.factories.dataModelFactory import DataModelFactory
from SAP_Operador.modules.sap.factories.guiFactory import GUIFactory
from SAP_Operador.modules.utils.factories.utilsFactory import UtilsFactory
from SAP_Operador.modules.sap.api.sapHttp import SapHttpError, VersioningConflict, avisoDoVersionamento
from SAP_Operador.modules.sap.dataModels.sapLooseActivity import SapLooseActivity
from SAP_Operador.modules.versionamento import andamento
from SAP_Operador.modules.versionamento import evolucao
from qgis.PyQt import QtCore, uic, QtWidgets
import html

# O 409 com sessão no finaliza e no atualizar, com o painel de conflitos aberto (2026-12-11).
CONFLICTS_IN_PANEL = ('A atividade continua em execução: há conflitos de integração a resolver. Resolva-os no painel '
                      'de conflitos, à direita do mapa; com zero pendente, "Finalizar" no próprio painel conclui a finalização.')
CONFLICTS_IN_PANEL_UPDATE = ('Conflitos a decidir no painel à direita do mapa: com zero pendente, "{0}" no próprio painel '
                             'aplica a atualização.')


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
        # Quem limpa o projeto depois do finaliza concluído pelo painel de conflitos
        # (o controlador do painel de produção põe aqui o `resetProject`); recebe a
        # mensagem do SAP.
        self.afterEndActivity = None
        # "Composto automaticamente" (2026-12-11): as composições do último finaliza
        # concluído, as da sessão de conflito aceita e a janela aberta.
        self.lastFinish = None
        self.acceptedMerged = None
        self.composedDialog = None
        # A subida do modelo do clone no último finaliza concluído (obra "o motor de
        # versionamento versiona o modelo", fase 1: o Finalizar força a revisão antes de
        # integrar), para dizer ao operador de qual revisão para qual.
        self.lastFinishModel = None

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

    def showWarningMessageBox(self, parent, title, message):
        parent = self.qgis.getMainWindow() if not parent else parent
        warningMessageBox = self.messageFactory.createMessage('WarningMessageBox')
        warningMessageBox.show(parent, title, message)
        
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
        response = self.sapApi.nextWork()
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

    def openWork(self, response):
        """O que o painel mostra do trabalho que o SAP mandou (`{ tipo, dados }`): o modelo da
        atividade da base, o cartão da avulsa (SapLooseActivity), ou None no pacote recusado e
        no tile, que se faz no DSGEdit."""
        work = response['dados']
        if work['tipo'] == 'tile':
            self.showInfoMessageBox(
                self.qgis.getMainWindow(),
                'Aviso',
                '<p>Seu trabalho agora é a anotação de tiles do lote <b>{0}</b>.</p>'
                '<p>Ela se faz no DSGEdit: abra o DSGEdit para continuar.</p>'.format(html.escape(str(work['dados']['lote'])))
            )
            return None
        if work['tipo'] == 'avulsa':
            # O pacote da atividade anterior da base deixa de valer.
            self.setupActivityDataModel({})
            return SapLooseActivity(work['dados'])
        package = dict(response, dados=work['dados'])
        if self.refuseUnsupportedActivity(package):
            return None
        self.setupActivityDataModel(package)
        return self.activityDataModel

    def getActivity(self):
        response = self.sapApi.getWork()
        if response.get('dados'):
            activity = self.openWork(response)
            if activity is self.activityDataModel:
                self.qgis.setProjectVariable(
                    'productiontools:activityName', 
                    self.activityDataModel.getDescription()
                )
            return activity
        if not self.showQuestionMessageBox(
                self.qgis.getMainWindow(),
                'Atenção',
                '<p>Deseja iniciar a próxima atividade?</p>'
            ):
            return None
        response = self.initActivity()
        if response:
            return self.openWork(response)
        self.showInfoMessageBox(
            self.qgis.getMainWindow(),
            'Aviso',
            '''<p>Não há nenhum trabalho cadastrado para você.
                </p><p>Procure seu chefe de seção.</p>'''
        )
        

    def pauseLooseActivity(self, activityId, note):
        return SapLooseActivity(self.sapApi.pauseLooseActivity(activityId, note))

    def endLooseActivity(self, activityId, note):
        return SapLooseActivity(self.sapApi.endLooseActivity(activityId, note))

    def rereadLooseActivity(self, activityId):
        """A atividade avulsa como o SAP a tem agora, ou None quando ela não é mais da pessoa."""
        work = self.sapApi.getLooseWork()
        cards = [(work['aberto'] or {}).get('avulsa')] + work['liberadas'] + work['esperando'] + work['finalizadas']
        card = next((c for c in cards if c and c['atividade_id'] == activityId), None)
        return SapLooseActivity(card) if card else None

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
        # Versionado: um 409 com sessao_id abre o painel de conflitos, encaixado à
        # direita do mapa e sem travar o QGIS (decisão do chefe da DGEO de 2026-12-11),
        # e devolve na hora a exceção com `painelDeConflitos` (a tela de finalizar
        # fecha). "Finalizar" no painel, aceito só com zero pendente, chama o finaliza
        # de novo (`finishAfterConflicts`). Fechar o painel mantém a atividade em execução.
        try:
            return self._postFinish(data)
        except SapHttpError as error:
            # A subida do modelo antes de integrar perderia valor de edição não integrada
            # (409 `modelo_com_perda`, resposta P2 do chefe): o operador lê a lista e aceita
            # com motivo, e o finaliza se repete com `aceitar_perda`; sem aceite, nada muda.
            if error.codigo != evolucao.CODIGO_PERDA:
                raise
            motivo = self.askLossAcceptance(error, 'Finalizar', data.get('aceitar_perda'))
            return self.endActivity(evolucao.com_aceite(data, motivo))
        except VersioningConflict as conflict:
            # 4.14.0: a atividade segue em execução, e a permissão do clone já se regravou
            # antes da integração: a camada da classe tirada da subfase trava agora.
            self.showWriteLoss(self.refusalData(conflict), 'atualizar')
            opened = self.resolveVersioningConflict(
                conflict.answer, action='Finalizar', onAccepted=lambda: self.finishAfterConflicts(data)
            )
            if not opened:
                raise Exception(
                    'A atividade continua em execução: há conflitos de integração a resolver antes de finalizar.'
                )
            error = Exception(CONFLICTS_IN_PANEL)
            error.painelDeConflitos = True
            raise error

    def finishAfterConflicts(self, data):
        """"Finalizar" no painel de conflitos, aceito com zero pendente: o finaliza de novo.
        Concluído, chama `afterEndActivity` com a mensagem do SAP (o projeto se limpa como
        depois da tela de finalizar); um novo 409 com sessão abre o painel outra vez; o
        andamento e a recusa do serviço viram aviso, o resto erro, e a atividade segue em
        execução. Devolve a mensagem do SAP, ou None."""
        parent = self.qgis.getMainWindow()
        try:
            message = self.endActivity(data)
        except Exception as error:
            if getattr(error, 'painelDeConflitos', False):
                return None
            aviso = avisoDoVersionamento(error)
            if aviso is not None:
                if aviso:
                    self.showWarningMessageBox(parent, 'Aviso', aviso)
                return None
            self.showErrorMessageBox(parent, 'Erro', str(error))
            return None
        if callable(self.afterEndActivity):
            self.afterEndActivity(message)
            self.showFinishComposed(parent)
            self.showFinishModel(parent)
        elif not self.showFinishComposed(parent):
            # A mensagem já traz a subida do modelo (`_postFinish`).
            self.lastFinishModel = None
            self.showInfoMessageBox(parent, 'Aviso', message or 'Atividade finalizada.')
        return message

    def askLossAcceptance(self, error, action, already=None):
        """O motivo do aceite da perda do 409 `modelo_com_perda` (o diálogo com a lista), ou
        a recusa `model_loss_unaccepted` (aviso: nada mudou) quando o operador não aceita ou
        quando o SAP recusa de novo um pedido que já levava o aceite."""
        from SAP_Operador.modules.versionamento.painel import ask_loss_acceptance
        dados = getattr(error, 'dados', None)
        mudou = False
        if already:
            # O pedido já levava o aceite e o SAP mediu de novo na aplicação (regra 7 da
            # fase 3): com a mesma medida, a recusa é do SAP; com outra (o clone mudou entre
            # a medida e o aceite), o operador lê a medida nova e decide de novo.
            anterior = getattr(self, 'lastLossMeasure', None)
            # A medida inclui a identidade (fase 4): os mesmos valores com outras feições
            # saindo da classe é medida nova.
            if anterior is None or evolucao.medida_para_comparar(anterior) == evolucao.medida_para_comparar(dados):
                raise SapHttpError(str(error), getattr(error, 'status', 409), 'model_loss_unaccepted', dados=dados)
            mudou = True
        self.lastLossMeasure = dados
        motivo = ask_loss_acceptance(self.qgis.getMainWindow(), dados, action, mudou=mudou)
        if not motivo:
            # Nada mudou, com a medida e a saída (regra 4): a atividade segue em execução.
            raise SapHttpError(evolucao.texto_perda_nao_aceita(dados, action), 409, 'model_loss_unaccepted', dados=dados)
        evolucao.corpo_aceite(motivo)
        return motivo

    def _postFinish(self, data):
        """O `POST /distribuicao/finaliza` como o `sapApi.endActivity`, guardando o `dados` da
        resposta: o SAP manda nele as composições automáticas (`compostas`, `contagens`), que
        a janela "Composto automaticamente" mostra depois que o projeto se limpa. A geometria
        de cada composta sai das camadas abertas AGORA, antes da limpeza, para "aproximar"
        valer depois. Devolve a mensagem do SAP."""
        response = self.postShowingSessionWarnings(
            '{0}/distribuicao/finaliza'.format(self.sapApi.getServer()), data, self.qgis.getMainWindow())
        body = response.json() or {}
        self.lastFinish = None
        # O Finalizar força a revisão do modelo do clone antes de integrar (resposta P1):
        # o SAP diz de qual para qual em `dados.modelo` (ou `dados.versionamento.modelo`).
        self.lastFinishModel = evolucao.frase_da_resposta(
            body.get('dados'), quem='clone da atividade', quando='antes de integrar') or None
        message = body['message']
        if self.lastFinishModel:
            message = '{0} {1}'.format(message, self.lastFinishModel) if message else self.lastFinishModel
        # A classe que a ampliação deixou para depois da integração em curso (P12), e a
        # que o merge aplicado dispensou (`ampliacao.dispensadas`, SAP 3.64.0).
        for frase in (evolucao.texto_aguardando_sessao(
                          evolucao.classes_aguardando_sessao_da_resposta(body.get('dados')), quando='finalizar'),
                      evolucao.texto_dispensadas(body.get('dados')),
                      # 4.14.0: a classe que ficou somente leitura antes de integrar (o
                      # projeto se limpa em seguida: só a frase).
                      self.applyWriteLoss(body.get('dados'), 'finalizar', travar=False).get('texto')):
            if frase:
                message = '{0} {1}'.format(message, frase) if message else frase
        # A sessão descartada por superada: decisão a refazer, em destaque.
        self.showSessionWarnings(body.get('dados'))
        try:
            self.lastFinish = self.composedResult(body, origin='Finalizar', attach=True)
            if self.lastFinish:
                self.lastFinish['mensagem'] = message
        except Exception as error:
            from qgis.core import QgsMessageLog, Qgis
            QgsMessageLog.logMessage('Composições do finaliza não lidas ({0}).'.format(error),
                                     'SAP Versionamento', Qgis.MessageLevel.Warning)
        return message

    # A janela "Composto automaticamente" (lacuna 1 da obra de acompanhamento, 2026-12-11) ----

    def keepMerged(self, dialog):
        """Ao aceitar o painel de conflitos: guarda os itens que o serviço compôs sozinho na
        sessão (`merged`, que a lista de decisão não mostra) para a janela de composições do
        pedido que o aceite repete. Roda antes do `onAccepted`."""
        from SAP_Operador.modules.versionamento.conflitos import atividade
        resolver = getattr(dialog, 'resolver', None)
        items = list(getattr(resolver, 'merged', None) or [])
        try:
            sides = resolver.sides() if items else None
            rows = [atividade.merged_row(item, sides, resolver.spec) for item in items]
        except Exception as error:
            from qgis.core import QgsMessageLog, Qgis
            QgsMessageLog.logMessage('Composições da sessão não lidas ({0}).'.format(error),
                                     'SAP Versionamento', Qgis.MessageLevel.Warning)
            rows = []
        self.acceptedMerged = {'atividade_id': self.activityDataModel.getId(), 'linhas': rows}

    def takeMerged(self):
        """As composições da sessão aceita desta atividade (consumidas), ou []."""
        kept = getattr(self, 'acceptedMerged', None)
        self.acceptedMerged = None
        if not kept or kept.get('atividade_id') != self.activityDataModel.getId():
            return []
        return kept.get('linhas') or []

    def composedResult(self, answer, origin='Atualizar', attach=False):
        """{'linhas', 'contagens', 'origem'} das composições de uma resposta de sucesso do SAP
        (`dados.compostas`, ou `dados.versionamento.compostas` no finaliza) com as da sessão
        aceita; None quando não há nenhuma (SAP anterior sem `compostas` e sem itens `merged`)."""
        from SAP_Operador.modules.versionamento.conflitos import atividade
        compositions, counts = atividade.answer_compositions(answer)
        rows = atividade.composed_rows(compositions, self.takeMerged())
        if attach and rows:
            atividade.attach_geometries(rows)
        if not rows:
            return None
        return {'linhas': rows, 'contagens': counts, 'origem': origin}

    def showComposed(self, result, message='', parent=None):
        """Abre a janela "Composto automaticamente" (sem modal) e devolve-a; None sem linhas."""
        if not result or not result.get('linhas'):
            return None
        from SAP_Operador.modules.versionamento.conflitos.atividade import ComposedDialog
        old = getattr(self, 'composedDialog', None)
        if old is not None:
            try:
                old.close()
            except RuntimeError:
                pass
        try:
            from qgis.utils import iface
        except ImportError:
            iface = None
        self.composedDialog = ComposedDialog(
            parent or self.qgis.getMainWindow(), result['linhas'], message, result.get('contagens'),
            self.pullParent(), iface
        )
        self.composedDialog.show()
        return self.composedDialog

    def showFinishComposed(self, parent=None):
        """Depois do finaliza concluído (e do projeto limpo): a janela das composições, quando o
        SAP as mandou. Devolve a janela ou None."""
        result = getattr(self, 'lastFinish', None)
        self.lastFinish = None
        if not result:
            return None
        dialog = self.showComposed(result, result.get('mensagem') or 'Atividade finalizada.', parent)
        if dialog is not None:
            # A janela já diz a subida do modelo (a mensagem a traz).
            self.lastFinishModel = None
        return dialog

    def showFinishModel(self, parent=None):
        """Depois do finaliza concluído: a subida do modelo do clone antes de integrar, quando
        houve e nenhuma janela a disse. Devolve a frase mostrada, ou None."""
        phrase = getattr(self, 'lastFinishModel', None)
        self.lastFinishModel = None
        if not phrase:
            return None
        self.showInfoMessageBox(parent, 'Modelo atualizado', phrase)
        return phrase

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

    def conflictContext(self):
        """O contexto da atividade aberta para o painel de conflitos (id, lote, UT e se é a
        integração do lote), lido do pacote; None quando o pacote não se lê."""
        from SAP_Operador.modules.versionamento.conflitos.atividade import ActivityContext
        try:
            return ActivityContext.from_package(self.activityDataModel.getData())
        except Exception as error:
            from qgis.core import QgsMessageLog, Qgis
            QgsMessageLog.logMessage(
                'Contexto da atividade para o painel de conflitos não lido ({0}).'.format(error),
                'SAP Versionamento', Qgis.MessageLevel.Warning
            )
            return None

    def openConflictPanel(self, client, versioning, repo, payload, parent=None, action=None,
                          onAccepted=None, onRejected=None):
        """Abre o painel de conflitos da sessão, encaixado à direita do mapa, sem esperar.
        `action` é a origem da sessão ('Finalizar' ou 'Atualizar'): o botão final e o aviso
        dizem "Finalizar" ou "Atualizar com o lote" ("com a base" na integração). O
        `onAccepted` roda quando o painel aceita (zero pendente relido no servidor); o
        `onRejected`, quando o operador fecha. Devolve o painel."""
        from SAP_Operador.modules.versionamento.painel import ConflictDialog, SessionResolver
        self.conflictDialog = ConflictDialog(
            parent or self.qgis.getMainWindow(),
            SessionResolver(client, repo, payload.session, versioning['repo_id'], sap=self.sessionRoutes()),
            payload,
            action,
            atividade=self.conflictContext()
        )
        # As composições automáticas da sessão (2026-12-11), guardadas ANTES do `onAccepted`,
        # que repete o pedido: os slots rodam na ordem em que foram ligados.
        self.acceptedMerged = None
        dialog = self.conflictDialog
        dialog.accepted.connect(lambda: self.keepMerged(dialog))
        if callable(onAccepted):
            self.conflictDialog.accepted.connect(onAccepted)
        if callable(onRejected):
            self.conflictDialog.rejected.connect(onRejected)
        self.conflictDialog.open()
        return self.conflictDialog

    def resolveVersioningConflict(self, answer, parent=None, retryLabel=None, action=None,
                                  onAccepted=None, onRejected=None):
        """Abre o painel de conflitos da sessão do 409 (sem esperar); devolve o painel, ou
        False quando o 409 não traz sessão ou a atividade não é versionada. A sessão fica
        lembrada para "Conflitos pendentes". `retryLabel` é o nome antigo da origem
        ("Finalizar de novo", "Atualizar de novo"), aceito no lugar de `action`."""
        from SAP_Operador.modules.versionamento.painel import ConflictPayload, session_repository
        payload = ConflictPayload(answer)
        client, versioning = self._versioningClient()
        if not (payload.valid and versioning):
            return False
        repo = session_repository(client, versioning['repo_id'], payload)
        self.lastConflict = {
            'atividade_id': self.activityDataModel.getId(), 'sessao_id': payload.session, 'repo_id': repo
        }
        return self.openConflictPanel(
            client, versioning, repo, payload, parent, action or retryLabel or 'Finalizar', onAccepted, onRejected
        )

    def updateVersionedActivity(self, parent=None, onSettled=None, aceitarPerda=None):
        """"Atualizar com o lote" ("Atualizar com a base" na integração do lote, decisão do
        chefe da DGEO de 2026-12-07): o pull do lote (ou da base, na integração) no clone
        da atividade (ou no lote), pela rota do SAP (`POST /api/versionamento/atividade/:id/atualizar`).
        O 409 com sessão abre o painel de conflitos sem esperar (2026-12-11) e devolve na hora
        `emConflito`; "Atualizar com o lote" no painel, com zero pendente, repete o pedido (o
        SAP retoma a sessão resolvida) e entrega a resposta a `onSettled`; fechar o painel
        entrega a `onSettled` o aviso de "Conflitos pendentes". O 409 `operacao_em_andamento` do pull a camada HTTP
        espera sozinha, com a barra de progresso; chega aqui quando o operador para de
        esperar (`avisado`: a barra já avisou) ou quando a operação em andamento é a
        finalização da atividade. Ele e a recusa do serviço (`recusa_versionamento`) são
        aviso: a frase do SAP, com `erro` False e `aviso` True. O Atualizar também sobe a
        revisão do modelo do clone (obra "o motor de versionamento versiona o modelo", fase 1,
        resposta P1): a frase de qual revisão para qual vai em `modeloFrase`; o 409
        `modelo_com_perda` abre o diálogo da perda e, aceita com motivo, repete o pedido com
        `aceitar_perda` (`aceitarPerda`). Devolve {'atualizado', 'mensagem', 'erro', 'aviso',
        'avisado', 'modeloFrase'}."""
        url = '{0}/versionamento/atividade/{1}/atualizar'.format(self.sapApi.getServer(), self.activityDataModel.getId())
        # As classes do clone antes do pedido: a que aparece depois chegou pela
        # ampliação do clone (P12, fase 2), mesmo sem o SAP dizer.
        antes = self.cloneDatasets()
        while True:
            try:
                response = self.postShowingSessionWarnings(url, evolucao.com_aceite({}, aceitarPerda), parent)
            except VersioningConflict as conflict:
                # 4.14.0: a permissão do clone se regrava antes do pull; o conflito não a desfaz.
                self.showWriteLoss(self.refusalData(conflict), 'atualizar', parent)
                pending = {
                    'atualizado': False, 'erro': True,
                    'mensagem': 'O clone não foi atualizado: há conflitos com {0} a decidir. '
                                'Use "Conflitos pendentes" para voltar a eles.'.format(self.pullParent())
                }
                opened = self.resolveVersioningConflict(
                    conflict.answer, parent, action='Atualizar',
                    onAccepted=lambda: self._settled(self.updateVersionedActivity(parent, onSettled), onSettled),
                    onRejected=lambda: self._settled(pending, onSettled)
                )
                if not opened:
                    return pending
                return {
                    'atualizado': False, 'erro': False, 'aviso': True, 'emConflito': True,
                    'mensagem': CONFLICTS_IN_PANEL_UPDATE.format(andamento.pull_button_text(self.activityDataModel.getVersioning()))
                }
            except Exception as error:
                if getattr(error, 'codigo', None) == evolucao.CODIGO_PERDA:
                    try:
                        motivo = self.askLossAcceptance(error, 'Atualizar', aceitarPerda)
                    except Exception as refusal:
                        return {'atualizado': False, 'erro': False, 'aviso': True, 'mensagem': str(refusal)}
                    return self.updateVersionedActivity(parent, onSettled, motivo)
                if avisoDoVersionamento(error) is not None:
                    return {'atualizado': False, 'erro': False, 'aviso': True, 'mensagem': str(error),
                            'avisado': bool(getattr(error, 'avisado', False))}
                return {'atualizado': False, 'erro': True, 'mensagem': 'O clone não foi atualizado: {0}'.format(error)}
            try:
                dados = (response.json() or {}).get('dados') or {}
            except ValueError:
                dados = {}
            # A sessão descartada ou religada pelo SAP: decisão do operador a refazer,
            # em destaque, antes de qualquer outra frase.
            self.showSessionWarnings(dados, parent)
            # A integração da atividade aberta no lote (SAP 3.64.0): nada se puxou.
            aberta = evolucao.sessao_aberta_da_resposta(dados)
            if aberta:
                return self.openMergeAnswer(dados, aberta, parent, onSettled)
            answer = {
                'atualizado': True, 'erro': False, 'dados': dados,
                'mensagem': ('Lote atualizado com a base; as camadas da integração foram relidas.' if self.isIntegration() else
                             'Clone atualizado com o lote; as camadas da atividade foram relidas.'),
                'modeloFrase': evolucao.frase_da_resposta(
                    dados, quem='lote' if self.isIntegration() else 'clone da atividade')
            }
            if answer['modeloFrase']:
                answer['mensagem'] = '{0} {1}'.format(answer['mensagem'], answer['modeloFrase'])
            # Fase 2 (classe acrescentada, P12): a classe que chegou ao clone relê o pacote,
            # para "Carregar camadas", os estilos e os menus seguirem o que o gerente
            # configurou, e a frase diz o que chegou e o que ainda espera.
            situacao = self.classesSituation(dados, antes)
            classes = evolucao.texto_situacao_classes(situacao)
            if classes:
                answer['mensagem'] = '{0} {1}'.format(answer['mensagem'], classes)
            answer['classesRecebidas'] = list(situacao.get('chegaram') or [])
            # 4.13.0 (fase 4): a classe renomeada, retirada, dividida ou fundida relê o
            # pacote, para as camadas, os estilos e os menus seguirem o que o SAP renomeou.
            mexidas = evolucao.destinos_de_classe(evolucao.modelo_da_resposta(dados) or {})
            if mexidas:
                self.refreshActivityPackage()
            # O pacote do SAP 3.66.0 diz as classes da atividade que a base tirou do modelo
            # (`classes_retiradas`) e o que se faz quando nenhuma segue (`o_que_fazer_...`).
            try:
                pacote = self.activityDataModel.getVersioning() or {}
            except Exception:
                pacote = {}
            mexidas = dict(evolucao.destinos_de_classe({'classes_retiradas': pacote.get('classes_retiradas')}), **mexidas)
            if mexidas:
                answer['classesMexidas'] = mexidas
            if pacote.get('o_que_fazer_classe_retirada') and mexidas:
                answer['mensagem'] = '{0} {1}'.format(answer['mensagem'], pacote['o_que_fazer_classe_retirada'])
            # 4.14.0 (linha de produção editável, SAP 3.67.0): a classe que o gerente tirou
            # da subfase ficou somente leitura no clone; a camada aberta dela sai do modo de
            # edição e trava, e a mensagem diz quais e por quê.
            escrita = self.applyWriteLoss(dados, 'atualizar')
            if escrita.get('texto'):
                answer['mensagem'] = '{0} {1}'.format(answer['mensagem'], escrita['texto'])
            if escrita.get('permissoes') is not None:
                answer['permissoes'] = escrita
            # "Composto automaticamente" (2026-12-11): o que o serviço compôs sem conflito,
            # do SAP (`dados.compostas`) e da sessão aceita; sem nenhuma, a mensagem de sempre.
            # `compostasMostradas` diz a quem recebe a resposta que a janela já a disse.
            try:
                result = self.composedResult({'dados': dados}, origin='Atualizar')
                if self.showComposed(result, answer['mensagem'], parent) is not None:
                    answer['compostasMostradas'] = True
            except Exception as error:
                from qgis.core import QgsMessageLog, Qgis
                QgsMessageLog.logMessage('Janela das composições não aberta ({0}).'.format(error),
                                         'SAP Versionamento', Qgis.MessageLevel.Warning)
            return answer

    def openMergeAnswer(self, dados, aberta, parent=None, onSettled=None):
        """O Atualizar com a sessão de merge da atividade aberta no lote (SAP 3.64.0): o SAP
        não puxou, não subiu o modelo nem ampliou o clone, porque o pull reabriria o mesmo
        conflito. A resposta é aviso, nunca "atualizado": a frase do SAP diz que o caminho é o
        Finalizar; as classes que esperam não chegam a este clone. Com a sessão ainda sem
        decisão, o painel de conflitos abre nela, que mora no LOTE (`sessao_aberta.repo_id`),
        e o painel aceito diz para finalizar."""
        partes = [evolucao.texto_sessao_aberta(aberta),
                  evolucao.texto_aguardando_sessao(evolucao.classes_aguardando_sessao_da_resposta(dados), merge=True)]
        answer = {'atualizado': False, 'erro': False, 'aviso': True, 'dados': dados, 'sessaoAberta': aberta}
        if not aberta.get('decidida'):
            decidido = {'atualizado': False, 'erro': False,
                        'mensagem': 'Decisões gravadas. Finalize a atividade para aplicar a integração.'}
            try:
                opened = self.resolveVersioningConflict(
                    {'dados': {'sessao_id': aberta.get('sessao_id'), 'repo_id': aberta.get('repo_id')}}, parent,
                    action='Finalizar', onAccepted=lambda: self._settled(decidido, onSettled))
            except Exception as error:
                from qgis.core import QgsMessageLog, Qgis
                QgsMessageLog.logMessage('Painel de conflitos da sessão aberta no lote não abriu ({0}).'.format(error),
                                         'SAP Versionamento', Qgis.MessageLevel.Warning)
                opened = False
            if opened:
                answer['emConflito'] = True
                partes.append('A sessão está no painel de conflitos, à direita do mapa: decida os conflitos e clique em '
                              'Finalizar.')
        answer['mensagem'] = ' '.join(p for p in partes if p)
        return answer

    @staticmethod
    def refusalData(error):
        """Os `dados` de uma recusa do SAP: o do 409 com sessão (`VersioningConflict`, o
        corpo inteiro em `answer`) ou o da `SapHttpError`. {} sem nenhum."""
        answer = getattr(error, 'answer', None)
        if isinstance(answer, dict):
            return answer.get('dados') if isinstance(answer.get('dados'), dict) else answer
        dados = getattr(error, 'dados', None)
        return dados if isinstance(dados, dict) else {}

    def postShowingSessionWarnings(self, url, data, parent=None):
        """O POST do Atualizar e do Finalizar. O aviso de decidir de novo (`avisos_sessao`)
        também vem no 409 do mesmo pedido, quando o pull que segue o descarte reabre o
        conflito (SAP 3.64.0, `comAvisosDaSessao`): a caixa sai antes do painel de conflitos
        que a recusa abre."""
        try:
            return self.sapApi.httpPostJson(url=url, postData=data)
        except Exception as error:
            self.showSessionWarnings(self.refusalData(error), parent)
            raise

    def showSessionWarnings(self, dados, parent=None):
        """Mostra em destaque (caixa de aviso própria) as sessões que o SAP descartou ou
        religou (`avisos_sessao` e os `avisos` da `sessao_aberta`): a decisão gravada nelas
        pode precisar ser refeita. Devolve o texto mostrado, ou ''."""
        texto = evolucao.texto_avisos_sessao(evolucao.avisos_sessao_da_resposta(dados))
        if texto:
            self.showWarningMessageBox(parent or self.qgis.getMainWindow(), evolucao.TITULO_AVISOS_SESSAO, texto)
        return texto

    def refreshActivityPackage(self):
        """Relê o pacote da atividade aberta (`/distribuicao/verifica`) sem refazer o painel:
        as camadas da subfase, os estilos e os menus que o gerente configurou depois do
        início passam a valer em "Carregar camadas". Só quando o SAP devolve a MESMA
        atividade; devolve True quando releu."""
        try:
            current = self.activityDataModel.getId()
            response = self.sapApi.getActivity()
            data = (response or {}).get('dados') or {}
            if not data or str((data.get('atividade') or {}).get('id')) != str(current):
                return False
            self.setupActivityDataModel(response)
            return True
        except Exception as error:
            from qgis.core import QgsMessageLog, Qgis
            QgsMessageLog.logMessage('Pacote da atividade não relido depois da subida do modelo ({0}).'.format(error),
                                     'SAP Versionamento', Qgis.MessageLevel.Warning)
            return False

    def classesSituation(self, dados, antes):
        """A situação das classes novas depois do Atualizar (`evolucao.situacao_classes`):
        as que chegaram ao clone (a lista do SAP, ou os datasets que apareceram), as
        cadastradas que esperam o lote e as que não são camada da subfase. Relê o pacote
        quando há classe a dizer; {} sem nada."""
        modelo = evolucao.modelo_da_resposta(dados) or {}
        novas = evolucao.classes_novas(modelo.get('relatorio'))
        recebidas = evolucao.classes_recebidas_da_resposta(dados)
        aReceber = evolucao.classes_aguardando_da_resposta(dados)
        # A ampliação que esperou a integração em curso terminar (3.64.0, `aguardando_sessao`).
        aSessao = evolucao.classes_aguardando_sessao_da_resposta(dados)
        depois = self.cloneDatasets() if antes is not None or novas or recebidas or aReceber else None
        apareceram = antes is not None and depois is not None and any(
            not evolucao._no_clone(str(nome), antes) for nome in depois)
        if not (novas or recebidas or aReceber or apareceram):
            return {'esperam_sessao': aSessao} if aSessao else {}
        self.refreshActivityPackage()
        try:
            camadas = self.activityDataModel.getLayers()
        except Exception:
            camadas = []
        return evolucao.situacao_classes(novas, camadas, antes, depois, recebidas, aReceber, aSessao)

    def applyWriteLoss(self, dados, quando='atualizar', travar=True):
        """4.14.0 (linha de produção editável, SAP 3.67.0): o `permissoes` da resposta do
        Atualizar ou do Finalizar. Com `mudou`, relê o pacote (a camada tirada sai de
        "Carregar camadas", e a posta de volta entra); com `travar`, as camadas abertas do
        clone cuja classe perdeu a escrita saem do modo de edição e travam (a com edição não
        salva fica com ela até o operador decidir), e a travada antes cuja classe voltou à
        subfase se libera (`painel.apply_write_loss`). Devolve {'permissoes', 'classes',
        'travadas', 'pendentes', 'liberadas', 'texto'}; {} quando o SAP não manda a chave."""
        permissoes = evolucao.permissoes_da_resposta(dados)
        if permissoes is None:
            return {}
        classes = evolucao.classes_sem_escrita(permissoes)
        # O ESTADO, não só a mudança (SAP 3.67.0): trava também a classe que ficou sem
        # escrita num pedido cuja resposta se perdeu; a já travada não se relata de novo.
        atuais = evolucao.classes_sem_escrita_atual(permissoes)
        perdidas = classes + [c for c in atuais if not evolucao.classe_da_lista(c, classes)]
        relato = {'travadas': [], 'pendentes': [], 'liberadas': []}
        if travar:
            if permissoes.get('mudou'):
                self.refreshActivityPackage()
            try:
                from SAP_Operador.modules.versionamento import camadas, painel
                versionamento = self.activityDataModel.getVersioning() or {}
                pacote = self.activityDataModel.getLayers() if permissoes.get('mudou') else None
                layers = painel.repo_layers(camadas.base(versionamento, self.sapApi.getServer()), versionamento.get('repo_id'))
                relato = painel.apply_write_loss(layers, perdidas, pacote)
            except Exception as error:
                from qgis.core import QgsMessageLog, Qgis
                QgsMessageLog.logMessage('Camadas sem escrita não travadas ({0}).'.format(error),
                                         'SAP Versionamento', Qgis.MessageLevel.Warning)
        if not classes and (relato['travadas'] or relato['pendentes']):
            classes = atuais
        texto = evolucao.texto_somente_leitura(classes, relato['travadas'], relato['pendentes'], relato['liberadas'],
                                               permissoes.get('aviso'), quando)
        return dict(relato, permissoes=permissoes, classes=classes, texto=texto)

    def showWriteLoss(self, dados, quando='atualizar', parent=None):
        """O `permissoes` que vem no 409 com sessão do Atualizar ou do Finalizar (a atividade
        segue em execução, e o clone já ficou com a permissão da etapa): trava as camadas e
        diz numa caixa de aviso própria. Devolve o texto mostrado, ou ''."""
        texto = self.applyWriteLoss(dados, quando).get('texto') or ''
        if texto:
            self.showWarningMessageBox(parent or self.qgis.getMainWindow(), 'Camadas somente leitura', texto)
        return texto

    def cloneDatasets(self):
        """Os datasets do clone da atividade (`GET /repos/{repo}/datasets` pelo repasse, pela
        conexão que as camadas abriram), ou None sem leitura."""
        try:
            from SAP_Operador.modules.versionamento import camadas, provider as versioning
            versionamento = self.activityDataModel.getVersioning() or {}
            connection = versioning.connection_for(camadas.base(versionamento, self.sapApi.getServer()))
            if connection is None or not versionamento.get('repo_id'):
                return None
            answer = connection.client.request('/repos/{0}/datasets'.format(versionamento['repo_id']))
            return [d.get('name') for d in (answer or {}).get('datasets') or [] if isinstance(d, dict)]
        except Exception as error:
            from qgis.core import QgsMessageLog, Qgis
            QgsMessageLog.logMessage('Classes do clone não lidas ({0}).'.format(error), 'SAP Versionamento', Qgis.MessageLevel.Warning)
            return None

    def getVersioningContext(self):
        """O `versionamento.contexto` do pacote da atividade aberta (4.15.0, SAP 3.68.0): o
        clone do LOTE, que o operador vê somente leitura. None sem contexto."""
        versioning = self.activityDataModel.getVersioning() or {}
        contexto = versioning.get('contexto')
        return contexto if isinstance(contexto, dict) and contexto.get('repo_id') else None

    def getScopeExceptions(self):
        """As exceções de escopo da atividade aberta (`GET .../excecao_escopo`), ou None quando
        a rota não responde (SAP anterior à 3.68.0, ou fora do ar): quem chama segue sem elas."""
        try:
            return self.sapApi.getScopeExceptions(self.activityDataModel.getId())
        except Exception as error:
            from qgis.core import QgsMessageLog, Qgis
            QgsMessageLog.logMessage('Exceções de escopo da atividade não lidas ({0}).'.format(error),
                                     'SAP Versionamento', Qgis.MessageLevel.Info)
            return None

    def releaseScopeException(self, classe, justificativa):
        """"Liberar camada": a exceção de escopo da classe na atividade aberta, com a
        justificativa (`POST /api/versionamento/atividade/:id/excecao_escopo`). Devolve
        {'liberada', 'registrada', 'erro', 'aviso', 'mensagem', 'dados'}; a recusa do SAP (a
        atividade em campo, só para ver, a classe já liberada, a justificativa curta) vem com
        a frase dele.

        `registrada` (sem `liberada`): o SAP gravou a exceção e só a entrega da classe ao clone
        da atividade ficou para depois. É o 409 `operacao_em_andamento` (a ampliação passou do
        teto e segue no serviço, `excecao_escopo.js`, depois do INSERT) e o erro cujo `dados`
        traz `excecao` (a ampliação falhou). A camada abre no "Atualizar com o lote" seguinte."""
        try:
            dados = self.sapApi.postScopeException(self.activityDataModel.getId(), classe, justificativa)
        except Exception as error:
            recusa = self.refusalData(error)
            if self.scopeExceptionRecorded(error, recusa):
                return {'liberada': False, 'registrada': True, 'erro': False, 'aviso': True, 'dados': recusa,
                        'mensagem': ('A liberação da classe {0} foi registrada no SAP, mas a classe ainda não chegou ao '
                                     'clone da atividade (resposta do SAP: {1}). A camada abre editável no próximo '
                                     '"Atualizar com o lote".').format(classe, error)}
            if not isinstance(error, SapHttpError):
                return {'liberada': False, 'erro': True, 'aviso': False,
                        'mensagem': 'A camada não foi liberada: {0}'.format(error), 'dados': recusa}
            mensagem = 'A camada não foi liberada: {0}'.format(error)
            if error.status == 404:
                # A rota ausente (SAP anterior) responde 404 como a atividade não encontrada.
                mensagem += ' A liberação de camada pede o SAP 3.68.0 ou posterior.'
            return {'liberada': False, 'erro': error.status not in (409,), 'aviso': error.status == 409,
                    'mensagem': mensagem, 'dados': recusa}
        return {'liberada': True, 'erro': False, 'aviso': False, 'mensagem': '',
                'dados': dados if isinstance(dados, dict) else {}}

    @staticmethod
    def scopeExceptionRecorded(error, dados=None):
        """True quando a falha do `POST .../excecao_escopo` veio depois de o SAP gravar a
        exceção: o 409 `operacao_em_andamento` (só a ampliação o lança, depois do INSERT) ou o
        erro com `dados.excecao` (a ampliação falhou e o SAP diz a linha gravada)."""
        if getattr(error, 'codigo', None) == andamento.IN_PROGRESS:
            return True
        dados = dados if isinstance(dados, dict) else RemoteSapCtrl.refusalData(error)
        return isinstance(dados, dict) and isinstance(dados.get('excecao'), dict)

    @staticmethod
    def _settled(answer, onSettled):
        if callable(onSettled):
            onSettled(answer)
        return answer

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

    def openPendingConflicts(self, parent=None, onSettled=None, onFinish=None):
        """"Conflitos pendentes": reabre a sessão com conflito da atividade (a que o SAP
        guarda, a do último 409 desta sessão do QGIS ou a de pull preparada no clone), no
        painel encaixado, sem esperar. A origem da sessão sai do modo dela, que é exato: o
        pull só nasce do "Atualizar" e o merge só do "Finalizar". Na do pull, "Atualizar com
        o lote" ("com a base" na integração do lote) no painel, com zero pendente, repete o
        pedido e entrega a resposta a `onSettled`; na do merge, "Finalizar" no painel chama
        `onFinish` (o fluxo inteiro do Finalizar, com as verificações) ou, sem ele, diz para
        finalizar. Devolve na hora {'atualizado', 'mensagem', 'erro'}."""
        from SAP_Operador.modules.versionamento.painel import pending_session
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
        if pull:
            def accepted():
                self._settled(self.updateVersionedActivity(parent, onSettled), onSettled)
        else:
            def accepted():
                if callable(onFinish):
                    return onFinish()
                return self._settled({'atualizado': False, 'erro': False,
                                      'mensagem': 'Decisões gravadas. Finalize a atividade para aplicar a integração.'}, onSettled)
        action = 'Atualizar' if pull else 'Finalizar'
        self.openConflictPanel(client, versioning, repo, payload, parent, action, accepted)
        name = andamento.pull_button_text(versioning) if pull else 'Finalizar'
        return {
            'atualizado': False, 'erro': False,
            'mensagem': 'Sessão com conflito aberta no painel à direita do mapa: com zero pendente, '
                        '"{0}" no próprio painel {1}.'.format(name, 'aplica a atualização' if pull else 'finaliza a atividade')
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