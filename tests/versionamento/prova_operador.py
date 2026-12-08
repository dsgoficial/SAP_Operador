"""Prova das correções do SAP Operador 4.5.0 fora do versionamento, no QGIS 4
real e sem interface.

Nenhum sistema real é tocado: o servidor falso deste diretório sobe no
loopback, em porta livre, e os servidores HTTP do insumo tipo 9 também.

Uso (Windows, QGIS 4.x):
    set QT_QPA_PLATFORM=offscreen
    set DSGTOOLS_PATH=<pasta que contém o pacote DsgTools>   (cenários reportar e grade)
    "<QGIS>\\bin\\python-qgis.bat" prova_operador.py <cenario> <saida.json> [<pasta que contém o pacote SAP_Operador>]

Cenários, cada um com o modo como reprova o código anterior (para reprovar,
extraia o HEAD com `git archive HEAD` numa pasta chamada SAP_Operador e passe
a pasta-mãe dela como terceiro argumento):
- `reportar`: (1) a ferramenta SelectError criada com o canvas em 4674 e usada
  com o canvas em EPSG:31982 desenha o rubber band no SRC do canvas e manda o
  EWKT em 4326 com coordenadas geográficas da área marcada. O código anterior
  desenhava o rubber band com pontos em graus sobre o canvas UTM e mandava as
  coordenadas UTM rotuladas `SRID=4326`. (2) O diálogo liga o sinal da
  ferramenta uma vez só (o anterior ligava a cada "Marcar"). (3) Reportar com
  uma edição que o serviço recusa NÃO pausa (nenhum POST de
  `problema_atividade`, a edição segue no buffer); com edição válida, o
  `POST /features` do clone sai ANTES do `problema_atividade`. O anterior
  pausava sem salvar e limpava o projeto, perdendo a edição.
- `grade`: a UT vem em EPSG:31982 e a `aux_grid_revisao_a` em 4674. As células
  gravadas pelo provedor caem dentro da UT em graus, e o mesmo
  `populateGridLayerWithOutputLayerFeatures` (usado também pelo modo campo)
  reprojeta de camada de memória UTM para 4674. O anterior gravava as
  coordenadas UTM na camada 4674.
- `insumos`: WFS (7), URL (5) e insumo físico (4) recebem o dicionário do SAP
  (o anterior iterava as chaves: TypeError no WFS e na URL, nomes de chave no
  aviso do físico); o tipo 9 baixa pela `loadActivityInputs` para a pasta
  escolhida, com o token do SAP só no servidor do SAP, e abre a camada (o
  anterior ignorava o tipo 9); o raster por SMB no Linux não põe a senha na
  linha de comando (o anterior punha).
- `ferramentas`: suavizador de linhas em camada 4674 (o anterior recusava por
  não estar em metros) e convergir vértices com uma camada 4674 e outra
  31982 (o anterior transformava o mesmo círculo no lugar e, na segunda
  camada, não movia nada).
- `microcontrole`: o `comprimento` sai em metros na camada 4674 e na 31982,
  na inserção e na mudança de geometria (o anterior mandava graus na 4674).
- `atualizador`: sem token a conferência de atualização não vai ao servidor;
  no projeto reaberto ela espera o fim do evento (depois do novo login); a
  falha vai ao log; o painel do login confere a atualização antes de pedir a
  atividade. O anterior pedia o `/plugin_path` sem token e engolia o 401.
- `edicao` (4.6.0, decisão do chefe da DGEO de 2026-12-07, "Botão na
  atividade"): na atividade de Edição (`tipo_fase_id` 4) em execução o painel
  tem a seção "Ferramentas de Edição:" com "Gerar carta" e "Ferramentas de
  edição", e fora dela (outra fase, só para ver, aberta por outro plugin) não.
  O carregamento não importa a Ferramentas. Sem ela, desativada ou sem o
  contrato, o botão diz o que falta com a versão mínima e onde obter; com a
  Ferramentas falsa no `qgis.utils.plugins`, "Gerar carta" registra a conexão
  do versionamento antes e manda a sessão (servidor, token como função, novo
  login, usuário), o lote (`lote_id`) e as folhas do `metadado_edicao` sem
  repetição e sem a versão sem uuid; o `avisado` não repete a mensagem, a falha
  da Ferramentas vira mensagem, e "Ferramentas de edição" chama a barra. O
  anterior não tem a seção nem os métodos: `canUseEditionTools` falta e o
  cenário para no primeiro check.
"""
import http.server
import inspect
import json
import math
import os
import sys
import tempfile
import threading
import traceback
from pathlib import Path
from urllib.parse import urlsplit

os.environ.setdefault('QT_QPA_PLATFORM','offscreen')

HERE=Path(__file__).resolve().parent
SCENARIO=sys.argv[1]
OUTPUT=Path(sys.argv[2])
PLUGIN_PARENT=Path(sys.argv[3]).resolve() if len(sys.argv)>3 else HERE.parents[2]

from qgis.core import QgsApplication  # noqa: E402

app=QgsApplication([],True)
app.initQgis()

log={'cenario':SCENARIO,'plugin':str(PLUGIN_PARENT.name),'checks':{},'mensagens':[]}
PROVEDORES=[]


def check(name,condition,detail=None):
    log['checks'][name]={'ok':bool(condition),'detalhe':detail}
    if not condition:
        raise AssertionError(name+(': '+str(detail) if detail is not None else ''))


class Recorder:
    def __init__(self,name): self.name=name
    def __getattr__(self,attribute):
        def call(*args,**kwargs):
            log.setdefault('stubs',[]).append(self.name+'.'+attribute)
            return Recorder(self.name+'.'+attribute)
        return call


def flat_points(value):
    """Pares (x, y) de coordenadas GeoJSON aninhadas."""
    if isinstance(value,dict):
        return flat_points(value.get('coordinates'))
    if isinstance(value,(list,tuple)) and value and isinstance(value[0],(int,float)):
        return [(value[0],value[1])]
    out=[]
    for item in value or []:
        out+=flat_points(item)
    return out


