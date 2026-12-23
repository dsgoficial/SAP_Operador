"""Prova da produção avulsa (4.17.0, SAP 3.81.0), no QGIS 4 real e sem interface.

Roda pela `prova_qgis.py` (o mesmo comando, com o nome do cenário). As rotas novas da fila
(`distribuicao/trabalho` e `proximo`) e as da avulsa são encenadas aqui, por cima do servidor
falso deste diretório; o resto é dele.

- `avulsa_cartao`: o trabalho aberto é uma avulsa: o painel mostra só o cartão (nome com o
  número, trabalho, lote, os primeiros produtos com "mais N", orientação, desde quando), sem
  as seções nem as abas da base e sem pedir a `verifica`. Pausar manda a observação e troca o
  cartão para "Pausada", com "Pedir trabalho" no lugar dos dois botões; pedir trabalho traz a
  avulsa de volta pelo `proximo`. Finalizar sem observação manda o corpo vazio e pede a
  próxima; com a fila vazia, "Não há atividades disponíveis" e o projeto da pessoa fica como
  está. Desistir da observação não manda nada. Reprova o anterior, que não tem o cartão.
- `avulsa_recusa`: a atividade que o gerente pausou por fora (409 `atividade_nao_aberta`)
  mostra a frase do SAP como aviso e relê o cartão; a que não é mais da pessoa (403) fecha o
  painel; o erro do servidor (500) aparece e o cartão fica; `trabalho_aberto` no `proximo` é
  aviso, não "erro inesperado", e o cartão fica.
- `avulsa_troca`: da atividade da base, com camadas, para a avulsa: camadas, verificador,
  microcontrole e menu de aquisição saem, e nada da base responde; com edição não salva, as
  camadas ficam, com o aviso. Da avulsa para a base, a atividade chega com o pacote de sempre,
  e os estilos, que a avulsa desligou, voltam.
- `avulsa_tile`: o tile diz o lote e o DSGEdit, sem painel e sem iniciar nada.
- `avulsa_servidor_antigo`: sem as rotas novas (404), valem a `verifica` e a `inicia`, com o
  mesmo pacote; outro erro da rota nova (500) sobe, sem cair na antiga. A espera do 409 de
  andamento reconhece o `proximo` como o início da atividade.
"""
import copy
import json
from types import SimpleNamespace
from urllib.parse import urlsplit

SCENARIOS=('avulsa_cartao','avulsa_recusa','avulsa_troca','avulsa_tile','avulsa_servidor_antigo')

COBTER='cobter_massa_dagua_a'
TRABALHO='/api/distribuicao/trabalho'
PROXIMO='/api/distribuicao/proximo'
VERIFICA='/api/distribuicao/verifica'
INICIA='/api/distribuicao/inicia'
MEU_TRABALHO='/api/avulsa/meu_trabalho'
PAUSAR='/api/avulsa/atividade/31/pausar'
FINALIZAR='/api/avulsa/atividade/31/finalizar'

CARTAO={
    'atividade_id':31,'ordem':2,'nome':'Processar <3D>','orientacao':'Usar o molde de 2026.\nConferir a escala.',
    'trabalho_id':7,'trabalho':'Modelos 3D do Regimento','trabalho_descricao':None,'lote_id':12,'lote':'Modelos 3D',
    'projeto':'Extra-PIT','tipo_situacao_atividade_id':2,'data_inicio':'2026-12-23T12:00:00.000Z',
    'aberta_desde':'2026-12-23T12:30:00.000Z','segundos_registrados':0,
    'versoes':[{'versao_id':100+i,'versao':'1','produto':'Modelo {0}'.format(i),'mi':'2833-1' if i==1 else None} for i in range(1,8)],
    'pessoas':['Sd Teste'],
}


def cartao(**mudancas):
    return dict(copy.deepcopy(CARTAO),**mudancas)


