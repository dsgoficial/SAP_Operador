"""Pendências do SAP Operador decididas pelo chefe da DGEO em 2026-12-05 (o SAP
3.0 só lança com todas resolvidas), no QGIS 4 real e sem interface.

Roda pelo mesmo comando da prova_qgis.py, com o nome do cenário:
    "<QGIS>\\bin\\python-qgis.bat" prova_qgis.py <cenario> <saida.json> [<pasta-mãe do SAP_Operador>]

Cada cenário diz como reprova o código anterior (para reprovar, extraia o HEAD
com `git archive HEAD` numa pasta chamada SAP_Operador e passe a pasta-mãe).
Todas as verificações de um cenário rodam; o cenário falha no fim se alguma
falhou, e o log diz quais.

- `fila_vazia` (D8): o /distribuicao/inicia da fila vazia responde 400 com
  `success` true e `codigo: 'fila_vazia'`. Com a frase trocada e o código, o
  operador vê "Não há atividades disponíveis" e a janela fecha; com a frase
  antiga num 400 de outro código, vê o erro. O anterior decidia pela frase:
  erro no primeiro caso, "sem atividades" no segundo.
- `estatistica_regras` (D10): a Estatística de Regras que não rodou é um
  estado próprio (None), e o Finalizar barra com "ainda não rodou"; com
  violações, barra com "há N violação(ões)", outra frase; com zero, segue para
  o diálogo; na etapa de revisão (2), segue sem ela. O anterior começava em 1 e
  dava a mesma frase nos dois casos. Reprova também quem zerar o estado
  inicial: o Finalizar chegaria ao diálogo sem a estatística.
- `finalizar_sem_salvar`: o Finalizar com edição não salva na camada
  versionada grava no clone (POST /features) ANTES do diálogo de finalizar, e a
  camada fica sem edição pendente; o salvamento recusado não abre o diálogo,
  mostra o motivo e deixa a edição no buffer; a camada comum modificada barra
  com "Salve todas suas alterações". Comportamento inalterado (prova do caso
  não exercitado): reprova o código degradado sem o salvamento antes do
  diálogo.
- `microcontrole_fila` (J14/D9): a fila do microcontrole com um payload que o
  SAP recusa (400, 413) na frente descarta só ele, com registro no log, e envia
  os seguintes; sem rede, com 5xx, 401 ou 403, para e guarda tudo; o envio novo
  recusado não entra na fila. O anterior parava no primeiro erro e travava os
  seguintes até o corte de 1000.
- `tempo_limite` (D7): o POST ao serviço (salvamento, desfazer, divisão,
  fusão, resolução) espera até 120 s; a leitura continua em 30 s. Um servidor
  que responde o POST em 35 s: o anterior desistia em 30 s ("inacessível").
- `caminho_longo`: com a pasta do perfil do QGIS acima de 200 caracteres, o
  plugin avisa ao abrir (barra de mensagens e log, com a orientação) e de novo
  no primeiro "Entrar"; com caminho curto, nada. O anterior não avisava.
"""
import json
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace
from urllib.parse import urlsplit

SCENARIOS=('fila_vazia','estatistica_regras','finalizar_sem_salvar','microcontrole_fila','tempo_limite','caminho_longo')

COBTER='cobter_massa_dagua_a'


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


# Apoio ----------------------------------------------------------------------------

def mensagens(c,desde,tipo=None):
    return [m for m in c.log['mensagens'][desde:] if tipo is None or m['tipo']==tipo]


def capturar_log():
    from qgis.core import QgsApplication
    capturado=[]
    ml=QgsApplication.messageLog()
    # O QGIS 4.2.1 emite só o messageReceivedWithFormat (medido em 2026-12-05).
    if hasattr(ml,'messageReceivedWithFormat'):
        ml.messageReceivedWithFormat.connect(lambda message,tag,level,fmt:capturado.append((tag,message)))
    else:
        ml.messageReceived.connect(lambda message,tag,level:capturado.append((tag,message)))
    return capturado


def esperar_eventos(n=5):
    from qgis.core import QgsApplication
    for _ in range(n): QgsApplication.processEvents()


