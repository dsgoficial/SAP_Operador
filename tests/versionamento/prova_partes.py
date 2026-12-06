"""Prova do salvamento em partes (decisão do chefe de 2026-12-05: tudo ou nada, com
retomada) no provedor `dsgversioning` do SAP Operador, no QGIS 4 real e sem
interface, contra o SERVIÇO DE VERSIONAMENTO REAL (o binário `dsg-service`), não
contra o servidor falso: a área de espera, a transação única e o recibo são do serviço.

O serviço roda à parte, em modo SAP (D045), num workspace descartável, e a prova
recebe o endereço e o token pelo ambiente; o provedor fala direto com ele, e a prova
põe o `X-Dsg-Actor` em cada pedido, como o repasse do SAP faz:

    set QT_QPA_PLATFORM=offscreen
    set SAP_PROVA_SERVICO=http://127.0.0.1:<porta>/api
    set SAP_PROVA_TOKEN=<token do modo SAP daquele serviço>
    "<QGIS>\\bin\\python-qgis.bat" prova_partes.py <cenario> <saida.json> [<pasta-mãe do SAP_Operador>]

Sem o terceiro argumento, o plugin é o deste repositório. Para reprovar o código
anterior, extraia o HEAD (`git archive HEAD`) numa pasta chamada SAP_Operador e passe
a pasta-mãe dela. Só o pacote `modules/versionamento` é importado (ele usa só import
relativo), sem o resto do plugin e sem o DsgTools. Cada cenário cria o seu repositório
e o seu clone no serviço; o registro do salvamento pendente vai a uma pasta temporária
(SAP_VERSIONAMENTO_PENDENTES), nunca ao perfil do QGIS de quem roda.

Cenários (cada um diz no texto como reprova o código anterior):
- `partes_inteiro`: 150 feições que passam do corpo de um pedido vão em partes com a
  mesma chave e são gravadas num salvamento só; o salvamento pequeno seguinte vai como
  antes, sem `part`.
- `partes_operacoes`: 10.050 inclusões, acima das 10 mil de um pedido, gravadas num
  salvamento só.
- `partes_morte`: o QGIS morre (os._exit) logo depois da resposta à primeira parte; o
  clone não tem nada do salvamento; outro QGIS reabre a atividade e o plugin manda só
  as partes que faltam, com as mesmas chaves, conclui sozinho e avisa o operador.
- `partes_recusa`: a última parte tem uma coordenada que o serviço recusa; o
  salvamento inteiro é recusado, com a mesma mensagem do salvamento de um pedido só, e
  nada fica no clone.
"""
import json
import os
import subprocess
import sys
import tempfile
import time
import traceback
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request,urlopen

os.environ.setdefault('QT_QPA_PLATFORM','offscreen')

HERE=Path(__file__).resolve().parent
SCENARIO=sys.argv[1]
OUTPUT=Path(sys.argv[2])
PLUGIN_PARENT=Path(sys.argv[3]).resolve() if len(sys.argv)>3 and sys.argv[3] else HERE.parents[2]
URL=os.environ.get('SAP_PROVA_SERVICO','').rstrip('/')
TOKEN=os.environ.get('SAP_PROVA_TOKEN','')
ATOR='operador.partes'
SCENARIOS=('partes_inteiro','partes_operacoes','partes_morte','partes_recusa')
# O corpo de um pedido, do lado do cliente, reduzido para a prova caber em segundos:
# 150 feições de 2 KB passam dele e vão em 3 partes. A regra é a mesma com os 48 MiB
# do serviço; o serviço não muda (o limite dele é maior que cada parte).
BODY_BYTES=200_000
NOTE='x'*2000
POINTS={'name':'pontos','fields':[{'name':'name','kind':'text','nullable':True},{'name':'note','kind':'text','nullable':True}],
        'geometry_type':'Point','srid':4674,'z':False}

log={'cenario':SCENARIO,'plugin':str(PLUGIN_PARENT),'checks':{},'pedidos':[]}


def check(name,condition,detail=None):
    log['checks'][name]={'ok':bool(condition),'detalhe':detail}
    if not condition:
        raise AssertionError(name+(': '+str(detail) if detail is not None else ''))


# O serviço, por HTTP, para montar o cenário e conferir o destino -----------------------

def api(method,path,body=None):
    data=None if body is None else json.dumps(body).encode('utf-8')
    request=Request(URL+path,data=data,method=method,headers={'Authorization':'Bearer '+TOKEN,'X-Dsg-Actor':ATOR,
                                                               'Content-Type':'application/json'})
    try:
        with urlopen(request,timeout=300) as response: return response.status,json.loads(response.read() or b'null')
    except HTTPError as error:
        raw=error.read()
        try: return error.code,json.loads(raw or b'null')
        except ValueError: return error.code,{'error':raw.decode('utf-8','replace')}


