import os, sys

sys.path.append(os.path.abspath(os.path.dirname(__file__)))


from .controllers.loginCtrl import LoginCtrl
from .controllers.remoteProdToolsDockCtrl import RemoteProdToolsDockCtrl
from .controllers.localProdToolsDockCtrl import LocalProdToolsDockCtrl
from .controllers.prodToolsSettingsCtrl import ProdToolsSettingsCtrl

from .modules.sap.controllers.remoteSapCtrl import RemoteSapCtrl
from .modules.sap.controllers.localSapCtrl import LocalSapCtrl
from .modules.qgis.scripts.toggle import toggle
from .modules.pluginUpdater.controllers.updaterCtrl import UpdaterCtrl

from .modules.qgis.qgisApi import QgisApi
from .modules.utils.factories.utilsFactory import UtilsFactory
from .modules.dsgTools.factories.processingQgisFactory import ProcessingQgisFactory
from .modules.dsgTools.factories.toolFactory import ToolFactory
from .config import Config
from .modules import versionamento
from .modules.utils import longPath
from qgis.utils import iface

class Main:

    def __init__(self, iface):    
        super(Main, self).__init__()
        self.plugin_dir = os.path.dirname(__file__)
        self.qgisCtrl = QgisApi()
        self.externalInstance = None
        
        remoteSap = RemoteSapCtrl( self.qgisCtrl )
        self.updaterCtrl = UpdaterCtrl( remoteSap, self.qgisCtrl )
        self.prodToolsSettingsCtrl = ProdToolsSettingsCtrl( 
            self.qgisCtrl,
            self.updaterCtrl 
        )
        self.remoteProdToolsDockCtrl = RemoteProdToolsDockCtrl(
            sap=remoteSap,
            qgis=self.qgisCtrl,
            processingFactoryDsgTools=ProcessingQgisFactory(),
            prodToolsSettings=self.prodToolsSettingsCtrl,
            toolFactoryDsgTools=ToolFactory()
        )
        self.localProdToolsDockCtrl = LocalProdToolsDockCtrl(
            sap=LocalSapCtrl( self.qgisCtrl ),
            qgis=self.qgisCtrl,
            processingFactoryDsgTools=ProcessingQgisFactory(),
            prodToolsSettings=self.prodToolsSettingsCtrl,
            toolFactoryDsgTools=ToolFactory()
        )
        self.loginCtrl = LoginCtrl(
            qgis=self.qgisCtrl,
            remoteProdToolsDockCtrl=self.remoteProdToolsDockCtrl,
            localProdToolsDockCtrl=self.localProdToolsDockCtrl
        )
        self.toggle_buffer_pressed = False
        self.toggle_vertices_pressed = False
        # Pastas do perfil ou de plugins acima de 200 caracteres (aviso de 4.5.0).
        self.longPaths = []
        self.longPathsShown = False
    
    def getPluginIconPath(self):
        return os.path.join(
            os.path.abspath(os.path.join(
                os.path.dirname(__file__)
            )),
            'icons',
            'production.png'
        )
    
    def getToggleBufferIconPath(self):
        return os.path.join(
            os.path.abspath(os.path.join(
                os.path.dirname(__file__)
            )),
            'icons',
            'buffer_toggle.svg'
        )
    def getToggleVerticesIconPath(self):
        return os.path.join(
            os.path.abspath(os.path.join(
                os.path.dirname(__file__)
            )),
            'icons',
            'vertices_toggle.svg'
        )

    def initGui(self):
        # Caminho longo (decisão do chefe da DGEO, 2026-12-05): o DsgTools quebra
        # no qgis-bin.exe com a pasta do perfil ou de plugins funda; o aviso sai
        # ao abrir o QGIS, na barra de mensagens e no log, e de novo no "Entrar".
        self.longPaths = longPath.warnLongPaths(iface)
        self.qgisCtrl.load()
        # Provedor dsgversioning (tipo 4, base versionada), registrado uma vez.
        versionamento.registrar(iface)
        self.prodToolsSettingsCtrl.load()
        self.widget = self.remoteProdToolsDockCtrl.loadChangeStyleWidget()
        self.action = self.qgisCtrl.createAction(
            Config.NAME,
            self.getPluginIconPath(),
            self.startPlugin   
        )
        self.qgisCtrl.addActionToolBar(self.action)
        self.toggle_buffer = self.qgisCtrl.createAction(
            "Desligar Buffer",
            self.getToggleBufferIconPath(),
            self.toggleBuffer
        )
        self.qgisCtrl.addActionToolBar(self.toggle_buffer)
        self.toggle_vertices = self.qgisCtrl.createAction(
            "Desligar Vértices",
            self.getToggleVerticesIconPath(),
            self.toggleVertices
        )
        self.qgisCtrl.addActionToolBar(self.toggle_vertices)
        
        
    def unload(self):
        versionamento.desregistrar()
        self.remoteProdToolsDockCtrl.unload()
        self.localProdToolsDockCtrl.unload()
        self.prodToolsSettingsCtrl.unload()
        self.qgisCtrl.removeActionToolBar(self.action)
        self.qgisCtrl.removeActionToolBar(self.toggle_buffer)
        self.qgisCtrl.removeActionToolBar(self.toggle_vertices)
        self.qgisCtrl.removeWidget(self.widget)
        self.qgisCtrl.unload()
        
    def startPlugin(self, b):
        if self.longPaths and not self.longPathsShown:
            self.longPathsShown = True
            from qgis.PyQt.QtWidgets import QMessageBox
            QMessageBox.warning(
                self.qgisCtrl.getMainWindow(),
                'SAP Operador: caminho longo',
                longPath.warningText(self.longPaths),
                QMessageBox.StandardButton.Ok
            )
        self.loginCtrl.showView()
         
    def toggleBuffer(self):
        toggle("Buffer", self.toggle_buffer_pressed)
        self.toggle_buffer_pressed = not self.toggle_buffer_pressed 

    def toggleVertices(self):
        toggle("Vértices", self.toggle_vertices_pressed)
        self.toggle_vertices_pressed = not self.toggle_vertices_pressed 


    def startPluginExternally(self, activityData, sessao=None):
        """Abre a atividade que outro plugin entrega (o SAP Gerente, em "Abrir
        Atividade do Operador"). Devolve o painel, ou None quando não abriu.

        `sessao`, opcional: {'servidor': str, 'token': função que devolve o
        token do SAP, 'reautenticar': função do novo login, 'somente_leitura':
        bool}. Com ela, as camadas versionadas falam com o SAP pelo servidor e
        pelo token de quem abriu (este plugin pode nem ter login), e com
        `somente_leitura` abrem só para ver: sem edição, acompanhando a geração
        do clone, e sem as ações que gravam. Sem ela, como antes: o login deste
        plugin."""
        # O controlador nasce no __init__, então hoje nunca é None; a checagem
        # antiga guardava só o closedDock e usava o controlador logo depois de
        # qualquer jeito. A guarda agora cobre o método inteiro.
        if self.remoteProdToolsDockCtrl is None:
            return None
        self.remoteProdToolsDockCtrl.closedDock()
        remoteSapCtrl = RemoteSapCtrl( self.qgisCtrl )
        remoteSapCtrl.setupActivityDataModelExternally( activityData )
        productionTools = self.remoteProdToolsDockCtrl.loadDockWidgetExternally(
            remoteSapCtrl.getActivityDataModel(),
            remoteSapCtrl,
            session=sessao
        )
        # Pacote recusado (dado de produção que não é a base versionada) ou
        # sessão sem servidor ou token: o motivo já foi mostrado, e não há painel.
        if not productionTools:
            return None
        widget = productionTools.getActivityWidget('Atividade:')
        if widget:
            widget.hideButtons(True)
        return productionTools