def servidor(responder):
    """Servidor HTTP no loopback, porta livre: `responder(method, path, body)` devolve (status, corpo)."""
    class H(BaseHTTPRequestHandler):
        def log_message(self,*a): pass

        def _go(self,method):
            size=int(self.headers.get('Content-Length') or 0)
            raw=self.rfile.read(size) if size else b''
            try: body=json.loads(raw.decode('utf-8')) if raw else None
            except ValueError: body=raw.decode('utf-8','replace')
            status,payload=responder(method,urlsplit(self.path).path,body)
            data=json.dumps(payload,ensure_ascii=False).encode('utf-8')
            try:
                self.send_response(status); self.send_header('Content-Type','application/json')
                self.send_header('Content-Length',str(len(data))); self.end_headers(); self.wfile.write(data)
            except OSError:
                pass

        def do_GET(self): self._go('GET')
        def do_POST(self): self._go('POST')
    server=ThreadingHTTPServer(('127.0.0.1',0),H)
    server.daemon_threads=True
    threading.Thread(target=server.serve_forever,daemon=True).start()
    return server,'http://127.0.0.1:'+str(server.server_address[1])


def carregar(c):
    from qgis.core import QgsVectorLayer
    c.ctrl.sapActivity=c.sap.getActivity()
    c.ctrl.loadActivityLayers()
    return {layer.name():layer for layer in c.project.mapLayers().values()
            if isinstance(layer,QgsVectorLayer) and layer.name()!='moldura'}


def dialogo_de_finalizar(c):
    """Troca o diálogo de finalizar do SAP por um registro; devolve a lista de chamadas."""
    chamadas=[]

    def show(*args,**kwargs):
        chamadas.append({'args':[str(a) for a in args],'posts':posts_features(c)})
        return False   # o operador cancela: nada de resetProject
    c.sap.showEndActivityDialog=show
    return chamadas


def posts_features(c):
    return len([p for p in c.estado.pedidos if p['method']=='POST' and p['path'].endswith('/features')])


# D8 -------------------------------------------------------------------------------

def fila_vazia(c):
    from qgis.PyQt import QtWidgets
    sf=c.servidor_falso
    original=sf.Handler._route
    resposta={}

    def route(self,method):
        path=urlsplit(self.path).path
        if path=='/api/distribuicao/verifica':
            with self.estado.lock:
                self.estado.pedidos.append({'method':method,'path':path,'query':{},'body':None})
            return self._send(200,{'version':'3.32.0','success':True,'message':'Sem atividade em execução','dados':None})
        if path=='/api/distribuicao/inicia' and method=='POST':
            self._body()
            with self.estado.lock:
                self.estado.pedidos.append({'method':method,'path':path,'query':{},'body':None})
            return self._send(resposta['status'],resposta['corpo'])
        return original(self,method)
    sf.Handler._route=route
    fechou=[]
    realClose=c.ctrl.closeOperatorWindow
    c.ctrl.closeOperatorWindow=lambda:fechou.append(1)
    # O verificador da moldura sem atividade aberta: o stop() dele apaga os
    # atributos (`del`), e um segundo stop() sem start() levanta AttributeError
    # (achado da prova, fora do D8); aqui só se registra que a limpeza o parou.
    paradas=[]
    realValidate=c.ctrl.validateUserOperations
    c.ctrl.validateUserOperations=SimpleNamespace(stop=lambda:paradas.append(1))
    try:
        casos=[
            ('frase nova com o código fila_vazia',400,
             {'version':'3.40.0','success':True,'message':'Fila de trabalho vazia por enquanto.','dados':None,'codigo':'fila_vazia'},True),
            ('frase de sempre com o código fila_vazia',400,
             {'version':'3.40.0','success':True,'message':'Sem atividades disponíveis para iniciar','dados':None,'codigo':'fila_vazia'},True),
            ('a frase de sempre num 400 de outro código',400,
             {'version':'3.40.0','success':False,'message':'Sem atividades disponíveis para iniciar: a subfase está bloqueada.',
              'dados':None,'codigo':'subfase_bloqueada'},False),
            ('a frase de sempre sem código',400,
             {'version':'3.40.0','success':False,'message':'Sem atividades disponíveis para iniciar','dados':None},False),
        ]
        for rotulo,status,corpo,vazia in casos:
            resposta.update(status=status,corpo=corpo)
            del fechou[:]
            c.ctrl.productionTools=QtWidgets.QDockWidget()
            n=len(c.log['mensagens'])
            iniciou=len([p for p in c.estado.pedidos if p['path']=='/api/distribuicao/inicia'])
            resultado=c.ctrl.reload()
            pediu=len([p for p in c.estado.pedidos if p['path']=='/api/distribuicao/inicia'])==iniciou+1
            info=[m for m in mensagens(c,n,'information') if 'Não há atividades disponíveis' in m['texto']]
            erro=[m for m in mensagens(c,n,'warning') if 'erro inesperado' in m['texto']]
            if vazia:
                c.check('D8, {0}: "Não há atividades disponíveis" e a janela fecha'.format(rotulo),
                        pediu and resultado is False and len(info)==1 and not erro and fechou==[1],
                        (pediu,resultado,mensagens(c,n),fechou))
            else:
                c.check('D8, {0}: é erro, não fila vazia'.format(rotulo),
                        pediu and resultado is False and not info and len(erro)==1 and corpo['message'] in erro[0]['texto'] and fechou==[],
                        (pediu,resultado,mensagens(c,n),fechou))
        # O código chega no erro do SAP, lido do corpo.
        from SAP_Operador.modules.sap.api.sapHttp import SapHttpError
        resposta.update(status=400,corpo=casos[0][2])
        try:
            c.sap.sapApi.initActivity(); erro=None
        except Exception as error:
            erro=error
        c.check('D8: o SapHttpError traz o status e o codigo do corpo',
                isinstance(erro,SapHttpError) and erro.status==400 and getattr(erro,'codigo',None)=='fila_vazia',
                (type(erro).__name__,getattr(erro,'status',None),getattr(erro,'codigo',None)))
        c.check('D8: a fila vazia limpou o verificador da moldura (cleanupAfterNoActivities)',len(paradas)==2,paradas)
    finally:
        sf.Handler._route=original
        c.ctrl.closeOperatorWindow=realClose
        c.ctrl.validateUserOperations=realValidate


