from SAP_Operador.modules.qgis.inputs.inputData import InputData
from qgis import core, gui, utils
from qgis.PyQt import QtCore, uic, QtWidgets

class Message(InputData):

    def __init__(self):
        super(Message, self).__init__()
    
    def load(self, fileData):
        # Um insumo por chamada (o dicionário do SAP): iterar o dicionário
        # mostrava os nomes das chaves. Sai o nome e o caminho (onde o insumo
        # físico está).
        items = fileData if isinstance(fileData, (list, tuple)) else [fileData]
        self.showInfoMessageBox(
            ''.join([
                "<p>{0}: {1}</p>".format(e.get('nome') or '-', e.get('caminho') or '-') if isinstance(e, dict) else "<p>{0}</p>".format(e)
                for e in items
            ])
        )