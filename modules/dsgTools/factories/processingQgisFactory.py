from SAP_Operador.modules.dsgTools.interfaces.IProcessingFactory import IProcessingFactory
from SAP_Operador.modules.dsgTools.processingLaunchers.assignMeasureColumnToLayers import AssignMeasureColumnToLayers
from SAP_Operador.modules.dsgTools.processingLaunchers.assignAliasesToLayers import AssignAliasesToLayers
from SAP_Operador.modules.dsgTools.processingLaunchers.assignActionsToLayers import AssignActionsToLayers
from SAP_Operador.modules.dsgTools.processingLaunchers.ruleStatistics import RuleStatistics
from SAP_Operador.modules.dsgTools.processingLaunchers.createReviewGrid import CreateReviewGrid
from SAP_Operador.modules.dsgTools.processingLaunchers.loadThemes import LoadThemes
from SAP_Operador.modules.dsgTools.processingLaunchers.genericSelectionToolParameters import GenericSelectionToolParameters

class ProcessingQgisFactory(IProcessingFactory):

    def __init__(self):
        super(ProcessingQgisFactory, self).__init__()

    def createProcessing(self, processingName, controller):
        processingNames = {
            'AssignMeasureColumnToLayers': AssignMeasureColumnToLayers,
            'AssignAliasesToLayers': AssignAliasesToLayers,
            'AssignActionsToLayers': AssignActionsToLayers,
            'RuleStatistics': RuleStatistics,
            'CreateReviewGrid': CreateReviewGrid,
            'LoadThemes': LoadThemes,
            'GenericSelectionToolParameters': GenericSelectionToolParameters
        }
        return processingNames[processingName](controller)
            