"""Prova do contexto e da exceção de escopo (4.15.0, SAP 3.68.0: os três modos de produção),
no QGIS 4 real e sem interface.

Roda pela `prova_qgis.py` (o mesmo comando, com o nome do cenário), contra o servidor falso
deste diretório, que encena o `versionamento.contexto` do pacote, a leitura do clone do LOTE
pelo repasse (e a recusa da escrita nele) e a rota `.../excecao_escopo`.

O lote tem três classes: `cobter_massa_dagua_a`, que a atividade edita (uma feição dentro da
unidade de trabalho, a mesma `f1` do clone da atividade, e uma na margem), e
`infra_via_deslocamento_l` e `elemnat_ponto_cotado_p`, que a subfase não edita (uma feição
dentro da UT e uma na margem, cada).

- `contexto`: a atividade carrega e, com ela, o grupo "Contexto (somente leitura)" com as três
  classes do clone do lote, cada uma somente leitura pelo endereço (`somente_leitura=1`:
  `startEditing` recusa, e a escrita direta no provedor recusa sem pedido ao repasse), com o
  snapping ligado a elas (e às da atividade). A camada de contexto de `cobter_massa_dagua_a`
  só mostra a feição da margem (a da UT está na camada editável, que mostra as três do clone
  da atividade); as das outras classes mostram as duas. Carregar de novo não duplica.
  Reprova o HEAD (4.14.0: nenhum grupo de contexto) e as degradações `contexto` (o pacote
  sem leitura do contexto), `filtro` (sem o filtro da área de edição), `leitura` (o contexto
  aberto sem `somente_leitura`) e `snapping` (sem o snapping no contexto).

- `liberar_camada`: o botão "Liberar camada" aparece no painel da atividade; o diálogo lista só
  as classes do contexto que a atividade não edita, não deixa liberar com justificativa curta,
  e libera `infra_via_deslocamento_l` com a justificativa: o SAP recebe a classe e a
  justificativa; a camada da classe abre EDITÁVEL do clone da atividade (só a feição da UT) e
  o salvamento nela grava no clone da atividade, nunca no do lote; a camada de contexto da
  classe passa a mostrar só a margem; a mensagem diz que a edição vai à reconfirmação, marcada
  "editada fora do escopo"; o diálogo seguinte não oferece mais a classe. Numa sessão nova do
  QGIS (a camada e a lista em memória fora), carregar o contexto relê as exceções do SAP e
  reabre a camada liberada, editável, com o contexto filtrado. Reprova o HEAD (sem botão, sem
  rota) e as degradações `botao` (a ação não aparece), `abrir` (a camada liberada não abre),
  `filtro` (o contexto da classe liberada sem o filtro) e `excecoes` (as exceções do SAP não
  se releem numa sessão nova).

- `liberar_recusa`: a justificativa curta não sai do plugin; a recusa do SAP (409, a atividade
  em campo) aparece com a frase dele, o diálogo fica aberto e nada muda (sem camada nova, o
  contexto sem filtro); o SAP anterior à 3.68.0 (rota ausente, 404) diz a versão que a
  liberação pede; aberta só para ver, a ação não aparece e recusa sem pedido. Reprova as
  degradações `justificativa` (a régua dos 10 caracteres fora do plugin), `guarda` (a ação
  segue na atividade só para ver) e `recusa` (o plugin trata a recusa como liberação).

- `liberar_adiada`: o SAP grava a exceção e a entrega da classe ao clone fica para depois. (1) O
  409 `operacao_em_andamento` (a ampliação passou do teto e segue no serviço): a mensagem diz
  que a liberação foi registrada e que a camada abre no próximo "Atualizar com o lote", nunca
  "não foi liberada"; o diálogo fecha, o seguinte não oferece mais a classe, e nenhuma camada
  editável dela abre ainda; o "Atualizar com o lote" do painel do versionamento entrega a
  classe ao clone e abre a camada EDITÁVEL (só a feição da UT), com o contexto dela filtrado.
  (2) O erro com `dados.excecao` (a ampliação falhou depois do INSERT), pelo controlador: a
  mesma mensagem, e o Atualizar da prévia do finalizar (`settleUpdate`) abre a camada. Reprova
  o HEAD (4.15.0 antes do conserto: "A camada não foi liberada" e a classe some do diálogo sem
  abrir) e as degradações `adiada` (o plugin trata a exceção registrada como recusa) e
  `pendente` (o Atualizar não abre a camada da classe liberada).

Controle negativo pela variável `SAP_PROVA_DEGRADAR`, uma por vez: cada uma tem de reprovar.
"""
import copy
import os
from types import SimpleNamespace