def job(operation,parameters):
    status,answer=api('POST','/jobs',{'operation':operation,'parameters':parameters})
    assert status==200,(status,answer)
    deadline=time.time()+300
    while True:
        status,state=api('GET','/jobs/'+answer['id'])
        if state.get('state') not in ('queued','running'): break
        assert time.time()<deadline,'tarefa não terminou'
        time.sleep(0.1)
    assert state.get('state')=='succeeded',state
    return state['result']


def novo_clone():
    root=job('create',{'actor':ATOR,'label':'Prova partes','datasets':[POINTS]})['repo_id']
    child=job('clone',{'actor':ATOR,'source':root,'label':'Atividade'})['repo_id']
    BASE[child]=api('GET','/repos/'+child+'/saves')[1].get('save_count')
    return child


def no_clone(repo):
    """Identidades da classe no clone, por todas as páginas."""
    found=[]; after=''
    while True:
        status,page=api('GET','/repos/'+repo+'/features?dataset=pontos&limit=500&map_geometry=false&after='+after)
        assert status==200,(status,page)
        found+=[item['feature']['id'] for item in page['items']]
        if not page.get('next'): return found
        after=page['next']


BASE={}


def salvamentos(repo):
    """Os salvamentos gravados no clone desde que ele nasceu (o `save_count` conta
    também o que o clone herdou da raiz)."""
    return api('GET','/repos/'+repo+'/saves')[1].get('save_count')-BASE[repo]


# O plugin -------------------------------------------------------------------------------

def plugin(body_bytes=BODY_BYTES):
    sys.path.insert(0,str(PLUGIN_PARENT/'SAP_Operador'/'modules'))
    import versionamento
    from versionamento import provider as versioning
    versioning.register_provider()
    connection=versioning.register_connection(URL,TOKEN,None,None)
    real_headers=connection.client._headers
    connection.client._headers=lambda extra=None:dict(real_headers(extra),**{'X-Dsg-Actor':ATOR})
    connection.capabilities()
    if body_bytes: connection._limits['body_bytes']=body_bytes
    real=connection.client.request_text
    def gravar(path,body_text=None,method=None,timeout=30):
        if method=='POST' and path.endswith('/features'):
            body=json.loads(body_text)
            log['pedidos'].append({'bytes':len(body_text.encode('utf-8')),'request_id':body.get('request_id'),'part':body.get('part'),
                                   'operacoes':sum(len(body.get(k) or []) for k in ('inserts','updates','deletes'))})
        return real(path,body_text,method,timeout)
    connection.client.request_text=gravar
    return versionamento,versioning,connection


def camada(versioning,repo):
    from qgis.core import QgsProject,QgsVectorLayer
    layer=QgsVectorLayer(versioning.make_uri(URL,repo,'pontos'),'pontos',versioning.PROVIDER_KEY)
    assert layer.isValid(),getattr(layer.dataProvider(),'open_error',None)
    QgsProject.instance().addMapLayer(layer)
    versioning.attach_layer(layer)
    return layer


def incluir(layer,n,nota=NOTE,fora=None,x0=-51.0):
    """n pontos novos; o de índice `fora` com latitude 95, que o serviço recusa."""
    from qgis.core import QgsFeature,QgsGeometry,QgsPointXY
    fields=layer.fields(); index=fields.indexFromName('dsg_id')
    features=[]
    for k in range(n):
        feature=QgsFeature(fields)
        feature.setAttribute(index,layer.dataProvider().defaultValue(index))
        feature.setAttribute(fields.indexFromName('name'),'p'+str(k))
        feature.setAttribute(fields.indexFromName('note'),nota)
        y=95.0 if k==fora else -30.0+k*1e-5
        feature.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(x0+k*1e-5,y)))
        features.append(feature)
    layer.addFeatures(features)
    return features


def pendentes():
    pasta=Path(os.environ['SAP_VERSIONAMENTO_PENDENTES'])
    return sorted(str(p.relative_to(pasta)) for p in pasta.rglob('*'))