# D10 ------------------------------------------------------------------------------

def estatistica_regras(c):
    from SAP_Operador.controllers.prodToolsCtrl import ProdToolsCtrl
    carregar(c)
    ctrl=c.ctrl
    c.check('D10: atividade com regras, a estatística começa como "não rodada" (None)',ctrl.total_rule_violations is None,
            ctrl.total_rule_violations)
    chamadas=dialogo_de_finalizar(c)

    def finalizar():
        n=len(c.log['mensagens']); antes=len(chamadas)
        ctrl.showEndActivityDialog()
        return mensagens(c,n),len(chamadas)-antes

    msgs,dialogos=finalizar()
    nao_rodou=[m['texto'] for m in msgs if 'ainda não rodou' in m['texto'] and 'Estatística de Regras' in m['texto']]
    c.check('D10: sem a estatística, o Finalizar barra com "Rode a rotina de Estatística de Regras... ainda não rodou"',
            dialogos==0 and len(nao_rodou)==1,(dialogos,msgs))

    real=ProdToolsCtrl.runRuleStatistics
    try:
        ProdToolsCtrl.runRuleStatistics=lambda self,routineData:{
            'Preencher atributo: Tipo de massa d água vazio':[c.estado.f2,c.estado.f3],'Outra regra (sem efeito)':[1]}
        ctrl.runRuleStatistics({'ruleStatistics':[]})
        msgs,dialogos=finalizar()
        violacoes=[m['texto'] for m in msgs if 'há 2 violação' in m['texto']]
        c.check('D10: com 2 violações, o Finalizar barra com "há 2 violação(ões)", outra frase que a da não rodada',
                ctrl.total_rule_violations==2 and dialogos==0 and len(violacoes)==1 and not any('ainda não rodou' in m['texto'] for m in msgs),
                (ctrl.total_rule_violations,dialogos,msgs))
        ProdToolsCtrl.runRuleStatistics=lambda self,routineData:{'Preencher atributo: Tipo de massa d água vazio':[]}
        ctrl.runRuleStatistics({'ruleStatistics':[]})
        msgs,dialogos=finalizar()
        c.check('D10: com zero violação, o Finalizar segue para o diálogo',ctrl.total_rule_violations==0 and dialogos==1,
                (ctrl.total_rule_violations,dialogos,msgs))
    finally:
        ProdToolsCtrl.runRuleStatistics=real

    # Etapa de revisão (2): a estatística não barra, rodada ou não (regra de 02SET25).
    ctrl.total_rule_violations=type(ctrl).__init__.__globals__.get('RULE_STATISTICS_NOT_RUN',1)
    etapa=ctrl.sapActivity.getStepTypeId
    ctrl.sapActivity.getStepTypeId=lambda:2
    try:
        msgs,dialogos=finalizar()
    finally:
        ctrl.sapActivity.getStepTypeId=etapa
    c.check('D10: na etapa de revisão, a estatística não rodada não barra o Finalizar',dialogos==1,(dialogos,msgs))