SCENARIOS=('contexto','liberar_camada','liberar_recusa','liberar_adiada')

COBTER='cobter_massa_dagua_a'
LOTE_COBTER='edgv.'+COBTER
VIA='infra_via_deslocamento_l'
LOTE_VIA='edgv.'+VIA
PONTO='elemnat_ponto_cotado_p'
LOTE_PONTO='edgv.'+PONTO
GRUPO='Contexto (somente leitura)'
M1='00000000-0000-4000-8000-00000000e001'
V_DENTRO='00000000-0000-4000-8000-00000000e002'
V_MARGEM='00000000-0000-4000-8000-00000000e003'
P_DENTRO='00000000-0000-4000-8000-00000000e004'
P_MARGEM='00000000-0000-4000-8000-00000000e005'
JUSTIFICATIVA='A ponte nova cruza a drenagem dentro da UT.'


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
    if not nome:
        return
    from SAP_Operador.modules.qgis import contextoVersionado
    from SAP_Operador.controllers.remoteProdToolsDockCtrl import RemoteProdToolsDockCtrl
    from SAP_Operador.modules.sap.controllers.remoteSapCtrl import RemoteSapCtrl
    if nome=='contexto':
        RemoteProdToolsDockCtrl.loadContextLayers=lambda self:[]
    elif nome=='filtro':
        contextoVersionado.filtroForaDaArea=lambda layer,geometria,crs:''
    elif nome=='leitura':
        original=contextoVersionado.camadas.abrirCamadas
        contextoVersionado.camadas.abrirCamadas=lambda serviceBase,versionamento,lista,addToProject=True,somenteLeitura=False:\
            original(serviceBase,versionamento,lista,addToProject,False)
    elif nome=='snapping':
        contextoVersionado.ligarSnapping=lambda camadas,outras=():True
    elif nome=='botao':
        RemoteProdToolsDockCtrl.canReleaseLayer=lambda self:False
    elif nome=='abrir':
        RemoteProdToolsDockCtrl._openReleasedLayer=lambda self,entrada,serviceBase=None:(None,'degradado')
    elif nome=='excecoes':
        contextoVersionado.classesDasExcecoes=lambda resposta:[]
    elif nome=='justificativa':
        contextoVersionado.JUSTIFICATIVA_MINIMA=0
    elif nome=='guarda':
        RemoteProdToolsDockCtrl.isOwnActivity=lambda self:True
        RemoteProdToolsDockCtrl.refuseReadOnly=lambda self,action:False
    elif nome=='recusa':
        RemoteSapCtrl.releaseScopeException=lambda self,classe,justificativa:{'liberada':True,'erro':False,'aviso':False,
                                                                             'mensagem':'','dados':{}}
    elif nome=='adiada':
        RemoteSapCtrl.scopeExceptionRecorded=staticmethod(lambda error,dados=None:False)
    elif nome=='pendente':
        RemoteProdToolsDockCtrl.openPendingReleased=lambda self,answer:answer
    elif nome:
        raise SystemExit('degradação desconhecida: '+nome)


# O lote com contexto ----------------------------------------------------------------

