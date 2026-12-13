"""Prova da recarga dos campos (obra "o motor de versionamento versiona o modelo",
fase 2, atributo e classe acrescentados), no QGIS 4 real e sem interface.

Roda pela `prova_qgis.py` (o mesmo comando, com o nome do cenário), contra o
servidor falso deste diretório.

- `recarga_campos`: a atividade abre com a classe `cobter_massa_dagua_a`, o
  operador muda o nome de uma feição e desenha outra SEM salvar, e um estilo
  guardado na camada prende o mapa de valores da época. O lote sobe de revisão:
  campo novo obrigatório `situacao_fisica` (domínio próprio, valor inicial e
  padrão 9999), que o serviço lista NO COMEÇO dos campos da classe; valor novo 3
  no domínio `tipo_massa_dagua`; classe nova `infra_nova_p`, que o gerente pôs na
  subfase. O "Atualizar com o lote antes" (o caminho que não recusa buffer) sobe o
  clone e relê as camadas. Confere: o campo novo aparece na camada aberta, no fim,
  com os índices de antes intactos; a edição não salva sobrevive, na mesma feição e
  no mesmo campo; as feições existentes leem o valor inicial projetado; o campo
  novo abre com o mapa de valores do domínio dele e o domínio antigo mostra o
  código novo, também depois de voltar ao estilo guardado antes da subida; a
  mensagem diz os campos novos e que a classe nova está em "Carregar camadas"; a
  classe nova carrega pelo pacote relido; o salvamento grava a edição pendente com o
  valor inicial e a feição desenhada antes do campo com o padrão de feição nova.

Como reprova o código anterior (4.10.0): o provedor não relê os campos, a camada
fica sem `situacao_fisica`, e o pacote não é relido (a classe nova não carrega).
Controle negativo pela variável `SAP_PROVA_DEGRADAR`, uma por vez, cada uma tem de
reprovar: `recarga` (a sonda do modelo nunca acusa mudança), `ordem` (os campos na
ordem do serviço, com o novo no começo), `ids` (o cache novo sem a tabela
identidade -> fid), `editores` (o editor do modelo não vale sobre o do estilo),
`padrao` (a feição desenhada antes do campo vai sem o padrão), `mostrar` (o padrão
só aparece no salvamento, a feição desenhada mostra NULL até lá) e `pacote` (o
pacote não se relê depois da subida).

- `classe_recebida` (rodada 2, P12): a classe que o gerente cadastrou chega à
  atividade em curso no Atualizar; ver a docstring da função. Degradações:
  `chegada`, `pacote`, `leitura`, `apontamento` e `sessao`.

- `campo_virtual` (rodada 3): a recarga dos campos numa camada com campo virtual e
  campo de junção, que o QGIS põe depois dos do provedor; ver a docstring da função.
  Degradações: `ordem` e `mostrar`.

- `merge_aberto` (rodada 4, defeito C1 da prova ponta a ponta): a integração da
  atividade aberta no lote; ver a docstring da função. Degradações: `merge`,
  `painel`, `avisos`, `dispensadas` e `propria`.

- `decidir_de_novo` (rodada 5, SERVIDOR rodada 8): o aviso da sessão descartada no
  409 do Atualizar e do Finalizar, a frase do SAP marcada por `frase_do_sap` e a escolha
  relida do histórico de decisões na orientação da sessão; ver a docstring da função.
  Degradações: `avisos409`, `chave` e `lados`.
"""
import copy
import os
from types import SimpleNamespace

SCENARIOS=('recarga_campos','classe_recebida','campo_virtual','merge_aberto','decidir_de_novo')

COBTER='cobter_massa_dagua_a'
NOVA='infra_nova_p'
CAMPO='situacao_fisica'


def run(name,check,log,context):
    falhas=[]

    def ver(nome,condicao,detalhe=None):
        try:
            check(nome,condicao,detalhe)
        except AssertionError as error:
            falhas.append(str(error))
    c=SimpleNamespace(check=ver,log=log,**context)
    globals()[name](c)
    if falhas:
        raise AssertionError('{0} verificação(ões) falharam: {1}'.format(len(falhas),' | '.join(falhas)[:3000]))


def degradar(nome):
    from SAP_Operador.modules.versionamento import provider as versioning
    from SAP_Operador.modules.versionamento.native_cache import NativeCache
    from SAP_Operador.modules.sap.controllers.remoteSapCtrl import RemoteSapCtrl
    if nome=='recarga':
        versioning.probe_model=lambda connection,service,repo,generation:None
    elif nome=='ordem':
        versioning.field_order=lambda old,fresh:list(fresh.values())
    elif nome=='ids':
        NativeCache.adopt_ids=lambda self,other:0
    elif nome=='editores':
        versioning.apply_model_widgets=lambda layer:0
    elif nome=='padrao':
        versioning.DsgVersioningProvider._write_default=lambda self,spec,label:None
        versioning.DsgVersioningProvider.model_default=lambda self,name:(False,None)
    elif nome=='mostrar':
        versioning.fill_born_before=lambda layer,provider:0
    elif nome=='pacote':
        RemoteSapCtrl.refreshActivityPackage=lambda self:False
    elif nome=='leitura':
        versioning.reapply_read_only=lambda layer,novos=None:0
    elif nome=='apontamento':
        from SAP_Operador.modules.qgis.qgisApi import QgisApi
        original=QgisApi.setFieldsReadOnly
        QgisApi.setFieldsReadOnly=lambda self,ids,nomes,valor:original(self,ids,[n for n in nomes if n!='descricao'],valor)
    elif nome=='sessao':
        from SAP_Operador.modules.versionamento import evolucao
        evolucao.classes_aguardando_sessao_da_resposta=lambda dados:[]
    elif nome=='merge':
        from SAP_Operador.modules.versionamento import evolucao
        evolucao.sessao_aberta_da_resposta=lambda dados:None
    elif nome=='painel':
        RemoteSapCtrl.resolveVersioningConflict=lambda self,*a,**k:False
    elif nome=='avisos':
        from SAP_Operador.modules.versionamento import evolucao
        evolucao.avisos_sessao_da_resposta=lambda dados:[]
    elif nome=='dispensadas':
        from SAP_Operador.modules.versionamento import evolucao
        evolucao.classes_dispensadas_da_resposta=lambda dados:[]
    elif nome=='propria':
        from SAP_Operador.modules.versionamento import evolucao
        evolucao.frase_propria_do_sap=lambda codigo,mensagem,dados=None:None
    elif nome=='avisos409':
        RemoteSapCtrl.refusalData=staticmethod(lambda error:{})
    elif nome=='chave':
        from SAP_Operador.modules.versionamento import evolucao
        original=evolucao.frase_propria_do_sap
        evolucao.frase_propria_do_sap=lambda codigo,mensagem,dados=None:original(codigo,mensagem,None)
    elif nome=='lados':
        from SAP_Operador.modules.versionamento.conflitos import dialogo
        original=dialogo.decision_choice
        dialogo.decision_choice=lambda decision,item_sides=None,labels=None:original(decision,None,labels)
    elif nome=='chegada':
        from SAP_Operador.modules.versionamento import evolucao
        RemoteSapCtrl.cloneDatasets=lambda self:None
        evolucao.classes_recebidas_da_resposta=lambda dados:None
        evolucao.classes_aguardando_da_resposta=lambda dados:[]
    elif nome:
        raise SystemExit('degradação desconhecida: '+nome)