# Finalizar com edição não salva -----------------------------------------------------

def finalizar_sem_salvar(c):
    from qgis.core import QgsFeature,QgsGeometry,QgsVectorLayer
    layers=carregar(c)
    ctrl=c.ctrl
    ctrl.total_rule_violations=0   # a estatística fora do caminho: a prova é do salvamento
    chamadas=dialogo_de_finalizar(c)
    cobter=layers[COBTER]
    alvo=next(f for f in cobter.getFeatures() if f['dsg_id']==c.estado.f1)
    campo=cobter.fields().indexFromName('nome')

    c.check('editar a camada versionada',cobter.startEditing() and cobter.changeAttributeValue(alvo.id(),campo,'Lago editado antes de finalizar'))
    antes=posts_features(c)
    n=len(c.log['mensagens'])
    ctrl.showEndActivityDialog()
    gravado=c.estado.features[COBTER][c.estado.f1]['properties'].get('nome')
    c.check('Finalizar com edição não salva: o POST /features sai ANTES do diálogo',
            len(chamadas)==1 and chamadas[0]['posts']==antes+1,(chamadas,antes,mensagens(c,n)))
    c.check('Finalizar com edição não salva: o serviço tem a edição e a camada fica sem pendência',
            gravado=='Lago editado antes de finalizar' and not cobter.isModified(),(gravado,cobter.isModified()))
    c.check('Finalizar com edição não salva: nenhum aviso ao operador',not mensagens(c,n),mensagens(c,n))

    # Salvamento recusado (permissão de campo do servidor falso): sem diálogo, com o motivo.
    alvo=next(f for f in cobter.getFeatures() if f['dsg_id']==c.estado.f1)
    cobter.startEditing(); cobter.changeAttributeValue(alvo.id(),campo,'PROIBIDO')
    antes_dialogo=len(chamadas); n=len(c.log['mensagens'])
    ctrl.showEndActivityDialog()
    recusa=[m for m in mensagens(c,n) if 'Salvamento recusado antes de finalizar' in m['texto']]
    c.check('Salvamento recusado no Finalizar: sem diálogo, com o motivo, e a edição continua no buffer',
            len(chamadas)==antes_dialogo and len(recusa)==1 and cobter.isModified() and
            c.estado.features[COBTER][c.estado.f1]['properties'].get('nome')=='Lago editado antes de finalizar',
            (len(chamadas)-antes_dialogo,mensagens(c,n),cobter.isModified()))
    cobter.rollBack()

    # Camada comum modificada: o aviso de sempre, sem diálogo.
    comum=QgsVectorLayer('Point?crs=EPSG:4674&field=nome:string','camada_comum','memory')
    c.project.addMapLayer(comum)
    comum.startEditing()
    f=QgsFeature(comum.fields()); f.setGeometry(QgsGeometry.fromWkt('POINT(-50.95 -29.99)')); comum.addFeature(f)
    antes_dialogo=len(chamadas); n=len(c.log['mensagens'])
    ctrl.showEndActivityDialog()
    c.check('Camada comum modificada no Finalizar: "Salve todas suas alterações", sem diálogo',
            len(chamadas)==antes_dialogo and any('Salve todas suas alterações' in m['texto'] for m in mensagens(c,n)),
            (len(chamadas)-antes_dialogo,mensagens(c,n)))
    comum.rollBack(); c.project.removeMapLayer(comum.id())


# J14/D9 ---------------------------------------------------------------------------