def _preparar(c):
    """O clone do lote (três classes, com feição dentro da UT e na margem) e o contexto no pacote."""
    e=c.estado; sf=c.servidor_falso
    cobter=copy.deepcopy(e.specs[COBTER]); cobter['name']=LOTE_COBTER
    e.lote_specs={
        LOTE_COBTER:cobter,
        LOTE_VIA:{'name':LOTE_VIA,'geometry_type':'LineString','srid':4674,'z':False,
                  'fields':[{'name':'nome','kind':'text','nullable':True}]},
        LOTE_PONTO:{'name':LOTE_PONTO,'geometry_type':'Point','srid':4674,'z':False,
                    'fields':[{'name':'cota','kind':'integer','nullable':True}]},
    }
    f1=copy.deepcopy(e.features[COBTER][e.f1])
    e.lote_features={
        LOTE_COBTER:{e.f1:f1,
                     M1:{'id':M1,'properties':{'nome':'Lago da margem','tipo_massa_dagua':1,'subfase_id':7},
                         'geometry':sf.square(-50.88,-30.0)}},
        LOTE_VIA:{V_DENTRO:{'id':V_DENTRO,'properties':{'nome':'Via dentro'},
                            'geometry':{'type':'LineString','coordinates':[[-51.0,-29.99],[-50.95,-29.99]]}},
                  V_MARGEM:{'id':V_MARGEM,'properties':{'nome':'Via da margem'},
                            'geometry':{'type':'LineString','coordinates':[[-50.89,-29.99],[-50.87,-29.985]]}}},
        LOTE_PONTO:{P_DENTRO:{'id':P_DENTRO,'properties':{'cota':120},'geometry':{'type':'Point','coordinates':[-50.97,-29.98]}},
                    P_MARGEM:{'id':P_MARGEM,'properties':{'cota':95},'geometry':{'type':'Point','coordinates':[-50.885,-29.96]}}},
    }
    # Na forma de `contextoDoPacote` (ciclo_atividade.js, SAP 3.68.0): `datasets` como
    # {schema, nome, dataset}, `editaveis` no nome do serviço e a UT em GeoJSON 4674.
    e.contexto={
        'repo_id':e.lote,
        'datasets':[{'schema':'edgv','nome':n.split('.')[-1],'dataset':n} for n in (LOTE_COBTER,LOTE_VIA,LOTE_PONTO)],
        'editaveis':[LOTE_COBTER,'edgv.aux_revisao_p','edgv.aux_grid_revisao_a'],
        'area_edicao':{'type':'Polygon','coordinates':[[[-51.02,-30.02],[-50.9,-30.02],[-50.9,-29.95],[-51.02,-29.95],
                                                         [-51.02,-30.02]]]},
        'margem_m':100,
    }


def _abrir(c):
    c.ctrl.sapActivity=c.sap.getActivity()
    c.ctrl.loadActivityLayers()


def _camada(c,nome):
    from qgis.core import QgsVectorLayer
    return next((l for l in c.project.mapLayers().values() if isinstance(l,QgsVectorLayer) and l.name()==nome),None)


def _ids(layer):
    if layer is None: return None
    return {f.attribute('dsg_id') for f in layer.getFeatures()}


def _contexto(c,nome):
    return _camada(c,nome+' (contexto)')


def _liberada(c,nome):
    """A camada editável da classe, do clone da ATIVIDADE (nunca a de contexto)."""
    from SAP_Operador.modules.versionamento import provider as versioning
    for layer in c.project.mapLayers().values():
        try:
            if layer.providerType()!=versioning.PROVIDER_KEY or layer.name()!=nome: continue
            if versioning.parse_uri(layer.source())['repo']==c.estado.atividade: return layer
        except (ValueError,RuntimeError):
            continue
    return None


def _pedidos(c,fim,metodo):
    return [p for p in c.estado.pedidos if p['path'].endswith(fim) and p['method']==metodo]


def _escritas_no_lote(c):
    e=c.estado
    return [p for p in e.pedidos if p['method']!='GET' and '/repos/'+e.lote+'/' in p['path'] and '/sessions/' not in p['path']]


def _mensagens(c,antes,tipo=None,titulo=None):
    return [m for m in c.log['mensagens'][antes:] if (tipo is None or m['tipo']==tipo) and (titulo is None or m['titulo']==titulo)]


# Cenários ---------------------------------------------------------------------------

