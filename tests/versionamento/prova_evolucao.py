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

- `perda_atualizar` (fase 3, roteiro declarado, 4.12.0): a subida que troca o domínio
  de `tipo_massa_dagua` e tira `observacao` perde edição não integrada; o operador
  não aceita (nada muda, a medida e a saída), aceita no diálogo real (a medida por
  classe ANTES, o motivo curto recusado), e a camada com edição pendente fica no
  modelo de antes, recusa salvar a edição no campo de domínio trocado e a feição
  desenhada, salva a outra no estado do modelo novo e segue o modelo depois de
  descartar e recarregar. Degradações: `dominio`, `guarda`, `medida`, `recibo` e
  `cabeca`.

- `perda_dominio` (fase 3): só a troca de domínio, com os códigos que se repetem nos
  dois domínios; a edição pendente do tipo não se grava no domínio novo (a 4.11.0 a
  gravava em silêncio, com outro significado). Degradação: `dominio`.

- `perda_finalizar` (fase 3): a recusa `script_invalid` com as pendências `todo` no
  Atualizar; o Finalizar com perda não aceita (aviso, nada muda, a atividade segue) e
  aceita com a medida que mudou na aplicação (o diálogo reabre com a medida nova).
  Degradações: `roteiro` e `remedir`.

- Fase 4 (classe e geometria, 4.13.0): `classe_renomeada`, `classe_retirada`,
  `classe_dividida`, `geometria_trocada` e `precisao_quantizada`; ver a docstring de
  cada uma. Degradações: `destino`, `identidade`, `geometria` e `precisao`.

- Linha de produção editável (4.14.0, SAP 3.67.0): `escrita_perdida` (a camada que o
  gerente tira da subfase trava no Atualizar; a com edição não salva fica com ela até o
  operador descartar; a posta de volta se libera; o projeto reaberto e o Finalizar) e
  `escrita_perdida_conflito` (o `permissoes` no 409 do Atualizar e do Finalizar); ver a
  docstring de cada uma. Degradações: `escrita`, `pendente`, `liberar`, `reabrir` e
  `trava409`.
