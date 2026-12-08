from SAP_Operador.widgets.widget import Widget

from qgis.PyQt import QtWidgets


class EditionTools(Widget):
    """Seção "Ferramentas de Edição:" do painel (4.6.0), só na atividade de Edição
    em execução do próprio operador (`canUseEditionTools` do controlador).

    Dois botões, decisão do chefe da DGEO de 2026-12-07 ("Botão na atividade"):
    "Gerar carta" abre a exportação da Ferramentas de Edição instalada com a
    sessão deste plugin e as folhas da unidade de trabalho marcadas (o operador
    escolhe a saída e confirma lá), e "Ferramentas de edição" mostra a barra
    dela. Nada roda sozinho. Sem a Ferramentas, ou em versão sem a integração,
    o botão diz o que falta (`modules/qgis/ferramentasEdicao.py`)."""

    def __init__(self, controller=None):
        super(EditionTools, self).__init__(controller)
        self.setupUi()

    def setupUi(self):
        layout = QtWidgets.QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.chartBtn = QtWidgets.QPushButton('Gerar carta', self)
        self.chartBtn.setObjectName('editionChartBtn')
        self.chartBtn.setToolTip(
            'Abre a exportação da Ferramentas de Edição com as folhas desta unidade de trabalho '
            'marcadas. Você escolhe a pasta de saída e confirma lá.'
        )
        self.chartBtn.clicked.connect(self.onChartClicked)
        self.toolsBtn = QtWidgets.QPushButton('Ferramentas de edição', self)
        self.toolsBtn.setObjectName('editionToolsBtn')
        self.toolsBtn.setToolTip(
            'Mostra a barra da Ferramentas de Edição, cujos botões atuam nas camadas edicao_ da atividade.'
        )
        self.toolsBtn.clicked.connect(self.onToolsClicked)
        layout.addWidget(self.chartBtn)
        layout.addWidget(self.toolsBtn)

    def hasData(self):
        check = getattr(self.getController(), 'canUseEditionTools', None)
        if not callable(check):
            # O controlador do modo campo não tem a integração: sem rede, sem SAP.
            return False
        try:
            return bool(check())
        except Exception:
            return False

    def onChartClicked(self, checked=False):
        self.showAnswer('Gerar carta', self.getController().openEditionChart(self))

    def onToolsClicked(self, checked=False):
        self.showAnswer('Ferramentas de edição', self.getController().showEditionTools(self))

    def showAnswer(self, title, answer):
        # `avisado`: a Ferramentas já mostrou o motivo numa janela ou na barra de
        # mensagens dela, e a mensagem não se repete aqui.
        answer = answer if isinstance(answer, dict) else {}
        if answer.get('avisado'):
            return
        if not answer.get('ok'):
            self.showErrorMessageBox(title, answer.get('mensagem') or 'A Ferramentas de Edição não respondeu.')
        elif answer.get('mensagem'):
            self.showInfoMessageBox(title, answer['mensagem'])