def contexto(c):
    from SAP_Operador.modules.qgis import contextoVersionado
    from qgis.core import Qgis,QgsSnappingConfig
    degradar(os.environ.get('SAP_PROVA_DEGRADAR',''))
    e=c.estado
    _preparar(c)
    # O snapping de partida conhecido (desligado, só a camada ativa), e não o do perfil do QGIS de
    # quem roda a prova: o controle `snapping` só reprova se o plugin é quem o liga.
    inicial=QgsSnappingConfig(c.project); inicial.setEnabled(False); inicial.setMode(Qgis.SnappingMode.ActiveLayer)
    c.project.setSnappingConfig(inicial)
    antes=len(c.log['mensagens'])
    _abrir(c)
    grupo=c.project.layerTreeRoot().findGroup(GRUPO)
    nomes=sorted(n.layer().name() for n in grupo.findLayers()) if grupo is not None else None
    c.check('o grupo "Contexto (somente leitura)" traz as três classes do clone do lote',
            nomes==sorted([COBTER+' (contexto)',VIA+' (contexto)',PONTO+' (contexto)']),nomes)
    ctx={nome:_contexto(c,nome) for nome in (COBTER,VIA,PONTO)}
    if any(l is None for l in ctx.values()):
        return c.check('as camadas de contexto abrem',False,{k:v is not None for k,v in ctx.items()})
    c.check('as camadas de contexto leem o clone do lote',
            all(contextoVersionado.dadosDoContexto(l)['repo_id']==e.lote and e.lote in l.source() for l in ctx.values()),
            [l.source()[:200] for l in ctx.values()])
    c.check('o contexto é somente leitura: endereço somente_leitura, camada travada, startEditing recusado',
            all(contextoVersionado.ehSomenteLeitura(l) and l.readOnly() and not l.startEditing() and not l.isEditable()
                for l in ctx.values()),
            {k:(contextoVersionado.ehSomenteLeitura(l),l.readOnly(),l.isEditable()) for k,l in ctx.items()})
    alvo=next((f for f in ctx[VIA].getFeatures() if f.attribute('dsg_id')==V_MARGEM),None)
    antesEscrita=len(_escritas_no_lote(c))
    ok=ctx[VIA].dataProvider().changeAttributeValues({alvo.id():{ctx[VIA].fields().indexOf('nome'):'gravado'}}) \
        if alvo is not None else True
    c.check('a escrita direta no contexto recusa sem pedido ao clone do lote',
            not ok and len(_escritas_no_lote(c))==antesEscrita and not e.escritas_no_lote and
            e.lote_features[LOTE_VIA][V_MARGEM]['properties']['nome']=='Via da margem',(ok,len(_escritas_no_lote(c))-antesEscrita))
    editavel=_camada(c,COBTER)
    c.check('a camada editável da atividade mostra as três feições do clone da atividade',
            editavel is not None and _ids(editavel)=={e.f1,e.f2,e.f3},_ids(editavel))
    c.check('o contexto da classe editável só mostra a margem: a feição da UT está na camada editável',
            _ids(ctx[COBTER])=={M1} and ctx[COBTER].featureCount()==1 and 'intersects' in ctx[COBTER].subsetString(),
            (_ids(ctx[COBTER]),ctx[COBTER].subsetString()[:200]))
    c.check('o contexto das classes que a atividade não edita mostra tudo, dentro e fora da UT',
            _ids(ctx[VIA])=={V_DENTRO,V_MARGEM} and _ids(ctx[PONTO])=={P_DENTRO,P_MARGEM} and
            not ctx[VIA].subsetString() and not ctx[PONTO].subsetString(),(_ids(ctx[VIA]),_ids(ctx[PONTO])))
    c.check('o filtro da área vai no endereço (o projeto salvo reabre filtrado)',
            'intersects' in ctx[COBTER].source(),ctx[COBTER].source()[:300])
    c.check('o snapping vale nas camadas de contexto e nas da atividade',
            all(contextoVersionado.snappingLigado(l) for l in ctx.values()) and editavel is not None and
            contextoVersionado.snappingLigado(editavel),
            {k:contextoVersionado.snappingLigado(l) for k,l in ctx.items()})
    c.check('nenhum aviso de contexto faltando',not _mensagens(c,antes,titulo='Contexto'),_mensagens(c,antes,titulo='Contexto'))
    c.ctrl.loadActivityLayers()
    contagem=sum(1 for l in c.project.mapLayers().values() if contextoVersionado.ehContexto(l))
    c.check('carregar de novo não duplica o contexto',contagem==3,contagem)
    c.log['contexto']={'nomes':nomes,'filtro':ctx[COBTER].subsetString()[:200]}