def camada(project,nome):
    from qgis.core import QgsVectorLayer
    return next((l for l in project.mapLayers().values() if isinstance(l,QgsVectorLayer) and l.name()==nome),None)


def fid_de(layer,dsg_id):
    index=layer.fields().indexOf('dsg_id')
    return next((f.id() for f in layer.getFeatures() if f.attribute(index)==dsg_id),None)


def mapa(layer,nome):
    """Os códigos (texto) do ValueMap do campo `nome` na camada, ou None sem ValueMap."""
    index=layer.fields().indexOf(nome)
    if index<0: return None
    setup=layer.editorWidgetSetup(index)
    if setup.type()!='ValueMap': return None
    codigos=[]
    for item in setup.config().get('map') or []:
        codigos.extend(str(v) for v in item.values())
    return codigos


def recarga_campos(c):
    from qgis.core import QgsGeometry,QgsVectorLayerUtils,QgsPointXY
    from SAP_Operador.modules.versionamento import provider as versioning
    import servidor_falso
    degradar(os.environ.get('SAP_PROVA_DEGRADAR',''))
    e=c.estado
    c.ctrl.sapActivity=c.sap.getActivity()
    c.ctrl.loadActivityLayers()
    layer=camada(c.project,COBTER)
    c.check('camada aberta pelo provedor',layer is not None and layer.isValid() and layer.providerType()==versioning.PROVIDER_KEY)
    provedor_antes=layer.dataProvider().fields().names()
    indice_nome=layer.fields().indexOf('nome')
    c.check('o domínio antigo abre sem o código 3','3' not in (mapa(layer,'tipo_massa_dagua') or []),mapa(layer,'tipo_massa_dagua'))
    # O estilo guardado na camada antes da subida (como o `addStyleFromLayer` de
    # `loadMapLayerStyles`): leva o mapa de valores da época.
    layer.styleManager().addStyleFromLayer('antes_da_subida')
    # Edição não salva: o nome de uma feição e uma feição desenhada.
    c.check('edição começa',layer.startEditing())
    fid1=fid_de(layer,e.f1)
    c.check('nome mudado no buffer',layer.changeAttributeValue(fid1,indice_nome,'Lago A pendente'))
    nova=QgsVectorLayerUtils.createFeature(layer,QgsGeometry.fromPolygonXY([[QgsPointXY(-50.95,-29.99),QgsPointXY(-50.94,-29.99),
                                                                             QgsPointXY(-50.94,-29.98),QgsPointXY(-50.95,-29.99)]]),
                                         {indice_nome:'Lago desenhado antes'})
    c.check('feição desenhada no buffer',layer.addFeature(nova))
    nova_id=nova.attribute(layer.fields().indexOf('dsg_id'))
    # O lote sobe de revisão: campo novo, valor novo de domínio e classe nova.
    e.rev_lote=2; e.rev_base=2
    e.mudancas_modelo=[
        {'kind':'field_added','class':COBTER,'field':CAMPO,'domain':CAMPO,'code':None,'destructive':False,'step':None},
        {'kind':'value_added','class':None,'field':None,'domain':'tipo_massa_dagua','code':'3','destructive':False,'step':None},
        {'kind':'class_added','class':NOVA,'field':None,'domain':None,'code':None,'destructive':False,'step':None}]
    ponto={'id':'00000000-0000-4000-8000-00000000a001','properties':{'nome':'Ponte nova'},
           'geometry':{'type':'Point','coordinates':[-50.97,-29.99]}}

    def subir(est):
        est.dominios_extra[CAMPO]=[{'code':0,'label':'Desconhecida (0)'},{'code':1,'label':'Operacional (1)'},
                                   {'code':9999,'label':'A SER PREENCHIDO (9999)'}]
        est.acrescentar_campo(COBTER,{'name':CAMPO,'kind':'integer','nullable':False},9999,
                              {'domain':CAMPO,'default':{'value':9999}},posicao=0)
        est.acrescentar_valor('tipo_massa_dagua',3,'Lagoa (3)')

    def ampliar(est):
        # A subida não cria a classe no clone (Desvios da MOTOR): o gerente a cadastrou
        # na subfase, e a ampliação do clone a traz no mesmo Atualizar (P12). O SAP não
        # diz a lista: o plugin a lê nos datasets do clone.
        est.acrescentar_classe({'name':NOVA,'geometry_type':'Point','srid':4674,'z':False,
                                'fields':[{'name':'nome','kind':'text','nullable':True}]},[ponto])
        est.camadas_extra=[{'schema':'edgv','nome':NOVA}]
    e.ao_subir=subir; e.ao_atualizar=ampliar
    antes=len(c.log['mensagens'])
    resposta=c.ctrl.settleUpdate(c.sap.updateVersionedActivity(None,onSettled=c.ctrl.settleUpdate))
    msgs=' '.join(m['texto'] for m in c.log['mensagens'][antes:])
    c.check('o clone subiu de revisão',resposta.get('atualizado') and e.rev_clone==2,(resposta,e.rev_clone))
    provedor=layer.dataProvider().fields().names()
    c.check('o campo novo aparece na camada aberta, no fim, com os índices de antes intactos',
            provedor==provedor_antes+[CAMPO] and layer.fields().indexOf(CAMPO)>=0 and layer.fields().indexOf('nome')==indice_nome,
            (provedor_antes,provedor,layer.fields().names()))
    buffer=layer.editBuffer()
    mudadas=buffer.changedAttributeValues() if buffer is not None else {}
    c.check('a edição não salva sobrevive: a camada segue em edição, com a mesma mudança no mesmo campo e a feição desenhada',
            layer.isEditable() and layer.isModified() and mudadas.get(fid1,{}).get(indice_nome)=='Lago A pendente' and
            len(buffer.addedFeatures())==1,
            ({k:dict(v) for k,v in mudadas.items()},len(buffer.addedFeatures()) if buffer else None))
    f1=layer.getFeature(fid1)
    c.check('a feição editada mostra a edição pendente e o valor inicial do campo novo',
            f1.attribute('nome')=='Lago A pendente' and f1.attribute(CAMPO)==9999,(f1.attribute('nome'),f1.attribute(CAMPO)))
    f2=layer.getFeature(fid_de(layer,e.f2))
    c.check('a feição antiga lê o valor inicial projetado',f2.attribute(CAMPO)==9999 and f2.attribute('nome')=='Lago B',
            (f2.attribute('nome'),f2.attribute(CAMPO)))
    c.check('o campo novo abre com o mapa de valores do domínio dele',sorted(mapa(layer,CAMPO) or [])==['0','1','9999'],
            mapa(layer,CAMPO))
    c.check('o domínio antigo mostra o código novo mesmo com o estilo guardado',
            '3' in (mapa(layer,'tipo_massa_dagua') or []),mapa(layer,'tipo_massa_dagua'))
    c.check('a mensagem diz o campo novo e a classe recebida em "Carregar camadas"',
            'Campos novos nas camadas abertas' in msgs and COBTER+' ('+CAMPO+')' in msgs and
            'Classe recebida neste Atualizar, disponível em "Carregar camadas": '+NOVA in msgs,msgs)
    # A feição como o formulário e a tabela de atributos a leem (pela camada, com o buffer).
    adicionadas=list(layer.editBuffer().addedFeatures()) if layer.editBuffer() else []
    desenhada_agora=layer.getFeature(adicionadas[0]) if adicionadas else None
    indice_campo=layer.fields().indexOf(CAMPO)
    valor_agora=(desenhada_agora.attributes()[indice_campo]
                 if desenhada_agora is not None and 0<=indice_campo<len(desenhada_agora.attributes()) else 'ausente')
    c.check('a feição desenhada antes da subida já mostra o padrão de feição nova no campo novo, sem salvar',
            valor_agora==9999 and not layer.editBuffer().changedAttributeValues().get(adicionadas[0]),
            None if desenhada_agora is None else (desenhada_agora.attributes(),valor_agora))
    # O estilo guardado antes da subida, trocado depois: o editor do modelo vale.
    layer.styleManager().setCurrentStyle('antes_da_subida')
    c.check('voltar ao estilo guardado antes da subida mantém o código novo e o mapa do campo novo',
            '3' in (mapa(layer,'tipo_massa_dagua') or []) and sorted(mapa(layer,CAMPO) or [])==['0','1','9999'],
            (mapa(layer,'tipo_massa_dagua'),mapa(layer,CAMPO)))
    # A classe nova, pelo pacote relido.
    c.check('o pacote relido lista a classe nova',NOVA in c.ctrl.getActivityLayerNames(),c.ctrl.getActivityLayerNames())
    c.ctrl.loadActivityLayersByNames([NOVA])
    ponte=camada(c.project,NOVA)
    c.check('a classe nova carrega pelo provedor, com a feição dela',
            ponte is not None and ponte.isValid() and ponte.providerType()==versioning.PROVIDER_KEY and ponte.featureCount()==1,
            None if ponte is None else (ponte.isValid(),ponte.featureCount()))
    # O salvamento: a edição pendente com o valor inicial; a desenhada com o padrão.
    salvos=len(e.saves)
    ok=layer.commitChanges()
    gravada=e.features[COBTER].get(e.f1) or {}
    desenhada=e.features[COBTER].get(str(nova_id)) or {}
    c.check('o salvamento grava a edição pendente com o valor inicial e a feição desenhada antes do campo com o padrão',
            ok and len(e.saves)==salvos+1 and gravada.get('properties',{}).get('nome')=='Lago A pendente' and
            gravada['properties'].get(CAMPO)==9999 and desenhada.get('properties',{}).get(CAMPO)==9999 and
            desenhada['properties'].get('nome')=='Lago desenhado antes',
            (ok,layer.commitErrors(),gravada.get('properties'),desenhada.get('properties')))
    c.log['recarga']={'provedor_antes':provedor_antes,'provedor_depois':provedor,
                      'pedidos_modelo':sum(1 for p in e.pedidos if p['path'].endswith('/model')),
                      'relato':layer.dataProvider().model_refresh}
    del servidor_falso


