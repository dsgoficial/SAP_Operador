from qgis.core import QgsFeature, QgsGeometry
from qgis.gui import QgsMapToolIdentify
from qgis.PyQt.QtCore import Qt, pyqtSignal
from qgis.PyQt import QtWidgets
from qgis.utils import iface
from qgis import gui, core
import math
from qgis.PyQt.QtGui import QColor

from SAP_Operador.modules.qgis.mapTools.mapTool import MapTool

class SelectError(QgsMapToolIdentify, MapTool):

    selected = pyqtSignal(str)
    
    def __init__(self):
        super(SelectError, self).__init__(iface.mapCanvas())
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.rubberBand = None
        self.snapCursorRubberBand = None
        # Os pontos ficam no SRC do canvas, o mesmo do rubber band; a passagem
        # para 4326 acontece só no execute(), com o SRC do canvas daquele
        # momento (a ferramenta é singleton e o SRC do projeto muda entre
        # atividades: um transform fixado no __init__ envelhece).
        self.initVariable()

    @staticmethod
    def toEwkt4326(points, canvasCrs, transformContext=None):
        """EWKT do polígono em 4326 a partir dos pontos no SRC do canvas."""
        destCrs = core.QgsCoordinateReferenceSystem('EPSG:4326')
        geometry = QgsGeometry.fromPolygonXY([points])
        if canvasCrs.isValid() and canvasCrs != destCrs:
            transform = core.QgsCoordinateTransform(
                canvasCrs,
                destCrs,
                transformContext if transformContext is not None else core.QgsProject.instance().transformContext()
            )
            geometry.transform(transform)
        return 'SRID=4326;{}'.format(geometry.asWkt())

    def initVariable(self):
        self.points = []
        self.startPoint = None
        self.endPoint = None
        if not self.rubberBand:
            return
        self.rubberBand.reset()
        self.rubberBand = None
        
    def showCircle(self, startPoint, endPoint):
        nPoints = 50
        x = startPoint.x()
        y = startPoint.y()
        r = math.sqrt((endPoint.x() - startPoint.x())**2 + (endPoint.y() - startPoint.y())**2)
        self.rubberBand.reset(core.QgsWkbTypes.GeometryType.PolygonGeometry)
        self.points = []

        for itheta in range(nPoints+1):
            theta = itheta*(2.0*math.pi/nPoints)
            point = core.QgsPointXY(x+r*math.cos(theta), y+r*math.sin(theta))
            # O rubber band desenha no SRC do canvas, sem transformar.
            self.rubberBand.addPoint(point)
            self.points.append(point)
        self.rubberBand.closePoints()

    def getRubberBand(self):
        rubberBand = gui.QgsRubberBand(iface.mapCanvas(), core.QgsWkbTypes.GeometryType.PolygonGeometry)
        rubberBand.setFillColor(QColor(255, 0, 0, 40))
        rubberBand.setSecondaryStrokeColor(QColor(255, 0, 0, 200))
        rubberBand.setWidth(2)
        return rubberBand

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.initVariable()
            return
  
    def canvasReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            if self.startPoint:
                return
            self.startPoint = core.QgsPointXY(event.mapPoint())
            self.rubberBand = self.getRubberBand()
            return
        if event.button() == Qt.MouseButton.RightButton:
            self.execute()
            self.initVariable()

    def getSnapRubberBand(self):
        rubberBand = gui.QgsRubberBand(iface.mapCanvas(), geometryType=core.QgsWkbTypes.GeometryType.PointGeometry)
        rubberBand.setFillColor(QColor(255, 0, 0, 40))
        rubberBand.setSecondaryStrokeColor(QColor(255, 0, 0, 200))
        rubberBand.setWidth(2)
        rubberBand.setIcon(gui.QgsRubberBand.ICON_X)
        return rubberBand

    def createSnapCursor(self, point):
        self.snapCursorRubberBand = self.getSnapRubberBand()
        self.snapCursorRubberBand.addPoint(point)
               
    def canvasMoveEvent(self, event):
        if self.snapCursorRubberBand:
            self.snapCursorRubberBand.hide()
            self.snapCursorRubberBand.reset(geometryType=core.QgsWkbTypes.GeometryType.PointGeometry)
            self.snapCursorRubberBand = None
        oldPoint = core.QgsPointXY(event.mapPoint())
        event.snapPoint()
        point = core.QgsPointXY(event.mapPoint())
        if oldPoint != point:
            self.createSnapCursor(point)
        if self.startPoint:
            self.endPoint = core.QgsPointXY(event.mapPoint())
            self.showCircle(self.startPoint, self.endPoint)

    def execute(self):
        if len(self.points) < 3:
            return
        errorPolygon = self.toEwkt4326(
            self.points,
            iface.mapCanvas().mapSettings().destinationCrs()
        )
        self.selected.emit(errorPolygon)