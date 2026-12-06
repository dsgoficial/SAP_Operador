from SAP_Operador.modules.qgis.mapTools.splitFeatures import SplitFeatures

class SplitFeaturesSingleton:

    tool = None

    @staticmethod
    def getInstance():
        if not SplitFeaturesSingleton.tool:
            SplitFeaturesSingleton.tool = SplitFeatures()
        return SplitFeaturesSingleton.tool
