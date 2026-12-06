import os, sys, copy, json
from qgis.PyQt import QtCore, uic, QtWidgets, QtGui
from SAP_Operador.modules.utils.factories.utilsFactory import UtilsFactory

class SapDialog(QtWidgets.QDialog):
    
    def __init__(self,
            messageFactory=None,
        ):
        super(SapDialog, self).__init__()
        self.messageFactory = UtilsFactory().createMessageFactory() if messageFactory is None else messageFactory
    
    def showErrorMessageBox(self, title, message):
        errorMessageBox = self.messageFactory.createMessage('ErrorMessageBox')
        errorMessageBox.show(self, title, message)

    def showWarningMessageBox(self, title, message):
        warningMessageBox = self.messageFactory.createMessage('WarningMessageBox')
        warningMessageBox.show(self, title, message)

    def showInfoMessageBox(self, title, message):
        infoMessageBox = self.messageFactory.createMessage('InfoMessageBox')
        infoMessageBox.show(self, title, message)

    def showQuestionMessageBox(self, title, message):
        questionMessageBox = self.messageFactory.createMessage('QuestionMessageBox')
        return questionMessageBox.show(self, title, message)