"""
import copy
import os
from types import SimpleNamespace

SCENARIOS=('recarga_campos','classe_recebida','campo_virtual','merge_aberto','decidir_de_novo',
           'perda_atualizar','perda_dominio','perda_finalizar','perda_base',
           'classe_renomeada','classe_retirada','classe_dividida','geometria_trocada','precisao_quantizada',
           'escrita_perdida','escrita_perdida_conflito')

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
    # Diagnóstico do cenário que trava: `SAP_PROVA_DESPEJO=<segundos>` despeja as pilhas
    # de todas as threads em `SAP_PROVA_DESPEJO_ARQUIVO` e encerra.
    if os.environ.get('SAP_PROVA_DESPEJO'):
        import faulthandler
        destino=open(os.environ.get('SAP_PROVA_DESPEJO_ARQUIVO') or os.devnull,'w')
        faulthandler.dump_traceback_later(int(os.environ['SAP_PROVA_DESPEJO']),exit=True,file=destino)
        faulthandler.enable(file=destino,all_threads=True)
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
    elif nome=='dominio':
        versioning.field_domain=lambda rules,name:None
    elif nome=='guarda':
        versioning.DsgVersioningProvider._stuck=property(lambda self:None,lambda self,valor:None)
    elif nome=='medida':
        from SAP_Operador.modules.versionamento import evolucao
        evolucao.texto_perda_nao_aceita=lambda dados=None,acao='Atualizar':evolucao.PERDA_NAO_ACEITA
    elif nome=='recibo':
        from SAP_Operador.modules.versionamento import evolucao
        evolucao.texto_perda_aceita=lambda relatorio,recibo=None,motivo=None:''
    elif nome=='cabeca':
        from SAP_Operador.modules.versionamento import evolucao
        # O cabeçalho da 4.11.0: sem "Nada mudou ainda" e sem a medida que mudou.
        evolucao.texto_perdas=lambda total,mostradas,acao='Atualizar',por_classe=False,gerente=False,mudou=False:\
            str(total)+' valores de edições não integradas se perdem na revisão nova do modelo.'
    elif nome=='roteiro':
        from SAP_Operador.modules.versionamento import evolucao
        evolucao._detalhe_roteiro=lambda codigo,dados:''
    elif nome=='amostra':
        from SAP_Operador.modules.versionamento import evolucao
        evolucao.amostra_da_recusa=lambda dados:[]
    elif nome=='soma':
        from SAP_Operador.modules.versionamento import evolucao
        # A entrega de 2026-12-13: a classe e a amostra do 409 lidas como a perda do aceite.
        original=evolucao.medida_do_aceite
        def medida(fonte):
            m=original(fonte)
            if isinstance(fonte,dict) and isinstance(fonte.get('perdas'),list) and 'losses' not in fonte:
                m['por_classe']=evolucao._contagem_por_classe(fonte['perdas'])
                m['amostra']=evolucao.amostra_da_recusa(fonte)
            return m
        evolucao.medida_do_aceite=medida
    elif nome=='regra':
        from SAP_Operador.modules.versionamento import evolucao
        evolucao.avisos_de_regra=lambda fonte:[]
    elif nome=='base':
        from SAP_Operador.modules.versionamento import evolucao
        evolucao.texto_perda_da_base=lambda base,gerente=False:''
    elif nome=='remedir':
        from SAP_Operador.modules.versionamento import evolucao
        evolucao.medida_da_perda=lambda dados:(0,[])
    elif nome=='destino':
        # O plugin sem o destino das classes: nem o relatório, nem o pacote, nem a lista.
        from SAP_Operador.modules.versionamento import evolucao
        evolucao.destinos_de_classe=lambda fonte:{}
        versioning.class_fate=lambda service,repo,dataset,datasets=():{'acao':'retirada','para':[],'motivo':None}
    elif nome=='identidade':
        from SAP_Operador.modules.versionamento import evolucao
        evolucao.medida_identidade=lambda fonte:None
    elif nome=='geometria':
        versioning.DsgVersioningProvider._geometry_moved=lambda self,spec:None
    elif nome=='precisao':
        versioning.DsgVersioningProvider._degrees7=lambda self:False
    elif nome=='chegada':
        from SAP_Operador.modules.versionamento import evolucao
        RemoteSapCtrl.cloneDatasets=lambda self:None
        evolucao.classes_recebidas_da_resposta=lambda dados:None
        evolucao.classes_aguardando_da_resposta=lambda dados:[]
    elif nome=='escrita':
        # O plugin que ignora o `permissoes` (a 4.13.0 contra o SAP 3.67.0).
        RemoteSapCtrl.applyWriteLoss=lambda self,dados,quando='atualizar',travar=True:{}
    elif nome=='pendente':
        # A edição não salva descartada sem o operador decidir.
        original=versioning.lose_write
        def descartar(layer,text):
            if layer.isEditable(): layer.rollBack()
            return original(layer,text)
        versioning.lose_write=descartar
    elif nome=='liberar':
        versioning.regain_write=lambda layer:False
    elif nome=='reabrir':
        versioning.reapply_lost_write=lambda layer:False
    elif nome=='trava409':
        RemoteSapCtrl.showWriteLoss=lambda self,dados,quando='atualizar',parent=None:''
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


# Fase 3 (roteiro declarado) -----------------------------------------------------------

OBS='observacao'
TIPO='tipo_massa_dagua'
DOMINIO_NOVO='tipo_massa_dagua_v2'
MOTIVO='  O roteiro da EDGV 0.21.0 troca o domínio do tipo e tira a observação  '


def _dialogo_real(painel_mod,visto,motivos):
    """Troca `LossDialog.exec` por um que, já aberto (QTimer no laço do diálogo), lê o
    cabeçalho e a tabela, tenta o motivo curto e aceita com o seguinte de `motivos` (None:
    clica "Não aceitar"). Devolve a função que desfaz a troca."""
    from qgis.PyQt import QtWidgets
    from qgis.PyQt.QtCore import QTimer
    original=painel_mod.LossDialog.exec

    def exec_(dialog):
        def agir():
            visto.append({'cabeca':dialog.findChild(QtWidgets.QLabel,'modelLossHeader').text(),
                          'colunas':[dialog.table.horizontalHeaderItem(i).text() for i in range(dialog.table.columnCount())],
                          'tabela':[[dialog.table.item(r,col).text() if dialog.table.item(r,col) else ''
                                     for col in range(dialog.table.columnCount())] for r in range(dialog.table.rowCount())],
                          'amostra':[[dialog.sample.item(r,col).text() if dialog.sample.item(r,col) else ''
                                      for col in range(dialog.sample.columnCount())] for r in range(dialog.sample.rowCount())]
                                     if getattr(dialog,'sample',None) is not None and not dialog.sample.isHidden() else [],
                          'legenda':dialog.sampleLabel.text() if getattr(dialog,'sampleLabel',None) is not None else '',
                          'base':dialog.baseInfo.text() if getattr(dialog,'baseInfo',None) is not None and not dialog.baseInfo.isHidden() else '',
                          # Fase 4: as feições que mudam de classe e as sem destino (4.13.0).
                          'identidade':(lambda l:l.text() if l is not None and not l.isHidden() else '')(
                              dialog.findChild(QtWidgets.QLabel,'modelLossIdentity'))})
            motivo=motivos.pop(0) if motivos else None
            if motivo is None:
                next(b for b in dialog.findChildren(QtWidgets.QPushButton) if b.objectName()=='modelLossReject').click()
                return
            dialog.reason.setPlainText('curto'); dialog.acceptButton.click()
            visto[-1]['curto']=(dialog.isVisible(),not dialog.problem.isHidden(),dialog.problem.text())
            dialog.reason.setPlainText(motivo); dialog.acceptButton.click()
        QTimer.singleShot(0,agir)
        return original(dialog)
    painel_mod.LossDialog.exec=exec_
    return lambda:setattr(painel_mod.LossDialog,'exec',original)


def perda_atualizar(c):
    """A subida do modelo com perda no "Atualizar com o lote antes" (o caminho que não recusa
    buffer). A revisão r2 troca o domínio de `tipo_massa_dagua` (1 vai a 9999, 2 vai a 20) e
    tira `observacao`, e perde 2 valores de edição não integrada. Confere: (1) não aceitar
    não muda nada, e a frase diz a medida por classe e a saída (a atividade segue em execução
    no modelo de antes); (2) o diálogo REAL mostra a medida por classe antes, recusa o motivo
    curto sem fechar e aceita o bom; o pedido se repete com `aceitar_perda` e a frase diz a
    perda por classe, o motivo e o recibo; (3) a camada com edição pendente fica no modelo de
    antes, também pela troca de domínio; (4) o salvamento recusa, antes de enviar, a edição no
    campo de domínio trocado; desfeita ela, salva a outra com o estado do modelo novo (o
    servidor falso recusa campo a mais ou a menos, como o codec do motor); (5) a feição
    desenhada na camada parada não se salva; (6) descartadas as edições, a recarga segue o
    modelo novo (sem `observacao`, o mapa do domínio novo, o valor regravado). Reprova a
    4.11.0 e as degradações `dominio`, `guarda`, `medida`, `recibo`, `cabeca` e `amostra`."""
    from qgis.core import QgsGeometry,QgsVectorLayerUtils,QgsPointXY
    from SAP_Operador.modules.versionamento import painel as painel_mod
    degradar(os.environ.get('SAP_PROVA_DEGRADAR',''))
    e=c.estado; sap=c.sap
    e.campos_estritos=True
    # r1 já tem `observacao` (o campo que a r2 tira).
    e.acrescentar_campo(COBTER,{'name':OBS,'kind':'text','nullable':True},'antiga')
    c.ctrl.sapActivity=sap.getActivity()
    c.ctrl.loadActivityLayers()
    layer=camada(c.project,COBTER)
    c.check('camada aberta com observacao e o domínio de antes (1 e 2)',
            layer is not None and OBS in layer.fields().names() and {'1','2'}<=set(mapa(layer,TIPO) or []),
            None if layer is None else (layer.fields().names(),mapa(layer,TIPO)))
    indice_nome=layer.fields().indexOf('nome'); indice_tipo=layer.fields().indexOf(TIPO)
    fid1=fid_de(layer,e.f1); fid3=fid_de(layer,e.f3)
    # Edição não salva: o nome de f3 (campo que a r2 não toca) e, por último, o tipo de f1
    # (o campo cujo domínio a r2 troca: o 2 de antes, Represa, viraria outro valor).
    c.check('edição começa',layer.startEditing())
    c.check('nome de f3 no buffer',layer.changeAttributeValue(fid3,indice_nome,'Lago C pendente'))
    c.check('tipo de f1 no buffer',layer.changeAttributeValue(fid1,indice_tipo,2))
    e.rev_lote=2; e.rev_base=2
    e.mudancas_modelo=[
        {'kind':'domain_swapped','class':COBTER,'field':TIPO,'domain':DOMINIO_NOVO,'code':None,'destructive':True,'step':0},
        {'kind':'field_removed','class':COBTER,'field':OBS,'domain':None,'code':None,'destructive':True,'step':1}]
    e.passos_modelo=[{'index':0,'op':'swap_domain','rows_rewritten':3,'losses':1,'unintegrated_losses':1},
                     {'index':1,'op':'remove_field','rows_rewritten':3,'losses':1,'unintegrated_losses':1}]
    e.perdas_modelo=[{'class':COBTER,'dsg_id':e.f1,'step':0,'field':TIPO,'before':'1','after':'9999','unintegrated':True},
                     {'class':COBTER,'dsg_id':e.f3,'step':1,'field':OBS,'before':'"antiga"','after':None,'unintegrated':True}]

    def subir(est):
        est.trocar_dominio(COBTER,TIPO,DOMINIO_NOVO,[{'code':20,'label':'Represa (20)'},{'code':9999,'label':'A SER PREENCHIDO (9999)'}],
                           {'1':9999,'2':20})
        est.retirar_campo(COBTER,OBS)
    e.ao_subir=subir
    # (1) Não aceitar.
    vistos=[]
    painel_mod.set_loss_decider(lambda dados,acao:(vistos.append((copy.deepcopy(dados),acao)),None)[1])
    pedidos=len(e.atualizacoes); antes=len(c.log['mensagens'])
    try:
        resposta=c.ctrl.settleUpdate(sap.updateVersionedActivity(None,onSettled=c.ctrl.settleUpdate))
    finally:
        painel_mod.set_loss_decider(None)
    texto=resposta.get('mensagem') or ''
    caixas=[m for m in c.log['mensagens'][antes:] if m['tipo']=='warning']
    c.check('não aceitar: nada muda, e a frase diz a medida por classe e a saída, em caixa de aviso',
            not resposta.get('atualizado') and resposta.get('aviso') and not resposta.get('erro') and e.rev_clone==1 and
            not e.aceites and len(e.atualizacoes)==pedidos+1 and texto.startswith('Perda não aceita') and
            '(perderia 2 valores: '+COBTER+': 2)' in texto and 'segue em execução no modelo de antes' in texto and
            any(texto in m['texto'] for m in caixas) and len(vistos)==1 and vistos[0][1]=='Atualizar',
            (texto,e.rev_clone,e.aceites,caixas,vistos))
    buffer=layer.editBuffer()
    mudadas=buffer.changedAttributeValues() if buffer is not None else {}
    c.check('não aceitar: a camada segue no modelo de antes, editável, com as duas edições no buffer',
            OBS in layer.fields().names() and layer.isEditable() and mudadas.get(fid3,{}).get(indice_nome)=='Lago C pendente' and
            mudadas.get(fid1,{}).get(indice_tipo)==2,({k:dict(v) for k,v in mudadas.items()},layer.fields().names()))
    # (2) Aceitar no diálogo real.
    visto=[]
    desfazer=_dialogo_real(painel_mod,visto,[MOTIVO])
    antes=len(c.log['mensagens'])
    try:
        resposta=c.ctrl.settleUpdate(sap.updateVersionedActivity(None,onSettled=c.ctrl.settleUpdate))
    finally:
        desfazer()
    texto=resposta.get('mensagem') or ''
    cabeca=visto[0]['cabeca'] if visto else ''
    c.check('o diálogo real mostra a medida por classe ANTES: nada mudou ainda, duas colunas, a classe e o total',
            len(visto)==1 and cabeca.startswith('Nada mudou ainda.') and '2 valores de edições não integradas se perdem' in cabeca and
            'visível ao gerente' in cabeca and visto[0]['colunas']==['Classe','Valores que se perdem'] and
            visto[0]['tabela']==[[COBTER,'2']],visto)
    # SAP 3.65.0: a amostra (`dados.amostra`, nos nomes do SAP) valor a valor, abaixo da medida.
    c.check('o diálogo mostra a amostra das linhas do SAP: a feição, o campo, o antes, o depois e a edição não integrada',
            bool(visto) and sorted(visto[0].get('amostra') or [])==sorted([[COBTER,str(e.f1),TIPO,'1','9999','não integrada'],
                                                                         [COBTER,str(e.f3),OBS,'antiga','(sem valor)','não integrada']]) and
            visto[0].get('legenda')=='Amostra: 2 valores, com o antes e o depois.',visto[0] if visto else None)
    c.check('o motivo curto é recusado sem fechar o diálogo',
            bool(visto) and visto[0].get('curto',(False,False))[:2]==(True,True) and 'pelo menos 10' in visto[0]['curto'][2],
            visto[0].get('curto') if visto else None)
    c.check('aceita: o pedido se repete com aceitar_perda e o motivo aparado, e o clone sobe',
            e.aceites==[{'origem':'atualizar','aceitar_perda':{'motivo':MOTIVO.strip()}}] and e.rev_clone==2 and
            resposta.get('atualizado'),(e.aceites,e.rev_clone,resposta))
    c.check('a frase diz a subida, as mudanças pelo nome, a perda por classe, o motivo e o recibo',
            'O modelo do clone da atividade subiu de r1 para r2' in texto and
            '1 campo com domínio trocado e 1 campo retirado' in texto and
            'Perda aceita: 2 valores ('+COBTER+': 2), com o motivo "'+MOTIVO.strip()+'".' in texto and
            'Recibo: atualização do modelo nº '+str(e.atualizacao_seq) in texto,texto)
    # (3) A camada com edição pendente fica no modelo de antes, também pela troca de domínio.
    relato=layer.dataProvider().model_refresh or {}
    c.check('a camada com edição pendente fica no modelo de antes e a mensagem diz o domínio trocado e o campo tirado',
            OBS in layer.fields().names() and relato.get('recusa') and 'trocou o domínio de '+TIPO in texto and
            'tirou '+OBS in texto and TIPO in (relato.get('dominio') or []),(relato,texto))
    # (4) O salvamento recusa a edição no campo de domínio trocado, antes de enviar.
    salvos=len(e.saves)
    ok=layer.commitChanges(False)
    recusa=str(getattr(layer.dataProvider(),'_refusal',None) or '')+' '+' '.join(layer.commitErrors())
    mudadas=layer.editBuffer().changedAttributeValues() if layer.editBuffer() else {}
    c.check('o salvamento recusa a edição no campo de domínio trocado: nada vai ao serviço e o buffer fica',
            not ok and len(e.saves)==salvos and 'edição em '+TIPO in recusa and 'não se salva' in recusa and
            mudadas.get(fid1,{}).get(indice_tipo)==2 and mudadas.get(fid3,{}).get(indice_nome)=='Lago C pendente',
            (ok,recusa[:600],{k:dict(v) for k,v in mudadas.items()}))
    layer.undoStack().undo()
    ok=layer.commitChanges(False)
    gravada=(e.features[COBTER].get(e.f3) or {}).get('properties')
    c.check('desfeita a edição do campo afetado, a outra se salva no estado do modelo novo (sem observacao, o tipo regravado)',
            ok and len(e.saves)==salvos+1 and gravada=={'nome':'Lago C pendente',TIPO:20,'subfase_id':7},
            (ok,layer.commitErrors(),gravada))
    # (5) A feição desenhada na camada parada não se salva.
    nova=QgsVectorLayerUtils.createFeature(layer,QgsGeometry.fromPolygonXY([[QgsPointXY(-50.95,-29.99),QgsPointXY(-50.94,-29.99),
                                                                             QgsPointXY(-50.94,-29.98),QgsPointXY(-50.95,-29.99)]]),
                                         {indice_nome:'Lago desenhado na camada parada'})
    layer.addFeature(nova)
    ok=layer.commitChanges(False)
    recusa=str(getattr(layer.dataProvider(),'_refusal',None) or '')+' '+' '.join(layer.commitErrors())
    c.check('a feição desenhada na camada parada no modelo de antes não se salva, e a frase diz como seguir',
            not ok and len(e.saves)==salvos+1 and 'outra lista de campos' in recusa and 'recarregue a camada' in recusa,
            (ok,recusa[:600]))
    # (6) Descartar e recarregar: a camada segue o modelo novo.
    layer.rollBack()
    relidas=painel_mod.reload_layers([layer])
    f1=layer.getFeature(fid_de(layer,e.f1))
    c.check('descartadas as edições, a recarga segue o modelo novo: sem observacao, o mapa do domínio novo e o valor regravado',
            OBS not in layer.fields().names() and '20' in (mapa(layer,TIPO) or []) and '2' not in (mapa(layer,TIPO) or []) and
            f1.attribute(TIPO)==9999 and not (relidas.get(COBTER) or {}).get('recusa'),
            (layer.fields().names(),mapa(layer,TIPO),f1.attribute(TIPO),relidas))
    c.log['perda']={'relato':relato,'aceites':e.aceites,'recibo':e.atualizacao_seq}


def perda_dominio(c):
    """Só a troca de domínio (`swap_domain`), sem campo que saia, com os códigos que se
    repetem nos dois domínios (como o booleano e o tipo_limite_legal do exemplo 1 do
    contrato): Lago (1) e Represa (2) passam a Lagoa (1), Açude (2) e A SER PREENCHIDO
    (9999), pelo mapa 1 para 9999 e 2 para 1. O operador pôs Represa (2) em f1 sem salvar.
    Na 4.11.0 a camada refazia os campos com o buffer, e o salvamento só perguntava a
    sobreposição (o serviço mudou o tipo de f1 de 1 para 9999) sem dizer que o domínio
    trocou: "manter o meu", a escolha de quem editou, gravava o 2, que no domínio novo é
    Açude. Confere que a camada fica no modelo de antes, que o salvamento recusa a edição
    do tipo antes de enviar e antes de perguntar a sobreposição (nada vai ao serviço) e
    que, descartada, a recarga segue o domínio novo. Reprova a 4.11.0 e a degradação
    `dominio`. A tela de sobreposição é modal: aqui quem decide é a prova (manter o meu),
    e cada pergunta fica registrada."""
    from SAP_Operador.modules.versionamento import painel as painel_mod
    from SAP_Operador.modules.versionamento import provider as versioning
    degradar(os.environ.get('SAP_PROVA_DEGRADAR',''))
    e=c.estado; sap=c.sap
    perguntas=[]
    versioning.set_overlap_decider(lambda title,found:(perguntas.append([(i['field'],i['base'],i['server'],i['mine']) for i in found]),
                                                       versioning.OVERLAP_KEEP_MINE)[1])
    e.campos_estritos=True
    c.ctrl.sapActivity=sap.getActivity()
    c.ctrl.loadActivityLayers()
    layer=camada(c.project,COBTER)
    indice_tipo=layer.fields().indexOf(TIPO); fid1=fid_de(layer,e.f1)
    c.check('edição começa',layer.startEditing())
    c.check('Represa (2) em f1 no buffer',layer.changeAttributeValue(fid1,indice_tipo,2))
    e.rev_lote=2; e.rev_base=2
    e.mudancas_modelo=[{'kind':'domain_swapped','class':COBTER,'field':TIPO,'domain':DOMINIO_NOVO,'code':None,'destructive':True,'step':0}]
    e.ao_subir=lambda est:est.trocar_dominio(COBTER,TIPO,DOMINIO_NOVO,[{'code':1,'label':'Lagoa (1)'},{'code':2,'label':'Açude (2)'},
                                                                      {'code':9999,'label':'A SER PREENCHIDO (9999)'}],{'1':9999,'2':1})
    resposta=c.ctrl.settleUpdate(sap.updateVersionedActivity(None,onSettled=c.ctrl.settleUpdate))
    texto=resposta.get('mensagem') or ''
    c.check('o clone sobe e a camada com a edição pendente fica no modelo de antes pela troca de domínio',
            resposta.get('atualizado') and e.rev_clone==2 and 'trocou o domínio de '+TIPO in texto and
            '9999' not in (mapa(layer,TIPO) or []),(texto,mapa(layer,TIPO)))
    salvos=len(e.saves)
    ok=layer.commitChanges(False)
    gravado=((e.features[COBTER].get(e.f1) or {}).get('properties') or {}).get(TIPO)
    recusa=str(getattr(layer.dataProvider(),'_refusal',None) or '')
    c.check('o 2 de antes (Represa) não se grava no domínio novo (onde é Açude): o salvamento recusa antes de enviar',
            not ok and len(e.saves)==salvos and gravado==9999 and 'edição em '+TIPO in recusa and not perguntas,
            (ok,len(e.saves)-salvos,gravado,recusa[:400],perguntas))
    c.log['sobreposicao']=perguntas
    layer.rollBack()
    painel_mod.reload_layers([layer])
    c.check('descartada a edição, a recarga segue o domínio novo',
            '9999' in (mapa(layer,TIPO) or []) and layer.getFeature(fid_de(layer,e.f1)).attribute(TIPO)==9999,
            (mapa(layer,TIPO),layer.getFeature(fid_de(layer,e.f1)).attribute(TIPO)))


def perda_finalizar(c):
    """(1) A recusa `script_invalid` no Atualizar diz as pendências `todo` (o passo, o alvo e
    o texto), com o código. (2) O Finalizar com perda não aceita: aviso (não erro), nada
    muda, a frase diz a medida e que a atividade segue em execução, e o Finalizar seguinte é
    possível. (3) Aceita, a aplicação mede outra perda (o clone mudou entre a medida e o
    aceite): o diálogo reabre com a medida nova e o aviso de que ela mudou, e o aceite novo
    passa; a mensagem diz a perda por classe, o motivo e o recibo. Reprova a 4.11.0 e as
    degradações `roteiro` e `remedir`."""
    from SAP_Operador.modules.versionamento import painel as painel_mod
    from SAP_Operador.modules.sap.api.sapHttp import avisoDoVersionamento
    degradar(os.environ.get('SAP_PROVA_DEGRADAR',''))
    e=c.estado; sap=c.sap
    c.ctrl.sapActivity=sap.getActivity()
    c.ctrl.loadActivityLayers()
    e.items=[]
    # (1) script_invalid com os todo, no Atualizar.
    e.recusa_modelo='script_invalid'; e.recusa_frase='O roteiro tem pendência (script_invalid)'
    e.recusa_detalhe={'todo':[{'step':0,'op':'swap_domain','classes':['edgv.infra_ferrovia_l'],'field':'limite_legal',
                               'todo':'decida para onde vai o Sim (1)'}]}
    antes=len(c.log['mensagens'])
    resposta=c.ctrl.settleUpdate(sap.updateVersionedActivity(None,onSettled=c.ctrl.settleUpdate))
    e.recusa_modelo=None; e.recusa_frase=None; e.recusa_detalhe=None
    texto=resposta.get('mensagem') or ''
    c.check('script_invalid no Atualizar: as pendências todo com o passo, o alvo e o texto, e o código',
            not resposta.get('atualizado') and
            'pendências: passo 0 (troca de domínio em edgv.infra_ferrovia_l.limite_legal): decida para onde vai o Sim (1)' in texto and
            texto.rstrip().endswith('[script_invalid]'),texto)
    # (2) O Finalizar com perda não aceita.
    e.rev_lote=2
    e.perdas_modelo=[{'class':COBTER,'dsg_id':e.f1,'step':0,'field':TIPO,'before':'1','after':'9999','unintegrated':True}]
    e.perdas_na_aplicacao=[{'class':COBTER,'dsg_id':e.f1,'step':0,'field':TIPO,'before':'1','after':'9999','unintegrated':True},
                           {'class':'aux_revisao_p','dsg_id':e.p1,'step':0,'field':'descricao','before':'"x"','after':None,
                            'unintegrated':True}]
    dados={'atividade_id':101,'sem_correcao':False}
    vistos=[]
    painel_mod.set_loss_decider(lambda d,acao:(vistos.append((copy.deepcopy(d),acao)),None)[1])
    pedidos=len(e.finalizacoes)
    try:
        sap.endActivity(dict(dados)); erro=None
    except Exception as error:
        erro=error
    finally:
        painel_mod.set_loss_decider(None)
    texto=str(erro or '')
    c.check('Finalizar sem aceite: aviso e não erro, nada muda, a medida e a saída',
            erro is not None and getattr(erro,'codigo',None)=='model_loss_unaccepted' and avisoDoVersionamento(erro)==texto and
            texto.startswith('Perda não aceita') and '(perderia 1 valor: '+COBTER+': 1)' in texto and
            'segue em execução no modelo de antes' in texto and '"Finalizar" repete a medida' in texto and
            e.rev_clone==1 and not e.aceites and len(e.finalizacoes)==pedidos+1 and vistos and vistos[0][1]=='Finalizar',
            (texto,e.rev_clone,e.aceites,len(e.finalizacoes)-pedidos,vistos))
    # (3) Aceita; a aplicação mede outra perda, e o diálogo reabre com a medida nova.
    visto=[]
    desfazer=_dialogo_real(painel_mod,visto,['Aceito a perda do tipo no lote r2','Aceito as duas perdas medidas de novo'])
    try:
        mensagem=sap.endActivity(dict(dados)); erro=None
    except Exception as error:
        mensagem=None; erro=error
    finally:
        desfazer()
    c.check('a medida que mudou na aplicação reabre o diálogo com a medida nova e o aviso de que mudou',
            len(visto)==2 and visto[0]['tabela']==[[COBTER,'1']] and 'A medida mudou' not in visto[0]['cabeca'] and
            visto[1]['tabela']==[['aux_revisao_p','1'],[COBTER,'1']] and
            'A medida mudou desde o aceite anterior: 2 valores' in visto[1]['cabeca'],(visto,str(erro)))
    c.check('o aceite da medida nova passa: o finaliza vai com o segundo motivo e o clone sobe antes de integrar',
            erro is None and e.aceites==[{'origem':'finalizar','aceitar_perda':{'motivo':'Aceito as duas perdas medidas de novo'}}] and
            e.rev_clone==2 and len(e.finalizacoes)==pedidos+4,(str(erro),e.aceites,e.rev_clone,len(e.finalizacoes)-pedidos))
    c.check('a mensagem do Finalizar diz a perda por classe, o motivo e o recibo',
            'Perda aceita: 2 valores (aux_revisao_p: 1; '+COBTER+': 1), com o motivo "Aceito as duas perdas medidas de novo".' in
            (mensagem or '') and 'Recibo: atualização do modelo nº '+str(e.atualizacao_seq) in (mensagem or ''),mensagem)


FERROVIA='edgv.infra_ferrovia_l'
MOTIVO_BASE='O roteiro troca o domínio do tipo, e os 2 valores são meus'


def perda_base(c):
    """A perda do aceite contra a já aceita na base (rodada 2, achado 2 da revisão
    cruzada). A revisão perde 7 valores no clone: 2 de edição não integrada do operador
    (f1 e f3, `tipo_massa_dagua`) e 5 que vieram da base (3 em cobter, 2 em ferrovia), já
    aceitos na publicação. (1) Com a forma do SAP 3.65.0 (por classe e na amostra a perda
    INTEIRA, no total só a não integrada), o diálogo mostra 2 no cabeçalho E na tabela (a
    classe tirada da amostra filtrada, que cobre o total), a amostra só com as 2 linhas do
    operador, e os 5 como informação; não aceitar não muda nada. (2) Com a forma da rodada
    2 (`ja_aceita_na_base`), o mesmo, com quem aceitou na base e quando, em Brasília;
    aceito, a frase diz a perda aceita (2) e os 5 à parte, sem somar. Reprova a entrega de
    2026-12-13 (2 no cabeçalho e 5 e 2 na tabela) e as degradações `soma` e `base`. Rodada
    3: o aviso de regra de topologia da subida (`avisos_de_regra`) vai na frase, como aviso
    que não bloqueia (degradação `regra`; reprova a entrega da rodada 2)."""
    from SAP_Operador.modules.versionamento import painel as painel_mod
    degradar(os.environ.get('SAP_PROVA_DEGRADAR',''))
    e=c.estado; sap=c.sap
    c.ctrl.sapActivity=sap.getActivity()
    c.ctrl.loadActivityLayers()
    e.rev_lote=2; e.rev_base=2
    e.mudancas_modelo=[{'kind':'domain_swapped','class':COBTER,'field':TIPO,'domain':DOMINIO_NOVO,'code':None,'destructive':True,'step':0}]
    proprias=[{'class':COBTER,'dsg_id':e.f1,'step':0,'field':TIPO,'before':'1','after':'9999','unintegrated':True},
              {'class':COBTER,'dsg_id':e.f3,'step':0,'field':TIPO,'before':'1','after':'9999','unintegrated':True}]
    da_base=([{'class':COBTER,'dsg_id':'base-c'+str(i),'step':0,'field':TIPO,'before':'1','after':'9999','unintegrated':False}
              for i in range(3)]+
             [{'class':FERROVIA,'dsg_id':'base-f'+str(i),'step':0,'field':'limite_legal','before':'1','after':'9999','unintegrated':False}
              for i in range(2)])
    e.perdas_modelo=proprias+da_base
    e.ao_subir=lambda est:est.trocar_dominio(COBTER,TIPO,DOMINIO_NOVO,[{'code':20,'label':'Represa (20)'},
                                                                      {'code':9999,'label':'A SER PREENCHIDO (9999)'}],{'1':9999,'2':20})
    linhas_do_operador=sorted([[COBTER,str(e.f1),TIPO,'1','9999','não integrada'],[COBTER,str(e.f3),TIPO,'1','9999','não integrada']])
    # (1) A forma do SAP 3.65.0, e não aceitar.
    e.forma_perda='3.65.0'
    visto=[]
    desfazer=_dialogo_real(painel_mod,visto,[None])
    try:
        resposta=c.ctrl.settleUpdate(sap.updateVersionedActivity(None,onSettled=c.ctrl.settleUpdate))
    finally:
        desfazer()
    base_info=lambda: visto[-1].get('base','') if visto else ''
    c.check('forma da 3.65.0: o cabeçalho e a tabela dizem a MESMA perda do aceite (2), e a amostra só as linhas do operador',
            len(visto)==1 and visto[0]['cabeca'].startswith('Nada mudou ainda. 2 valores de edições não integradas se perdem') and
            visto[0]['tabela']==[[COBTER,'2']] and sorted(visto[0].get('amostra') or [])==linhas_do_operador,visto)
    c.check('forma da 3.65.0: os 5 valores que vieram da base aparecem à parte, como informação, por classe',
            base_info().startswith('Só para informação: a revisão também perde 5 valores ('+COBTER+': 3; '+FERROVIA+': 2)') and
            'já foi aceita na publicação do modelo na base' in base_info() and 'não entra neste aceite' in base_info(),base_info())
    c.check('não aceitar: nada muda, e a frase diz só a perda do aceite',
            not resposta.get('atualizado') and e.rev_clone==1 and not e.aceites and
            '(perderia 2 valores: '+COBTER+': 2)' in (resposta.get('mensagem') or ''),(resposta,e.rev_clone))
    # (2) A forma da rodada 2, e aceitar.
    e.forma_perda=None
    e.perda_da_base_aceita={'por':'Cap Publicador','em':'2026-12-12T18:00:00Z','motivo':'Roteiro da EDGV 0.21.0'}
    # Rodada 3: um aviso de regra de topologia na subida (o motor de hoje manda lista vazia).
    e.avisos_regra=[{'rule':'R-12','class':COBTER,'field':TIPO,'code':'2',
                     'message':'a regra R-12 lê o campo tipo_massa_dagua, do qual a revisão tira o código 2'}]
    visto=[]
    desfazer=_dialogo_real(painel_mod,visto,[MOTIVO_BASE])
    try:
        resposta=c.ctrl.settleUpdate(sap.updateVersionedActivity(None,onSettled=c.ctrl.settleUpdate))
    finally:
        desfazer()
    texto=resposta.get('mensagem') or ''
    c.check('forma da rodada 2: 2 no cabeçalho e na tabela, a amostra do operador e a base com quem aceitou e quando (Brasília)',
            len(visto)==1 and '2 valores de edições não integradas se perdem' in visto[0]['cabeca'] and
            visto[0]['tabela']==[[COBTER,'2']] and sorted(visto[0].get('amostra') or [])==linhas_do_operador and
            'por Cap Publicador em 12/12/2026 15:00, com o motivo "Roteiro da EDGV 0.21.0"' in base_info(),visto)
    c.check('aceita: o clone sobe, e a frase diz a perda aceita (2) e os 5 da base à parte, sem somar',
            resposta.get('atualizado') and e.rev_clone==2 and
            e.aceites==[{'origem':'atualizar','aceitar_perda':{'motivo':MOTIVO_BASE}}] and
            'Perda aceita: 2 valores ('+COBTER+': 2), com o motivo "'+MOTIVO_BASE+'".' in texto and
            'A revisão também perdeu 5 valores que vieram da base' in texto and '7 valores' not in texto,texto)
    c.check('rodada 3: o aviso de regra de topologia aparece na frase da subida, como aviso que não bloqueia',
            'Aviso de regra (não bloqueia): a regra R-12 lê o campo tipo_massa_dagua, do qual a revisão tira o código 2 '
            '(regra R-12; '+COBTER+'.'+TIPO+'; código 2).' in texto,texto)


# Fase 4 (classe e geometria, 4.13.0) ------------------------------------------------

RENOMEADA='cobter_massa_agua_a'
EXTRA='infra_extra_p'
LAGOS='cobter_lago_a'; REPRESAS='cobter_represa_a'
MOTIVO_F4='A EDGV 0.22.0 tira a classe, e as feições ficam depreciadas com o motivo'


def _mensagens(c,antes):
    return ' '.join(m['texto'] for m in c.log['mensagens'][antes:])


def _atualizar(c):
    return c.ctrl.settleUpdate(c.sap.updateVersionedActivity(None,onSettled=c.ctrl.settleUpdate))


def classe_renomeada(c):
    """`rename_class` com a camada aberta e edição não salva. A subida renomeia
    `cobter_massa_dagua_a` para `cobter_massa_agua_a` (o `class_id` fica; o SAP manda
    `classes_destino` e renomeia a camada do pacote). Confere: a camada é a MESMA, com
    o nome novo, o estilo (a opacidade posta antes) e a edição não salva; a mensagem diz
    o renome; o salvamento grava na classe nova (nada vai à de nome velho); descartado o
    buffer, a camada passa ao endereço novo com o mesmo estilo. Reprova a 4.12.0 (a camada
    perde a classe: nome velho, leitura 404, salvamento na classe que não existe) e a
    degradação `destino` (o plugin não lê o destino das classes)."""
    from SAP_Operador.modules.versionamento import painel as painel_mod
    from SAP_Operador.modules.versionamento import provider as versioning
    degradar(os.environ.get('SAP_PROVA_DEGRADAR',''))
    e=c.estado
    c.ctrl.sapActivity=c.sap.getActivity()
    c.ctrl.loadActivityLayers()
    layer=camada(c.project,COBTER)
    if layer is None: return c.check('a camada abre',False)
    layer.setOpacity(0.37)
    indice=layer.fields().indexOf('nome'); fid1=fid_de(layer,e.f1); total=layer.featureCount()
    c.check('edição começa',layer.startEditing() and layer.changeAttributeValue(fid1,indice,'Lago A renomeado'))
    e.rev_lote=2; e.rev_base=2
    # A forma da MOTOR (Desvios da fase 4): `class` é o nome novo, e `detail` diz o velho.
    e.mudancas_modelo=[{'kind':'class_renamed','class':RENOMEADA,'field':None,'destructive':True,'step':0,'detail':COBTER}]
    e.passos_modelo=[{'index':0,'op':'rename_class','from':COBTER,'to':RENOMEADA}]
    e.ao_subir=lambda est:est.renomear_classe(COBTER,RENOMEADA)
    antes=len(c.log['mensagens'])
    resposta=_atualizar(c)
    texto=(resposta.get('mensagem') or '')+' '+_mensagens(c,antes)
    c.check('o clone sobe e a MESMA camada segue a classe: nome novo, estilo e edição não salva',
            resposta.get('atualizado') and e.rev_clone==2 and c.project.mapLayer(layer.id()) is layer and
            layer.name()==RENOMEADA and abs(layer.opacity()-0.37)<1e-9 and layer.isModified() and
            layer.getFeature(fid1).attribute('nome')=='Lago A renomeado' and layer.featureCount()==total,
            (resposta.get('atualizado'),layer.name(),layer.opacity(),layer.isModified(),texto[:600]))
    c.check('a mensagem diz o renome e que o estilo, o menu e a edição continuam',
            'a classe '+COBTER+' foi renomeada para '+RENOMEADA in texto and 'a edição não salva continuam' in texto,texto)
    ok=layer.commitChanges(False)
    gravado=((e.features.get(RENOMEADA,{}).get(e.f1) or {}).get('properties') or {}).get('nome')
    c.check('o salvamento grava na classe de nome novo, e nada vai à de nome velho',
            ok and gravado=='Lago A renomeado' and not e.salvamentos_recusados,
            (ok,gravado,layer.commitErrors(),[s['dataset'] for s in e.salvamentos_recusados]))
    painel_mod.reload_layers([layer])
    c.check('salvo o buffer, a camada passa ao endereço novo, com o mesmo estilo',
            versioning.parse_uri(layer.source())['dataset']==RENOMEADA and layer.isValid() and
            abs(layer.opacity()-0.37)<1e-9 and layer.featureCount()==total,
            (layer.source(),layer.isValid(),layer.opacity()))
    c.check('o pacote relido traz a camada com o nome novo (o menu e o estilo do SAP)',
            RENOMEADA in c.ctrl.getActivityLayerNames() and COBTER not in c.ctrl.getActivityLayerNames(),
            c.ctrl.getActivityLayerNames())


def classe_retirada(c):
    """`retire_class` de duas classes abertas: `cobter_massa_dagua_a`, com edição não
    salva, e `infra_extra_p`, sem edição. As 4 feições ficam sem destino (regra 15): o SAP
    pede o aceite sem valor perdido, e o diálogo mostra as feições à parte, por classe,
    coerentes com o total. Aceito, a camada sem edição sai do projeto dizendo por quê; a
    com edição fica, e o salvamento recusa ANTES de enviar, com a saída; descartada a
    edição, ela sai. Reprova a 4.12.0 (o diálogo diz que o SAP não mandou a medida, a
    camada sem classe fica no projeto, o salvamento vai ao serviço) e as degradações
    `identidade` e `destino`."""
    from SAP_Operador.modules.versionamento import painel as painel_mod
    degradar(os.environ.get('SAP_PROVA_DEGRADAR',''))
    e=c.estado
    e.acrescentar_classe({'name':EXTRA,'geometry_type':'Point','srid':4674,'z':False,
                          'fields':[{'name':'nome','kind':'text','nullable':True}]},
                         [{'id':'00000000-0000-4000-8000-00000000b001','properties':{'nome':'Marco'},
                           'geometry':{'type':'Point','coordinates':[-50.97,-29.99]}}])
    e.camadas_extra=[{'schema':'edgv','nome':EXTRA}]
    c.ctrl.sapActivity=c.sap.getActivity()
    c.ctrl.loadActivityLayers()
    layer=camada(c.project,COBTER); extra=camada(c.project,EXTRA)
    if layer is None or extra is None: return c.check('as camadas abrem',False,[l.name() for l in c.project.mapLayers().values()])
    extra_id=extra.id()
    indice=layer.fields().indexOf('nome'); fid1=fid_de(layer,e.f1)
    c.check('edição começa',layer.startEditing() and layer.changeAttributeValue(fid1,indice,'Lago A sem classe'))
    # A forma da SERVIDOR (3.66.0): o destino vem dos passos do relatório e do pacote relido
    # (`classes_retiradas`), sem `classes_destino`.
    e.rev_lote=2; e.rev_base=2
    e.mudancas_modelo=[{'kind':'class_retired','class':COBTER,'field':None,'destructive':True,'step':0,'detail':{'disposition':'deprecate'}},
                       {'kind':'class_retired','class':EXTRA,'field':None,'destructive':True,'step':1,'detail':{'disposition':'deprecate'}}]
    e.passos_modelo=[{'index':0,'op':'retire_class','class':COBTER,'disposition':'deprecate','reason':'classe extinta na EDGV 0.22.0'},
                     {'index':1,'op':'retire_class','class':EXTRA,'disposition':'deprecate','reason':'classe extinta na EDGV 0.22.0'}]
    # A chave `identidade` do SAP 3.66.0 (`identidade.contagem`): a retirada `deprecate` deprecia.
    e.identidade_modelo={'total':4,'mudam_de_classe':0,'reclassificadas':0,'divididas':0,'depreciadas':4,'sem_destino':0,
                         'nao_integradas':1,'perdem_valor':0,'classes_renomeadas':[],
                         'por_classe':[{'classe':COBTER,'total':3,'para':[],'depreciadas':3,'divididas':0,'sem_destino':0},
                                       {'classe':EXTRA,'total':1,'para':[],'depreciadas':1,'divididas':0,'sem_destino':0}],
                         'nao_integradas_por_classe':[{'classe':COBTER,'total':1}],'por_passo':[],
                         'amostra':[{'passo':0,'op':'retire_class','classe':COBTER,'geocodigo':e.f1,'destino':'deprecated','para':None}]}

    def retirar(est):
        est.retirar_classe(COBTER); est.retirar_classe(EXTRA,aposentada=True)
        est.classes_retiradas=[{'classe':'edgv.'+COBTER,'op':'retire_class','para':[],'modelo_rev':2},
                               {'classe':'edgv.'+EXTRA,'op':'retire_class','para':[],'modelo_rev':2}]
        est.o_que_fazer=('Nenhuma classe desta atividade segue no modelo (revisão r2): elas ficam só de leitura no clone. '
                         'O operador finaliza o que já fez, ou o gerente reinicia a atividade.')
    e.ao_subir=retirar
    visto=[]
    desfazer=_dialogo_real(painel_mod,visto,[MOTIVO_F4])
    antes=len(c.log['mensagens'])
    try:
        resposta=_atualizar(c)
    finally:
        desfazer()
    texto=(resposta.get('mensagem') or '')+' '+_mensagens(c,antes)
    identidade=visto[0].get('identidade','') if visto else ''
    c.check('o diálogo pede o aceite pelas feições sem destino, sem dizer que falta a medida',
            len(visto)==1 and visto[0]['cabeca'].startswith('Nada mudou ainda. Nenhum valor de edição se perde, mas a revisão '
                                                           'nova do modelo muda feições') and
            'não mandou a medida' not in visto[0]['cabeca'],visto)
    c.check('as feições sem destino à parte, por classe, somando o total (regras 13 e 15)',
            '4 feições saem da classe em que estão ('+COBTER+': 3; '+EXTRA+': 1): 4 se depreciam, com o motivo ('+COBTER+
            ': 3; '+EXTRA+': 1). Destas, 1 tem edição deste clone ainda não integrada.' in identidade and
            'Amostra (1 de 4): '+COBTER+' '+e.f1+' se deprecia.' in identidade,identidade)
    c.check('aceito, o clone sobe com o motivo',resposta.get('atualizado') and e.rev_clone==2 and
            e.aceites==[{'origem':'atualizar','aceitar_perda':{'motivo':MOTIVO_F4}}],(resposta.get('atualizado'),e.aceites))
    c.check('a camada sem edição sai do projeto, e a mensagem diz por quê',
            c.project.mapLayer(extra_id) is None and
            'A camada '+EXTRA+' saiu do projeto: a classe '+EXTRA+' saiu do modelo (classe extinta na EDGV 0.22.0).' in texto,
            ([l.name() for l in c.project.mapLayers().values()],texto[:900]))
    c.check('a camada com edição fica, e a mensagem diz que nada se grava nela e a saída',
            c.project.mapLayer(layer.id()) is layer and layer.isModified() and
            'nada se grava em classe que deixou de existir' in texto and 'Saída:' in texto,texto[:900])
    salvos=len(e.saves)
    ok=layer.commitChanges(False)
    recusa=str(getattr(layer.dataProvider(),'_refusal',None) or '')
    c.check('o salvamento recusa ANTES de enviar, com a saída, e nada vai ao serviço',
            not ok and len(e.saves)==salvos and not e.salvamentos_recusados and 'antes de enviar' in recusa and 'Saída:' in recusa,
            (ok,len(e.saves)-salvos,len(e.salvamentos_recusados),recusa[:500]))
    layer.rollBack()
    lid=layer.id()
    painel_mod.reload_layers([layer])
    c.check('descartada a edição, a camada sai do projeto',c.project.mapLayer(lid) is None,
            [l.name() for l in c.project.mapLayers().values()])


def classe_dividida(c):
    """`split_class` com a camada aberta e sem edição: `cobter_massa_dagua_a` se divide em
    `cobter_lago_a` (f1, f2) e `cobter_represa_a` (f3), com o estilo do SAP para cada uma.
    As 3 feições mudam de classe (regra 15), e o diálogo as mostra à parte, por destino.
    Aceito: a camada de origem sai, e as de destino carregam com as feições e o estilo que
    o SAP mandou. Reprova a 4.12.0 e a degradação `identidade`."""
    from SAP_Operador.modules.versionamento import painel as painel_mod
    from qgis.core import QgsWkbTypes
    degradar(os.environ.get('SAP_PROVA_DEGRADAR',''))
    e=c.estado
    c.ctrl.sapActivity=c.sap.getActivity()
    c.ctrl.loadActivityLayers()
    layer=camada(c.project,COBTER)
    if layer is None: return c.check('a camada abre',False)
    lid=layer.id()
    e.rev_lote=2; e.rev_base=2
    e.mudancas_modelo=[{'kind':'identity_changed','class':COBTER,'field':None,'destructive':True,'step':0}]
    e.passos_modelo=[{'index':0,'op':'split_class','from':COBTER,'rules':[{'when':{'field':TIPO,'in':[1]},'to':LAGOS}],
                      'else':{'to':REPRESAS},'reason':'a EDGV 0.22.0 separa lago e represa'}]
    e.identidade_modelo={'total':3,'mudam_de_classe':3,'reclassificadas':3,'divididas':0,'depreciadas':0,'sem_destino':0,
                         'nao_integradas':0,'perdem_valor':0,'classes_renomeadas':[],
                         'por_classe':[{'classe':COBTER,'total':3,'para':[{'classe':LAGOS,'total':2},{'classe':REPRESAS,'total':1}],
                                        'depreciadas':0,'divididas':0,'sem_destino':0}],
                         'nao_integradas_por_classe':[],'por_passo':[],'amostra':[]}
    qml=('<!DOCTYPE qgis PUBLIC "http://mrcc.com/qgis.dtd" "SYSTEM"><qgis version="4.0.0" styleCategories="Symbology">'
         '<renderer-v2 type="singleSymbol" symbollevels="0" enableorderby="0" forceraster="0"><symbols>'
         '<symbol type="fill" name="0" alpha="1" clip_to_extent="1" force_rhr="0"><layer class="SimpleFill" enabled="1" locked="0" pass="0">'
         '<Option type="Map"><Option type="QString" name="color" value="200,30,40,255"/></Option></layer></symbol></symbols></renderer-v2></qgis>')
    def dividir(est):
        est.dividir_classe(COBTER,{LAGOS:[e.f1,e.f2],REPRESAS:[e.f3]},qml)
        est.classes_retiradas=[{'classe':'edgv.'+COBTER,'op':'split_class','para':['edgv.'+LAGOS,'edgv.'+REPRESAS],'modelo_rev':2}]
    e.ao_subir=dividir
    visto=[]
    desfazer=_dialogo_real(painel_mod,visto,['A EDGV 0.22.0 separa lago e represa, e as feições seguem a regra'])
    antes=len(c.log['mensagens'])
    try:
        resposta=_atualizar(c)
    finally:
        desfazer()
    texto=(resposta.get('mensagem') or '')+' '+_mensagens(c,antes)
    identidade=visto[0].get('identidade','') if visto else ''
    c.check('o diálogo mostra as 3 feições que mudam de classe, por destino, somando o total',
            '3 feições saem da classe em que estão ('+COBTER+': 3): 3 mudam de classe, com a linhagem ('+COBTER+' para '+
            LAGOS+': 2; '+COBTER+' para '+REPRESAS+': 1)' in identidade,identidade)
    lagos=camada(c.project,LAGOS); represas=camada(c.project,REPRESAS)
    cor=lambda l:l.renderer().symbol().color().name() if l is not None and l.renderer() is not None and hasattr(l.renderer(),'symbol') else None
    c.check('a camada de origem sai do projeto, e as de destino carregam com as feições',
            resposta.get('atualizado') and c.project.mapLayer(lid) is None and
            lagos is not None and represas is not None and lagos.featureCount()==2 and represas.featureCount()==1,
            ([l.name() for l in c.project.mapLayers().values()],texto[:900]))
    c.check('as camadas de destino carregam com o estilo que o SAP mandou',cor(lagos)=='#c81e28' and cor(represas)=='#c81e28',
            (cor(lagos),cor(represas)))
    c.check('a mensagem diz a divisão e as camadas carregadas',
            'A camada '+COBTER+' saiu do projeto: a classe '+COBTER+' foi dividida em '+LAGOS+', '+REPRESAS+'.' in texto and
            'As feições passaram às camadas' in texto,texto[:900])


def _coordenadas(geometria):
    saida=[]
    def walk(item):
        if item and isinstance(item[0],(int,float)): saida.append(item[:2]); return
        for i in item: walk(i)
    walk((geometria or {}).get('coordinates') or [])
    return saida


def geometria_trocada(c):
    """`change_geometry`: (a) `cobter_massa_dagua_a` passa de Polygon a MultiPolygon
    (`wrap`) com o nome de f1 mudado e não salvo: a camada fica com a edição, o
    salvamento grava a feição como MultiPolygon e, salva, a camada se recria no tipo novo
    com o mesmo estilo. (b) Com f2 editada em duas partes e não salva, a classe volta a
    Polygon (`split_parts`): a feição que não converte não se grava, e o salvamento diz a
    saída. Reprova a 4.12.0 (grava Polygon na classe multi e a camada não se recria) e a
    degradação `geometria`."""
    from SAP_Operador.modules.versionamento import painel as painel_mod
    from SAP_Operador.modules.versionamento import provider as versioning
    from qgis.core import QgsGeometry,QgsWkbTypes
    degradar(os.environ.get('SAP_PROVA_DEGRADAR',''))
    e=c.estado
    # A tela de sobreposição é modal: aqui ela só se registra (e reprova se abrir).
    perguntas=[]
    versioning.set_overlap_decider(lambda title,found:(perguntas.append([i['field'] for i in found]),versioning.OVERLAP_KEEP_MINE)[1])
    c.ctrl.sapActivity=c.sap.getActivity()
    c.ctrl.loadActivityLayers()
    layer=camada(c.project,COBTER)
    if layer is None: return c.check('a camada abre',False)
    layer.setOpacity(0.37)
    indice=layer.fields().indexOf('nome'); fid1=fid_de(layer,e.f1)
    c.check('edição começa',layer.startEditing() and layer.changeAttributeValue(fid1,indice,'Lago A multi'))
    e.rev_lote=2; e.rev_base=2
    e.mudancas_modelo=[{'kind':'geometry_changed','class':COBTER,'field':'geom','destructive':False,'step':0,
                        'detail':{'to':'MultiPolygon','rule':'wrap'}}]
    e.passos_modelo=[{'index':0,'op':'change_geometry','class':COBTER,'to':'MultiPolygon','rule':'wrap','reason':'EDGV 0.22.0'}]
    e.ao_subir=lambda est:est.trocar_geometria(COBTER,'MultiPolygon')
    antes=len(c.log['mensagens'])
    resposta=_atualizar(c)
    texto=(resposta.get('mensagem') or '')+' '+_mensagens(c,antes)
    c.check('o clone sobe, a camada fica com a edição e a mensagem diz o tipo novo e que se recria depois',
            resposta.get('atualizado') and layer.isModified() and
            'Polygon para MultiPolygon' in texto and 'se converte ao salvar' in texto,texto[:900])
    ok=layer.commitChanges(False)
    gravada=e.features[COBTER].get(e.f1) or {}
    c.check('o salvamento grava a feição como MultiPolygon, com o nome novo',
            ok and (gravada.get('geometry') or {}).get('type')=='MultiPolygon' and gravada['properties'].get('nome')=='Lago A multi',
            (ok,(gravada.get('geometry') or {}).get('type'),layer.commitErrors()))
    painel_mod.reload_layers([layer])
    c.check('salva, a camada se recria no tipo novo, com o mesmo estilo',
            layer.isValid() and layer.wkbType()==QgsWkbTypes.Type.MultiPolygon and abs(layer.opacity()-0.37)<1e-9 and
            layer.featureCount()==3,(layer.isValid(),QgsWkbTypes.displayString(layer.wkbType()),layer.opacity()))
    # (b) A volta a Polygon com uma feição de duas partes não salva.
    fid2=fid_de(layer,e.f2)
    duas=QgsGeometry.fromWkt('MULTIPOLYGON(((-50.99 -30.0,-50.98 -30.0,-50.98 -29.99,-50.99 -29.99,-50.99 -30.0)),'
                             '((-50.97 -30.0,-50.96 -30.0,-50.96 -29.99,-50.97 -29.99,-50.97 -30.0)))')
    c.check('f2 em duas partes no buffer',(layer.isEditable() or layer.startEditing()) and layer.changeGeometry(fid2,duas))
    e.rev_lote=3; e.rev_base=3
    e.mudancas_modelo=[{'kind':'geometry_changed','class':COBTER,'field':'geom','destructive':True,'step':0,
                        'detail':{'to':'Polygon','rule':'split_parts'}}]
    e.passos_modelo=[{'index':0,'op':'change_geometry','class':COBTER,'to':'Polygon','rule':'split_parts','reason':'EDGV 0.23.0'}]
    e.ao_subir=lambda est:est.trocar_geometria(COBTER,'Polygon')
    resposta=_atualizar(c)
    salvos=len(e.saves)
    ok=layer.commitChanges(False)
    erros=' '.join(layer.commitErrors())+' '+str(getattr(layer.dataProvider(),'_refusal',None) or '')
    c.check('a feição de duas partes não se grava na classe Polygon (nem só a primeira parte), e o salvamento diz a saída',
            resposta.get('atualizado') and not ok and len(e.saves)==salvos and 'divida a feição numa por parte' in erros,
            (resposta.get('atualizado'),ok,len(e.saves)-salvos,erros[:600]))
    c.check('a troca do tipo geométrico não vira sobreposição falsa',not perguntas,perguntas)


FINA=[[-51.00000003333333,-30.00000004444444],[-50.99000006666666,-30.00000004444444],[-50.99000006666666,-29.99000001111111],
      [-51.00000003333333,-29.99000001111111],[-51.00000003333333,-30.00000004444444]]


def precisao_quantizada(c):
    """`precision` `degrees7` com a geometria de f1 movida e não salva. A subida arredonda
    as coordenadas gravadas à grade de 1e-7 grau (`coordinate_policy` `degrees7-v1`).
    Confere: o salvamento não pergunta sobreposição (o arredondamento não é alteração do
    serviço) e grava as coordenadas já na grade. Reprova a 4.12.0 (pergunta a sobreposição
    falsa e grava fora da grade) e a degradação `precisao`."""
    from SAP_Operador.modules.versionamento import provider as versioning
    from qgis.core import QgsGeometry
    degradar(os.environ.get('SAP_PROVA_DEGRADAR',''))
    e=c.estado
    e.features[COBTER][e.f1]['geometry']={'type':'Polygon','coordinates':[copy.deepcopy(FINA)]}
    perguntas=[]
    versioning.set_overlap_decider(lambda title,found:(perguntas.append([i['field'] for i in found]),versioning.OVERLAP_KEEP_MINE)[1])
    c.ctrl.sapActivity=c.sap.getActivity()
    c.ctrl.loadActivityLayers()
    layer=camada(c.project,COBTER)
    if layer is None: return c.check('a camada abre',False)
    fid1=fid_de(layer,e.f1)
    nova=QgsGeometry.fromWkt('POLYGON((-51.00000012345678 -30.00000004444444,-50.98000006666666 -30.00000004444444,'
                             '-50.98000006666666 -29.99000001111111,-51.00000012345678 -29.99000001111111,'
                             '-51.00000012345678 -30.00000004444444))')
    c.check('geometria de f1 movida no buffer',layer.startEditing() and layer.changeGeometry(fid1,nova))
    e.rev_lote=2; e.rev_base=2
    e.mudancas_modelo=[{'kind':'precision_changed','class':COBTER,'field':'geom','destructive':False,'step':0,'detail':{'to':'degrees7'}}]
    e.passos_modelo=[{'index':0,'op':'precision','classes':[COBTER],'to':'degrees7'}]
    e.ao_subir=lambda est:est.trocar_precisao(COBTER)
    antes=len(c.log['mensagens'])
    resposta=_atualizar(c)
    texto=(resposta.get('mensagem') or '')+' '+_mensagens(c,antes)
    c.check('o clone sobe, e a mensagem diz a precisão nova',resposta.get('atualizado') and 'precisão degrees7-v1' in texto,texto[:900])
    ok=layer.commitChanges(False)
    gravada=(e.features[COBTER].get(e.f1) or {}).get('geometry')
    na_grade=all(abs(v*1e7-round(v*1e7))<1e-6 for xy in _coordenadas(gravada) for v in xy)
    c.check('o salvamento não pergunta sobreposição: o arredondamento da subida não é alteração',ok and not perguntas,
            (ok,perguntas,layer.commitErrors()))
    c.check('a geometria vai gravada na grade de 1e-7 grau, com o x novo',
            na_grade and any(abs(x+51.0000001)<1e-9 for x,_ in _coordenadas(gravada)),_coordenadas(gravada))
    c.log['precisao']={'perguntas':perguntas,'gravada':gravada}


# Linha de produção editável (4.14.0, SAP 3.67.0) --------------------------------------

MARCO='00000000-0000-4000-8000-00000000c001'


def _abrir_com_extra(c):
    """A atividade com `cobter_massa_dagua_a` e `infra_extra_p` (camada posta na subfase), abertas."""
    e=c.estado
    e.acrescentar_classe({'name':EXTRA,'geometry_type':'Point','srid':4674,'z':False,
                          'fields':[{'name':'nome','kind':'text','nullable':True}]},
                         [{'id':MARCO,'properties':{'nome':'Marco'},'geometry':{'type':'Point','coordinates':[-50.97,-29.99]}}])
    e.camadas_extra=[{'schema':'edgv','nome':EXTRA}]
    c.ctrl.sapActivity=c.sap.getActivity()
    c.ctrl.loadActivityLayers()
    return camada(c.project,COBTER),camada(c.project,EXTRA)


def escrita_perdida(c):
    """O gerente tira da subfase, com a atividade em curso, as camadas `cobter_massa_dagua_a`
    (em modo de edição, sem edição pendente, com uma edição já salva) e `infra_extra_p` (com
    edição NÃO salva). O Atualizar responde `permissoes = {mudou, somente_leitura}` (SAP
    3.67.0), e o falso passa a recusar a escrita nas duas com `permission`, como o motor.
    Confere: a mensagem diz quais classes e por quê; a camada sem pendência sai do modo de
    edição e trava (startEditing recusa), com o salvo antes intacto; a com edição não salva
    fica com o buffer, o salvamento recusa ANTES de enviar com a saída (nada chega ao
    serviço) e, descartada a edição, trava; o pacote relido não oferece mais as duas; dividir
    e fundir na camada travada recusam antes de enviar. O gerente põe `cobter_massa_dagua_a`
    de volta: o Atualizar seguinte a libera, diz, e o salvamento nela grava. O projeto salvo
    e reaberto traz `infra_extra_p` travada, com a recusa no provedor novo, e
    `cobter_massa_dagua_a` editável. O Finalizar diz a classe que ficou somente leitura antes
    de integrar. Reprova a 4.13.0 (a camada segue editável, a mensagem nada diz e o
    salvamento vai ao serviço, que recusa com `permission`) e as degradações `escrita` (o
    plugin ignora o `permissoes`), `pendente` (a edição não salva se descarta sem o operador
    decidir), `liberar` (a classe de volta não libera a camada) e `reabrir` (a marca não volta
    no projeto reaberto)."""
    from SAP_Operador.modules.versionamento import painel as painel_mod
    from SAP_Operador.modules.versionamento import provider as versioning
    import tempfile
    degradar(os.environ.get('SAP_PROVA_DEGRADAR',''))
    e=c.estado
    layer,extra=_abrir_com_extra(c)
    if layer is None or extra is None:
        return c.check('as camadas abrem',False,[l.name() for l in c.project.mapLayers().values()])
    indice=layer.fields().indexOf('nome'); fid1=fid_de(layer,e.f1)
    c.check('a edição salva antes da mudança chega ao clone, e a camada segue em edição',
            layer.startEditing() and layer.changeAttributeValue(fid1,indice,'Lago A salvo') and layer.commitChanges(False) and
            layer.isEditable() and not layer.isModified() and
            e.features[COBTER][e.f1]['properties']['nome']=='Lago A salvo',layer.commitErrors())
    ix=extra.fields().indexOf('nome'); fidx=fid_de(extra,MARCO)
    c.check('edição não salva em infra_extra_p',extra.startEditing() and extra.changeAttributeValue(fidx,ix,'Marco pendente'))

    def tirar(est):
        # Como o SAP 3.67.0: a camada sai das propriedades da subfase (o pacote não a lista),
        # o clone fica com a permissão da etapa, e a resposta diz o que perdeu a escrita.
        est.pacote_fora={COBTER,EXTRA}; est.sem_escrita={COBTER,EXTRA}
        return {'permissoes':{'mudou':True,'somente_leitura':['edgv.'+COBTER,'edgv.'+EXTRA],'aviso':None}}
    e.ao_atualizar=tirar
    antes=len(c.log['mensagens'])
    resposta=_atualizar(c)
    texto=(resposta.get('mensagem') or '')+' '+_mensagens(c,antes)
    c.check('o Atualizar diz quais classes ficaram somente leitura e por quê',
            resposta.get('atualizado') and
            'As classes '+COBTER+', '+EXTRA+' ficaram somente leitura neste clone: o gerente as tirou desta subfase da linha '
            'de produção' in texto and 'O que você já tinha salvo continua e integra no Finalizar.' in texto,texto[:1200])
    fid1=fid_de(layer,e.f1)
    c.check('a camada sem edição pendente saiu do modo de edição e travou, com o salvo intacto',
            not layer.isEditable() and layer.isReadOnly() and not layer.startEditing() and
            layer.getFeature(fid1).attribute('nome')=='Lago A salvo' and
            'A camada '+COBTER+' saiu do modo de edição e está somente leitura no QGIS.' in texto,
            (layer.isEditable(),layer.isReadOnly(),texto[:1200]))
    buffer=extra.editBuffer()
    c.check('a camada com edição não salva fica com ela, e a mensagem diz a saída',
            extra.isEditable() and extra.isModified() and buffer is not None and
            buffer.changedAttributeValues().get(fidx,{}).get(ix)=='Marco pendente' and
            'A camada '+EXTRA+' tem edição não salva, que não se grava mais' in texto,
            (extra.isEditable(),extra.isModified(),texto[:1200]))
    salvos=len(e.saves)
    ok=extra.commitChanges(False)
    recusa=str(getattr(extra.dataProvider(),'_refusal',None) or '')
    c.check('o salvamento da camada pendente recusa ANTES de enviar, com a saída, e nada vai ao serviço',
            not ok and len(e.saves)==salvos and not e.salvamentos_sem_permissao and 'antes de enviar' in recusa and
            'Saída:' in recusa,(ok,len(e.saves)-salvos,len(e.salvamentos_sem_permissao),recusa[:500]))
    extra.rollBack()
    c.check('descartada a edição, a camada trava',
            not extra.isEditable() and extra.isReadOnly() and not extra.startEditing(),(extra.isEditable(),extra.isReadOnly()))
    nomes=c.ctrl.getActivityLayerNames()
    c.check('o pacote relido não oferece mais as duas camadas em "Carregar camadas"',
            COBTER not in nomes and EXTRA not in nomes,nomes)
    layer.selectByIds([fid1])
    try:
        painel_mod.lineage_target(layer); erro=None
    except ValueError as error:
        erro=str(error)
    c.check('dividir e fundir na camada travada recusam antes de enviar',
            erro is not None and 'somente leitura' in erro and 'Nada foi enviado' in erro,erro)

    # O gerente põe cobter_massa_dagua_a de volta na subfase.
    def devolver(est):
        est.pacote_fora={EXTRA}; est.sem_escrita={EXTRA}
        return {'permissoes':{'mudou':True,'somente_leitura':[],'aviso':None}}
    e.ao_atualizar=devolver
    antes=len(c.log['mensagens'])
    resposta=_atualizar(c)
    texto=(resposta.get('mensagem') or '')+' '+_mensagens(c,antes)
    c.check('a classe posta de volta: a camada volta a aceitar edição, e a mensagem diz; a outra segue travada',
            resposta.get('atualizado') and not layer.isReadOnly() and layer.startEditing() and extra.isReadOnly() and
            'A camada '+COBTER+' voltou a aceitar edição' in texto and COBTER in c.ctrl.getActivityLayerNames(),
            (layer.isReadOnly(),extra.isReadOnly(),texto[:900]))
    fid1=fid_de(layer,e.f1)
    c.check('e o salvamento nela volta a gravar',
            layer.isEditable() and layer.changeAttributeValue(fid1,indice,'Lago A de volta') and layer.commitChanges() and
            e.features[COBTER][e.f1]['properties']['nome']=='Lago A de volta',layer.commitErrors())

    # O projeto salvo e reaberto.
    arquivo=os.path.join(tempfile.mkdtemp(prefix='prova-escrita-'),'projeto.qgs')
    c.check('o projeto grava',c.project.write(arquivo))
    # A releitura chama o `readProjectCallback` do controlador (login refeito e camadas
    # reconectadas): o relógio de salvamento e o monitor de tela ficam de fora, como no D6.
    from qgis.PyQt import QtWidgets

    class Ajustes:
        def checkPluginUpdates(self): return False
        def initSaveTimer(self): pass

    class Monitor:
        def start(self): pass
        def stop(self): pass
    ajustes,monitor=c.ctrl.prodToolsSettings,getattr(c.ctrl,'canvasMonitoring',None)
    realGetText=QtWidgets.QInputDialog.getText
    c.ctrl.prodToolsSettings=Ajustes(); c.ctrl.canvasMonitoring=Monitor()
    try:
        QtWidgets.QInputDialog.getText=staticmethod(lambda *a,**k:('senha-de-teste',True))
        c.project.clear()
        c.check('o projeto relê',c.project.read(arquivo))
    finally:
        QtWidgets.QInputDialog.getText=realGetText
        c.ctrl.prodToolsSettings,c.ctrl.canvasMonitoring=ajustes,monitor
    reaberta=camada(c.project,EXTRA); outra=camada(c.project,COBTER)
    c.check('reaberto, a camada travada volta somente leitura, com a recusa no provedor novo; a liberada, editável',
            reaberta is not None and reaberta.isValid() and reaberta.isReadOnly() and not reaberta.startEditing() and
            bool(getattr(reaberta.dataProvider(),'_no_write',None)) and
            outra is not None and outra.isValid() and not outra.isReadOnly() and outra.startEditing(),
            None if reaberta is None or outra is None else
            (reaberta.isValid(),reaberta.isReadOnly(),getattr(reaberta.dataProvider(),'_no_write',None),outra.isReadOnly()))
    if outra is not None and outra.isEditable(): outra.rollBack()

    # O Finalizar diz a classe que ficou somente leitura antes de integrar.
    e.items=[]
    e.ao_finalizar=lambda est:{'permissoes':{'mudou':True,'somente_leitura':['edgv.'+EXTRA],'aviso':None}}
    try:
        final=c.sap.endActivity({'atividade_id':101,'sem_correcao':False})
    except Exception as error:
        final='exceção: '+str(error)
    c.check('o Finalizar diz a classe que ficou somente leitura antes de integrar',
            isinstance(final,str) and final.startswith('Atividade finalizada com sucesso.') and
            'A classe '+EXTRA+' ficou somente leitura no clone antes de integrar' in final,final)
    c.log['escrita_perdida']={'mensagem':texto,'finalizar':final}


def escrita_perdida_conflito(c):
    """A permissão do clone se regrava antes do pull e da integração: o 409 com sessão do
    Atualizar (pull, conflito no clone) e o do Finalizar (merge, no lote) trazem `permissoes`
    nos `dados`. Confere, nos dois, a camada travada e a caixa "Camadas somente leitura" com
    as classes, junto com o painel de conflitos aberto, e que a atividade segue em execução.
    Reprova a 4.13.0 (a camada segue editável, sem caixa) e a degradação `trava409`."""
    degradar(os.environ.get('SAP_PROVA_DEGRADAR',''))
    e=c.estado; sap=c.sap
    layer,extra=_abrir_com_extra(c)
    if layer is None or extra is None:
        return c.check('as camadas abrem',False,[l.name() for l in c.project.mapLayers().values()])
    c.check('as duas camadas começam editáveis',layer.startEditing() and extra.startEditing())
    # 1. O 409 do Atualizar (pull com conflito no clone).
    e.sessao_repo=e.atividade
    e.dados_409={'permissoes':{'mudou':True,'somente_leitura':['edgv.'+COBTER],'aviso':None}}
    e.pacote_fora={COBTER}; e.sem_escrita={COBTER}
    antes=len(c.log['mensagens'])
    resposta=c.ctrl.settleUpdate(sap.updateVersionedActivity(None,onSettled=c.ctrl.settleUpdate))
    caixas=c.log['mensagens'][antes:]
    painel=getattr(sap,'conflictDialog',None)
    caixa=[m for m in caixas if m['tipo']=='warning' and m['titulo']=='Camadas somente leitura']
    c.check('o 409 do Atualizar trava a camada e diz numa caixa, com o painel de conflitos aberto',
            not resposta.get('atualizado') and len(caixa)==1 and 'A classe '+COBTER+' ficou somente leitura' in caixa[0]['texto'] and
            not layer.isEditable() and layer.isReadOnly() and extra.isEditable() and not extra.isReadOnly() and
            painel is not None and painel.is_open(),(resposta,caixas,layer.isReadOnly(),extra.isReadOnly()))
    if painel is not None:
        try: painel.close()
        except RuntimeError: pass
    sap.conflictDialog=None
    if extra.isEditable(): extra.rollBack()
    # 2. O 409 do Finalizar (merge com conflito no lote).
    e.sessao_repo=e.lote
    e.dados_409={'permissoes':{'mudou':True,'somente_leitura':['edgv.'+EXTRA],'aviso':None}}
    e.pacote_fora={COBTER,EXTRA}; e.sem_escrita={COBTER,EXTRA}
    antes=len(c.log['mensagens'])
    try:
        sap.endActivity({'atividade_id':101,'sem_correcao':False}); erro=None
    except Exception as error:
        erro=error
    caixas=c.log['mensagens'][antes:]
    painel=getattr(sap,'conflictDialog',None)
    caixa=[m for m in caixas if m['tipo']=='warning' and m['titulo']=='Camadas somente leitura']
    c.check('o 409 do Finalizar trava a camada e diz numa caixa, e a atividade segue em execução',
            erro is not None and getattr(erro,'painelDeConflitos',False) and len(caixa)==1 and
            'A classe '+EXTRA+' ficou somente leitura neste clone' in caixa[0]['texto'] and extra.isReadOnly() and
            not extra.startEditing() and painel is not None and painel.is_open(),(str(erro),caixas,extra.isReadOnly()))
    if painel is not None:
        try: painel.close()
        except RuntimeError: pass
    sap.conflictDialog=None; e.dados_409={}