def partes_inteiro():
    """150 feições de 2 KB, acima do corpo de um pedido: três POST com a MESMA chave e
    `part` 1, 2 e 3 de 3; o clone ganha as 150 num salvamento só (uma revisão, o recibo
    da chave), o registro pendente some, e o salvamento pequeno seguinte vai como antes,
    um POST sem `part`.

    Como reprova o código anterior: as partes iam como salvamentos independentes, cada um
    com a sua chave e a sua revisão (três salvamentos no clone), sem `part`."""
    _,versioning,_=plugin()
    repo=novo_clone(); layer=camada(versioning,repo)
    layer.startEditing(); incluir(layer,150)
    salvo=layer.commitChanges(False)
    posts=list(log['pedidos'])
    chaves={p['request_id'] for p in posts}
    log['inteiro']={'salvo':salvo,'erros':layer.commitErrors(),'pedidos':posts,'salvamentos':salvamentos(repo)}
    check('o salvamento grande vai em partes com a mesma chave e part i de n',
          salvo and len(posts)>=2 and len(chaves)==1 and [p['part'] for p in posts]==
          [{'index':i,'count':len(posts)} for i in range(1,len(posts)+1)] and all(p['bytes']<=BODY_BYTES for p in posts),
          log['inteiro'])
    ids=no_clone(repo)
    status,recibo=api('GET','/repos/'+repo+'/saves/'+next(iter(chaves)))
    check('o clone tem as 150 num salvamento só, com o recibo da chave',
          len(ids)==150 and salvamentos(repo)==1 and status==200 and recibo.get('revision'),
          {'no_clone':len(ids),'salvamentos':salvamentos(repo),'recibo':status})
    check('a camada mostra as 150 e o registro pendente sumiu',layer.featureCount()==150 and not pendentes(),
          {'camada':layer.featureCount(),'pendentes':pendentes()})
    marca=len(log['pedidos'])
    layer.startEditing(); incluir(layer,2,nota='pequena',x0=-50.0)
    salvo=layer.commitChanges(False)
    novos=log['pedidos'][marca:]
    check('o salvamento que cabe num pedido vai como antes, sem part',
          salvo and len(novos)==1 and novos[0]['part'] is None and salvamentos(repo)==2,novos)


def partes_operacoes():
    """10.050 inclusões pequenas, acima das 10 mil operações de um pedido: duas partes com
    a mesma chave (10 mil e 50), gravadas num salvamento só.

    Como reprova o código anterior: o salvamento acima de `batch_operations` era recusado
    no plugin ("excede o limite do serviço"), sem pedido."""
    # O corpo de um pedido fica o do serviço (48 MiB): a divisão é só por operações.
    _,versioning,_=plugin(body_bytes=None)
    repo=novo_clone(); layer=camada(versioning,repo)
    layer.startEditing(); incluir(layer,10050,nota='n')
    started=time.time(); salvo=layer.commitChanges(False)
    posts=list(log['pedidos'])
    log['operacoes']={'salvo':salvo,'segundos':round(time.time()-started,1),'erros':layer.commitErrors()[:3],
                      'pedidos':[(p['operacoes'],p['part']) for p in posts]}
    check('10.050 inclusões vão em duas partes da mesma chave',
          salvo and [p['operacoes'] for p in posts]==[10000,50] and len({p['request_id'] for p in posts})==1,log['operacoes'])
    ids=no_clone(repo)
    check('o clone tem as 10.050 num salvamento só',len(ids)==10050 and salvamentos(repo)==1,
          {'no_clone':len(ids),'salvamentos':salvamentos(repo)})


