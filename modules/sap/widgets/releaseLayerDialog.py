# -*- coding: utf-8 -*-
from qgis.PyQt import QtCore, QtWidgets
from SAP_Operador.modules.sap.widgets.sapDialog import SapDialog


class ReleaseLayerDialog(SapDialog):
    """"Liberar camada" (exceção de escopo, 4.15.0): a classe do contexto que a atividade não
    edita e a justificativa, com pelo menos `minimo` caracteres, no molde do "Reportar
    problema". `confirmar` chama `onRelease(classe, justificativa)`, que devolve
    {'liberada', 'mensagem', ...}; liberada, o diálogo fecha e emite `released`, e a recusa
    fica com o diálogo aberto e a frase do SAP. A liberação registrada no SAP com a entrega
    ao clone para depois (`registrada`) também fecha o diálogo: a classe já está liberada."""

    released = QtCore.pyqtSignal(dict)

    def __init__(self, classes, onRelease, minimo=10, parent=None):
        super(ReleaseLayerDialog, self).__init__()
        if parent is not None:
            self.setParent(parent, QtCore.Qt.WindowType.Dialog)
        self.setWindowTitle('Liberar camada')
        self.setWindowFlags(self.windowFlags() | QtCore.Qt.WindowType.WindowStaysOnTopHint)
        self.onRelease = onRelease
        self.minimo = int(minimo)
        self.lastAnswer = None
        layout = QtWidgets.QVBoxLayout(self)
        aviso = QtWidgets.QLabel(
            'Libera nesta atividade uma classe que a subfase não edita. A camada dela passa a aceitar edição '
            'dentro da unidade de trabalho; a margem segue somente leitura. A conclusão não atesta essa classe, '
            'e cada feição editada nela vai à fila de reconfirmação, marcada "editada fora do escopo".', self)
        aviso.setWordWrap(True)
        layout.addWidget(aviso)
        layout.addWidget(QtWidgets.QLabel('<b>Classe</b>', self))
        self.classCb = QtWidgets.QComboBox(self)
        self.classCb.setObjectName('releaseClassCb')
        for entrada in classes or []:
            self.classCb.addItem(entrada['nome'], entrada)
        layout.addWidget(self.classCb)
        layout.addWidget(QtWidgets.QLabel('<b>Justificativa</b> (pelo menos {0} caracteres)'.format(self.minimo), self))
        self.reasonTe = QtWidgets.QPlainTextEdit(self)
        self.reasonTe.setObjectName('releaseReasonTe')
        self.reasonTe.textChanged.connect(self.updateOk)
        layout.addWidget(self.reasonTe)
        self.countLb = QtWidgets.QLabel(self)
        self.countLb.setObjectName('releaseCountLb')
        layout.addWidget(self.countLb)
        botoes = QtWidgets.QHBoxLayout()
        botoes.addStretch(1)
        self.okBtn = QtWidgets.QPushButton('Liberar', self)
        self.okBtn.setObjectName('releaseOkBtn')
        self.okBtn.clicked.connect(self.confirmar)
        self.cancelBtn = QtWidgets.QPushButton('Cancelar', self)
        self.cancelBtn.setObjectName('releaseCancelBtn')
        self.cancelBtn.clicked.connect(self.reject)
        botoes.addWidget(self.okBtn)
        botoes.addWidget(self.cancelBtn)
        layout.addLayout(botoes)
        self.resize(460, 320)
        self.updateOk()

    def reason(self):
        return self.reasonTe.toPlainText().strip()

    def selectedClass(self):
        return self.classCb.currentData()

    def updateOk(self):
        falta = self.minimo - len(self.reason())
        self.okBtn.setEnabled(falta <= 0 and self.classCb.count() > 0)
        self.countLb.setText('Faltam {0} caracteres.'.format(falta) if falta > 0 else '')

    def selectClass(self, nome):
        """Escolhe a classe pelo nome (ou `schema.nome`); False quando ela não está na lista."""
        for indice in range(self.classCb.count()):
            entrada = self.classCb.itemData(indice) or {}
            if nome in (entrada.get('nome'), entrada.get('dataset')):
                self.classCb.setCurrentIndex(indice)
                return True
        return False

    def confirmar(self):
        entrada = self.selectedClass()
        if not entrada:
            self.showErrorMessageBox('Aviso', 'Escolha a classe a liberar.')
            return None
        if len(self.reason()) < self.minimo:
            self.showErrorMessageBox(
                'Aviso', 'Escreva a justificativa da liberação, com pelo menos {0} caracteres.'.format(self.minimo))
            return None
        self.okBtn.setEnabled(False)
        try:
            answer = self.onRelease(entrada, self.reason()) or {}
        finally:
            self.updateOk()
        self.lastAnswer = answer
        if answer.get('liberada'):
            self.accept()
            self.released.emit(answer)
        elif answer.get('registrada'):
            self.accept()
        return answer