def run(name,check,log,context):
    falhas=[]

    def ver(nome,condicao,detalhe=None):
        try:
            check(nome,condicao,detalhe)
        except AssertionError as error:
            falhas.append(str(error))
    c=SimpleNamespace(check=ver,log=log,**context)
    from qgis.PyQt import QtWidgets
    sf=c.servidor_falso; original=sf.Handler._route
    perguntar=QtWidgets.QInputDialog.getMultiLineText
    # Cada rota encenada: (status, corpo) ou uma função do corpo do pedido.
    c.rotas={}
    c.observacao=('',True)

    def route(self,method):
        path=urlsplit(self.path).path
        if path not in c.rotas:
            return original(self,method)
        body=self._body() if method!='GET' else None
        with self.estado.lock:
            self.estado.pedidos.append({'method':method,'path':path,'query':{},'body':body})
        resposta=c.rotas[path]
        return self._send(*(resposta(body) if callable(resposta) else resposta))
    sf.Handler._route=route
    QtWidgets.QInputDialog.getMultiLineText=staticmethod(lambda *a,**k:c.observacao)
    c.ctrl.loadShortcuts=lambda:None
    c.estilos=[]
    c.ctrl.loadChangeStyleTool=lambda nomes:c.estilos.append(nomes)
    try:
        globals()[name](c)
    finally:
        sf.Handler._route=original
        QtWidgets.QInputDialog.getMultiLineText=perguntar
    if falhas:
        raise AssertionError('{0} verificação(ões) falharam: {1}'.format(len(falhas),' | '.join(falhas)[:3000]))


# Apoio ----------------------------------------------------------------------------

def ok(dados):
    return 200,{'version':'3.81.0','success':True,'message':'ok','dados':dados}


def recusa(status,codigo,mensagem,dados=None):
    return status,{'version':'3.81.0','success':False,'message':mensagem,'codigo':codigo,'dados':dados}


def avulsa(**mudancas):
    return ok({'tipo':'avulsa','dados':cartao(**mudancas)})


def meu_trabalho(**listas):
    return ok(dict({'aberto':None,'liberadas':[],'esperando':[],'finalizadas':[]},**listas))


def pedidos(c,path,desde=0):
    return [p for p in c.estado.pedidos[desde:] if p['path']==path]


def mensagens(c,desde,tipo=None):
    return [m for m in c.log['mensagens'][desde:] if tipo is None or m['tipo']==tipo]


def widget(c):
    return c.ctrl.productionTools.getActivityWidget('Atividade avulsa:')


def textos(c):
    from qgis.PyQt.QtWidgets import QLabel
    return ' '.join(label.text() for label in widget(c).findChildren(QLabel))


def botoes(c):
    cartaoAberto=widget(c)
    return [b.text() for b in (cartaoAberto.pauseButton,cartaoAberto.endButton,cartaoAberto.askButton) if not b.isHidden()]


def abrir(c,**mudancas):
    c.rotas[TRABALHO]=avulsa(**mudancas)
    return c.ctrl.loadDockWidget()


# Cenários -------------------------------------------------------------------------

