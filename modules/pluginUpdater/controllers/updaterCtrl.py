from modules.pluginUpdater.factories.updaterFactory import UpdaterFactory
from modules.pluginUpdater.factories.guiFactory import GuiFactory
from modules.qgis.qgisApi import QgisApi
import json
import os
import subprocess
import platform
import shutil
from qgis.PyQt import QtCore, uic, QtWidgets

class UpdaterCtrl:
    
    def __init__(self, 
            sap,
            qgis=None,
            updaterFactory=None,
            guiFactory=None,
            time=None,
        ):
        self.sap = sap
        self.qgis = QgisApi() if qgis is None else qgis
        self.updaterFactory = UpdaterFactory() if updaterFactory is None else updaterFactory
        self.guiFactory = GuiFactory() if guiFactory is None else guiFactory
        self.menuBar = None
        self.messageDialog = None
        self.updater = self.getUpdater()
        # Projeto reaberto: a conferência espera o readProjectCallback do
        # controller de produção refazer o login (o `/plugin_path` do SAP 3.0
        # exige o token de operador), por isso vai para depois do evento.
        self.qgis.on('ReadProject', self.checkUpdatesAfterEvent)
        self.time = QtCore.QTimer() if time is None else time
        self.time.setSingleShot(True)
        self.time.timeout.connect(self.update)

    def getUpdater(self):
        if platform.system().lower() == 'windows':
            return self.updaterFactory.create('WindowsUpdater', self.qgis)
        if platform.system().lower() == 'linux':
            return self.updaterFactory.create('LinuxUpdater', self.qgis)

    def openMessageDialog(self):
        if self.messageDialog:
            self.messageDialog.close()
        self.messageDialog = self.guiFactory.create('MessageDialog', self)
        self.messageDialog.show()

    def update(self):
        self.updater.update()
        if self.messageDialog:
            self.messageDialog.close()
        self.qgis.closeQgis()

    def checkUpdatesAfterEvent(self):
        QtCore.QTimer.singleShot(0, self.checkUpdates)

    def hasToken(self):
        sapApi = getattr(self.sap, 'sapApi', None)
        return bool(sapApi is not None and sapApi.getToken())

    def checkUpdates(self):
        # O `/plugin_path` do SAP 3.0 é rota de operador: sem login ela dá 401,
        # e a conferência antes do login nunca achava atualização. Sem token,
        # nada vai ao servidor; quem chama depois do login confere de fato.
        if not self.hasToken():
            return False
        try:
            remotePluginPath = self.getRemotePluginPath()
            if not remotePluginPath:
                return False
            self.updater.setRepositoryPluginsPath(remotePluginPath)
            updates = self.updater.checkUpdates()
            if not updates:
                return False
            self.openMessageDialog()
            self.time.start(1000*10)
            return True
        except Exception as e:
            # Falha da conferência não impede trabalhar, mas fica no log.
            from qgis.core import QgsMessageLog, Qgis
            QgsMessageLog.logMessage(
                'Conferência de atualização do plugin falhou: {0}'.format(e),
                'SAP Operador',
                Qgis.MessageLevel.Warning
            )
            return False

    def getRemotePluginPath(self):
        res = self.sap.getRemotePluginsPath()
        if 'dados' in res and 'path' in res['dados'] and res['dados']['path']:
            return res['dados']['path']
        return None