def main():
    sys.path.insert(0,str(PLUGIN_PARENT))
    sys.path.insert(0,str(HERE))
    # O QGIS com interface põe python/plugins no sys.path (o `import processing` do
    # qgisApi.py depende disso); o python-qgis.bat sem interface não põe.
    sys.path.append(os.path.join(QgsApplication.prefixPath(),'python','plugins'))
    from qgis.testing import mocked
    import qgis.utils
    iface=mocked.get_iface()
    qgis.utils.iface=iface
    from qgis.PyQt import QtWidgets

    def note(kind):
        def show(parent,title,text,*args,**kwargs):
            log['mensagens'].append({'tipo':kind,'titulo':title,'texto':str(text)})
            return QtWidgets.QMessageBox.StandardButton.Ok
        return show
    for kind in ('critical','information','warning'):
        setattr(QtWidgets.QMessageBox,kind,staticmethod(note(kind)))
    QtWidgets.QMessageBox.question=staticmethod(lambda *a,**k:QtWidgets.QMessageBox.StandardButton.Yes)

    scenarios={
        'reportar':reportar,'grade':grade,'insumos':insumos,'ferramentas':ferramentas,
        'microcontrole':microcontrole,'atualizador':atualizador,'edicao':edicao,
    }
    if SCENARIO not in scenarios:
        raise SystemExit('Cenário desconhecido: '+SCENARIO)
    scenarios[SCENARIO](iface)


# Controlador com login no servidor falso ----------------------------------------

def logado(iface,ajuste=None,reviewTool=False):
    """RemoteProdToolsDockCtrl com login no servidor falso, a atividade lida e as
    camadas carregadas, como em prova_qgis.py."""
    from qgis.core import QgsProject
    sys.path.insert(0,os.path.join(QgsApplication.prefixPath(),'python','plugins'))
    from processing.core.Processing import Processing
    Processing.initialize()
    dsgtools=os.environ.get('DSGTOOLS_PATH')
    if not dsgtools: raise SystemExit('Defina DSGTOOLS_PATH (pasta que contém o pacote DsgTools).')
    sys.path.insert(0,dsgtools)
    from DsgTools.core.DSGToolsProcessingAlgs.dsgtoolsProcessingAlgorithmProvider import DSGToolsProcessingAlgorithmProvider
    # O provedor fica referenciado até o fim (como no plugin do DsgTools): o
    # temporário perde o lado Python, e o registro passa a listar zero algoritmos
    # do dsgtools no QGIS 4.2.1 (medido em 2026-12-05).
    PROVEDORES.append(DSGToolsProcessingAlgorithmProvider())
    QgsApplication.processingRegistry().addProvider(PROVEDORES[-1])

    import servidor_falso
    tipos=[{'tipo_problema_id':1,'tipo_problema':'Problema na geometria'},
           {'tipo_problema_id':7,'tipo_problema':'Finalizei a atividade incorretamente'}]
    original=servidor_falso.Handler._route

    def route(self,method):
        # As duas rotas do "Reportar problema", que o servidor falso não tem.
        path=urlsplit(self.path).path
        if path not in ('/api/distribuicao/tipo_problema','/api/distribuicao/problema_atividade'):
            return original(self,method)
        body=self._body() if method!='GET' else None
        estado=self.estado
        with estado.lock:
            estado.pedidos.append({'method':method,'path':path,'query':{},'body':body,
                                   'authorization':self.headers.get('Authorization'),'actor_header':None})
        if (self.headers.get('Authorization') or '').replace('Bearer ','')!=estado.token:
            return self._send(401,{'version':'3.32.0','success':False,'message':'Token inválido'})
        if path.endswith('tipo_problema'):
            return self._send(200,{'version':'3.32.0','success':True,'message':'ok','dados':tipos})
        return self._send(200,{'version':'3.32.0','success':True,'message':'Problema reportado.'})
    servidor_falso.Handler._route=route
    server,estado,url=servidor_falso.iniciar('versionado')

    from SAP_Operador.modules.qgis.qgisApi import QgisApi
    from SAP_Operador.modules.sap.controllers.remoteSapCtrl import RemoteSapCtrl
    from SAP_Operador.controllers.remoteProdToolsDockCtrl import RemoteProdToolsDockCtrl
    from SAP_Operador.modules.dsgTools.factories.processingQgisFactory import ProcessingQgisFactory
    from SAP_Operador.modules.dsgTools.toolbarLaunchers.reviewToolbar import ReviewToolBar

    class ReviewToolBarDaProva(ReviewToolBar):
        def getTool(self):
            class Barra:
                def setState(self,**kwargs):
                    log.setdefault('revisao',[]).append({k:(v.name() if hasattr(v,'name') else v) for k,v in kwargs.items()})
            return Barra()

    class Tools:
        def getTool(self,name,controller):
            if name=='ReviewToolBar' and reviewTool:
                return ReviewToolBarDaProva(controller)
            return Recorder(name)

    qgisApi=QgisApi(); qgisApi.load=lambda:None
    qgisApi.loadLayerActions=lambda layerIds:None
    from SAP_Operador.modules import versionamento
    versionamento.registrar(iface)
    sap=RemoteSapCtrl(qgisApi)
    kwargs=dict(sap=sap,qgis=qgisApi,processingFactoryDsgTools=ProcessingQgisFactory(),
                prodToolsSettings=Recorder('settings'),toolFactoryDsgTools=Tools())
    parameters=inspect.signature(RemoteProdToolsDockCtrl.__init__).parameters
    if 'databaseFactory' in parameters: kwargs['databaseFactory']=Recorder('banco')
    if 'fme' in parameters: kwargs['fme']=Recorder('fme')
    ctrl=RemoteProdToolsDockCtrl(**kwargs)
    check('login no servidor falso',ctrl.authUser(servidor_falso.USER,'senha-de-teste',url))
    estado.ajuste=ajuste
    ctrl.sapActivity=sap.getActivity()
    ctrl.loadActivityLayers()
    return ctrl,sap,estado,QgsProject.instance(),servidor_falso