def liberar_camada(c):
    from qgis.PyQt import QtWidgets
    from SAP_Operador.modules.qgis import contextoVersionado
    from SAP_Operador.widgets.activityInfo import ActivityInfo
    degradar(os.environ.get('SAP_PROVA_DEGRADAR',''))
    e=c.estado; ctrl=c.ctrl
    _preparar(c)
    _abrir(c)
    info=ActivityInfo(ctrl); info.setButtons()
    c.check('o botão "Liberar camada" aparece no painel da atividade com contexto',
            not info.releaseLayerButton.isHidden(),info.releaseLayerButton.isHidden())
    dialogo=ctrl.showReleaseLayerDialog()
    if dialogo is None:
        return c.check('o diálogo "Liberar camada" abre',False,c.log['mensagens'][-2:])
    oferecidas=[dialogo.classCb.itemText(i) for i in range(dialogo.classCb.count())]
    c.check('o diálogo lista só as classes do contexto que a atividade não edita',oferecidas==[PONTO,VIA],oferecidas)
    dialogo.selectClass(VIA)
    dialogo.reasonTe.setPlainText('curta')
    curta=dialogo.okBtn.isEnabled()
    dialogo.okBtn.click()
    c.check('justificativa curta: o botão fica desligado e nada vai ao SAP',
            not curta and not _pedidos(c,'/excecao_escopo','POST'),(curta,len(_pedidos(c,'/excecao_escopo','POST'))))
    antes=len(c.log['mensagens'])
    dialogo.reasonTe.setPlainText(JUSTIFICATIVA)
    dialogo.okBtn.click()
    pedidos=_pedidos(c,'/excecao_escopo','POST')
    c.check('o SAP recebe a classe e a justificativa, uma vez',
            len(pedidos)==1 and pedidos[0]['body']=={'classe':LOTE_VIA,'justificativa':JUSTIFICATIVA} and
            '/versionamento/atividade/101/excecao_escopo' in pedidos[0]['path'],[p['body'] for p in pedidos])
    liberada=_liberada(c,VIA)
    c.check('a camada da classe abre editável, do clone da atividade, só com a feição da UT',
            liberada is not None and not contextoVersionado.ehSomenteLeitura(liberada) and not liberada.readOnly() and
            liberada.startEditing() and _ids(liberada)=={V_DENTRO},
            None if liberada is None else (liberada.source()[:200],liberada.readOnly(),_ids(liberada)))
    if liberada is not None and liberada.isEditable():
        indice=liberada.fields().indexOf('nome')
        fid=next((f.id() for f in liberada.getFeatures() if f.attribute('dsg_id')==V_DENTRO),None)
        salvo=fid is not None and liberada.changeAttributeValue(fid,indice,'Via editada fora do escopo') and liberada.commitChanges()
        c.check('o salvamento na camada liberada grava no clone da atividade, nunca no do lote',
                salvo and e.features.get(LOTE_VIA,{}).get(V_DENTRO,{}).get('properties',{}).get('nome')=='Via editada fora do escopo'
                and e.lote_features[LOTE_VIA][V_DENTRO]['properties']['nome']=='Via dentro' and not _escritas_no_lote(c),
                (salvo,liberada.commitErrors(),len(_escritas_no_lote(c))))
    ctxVia=_contexto(c,VIA)
    c.check('o contexto da classe liberada passa a mostrar só a margem, e segue somente leitura',
            ctxVia is not None and _ids(ctxVia)=={V_MARGEM} and contextoVersionado.ehSomenteLeitura(ctxVia) and
            not ctxVia.startEditing(),None if ctxVia is None else (_ids(ctxVia),ctxVia.subsetString()[:200]))
    avisos=_mensagens(c,antes,'information','Camada liberada')
    c.check('a mensagem diz que a edição da classe vai à reconfirmação, marcada "editada fora do escopo"',
            len(avisos)==1 and 'A classe '+VIA+' foi liberada nesta atividade.' in avisos[0]['texto'] and
            'reconfirmação' in avisos[0]['texto'] and '"editada fora do escopo"' in avisos[0]['texto'],
            c.log['mensagens'][antes:])
    c.check('o diálogo fecha aceito',dialogo.result()==QtWidgets.QDialog.DialogCode.Accepted,dialogo.result())
    segundo=ctrl.showReleaseLayerDialog()
    restantes=[segundo.classCb.itemText(i) for i in range(segundo.classCb.count())] if segundo is not None else None
    c.check('o diálogo seguinte não oferece mais a classe liberada',restantes==[PONTO],restantes)
    if segundo is not None: segundo.close()

    # Uma sessão nova do QGIS: a camada liberada e a lista em memória fora; o SAP lembra.
    if liberada is not None: c.project.removeMapLayer(liberada.id())
    if ctxVia is not None: c.project.removeMapLayer(ctxVia.id())
    ctrl.scopeExceptions=None
    lidas=len(_pedidos(c,'/excecao_escopo','GET'))
    ctrl.loadContextLayers()
    de_novo=_liberada(c,VIA); ctxVia=_contexto(c,VIA)
    c.check('numa sessão nova, as exceções se releem do SAP e a camada liberada reabre editável, com o contexto filtrado',
            len(_pedidos(c,'/excecao_escopo','GET'))>lidas and de_novo is not None and not de_novo.readOnly() and
            de_novo.startEditing() and ctxVia is not None and _ids(ctxVia)=={V_MARGEM},
            (len(_pedidos(c,'/excecao_escopo','GET'))-lidas,de_novo is not None,None if ctxVia is None else _ids(ctxVia)))
    if de_novo is not None and de_novo.isEditable(): de_novo.rollBack()
    c.log['liberar_camada']={'oferecidas':oferecidas,'mensagem':avisos[0]['texto'] if avisos else None}


