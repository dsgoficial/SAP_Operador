import os, sys
from qgis.PyQt import QtCore
from qgis import core, gui
from SAP_Operador.factories.spatialOperationFactory import SpatialOperationFactory

class ValidateUserOperations(QtCore.QObject):
    
    def __init__(
            self, 
            qgis,
            spatialOperationFactory=None,
        ):
        super(ValidateUserOperations, self).__init__()
        self.qgis = qgis
        self.spatialOperationFactory = SpatialOperationFactory() if spatialOperationFactory is None else spatialOperationFactory
        self.trackList = []
        self.addFeatures = None
        self.changedGeometry = None
        self.traceableLayerIds = []
        self.ewkt = ''

    def setTraceableLayerIds(self, traceableLayerIds):
        self.traceableLayerIds = traceableLayerIds

    def getTraceableLayerIds(self):
        return self.traceableLayerIds

    def setWorkspaceWkt(self, ewkt):
        self.ewkt = ewkt

    def getWorkspaceWkt(self):
        return self.ewkt

    def start(self):
        self.stop()
        self.initOperations()
        self.updateTrackList()

    def initOperations(self):
        self.addFeatures = self.spatialOperationFactory.createOperation( 'AddFeatures', self.qgis, self.getWorkspaceWkt() )
        self.changedGeometry = self.spatialOperationFactory.createOperation( 'ChangedGeometry', self.qgis, self.getWorkspaceWkt() )

    def updateTrackList(self):
        traceableLayerIds = self.getTraceableLayerIds()
        self.disconnectLayers()
        self.trackList = [
            l for l in self.qgis.getLoadedVectorLayers()
            if (
                l.type() == core.QgsMapLayer.LayerType.VectorLayer
                and
                l.id() in traceableLayerIds
            )
        ]
        self.connectLayers()

    def connectLayers(self):
        for lyr in self.trackList:
            lyr.layerModified.connect(
                self.checkOperations
            )
    
    def disconnectLayers(self):
        for lyr in self.trackList:
            try:
                lyr.layerModified.disconnect(
                    self.checkOperations
                )
            except:
                pass

    def checkOperations(self):
        # Parado (stop sem start), não há operação a validar.
        for operation in (self.addFeatures, self.changedGeometry):
            if operation is not None:
                operation.validate()
    
    def stop(self):
        """Idempotente (4.5.0): o segundo stop(), ou o stop() sem start(), não
        levanta. A fila vazia para o verificador a cada pedido, e antes o
        segundo `del` quebrava com AttributeError (e o start() seguinte também,
        porque começa por stop())."""
        self.disconnectLayers()
        self.trackList = []
        self.finishOperations()

    def finishOperations(self):
        self.addFeatures = None
        self.changedGeometry = None

    
    
    