# reportar --------------------------------------------------------------------------

def reportar(iface):
    from qgis.core import (QgsCoordinateReferenceSystem,QgsCoordinateTransform,QgsGeometry,QgsPointXY,QgsProject,
                           QgsVectorLayer)
    canvas=iface.mapCanvas()
    canvas.setDestinationCrs(QgsCoordinateReferenceSystem('EPSG:4674'))
    from SAP_Operador.modules.qgis.factories.selectErrorSingleton import SelectErrorSingleton
    tool=SelectErrorSingleton.getInstance()
    # A ferramenta é singleton: o SRC do canvas muda depois de ela existir.
    canvas.setDestinationCrs(QgsCoordinateReferenceSystem('EPSG:31982'))
    centro=QgsPointXY(500000,6681000)
    tool.rubberBand=tool.getRubberBand()
    tool.showCircle(centro,QgsPointXY(500100,6681000))
    caixa=tool.rubberBand.asGeometry().boundingBox()
    check('rubber band no SRC do canvas (UTM), não em graus',
          abs(caixa.center().x()-500000)<1 and abs(caixa.center().y()-6681000)<1 and 150<caixa.width()<250,
          caixa.toString())
    emitidos=[]
    tool.selected.connect(emitidos.append)
    tool.execute()
    tool.selected.disconnect(emitidos.append)
    ewkt=emitidos[-1] if emitidos else ''
    geometria=QgsGeometry.fromWkt(ewkt.split(';',1)[1]) if ';' in ewkt else QgsGeometry()
    esperado=QgsGeometry.fromPointXY(centro)
    esperado.transform(QgsCoordinateTransform(QgsCoordinateReferenceSystem('EPSG:31982'),
                                              QgsCoordinateReferenceSystem('EPSG:4326'),QgsProject.instance()))
    c=geometria.centroid().asPoint() if not geometria.isEmpty() else None
    check('EWKT em 4326 com coordenadas geográficas da área marcada',
          ewkt.startswith('SRID=4326;') and c is not None and abs(c.x()-esperado.asPoint().x())<1e-4 and
          abs(c.y()-esperado.asPoint().y())<1e-4,(ewkt[:80],esperado.asWkt()))

    # Diálogo: o sinal da ferramenta liga uma vez, e desliga ao fechar.
    from SAP_Operador.modules.sap.widgets.reportErrorDialog import ReportErrorDialog

    class Qgis:
        def activeTool(self,name,unset=False): return tool
    dialogo=ReportErrorDialog(None,Qgis())
    for _ in range(3):
        dialogo.markError()
    receptores=tool.receivers(tool.selected)
    dialogo.reject()
    depois=tool.receivers(tool.selected)
    check('o diálogo liga o sinal da ferramenta uma vez e desliga ao fechar',receptores==1 and depois==0,(receptores,depois))

    # Salvar antes de pausar.
    ctrl,sap,estado,project,servidor_falso=logado(iface)
    cobter=next((l for l in project.mapLayers().values() if isinstance(l,QgsVectorLayer) and l.name()=='cobter_massa_dagua_a'),None)
    check('camada versionada carregada',cobter is not None and cobter.isValid())

    def problemas(): return [p for p in estado.pedidos if p['path']=='/api/distribuicao/problema_atividade']

    def reportarAgora():
        ctrl.showReportErrorDialog()
        dlg=sap.reportErrorDialog
        dlg.errorsTypesCb.setCurrentIndex(0)
        dlg.descrTe.setPlainText('Feição duplicada no limite da UT')
        dlg.wkt='SRID=4326;POLYGON((-50.96 -29.99,-50.95 -29.99,-50.95 -29.98,-50.96 -29.99))'
        dlg.reportError()
        return dlg

    alvo=next(f for f in cobter.getFeatures() if f['dsg_id']==estado.f1)
    nome=cobter.fields().indexOf('nome')
    cobter.startEditing()
    cobter.changeAttributeValue(alvo.id(),nome,'PROIBIDO')
    n=len(log['mensagens'])
    reportarAgora()
    criticas=[m['texto'] for m in log['mensagens'][n:] if m['tipo']=='critical']
    check('salvamento recusado: a atividade NÃO pausa e a edição segue no buffer',
          not problemas() and cobter in project.mapLayers().values() and cobter.isModified() and
          any('não foi pausada' in t for t in criticas),(len(problemas()),criticas))
    cobter.rollBack()

    cobter.startEditing()
    cobter.changeAttributeValue(alvo.id(),nome,'Lago reportado')
    antes=len(estado.pedidos)
    reportarAgora()
    novos=estado.pedidos[antes:]
    salvou=next((i for i,p in enumerate(novos) if p['method']=='POST' and p['path'].endswith('/features')),None)
    pausou=next((i for i,p in enumerate(novos) if p['path']=='/api/distribuicao/problema_atividade'),None)
    check('edição válida: salva no clone ANTES de pausar',
          salvou is not None and pausou is not None and salvou<pausou and
          estado.features['cobter_massa_dagua_a'][estado.f1]['properties']['nome']=='Lago reportado',
          [(p['method'],p['path']) for p in novos])
    check('depois da pausa o projeto é limpo',not [l for l in project.mapLayers().values() if l.name()=='cobter_massa_dagua_a'])


# grade -----------------------------------------------------------------------------

