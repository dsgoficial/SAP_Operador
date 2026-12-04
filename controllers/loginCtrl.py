from SAP_Operador.factories.loginSingleton  import LoginSingleton

class LoginCtrl:
    
    def __init__(self, 
            qgis,
            remoteProdToolsDockCtrl,
            localProdToolsDockCtrl
        ):
        self.qgis = qgis
        self.remoteProdToolsDockCtrl = remoteProdToolsDockCtrl
        self.localProdToolsDockCtrl = localProdToolsDockCtrl
        self.loginView = LoginSingleton.getInstance(controller=self)

    def showView(self):
        self.loginView.exec()

    def getRemoteSettings(self):
        return (
            self.qgis.getSettingsVariable('productiontools:server'),
            self.qgis.getProjectVariable('productiontools:user'),
            # D6 (4.5.0): a senha não vem do projeto; só a do login desta sessão do QGIS.
            self.remoteProdToolsDockCtrl.getRememberedPassword()
        )

    def getLastFieldFile(self):
        return self.qgis.getSettingsVariable('productiontools:campo:arquivo') or ''

    def remoteAuthUser(self, username, password, server):
        self.qgis.setProjectVariable('productiontools:user', username)
        # D6 (4.5.0): a senha nunca vai para o projeto; a de um projeto antigo sai.
        self.qgis.removeProjectVariable('productiontools:password')
        self.qgis.setSettingsVariable('productiontools:server', server)
        # A atualização do plugin é conferida depois do login, no loadDockWidget
        # (o `/plugin_path` do SAP 3.0 exige o token de operador).
        return self.remoteProdToolsDockCtrl.authUser(username, password, server)

    def loadRemoteDockWidget(self):
        self.remoteProdToolsDockCtrl.loadDockWidget()

    # "Abrir campo": o modo campo lê tudo do GeoPackage de campo escolhido.
    def localAuthUser(self, fieldFile):
        accepted = self.localProdToolsDockCtrl.authUser(fieldFile)
        if accepted:
            self.qgis.setSettingsVariable('productiontools:campo:arquivo', fieldFile)
        return accepted

    def loadLocalDockWidget(self, fieldFile):
        self.localProdToolsDockCtrl.loadDockWidget(fieldFile)