def avulsa_cartao(c):
    from qgis.core import QgsProject,QgsVectorLayer
    ctrl=c.ctrl
    painel=abrir(c)
    texto=textos(c)
    c.check('o cartão traz o nome com o número, o trabalho, o lote e a orientação, com o texto do SAP escapado',
            '2. Processar &lt;3D&gt;' in texto and 'Modelos 3D do Regimento' in texto and 'Usar o molde de 2026.<br/>' in texto,texto)
    c.check('os cinco primeiros produtos, com o MI, e "mais 2"',
            'Modelo 1 (2833-1)' in texto and 'Modelo 5' in texto and 'Modelo 6' not in texto and 'mais 2' in texto,texto)
    c.check('aberta desde, no horário de Brasília','23/12/2026 09:30' in texto,texto)
    c.check('só o cartão: nenhuma seção da base, sem as abas Linhagem e Atalhos, e a verifica não foi pedida',
            [w['name'] for w in painel.widgets]==['Atividade avulsa:'] and ctrl.sapActivity is None and
            not any(painel.tabWidget.isTabVisible(painel.tabWidget.indexOf(p)) for p in (painel.lineageTab,painel.tab)) and
            not pedidos(c,VERIFICA),([w['name'] for w in painel.widgets],len(pedidos(c,VERIFICA))))
    c.check('em execução: Pausar e Finalizar',botoes(c)==['Pausar','Finalizar'],botoes(c))

    c.rotas[PAUSAR]=ok(cartao(tipo_situacao_atividade_id=3,aberta_desde=None))
    c.observacao=('texto',False)
    widget(c).pauseButton.click()
    c.check('desistir da observação não manda nada',not pedidos(c,PAUSAR) and botoes(c)==['Pausar','Finalizar'],botoes(c))
    c.observacao=('  Almoço ',True)
    widget(c).pauseButton.click()
    c.check('Pausar manda a observação e o cartão passa a "Pausada", com "Pedir trabalho"',
            [p['body'] for p in pedidos(c,PAUSAR)]==[{'observacao':'Almoço'}] and 'Pausada' in textos(c) and
            'Aberta desde' not in textos(c) and botoes(c)==['Pedir trabalho'],([p['body'] for p in pedidos(c,PAUSAR)],textos(c)))

    # O projeto que a pessoa abriu durante a avulsa, com a edição dela.
    dela=QgsVectorLayer('Point?crs=EPSG:4674','da pessoa','memory')
    QgsProject.instance().addMapLayer(dela)
    ctrl.createProjectCallback(); ctrl.readProjectCallback()
    c.check('projeto novo ou aberto não fecha o cartão',ctrl.getLooseActivity() is not None,None)

    c.rotas[TRABALHO]=ok(None); c.rotas[PROXIMO]=avulsa()
    widget(c).askButton.click()
    c.check('Pedir trabalho traz a avulsa de volta pelo proximo',
            len(pedidos(c,PROXIMO))==1 and botoes(c)==['Pausar','Finalizar'],botoes(c))

    c.rotas[FINALIZAR]=ok(cartao(tipo_situacao_atividade_id=4,aberta_desde=None)); c.rotas[PROXIMO]=ok(None)
    c.observacao=('',True); antes=len(c.log['mensagens'])
    widget(c).endButton.click()
    c.check('Finalizar sem observação manda o corpo vazio e pede a próxima',
            [p['body'] for p in pedidos(c,FINALIZAR)]==[{}] and len(pedidos(c,PROXIMO))==2,[p['body'] for p in pedidos(c,FINALIZAR)])
    c.check('fila vazia: a mensagem de sempre, sem cartão, e o projeto da pessoa como estava',
            any('Não há atividades disponíveis' in m['texto'] for m in mensagens(c,antes,'information')) and
            ctrl.getLooseActivity() is None and QgsProject.instance().mapLayer(dela.id()) is not None,mensagens(c,antes))