ESPERA='infra_cadastrada_p'
APONTAMENTO='aux_revisao_p'
CAMPO_APONTAMENTO='observacao_revisao'
# A camada de apontamento que chega pela ampliação (na Correção, só as duas colunas de
# resposta se editam) e a classe que espera a integração em curso terminar.
APONTAMENTO_NOVO='aux_apontamento_novo_p'
SESSAO='infra_sessao_p'
LIVRES=('justificativa','situacao_correcao')


def classe_recebida(c):
    """A atividade de revisão (etapa 3) abre `cobter_massa_dagua_a` e a camada de
    apontamento `aux_revisao_p`, em que só a justificativa e a situação da correção se
    editam. O operador muda o nome de uma feição de `cobter_massa_dagua_a` SEM salvar.
    O lote sobe de revisão (campo novo `observacao_revisao` em `aux_revisao_p`) e já
    recebeu a classe `infra_nova_p`, que o gerente cadastrou na subfase; o Atualizar sobe
    o clone e o amplia (P12). Confere: a mensagem diz a classe recebida; o pacote relido
    a lista e ela carrega, com a feição dela; a edição pendente na outra camada
    sobrevive; o campo novo da camada de apontamento nasce somente leitura, e os dois
    campos livres seguem editáveis, também depois de trocar o estilo. A camada de
    apontamento RECEBIDA (`aux_apontamento_novo_p`) carrega como a de antes: somente
    leitura fora das duas colunas de resposta. Um segundo Atualizar, com a ampliação
    que esperou a integração em curso (`ampliacao.aguardando_sessao`), e o Finalizar
    com a mesma espera dizem cada um a sua frase. Reprova a 4.10.0 (nenhuma frase de
    classe recebida, o pacote não se relê) e as degradações `chegada` (o plugin não lê
    os datasets do clone), `pacote`, `leitura` (o somente leitura não se reaplica),
    `apontamento` (a camada de apontamento sem as travas da Correção) e `sessao` (a
    espera da integração em curso ignorada)."""
    from SAP_Operador.modules.versionamento import provider as versioning
    degradar(os.environ.get('SAP_PROVA_DEGRADAR',''))
    e=c.estado

    def revisao(dados):
        dados['atividade']['tipo_etapa_id']=3
        return dados
    e.ajuste=revisao
    c.ctrl.sapActivity=c.sap.getActivity()
    c.ctrl.loadActivityLayers()
    layer=camada(c.project,COBTER); apontamento=camada(c.project,APONTAMENTO)
    c.check('as duas camadas abertas pelo provedor',layer is not None and apontamento is not None and
            apontamento.providerType()==versioning.PROVIDER_KEY,
            [l.name() for l in c.project.mapLayers().values()])
    if apontamento is None or layer is None: return
    c.check('a camada de apontamento guarda os campos livres',
            apontamento.customProperty(versioning.FREE_FIELDS_PROPERTY) is not None,
            apontamento.customProperty(versioning.FREE_FIELDS_PROPERTY))
    apontamento.styleManager().addStyleFromLayer('antes_da_subida')
    indice_nome=layer.fields().indexOf('nome')
    c.check('edição começa',layer.startEditing())
    fid1=fid_de(layer,e.f1)
    c.check('nome mudado no buffer',layer.changeAttributeValue(fid1,indice_nome,'Lago A pendente'))
    e.rev_lote=2; e.rev_base=2
    e.mudancas_modelo=[{'kind':'field_added','class':APONTAMENTO,'field':CAMPO_APONTAMENTO,'domain':None,'code':None,
                        'destructive':False,'step':None,'initial':None}]
    ponto={'id':'00000000-0000-4000-8000-00000000a002','properties':{'nome':'Ponte recebida'},
           'geometry':{'type':'Point','coordinates':[-50.97,-29.99]}}

    def subir(est):
        est.acrescentar_campo(APONTAMENTO,{'name':CAMPO_APONTAMENTO,'kind':'text','nullable':True},None)

    def ampliar(est):
        # Como o SAP 3.64.0: `dados.ampliacao` com as recebidas e as que esperam o lote
        # (a classe cadastrada na subfase que o lote ainda não recebeu).
        est.acrescentar_classe({'name':NOVA,'geometry_type':'Point','srid':4674,'z':False,
                                'fields':[{'name':'nome','kind':'text','nullable':True}]},[ponto])
        est.acrescentar_classe({'name':APONTAMENTO_NOVO,'geometry_type':'Point','srid':4674,'z':False,'fields':[
            {'name':'descricao','kind':'text','nullable':True},{'name':'subfase_id','kind':'integer','nullable':True},
            {'name':'situacao_correcao','kind':'integer','nullable':True},{'name':'justificativa','kind':'text','nullable':True}]},
            [{'id':'00000000-0000-4000-8000-00000000a003','geometry':{'type':'Point','coordinates':[-50.98,-29.99]},
              'properties':{'descricao':'apontada','subfase_id':7,'situacao_correcao':None,'justificativa':None}}])
        est.camadas_extra=[{'schema':'edgv','nome':NOVA},{'schema':'edgv','nome':ESPERA},
                           {'schema':'edgv','nome':APONTAMENTO_NOVO,'camada_apontamento':True,'atributo_filtro_subfase':'subfase_id',
                            'atributo_situacao_correcao':'situacao_correcao','atributo_justificativa_apontamento':'justificativa'}]
        return {'ampliacao':{'atualizacao_id':12,'classes_recebidas':['edgv.'+NOVA,'edgv.'+APONTAMENTO_NOVO],'ja_tinha':[],
                             'feicoes':2,'aguardando_lote':['edgv.'+ESPERA],'aviso':None}}
    e.ao_subir=subir; e.ao_atualizar=ampliar
    antes=len(c.log['mensagens'])
    resposta=c.ctrl.settleUpdate(c.sap.updateVersionedActivity(None,onSettled=c.ctrl.settleUpdate))
    msgs=' '.join(m['texto'] for m in c.log['mensagens'][antes:])
    c.check('o clone subiu e recebeu as classes',resposta.get('atualizado') and e.rev_clone==2 and
            resposta.get('classesRecebidas')==['edgv.'+NOVA,'edgv.'+APONTAMENTO_NOVO],(resposta.get('classesRecebidas'),e.rev_clone))
    c.check('a mensagem diz as classes recebidas em "Carregar camadas" e a cadastrada que espera o lote',
            'Classes recebidas neste Atualizar, disponíveis em "Carregar camadas": edgv.'+NOVA+', edgv.'+APONTAMENTO_NOVO+'.' in msgs and
            'Cadastrada na subfase, mas o gerente ainda não atualizou o lote: edgv.'+ESPERA+'.' in msgs and
            'iniciadas depois' not in msgs,msgs)
    buffer=layer.editBuffer()
    c.check('a edição pendente na outra camada sobrevive',
            layer.isEditable() and buffer is not None and
            buffer.changedAttributeValues().get(fid1,{}).get(indice_nome)=='Lago A pendente' and
            layer.getFeature(fid1).attribute('nome')=='Lago A pendente',
            None if buffer is None else {k:dict(v) for k,v in buffer.changedAttributeValues().items()})
    config=apontamento.editFormConfig()
    indice=apontamento.fields().indexOf(CAMPO_APONTAMENTO)
    livres=[apontamento.fields().indexOf(n) for n in ('justificativa','situacao_correcao')]
    c.check('o campo novo da camada de apontamento nasce somente leitura, e os campos livres seguem editáveis',
            indice>=0 and config.readOnly(indice) and all(i>=0 and not config.readOnly(i) for i in livres),
            (apontamento.fields().names(),indice,[config.readOnly(i) for i in livres] if indice>=0 else None))
    apontamento.styleManager().setCurrentStyle('antes_da_subida')
    config=apontamento.editFormConfig()
    c.check('trocar para o estilo guardado antes da subida mantém o campo novo somente leitura',
            indice>=0 and config.readOnly(indice) and all(not config.readOnly(i) for i in livres),
            [config.readOnly(i) for i in range(apontamento.fields().count())])
    c.check('o pacote relido lista a classe recebida',NOVA in c.ctrl.getActivityLayerNames(),c.ctrl.getActivityLayerNames())
    c.ctrl.loadActivityLayersByNames([NOVA])
    ponte=camada(c.project,NOVA)
    c.check('a classe recebida carrega pelo provedor, com a feição dela',
            ponte is not None and ponte.isValid() and ponte.providerType()==versioning.PROVIDER_KEY and ponte.featureCount()==1,
            None if ponte is None else (ponte.isValid(),ponte.featureCount()))
    # A camada de apontamento recebida: na Correção, como a de antes, só as duas colunas
    # de resposta se editam (o motor a recebe com a permissão da etapa).
    c.ctrl.loadActivityLayersByNames([APONTAMENTO_NOVO])
    recebida=camada(c.project,APONTAMENTO_NOVO)
    travas=None
    if recebida is not None:
        config=recebida.editFormConfig()
        travas={n:config.readOnly(i) for i,n in enumerate(recebida.fields().names())}
    c.check('a camada de apontamento recebida carrega somente leitura fora das duas colunas de resposta',
            recebida is not None and recebida.isValid() and recebida.providerType()==versioning.PROVIDER_KEY and
            recebida.customProperty(versioning.FREE_FIELDS_PROPERTY) is not None and
            all(travas[n] is (n not in LIVRES) for n in travas) and all(n in travas for n in LIVRES+('descricao',)),travas)
    # A ampliação que esperou a integração em curso: no Atualizar e no Finalizar.
    e.ao_atualizar=lambda est:{'ampliacao':{'atualizacao_id':None,'classes_recebidas':[],'ja_tinha':[],'feicoes':0,
                                            'aguardando_lote':[],'aguardando_sessao':['edgv.'+SESSAO],'aviso':None}}
    antes=len(c.log['mensagens'])
    resposta=c.ctrl.settleUpdate(c.sap.updateVersionedActivity(None,onSettled=c.ctrl.settleUpdate))
    msgs_sessao=' '.join(m['texto'] for m in c.log['mensagens'][antes:])
    c.check('o Atualizar diz a classe que espera a integração em curso terminar, e não que espera o lote',
            resposta.get('atualizado') and 'A classe edgv.'+SESSAO+' espera a integração em curso terminar' in msgs_sessao and
            'no primeiro Atualizar depois disso' in msgs_sessao and 'o gerente ainda não atualizou o lote: edgv.'+SESSAO not in msgs_sessao,
            msgs_sessao)
    e.ao_finalizar=lambda est:{'ampliacao':{'aguardando_sessao':['edgv.'+SESSAO]}}
    # Sem conflito na integração: o Finalizar conclui (os itens em conflito do servidor
    # falso são de outros cenários).
    e.items=[]
    try:
        final=c.sap.endActivity({'atividade_id':101,'sem_correcao':False})
    except Exception as error:
        final='exceção: '+str(error)
    c.check('o Finalizar diz a classe que ficou fora porque a integração em curso não terminou',
            isinstance(final,str) and final.startswith('Atividade finalizada com sucesso.') and
            'A classe edgv.'+SESSAO+' não foi recebida antes de integrar' in final,final)
    c.log['classe_recebida']={'campos_apontamento':apontamento.fields().names(),'mensagem':msgs,'travas_recebida':travas,
                              'mensagem_sessao':msgs_sessao,'finalizar':final}


