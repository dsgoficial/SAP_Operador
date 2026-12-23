from SAP_Operador.interfaces.IActivityWidgetFactory import IActivityWidgetFactory
from SAP_Operador.factories.activityWidgetDirector import ActivityWidgetDirector
from SAP_Operador.factories.activityInfoWidgetBuilder import ActivityInfoWidgetBuilder
from SAP_Operador.factories.activityDataWidgetBuilder import ActivityDataWidgetBuilder
from SAP_Operador.factories.activityInputsWidgetBuilder import ActivityInputsWidgetBuilder
from SAP_Operador.factories.activityInputLinksWidgetBuilder import ActivityInputLinksWidgetBuilder
from SAP_Operador.factories.activityRoutinesWidgetBuilder import ActivityRoutinesWidgetBuilder
from SAP_Operador.widgets.editionMetadata import EditionMetadata
from SAP_Operador.widgets.editionTools import EditionTools
from SAP_Operador.widgets.hiddenColumnsToggle import HiddenColumnsToggle
from SAP_Operador.widgets.looseActivity import LooseActivity

class ActivityWidgetFactory(IActivityWidgetFactory):
    
    def __init__(self):
        super(ActivityWidgetFactory, self).__init__()

    def makeActivityInfoWidget(self, controller):
        director = ActivityWidgetDirector()
        builder = ActivityInfoWidgetBuilder()
        director.constructActivityInfoWidget( builder, controller )
        return builder.getResult()

    def makeActivityDataWidget(self, controller, sap):
        director = ActivityWidgetDirector()
        builder = ActivityDataWidgetBuilder()
        director.constructActivityDataWidget( builder, controller, sap )
        result = builder.getResult()
        result.setSap(sap)
        return result

    def makeActivityInputsWidget(self, controller):
        director = ActivityWidgetDirector()
        builder = ActivityInputsWidgetBuilder()
        director.constructActivityInputsWidget( builder, controller )
        return builder.getResult()

    def makeActivityInputLinksWidget(self, controller):
        director = ActivityWidgetDirector()
        builder = ActivityInputLinksWidgetBuilder()
        director.constructActivityInputLinksWidget( builder, controller )
        return builder.getResult()

    def makeActivityRoutinesWidget(self, controller):
        director = ActivityWidgetDirector()
        builder = ActivityRoutinesWidgetBuilder()
        director.constructActivityRoutinesWidget( builder, controller )
        return builder.getResult()

    def makeEditionMetadataWidget(self, controller, sap):
        return EditionMetadata(controller=controller, sap=sap)

    def makeEditionToolsWidget(self, controller):
        return EditionTools(controller=controller)

    def makeLooseActivityWidget(self, controller):
        return LooseActivity(controller=controller, activity=controller.getLooseActivity())

    def makeHiddenColumnsToggleWidget(self, controller):
        return HiddenColumnsToggle(controller=controller)