def avulsa_recusa(c):
    ctrl=c.ctrl
    abrir(c)
    frase='A atividade não está aberta: o gerente a pausou.'
    c.rotas[FINALIZAR]=recusa(409,'atividade_nao_aberta',frase)
    c.rotas[MEU_TRABALHO]=meu_trabalho(liberadas=[cartao(atividade_id=30),cartao(tipo_situacao_atividade_id=3,aberta_desde=None)])
    antes=len(c.log['mensagens'])
    widget(c).endButton.click()
    c.check('pausada por fora: a frase do SAP como aviso, e o cartão relido como pausado',
            [m['texto'] for m in mensagens(c,antes)]==[frase] and mensagens(c,antes)[0]['tipo']=='warning' and
            'Pausada' in textos(c) and botoes(c)==['Pedir trabalho'],(mensagens(c,antes),botoes(c)))

    c.rotas[TRABALHO]=ok(None)
    c.rotas[PROXIMO]=recusa(409,'trabalho_aberto','Você já tem a atividade 5 aberta.',
                            {'tipo':'atividade','lote_id':1,'lote':'L','nome':'Extração'})
    antes=len(c.log['mensagens'])
    widget(c).askButton.click()
    c.check('trabalho_aberto no proximo: aviso com a frase do SAP, e o cartão fica',
            [(m['tipo'],m['texto']) for m in mensagens(c,antes)]==[('warning','Você já tem a atividade 5 aberta.')] and
            ctrl.getLooseActivity() is not None and botoes(c)==['Pedir trabalho'],mensagens(c,antes))

    abrir(c)
    c.rotas[PAUSAR]=(500,{'version':'3.81.0','success':False,'message':'Erro no servidor'})
    antes=len(c.log['mensagens'])
    widget(c).pauseButton.click()
    c.check('erro do servidor: aparece, e o cartão fica com os dois botões',
            [m['tipo'] for m in mensagens(c,antes)]==['critical'] and botoes(c)==['Pausar','Finalizar'],mensagens(c,antes))

    c.rotas[PAUSAR]=recusa(403,'atividade_de_outro','Esta atividade não é sua.')
    c.rotas[MEU_TRABALHO]=meu_trabalho()
    antes=len(c.log['mensagens'])
    widget(c).pauseButton.click()
    c.check('não é mais da pessoa: a frase do SAP, e o cartão fecha',
            [m['texto'] for m in mensagens(c,antes)]==['Esta atividade não é sua.'] and ctrl.getLooseActivity() is None,
            mensagens(c,antes))


def avulsa_troca(c):
    from qgis.core import QgsProject,QgsVectorLayer
    ctrl=c.ctrl; projeto=QgsProject.instance()

    def daBase():
        c.rotas[TRABALHO]=ok({'tipo':'atividade','dados':c.estado.pacote()})
        ctrl.closeLooseActivity()
        ctrl.sapActivity=c.sap.getActivity()
        ctrl.loadActivityLayers()
        return [l for l in projeto.mapLayers().values() if isinstance(l,QgsVectorLayer)]

    camadas=daBase()
    c.check('a atividade da base chega pela rota nova, com o pacote da verifica',
            ctrl.sapActivity is c.sap.getActivityDataModel() and ctrl.sapActivity.getId()==101 and
            ctrl.isVersionedActivity() and bool(camadas) and not pedidos(c,VERIFICA),
            (ctrl.sapActivity is c.sap.getActivityDataModel(),ctrl.sapActivity and ctrl.sapActivity.getId(),
             ctrl.isVersionedActivity(),len(camadas),[p['path'] for p in c.estado.pedidos]))
    removidos=[]
    ctrl.acquisitionMenu=SimpleNamespace(removeMenuDock=lambda:removidos.append(1))
    abrir(c)
    c.check('para a avulsa: sem camada, menu, verificador nem microcontrole da base',
            not projeto.mapLayers() and removidos==[1] and ctrl.acquisitionMenu is None and
            ctrl.validateUserOperations.addFeatures is None and not ctrl.layersMonitoring and ctrl.screenMonitoring is None,
            (len(projeto.mapLayers()),removidos))
    c.check('nada da base responde',
            not ctrl.isVersionedActivity() and not ctrl.canReleaseLayer() and not ctrl.canUseEditionTools() and
            not c.sap.getActivityDataModel().getData(),None)

    # Com edição não salva, nada se descarta.
    daBase()
    editada=next(l for l in projeto.mapLayers().values() if l.name()==COBTER)
    editada.startEditing(); editada.deleteFeature(next(editada.getFeatures()).id())
    antes=len(c.log['mensagens'])
    abrir(c)
    c.check('com edição não salva: as camadas ficam, com o aviso',
            projeto.mapLayer(editada.id()) is not None and editada.isModified() and
            any('alterações não salvas' in m['texto'] for m in mensagens(c,antes,'warning')),mensagens(c,antes))
    editada.rollBack(); c.ctrl.qgis.cleanProject()

    # De volta à base, pelo Finalizar da avulsa.
    feitos=[]
    ctrl.guiFactory.makeRemoteProductionToolsDock=lambda controller,sap,obj=None:feitos.append(obj) or obj
    processos=[]
    ctrl.processingFactoryDsgTools=SimpleNamespace(
        createProcessing=lambda nome,controller:SimpleNamespace(run=lambda parametros:processos.append(nome)))
    c.rotas[FINALIZAR]=ok(cartao(tipo_situacao_atividade_id=4,aberta_desde=None))
    c.rotas[TRABALHO]=ok(None); c.rotas[PROXIMO]=ok({'tipo':'atividade','dados':c.estado.pacote()})
    del c.estilos[:]
    widget(c).endButton.click()
    c.check('finalizada a avulsa, a atividade da base entra com o painel dela e os estilos ligados',
            len(feitos)==1 and ctrl.getLooseActivity() is None and ctrl.sapActivity is not None and
            ctrl.sapActivity.getId()==101 and len(c.estilos)==1 and processos==['GenericSelectionToolParameters'],
            (len(feitos),len(c.estilos),processos))