VIRTUAL='nome_maiusculo'
JUNCAO='regiao'


def campo_virtual(c):
    """A camada aberta tem um campo virtual (expressão `upper("nome")`) e um campo de
    junção (`regiao`, de uma camada em memória ligada por `nome`), que o QGIS põe
    DEPOIS dos campos do provedor. O operador muda o nome de uma feição e desenha
    outra SEM salvar; o lote sobe de revisão com o campo novo `situacao_fisica`
    (padrão 9999), que entra no fim dos campos do provedor e empurra o virtual e o da
    junção uma posição. Confere: os campos ficam na ordem provedor, junção, virtual,
    com o novo no fim do provedor; a edição pendente segue no campo `nome`; a feição
    desenhada mostra no campo novo o padrão (e não o valor do campo virtual ou da
    junção que ocupava aquele índice antes) e o virtual e a junção certos; a feição
    editada mostra o virtual da edição pendente; o salvamento grava o padrão no campo
    novo da desenhada e nenhum campo virtual ou de junção vai ao serviço."""
    from qgis.core import (QgsField,QgsFeature,QgsGeometry,QgsPointXY,QgsVectorLayer,QgsVectorLayerJoinInfo,
                           QgsVectorLayerUtils)
    from qgis.PyQt.QtCore import QMetaType
    from SAP_Operador.modules.versionamento import provider as versioning
    degradar(os.environ.get('SAP_PROVA_DEGRADAR',''))
    e=c.estado
    c.ctrl.sapActivity=c.sap.getActivity()
    c.ctrl.loadActivityLayers()
    layer=camada(c.project,COBTER)
    c.check('camada aberta pelo provedor',layer is not None and layer.isValid() and layer.providerType()==versioning.PROVIDER_KEY)
    if layer is None: return
    # A junção: uma camada em memória com a região de cada nome.
    regioes=QgsVectorLayer('None?field=chave:string&field='+JUNCAO+':string','regioes','memory')
    feicoes=[]
    for chave,regiao in (('Lago A','Norte'),('Lago B','Sul'),('Lago desenhado antes','Leste'),('Lago A pendente','Oeste')):
        f=QgsFeature(regioes.fields()); f.setAttributes([chave,regiao]); feicoes.append(f)
    regioes.dataProvider().addFeatures(feicoes)
    c.project.addMapLayer(regioes)
    juncao=QgsVectorLayerJoinInfo()
    juncao.setJoinLayer(regioes); juncao.setJoinFieldName('chave'); juncao.setTargetFieldName('nome')
    juncao.setPrefix(''); juncao.setJoinFieldNamesSubset([JUNCAO]); juncao.setUsingMemoryCache(True)
    c.check('a junção entra na camada',layer.addJoin(juncao))
    layer.addExpressionField('upper("nome")',QgsField(VIRTUAL,QMetaType.Type.QString))
    nomes_antes=layer.fields().names()
    provedor_antes=layer.dataProvider().fields().names()
    # Depois do provedor: a junção e os campos de expressão (os do plugin, como
    # `area_otf`, e o acrescentado aqui por último).
    extras=nomes_antes[len(provedor_antes):]
    c.check('o QGIS põe a junção e os campos virtuais depois do provedor',
            nomes_antes[:len(provedor_antes)]==provedor_antes and extras[0]==JUNCAO and extras[-1]==VIRTUAL,nomes_antes)
    indice_nome=layer.fields().indexOf('nome')
    c.check('edição começa',layer.startEditing())
    fid1=fid_de(layer,e.f1)
    c.check('nome mudado no buffer',layer.changeAttributeValue(fid1,indice_nome,'Lago A pendente'))
    nova=QgsVectorLayerUtils.createFeature(layer,QgsGeometry.fromPolygonXY([[QgsPointXY(-50.95,-29.99),QgsPointXY(-50.94,-29.99),
                                                                             QgsPointXY(-50.94,-29.98),QgsPointXY(-50.95,-29.99)]]),
                                         {indice_nome:'Lago desenhado antes'})
    c.check('feição desenhada no buffer',layer.addFeature(nova))
    nova_id=nova.attribute(layer.fields().indexOf('dsg_id'))
    adicionadas=list(layer.editBuffer().addedFeatures())
    antes_desenhada=layer.getFeature(adicionadas[0]).attributes() if adicionadas else None
    e.rev_lote=2; e.rev_base=2
    e.mudancas_modelo=[{'kind':'field_added','class':COBTER,'field':CAMPO,'domain':None,'code':None,'destructive':False,'step':None}]

    def subir(est):
        est.acrescentar_campo(COBTER,{'name':CAMPO,'kind':'integer','nullable':False},9999,
                              {'default':{'value':9999}},posicao=0)
    e.ao_subir=subir
    resposta=c.ctrl.settleUpdate(c.sap.updateVersionedActivity(None,onSettled=c.ctrl.settleUpdate))
    c.check('o clone subiu de revisão',resposta.get('atualizado') and e.rev_clone==2,(resposta,e.rev_clone))
    nomes=layer.fields().names()
    c.check('os campos ficam na ordem provedor (com o novo no fim dele), junção, virtuais',
            nomes==provedor_antes+[CAMPO]+extras and layer.fields().indexOf('nome')==indice_nome,(nomes_antes,nomes))
    buffer=layer.editBuffer()
    mudadas=buffer.changedAttributeValues() if buffer is not None else {}
    c.check('a edição pendente segue no campo nome, e só nele',
            layer.isEditable() and {k:dict(v) for k,v in mudadas.items()}=={fid1:{indice_nome:'Lago A pendente'}},
            {k:dict(v) for k,v in mudadas.items()})
    i_campo=layer.fields().indexOf(CAMPO); i_juncao=layer.fields().indexOf(JUNCAO); i_virtual=layer.fields().indexOf(VIRTUAL)
    f1=layer.getFeature(fid1)
    c.check('a feição editada mostra a edição, o valor inicial, a junção e o virtual da edição',
            [f1.attribute(i) for i in (indice_nome,i_campo,i_juncao,i_virtual)]==['Lago A pendente',9999,'Oeste','LAGO A PENDENTE'],
            f1.attributes())
    adicionadas=list(layer.editBuffer().addedFeatures()) if layer.editBuffer() else []
    desenhada=layer.getFeature(adicionadas[0]) if adicionadas else None
    valores=None if desenhada is None else [desenhada.attribute(i) if 0<=i<len(desenhada.attributes()) else 'ausente'
                                             for i in (indice_nome,i_campo,i_juncao,i_virtual)]
    c.check('a feição desenhada mostra o padrão no campo novo, e a junção e o virtual certos',
            valores==['Lago desenhado antes',9999,'Leste','LAGO DESENHADO ANTES'],
            (antes_desenhada,None if desenhada is None else desenhada.attributes()))
    f2=layer.getFeature(fid_de(layer,e.f2))
    c.check('a feição antiga lê o valor inicial, a junção e o virtual',
            [f2.attribute(i) for i in (indice_nome,i_campo,i_juncao,i_virtual)]==['Lago B',9999,'Sul','LAGO B'],f2.attributes())
    salvos=len(e.saves)
    ok=layer.commitChanges()
    gravada=(e.features[COBTER].get(e.f1) or {}).get('properties') or {}
    nova_gravada=(e.features[COBTER].get(str(nova_id)) or {}).get('properties') or {}
    pedido=e.saves[-1] if len(e.saves)>salvos else None
    c.check('o salvamento grava a edição e o padrão da desenhada, sem campo virtual nem de junção',
            ok and pedido is not None and gravada.get('nome')=='Lago A pendente' and gravada.get(CAMPO)==9999 and
            nova_gravada.get(CAMPO)==9999 and nova_gravada.get('nome')=='Lago desenhado antes' and
            VIRTUAL not in nova_gravada and JUNCAO not in nova_gravada and VIRTUAL not in gravada and JUNCAO not in gravada,
            (ok,layer.commitErrors(),gravada,nova_gravada))
    c.log['campo_virtual']={'antes':nomes_antes,'depois':nomes,'desenhada_antes':[str(v) for v in antes_desenhada or []],
                            'gravada':gravada,'nova_gravada':nova_gravada}