def grade(iface):
    from qgis.core import (QgsCoordinateReferenceSystem,QgsCoordinateTransform,QgsFeature,QgsGeometry,QgsProject,
                           QgsVectorLayer)
    ut=QgsGeometry.fromWkt('POLYGON((-51.02 -30.02,-50.9 -30.02,-50.9 -29.95,-51.02 -29.95,-51.02 -30.02))')
    utm=QgsGeometry(ut)
    utm.transform(QgsCoordinateTransform(QgsCoordinateReferenceSystem('EPSG:4674'),QgsCoordinateReferenceSystem('EPSG:31982'),
                                         QgsProject.instance()))
    ewkt='SRID=31982;'+utm.asWkt()

    def emUtm(dados):
        dados['atividade']['geom']=ewkt
        return dados
    ctrl,sap,estado,project,servidor_falso=logado(iface,ajuste=emUtm,reviewTool=True)
    check('UT em EPSG:31982',ctrl.sapActivity.getEPSG()=='31982')
    celulas=list(estado.features['aux_grid_revisao_a'].values())
    pontos=[p for c in celulas for p in flat_points(c.get('geometry'))]
    check('grade nova gravada',len(celulas)>0,len(celulas))
    caixa=ut.boundingBox()
    folga=0.02
    fora=[p for p in pontos if not (caixa.xMinimum()-folga<=p[0]<=caixa.xMaximum()+folga and
                                    caixa.yMinimum()-folga<=p[1]<=caixa.yMaximum()+folga)]
    check('células da grade em graus, dentro da UT (camada em 4674, moldura em 31982)',pontos and not fora,
          (len(pontos),fora[:3],celulas[0].get('geometry') if not pontos else None))

    # O mesmo método do modo campo, de camada de memória UTM para 4674.
    from SAP_Operador.modules.dsgTools.toolbarLaunchers.reviewToolbar import ReviewToolBar
    grid=QgsVectorLayer('Polygon?crs=EPSG:4674&field=rank:integer&field=visited:integer','grade_campo','memory')
    saida=QgsVectorLayer('Polygon?crs=EPSG:31982&field=rank:integer&field=visited:integer','saida','memory')
    f=QgsFeature(saida.fields()); f.setAttributes([0,0])
    centro=utm.centroid().asPoint()
    f.setGeometry(QgsGeometry.fromWkt('POLYGON(({0} {1},{2} {1},{2} {3},{0} {3},{0} {1}))'.format(
        centro.x(),centro.y(),centro.x()+1000,centro.y()+800)))
    saida.dataProvider().addFeatures([f])
    ok=ReviewToolBar(Recorder('ctrl')).populateGridLayerWithOutputLayerFeatures(grid,saida)
    gravada=next(grid.getFeatures(),None)
    b=gravada.geometry().boundingBox() if gravada is not None else None
    check('populateGridLayerWithOutputLayerFeatures reprojeta para o SRC da grade',
          ok and b is not None and caixa.contains(b.center()),b.toString() if b else None)


# insumos ---------------------------------------------------------------------------

class ArquivoHandler(http.server.BaseHTTPRequestHandler):
    corpo=b''
    pedidos=None

    def log_message(self,*args): pass

    def do_GET(self):
        self.pedidos.append({'path':self.path,'authorization':self.headers.get('authorization')})
        self.send_response(200)
        self.send_header('Content-Type','application/geo+json')
        self.send_header('Content-Length',str(len(self.corpo)))
        self.end_headers()
        self.wfile.write(self.corpo)


def servidorDeArquivo(corpo):
    pedidos=[]
    handler=type('A',(ArquivoHandler,),{'corpo':corpo,'pedidos':pedidos})
    server=http.server.ThreadingHTTPServer(('127.0.0.1',0),handler)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    return server,pedidos,'http://127.0.0.1:'+str(server.server_address[1])