def microcontrole_fila(c):
    from qgis.core import QgsFeature,QgsGeometry,QgsSettings,QgsVectorLayer
    from SAP_Operador.modules.sap.api.sapHttp import SapHttp
    from SAP_Operador.monitoring.buffer import MonitoringBuffer
    from SAP_Operador.monitoring.layer import Layer as LayerMonitoring
    recebidos=[]
    status_por_marca={'recusado':(400,'"dados[0].camada" is required'),'grande':(413,'Request Entity Too Large'),
                      'fora':(503,'Serviço indisponível'),'sessao':(401,'Token inválido'),'perfil':(403,'Sem perfil de operador'),
                      'quebrado':(500,'Erro no servidor')}

    def responder(method,path,body):
        marca=(body or {}).get('marca') if isinstance(body,dict) else None
        recebidos.append(marca or (body or {}).get('atividade_id'))
        if path=='/api/login':
            return 401,{'version':'3.40.0','success':False,'message':'sem login'}
        if marca in status_por_marca or (isinstance(body,dict) and body.get('atividade_id')==-1):
            status,frase=status_por_marca.get(marca,(400,'"atividade_id" must be a positive number'))
            return status,{'version':'3.40.0','success':False,'message':frase,'dados':None}
        return 201,{'version':'3.40.0','success':True,'message':'Informações de feição armazenadas com sucesso'}
    server,url=servidor(responder)
    api=SapHttp(); api.setServer(url); api.setToken('tok-prova')
    capturado=capturar_log()
    chaves=[]

    def fila(*marcas):
        chave='productiontools:monitoring:prova_pendencias:'+uuid.uuid4().hex
        chaves.append(chave)
        buf=MonitoringBuffer(chave)
        for marca in marcas: buf.add({'atividade_id':101,'marca':marca,'dados':[]})
        return buf

    def marcas_na_fila(buf): return [p.get('marca') for p in buf._load()]
    try:
        # Recusa do servidor na frente da fila: sai só ela, os seguintes vão.
        buf=fila('recusado','bom1','grande','bom2')
        del recebidos[:]; n=len(capturado)
        vazia=buf.flush(api.saveLayerTrack)
        descartes=[m for _,m in capturado[n:] if 'recusou' in m and 'descartado' in m]
        c.check('J14/D9: o 400 e o 413 na fila saem com log, e os seguintes são enviados',
                vazia is True and marcas_na_fila(buf)==[] and recebidos==['recusado','bom1','grande','bom2'] and len(descartes)==2,
                (vazia,marcas_na_fila(buf),recebidos,capturado[n:]))
        # O que não é recusa do payload para a fila e guarda tudo, na ordem.
        for marca in ('fora','quebrado','sessao','perfil'):
            buf=fila(marca,'bom3')
            del recebidos[:]
            vazia=buf.flush(api.saveLayerTrack)
            c.check('J14/D9: {0} ({1}) para a fila e guarda tudo'.format(marca,status_por_marca[marca][0]),
                    vazia is False and marcas_na_fila(buf)==[marca,'bom3'] and recebidos==[marca],(vazia,marcas_na_fila(buf),recebidos))
        # Sem rede: porta fechada.
        fechado,url_fechado=servidor(responder); fechado.shutdown(); fechado.server_close()
        sem_rede=SapHttp(); sem_rede.setServer(url_fechado); sem_rede.setToken('tok-prova')
        buf=fila('bom4','bom5')
        vazia=buf.flush(sem_rede.saveLayerTrack)
        c.check('J14/D9: sem rede, a fila para e guarda tudo',vazia is False and marcas_na_fila(buf)==['bom4','bom5'],
                (vazia,marcas_na_fila(buf)))

        # O envio novo da camada: recusado pelo SAP, não entra na fila; sem rede, entra.
        class Sap:
            def __init__(self,api): self.api=api
            def saveLayerTrack(self,payload): return self.api.saveLayerTrack(payload)
        for rotulo,cliente,entra in (('recusado pelo SAP (atividade -1)',api,False),('sem rede',sem_rede,True)):
            camada=QgsVectorLayer('LineString?crs=EPSG:4674','trecho_'+uuid.uuid4().hex[:6],'memory')
            monitor=LayerMonitoring(camada,-1,Sap(cliente))
            monitor.buffer=fila()
            camada.startEditing()
            f=QgsFeature(camada.fields()); f.setGeometry(QgsGeometry.fromWkt('LINESTRING(-51 -30,-50.99 -30)'))
            camada.addFeature(f); camada.commitChanges()
            esperar_eventos()
            na_fila=monitor.buffer._load()
            c.check('J14/D9: envio novo {0} {1} na fila'.format(rotulo,'entra' if entra else 'não entra'),
                    (len(na_fila)==1) if entra else (na_fila==[]),na_fila)
            monitor.disconnect_all_signals()
    finally:
        server.shutdown(); server.server_close()
        settings=QgsSettings()
        for chave in chaves: settings.remove(chave)


# D7 -------------------------------------------------------------------------------

