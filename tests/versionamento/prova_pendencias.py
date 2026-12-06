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

Os quatro achados que o chefe mandou entrar (2026-12-05):

- `troca_de_atividade`: a Estatística de Regras rodada com zero numa atividade
  não libera o Finalizar da seguinte. Volta a "não rodada" na próxima atividade
  (reload), no início pelo botão, na atividade aberta por outro plugin, no
  projeto novo ou reaberto, no login e na fila vazia; a atividade sem regras
  começa em 0 e segue para o diálogo. O anterior guardava o zero.
- `fila_vazia` (acima) roda com o verificador da moldura REAL: duas filas
  vazias seguidas param o verificador duas vezes, sem exceção, e o start()
  depois do stop() funciona. O anterior apagava os atributos com `del`, e o
  segundo stop() levantava AttributeError.
- `linhagem_depois_da_queda` (J6): a divisão que grava e cai sem resposta; a
  repetição leva o 409 "não existe viva", e o operador vê "A operação já tinha
  sido gravada no servidor; a camada foi relida", com a camada relida. Um 409
  da mesma divisão cuja original saiu por outro evento continua erro, e o 409
  sem queda anterior também. O anterior mostrava o 409 cru e não relia.
  O alvo de um desfazer sem resposta, guardado antes da repetição, some com o
  `already_saved` (a divisão que já tinha gravado é o salvamento novo); a
  junção das obras sem o `drop_pending_undo` nesse caminho deixava o alvo.
- `linhagem_servico_antigo` (J6): o mesmo, com o serviço anterior, que
  responde o 409 "não existe viva" com o código genérico `conflict` (o
  `linhagem_depois_da_queda` usa o `not_alive` do serviço novo). Nos dois, o
  409 de outro código depois da queda (geração vencida) é erro sem ler a
  linhagem, e a tentativa guardada continua: o código decide primeiro.
- `sessao_pendente_por_data`: "Conflitos pendentes" acha a sessão pelo
  `prepared_at` (a mais nova preparada), com duas sessões preparadas cujos
  UUIDs estão na ordem inversa à de criação; sem o campo (serviço anterior),
  a ordem da listagem de trás para frente, como antes. O anterior pegava a
  última da listagem, que vai por UUID, e retomava a sessão velha.
- `microcontrole_chave`: a fila do microcontrole é por usuário e atividade
  (`<base>:<usuario>:<atividade>`); a fila global antiga sai no início do
  microcontrole (enviada, e a recusada descartada com log), a chave antiga é
  apagada, sem rede ela fica guardada, e a ilegível sai com o conteúdo no log;
  a fila antiga do mesmo usuário é reenviada e a de outro usuário fica. O
  anterior tinha uma chave só por máquina.

O Finalizar de clone grande (chefe, 2026-12-06):

- `finalizar_em_andamento`: o diálogo do Finalizar REAL contra um SAP que
  responde 409 `recusa_versionamento` (o serviço recusou a tarefa; até
  2026-12-06 era o 409 de andamento, que agora a camada HTTP repete sozinha,
  em `prova_andamento.py`), depois 503, depois 201. No 409 a frase do SAP sai como
  aviso, não erro, e o botão fica habilitado com o nome digitado; no 503 é
  erro e o botão volta habilitado; o terceiro clique finaliza sem redigitar. O
  anterior mostrava o 409 como erro e deixava o botão desabilitado até o
  operador redigitar o nome.

O Atualizar com o bloco de clone grande (obra retomável 2, 2026-12-06):

- `atualizar_em_andamento`: o "Atualizar com o bloco" REAL (o painel do
  versionamento e o "Atualizar com o bloco antes" da prévia de conflitos)
  contra um SAP que responde 409 `recusa_versionamento` (o serviço recusou a
  etapa do pull) ou `operacao_em_andamento` da operação `finaliza` (a
  finalização da atividade está em andamento, e o atualizar não a repete), depois
  200. No 409 a frase do SAP sai como AVISO (âmbar no painel, caixa de aviso
  na prévia), sem o prefixo "O clone não foi atualizado", sem erro e sem tela
  de conflitos; o clique seguinte atualiza. O anterior mostrava o 409 como
  erro, em vermelho e na caixa de erro.
