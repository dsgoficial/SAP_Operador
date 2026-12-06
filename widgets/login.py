# -*- coding: utf-8 -*-
import os, sys
from qgis.PyQt import QtCore, uic, QtWidgets
from qgis import gui
from SAP_Operador.config import Config
from SAP_Operador.modules.sap.interfaces.ILogin  import ILogin
from SAP_Operador.modules.utils.factories.utilsFactory import UtilsFactory
from SAP_Operador.modules.sap.api.sapHttp import avisoDoVersionamento

class Login(QtWidgets.QDialog, ILogin):

    def __init__(
            self, 
            controller,
            messageFactory=None,
        ):
        super(Login, self).__init__()
        uic.loadUi(self.getLoginDialogUiPath(), self)
        self.setWindowTitle(Config.NAME)
        self.version_text.setText("<b>versão: {}</b>".format(Config.VERSION))
        self.controller = controller
        self.messageFactory = UtilsFactory().createMessageFactory() if messageFactory is None else messageFactory
        self.currentFrame = None
        self.loadLoginFrame(
            self.getCurrentLoginMode()
        )

    def setController(self, controller):
        self.controller = controller

    def getController(self):
        return self.controller

    def showErrorMessageBox(self, title, message):
        errorMessageBox = self.messageFactory.createMessage('ErrorMessageBox')
        errorMessageBox.show(self, title, message)

    def showWarningMessageBox(self, title, message):
        self.messageFactory.createMessage('WarningMessageBox').show(self, title, message)

    def getLoginDialogUiPath(self):
        return os.path.join(
            os.path.abspath(os.path.dirname(__file__)),
            '..',
            'uis',
            'login.ui'
        )

    def getRemoteLoginFrameUiPath(self):
        return os.path.join(
            os.path.abspath(os.path.dirname(__file__)),
            '..',
            'uis',
            'remoteLoginFrame.ui'
        )

    def getLocalLoginFrameUiPath(self):
        return os.path.join(
            os.path.abspath(os.path.dirname(__file__)),
            '..',
            'uis',
            'localLoginFrame.ui'
        )

    def loadLoginFrame(self, frameType):
        frameTypes = {
            0: self.loadRemoteLoginFrame(),
            1: self.loadLocalLoginFrame()
        }
        frame = frameTypes[frameType]
        self.cleanLoginFrame()
        self.setCurrentLoginFrame(frame)
        self.loginFrameWidget.layout().addWidget(frame)

    def loadLocalLoginFrame(self):
        # "Abrir campo": o GeoPackage de campo que o SAP Gerente preparou (o
        # pacote mora na tabela `sap_campo` dele). Sem banco local.
        frame = uic.loadUi(self.getLocalLoginFrameUiPath())
        frame.fieldFileFw = gui.QgsFileWidget(frame)
        frame.fieldFileFw.setStorageMode(gui.QgsFileWidget.StorageMode.GetFile)
        frame.fieldFileFw.setFilter('GeoPackage de campo (*.gpkg)')
        frame.fieldFileFw.setFilePath(self.getController().getLastFieldFile())
        frame.layout().addWidget(frame.fieldFileFw, 0, 1)
        return frame

    def loadRemoteLoginFrame(self):
        frame = uic.loadUi(self.getRemoteLoginFrameUiPath())
        server, user, password = self.getController().getRemoteSettings()
        frame.userLe.setText(user) 
        frame.serverLe.setText(server)  
        frame.passwordLe.setText(password)
        return frame

    def setCurrentLoginFrame(self, frame):
        self.currentFrame = frame

    def getCurrentLoginFrame(self):
        return self.currentFrame

    def cleanLoginFrame(self):
        layout = self.loginFrameWidget.layout()
        if not layout:
            return
        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget()
            if widget is None:
                continue
            widget.deleteLater()

    @QtCore.pyqtSlot(int)
    def on_modeSlider_valueChanged(self, frameType):
        self.loadLoginFrame(frameType)

    def getCurrentLoginMode(self):
        return self.modeSlider.value()

    def isCurrentRemoteMode(self):
        return self.getCurrentLoginMode() == 0

    @QtCore.pyqtSlot(bool)
    def on_submitBtn_clicked(self):
        self.submitBtn.setEnabled(False)
        QtWidgets.QApplication.setOverrideCursor(QtCore.Qt.CursorShape.WaitCursor)
        try:
            if self.isCurrentRemoteMode():
                self.loginRemote()
                return
            self.loginLocal()
        finally:
            QtWidgets.QApplication.restoreOverrideCursor()
            self.submitBtn.setEnabled(True)

    def loginRemote(self):
        try:
            if not self.isValidRemoteInput():
                html = u'<p style="color:red">Todos os campos devem ser preenchidos!</p>'
                self.showErrorMessageBox('Aviso', html)
                return
            frame = self.getCurrentLoginFrame()
            success = self.getController().remoteAuthUser(
                frame.userLe.text(), 
                frame.passwordLe.text(), 
                frame.serverLe.text()
            )
            if success:
                self.getController().loadRemoteDockWidget()
                self.accept()
            else:
                self.reject()
        except Exception as e:
            # O início da atividade que continua no servidor (o operador parou
            # de esperar a barra, que já avisou) ou que o serviço recusou: aviso,
            # e o "Entrar" seguinte retoma.
            aviso = avisoDoVersionamento(e)
            if aviso is not None:
                if aviso:
                    self.showWarningMessageBox('Aviso', aviso)
                return
            self.showErrorMessageBox('Erro', str(e))

    def isValidRemoteInput(self):
        frame = self.getCurrentLoginFrame()
        return ( 
            frame.serverLe.text() 
            and  
            frame.userLe.text() 
            and
            frame.passwordLe.text()
        )

    def loginLocal(self):
        try:
            frame = self.getCurrentLoginFrame()
            fieldFile = (frame.fieldFileFw.filePath() or '').strip()
            if not (fieldFile and os.path.isfile(fieldFile)):
                self.showErrorMessageBox('Aviso', 'Escolha o GeoPackage de campo preparado pelo SAP Gerente.')
                return
            if self.getController().localAuthUser(fieldFile):
                self.getController().loadLocalDockWidget(fieldFile)
                self.accept()
        except Exception as e:
            self.showErrorMessageBox('Erro', str(e))