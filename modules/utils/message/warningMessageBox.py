import os
from qgis.PyQt import QtWidgets, uic
from SAP_Operador.modules.utils.interfaces.IMessage  import IMessage

class WarningMessageBox(IMessage):
    """Aviso, e não erro: o pedido não falhou, segue no servidor (o Finalizar
    cuja integração continua no serviço de versionamento)."""

    def __init__(self):
        super(WarningMessageBox, self).__init__()

    def show(self, parent, title, text):
        QtWidgets.QMessageBox.warning(
            parent,
            title,
            text
        )
