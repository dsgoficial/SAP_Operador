import os, sys
from qgis.PyQt import QtCore
from qgis import core, gui
from SAP_Operador.modules.utils.factories.utilsFactory import UtilsFactory

LOG_TAG = 'SAP Operador'


def parseWorkspace(ewkt):
    """(geometria, SRC) da moldura em EWKT (`SRID=<epsg>;<wkt>`, como o pacote
    traz a unidade de trabalho, no EPSG dela), ou (None, motivo) quando não dá
    para conferir: sem SRID, SRID inválido ou geometria que não se lê."""
    text = str(ewkt or '').strip()
    if not text:
        return None, 'a atividade não trouxe a moldura'
    head, sep, wkt = text.partition(';')
    if not sep or not head.upper().startswith('SRID='):
        return None, 'a moldura veio sem o EPSG (SRID)'
    code = head.split('=', 1)[1].strip()
    crs = core.QgsCoordinateReferenceSystem('EPSG:{0}'.format(code)) if code.isdigit() else core.QgsCoordinateReferenceSystem()
    if not crs.isValid():
        return None, 'EPSG da moldura inválido ({0})'.format(code)
    geometry = core.QgsGeometry.fromWkt(wkt.strip())
    if geometry is None or geometry.isNull() or geometry.isEmpty():
        return None, 'a geometria da moldura não se lê'
    return geometry, crs


class Operation( QtCore.QObject ):

    def __init__(
            self,
            qgis,
            workspaceWkt=None,
            messageFactory=None,
        ):
        super(Operation, self).__init__()
        self.qgis = qgis
        self.workspaceWkt = workspaceWkt
        self.messageFactory = UtilsFactory().createMessageFactory() if messageFactory is None else messageFactory
        self._workspaces = {}

    def setWorkspaceWkt(self, workspaceWkt):
        # A moldura em EWKT (`SRID=<epsg>;<wkt>`): o pacote traz a unidade de
        # trabalho no EPSG dela, que pode não ser o da camada.
        self.workspaceWkt = workspaceWkt
        self._workspaces = {}

    def getWorkspaceWkt(self):
        return self.workspaceWkt

    def warn(self, text):
        core.QgsMessageLog.logMessage(text, LOG_TAG, core.Qgis.MessageLevel.Warning)

    def getWorkspaceGeometry(self, layer=None):
        """A moldura no SRC de `layer`, ou None quando não dá para conferir.

        None nunca apaga nada: uma falha do verificador (moldura sem EPSG,
        EPSG inválido, transformação que falha) não pode custar a feição do
        operador. O motivo fica no log."""
        if not self.workspaceWkt:
            return None
        key = layer.crs().authid() if layer is not None else ''
        if key in self._workspaces:
            return self._workspaces[key]
        geometry, crs = parseWorkspace(self.getWorkspaceWkt())
        if geometry is None:
            self.warn('Verificação da moldura desligada: {0}. Nenhuma feição é apagada por ela.'.format(crs))
            self._workspaces[key] = None
            return None
        if layer is not None and layer.crs().isValid() and layer.crs() != crs:
            try:
                transform = core.QgsCoordinateTransform(crs, layer.crs(), core.QgsProject.instance())
                result = geometry.transform(transform)
            except core.QgsCsException as error:
                result = str(error)
            if result != core.Qgis.GeometryOperationResult.Success:
                self.warn(
                    'Verificação da moldura desligada na camada "{0}": a moldura não foi levada de {1} para {2} ({3}). '
                    'Nenhuma feição é apagada por ela.'.format(layer.name(), crs.authid(), layer.crs().authid(), result)
                )
                self._workspaces[key] = None
                return None
        elif layer is not None and not layer.crs().isValid():
            self.warn('Verificação da moldura desligada na camada "{0}": a camada não tem SRC válido.'.format(layer.name()))
            self._workspaces[key] = None
            return None
        self._workspaces[key] = geometry
        return geometry

    def showErrorMessageBox(self, parent, title, message):
        messageDlg = self.messageFactory.createMessage('ErrorMessageBox')
        messageDlg.show(parent, title, message)
