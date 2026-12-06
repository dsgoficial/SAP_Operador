# -*- coding: utf-8 -*-
import time

from qgis import core, gui
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QColor
from qgis.utils import iface

from SAP_Operador.modules.qgis.mapTools.mapTool import MapTool

class SplitFeatures(gui.QgsMapTool, MapTool):
    """Corte de feições equivalente ao nativo do QGIS, sem a varredura de unicidade.

    A ferramenta nativa ('Dividir feições') copia todos os atributos da feição
    original para as partes novas. Com isso as colunas de unicidade (`id`,
    `geocodigo`) chegam preenchidas e o QGIS procura um valor livre varrendo a
    coluna inteira (SELECT DISTINCT, sem o filtro da camada) para no fim
    descartar o valor e deixar o default do banco (`uuid_generate_v4()`)
    preencher. Medido em 2026-10-19 na `edgv.elemnat_trecho_drenagem_l`
    (4.353.042 feições): 17.702,1 ms copiando os atributos contra 0,2 ms com
    `id` e `geocodigo` fora do mapa de atributos, com o mesmo estado final.

    Aqui as partes novas são montadas sem as colunas que tenham, ao mesmo tempo,
    restrição de unicidade e default no banco. Nada é alterado no banco: nem
    índice, nem trigger, nem geometria.
    """

    def __init__(self):
        super(SplitFeatures, self).__init__(iface.mapCanvas())
        # garante as fábricas do MapTool mesmo que a cadeia cooperativa do sip
        # não chegue até ele
        MapTool.__init__(self)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.rubberBand = None
        self.snapCursorRubberBand = None
        self.initVariable()

    def initVariable(self):
        self.points = []
        if self.rubberBand:
            self.rubberBand.reset(core.Qgis.GeometryType.Line)
            self.rubberBand = None
        self.clearSnapCursor()

    def getRubberBand(self):
        rubberBand = gui.QgsRubberBand(iface.mapCanvas(), core.Qgis.GeometryType.Line)
        rubberBand.setColor(QColor(255, 0, 0, 200))
        rubberBand.setWidth(2)
        return rubberBand

    def getSnapRubberBand(self):
        rubberBand = gui.QgsRubberBand(iface.mapCanvas(), geometryType=core.Qgis.GeometryType.Point)
        rubberBand.setFillColor(QColor(255, 0, 0, 40))
        rubberBand.setSecondaryStrokeColor(QColor(255, 0, 0, 200))
        rubberBand.setWidth(2)
        rubberBand.setIcon(gui.QgsRubberBand.IconType.ICON_X)
        return rubberBand

    def clearSnapCursor(self):
        if not self.snapCursorRubberBand:
            return
        self.snapCursorRubberBand.hide()
        self.snapCursorRubberBand.reset(geometryType=core.Qgis.GeometryType.Point)
        self.snapCursorRubberBand = None

    def createSnapCursor(self, point):
        self.snapCursorRubberBand = self.getSnapRubberBand()
        self.snapCursorRubberBand.addPoint(point)

    def showLine(self, currentPoint=None):
        if not self.rubberBand:
            self.rubberBand = self.getRubberBand()
        self.rubberBand.reset(core.Qgis.GeometryType.Line)
        points = list(self.points) + ([currentPoint] if currentPoint else [])
        for point in points:
            self.rubberBand.addPoint(point, False)
        self.rubberBand.updatePosition()
        self.rubberBand.show()

    def getEventPoint(self, event):
        # mesmo snapping da ferramenta nativa: snapPoint() move o mapPoint() do
        # evento para o vértice/segmento mais próximo, quando houver
        event.snapPoint()
        return core.QgsPointXY(event.mapPoint())

    def canvasMoveEvent(self, event):
        point = self.getEventPoint(event)
        self.clearSnapCursor()
        if event.isSnapped():
            self.createSnapCursor(point)
        if self.points:
            self.showLine(point)

    def canvasPressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.points.append(self.getEventPoint(event))
            self.showLine()
            return
        if event.button() == Qt.MouseButton.RightButton:
            self.execute()
            self.initVariable()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.initVariable()

    def deactivate(self):
        self.initVariable()
        super(SplitFeatures, self).deactivate()

    def showWarning(self, message):
        iface.messageBar().pushWarning('Cortar feições (SAP)', message)

    def showSuccess(self, message):
        iface.messageBar().pushSuccess('Cortar feições (SAP)', message)

    def getLayerToSplit(self):
        """Camada ativa, se ela puder ser cortada agora."""
        layer = iface.activeLayer()
        if not isinstance(layer, core.QgsVectorLayer):
            self.showWarning('Selecione uma camada vetorial no painel de camadas.')
            return None
        if layer.geometryType() == core.Qgis.GeometryType.Point:
            self.showWarning('Não é possível cortar feições de uma camada de pontos.')
            return None
        if not layer.isEditable():
            self.showWarning('A camada "{0}" não está em modo de edição.'.format(layer.name()))
            return None
        return layer

    def getFieldsToSkip(self, layer):
        """Índices das colunas com unicidade e default no banco -> nome da coluna.

        São exatamente as que disparam a busca de valor livre no QGIS e que o
        banco preenche sozinho. Coluna única sem default no banco é copiada,
        porque aí ninguém preencheria por nós.
        """
        provider = layer.dataProvider()
        fieldsToSkip = {}
        for idx in range(layer.fields().count()):
            field = layer.fields().at(idx)
            isUnique = bool(
                int(field.constraints().constraints())
                & core.QgsFieldConstraints.Constraint.ConstraintUnique
            )
            if not isUnique:
                continue
            if provider.defaultValueClause(idx):
                fieldsToSkip[idx] = field.name()
        return fieldsToSkip

    def getFeaturesToSplit(self, layer, splitGeometry):
        """Como na nativa: havendo seleção, corta só a seleção; senão, o que a linha cruzar."""
        if layer.selectedFeatureCount():
            candidates = layer.selectedFeatures()
        else:
            request = core.QgsFeatureRequest().setFilterRect(splitGeometry.boundingBox())
            candidates = layer.getFeatures(request)
        return [
            feature for feature in candidates
            if not feature.geometry().isNull() and feature.geometry().intersects(splitGeometry)
        ]

    def getNewFeatureAttributes(self, layer, feature, fieldsToSkip):
        values = feature.attributes()
        total = min(layer.fields().count(), len(values))
        return {
            idx: values[idx]
            for idx in range(total)
            if idx not in fieldsToSkip
        }

    def splitFeature(self, layer, feature, line, fieldsToSkip, topological):
        """Corta uma feição. Devolve (partes novas criadas, houve falha)."""
        geometry = core.QgsGeometry(feature.geometry())
        result = geometry.splitGeometry(line, topological)
        code, newGeometries = result[0], result[1]
        if int(code) != 0 or not newGeometries:
            return (0, False)
        if not layer.changeGeometry(feature.id(), geometry):
            return (0, True)
        if topological and len(result) > 2 and result[2]:
            layer.addTopologicalPoints(core.QgsGeometry.fromMultiPointXY(
                [core.QgsPointXY(point) for point in result[2]]
            ))
        attributes = self.getNewFeatureAttributes(layer, feature, fieldsToSkip)
        created = 0
        failed = False
        for newGeometry in newGeometries:
            newFeature = core.QgsVectorLayerUtils.createFeature(layer, newGeometry, attributes)
            if layer.addFeature(newFeature):
                created += 1
            else:
                failed = True
        return (created, failed)

    def execute(self):
        if len(self.points) < 2:
            if self.points:
                self.showWarning('Desenhe ao menos dois pontos na linha de corte.')
            return
        layer = self.getLayerToSplit()
        if not layer:
            return

        line = list(self.points)
        splitGeometry = core.QgsGeometry.fromPolylineXY(line)
        features = self.getFeaturesToSplit(layer, splitGeometry)
        if not features:
            self.showWarning('A linha de corte não cruza nenhuma feição da camada ativa.')
            return

        fieldsToSkip = self.getFieldsToSkip(layer)
        topological = core.QgsProject.instance().topologicalEditing()
        started = time.perf_counter()
        split = 0
        created = 0
        failures = 0
        layer.beginEditCommand('Cortar feições (SAP)')
        try:
            for feature in features:
                featureCreated, failed = self.splitFeature(
                    layer, feature, line, fieldsToSkip, topological
                )
                if failed:
                    failures += 1
                if not featureCreated:
                    continue
                split += 1
                created += featureCreated
        except Exception as error:
            layer.destroyEditCommand()
            self.showErrorMessageBox(
                iface.mainWindow(),
                'Erro',
                '<p style="color:red">O corte foi abortado e nada foi alterado:<br>{0}</p>'.format(error)
            )
            return
        if split:
            layer.endEditCommand()
        else:
            layer.destroyEditCommand()
        layer.triggerRepaint()

        elapsed = (time.perf_counter() - started) * 1000
        message = '{0} feição(ões) cortada(s), {1} parte(s) nova(s) em {2:.0f} ms.'.format(
            split, created, elapsed
        )
        if fieldsToSkip:
            message += ' Preenchido pelo banco: {0}.'.format(', '.join(fieldsToSkip.values()))
        if failures:
            self.showWarning('{0} {1} feição(ões) com falha, veja o log de mensagens.'.format(message, failures))
            return
        self.showSuccess(message)
