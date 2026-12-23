from SAP_Operador.modules.versionamento.evolucao import hora_brasilia

# dominio.tipo_situacao_atividade
RUNNING = 2
SITUATIONS = {1: 'Não iniciada', RUNNING: 'Em execução', 3: 'Pausada', 4: 'Finalizada'}

PRODUCTS_SHOWN = 5


class SapLooseActivity:
    """O cartão de uma atividade da produção avulsa (docs/avulsa.md do SAP 3.0)."""

    def __init__(self, card):
        self.card = card

    def getId(self):
        return self.card['atividade_id']

    def getName(self):
        return '{0}. {1}'.format(self.card['ordem'], self.card['nome'])

    def getWork(self):
        return self.card['trabalho']

    def getLot(self):
        return self.card['lote']

    def getGuidance(self):
        return self.card.get('orientacao') or ''

    def getProducts(self):
        """Os primeiros produtos, com o MI, e quantos ficaram de fora."""
        products = [
            '{0} ({1})'.format(v['produto'], v['mi']) if v.get('mi') else v['produto']
            for v in self.card['versoes']
        ]
        hidden = len(products) - PRODUCTS_SHOWN
        return products[:PRODUCTS_SHOWN] + (['mais {0}'.format(hidden)] if hidden > 0 else [])

    def getOpenSince(self):
        return hora_brasilia(self.card.get('aberta_desde'))

    def isRunning(self):
        return self.card['tipo_situacao_atividade_id'] == RUNNING

    def getSituation(self):
        return SITUATIONS.get(self.card['tipo_situacao_atividade_id'], '-')