"""
import json
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace
from urllib.parse import urlsplit

SCENARIOS=('fila_vazia','estatistica_regras','finalizar_sem_salvar','microcontrole_fila','tempo_limite','caminho_longo',
           'troca_de_atividade','linhagem_depois_da_queda','linhagem_servico_antigo','microcontrole_chave','sessao_pendente_por_data',
           'finalizar_em_andamento','atualizar_em_andamento')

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
    # O verificador da moldura REAL: a fila vazia o para a cada pedido, e as
    # duas filas vazias seguidas abaixo dão dois stop() sem start() no meio.
    paradas=[]; excecoes=[]
    validador=c.ctrl.validateUserOperations
    realStop=validador.stop

    def stop():
        paradas.append(1)
        return realStop()
    validador.stop=stop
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
            try:
                resultado=c.ctrl.reload(); excecao=None
            except Exception as error:
                resultado=None; excecao=repr(error); excecoes.append((rotulo,excecao))
            pediu=len([p for p in c.estado.pedidos if p['path']=='/api/distribuicao/inicia'])==iniciou+1
            info=[m for m in mensagens(c,n,'information') if 'Não há atividades disponíveis' in m['texto']]
            erro=[m for m in mensagens(c,n,'warning') if 'erro inesperado' in m['texto']]
            if vazia:
                c.check('D8, {0}: "Não há atividades disponíveis" e a janela fecha'.format(rotulo),
                        excecao is None and pediu and resultado is False and len(info)==1 and not erro and fechou==[1],
                        (excecao,pediu,resultado,mensagens(c,n),fechou))
            else:
                c.check('D8, {0}: é erro, não fila vazia'.format(rotulo),
                        excecao is None and pediu and resultado is False and not info and len(erro)==1 and corpo['message'] in erro[0]['texto'] and fechou==[],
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
        c.check('Duas filas vazias seguidas com o verificador real: dois stop() sem start() no meio, sem exceção',
                len(paradas)==2 and not excecoes,(paradas,excecoes))
        try:
            validador.start(); realStop(); realStop(); validador.checkOperations(); depois=None
        except Exception as error:
            depois=repr(error)
        c.check('Verificador: start() depois do stop(), stop() repetido e checkOperations() parado não levantam',
                depois is None and validador.addFeatures is None and validador.changedGeometry is None,depois)
    finally:
        sf.Handler._route=original
        c.ctrl.closeOperatorWindow=realClose
        validador.__dict__.pop('stop',None)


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


# Achado 1: a estatística volta a "não rodada" quando a atividade muda ------------------

def troca_de_atividade(c):
    from qgis.PyQt import QtWidgets
    from SAP_Operador.controllers.prodToolsCtrl import ProdToolsCtrl
    ctrl=c.ctrl
    carregar(c)
    chamadas=dialogo_de_finalizar(c)
    pacote=c.estado.pacote

    def atividade(identidade,regras=True):
        def novo():
            dados=pacote()
            dados['atividade']['id']=identidade
            if not regras: dados['atividade']['regras']=[]
            return dados
        c.estado.pacote=novo

    def finalizar():
        n=len(c.log['mensagens']); antes=len(chamadas)
        ctrl.showEndActivityDialog()
        return mensagens(c,n),len(chamadas)-antes

    def rodar(violacoes):
        ProdToolsCtrl.runRuleStatistics=lambda self,routineData:{'Preencher atributo: Tipo de massa d água vazio':list(range(violacoes))}
        ctrl.runRuleStatistics({'ruleStatistics':[]})

    def tentar(acao):
        try:
            return acao(),None
        except Exception as error:
            # O resto da carga com o iface simulado não é o que se prova aqui.
            return None,repr(error)

    def barrou(rotulo,quando):
        msgs,dialogos=finalizar()
        nao_rodou=[m for m in msgs if 'ainda não rodou' in m['texto']]
        c.log.setdefault('troca',{})[rotulo]=quando
        c.check('Troca de atividade, {0}: a estatística volta a "não rodada" e o Finalizar barra'.format(rotulo),
                ctrl.total_rule_violations is None and dialogos==0 and len(nao_rodou)==1,
                (ctrl.total_rule_violations,dialogos,msgs,quando))
    real=ProdToolsCtrl.runRuleStatistics
    try:
        rodar(0)
        msgs,dialogos=finalizar()
        c.check('Atividade A com a estatística rodada em zero: o Finalizar segue para o diálogo',
                ctrl.total_rule_violations==0 and dialogos==1,(ctrl.total_rule_violations,dialogos,msgs))

        # Próxima atividade (o reload do fim da atividade e da fila).
        atividade(102)
        ctrl.productionTools=QtWidgets.QDockWidget()
        quando=tentar(ctrl.reload)
        c.check('Próxima atividade pelo reload: é a B (102)',ctrl.sapActivity is not None and ctrl.sapActivity.getId()==102,
                (ctrl.sapActivity.getId() if ctrl.sapActivity else None,quando))
        barrou('próxima atividade (reload)',quando)

        rodar(0)
        barrou('início pelo botão (loadDockWidget)',tentar(lambda:ctrl.loadDockWidget(c.sap.getActivity())))
        rodar(0)
        barrou('atividade aberta por outro plugin',tentar(lambda:ctrl.loadDockWidgetExternally(c.sap.getActivity(),c.sap)))
        rodar(0)
        barrou('projeto novo',tentar(ctrl.createProjectCallback))
        rodar(0)
        ctrl.askProjectPassword=lambda *a,**k:''
        barrou('projeto reaberto',tentar(ctrl.readProjectCallback))
        rodar(0)
        barrou('login',tentar(lambda:ctrl.authUser(c.servidor_falso.USER,'senha',c.url)))
        rodar(0)
        barrou('fila vazia',tentar(ctrl.cleanupAfterNoActivities))

        # A atividade sem regras não tem o que rodar: começa em 0, mesmo depois de
        # uma atividade com violações.
        rodar(3)
        atividade(103,regras=False)
        ctrl.productionTools=QtWidgets.QDockWidget()
        quando=tentar(ctrl.reload)
        msgs,dialogos=finalizar()
        c.check('Próxima atividade sem regras (103), depois de uma com 3 violações: começa em 0 e o Finalizar segue',
                ctrl.sapActivity is not None and ctrl.sapActivity.getId()==103 and ctrl.total_rule_violations==0 and dialogos==1,
                (ctrl.sapActivity.getId() if ctrl.sapActivity else None,ctrl.total_rule_violations,dialogos,msgs,quando))
    finally:
        ProdToolsCtrl.runRuleStatistics=real
        c.estado.pacote=pacote


# Achado 3 (J6): a repetição da linhagem que caiu depois de gravada -------------------

def linhagem_depois_da_queda(c):
    linhagem(c,'not_alive')


def linhagem_servico_antigo(c):
    linhagem(c,'conflict')


def linhagem(c,codigo):
    from qgis.PyQt.QtCore import QSettings
    from SAP_Operador.modules.versionamento import painel
    pendentes='productiontools:versionamento:linhagem_sem_resposta'
    QSettings().remove(pendentes)
    layers=carregar(c)
    cobter=layers[COBTER]
    estado=c.estado
    estado.codigo_nao_viva=codigo
    c.log['codigo_nao_viva']=codigo
    c.iface.activeLayer.return_value=cobter
    panel=painel.VersioningPanel(None,c.iface,c.ctrl.getVersioningServiceBase(),c.ctrl.sapActivity.getVersioning())

    def selecionar(dsg_id):
        alvo=[f.id() for f in cobter.getFeatures() if f['dsg_id']==dsg_id]
        cobter.selectByIds(alvo)
        return alvo

    def posts(): return len([p for p in estado.pedidos if p['method']=='POST' and '/lineage/' in p['path']])

    def leituras(): return len([p for p in estado.pedidos if p['method']=='GET' and p['path'].endswith('/lineage')])

    def na_camada(): return sorted(f['dsg_id'] for f in cobter.getFeatures())
    try:
        # 1. A divisão grava e a conexão cai antes da resposta.
        corte='LINESTRING(-50.995 -30.01,-50.995 -29.98)'
        selecionar(estado.f1)
        n=posts(); geracao=estado.generation
        estado.cair_linhagem=1
        panel.guard(lambda:panel.split(corte,'divisão que caiu'))
        queda=panel.notice.text()
        partes=list(estado.lineage.get(estado.f1,{}).get('successors',[]))
        c.check('J6: a divisão gravou no serviço e a resposta não chegou (o operador vê a falta de conexão)',
                posts()==n+1 and estado.generation==geracao+1 and estado.f1 not in estado.features[COBTER] and len(partes)==2 and
                'inacessível' in queda,(posts()-n,estado.generation-geracao,partes,queda))
        c.check('J6: a camada ainda mostra a original (não foi relida)',estado.f1 in na_camada(),na_camada())

        # 2. O operador repete a divisão: 409 "não existe viva" no serviço.
        # Antes dela, um desfazer sem resposta deixou o alvo no perfil: a
        # divisão que já tinha gravado é um salvamento novo, e o alvo guardado
        # (de um salvamento anterior a ela) tem de sumir com o already_saved.
        from SAP_Operador.modules.versionamento import provider as versioning
        partes_uri=versioning.parse_uri(cobter.source())
        versioning.write_pending_undo(partes_uri['service'],partes_uri['repo'],'revisao-anterior-a-divisao')
        alvo_antes=versioning.pending_undo(partes_uri['service'],partes_uri['repo'])
        selecionar(estado.f1)
        lidas=leituras()
        panel.guard(lambda:panel.split(corte,'divisão que caiu'))
        texto=panel.notice.text()
        c.check('J6 ({0}): o 409 da original morta leva à leitura da linhagem, uma por original'.format(codigo),leituras()==lidas+1,
                leituras()-lidas)
        c.check('J6: a repetição foi ao serviço e não gravou de novo',posts()==n+2 and estado.generation==geracao+1,
                (posts()-n,estado.generation-geracao))
        c.check('J6: o operador vê "A operação já tinha sido gravada no servidor; a camada foi relida", sem o 409 cru',
                texto.startswith('A operação já tinha sido gravada no servidor; a camada foi relida.') and 'não existe viva' not in texto and
                bool(partes) and all(p in texto for p in partes),texto)
        c.check('J6: a camada foi relida (sem a original, com as duas partes)',
                estado.f1 not in na_camada() and bool(partes) and all(p in na_camada() for p in partes),na_camada())
        c.check('J6: a tentativa sem resposta sai do perfil',not QSettings().value(pendentes,''),QSettings().value(pendentes,''))
        alvo_depois=versioning.pending_undo(partes_uri['service'],partes_uri['repo'])
        c.check('J6 ({0}): o alvo de um desfazer sem resposta, guardado antes, some com o already_saved (a divisão gravada é o salvamento novo)'.format(codigo),
                alvo_antes=='revisao-anterior-a-divisao' and alvo_depois is None,(alvo_antes,alvo_depois))

        # 3. Queda na divisão de outra feição, e a original saiu por OUTRO evento
        # (outra operação, outro motivo): o 409 continua erro, com a frase do serviço.
        corte2='LINESTRING(-50.975 -30.01,-50.975 -29.98)'
        selecionar(estado.f2)
        estado.cair_linhagem=1
        panel.guard(lambda:panel.split(corte2,'outra divisão que caiu'))
        gravou=estado.f2 in estado.lineage
        # 3a. A repetição leva outro 409 (geração vencida): o código decide, é
        # erro sem ler a linhagem, e a tentativa que caiu continua guardada.
        real_op=estado.lineage_op
        estado.lineage_op=lambda operation,body:(409,{'error':'Geração vencida.','code':'stale_generation'})
        try:
            antes=na_camada(); lidas=leituras()
            selecionar(estado.f2)
            panel.guard(lambda:panel.split(corte2,'outra divisão que caiu'))
            texto=panel.notice.text()
        finally:
            estado.lineage_op=real_op
        guardada=QSettings().value(pendentes,'') or ''
        c.check('J6 ({0}): depois da queda, o 409 de outro código (geração vencida) é erro, sem ler a linhagem nem reler a camada'.format(codigo),
                gravou and 'Geração vencida' in texto and 'já tinha sido gravada' not in texto and leituras()==lidas and na_camada()==antes,
                (gravou,texto,leituras()-lidas,antes,na_camada()))
        c.check('J6 ({0}): a tentativa que caiu continua guardada depois desse 409'.format(codigo),estado.f2 in guardada,guardada)
        if gravou:
            estado.lineage[estado.f2]['reason']='depreciada por outra pessoa'
            estado.lineage[estado.f2]['operation']='deprecate'
        antes=na_camada()
        selecionar(estado.f2)
        panel.guard(lambda:panel.split(corte2,'outra divisão que caiu'))
        texto=panel.notice.text()
        c.check('J6: depois da queda, o 409 cuja original saiu por outro evento continua erro (a frase do serviço, sem "já tinha sido gravada")',
                gravou and 'não existe viva' in texto and 'já tinha sido gravada' not in texto,(gravou,texto))
        c.check('J6: esse erro não relê a camada como sucesso',na_camada()==antes,(antes,na_camada()))

        # 4. O 409 sem queda anterior: a original de f3 deixou de existir no serviço
        # (outra sessão) sem tentativa guardada aqui, com a linhagem que coincidiria.
        estado.features[COBTER].pop(estado.f3)
        estado.lineage[estado.f3]={'operation':'split','successors':['x1','x2'],'reason':'divisão sem queda'}
        selecionar(estado.f3)
        corte3='LINESTRING(-50.955 -30.01,-50.955 -29.98)'
        panel.guard(lambda:panel.split(corte3,'divisão sem queda'))
        texto=panel.notice.text()
        c.check('J6: o 409 sem queda anterior continua erro, mesmo com a linhagem que coincidiria',
                'não existe viva' in texto and 'já tinha sido gravada' not in texto,texto)
    finally:
        QSettings().remove(pendentes)


# Achado 4: a fila do microcontrole por usuário e atividade ---------------------------

def microcontrole_chave(c):
    from qgis.core import QgsFeature,QgsGeometry,QgsVectorLayer
    from qgis.PyQt.QtCore import QSettings
    from SAP_Operador.modules.sap.api.sapHttp import SapHttp
    from SAP_Operador.monitoring.layer import Layer as LayerMonitoring, BUFFER_KEY as FEICAO
    from SAP_Operador.monitoring.screen import BUFFER_KEY as TELA
    recebidos=[]

    def responder(method,path,body):
        marca=body.get('marca') if isinstance(body,dict) else None
        recebidos.append((path.rsplit('/',1)[-1],marca))
        if marca=='recusado':
            return 400,{'version':'3.40.0','success':False,'message':'"dados[0].camada" is required','dados':None}
        return 201,{'version':'3.40.0','success':True,'message':'ok'}
    server,url=servidor(responder)
    api=SapHttp(); api.setServer(url); api.setToken('tok-prova')
    fechado,url_fechado=servidor(responder); fechado.shutdown(); fechado.server_close()
    sem_rede=SapHttp(); sem_rede.setServer(url_fechado); sem_rede.setToken('tok-prova')
    s=QSettings()

    def do_microcontrole(): return [k for k in QSettings().allKeys() if k.startswith(FEICAO) or k.startswith(TELA)]

    def limpar():
        for k in do_microcontrole(): QSettings().remove(k)
    # O perfil de quem roda a prova não perde nada: as chaves do microcontrole
    # voltam como estavam no fim.
    guardadas={k:s.value(k) for k in do_microcontrole()}
    limpar()
    capturado=capturar_log()
    ctrl=c.ctrl
    usuario=c.servidor_falso.USER
    outro='outra.pessoa'
    realApi=ctrl.sap.sapApi

    def fila(chave):
        valor=QSettings().value(chave)
        try: return [p.get('marca') for p in json.loads(valor)] if valor else []
        except ValueError: return valor

    def iniciar(cliente):
        ctrl.sap.sapApi=cliente
        n=len(capturado)
        try:
            ctrl.startMicrocontrole([]); erro=None
        except Exception as error:
            erro=repr(error)
        return erro,[m for _,m in capturado[n:]]

    class Sap:
        def __init__(self,api): self.api=api
        def saveLayerTrack(self,payload): return self.api.saveLayerTrack(payload)
    try:
        # 1. A chave de cada monitor tem o usuário e a atividade.
        camada=QgsVectorLayer('LineString?crs=EPSG:4674','trecho_'+uuid.uuid4().hex[:6],'memory')
        try:
            ana=LayerMonitoring(camada,101,Sap(sem_rede),usuario); bia=LayerMonitoring(camada,102,Sap(sem_rede),outro); erro=None
            chaves=(ana.buffer.key,bia.buffer.key)
        except Exception as error:
            ana=bia=None; erro=repr(error); chaves=None
        c.check('Microcontrole: a chave da fila tem usuário e atividade, e cada um a sua',
                erro is None and chaves==(FEICAO+':'+usuario+':101',FEICAO+':'+outro+':102'),(erro,chaves))
        if ana is not None:
            bia.disconnect_all_signals()
            camada.startEditing()
            f=QgsFeature(camada.fields()); f.setGeometry(QgsGeometry.fromWkt('LINESTRING(-51 -30,-50.99 -30)'))
            camada.addFeature(f); camada.commitChanges()
            esperar_eventos()
            c.check('Microcontrole: sem rede, o envio vai só para a fila do usuário e da atividade dele',
                    len(fila(chaves[0]))==1 and fila(chaves[1])==[] and fila(FEICAO)==[],(fila(chaves[0]),fila(chaves[1]),fila(FEICAO)))
            ana.disconnect_all_signals()
        limpar()

        # 2. A fila global antiga sai no início do microcontrole, com a recusa no log;
        # a fila antiga do mesmo usuário (atividade 99) vai, a de outro usuário fica.
        s.setValue(FEICAO,json.dumps([{'atividade_id':101,'marca':'velho1','dados':[]},{'atividade_id':101,'marca':'recusado','dados':[]},
                                      {'atividade_id':77,'marca':'velho2','dados':[]}]))
        s.setValue(TELA,json.dumps([{'atividade_id':101,'marca':'tela_velho','dados':[]}]))
        s.setValue(FEICAO+':'+usuario+':99',json.dumps([{'atividade_id':99,'marca':'anterior','dados':[]}]))
        s.setValue(FEICAO+':'+outro+':98',json.dumps([{'atividade_id':98,'marca':'de_outro','dados':[]}]))
        ctrl.sapActivity=c.sap.getActivity()
        del recebidos[:]
        erro,log=iniciar(api)
        c.check('Microcontrole: a fila global antiga foi enviada no início (feição e tela), a recusada descartada com log',
                erro is None and ('feicao','velho1') in recebidos and ('feicao','recusado') in recebidos and ('feicao','velho2') in recebidos and
                ('tela','tela_velho') in recebidos and any('descartado' in m and 'recusado' in m for m in log) and
                any('fila antiga' in m for m in log),(erro,recebidos,log))
        c.check('Microcontrole: as chaves globais antigas foram apagadas',not s.contains(FEICAO) and not s.contains(TELA),
                (s.value(FEICAO),s.value(TELA)))
        c.check('Microcontrole: a fila antiga do mesmo usuário foi reenviada e apagada; a de outro usuário ficou intacta',
                ('feicao','anterior') in recebidos and not s.contains(FEICAO+':'+usuario+':99') and ('feicao','de_outro') not in recebidos and
                fila(FEICAO+':'+outro+':98')==['de_outro'],(recebidos,fila(FEICAO+':'+usuario+':99'),fila(FEICAO+':'+outro+':98')))

        # 3. Sem rede, a fila antiga fica guardada (nada se perde), com aviso no log.
        s.setValue(FEICAO,json.dumps([{'atividade_id':101,'marca':'v1','dados':[]},{'atividade_id':101,'marca':'v2','dados':[]}]))
        erro,log=iniciar(sem_rede)
        c.check('Microcontrole: sem rede, a fila antiga continua na chave antiga, com o aviso no log',
                erro is None and fila(FEICAO)==['v1','v2'] and any('fila antiga' in m and '2 guardado' in m for m in log),(erro,fila(FEICAO),log))

        # 4. A fila antiga ilegível sai com o conteúdo no log.
        s.setValue(FEICAO,'{quebrado')
        erro,log=iniciar(api)
        c.check('Microcontrole: a fila antiga ilegível sai, com o conteúdo no log',
                erro is None and not s.contains(FEICAO) and any('ilegível' in m and '{quebrado' in m for m in log),(erro,s.value(FEICAO),log))
    finally:
        ctrl.sap.sapApi=realApi
        server.shutdown(); server.server_close()
        limpar()
        for k,v in guardadas.items(): QSettings().setValue(k,v)


# "Conflitos pendentes": a sessão pela ordem de criação -------------------------------

def sessao_pendente_por_data(c):
    from SAP_Operador.modules.versionamento import painel
    from SAP_Operador.modules.versionamento.client import Client
    # UUIDs na ordem inversa à de criação: a listagem, que vai por id, traz a
    # nova antes da velha (o caso que o serviço da obra do desfazer prova).
    velha='f0000000-0000-4000-8000-000000000001'
    nova='a0000000-0000-4000-8000-000000000002'
    listagem={}
    lidas=[]

    def responder(method,path,body):
        if path.endswith('/sessions'):
            return 200,{'sessions':listagem['linhas'],'next':None}
        sid=path.rsplit('/',1)[-1]
        lidas.append(sid)
        return 200,{'id':sid,'mode':'pull','state':'prepared','counts':{'conflict':1}}
    server,url=servidor(responder)
    try:
        client=Client(url+'/api/versionamento/servico',token='tok-prova')
        linhas=[{'id':nova,'mode':'pull','state':'prepared','source_id':'bloco','target_id':'clone','prepared_at':'2026-12-05T21:10:00.500Z'},
                {'id':velha,'mode':'pull','state':'prepared','source_id':'bloco','target_id':'clone','prepared_at':'2026-12-05T20:55:00.100Z'}]
        casos=(('com prepared_at (serviço novo)',linhas,nova),
               ('sem prepared_at (serviço anterior): a ordem da listagem de trás para frente',
                [{k:v for k,v in l.items() if k!='prepared_at'} for l in linhas],velha))
        for rotulo,linhas_do_caso,esperada in casos:
            listagem['linhas']=linhas_do_caso; del lidas[:]
            achada=painel.pending_session(client,'clone',())
            sessao=achada[0].session if achada else None
            c.check('Conflitos pendentes, {0}: retoma a sessão {1}'.format(rotulo,'nova' if esperada==nova else 'da última linha'),
                    sessao==esperada,(sessao,lidas))
    finally:
        server.shutdown(); server.server_close()


# O Finalizar cuja integração continua no servidor (chefe, 2026-12-06) ---------------

def finalizar_em_andamento(c):
    from qgis.PyQt import QtWidgets
    from SAP_Operador.modules.sap.widgets.endActivityDialog import EndActivityDialog
    sf=c.servidor_falso
    original=sf.Handler._route
    frase=('A preparação do pull desta finalização falhou no serviço de versionamento: a sessão envelheceu '
           '(stale_generation). Clique em Finalizar de novo.')
    respostas=[
        (409,{'version':'3.56.0','success':False,'message':frase,'codigo':'recusa_versionamento',
              'dados':{'codigo_servico':'stale_generation','job_id':'t-1'}}),
        (503,{'version':'3.56.0','success':False,'message':'O serviço de versionamento não respondeu.','dados':None}),
        (201,{'version':'3.56.0','success':True,'message':'Atividade finalizada com sucesso','dados':None}),
    ]
    finalizas=[]

    def route(self,method):
        path=urlsplit(self.path).path
        if path=='/api/distribuicao/finaliza' and method=='POST':
            corpo=self._body()
            with self.estado.lock:
                self.estado.pedidos.append({'method':method,'path':path,'query':{},'body':corpo})
                finalizas.append(corpo)
                status,payload=respostas[min(len(finalizas),len(respostas))-1]
            return self._send(status,payload)
        return original(self,method)
    sf.Handler._route=route
    try:
        c.sap.getActivity()
        dialogo=EndActivityDialog(c.sap,False,1)
        nome=c.sap.getUserName().lower()
        dialogo.nameLe.setText(nome)
        dialogo.updateEndButton()
        c.check('Finalizar: com o nome digitado, o botão habilita',dialogo.endBtn.isEnabled())

        def clicar():
            n=len(c.log['mensagens'])
            dialogo.endBtn.click()
            esperar_eventos()
            return mensagens(c,n)

        msgs=clicar()
        avisos=[m for m in msgs if m['tipo']=='warning' and m['texto']==frase]
        c.check('409 recusa_versionamento: a frase do SAP como AVISO, e nenhum erro',
                len(finalizas)==1 and len(avisos)==1 and not [m for m in msgs if m['tipo']=='critical'],(finalizas,msgs))
        c.check('409 recusa_versionamento: o botão fica habilitado, com o nome digitado, e o diálogo aberto',
                dialogo.endBtn.isEnabled() and dialogo.nameLe.text()==nome and dialogo.result()!=QtWidgets.QDialog.DialogCode.Accepted,
                (dialogo.endBtn.isEnabled(),dialogo.nameLe.text(),dialogo.result()))

        msgs=clicar()
        erros=[m for m in msgs if m['tipo']=='critical' and 'não respondeu' in m['texto']]
        c.check('503: tenta de novo sem redigitar; é erro, e o botão volta habilitado',
                len(finalizas)==2 and len(erros)==1 and dialogo.endBtn.isEnabled() and dialogo.nameLe.text()==nome,
                (finalizas,msgs,dialogo.endBtn.isEnabled()))

        msgs=clicar()
        c.check('201: o terceiro clique finaliza e o diálogo fecha aceito, sem mensagem',
                len(finalizas)==3 and dialogo.result()==QtWidgets.QDialog.DialogCode.Accepted and not msgs,
                (finalizas,msgs,dialogo.result()))
    finally:
        sf.Handler._route=original


# O Atualizar com o bloco cuja etapa continua no servidor (obra retomável 2, 2026-12-06)

def atualizar_em_andamento(c):
    from SAP_Operador.modules.versionamento import painel
    from SAP_Operador.modules.versionamento.conflitos import atividade
    sf=c.servidor_falso
    original=sf.Handler._route
    frase_pull=('A preparação do pull desta atualização falhou no serviço de versionamento: a sessão envelheceu '
                '(stale_generation). Clique em Atualizar com o bloco de novo.')
    frase_merge=('A finalização desta atividade continua no servidor (etapa merge_preparo, tarefa t-3): o clone não se '
                 'atualiza enquanto ela não termina. Clique em Finalizar de novo para concluí-la. Nada foi alterado.')
    fila=[]
    atualizacoes=[]

    def route(self,method):
        path=urlsplit(self.path).path
        if path.startswith('/api/versionamento/atividade/') and path.endswith('/atualizar') and method=='POST' and fila:
            with self.estado.lock:
                self.estado.pedidos.append({'method':method,'path':path,'query':{},'body':None})
                atualizacoes.append(path)
                frase,etapa=fila.pop(0)
            # A recusa do pull, ou o andamento do FINALIZA (não se repete no atualizar).
            andando=etapa=='merge_preparo'
            return self._send(409,{'version':'3.56.0','success':False,'message':frase,
                                   'codigo':'operacao_em_andamento' if andando else 'recusa_versionamento',
                                   'dados':{'operacao':'finaliza','etapa':etapa,'etapa_numero':3,'etapas_total':4,'job_id':'t-2',
                                            'repo_id':'r-1'} if andando else {'codigo_servico':'stale_generation','job_id':'t-2'}})
        if path.startswith('/api/versionamento/atividade/') and path.endswith('/atualizar') and method=='POST':
            atualizacoes.append(path)
        return original(self,method)
    sf.Handler._route=route
    conflitos=[]
    resolver=c.sap.resolveVersioningConflict
    c.sap.resolveVersioningConflict=lambda *a,**k:conflitos.append(a) or False
    try:
        carregar(c)
        c.ctrl.qgis.getMainWindow=lambda:None
        panel=painel.VersioningPanel(None,c.iface,c.ctrl.getVersioningServiceBase(),c.ctrl.sapActivity.getVersioning(),
                                     pull=lambda:c.sap.updateVersionedActivity(None))

        for frase,etapa,rotulo in ((frase_pull,'pull_preparo','a etapa do pull segue no serviço'),
                                   (frase_merge,'merge_preparo','a finalização está em andamento')):
            fila.append((frase,etapa))
            n=len(c.log['mensagens']); antes=len(atualizacoes)
            panel.notice.clear()
            resposta=panel.guard(lambda:panel.update_from_parent())
            texto=panel.notice.text(); cor=panel.notice.styleSheet()
            c.check('painel, 409 ({0}): a frase do SAP como AVISO em âmbar, sem o "não foi atualizado"'.format(rotulo),
                    texto==frase and '#8a5a00' in cor and '#a23434' not in cor and 'não foi atualizado' not in texto,(texto,cor))
            c.check('painel, 409 ({0}): erro False, aviso True, não atualizado, um pedido, nenhuma caixa e nenhuma tela de conflitos'.format(rotulo),
                    isinstance(resposta,dict) and resposta.get('erro') is False and resposta.get('aviso') is True and
                    not resposta.get('atualizado') and len(atualizacoes)==antes+1 and not mensagens(c,n) and not conflitos,
                    (resposta,atualizacoes[antes:],mensagens(c,n),conflitos))

        antes=len(atualizacoes)
        panel.notice.clear()
        resposta=panel.guard(lambda:panel.update_from_parent())
        c.check('painel: o clique seguinte atualiza (200), em verde',
                isinstance(resposta,dict) and resposta.get('atualizado') and len(atualizacoes)==antes+1 and
                panel.notice.text().startswith('Clone atualizado') and '#176e69' in panel.notice.styleSheet(),
                (resposta,panel.notice.text(),panel.notice.styleSheet()))

        # "Atualizar com o bloco antes", da prévia de conflitos do Finalizar.
        c.estado.previa={'conflicts':1,'features':1,'by_kind':{'concurrent_update':1},
                         'by_class':{COBTER:{'features':1,'conflicts':1}},'mode':'pull'}
        realExec=atividade.PreviewDialog.exec
        atividade.PreviewDialog.exec=lambda dialog:(dialog.choose('update'),1)[1]
        try:
            fila.append((frase_pull,'pull_preparo'))
            n=len(c.log['mensagens']); antes=len(atualizacoes)
            segue=c.ctrl.confirmConflictPreview()
            msgs=mensagens(c,n)
            c.check('prévia, 409: a frase do SAP numa caixa de AVISO, nenhum erro, e não finaliza',
                    segue is False and len(atualizacoes)==antes+1 and [m['tipo'] for m in msgs]==['warning'] and
                    msgs[0]['texto']==frase_pull and not conflitos,(segue,atualizacoes[antes:],msgs,conflitos))
        finally:
            atividade.PreviewDialog.exec=realExec
            c.estado.previa=None
    finally:
        sf.Handler._route=original
        c.sap.resolveVersioningConflict=resolver
