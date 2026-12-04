from SAP_Operador.modules.qgis.inputs.inputLayer import InputLayer
from qgis import core, gui, utils
from qgis.PyQt import QtCore, uic, QtWidgets

class Wfs(InputLayer):

    def __init__(self):
        super(Wfs, self).__init__()
    
    def load(self, fileData):
        # O ProdToolsCtrl.loadActivityInputs chama um load por insumo, com o
        # dicionário que o SAP manda ({id, nome, caminho, epsg,
        # tipo_insumo_id, caminho_padrao}); iterar o dicionário dava as chaves,
        # e o d['caminho'] numa string quebrava. A lista segue aceita.
        items = fileData if isinstance(fileData, (list, tuple)) else [fileData]
        unloadedFiles = []
        for d in items:
            layer = core.QgsVectorLayer(d['caminho'], d['nome'], 'WFS')
            if not layer.isValid():
                unloadedFiles.append(d)
                continue
            self.addMapLayer( layer )
        if not unloadedFiles:
            return

        self.showErrorMessageBox(
            ''.join([
                    '<p>erro: falha ao carregar o seguinte wfs "{0}"</p>'.format(d['caminho'])
                    for d in unloadedFiles
            ])
        )