DESCARTE=('A sessão de merge sessao-velha, com 2 decisão(ões) gravada(s), foi descartada: o clone mudou depois dela. Os '
          'conflitos dela que ainda existirem voltam numa sessão nova, e você os decide de novo.')
PROPRIA=('A sessão s-9 é desta atividade e tem decisão gravada: clique em Atualizar, que a aplica; a revisão do modelo e as '
         'classes novas vêm depois dela. Nada foi alterado.')


def merge_aberto(c):
    """A sessão de merge da atividade está aberta no lote (o Finalizar parou em conflito) e
    o gerente pôs uma classe nova no lote. O SAP 3.64.0 não puxa no Atualizar: responde 200
    com `sessao_id` nulo e `sessao_aberta`. Confere, com uma edição pendente e uma mudança
    do lote à espera do pull:
    - sem decisão: a resposta é aviso (nunca "atualizado"), com a frase do SAP de decidir e
      clicar em Finalizar, e a classe que não chega a este clone; o painel de conflitos abre
      na sessão do LOTE, com "Finalizar"; nada se puxou e a edição pendente segue;
    - decidida, com uma sessão velha descartada: a frase de clicar em Finalizar, nenhum
      painel novo, e o descarte numa caixa de aviso própria, de decisão a refazer;
    - a recusa `open_session` da própria atividade mostra a frase do SAP, e não a genérica;
    - o Finalizar diz a classe dispensada e o porquê, e o descarte em destaque.
    Reprova a 4.11.0 da rodada 3 e as degradações `merge`, `painel`, `avisos`,
    `dispensadas` e `propria`."""
    degradar(os.environ.get('SAP_PROVA_DEGRADAR',''))
    e=c.estado; sap=c.sap
    c.ctrl.sapActivity=sap.getActivity()
    c.ctrl.loadActivityLayers()
    layer=camada(c.project,COBTER)
    c.check('camada aberta',layer is not None and layer.isValid())
    if layer is None: return
    indice_nome=layer.fields().indexOf('nome')
    c.check('edição começa',layer.startEditing())
    fid1=fid_de(layer,e.f1)
    layer.changeAttributeValue(fid1,indice_nome,'Lago A pendente')
    # O lote mudou a feição f2: o pull a traria, e não pode trazer.
    mudada=copy.deepcopy(e.features[COBTER][e.f2]); mudada['properties']['nome']='Lago B do lote'
    e.pull_mudancas={COBTER:{e.f2:mudada}}
    e.sessao_repo=e.lote
    rev=e.rev_clone
    # 1. Sem decisão.
    e.merge_aberto={'decidida':False,'classes':['edgv.'+NOVA],'avisos':[]}
    antes=len(c.log['mensagens'])
    resposta=c.ctrl.settleUpdate(sap.updateVersionedActivity(None,onSettled=c.ctrl.settleUpdate))
    caixas=c.log['mensagens'][antes:]
    msgs=' '.join(m['texto'] for m in caixas)
    c.check('sem decisão: aviso, não atualização, com a frase do SAP e a classe que não chega a este clone',
            not resposta.get('atualizado') and resposta.get('aviso') and not resposta.get('erro') and
            'tem conflito aberto no lote: decida-o' in msgs and 'clique em' in msgs and 'Finalizar' in msgs and
            'Clone atualizado' not in msgs and
            'A classe edgv.'+NOVA+' não chega a este clone enquanto a integração da atividade estiver aberta' in msgs and
            any(m['tipo']=='warning' for m in caixas),(resposta.get('atualizado'),caixas))
    painel=getattr(sap,'conflictDialog',None)
    resolver=getattr(painel,'resolver',None)
    c.check('sem decisão: o painel de conflitos abre na sessão do LOTE, com "Finalizar"',
            painel is not None and painel.is_open() and getattr(resolver,'repo',None)==e.lote and
            getattr(resolver,'session',None)==e.sessao and painel.retry.text()=='Finalizar' and
            (getattr(sap,'lastConflict',None) or {}).get('repo_id')==e.lote and 'painel de conflitos' in msgs,
            (painel is not None and painel.is_open(),getattr(resolver,'repo',None),getattr(sap,'lastConflict',None)))
    f2=e.features[COBTER][e.f2]['properties']['nome']
    c.check('nada se puxou nem subiu, e a edição pendente segue',
            f2=='Lago B' and e.pull_mudancas and e.rev_clone==rev and layer.isEditable() and
            layer.getFeature(fid1).attribute('nome')=='Lago A pendente',(f2,e.rev_clone,rev))
    if painel is not None:
        try: painel.close()
        except RuntimeError: pass
    # 2. Decidida, com uma sessão velha descartada pelo SAP.
    sap.conflictDialog=None
    e.merge_aberto={'decidida':True,'classes':[],'avisos':[DESCARTE]}
    antes=len(c.log['mensagens'])
    resposta=c.ctrl.settleUpdate(sap.updateVersionedActivity(None,onSettled=c.ctrl.settleUpdate))
    caixas=c.log['mensagens'][antes:]
    msgs=' '.join(m['texto'] for m in caixas)
    c.check('decidida: a frase de clicar em Finalizar, sem painel novo e sem classe a dizer',
            not resposta.get('atualizado') and 'que você decidiu, está aberta no lote: clique em Finalizar' in msgs and
            getattr(sap,'conflictDialog',None) is None and 'não chega a este clone' not in msgs,(resposta.get('atualizado'),caixas))
    destaque=[m for m in caixas if m['tipo']=='warning' and m['titulo']=='Sessão de conflito: decisão a refazer']
    c.check('o descarte da sessão velha vem numa caixa de aviso própria, de decisão a refazer',
            len(destaque)==1 and DESCARTE in destaque[0]['texto'] and 'decide de novo' in destaque[0]['texto'],caixas)
    # 3. A recusa `open_session` da própria atividade: a frase do SAP.
    e.merge_aberto=None; e.recusa_modelo='open_session'; e.recusa_frase=PROPRIA
    antes=len(c.log['mensagens'])
    resposta=c.ctrl.settleUpdate(sap.updateVersionedActivity(None,onSettled=c.ctrl.settleUpdate))
    msgs=' '.join(m['texto'] for m in c.log['mensagens'][antes:])
    c.check('a recusa open_session da própria atividade mostra a frase do SAP, e não a genérica do plugin',
            not resposta.get('atualizado') and PROPRIA in msgs and '[open_session]' in msgs and
            'a atualização do modelo espera' not in msgs,msgs)
    e.recusa_modelo=None; e.recusa_frase=None
    # 4. O Finalizar aplica o merge: a classe dispensada e o descarte em destaque.
    e.items=[]; e.pull_mudancas={}
    e.ao_finalizar=lambda est:{'ampliacao':{'atualizacao_id':None,'classes_recebidas':[],'ja_tinha':[],'feicoes':0,'avisos':[],
                                            'aguardando_lote':[],'dispensadas':['edgv.'+NOVA],
                                            'aviso':'As classes edgv.'+NOVA+' não entraram no clone: o Finalizar aplicou a sessão de '
                                                    'merge '+est.sessao+', que encerra a atividade, e as atividades seguintes as '
                                                    'recebem do lote.'},
                               'avisos_sessao':[DESCARTE]}
    layer.rollBack()
    antes=len(c.log['mensagens'])
    try:
        final=sap.endActivity({'atividade_id':101,'sem_correcao':False})
    except Exception as error:
        final='exceção: '+str(error)
    caixas=c.log['mensagens'][antes:]
    c.check('o Finalizar diz a classe que este clone não recebeu e por quê',
            isinstance(final,str) and final.startswith('Atividade finalizada com sucesso.') and 'edgv.'+NOVA+' não entraram no clone' in final and
            'encerra a atividade' in final,final)
    c.check('o Finalizar mostra o descarte em destaque',
            any(m['tipo']=='warning' and m['titulo']=='Sessão de conflito: decisão a refazer' and DESCARTE in m['texto'] for m in caixas),
            caixas)
    c.log['merge_aberto']={'final':final}



