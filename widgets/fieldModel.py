from SAP_Operador.widgets.widget import Widget
from qgis.PyQt import QtWidgets


class FieldModel(Widget):
    """A revisão do modelo do arquivo de campo (obra "o motor de versionamento versiona o
    modelo", fase 1, 4.10.0).

    O arquivo sai do servidor na revisão do lote e leva a tabela `dsg_model_revisions`
    (sem ela, é de antes do modelo versionado e vale como r1). Enquanto o arquivo está
    fora, o clone do servidor fica nessa revisão; se o lote subir, o clone sobe só na
    finalização, depois da devolução. O quadro diz em que revisão o arquivo saiu e esse
    aviso, lidos do próprio GeoPackage, sem rede."""

    def __init__(self, controller=None):
        super(FieldModel, self).__init__(controller)
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.state = QtWidgets.QLabel(self)
        self.state.setObjectName('fieldModelState')
        self.state.setWordWrap(True)
        layout.addWidget(self.state)
        self.revision = None
        self.refresh()

    def fieldFile(self):
        controller = self.getController()
        return controller.getFieldFile() if controller is not None and hasattr(controller, 'getFieldFile') else None

    def hasData(self):
        return self.fieldFile() is not None

    def refresh(self):
        """Relê a revisão do arquivo de campo e a mostra; devolve a revisão lida, ou None."""
        from SAP_Operador.modules.versionamento import evolucao
        path = self.fieldFile()
        self.revision = evolucao.revisao_do_arquivo(path) if path else None
        self.state.setText(evolucao.texto_campo(self.revision))
        return self.revision
