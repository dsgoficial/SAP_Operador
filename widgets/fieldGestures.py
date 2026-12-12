from SAP_Operador.widgets.widget import Widget
from qgis.PyQt import QtWidgets
from qgis import utils


class FieldGestures(Widget):
    """Gestos de exceção no modo campo (obra do metadado de qualidade, 4.9.0).

    Sem rede, "Marcar em dúvida", "Resolver dúvida" e "Vista e confirmada" sobre a
    feição selecionada na camada de campo ativa vão para a tabela `sap_gestos` do
    próprio GeoPackage (contrato em `modules/versionamento/sapcampo.py`, versão 2);
    o SAP Gerente os manda ao SAP 3.0 no "Devolver campo". A conclusão da
    atividade atesta a UT inteira, menos o que estiver em dúvida: não há
    percorrer feição a feição."""

    GESTURES = (('duvida', 'Marcar em dúvida'), ('duvida_resolvida', 'Resolver dúvida'), ('confirmada', 'Vista e confirmada'))

    def __init__(self, controller=None):
        super(FieldGestures, self).__init__(controller)
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        row = QtWidgets.QHBoxLayout()
        layout.addLayout(row)
        self.buttons = {}
        for tipo, text in self.GESTURES:
            button = QtWidgets.QPushButton(text, self)
            button.setObjectName('fieldGesture_' + tipo)
            button.clicked.connect(lambda _=False, tipo=tipo: self.gesture(tipo))
            row.addWidget(button)
            self.buttons[tipo] = button
        self.state = QtWidgets.QLabel('Selecione uma feição da camada de campo ativa.', self)
        self.state.setObjectName('fieldGestureState')
        self.state.setWordWrap(True)
        layout.addWidget(self.state)

    def hasData(self):
        return self.getController() is not None and self.getController().getFieldFile() is not None

    def gesture(self, tipo, motivo=None, layer=None):
        from SAP_Operador.modules.versionamento import campo
        layer = layer if layer is not None else utils.iface.activeLayer()
        try:
            if tipo == 'duvida' and motivo is None:
                motivo, ok = QtWidgets.QInputDialog.getMultiLineText(self, 'Marcar em dúvida', 'Motivo da dúvida (obrigatório):')
                if not ok:
                    return None
            linha = campo.gravarGestoDeCampo(layer, tipo, motivo)
        except Exception as e:
            self.showError('Aviso', str(e))
            return None
        texto = {'duvida': 'marcada em dúvida', 'duvida_resolvida': 'com a dúvida resolvida',
                 'confirmada': 'vista e confirmada'}[tipo]
        self.state.setText('Feição ' + linha['geocodigo'] + ' (' + linha['classe'] + ') ' + texto +
                           ' no arquivo de campo; vai ao SAP na devolução.')
        return linha