def decidir_de_novo(c):
    """O SAP descartou uma sessão de conflito superada e o pull do mesmo pedido reabriu o
    conflito: o 409 do Atualizar (pull, a sessão no clone) e o do Finalizar (merge, no
    lote) trazem `avisos_sessao` nos `dados`. Confere, nos dois, a caixa "Sessão de
    conflito: decisão a refazer" com o aviso, junto com o painel de conflitos aberto. A
    recusa com `dados.frase_do_sap` fica com a frase do SAP, com o código no fim, também
    sem o fecho "Nada foi alterado." e fora da `open_session`. A escolha relida do
    histórico de decisões (`result_kind`) sai na orientação da sessão: no merge `ours` é o
    lote ("Outra edição"); no pull, o clone ("Minha edição"). Reprova a rodada 4 e as
    degradações `avisos409`, `chave` e `lados`."""
    from SAP_Operador.modules.versionamento.conflitos import dialogo
    from SAP_Operador.modules.versionamento import painel as painel_mod
    degradar(os.environ.get('SAP_PROVA_DEGRADAR',''))
    e=c.estado; sap=c.sap
    c.ctrl.sapActivity=sap.getActivity()
    c.ctrl.loadActivityLayers()
    # 1. O 409 do Atualizar: o pull reabriu o conflito no clone.
    e.sessao_repo=e.atividade; e.avisos_409=[DESCARTE]
    antes=len(c.log['mensagens'])
    resposta=c.ctrl.settleUpdate(sap.updateVersionedActivity(None,onSettled=c.ctrl.settleUpdate))
    caixas=c.log['mensagens'][antes:]
    painel=getattr(sap,'conflictDialog',None)
    destaque=[m for m in caixas if m['tipo']=='warning' and m['titulo']=='Sessão de conflito: decisão a refazer']
    c.check('o 409 do Atualizar mostra a caixa de decisão a refazer junto com o painel de conflitos',
            not resposta.get('atualizado') and len(destaque)==1 and DESCARTE in destaque[0]['texto'] and
            painel is not None and painel.is_open(),(resposta,caixas,painel is not None and painel.is_open()))
    if painel is not None:
        try: painel.close()
        except RuntimeError: pass
    sap.conflictDialog=None
    # 2. O 409 do Finalizar: o merge reabriu o conflito no lote.
    e.sessao_repo=e.lote
    antes=len(c.log['mensagens'])
    try:
        sap.endActivity({'atividade_id':101,'sem_correcao':False}); erro=None
    except Exception as error:
        erro=error
    caixas=c.log['mensagens'][antes:]
    painel=getattr(sap,'conflictDialog',None)
    destaque=[m for m in caixas if m['tipo']=='warning' and m['titulo']=='Sessão de conflito: decisão a refazer']
    c.check('o 409 do Finalizar mostra a caixa de decisão a refazer junto com o painel de conflitos',
            erro is not None and getattr(erro,'painelDeConflitos',False) and len(destaque)==1 and DESCARTE in destaque[0]['texto'] and
            painel is not None and painel.is_open(),(str(erro),caixas))
    if painel is not None:
        try: painel.close()
        except RuntimeError: pass
    sap.conflictDialog=None; e.avisos_409=(); e.items=[]
    # 3. A recusa com frase própria do SAP, marcada pela chave.
    frases={}
    for codigo,frase in (('class_unknown','O pai deste clone não tem as classes edgv.x_p: o gerente precisa atualizar o lote '
                                          '(Atualizar modelo do lote ou Receber classes, no Versionamento). Nada foi alterado.'),
                         ('open_session','A sessão s-9 é desta atividade e tem decisão gravada: clique em Finalizar, que a aplica '
                                         'e encerra a atividade.')):
        e.recusa_modelo=codigo; e.recusa_frase=frase; e.frase_do_sap=True
        antes=len(c.log['mensagens'])
        resposta=c.ctrl.settleUpdate(sap.updateVersionedActivity(None,onSettled=c.ctrl.settleUpdate))
        frases[codigo]=(frase,' '.join(m['texto'] for m in c.log['mensagens'][antes:]))
    e.recusa_modelo=None; e.recusa_frase=None; e.frase_do_sap=False
    c.check('a recusa com frase_do_sap fica com a frase do SAP e o código, também sem o fecho e fora da open_session',
            all(dita==frase+' ['+codigo+']' for codigo,(frase,dita) in frases.items()),frases)
    # 4. A escolha relida do histórico de decisões, na orientação da sessão.
    merge=painel_mod.sides('push'); pull=painel_mod.sides('pull')
    lidas=[dialogo.decision_choice({'result_kind':k,'outcome':'resolved'},lados)
           for lados in (merge,pull) for k in ('ours','theirs')]+\
          [dialogo.decision_choice({'result_kind':k},merge) for k in ('both','absent','state')]+\
          [dialogo.decision_choice({'outcome':'resolved'},merge)]
    c.check('a escolha relida: no merge ours é o lote (a outra edição), no pull é o clone (a minha)',
            lidas==['Outra edição','Minha edição','Minha edição','Outra edição','As duas (identidade nova)','Exclusão',
                    'Resultado editado','resolved'],lidas)
    historico=dialogo.DecisionsDialog(None,'f1',[{'at':'2026-12-03T10:00:00Z','nome':'Sd Teste','reason':'x',
                                                   'outcome':'resolved','result_kind':'ours'}],pull)
    c.check('o histórico de decisões mostra a escolha relida na coluna Escolha',
            historico.table.item(0,2).text()=='Minha edição',historico.table.item(0,2).text())
    historico.done(0)