def insumos(iface):
    from qgis.core import QgsProject,QgsVectorLayer
    from SAP_Operador.modules.qgis.qgisApi import QgisApi
    qgisApi=QgisApi()

    # WFS (7): o dicionário do SAP; o provedor WFS é trocado por uma camada de
    # memória, e o que importa é o que o plugin lhe passa.
    import SAP_Operador.modules.qgis.inputs.wfs as wfsModule
    chamadas=[]
    real=wfsModule.core.QgsVectorLayer
    import qgis.core as qcore

    def camadaFalsa(uri,name,provider):
        chamadas.append((uri,name,provider))
        return real('Point?crs=EPSG:4674',name,'memory')
    falso=type('core',(),{})()
    for attr in dir(qcore):
        if not attr.startswith('__'):
            setattr(falso,attr,getattr(qcore,attr))
    falso.QgsVectorLayer=camadaFalsa
    wfsModule.core=falso
    wfs={'id':2,'nome':'wfs_teste','caminho':"url='https://exemplo.invalid/wfs' typename='ms:rios'",'epsg':'4674',
         'tipo_insumo_id':7,'caminho_padrao':None}
    try:
        qgisApi.loadInputData(dict(wfs)); erro=None
    except Exception as error:
        erro=type(error).__name__+': '+str(error)
    finally:
        wfsModule.core=qcore
    check('WFS (tipo 7) recebe o dicionário do SAP e abre a camada',
          erro is None and chamadas==[(wfs['caminho'],'wfs_teste','WFS')] and QgsProject.instance().mapLayersByName('wfs_teste'),
          (erro,chamadas))

    # URL (5) e insumo físico (4).
    import webbrowser
    abertas=[]
    webbrowser.get=lambda *a,**k:type('B',(),{'open':staticmethod(lambda url:abertas.append(url))})()
    webbrowser.open=lambda url:abertas.append(url)
    try:
        qgisApi.loadInputData({'id':3,'nome':'manual','caminho':'https://exemplo.invalid/manual','epsg':None,
                               'tipo_insumo_id':5,'caminho_padrao':None}); erro=None
    except Exception as error:
        erro=type(error).__name__+': '+str(error)
    check('URL (tipo 5) abre o endereço do dicionário',erro is None and abertas==['https://exemplo.invalid/manual'],(erro,abertas))
    n=len(log['mensagens'])
    qgisApi.loadInputData({'id':4,'nome':'Carta impressa','caminho':'Armário 3, gaveta 2','epsg':None,
                           'tipo_insumo_id':4,'caminho_padrao':None})
    textos=[m['texto'] for m in log['mensagens'][n:]]
    check('insumo físico (tipo 4) mostra nome e caminho, não as chaves',
          len(textos)==1 and 'Carta impressa' in textos[0] and 'gaveta 2' in textos[0] and 'tipo_insumo_id' not in textos[0],textos)

    # Download via HTTP (9), pela loadActivityInputs.
    corpo=json.dumps({'type':'FeatureCollection','features':[{'type':'Feature','properties':{'nome':'p'},
                      'geometry':{'type':'Point','coordinates':[-50.95,-29.98]}}]}).encode('utf-8')
    sapServer,pedidosSap,sapUrl=servidorDeArquivo(corpo)
    outroServer,pedidosOutro,outroUrl=servidorDeArquivo(corpo)

    class SapApi:
        def getServer(self): return sapUrl+'/api'
        def getToken(self): return 'tok-do-sap'

    class Sap:
        sapApi=SapApi()
    from SAP_Operador.controllers.remoteProdToolsDockCtrl import RemoteProdToolsDockCtrl
    ctrl=RemoteProdToolsDockCtrl(sap=Sap(),qgis=qgisApi,processingFactoryDsgTools=Recorder('proc'),
                                 prodToolsSettings=Recorder('settings'),toolFactoryDsgTools=Recorder('tools'))
    pasta=tempfile.mkdtemp(prefix='sap_insumo_')
    ctrl.getPathDest=lambda:pasta
    ctrl.loadActivityInputs([
        {'id':5,'nome':'pontos_sap','caminho':sapUrl+'/api/insumos/pontos_sap.geojson','epsg':'4674','tipo_insumo_id':9,'caminho_padrao':None},
        {'id':6,'nome':'pontos_outro','caminho':outroUrl+'/dados/pontos_outro.geojson','epsg':'4674','tipo_insumo_id':9,'caminho_padrao':None},
    ])
    check('tipo 9: token do SAP só no servidor do SAP',
          [p['authorization'] for p in pedidosSap]==['tok-do-sap'] and [p['authorization'] for p in pedidosOutro]==[None],
          (pedidosSap,pedidosOutro))
    arquivos=sorted(os.listdir(pasta))
    check('tipo 9: arquivos na pasta escolhida, sem .part',arquivos==['pontos_outro.geojson','pontos_sap.geojson'],arquivos)
    abertas=[l for l in QgsProject.instance().mapLayers().values() if l.name() in ('pontos_sap','pontos_outro')]
    check('tipo 9: camadas abertas do arquivo baixado',
          len(abertas)==2 and all(isinstance(l,QgsVectorLayer) and l.isValid() and l.featureCount()==1 for l in abertas),
          [(l.name(),l.isValid()) for l in abertas])
    sapServer.shutdown(); outroServer.shutdown()

    # SMB no Linux: a senha fora da linha de comando.
    import SAP_Operador.modules.qgis.inputs.rasterLocal as rasterModule
    raster=rasterModule.RasterLocal()
    raster.getAuthSMB=lambda:type('A',(),{'user':'operador','passwd':'senha-smb-teste','domain':'DSG'})()
    capturado={}
    raster.runSystemCommand=lambda command:capturado.setdefault('comando',command)
    realRun=rasterModule.subprocess.run

    def run(args,**kwargs):
        capturado['comando']=args; capturado['env']=kwargs.get('env') or {}
        return None
    rasterModule.subprocess.run=run
    try:
        raster.downloadFileLinux('//servidor/insumos/carta.tif',tempfile.mkdtemp(prefix='sap_smb_'))
    finally:
        rasterModule.subprocess.run=realRun
    comando=capturado.get('comando')
    texto=' '.join(comando) if isinstance(comando,list) else str(comando)
    check('SMB no Linux: senha fora da linha de comando e no ambiente do filho',
          'senha-smb-teste' not in texto and capturado.get('env',{}).get('SAP_SMB_PASSWORD')=='senha-smb-teste',texto)


# ferramentas -----------------------------------------------------------------------

def ferramentas(iface):
    from qgis.core import QgsCoordinateReferenceSystem,QgsCoordinateTransform,QgsFeature,QgsGeometry,QgsPointXY,QgsProject,QgsVectorLayer
    from SAP_Operador.modules.qgis.mapFunctions.smoothLine import SmoothLine
    linha=QgsVectorLayer('LineString?crs=EPSG:4674','drenagem','memory')
    f=QgsFeature(); f.setGeometry(QgsGeometry.fromWkt('LINESTRING(-51 -30,-50.99 -30,-50.99 -29.99)'))
    linha.dataProvider().addFeatures([f])
    linha.startEditing(); linha.selectAll()
    resultado=SmoothLine().run(linha)
    vertices=len(list(next(linha.getFeatures()).geometry().vertices()))
    check('suavizador em camada 4674: aceita e suaviza',resultado[0] and vertices>3,(resultado,vertices))
    linha.rollBack()

    canvas=iface.mapCanvas()
    canvas.setDestinationCrs(QgsCoordinateReferenceSystem('EPSG:31982'))
    project=QgsProject.instance()
    pUtm=QgsPointXY(500000,6681000)
    pGeo=QgsGeometry.fromPointXY(pUtm)
    pGeo.transform(QgsCoordinateTransform(QgsCoordinateReferenceSystem('EPSG:31982'),QgsCoordinateReferenceSystem('EPSG:4674'),project))
    g=pGeo.asPoint()
    a=QgsVectorLayer('LineString?crs=EPSG:4674','a_geo','memory')
    b=QgsVectorLayer('LineString?crs=EPSG:31982','b_utm','memory')
    fa=QgsFeature(); fa.setGeometry(QgsGeometry.fromWkt('LINESTRING({0} {1},{2} {3})'.format(g.x()-0.01,g.y(),g.x()+0.00003,g.y())))
    fb=QgsFeature(); fb.setGeometry(QgsGeometry.fromWkt('LINESTRING({0} {1},{2} {3})'.format(pUtm.x(),pUtm.y()-1000,pUtm.x()+3,pUtm.y()-3)))
    a.dataProvider().addFeatures([fa]); b.dataProvider().addFeatures([fb])
    a.startEditing(); b.startEditing()
    filtro=QgsGeometry.fromPointXY(pUtm).buffer(20,32)
    from SAP_Operador.modules.qgis.mapFunctions.convergencePoint import ConvergencePoint
    resultado=ConvergencePoint().run(filtro,[{'layer':a,'features':list(a.getFeatures())},
                                              {'layer':b,'features':list(b.getFeatures())}])
    fimA=next(a.getFeatures()).geometry().vertexAt(1)
    fimB=next(b.getFeatures()).geometry().vertexAt(1)
    check('convergir: a camada 4674 vai ao centro do círculo, em graus',
          resultado[0] and abs(fimA.x()-g.x())<1e-6 and abs(fimA.y()-g.y())<1e-6,(resultado,fimA.asWkt(),g.asWkt()))
    check('convergir: a segunda camada (31982) também vai ao centro, em metros',
          abs(fimB.x()-pUtm.x())<0.5 and abs(fimB.y()-pUtm.y())<0.5,(fimB.asWkt(),pUtm.asWkt()))
    a.rollBack(); b.rollBack()