def partes_morte():
    """O QGIS morre logo depois da resposta à primeira parte (os._exit, outro processo):
    o clone não tem nada do salvamento e o recibo diz quais partes faltam; outro QGIS
    reabre a atividade (`camadas.abrirCamadas`) e o plugin manda só as que faltam, com as
    mesmas chaves, conclui o salvamento sozinho, avisa o operador ("concluído ao reabrir")
    e relê a camada.

    Como reprova o código anterior: cada parte era um salvamento; a primeira ficou no
    clone (meio salvamento visível) e, ao reabrir, o aviso só dizia que ela chegou: as
    outras se perderam."""
    repo=novo_clone()
    pasta=tempfile.mkdtemp(prefix='sap-pendentes-'); env=dict(os.environ,SAP_VERSIONAMENTO_PENDENTES=pasta)
    morto=OUTPUT.with_name(OUTPUT.stem+'_morto.json'); reaberto=OUTPUT.with_name(OUTPUT.stem+'_reaberto.json')
    # O Python do QGIS, com o ambiente que o python-qgis.bat montou (herdado).
    python=os.environ.get('SAP_PROVA_QGIS_PYTHON') or sys.executable
    a=subprocess.run([python,__file__,'_morrer',str(morto),str(PLUGIN_PARENT),repo],env=env,timeout=600,capture_output=True,text=True)
    log['morrer']={'rc':a.returncode,'saida':(a.stdout+a.stderr)[-1500:],'registro':json.loads(morto.read_text(encoding='utf-8')) if morto.exists() else None}
    check('o primeiro QGIS morreu depois da resposta à primeira parte',a.returncode==9 and morto.exists(),log['morrer'])
    feito=log['morrer']['registro']
    ids=no_clone(repo)
    registros=[json.loads(p.read_text(encoding='utf-8')) for p in Path(pasta).glob('*.json')]
    chave=registros[0]['request_id'] if len(registros)==1 else None
    status,recibo=api('GET','/repos/'+repo+'/saves/'+chave) if chave else (None,None)
    log['entre']={'no_clone':len(ids),'salvamentos':salvamentos(repo),'registros':len(registros),'recibo':(status,recibo),
                  'partes_enviadas':feito.get('partes')}
    check('entre as partes, o clone não tem nada do salvamento',len(ids)==0 and salvamentos(repo)==0,log['entre'])
    check('o recibo diz que o salvamento espera as partes que faltam (save_staged)',
          status==404 and (recibo or {}).get('code')=='save_staged' and recibo['staged']['missing']==
          list(range(2,recibo['staged']['parts']+1)),log['entre'])
    b=subprocess.run([python,__file__,'_reabrir',str(reaberto),str(PLUGIN_PARENT),repo],env=env,timeout=600,capture_output=True,text=True)
    log['reabrir']={'rc':b.returncode,'saida':(b.stdout+b.stderr)[-1500:],
                    'resultado':json.loads(reaberto.read_text(encoding='utf-8')) if reaberto.exists() else None}
    resultado=log['reabrir']['resultado'] or {}
    ids=no_clone(repo)
    log['depois']={'no_clone':len(ids),'salvamentos':salvamentos(repo),'pendentes':sorted(os.listdir(pasta))}
    reenviadas=[p['part']['index'] for p in resultado.get('pedidos') or [] if p.get('part')]
    check('ao reabrir, o plugin manda só as partes que faltavam, com a mesma chave',
          b.returncode==0 and reenviadas==list(range(2,feito['partes'][0]['count']+1)) and
          {p['request_id'] for p in resultado.get('pedidos') or []}=={chave},log['reabrir'])
    check('o salvamento fica inteiro no clone, num salvamento só, e o registro some',
          len(ids)==150 and salvamentos(repo)==1 and not log['depois']['pendentes'],log['depois'])
    avisos=resultado.get('avisos') or []
    check('o operador é avisado de que o salvamento foi concluído ao reabrir',
          len(avisos)==1 and avisos[0][1]=='concluido' and 'foi concluído ao reabrir' in avisos[0][2] and
          '150 inclusão(ões)' in avisos[0][2],avisos)
    check('a camada reaberta mostra as 150',resultado.get('camada')==150,resultado.get('camada'))


def _morrer(repo):
    """Primeiro QGIS: salva as 150 e morre logo depois da resposta à primeira parte."""
    _,versioning,connection=plugin()
    layer=camada(versioning,repo)
    layer.startEditing(); incluir(layer,150)
    gravar=connection.client.request_text
    def morrer(path,body_text=None,method=None,timeout=30):
        answer=gravar(path,body_text,method,timeout)
        if method=='POST' and path.endswith('/features'):
            OUTPUT.write_text(json.dumps({'partes':[p['part'] for p in log['pedidos']],'resposta':answer[:300]}),encoding='utf-8')
            os._exit(9)
        return answer
    connection.client.request_text=morrer
    layer.commitChanges(False)
    OUTPUT.write_text(json.dumps({'partes':[p['part'] for p in log['pedidos']],'nao_morreu':True}),encoding='utf-8')


def _reabrir(repo):
    """Segundo QGIS: reabre a atividade pelo caminho do plugin e conta a camada."""
    _,versioning,_=plugin()
    from versionamento import camadas
    avisos=[]
    versioning.events.pendingSave.connect(lambda r,kind,message:avisos.append((r,kind,message)))
    loaded,missing=camadas.abrirCamadas(URL,{'repo_id':repo,'datasets':[{'schema':'edgv','nome':'pontos','dataset':'pontos'}]},
                                        [{'schema':'edgv','nome':'pontos'}])
    from qgis.core import QgsProject
    layer=QgsProject.instance().mapLayer(loaded[0]) if loaded else None
    contagem=len(list(layer.getFeatures())) if layer is not None else None
    OUTPUT.write_text(json.dumps({'avisos':avisos,'camada':contagem,'faltaram':missing,'pedidos':log['pedidos']},ensure_ascii=False),
                      encoding='utf-8')