def liberar_recusa(c):
    from SAP_Operador.modules.qgis import contextoVersionado
    from SAP_Operador.widgets.activityInfo import ActivityInfo
    degradar(os.environ.get('SAP_PROVA_DEGRADAR',''))
    e=c.estado; ctrl=c.ctrl
    _preparar(c)
    _abrir(c)
    entrada=contextoVersionado.entradaDeClasse(LOTE_VIA)

    # 1. A justificativa curta não sai do plugin, nem pelo controlador.
    antes=len(c.log['mensagens'])
    resposta=ctrl.releaseLayer(entrada,'  curta   ')
    c.check('a justificativa curta recusa no plugin, sem pedido ao SAP',
            not resposta.get('liberada') and not _pedidos(c,'/excecao_escopo','POST') and
            any('pelo menos 10 caracteres' in m['texto'] for m in _mensagens(c,antes)),(resposta,len(e.excecoes_pedidas)))

    # 2. A recusa do SAP (a atividade em campo): a frase dele, o diálogo aberto, nada muda.
    e.recusar_excecao=(409,'em_campo','A atividade está em campo: a exceção de escopo se pede com ela de volta ao servidor.')
    dialogo=ctrl.showReleaseLayerDialog()
    antes=len(c.log['mensagens'])
    if dialogo is not None:
        dialogo.selectClass(VIA); dialogo.reasonTe.setPlainText(JUSTIFICATIVA); dialogo.okBtn.click()
    avisos=_mensagens(c,antes,'warning','Liberar camada')
    ctxVia=_contexto(c,VIA)
    c.check('a recusa do SAP aparece com a frase dele, e o diálogo fica aberto',
            dialogo is not None and len(avisos)==1 and 'A atividade está em campo' in avisos[0]['texto'] and
            dialogo.isVisible() and not (dialogo.lastAnswer or {}).get('liberada'),
            (avisos,None if dialogo is None else dialogo.isVisible()))
    c.check('recusada, nada muda: sem camada editável da classe e o contexto dela sem filtro',
            _liberada(c,VIA) is None and ctxVia is not None and _ids(ctxVia)=={V_DENTRO,V_MARGEM} and
            not ctxVia.subsetString() and not _mensagens(c,antes,'information','Camada liberada'),
            (_liberada(c,VIA) is not None,None if ctxVia is None else _ids(ctxVia)))
    if dialogo is not None: dialogo.close()

    # 3. O SAP anterior à 3.68.0: a rota ausente.
    e.recusar_excecao=None; e.rota_excecao=False
    antes=len(c.log['mensagens'])
    resposta=ctrl.releaseLayer(entrada,JUSTIFICATIVA)
    c.check('o SAP sem a rota: a mensagem diz a versão que a liberação pede',
            not resposta.get('liberada') and '3.68.0' in (resposta.get('mensagem') or '') and _liberada(c,VIA) is None,resposta)
    e.rota_excecao=True

    # 4. Aberta só para ver: a ação não aparece e recusa sem pedido.
    ctrl.externalSession={'servidor':c.url,'token':e.token,'reautenticar':None,'somente_leitura':True}
    try:
        info=ActivityInfo(ctrl); info.setButtons()
        postados=len(_pedidos(c,'/excecao_escopo','POST'))
        antes=len(c.log['mensagens'])
        aberto=ctrl.showReleaseLayerDialog()
        resposta=ctrl.releaseLayer(entrada,JUSTIFICATIVA)
        c.check('só para ver: o botão não aparece, o diálogo não abre e nada vai ao SAP',
                info.releaseLayerButton.isHidden() and aberto is None and not resposta.get('liberada') and
                len(_pedidos(c,'/excecao_escopo','POST'))==postados and
                any('só para ver' in m['texto'] for m in _mensagens(c,antes)),
                (info.releaseLayerButton.isHidden(),aberto is not None,resposta,len(_pedidos(c,'/excecao_escopo','POST'))-postados))
    finally:
        ctrl.externalSession=None
    c.check('nenhuma exceção gravada no SAP',not e.excecoes,e.excecoes)