# microcontrole ---------------------------------------------------------------------

def microcontrole(iface):
    from qgis.core import QgsFeature,QgsGeometry,QgsVectorLayer
    from SAP_Operador.monitoring.layer import Layer as LayerMonitoring
    enviados=[]

    class Sap:
        def saveLayerTrack(self,payload): enviados.append(json.loads(json.dumps(payload)))

    def comprimentos(camada,op):
        return [d['comprimento'] for p in enviados for d in p['dados'] if d['camada']==camada and d['tipo_operacao_id']==op]

    # 4674: ~1 km ao longo do paralelo de 30 graus sul.
    dlon=1000/(math.pi/180*6383480*math.cos(math.radians(30)))
    geo=QgsVectorLayer('LineString?crs=EPSG:4674','trecho_geo','memory')
    monitor=LayerMonitoring(geo,101,Sap())
    geo.startEditing()
    f=QgsFeature(geo.fields()); f.setGeometry(QgsGeometry.fromWkt('LINESTRING(-51 -30,{0} -30)'.format(-51+dlon)))
    geo.addFeature(f)
    geo.commitChanges()
    ins=comprimentos(monitor.table,1)
    check('4674: comprimento da inserção em metros',len(ins)==1 and abs(ins[0]-1000)<10,ins)
    geo.startEditing()
    alvo=next(geo.getFeatures())
    geo.changeGeometry(alvo.id(),QgsGeometry.fromWkt('LINESTRING(-51 -30,{0} -30)'.format(-51+2*dlon)))
    geo.commitChanges()
    alt=comprimentos(monitor.table,4)
    check('4674: comprimento da mudança de geometria em metros (delta)',len(alt)==1 and abs(alt[0]-1000)<10,alt)
    monitor.disconnect_all_signals()

    # As duas camadas de memória respondem a mesma tabela vazia (tabelaDaCamada
    # pelo uri().table()): o filtro por `camada` não as separa, então o envio da
    # 4674 sai antes de medir a 31982.
    del enviados[:]
    utm=QgsVectorLayer('LineString?crs=EPSG:31982','trecho_utm','memory')
    monitorUtm=LayerMonitoring(utm,101,Sap())
    utm.startEditing()
    f=QgsFeature(utm.fields()); f.setGeometry(QgsGeometry.fromWkt('LINESTRING(500000 6681000,500000 6682000)'))
    utm.addFeature(f)
    utm.commitChanges()
    insUtm=comprimentos(monitorUtm.table,1)
    check('31982: comprimento da inserção em metros',len(insUtm)==1 and abs(insUtm[0]-1000)<10,insUtm)
    monitorUtm.disconnect_all_signals()


# atualizador -----------------------------------------------------------------------

def atualizador(iface):
    sys.path.append(str(PLUGIN_PARENT/'SAP_Operador'))
    from qgis.core import QgsApplication as App
    from SAP_Operador.modules.pluginUpdater.controllers.updaterCtrl import UpdaterCtrl
    chamadas=[]
    registrados={}

    class SapApi:
        token=None
        def getToken(self): return self.token

    class Sap:
        sapApi=SapApi()
        falhar=False
        def getRemotePluginsPath(self):
            chamadas.append('plugin_path')
            if self.falhar: raise Exception('Sessão expirada, faça o login novamente!')
            return {'dados':{'path':None}}

    class Qgis:
        def on(self,event,callback): registrados[event]=callback

    class Fabrica:
        def create(self,name,*args): return Recorder(name)
    sap=Sap()
    ctrl=UpdaterCtrl(sap,qgis=Qgis(),updaterFactory=Fabrica(),guiFactory=Fabrica())
    check('sem token: a conferência não vai ao servidor',ctrl.checkUpdates() is False and chamadas==[],chamadas)
    sap.sapApi.token='tok'
    check('com token: a conferência pede o /plugin_path',ctrl.checkUpdates() is False and chamadas==['plugin_path'],chamadas)
    del chamadas[:]
    registrados['ReadProject']()
    imediato=list(chamadas)
    for _ in range(5): App.processEvents()
    check('projeto reaberto: a conferência espera o fim do evento (depois do novo login)',
          imediato==[] and chamadas==['plugin_path'],(imediato,chamadas))
    log_qgis=[]
    # O QGIS 4.2.1 emite só o messageReceivedWithFormat; o messageReceived de três
    # argumentos não dispara mais (medido em 2026-12-05).
    if hasattr(App.messageLog(),'messageReceivedWithFormat'):
        App.messageLog().messageReceivedWithFormat.connect(lambda message,tag,level,fmt:log_qgis.append((tag,message)))
    else:
        App.messageLog().messageReceived.connect(lambda message,tag,level:log_qgis.append((tag,message)))
    sap.falhar=True
    ctrl.checkUpdates()
    for _ in range(3): App.processEvents()
    check('falha da conferência vai ao log do QGIS',any('atualização' in m for _,m in log_qgis),log_qgis)

    # Painel do login: confere a atualização antes de pedir a atividade.
    from SAP_Operador.modules.qgis.qgisApi import QgisApi
    from SAP_Operador.controllers.remoteProdToolsDockCtrl import RemoteProdToolsDockCtrl
    pedidas=[]

    class SapCtrl:
        sapApi=SapApi()
        def getActivity(self): pedidas.append('getActivity'); return None

    class Settings:
        def checkPluginUpdates(self): return True
        def __getattr__(self,name): return Recorder('settings.'+name)
    dock=RemoteProdToolsDockCtrl(sap=SapCtrl(),qgis=QgisApi(),processingFactoryDsgTools=Recorder('proc'),
                                 prodToolsSettings=Settings(),toolFactoryDsgTools=Recorder('tools'))
    resultado=dock.loadDockWidget()
    check('com atualização, o painel não pede a atividade',resultado is None and pedidas==[],pedidas)