def partes_recusa():
    """A última parte (a feição incluída primeiro, que o buffer do QGIS numera -1 e o
    plugin manda por último) traz uma feição com latitude 95, que o serviço recusa
    (`coordinate_outside_crs_area`): o salvamento INTEIRO é recusado, com a mesma
    mensagem do salvamento de um pedido só daquela feição, nada fica no clone, as
    edições continuam no buffer, a área de espera some (recibo 404 sem `save_staged`)
    e o registro pendente também.

    Como reprova o código anterior: as partes anteriores eram salvamentos e ficavam no
    clone; a mensagem dizia que N partes "foram gravadas"."""
    _,versioning,_=plugin()
    repo=novo_clone(); layer=camada(versioning,repo)
    reports=[]
    versioning.events.saveReport.connect(lambda source,kind,message:reports.append((kind,message)))
    layer.startEditing(); incluir(layer,150,fora=0)
    salvo=layer.commitChanges(False)
    posts=list(log['pedidos']); recusa=[m for k,m in reports if k=='refused']
    chave=posts[0]['request_id'] if posts else None
    status,recibo=api('GET','/repos/'+repo+'/saves/'+chave) if chave else (None,None)
    log['recusa']={'salvo':salvo,'pedidos':[(p['part'],p['bytes']) for p in posts],'mensagens':recusa,'recibo':(status,recibo),
                   'buffer':len(layer.editBuffer().addedFeatures()) if layer.editBuffer() else None}
    check('o salvamento em partes é recusado inteiro: nada no clone, edições no buffer',
          not salvo and len(posts)>=2 and posts[-1]['part']==({'index':len(posts),'count':len(posts)}) and
          len(no_clone(repo))==0 and salvamentos(repo)==0 and log['recusa']['buffer']==150,
          log['recusa'])
    check('a área de espera e o registro pendente somem com a recusa',
          status==404 and (recibo or {}).get('code')=='not_found' and not pendentes(),(status,recibo,pendentes()))
    layer.rollBack()
    # A mesma feição recusada, num salvamento de um pedido só: a mensagem de hoje.
    marca=len(reports)
    # A mesma coordenada da recusada (a primeira incluída): x0, latitude 95.
    layer.startEditing(); unica=incluir(layer,1,nota=NOTE,fora=0)
    layer.commitChanges(False); layer.rollBack()
    hoje=[m for k,m in reports[marca:] if k=='refused']
    def sem_identidade(text): return text.replace(str(unica[0]['dsg_id']),'<id>')
    log['recusa']['hoje']=hoje
    feicao_recusada=None
    if recusa:
        import re
        found=re.findall(r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}',recusa[0])
        feicao_recusada=found[0] if found else None
    check('a recusa vem com a mensagem de hoje, a do salvamento de um pedido só',
          len(recusa)==1 and len(hoje)==1 and feicao_recusada and
          sem_identidade(hoje[0])==recusa[0].replace(feicao_recusada,'<id>') and 'foram gravadas' not in recusa[0],
          {'partes':recusa,'hoje':hoje})


if __name__=='__main__':
    from qgis.core import QgsApplication
    app=QgsApplication([],True); app.initQgis()
    from qgis.testing import mocked
    import qgis.utils
    qgis.utils.iface=mocked.get_iface()
    status=0
    try:
        if not URL or not TOKEN: raise SystemExit('Defina SAP_PROVA_SERVICO e SAP_PROVA_TOKEN (o serviço real em modo SAP).')
        if SCENARIO in ('_morrer','_reabrir'):
            {'_morrer':_morrer,'_reabrir':_reabrir}[SCENARIO](sys.argv[4])
        else:
            if SCENARIO not in SCENARIOS: raise SystemExit('Cenário desconhecido: '+SCENARIO)
            if 'SAP_VERSIONAMENTO_PENDENTES' not in os.environ:
                os.environ['SAP_VERSIONAMENTO_PENDENTES']=tempfile.mkdtemp(prefix='sap-pendentes-')
            globals()[SCENARIO]()
    except BaseException as error:
        status=1
        log['erro']=''.join(traceback.format_exception(type(error),error,error.__traceback__))[-4000:]
    finally:
        if SCENARIO not in ('_morrer','_reabrir'):
            OUTPUT.write_text(json.dumps(log,ensure_ascii=False,indent=2,default=str),encoding='utf-8')
            print(json.dumps({'cenario':SCENARIO,'status':'ok' if status==0 else 'falhou',
                              'checks':sum(1 for c in log['checks'].values() if c['ok']),
                              'erro':(log.get('erro') or '').strip().splitlines()[-1:]},ensure_ascii=False),flush=True)
        elif status:
            print(log.get('erro'),flush=True)
        os._exit(status)
