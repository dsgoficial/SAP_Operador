from html import escape

from qgis.PyQt import QtWidgets

from SAP_Operador.widgets.widget import Widget


class LooseActivity(Widget):
    """O cartão da atividade avulsa: o que fazer e, em execução, Pausar e Finalizar."""

    def __init__(self, controller, activity):
        super(LooseActivity, self).__init__(controller)
        self.layout = QtWidgets.QVBoxLayout()
        self.setLayout(self.layout)
        self.addText('<span style="font-size: 15px;">{0}</span>'.format(escape(activity.getName())))
        self.addField('Trabalho:', activity.getWork())
        self.addField('Lote:', activity.getLot())
        self.addField('Produtos:', '\n'.join(activity.getProducts()))
        self.addField('Orientação:', activity.getGuidance())
        self.addField('Situação:', activity.getSituation())
        self.addField('Aberta desde:', activity.getOpenSince())
        buttons = QtWidgets.QHBoxLayout()
        buttons.addStretch(1)
        self.pauseButton = self.addButton(buttons, 'Pausar', lambda: self.getController().pauseLooseActivity())
        self.endButton = self.addButton(buttons, 'Finalizar', lambda: self.getController().endLooseActivity())
        self.askButton = self.addButton(buttons, 'Pedir trabalho', lambda: self.getController().reload())
        self.pauseButton.setVisible(activity.isRunning())
        self.endButton.setVisible(activity.isRunning())
        self.askButton.setVisible(not activity.isRunning())
        self.layout.addLayout(buttons)
        self.layout.addStretch(1)

    def addText(self, text):
        label = QtWidgets.QLabel(text, self)
        label.setWordWrap(True)
        self.layout.addWidget(label)

    def addField(self, title, value):
        if value:
            self.addText('<b>{0}</b> {1}'.format(title, escape(value).replace('\n', '<br/>')))

    def addButton(self, layout, text, action):
        button = QtWidgets.QPushButton(text, self)
        button.clicked.connect(lambda: self.run(action))
        layout.addWidget(button)
        return button

    def run(self, action):
        try:
            action()
        except Exception as e:
            self.showErrorMessageBox('Aviso', str(e))