def tempo_limite(c):
    from SAP_Operador.modules.versionamento.client import Client,ServiceError
    demora=35

    def responder(method,path,body):
        time.sleep(demora)
        return 200,{'generation':11,'revision':'r'}
    server,url=servidor(responder)
    try:
        client=Client(url+'/api/versionamento/servico',token='tok-prova')
        t0=time.monotonic()
        try:
            texto=client.request_text('/repos/r/features',json.dumps({'dataset':COBTER,'inserts':[]}),'POST'); erro=None
        except ServiceError as error:
            texto=None; erro=str(error)
        gasto=time.monotonic()-t0
        c.check('D7: o POST de salvamento espera o serviço que responde em {0} s'.format(demora),
                erro is None and texto and json.loads(texto).get('generation')==11,(erro,round(gasto,1)))
        t0=time.monotonic()
        try:
            client.request_text('/repos/r/status'); erro=None
        except ServiceError as error:
            erro=str(error)
        gasto=time.monotonic()-t0
        c.check('D7: a leitura continua desistindo em 30 s',erro is not None and 25<=gasto<demora,(erro,round(gasto,1)))
        # Todo POST ao serviço do provedor e do painel (o salvamento inteiro, cada
        # parte do salvamento em partes, o desfazer, a divisão, a fusão e a
        # resolução) passa pelo request_text SEM tempo próprio, e herda os 120 s.
        import inspect
        from SAP_Operador.modules.versionamento import painel,provider
        chamadas=[]
        for modulo in (provider,painel):
            chamadas+=[(modulo.__name__.rsplit('.',1)[-1],linha.strip()) for linha in inspect.getsource(modulo).splitlines()
                       if ".request" in linha and "'POST'" in linha]
        com_tempo=[x for x in chamadas if 'timeout' in x[1]]
        c.log['d7_posts']=chamadas
        c.check('D7: os POST do provedor (inclusive as partes) e do painel não fixam tempo próprio',
                len(chamadas)>=5 and not com_tempo,(len(chamadas),com_tempo))
    finally:
        server.shutdown(); server.server_close()


# Caminho longo --------------------------------------------------------------------

def caminho_longo(c):
    import os
    from unittest import mock
    from qgis.core import QgsApplication
    from qgis.PyQt import QtWidgets
    import SAP_Operador.main as plugin_main
    from SAP_Operador.modules.qgis.qgisApi import QgisApi
    capturado=capturar_log()
    longo='C:\\Usuarios\\'+('pasta_de_rede_muito_funda_'*8)+'\\QGIS\\QGIS4\\profiles\\default'
    curto='C:\\QGIS\\profiles\\default'
    real=QgsApplication.qgisSettingsDirPath
    load=QgisApi.load
    QgisApi.load=lambda self:None
    try:
        for rotulo,perfil,avisa in (('longo ({0} caracteres)'.format(len(longo)),longo,True),('curto',curto,False)):
            QgsApplication.qgisSettingsDirPath=staticmethod(lambda perfil=perfil:perfil)
            barra=mock.MagicMock()
            iface=plugin_main.iface if plugin_main.iface is not None else c.iface
            iface.messageBar=lambda barra=barra:barra
            n=len(capturado); m=len(c.log['mensagens'])
            principal=plugin_main.Main(iface)
            try:
                principal.initGui()
            except Exception as error:
                # O resto do initGui com o iface simulado não é o que se prova aqui.
                c.log.setdefault('initGui',[]).append(repr(error))
            avisos_barra=[call for call in barra.pushMessage.call_args_list if '200 caracteres' in ' '.join(str(a) for a in call.args)]
            avisos_log=[msg for _,msg in capturado[n:] if '--profiles-path' in msg]
            principal.loginCtrl.showView=lambda:None
            principal.startPlugin(None); principal.startPlugin(None)
            modal=[x for x in mensagens(c,m,'warning') if '--profiles-path' in x['texto']]
            if avisa:
                c.check('Caminho longo, perfil {0}: aviso na barra e no log ao abrir, e uma vez no "Entrar", com a orientação'.format(rotulo),
                        len(avisos_barra)==1 and len(avisos_log)==1 and len(modal)==1,
                        (barra.pushMessage.call_args_list,capturado[n:],mensagens(c,m)))
            else:
                c.check('Caminho longo, perfil {0}: nenhum aviso'.format(rotulo),
                        not avisos_barra and not avisos_log and not modal,(barra.pushMessage.call_args_list,capturado[n:],mensagens(c,m)))
    finally:
        QgsApplication.qgisSettingsDirPath=real
        QgisApi.load=load