# edicao ---------------------------------------------------------------------------

def edicao(iface):
    import qgis.utils
    METADADO=[
        {'versao_id':1,'uuid_versao':'uuid-A','nome_produto':'Foz Oeste','versao':'1','produto_id':10,
         'mi':'2833-1','inom':'SG-22-V-C-II-1','palavras_chave':[]},
        {'versao_id':1,'uuid_versao':'uuid-A','nome_produto':'Foz Oeste','versao':'1','produto_id':10,
         'mi':'2833-1','inom':'SG-22-V-C-II-1','palavras_chave':[]},
        {'versao_id':3,'uuid_versao':'uuid-C','nome_produto':'Foz Sul','versao':'1','produto_id':12,
         'mi':'2833-3','inom':'SG-22-V-C-II-3','palavras_chave':[]},
        {'versao_id':4,'uuid_versao':None,'nome_produto':'Sem uuid','versao':'1','produto_id':13,
         'mi':'2833-4','inom':'SG-22-V-C-II-4','palavras_chave':[]},
    ]

    def faseDeEdicao(dados):
        # Como o SAP 3.0 manda na fase de Edição (distribuicao_ctrl.js, dadosProducao).
        dados['atividade']['tipo_fase_id']=4
        dados['atividade']['metadado_edicao']=[dict(m) for m in METADADO]
        return dados

    ctrl,sap,estado,project,servidor_falso=logado(iface,faseDeEdicao)
    check('o carregamento do plugin não importa a Ferramentas de Edição',
          not any(n=='ferramentas_edicao' or n.startswith('ferramentas_edicao.') for n in sys.modules),
          sorted(n for n in sys.modules if n.startswith('ferramentas_edicao'))[:5])
    check('atividade de Edição em execução do próprio operador',ctrl.canUseEditionTools(),None)

    # A seção no painel, montado pelo diretor de verdade (o builder só registra as
    # seções: o `loadDockWidget` pede a barra de estilos, que este controlador sem
    # o `main.py` não tem).
    from SAP_Operador.factories.productionToolsDirector import ProductionToolsDirector

    class BuilderDaProva:
        def __init__(self): self.secoes={}
        def setController(self,controller): pass
        def addActivityWidget(self,nome,widget): self.secoes[nome]=widget
        def addLine(self): pass
        def addLineageLabel(self,lineage): pass
        def setShortcutDescription(self,description): pass
        def addPomodoro(self,pomodoro): pass

    def secoesDoPainel():
        builder=BuilderDaProva()
        ProductionToolsDirector().constructRemoteProductionToolsDock(builder,ctrl,sap)
        return builder.secoes

    secao=secoesDoPainel().get('Ferramentas de Edição:')
    check('na Edição o painel tem "Gerar carta" e "Ferramentas de edição"',
          secao is not None and secao.chartBtn.text()=='Gerar carta' and secao.toolsBtn.text()=='Ferramentas de edição',
          None if secao is None else [secao.chartBtn.text(),secao.toolsBtn.text()])

    # Fora dela, não: só para ver, aberta por outro plugin, outra fase.
    ctrl.externalSession={'servidor':'http://x.invalid','token':'t','reautenticar':None,'somente_leitura':True}
    soVer=ctrl.canUseEditionTools()
    ctrl.externalSession={'servidor':'http://x.invalid','token':'t','reautenticar':None,'somente_leitura':False}
    outroPlugin=ctrl.canUseEditionTools()
    ctrl.externalSession=None
    check('só para ver ou aberta por outro plugin, sem a seção',soVer is False and outroPlugin is False,(soVer,outroPlugin))

    from SAP_Operador.factories.activityWidgetFactory import ActivityWidgetFactory
    widget=ActivityWidgetFactory().makeEditionToolsWidget(controller=ctrl)

    def mensagens(antes):
        return log['mensagens'][antes:]

    # Sem a Ferramentas instalada; instalada e desativada; anterior ao contrato.
    plugins=qgis.utils.plugins
    plugins.pop('ferramentas_edicao',None)
    qgis.utils.available_plugins=[]
    resposta=ctrl.openEditionChart(widget)
    check('sem a Ferramentas: diz que falta, a versão mínima e onde obter',
          resposta['ok'] is False and 'não está instalada' in resposta['mensagem'] and '2.6.0' in resposta['mensagem']
          and 'github.com/dsgoficial/ferramentas_edicao' in resposta['mensagem'],resposta)
    antes=len(log['mensagens'])
    widget.chartBtn.click()
    check('o clique mostra o motivo numa janela de erro',
          [m['tipo'] for m in mensagens(antes)]==['critical'] and 'não está instalada' in mensagens(antes)[0]['texto'],
          mensagens(antes))
    qgis.utils.available_plugins=['ferramentas_edicao']
    resposta=ctrl.showEditionTools(widget)
    check('instalada e desativada: manda ativar',resposta['ok'] is False and 'desativada' in resposta['mensagem'],resposta)

    class FerramentasAntiga:
        plugin_dir=''
    plugins['ferramentas_edicao']=FerramentasAntiga()
    resposta=ctrl.openEditionChart(widget)
    check('Ferramentas sem o contrato: pede a 2.6.0',
          resposta['ok'] is False and 'não tem a integração' in resposta['mensagem'] and '2.6.0' in resposta['mensagem'],resposta)

    # A Ferramentas com o contrato 1 (falsa): o que chega a ela.
    from SAP_Operador.modules.versionamento import provider as versioning
    from SAP_Operador.modules.versionamento.client import service_base
    base=service_base(sap.sapApi.getServer())

    class FerramentasNova:
        INTEGRACAO_SAP_OPERADOR=1

        def __init__(self):
            self.cartas=[]; self.barras=[]; self.retorno={'ok':True,'mensagem':'','avisado':False}; self.falhar=False

        def abrirCartaDaAtividade(self,sessao,lote,folhas,parent=None):
            self.cartas.append({'sessao':sessao,'lote':lote,'folhas':folhas,'parent':parent,
                                'conexao':versioning.connection_for(base) is not None})
            if self.falhar: raise RuntimeError('quebrou de propósito')
            return dict(self.retorno)

        def mostrarFerramentasDeEdicao(self,parent=None):
            self.barras.append(parent)
            return {'ok':True,'mensagem':'Barra aberta.','avisado':True}

    nova=FerramentasNova()
    plugins['ferramentas_edicao']=nova
    with versioning._connections_lock:
        versioning._connections.clear()
    resposta=ctrl.openEditionChart(widget)
    check('Gerar carta chama a Ferramentas uma vez e responde ok',resposta['ok'] is True and len(nova.cartas)==1,resposta)
    carta=nova.cartas[-1]
    sessao=carta['sessao']
    check('a sessão: servidor do login, token como função, novo login e usuário',
          sessao['servidor']==sap.sapApi.getServer() and callable(sessao['token']) and sessao['token']()==estado.token
          and callable(sessao['reautenticar']) and sessao['usuario']==servidor_falso.USER,
          {k:(v if isinstance(v,str) else type(v).__name__) for k,v in sessao.items()})
    check('o lote da atividade (lote_id do pacote)',carta['lote']=={'id':12,'nome':'Lote teste','projeto':'Projeto teste'},
          carta['lote'])
    check('as folhas do metadado_edicao, sem repetição e sem a versão sem uuid',
          [f['uuid_versao'] for f in carta['folhas']]==['uuid-A','uuid-C'] and carta['folhas'][0]['mi']=='2833-1',
          carta['folhas'])
    check('a conexão do versionamento existe quando a Ferramentas é chamada',carta['conexao'] is True,None)
    check('o widget vai como parent',carta['parent'] is widget,None)

    antes=len(log['mensagens'])
    nova.retorno={'ok':False,'mensagem':'A Ferramentas já disse.','avisado':True}
    widget.chartBtn.click()
    check('avisado: o painel não repete a mensagem',mensagens(antes)==[],mensagens(antes))
    nova.falhar=True
    antes=len(log['mensagens'])
    widget.chartBtn.click()
    check('a falha da Ferramentas vira mensagem e não derruba o painel',
          len(mensagens(antes))==1 and 'quebrou de propósito' in mensagens(antes)[0]['texto'],mensagens(antes))
    nova.falhar=False
    widget.toolsBtn.click()
    check('Ferramentas de edição chama a barra da Ferramentas',nova.barras==[widget],len(nova.barras))

    # Pacote sem lote_id e sem folha: o motivo, sem chamar a Ferramentas.
    chamadas=len(nova.cartas)
    estado.lote_id=None
    ctrl.sapActivity=sap.getActivity()
    semLote=ctrl.openEditionChart(widget)
    estado.lote_id=12

    def semFolha(dados):
        dados=faseDeEdicao(dados); dados['atividade']['metadado_edicao']=[]; return dados
    estado.ajuste=semFolha
    ctrl.sapActivity=sap.getActivity()
    vazia=ctrl.openEditionChart(widget)
    check('sem lote_id ou sem folha: o motivo, sem chamar a Ferramentas',
          semLote['ok'] is False and 'lote_id' in semLote['mensagem'] and vazia['ok'] is False
          and 'metadado_edicao' in vazia['mensagem'] and len(nova.cartas)==chamadas,(semLote,vazia))

    # Outra fase: a seção some.
    def faseDeExtracao(dados):
        dados['atividade']['tipo_fase_id']=1
        return dados
    estado.ajuste=faseDeExtracao
    ctrl.sapActivity=sap.getActivity()
    outra=ActivityWidgetFactory().makeEditionToolsWidget(controller=ctrl)
    check('fora da Edição a seção não aparece',outra.hasData() is False and ctrl.canUseEditionTools() is False
          and 'Ferramentas de Edição:' not in secoesDoPainel(),None)
    plugins.pop('ferramentas_edicao',None)


if __name__=='__main__':
    status=0
    try:
        main()
    except BaseException as error:
        status=1
        log['erro']=''.join(traceback.format_exception(type(error),error,error.__traceback__))[-4000:]
    finally:
        OUTPUT.write_text(json.dumps(log,ensure_ascii=False,indent=2,default=str),encoding='utf-8')
        print(json.dumps({'cenario':SCENARIO,'status':'ok' if status==0 else 'falhou','checks':sum(1 for c in log['checks'].values() if c['ok']),
                          'erro':(log.get('erro') or '').strip().splitlines()[-1:]},ensure_ascii=False),flush=True)
        os._exit(status)
