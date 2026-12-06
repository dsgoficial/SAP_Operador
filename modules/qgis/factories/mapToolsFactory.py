from SAP_Operador.modules.qgis.factories.convergencePointMapToolSingleton import ConvergencePointMapToolSingleton
from SAP_Operador.modules.qgis.factories.selectErrorSingleton import SelectErrorSingleton
from SAP_Operador.modules.qgis.factories.splitFeaturesSingleton import SplitFeaturesSingleton

class MapToolsFactory:

    def getTool(self, toolName):
        toolNames = {
            'ConvergencePoint': ConvergencePointMapToolSingleton,
            'SelectError': SelectErrorSingleton,
            'SplitFeatures': SplitFeaturesSingleton
        }
        return toolNames[toolName].getInstance()
