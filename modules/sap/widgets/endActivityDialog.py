from qgis.PyQt import QtWidgets, uic, QtGui, QtCore
import os
from SAP_Operador.modules.sap.widgets.sapDialog import SapDialog
from SAP_Operador.modules.sap.api.sapHttp import avisoDoVersionamento

class EndActivityDialog(SapDialog):

    def __init__(self, controller=None, activeObs=False, stepTypeId=None):
        super(EndActivityDialog, self).__init__()
        uic.loadUi(self.getUiPath(), self)
        self.controller = controller
        self.stepTypeId = stepTypeId
        self.endBtn.setEnabled(False)
        self.nameLe.textEdited.connect(self.updateEndButton)
        self.withoutCorrection = False
        self.activityDataModel = self.controller.getActivityDataModel()
        self.revisionW.setVisible(activeObs)
        if activeObs:
            if self.stepTypeId == 4:
                self.label_3.setText('Observação desta atividade (Opcional):')
            else:
                self.label_3.setText('Observação para a próxima atividade de correção (Opcional):')
            self.resize(502, 280)
        else:
            self.resize(502, 141)

    def setController(self, controller):
        self.controller = controller

    def getController(self):
        return self.controller
    
    def getUiPath(self):
        return os.path.join(
            os.path.abspath(os.path.dirname(__file__)),
            '..',
            'uis',
            'endActivityDialog.ui'
        )
    
    def updateEndButton(self):
        if self.getController().getUserName().lower() == self.nameLe.text():
            self.endBtn.setEnabled(True)
        else:
            self.endBtn.setEnabled(False)

    def getData(self):
        data = {
            'atividade_id' : self.activityDataModel.getId(),
            'sem_correcao' : self.withoutCorrection,
        }
        if self.changeFlowCb.currentIndex() != 0:
            data['alterar_fluxo'] = self.changeFlowCb.currentText()
        obs = self.obsTe.toPlainText().strip()
        if obs:
            if self.stepTypeId == 4:
                data['observacao_atividade'] = obs
            else:
                data['observacao_proxima_atividade'] = obs
        return data

    @QtCore.pyqtSlot(bool)
    def on_endBtn_clicked(self):
        QtWidgets.QApplication.setOverrideCursor(QtCore.Qt.CursorShape.WaitCursor)
        self.endBtn.setEnabled(False)
        try:
            self.getController().endActivity(self.getData())
            QtWidgets.QApplication.restoreOverrideCursor()
            self.endBtn.setEnabled(True)
            self.accept()
        except Exception as e:
            QtWidgets.QApplication.restoreOverrideCursor()
            # Conflitos de integração (2026-12-11): o painel de conflitos abriu à direita
            # do mapa e é dele o "Finalizar" que conclui; esta tela fecha sem finalizar.
            if getattr(e, 'painelDeConflitos', False):
                self.updateEndButton()
                self.showInfoMessageBox('Aviso', str(e))
                self.reject()
                return
            # O botão volta habilitado, com o nome digitado: o operador tenta de
            # novo sem redigitar (antes ficava desabilitado até redigitar).
            self.updateEndButton()
            # O 409 de andamento (o operador parou de esperar a barra: o aviso
            # já saiu) e a recusa do serviço (a frase dele) não são erro do
            # plugin: aviso, e o Finalizar seguinte retoma ou tenta de novo.
            aviso = avisoDoVersionamento(e)
            if aviso is not None:
                if aviso:
                    self.showWarningMessageBox('Aviso', aviso)
                return
            self.showErrorMessageBox('Erro', str(e))

    def clear(self):
        self.nameLe.setText('')
        
    def closeEvent(self, e):
        self.clear()

    def setWithoutCorrection(self, withoutCorrection):
        self.withoutCorrection = withoutCorrection

    