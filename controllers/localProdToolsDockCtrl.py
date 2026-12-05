
from collections import OrderedDict

from SAP_Operador.controllers.prodToolsCtrl import ProdToolsCtrl
from qgis import core, gui, utils

from SAP_Operador.modules.versionamento import camadas, campo, sapcampo
from SAP_Operador.modules.versionamento.regras import aplicarRegrasDeFormatacao, estatisticaDeRegras
from SAP_Operador.modules.sap.dataModels.sapActivityLocal import SapActivityLocal


class LocalProdToolsDockCtrl(ProdToolsCtrl):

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
        super(LocalProdToolsDockCtrl, self).__init__(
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

    # "Abrir campo" (4.5.0): o modo campo lê TUDO do GeoPackage de campo, sem
    # PostgreSQL local. O pacote mora na tabela `sap_campo` do arquivo, que o
    # SAP Gerente grava no "Preparar campo", e o SHA-256 do arquivo pronto, em
    # `<arquivo>.sha256` ao lado (contrato em `modules/versionamento/sapcampo.py`).

    def authUser(self, fieldFile):
        # Lê o pacote e confere o arquivo ANTES do painel: SHA-256 (só antes da
        # primeira abertura), `repo_id` do pacote e clone não encerrado. A
        # conferência vem antes do quadro "Controle", que muda os bytes.
        try:
            activityData = sapcampo.ler(fieldFile)['pacote']
        except sapcampo.SapCampoError as e:
            self.showErrorMessageBox(self.qgis.getMainWindow(), 'Aviso', str(e))
            return False
        # Pacote de dado de produção que não é a base versionada: recusado com o
        # motivo, sem painel.
        reason = self.getUnsupportedReason(activityData)
        if reason:
            self.showErrorMessageBox(self.qgis.getMainWindow(), 'Atividade não atendida', reason)
            return False
        candidate = SapActivityLocal()
        candidate.setData(activityData)
        try:
            campo.conferirArquivo(fieldFile, self.getFieldVersioning(fieldFile, candidate.getVersioning()))
        except campo.CampoError as e:
            self.showErrorMessageBox(self.qgis.getMainWindow(), 'Aviso', str(e))
            return False
        return True

    def getFieldVersioning(self, fieldFile, versioning):
        # A seção `versionamento` do pacote com o SHA-256 que `campo.conferirArquivo`
        # confere: o do `<arquivo>.sha256`, ou, sem ele, o da conferência já
        # registrada ao lado do arquivo (nas aberturas seguintes à primeira).
        versioning = dict(versioning or {})
        versioning['sha256'] = sapcampo.lerSha256(fieldFile) or campo.shaConferido(fieldFile, versioning.get('repo_id'))
        return versioning

    def getUnsupportedReason(self, activityData):
        candidate = SapActivityLocal()
        candidate.setData(activityData)
        return candidate.getUnsupportedReason()

    def reload(self):
        #self.prodToolsSettings.checkPluginUpdates()
        if self.productionTools is None:
            return
        self.removeDock()
        # No modo campo o pacote é o da `sap_campo` do arquivo, já lido no
        # loadDockWidget: o painel se refaz com ele, e é o painel do modo local.
        if self.sapActivity is None:
            return
        self.sapActivity = self.sap.getActivity(self.sapActivity.getData())
        self.loadShortcuts()
        self.productionTools = self.guiFactory.makeLocalProductionToolsDock(self, self.productionTools)
        self.qgis.addDockWidget(self.productionTools, side='left')

    def loadDockWidget(self, fieldFile):
        try:
            activityData = sapcampo.ler(fieldFile)['pacote']
        except sapcampo.SapCampoError as e:
            self.showErrorMessageBox(self.qgis.getMainWindow(), 'Aviso', str(e))
            return None
        reason = self.getUnsupportedReason(activityData)
        if reason:
            self.showErrorMessageBox(self.qgis.getMainWindow(), 'Atividade não atendida', reason)
            return None
        # O pacote vem sem segredo (o SAP Gerente tira o login e a senha dele), e
        # o modo campo não tem banco: o que se grava vai para o próprio arquivo.
        self.fieldFile = fieldFile
        self.sapActivity = self.sap.getActivity(activityData)
        self.loadShortcuts()
        #self.loadChangeStyleTool( self.sapActivity.getStylesName() )
        self.productionTools = self.guiFactory.makeLocalProductionToolsDock(self)
        self.qgis.addDockWidget(self.productionTools, side='left')
        #self.prodToolsSettings.checkPluginUpdates()
        return self.productionTools

    # Sem Finalizar no modo campo: o painel local esconde o botão
    # (constructLocalProductionToolsDock), e quem finaliza a atividade de campo
    # é o "Devolver campo" do SAP Gerente (`finalizar_modo_local`, ver
    # modules/versionamento/sapcampo.py).

    def setScaleVariables(self):
        # Como no remoto: sem escala (denominador_escala null no SAP 3.0), as
        # variáveis de projeto não são definidas.
        scaleDenominator = self.sapActivity.getScaleDenominator()
        if scaleDenominator is None:
            return
        self.qgis.setProjectVariable('escala', scaleDenominator, encrypt=False)
        self.qgis.setProjectVariable('productiontools_scale', scaleDenominator, encrypt=False)

    def loadActivityLayers(self):
        self._loadAndConfigureLayers(self.getActivityLayerNames())

    def loadActivityLayersByNames(self, names):
        # Botão "Carregar camadas" do quadro Dados (widgets/activityData.py).
        if len(names) == 0:
            self.showInfoMessageBox(None, 'Aviso', 'Sem camadas a serem carregadas!')
            return
        layerNames = [ l for l in self.getActivityLayerNames() if l in names]
        self._loadAndConfigureLayers(layerNames)

    def getFieldFile(self):
        # O arquivo escolhido no "Abrir campo": o pacote veio dele.
        return getattr(self, 'fieldFile', None)

    def _loadFieldLayers(self, layerNames):
        versioning = self.sapActivity.getVersioning()
        path = self.getFieldFile()
        if path is None:
            self.showInfoMessageBox(None, 'Aviso', 'Sem o GeoPackage de campo, as camadas da atividade não foram carregadas.')
            return None
        try:
            checked = campo.conferirArquivo(path, self.getFieldVersioning(path, versioning))
        except campo.CampoError as e:
            self.showErrorMessageBox(None, 'Aviso', str(e))
            return None
        layers = [ l for l in self.sapActivity.getLayers() if l['nome'] in layerNames ]
        loadedLayerIds, missing = campo.abrirCamadas(path, versioning, layers, checked['repositorio'])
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
        self.fieldGaps = {'missing': missing, 'unfiltered': gaps, 'estado': checked['estado']}
        if missing:
            self.showErrorMessageBox(
                None,
                'Aviso',
                'Camadas não carregadas do GeoPackage de campo: {0}'.format(
                    '; '.join('{0} ({1})'.format(name, reason) for name, reason in missing)
                )
            )
        return loadedLayerIds

    def _loadAndConfigureLayers(self, layerNames):
        # Só a base versionada (4.4.0): o pacote local de outro tipo já é
        # recusado no login, e aqui de novo, sem carregar nada.
        reason = self.sapActivity.getUnsupportedReason()
        if reason:
            self.showErrorMessageBox(None, 'Atividade não atendida', reason)
            return
        self.setScaleVariables()
        loadedLayerIds = self._loadFieldLayers(layerNames)
        if loadedLayerIds is None:
            return

        defaultStyle = self.getActivityStyles()[0] if self.getActivityStyles() else None
        if defaultStyle:
            self.qgis.loadMapLayerStyles(
                loadedLayerIds,
                self.sapActivity.getLayerStyles(),
                defaultStyle
            )
            #self.changeStyleWidget.loadStyles(self.getActivityStyles(), defaultStyle)

        # No campo os domínios vêm do modelo gravado no GeoPackage do clone:
        # campo.abrirCamadas já põe o editor ValueMap dos rótulos.

        assignMeasureColumnToLayers = self.processingFactoryDsgTools.createProcessing('AssignMeasureColumnToLayers', self)
        assignMeasureColumnToLayers.run({'layerIds': loadedLayerIds})

        alias = self.sapActivity.getLayerALiases()
        # Os algoritmos de apelidos e ações do DsgTools acham a camada pela
        # tabela do endereço, que a camada ogr do arquivo não tem: a mesma
        # semântica, com a camada achada por tabelaDaCamada.
        campo.aplicarApelidos(self.qgis.getLayerFromIds(loadedLayerIds), alias)
        campo.aplicarAcoes(self.qgis.getLayerFromIds(loadedLayerIds), self.sapActivity.getLayerActions())
        rules = self.sapActivity.getRules()
        if rules:
            # O algoritmo do DsgTools descarta provedor diferente de postgres.
            aplicarRegrasDeFormatacao(self.qgis.getLayerFromIds(loadedLayerIds), rules[0]['regra'])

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

        self.prodToolsSettings.initSaveTimer()

        # A moldura em EWKT, com o EPSG da unidade de trabalho: o verificador a
        # leva ao SRC da camada antes de comparar (4.5.0).
        self.validateUserOperations.setWorkspaceWkt( self.sapActivity.getWorkUnitGeometry() )
        self.validateUserOperations.setTraceableLayerIds( loadedLayerIds )
        self.validateUserOperations.start()
        self.canvasMonitoring.start()
        self.startMicrocontrole(loadedLayerIds)

        self.loadReviewTool()

        # O LoadThemes do DsgTools casa por uri().schema()/table().
        for theme in self.sapActivity.getThemes():
            self.qgis.loadThemes(theme['definicao_tema'])
        self.sortLayersOnMolduraGroup()

    def getDSGToolsQAWorkflows(self):
        # O quadro Dados do painel pergunta pelos workflows também no modo local.
        return self.sapActivity.getWorkflows()

    def loadDsgToolsworkflowToolbox(self):
        if getattr(self, 'workflowToolbox', None) is not None:
            return
        self.workflowToolbox = self.toolFactoryDsgTools.getTool('WorkflowToolBox', self)
        self.workflowToolbox.run(self.getDSGToolsQAWorkflows())

    def getSapMenus(self):
        menus = self.sapActivity.getMenus()
        # O menu de aquisição do DsgTools acha a camada ogr pelo nome que ele
        # mesmo lê dela (campo.nomeNosMenus): a classe, no DsgTools com o
        # layerIdentity, ou a tabela do arquivo (f_<hash>), no anterior.
        return campo.traduzirMenus(menus, self.qgis.getLoadedVectorLayers())

    def runRuleStatistics(self, routineData):
        # O dsgtools:rulestatistics acha a camada pela tabela do endereço.
        result = estatisticaDeRegras(
            routineData['ruleStatistics'],
            [ l for l in self.qgis.getLoadedVectorLayers() if camadas.ehDeCampo(l) ]
        )
        self.htmlMessageDlg = self.messageFactory.createMessage('RuleMessageDialog')
        self.htmlMessageDlg.show(
            self.qgis.getMainWindow(),
            'Aviso',
            result,
            self.qgis
        )
        return result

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
            if lyr.name() in ("aux_grid_revisao_a", "moldura"):
                idx = 0 if lyr.name() == "aux_grid_revisao_a" else -1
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

    def readProjectCallback(self):
        self.prodToolsSettings.initSaveTimer()
        self.canvasMonitoring.start()

    def createProjectCallback(self):
        self.canvasMonitoring.stop()
        self.stopMicrocontrole()

    def loadReviewTool(self):
        frameQuery = self.sapActivity.getFrameQuery()
        if not self.frameLoaded(frameQuery):
            self.qgis.loadInputData({
                'query': self.sapActivity.getFrameQuery(),
                'epsg': self.sapActivity.getEPSG(),
                'nome': 'moldura',
                'tipo_insumo_id': 100,
                'qml': self.sapActivity.getFrameQml()
            })
        gridLayer = self._loadFieldReviewGrid()
        if gridLayer is None:
            return

        # Check for field existence and build appropriate filter
        fields = [field.name() for field in gridLayer.fields()]
        has_new_fields = 'unidade_trabalho_id' in fields and 'etapa_id' in fields

        if has_new_fields:
            filter_expr = f'unidade_trabalho_id = {self.sapActivity.getWorkUnitId()} AND etapa_id = {self.sapActivity.getStepId()}'
        else:
            # Fall back to old atividade_id filter
            filter_expr = f'atividade_id = {self.sapActivity.getId()}'

        camadas.aplicarFiltro(gridLayer, filter_expr)

        self.moveLayerToGroup(gridLayer.id())

        reviewToolBar = self.toolFactoryDsgTools.getTool('ReviewToolBar', self)
        if gridLayer.featureCount() != 0:
            reviewToolBar.run(gridLayer)
            return

        createReviewGrid = self.processingFactoryDsgTools.createProcessing('CreateReviewGrid', self)
        scaleDenominator = self.sapActivity.getScaleDenominator()
        frameLyr = core.QgsProject.instance().mapLayersByName('moldura')[0]

        # Determine grid size based on scale. Sem escala (denominador_escala null
        # no SAP 3.0), vale a grade das escalas menores que 1:10.000, como no remoto.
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

        # O lançador do CreateReviewGrid pede os três identificadores, como no remoto.
        param.update({
            'related_task_id': self.sapActivity.getId(),
            'unit_work_id': self.sapActivity.getWorkUnitId(),
            'step_id': self.sapActivity.getStepId()
        })

        result = createReviewGrid.run(param)
        outputLayer = result['OUTPUT']
        reviewToolBar.run(gridLayer, outputLayer=outputLayer)

    def _loadFieldReviewGrid(self):
        # A grade de revisão do campo é a classe aux_grid_revisao_a do
        # GeoPackage, quando o clone a tem. A grade nova gravada no arquivo
        # recebe a identidade de cada célula antes de gravar (campo.GuardaDeCampo).
        gridLayer = next(
            (l for l in self.qgis.getLoadedVectorLayers() if camadas.ehDeCampo(l) and camadas.tabelaDaCamada(l)[1] == 'aux_grid_revisao_a'),
            None
        )
        if gridLayer is not None:
            return gridLayer
        versioning = self.sapActivity.getVersioning()
        gridData = next((d for d in versioning.get('datasets') or [] if d.get('nome') == 'aux_grid_revisao_a'), None)
        if gridData is None or not getattr(self, 'fieldFile', None):
            core.QgsMessageLog.logMessage(
                'Lacuna: o GeoPackage de campo não tem aux_grid_revisao_a; a ferramenta de revisão não foi carregada.',
                camadas.LOG_TAG, core.Qgis.MessageLevel.Warning
            )
            return None
        loadedLayerIds, _ = campo.abrirCamadas(
            self.fieldFile, versioning, [{'schema': gridData.get('schema'), 'nome': 'aux_grid_revisao_a'}]
        )
        if not loadedLayerIds:
            return None
        return core.QgsProject.instance().mapLayer(loadedLayerIds[0])

    def moveLayerToGroup(self, loadedLayerId, positionToInsert=0):
        utils.iface.mapCanvas().freeze(True)
        rootNode = core.QgsProject.instance().layerTreeRoot()
        group = rootNode.findGroup('MOLDURA_E_INSUMOS')
        lyrNode = rootNode.findLayer(loadedLayerId)
        myClone = lyrNode.clone()
        group.insertChildNode(positionToInsert, myClone)
        rootNode.removeChildNode(lyrNode)
        utils.iface.mapCanvas().freeze(False)

    def saveControllerInfo(self, user, userID, startTime, endTime):
        # O quadro "Controle" grava na `sap_campo` do GeoPackage de campo (quem
        # executou e quando, em UTC), que o "Devolver campo" do SAP Gerente lê.
        # Gravado, é relido: o que não voltou igual é falha, não "salvo".
        sapcampo.gravarControle(self.getFieldFile(), user, userID, startTime, endTime)
        saved = sapcampo.ler(self.getFieldFile())
        expected = {
            'nome_usuario': str(user or '').strip(),
            'usuario_uuid': str(userID or '').strip().lower(),
            'data_inicio': sapcampo.instante(startTime),
            'data_fim': sapcampo.instante(endTime)
        }
        differ = [column for column, value in expected.items() if saved.get(column) != value]
        if differ:
            raise sapcampo.SapCampoError(
                'O controle não ficou gravado no arquivo de campo (relido diferente em: {0}).'.format(', '.join(differ))
            )

    def getControllerInfo(self):
        # (início e fim em segundos desde 1970, nome e UUID do usuário), como o
        # quadro "Controle" lê.
        saved = sapcampo.ler(self.getFieldFile())
        return (
            sapcampo.segundos(saved.get('data_inicio')),
            sapcampo.segundos(saved.get('data_fim')),
            saved.get('nome_usuario'),
            saved.get('usuario_uuid')
        )

    def startMicrocontrole(self, loadedLayerIds):
        # O microcontrole envia cada lote pela API do SAP (`/microcontrole/feicao`
        # e `/microcontrole/tela`), e o modo campo não tem rede nem login: no
        # campo ele não é coletado nem enviado (sem fila offline), e o operador
        # é avisado uma vez, quando a atividade pede monitoramento.
        self.stopMicrocontrole()
        if not self.sapActivity or not self.sapActivity.getMonitoringTypes():
            return
        text = 'Modo campo: o microcontrole desta atividade não é coletado, porque não há conexão com o SAP.'
        self.microcontroleWarning = text
        core.QgsMessageLog.logMessage(text, camadas.LOG_TAG, core.Qgis.MessageLevel.Warning)
        try:
            utils.iface.messageBar().pushMessage('SAP Operador', text, level=core.Qgis.MessageLevel.Warning, duration=10)
        except Exception:
            pass