def avulsa_tile(c):
    tile=ok({'tipo':'tile','dados':{'lote_id':9,'lote':'Anotação Sul'}})
    for rotulo,aberto in (('tile aberto',tile),('tile como próximo',ok(None))):
        c.rotas[TRABALHO]=aberto; c.rotas[PROXIMO]=tile
        antes=len(c.log['mensagens']); desde=len(c.estado.pedidos)
        painel=c.ctrl.loadDockWidget()
        c.check(rotulo+': diz o lote e o DSGEdit, sem painel',
                painel is None and c.ctrl.sapActivity is None and c.ctrl.getLooseActivity() is None and
                any('Anotação Sul' in m['texto'] and 'DSGEdit' in m['texto'] for m in mensagens(c,antes,'information')),
                mensagens(c,antes))
        c.check(rotulo+': nada se inicia na anotação',
                not [p for p in c.estado.pedidos[desde:] if '/anotacao/' in p['path']] and
                len(pedidos(c,PROXIMO,desde))==(0 if aberto is tile else 1),[p['path'] for p in c.estado.pedidos[desde:]])


def avulsa_servidor_antigo(c):
    from SAP_Operador.modules.sap.api.sapHttp import SapHttpError
    from SAP_Operador.modules.versionamento import andamento
    pacote=json.loads(json.dumps(c.estado.pacote()))
    # O servidor falso não tem as rotas novas: responde 404, como o SAP anterior à 3.81.0.
    modelo=c.sap.getActivity()
    c.check('trabalho aberto: a verifica, com o mesmo pacote',
            modelo is not None and modelo.getData()['dados']==pacote and len(pedidos(c,TRABALHO))==1 and len(pedidos(c,VERIFICA))==1,None)
    c.rotas[VERIFICA]=ok(None); c.rotas[INICIA]=ok(pacote)
    modelo=c.sap.getActivity()
    c.check('próximo: a inicia, com o mesmo pacote',
            modelo is not None and modelo.getData()['dados']==pacote and len(pedidos(c,INICIA))==1,None)
    c.rotas[TRABALHO]=(500,{'version':'3.81.0','success':False,'message':'Erro no servidor'})
    verificas=len(pedidos(c,VERIFICA))
    try:
        c.sap.getActivity(); erro=None
    except SapHttpError as error:
        erro=error
    c.check('outro erro da rota nova sobe, sem cair na antiga',
            erro is not None and erro.status==500 and len(pedidos(c,VERIFICA))==verificas,erro)
    c.check('o 409 de andamento do início se repete no proximo',
            andamento.repeats('inicia','http://x/api'+PROXIMO[4:]) and andamento.repeats('inicia','http://x/api'+INICIA[4:]),None)