def liberar_adiada(c):
    from qgis.PyQt import QtWidgets
    from SAP_Operador.modules.qgis import contextoVersionado
    degradar(os.environ.get('SAP_PROVA_DEGRADAR',''))
    e=c.estado; ctrl=c.ctrl
    _preparar(c)
    _abrir(c)

    # 1. O 409 `operacao_em_andamento`: a exceção gravada, a ampliação seguindo no serviço.
    e.excecao_adiada=(409,'operacao_em_andamento',
                      'A ampliação do clone da atividade passou de 25 s e segue no serviço de versionamento.',False)
    dialogo=ctrl.showReleaseLayerDialog()
    if dialogo is None:
        return c.check('o diálogo "Liberar camada" abre',False,c.log['mensagens'][-2:])
    antes=len(c.log['mensagens'])
    dialogo.selectClass(VIA); dialogo.reasonTe.setPlainText(JUSTIFICATIVA); dialogo.okBtn.click()
    e.excecao_adiada=None
    avisos=_mensagens(c,antes,'warning','Liberar camada')
    textos=[m['texto'] for m in c.log['mensagens'][antes:]]
    c.check('409 em andamento: um pedido, e o SAP gravou a exceção',
            len(_pedidos(c,'/excecao_escopo','POST'))==1 and [x['classe'] for x in e.excecoes]==[LOTE_VIA],
            (len(_pedidos(c,'/excecao_escopo','POST')),e.excecoes))
    c.check('409 em andamento: a mensagem diz que a liberação foi registrada e que a camada abre no próximo '
            '"Atualizar com o lote", nunca "não foi liberada"',
            len(avisos)==1 and 'foi registrada' in avisos[0]['texto'] and '"Atualizar com o lote"' in avisos[0]['texto'] and
            not any('não foi liberada' in t for t in textos) and not _mensagens(c,antes,'critical'),textos)
    c.check('409 em andamento: o diálogo fecha, e a camada editável ainda não abre (a classe não chegou ao clone)',
            dialogo.result()==QtWidgets.QDialog.DialogCode.Accepted and not dialogo.isVisible() and _liberada(c,VIA) is None,
            (dialogo.result(),dialogo.isVisible(),_liberada(c,VIA) is not None))
    segundo=ctrl.showReleaseLayerDialog()
    restantes=[segundo.classCb.itemText(i) for i in range(segundo.classCb.count())] if segundo is not None else None
    if segundo is not None: segundo.close()
    pendentes=[x['nome'] for x in ctrl.pendingReleased()]
    c.check('409 em andamento: a classe fica liberada (o diálogo seguinte não a oferece) e espera o Atualizar',
            restantes==[PONTO] and pendentes==[VIA],(restantes,pendentes))

    # O "Atualizar com o lote" do painel do versionamento entrega a classe e abre a camada.
    ctrl.qgis.getMainWindow=lambda:None
    panel=ctrl.showVersioningPanel()
    atualizacoes=len(e.atualizacoes)
    resposta=panel.guard(lambda:panel.update_from_parent()) or {}
    liberada=_liberada(c,VIA)
    c.check('o Atualizar do painel abre a camada da classe liberada, editável, do clone da atividade, só com a feição da UT',
            len(e.atualizacoes)==atualizacoes+1 and resposta.get('atualizado') and liberada is not None and
            not contextoVersionado.ehSomenteLeitura(liberada) and not liberada.readOnly() and liberada.startEditing() and
            _ids(liberada)=={V_DENTRO},
            (len(e.atualizacoes)-atualizacoes,resposta.get('mensagem'),
             None if liberada is None else (liberada.source()[:200],liberada.readOnly(),_ids(liberada))))
    if liberada is not None and liberada.isEditable(): liberada.rollBack()
    ctxVia=_contexto(c,VIA)
    c.check('depois do Atualizar, o contexto da classe liberada mostra só a margem, e a frase diz que a camada abriu',
            ctxVia is not None and _ids(ctxVia)=={V_MARGEM} and 'abriu editável' in (resposta.get('mensagem') or '') and
            'abriu editável' in panel.notice.text() and not ctrl.pendingReleased(),
            (None if ctxVia is None else _ids(ctxVia),resposta.get('mensagem'),panel.notice.text()))
    panel.close()

    # 2. O erro com `dados.excecao`: a ampliação falhou depois do INSERT.
    ponto=contextoVersionado.entradaDeClasse(LOTE_PONTO)
    e.excecao_adiada=(500,None,'A exceção de escopo da classe '+LOTE_PONTO+' ficou registrada, mas o clone da atividade não '
                      'a recebeu: o serviço não respondeu. Clique em Atualizar com o lote, ou repita a liberação, para '
                      'entregá-la.',True)
    antes=len(c.log['mensagens'])
    resposta=ctrl.releaseLayer(ponto,JUSTIFICATIVA)
    e.excecao_adiada=None
    textos=[m['texto'] for m in c.log['mensagens'][antes:]]
    c.check('erro com dados.excecao: registrada, a mensagem diz o próximo "Atualizar com o lote", sem "não foi liberada"',
            resposta.get('registrada') and not resposta.get('liberada') and
            len(_mensagens(c,antes,'warning','Liberar camada'))==1 and
            any('foi registrada' in t and '"Atualizar com o lote"' in t for t in textos) and
            not any('não foi liberada' in t for t in textos) and _liberada(c,PONTO) is None and
            [x['nome'] for x in ctrl.pendingReleased()]==[PONTO],(resposta,textos))
    resposta=ctrl.settleUpdate(ctrl.sap.updateVersionedActivity(None,onSettled=ctrl.settleUpdate)) or {}
    camada=_liberada(c,PONTO)
    c.check('erro com dados.excecao: o Atualizar da prévia abre a camada editável, só com a feição da UT',
            resposta.get('atualizado') and camada is not None and not camada.readOnly() and camada.startEditing() and
            _ids(camada)=={P_DENTRO} and not ctrl.pendingReleased(),
            (resposta.get('mensagem'),None if camada is None else (camada.readOnly(),_ids(camada))))
    if camada is not None and camada.isEditable(): camada.rollBack()
    c.check('nenhuma escrita no clone do lote',not _escritas_no_lote(c) and not e.escritas_no_lote,len(_escritas_no_lote(c)))
    c.log['liberar_adiada']={'mensagem_409':avisos[0]['texto'] if avisos else None,'atualizar':resposta.get('mensagem')}
