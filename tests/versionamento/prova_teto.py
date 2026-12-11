"""Cenários do teto de uma geometria (decisão do chefe de 2026-12-05) no plugin do Operador.

Roda pelo `prova_qgis.py`, com o mesmo comando e o nome do cenário:

    set QT_QPA_PLATFORM=offscreen
    set DSGTOOLS_PATH=<pasta que contém o pacote DsgTools>
    "<QGIS>\\bin\\python-qgis.bat" tests/versionamento/prova_qgis.py <cenario> <saida.json>

O servidor é o `servidor_falso.py` com os limites do serviço novo no `/info` e as
páginas montadas pelo orçamento de bytes, como o serviço: a feição acima do
orçamento vai sozinha na página. Cada cenário diz no cabeçalho como reprova o
código anterior (o plugin do HEAD extraído por `git archive`, terceiro argumento
do `prova_qgis.py`).
"""
import base64
import math
from types import SimpleNamespace

SCENARIOS=('teto_leitura','teto_falha_leitura','teto_salvamento','teto_conflito')

COBTER='cobter_massa_dagua_a'
# Os limites que o serviço anuncia desde 2026-12-05 (http.rs `info`), com o corpo
# reduzido a 300 mil bytes e o teto de vértices a 200 mil para a prova caber em
# segundos; a regra do cliente é a mesma com os valores do serviço.
LIMITES={'binary_page_bytes':2097152,'binary_page_vertices':100000,'binary_feature_bytes':2*(32<<20)+(2<<20),
         'geometry_vertices':200000,'geometry_bytes':32<<20,'geometry_warning_vertices':250000,
         'merge_vertices':100000,'body_bytes':300000}
GRANDE=150000


def circulo(n,cx=-50.995,cy=-29.995,r=0.004,desvio=0.0):
    """Polígono GeoJSON de `n` vértices (o de fechamento incluído)."""
    ring=[[cx+r*math.cos(2*math.pi*k/(n-1))+desvio,cy+r*math.sin(2*math.pi*k/(n-1))] for k in range(n-1)]
    ring.append(list(ring[0]))
    return {'type':'Polygon','coordinates':[ring]}


def preparar(name,estado,servidor_falso):
    """Antes de abrir a atividade: os limites do serviço novo; a feição grande na classe só na
    leitura, para os outros cenários reprovarem o código anterior pelo eixo que medem."""
    estado.limites=dict(LIMITES); estado.orcamento_pagina=LIMITES['binary_page_bytes']
    estado.capacidades_extra=['geometry_ceiling','save_wkb','feature_page_alone','session_item_geometry']
    if name=='teto_leitura':
        estado.grande=servidor_falso._id()
        estado.features[COBTER][estado.grande]={'id':estado.grande,'properties':{'nome':'Vegetação grande','tipo_massa_dagua':1,'subfase_id':7},
                                                'geometry':circulo(GRANDE,cx=-50.97,cy=-29.99)}
    if name=='teto_falha_leitura': estado.falhar_leitura={'aux_revisao_p'}


def run(name,check,log,context):
    globals()[name](SimpleNamespace(check=check,log=log,**context))


def vertices_da(feature):
    geometry=feature.geometry()
    return 0 if geometry.isNull() else geometry.constGet().nCoordinates()


def teto_leitura(c):
    """A feição de 150 mil vértices (2,4 MB na página binária) vem sozinha na página e a
    camada mostra as quatro feições, a grande com todos os vértices.

    Como reprova o código anterior: o cliente lia no máximo 2 MiB por página e o
    decodificador 100 mil vértices; a página da feição grande era recusada e a camada
    ficava sem ela (e sem as que vinham depois), só com um aviso no log."""
    layer=c.layers[COBTER]
    lidas={str(f['dsg_id']):vertices_da(f) for f in layer.getFeatures()}
    paginas=[p for p in c.estado.pedidos if p['method']=='GET' and p['path'].endswith('/features')
             and p['query'].get('dataset')==COBTER and p['query'].get('format')=='dsgp1']
    c.log['teto_leitura']={'lidas':len(lidas),'vertices_grande':lidas.get(c.estado.grande),'paginas':len(paginas)}
    c.check('a camada lê as quatro feições, a grande sozinha na página com os 150 mil vértices',
            len(lidas)==4 and lidas.get(c.estado.grande)==GRANDE,c.log['teto_leitura'])


def teto_falha_leitura(c):
    """A leitura que falha (500 do serviço) aparece na barra de mensagens com "Recarregar
    camada", e não só no log.

    Como reprova o código anterior: o iterador só registrava 'Leitura pelo serviço falhou'
    no log do QGIS; o aviso do salvamento não tinha `last_read` e a barra não recebia nada."""
    from SAP_Operador.modules import versionamento
    layer=c.layers['aux_revisao_p']
    lidas=list(layer.getFeatures())
    reports=versionamento._state['reports']
    bar=c.iface.messageBar()
    nomes=[call.args[0] for call in bar.createMessage.return_value.setObjectName.call_args_list if call.args]
    last=getattr(reports,'last_read',None)
    c.log['teto_falha_leitura']={'lidas':len(lidas),'last_read':last,'nomes':nomes}
    c.check('a falha de leitura vai à barra, com a camada e o texto da falha',
            last is not None and last[0]==layer.source() and 'Leitura pelo serviço falhou' in last[1] and
            'Recarregue a camada' in last[1] and 'dsgReadFailure' in nomes,c.log['teto_falha_leitura'])


def teto_salvamento(c):
    """Três geometrias de 8 mil vértices (171 KB cada em base64) com o corpo do serviço em
    300 mil bytes: o salvamento vai em WKB e em três pedidos, cada um dentro do corpo; e a
    geometria acima do teto anunciado é recusada antes de enviar, com o código
    `geometry_too_large` no campo `$geometry`.

    Como reprova o código anterior: um pedido só, em GeoJSON (cerca de 1 MB), que o
    serviço recusa com 413; e a geometria acima do teto ia ao serviço."""
    from qgis.core import QgsGeometry,QgsPointXY,QgsFeature
    estado=c.estado; layer=c.layers[COBTER]
    def geometria(g):
        return QgsGeometry.fromPolygonXY([[QgsPointXY(x,y) for x,y in g['coordinates'][0]]])
    alvos={estado.f1:circulo(8000,cx=-51.0+0.005,cy=-29.995),estado.f2:circulo(8000,cx=-50.98+0.005,cy=-29.995),
           estado.f3:circulo(8000,cx=-50.96+0.005,cy=-29.995)}
    marca=len(estado.pedidos)
    layer.startEditing()
    fids={str(f['dsg_id']):f.id() for f in layer.getFeatures()}
    for identity,g in alvos.items(): layer.changeGeometry(fids[identity],geometria(g))
    salvo=layer.commitChanges(False)
    posts=[p for p in estado.pedidos[marca:] if p['method']=='POST' and p['path'].endswith('/features')
           and (p['body'] or {}).get('dataset')==COBTER]
    enviados=[f for p in posts for f in (p['body'].get('updates') or [])]
    guardadas={identity:len(estado.features[COBTER][identity]['geometry']['coordinates'][0]) for identity in alvos}
    c.log['teto_salvamento']={'salvo':salvo,'erros':layer.commitErrors(),'pedidos':[p['bytes'] for p in posts],
                              'wkb':[('geometry_wkb' in f,'geometry' in f) for f in enviados],'guardadas':guardadas}
    c.check('o salvamento grande vai em WKB, dividido em pedidos dentro do corpo do serviço, e grava tudo',
            salvo and len(posts)==3 and all(p['bytes']<=LIMITES['body_bytes'] for p in posts) and len(enviados)==3 and
            all('geometry_wkb' in f and 'geometry' not in f for f in enviados) and set(guardadas.values())=={8000},
            c.log['teto_salvamento'])
    marca=len(estado.pedidos)
    layer.startEditing()
    feature=QgsFeature(layer.fields())
    index=layer.fields().indexFromName('dsg_id')
    feature.setAttribute(index,layer.dataProvider().defaultValue(index))
    feature.setAttribute(layer.fields().indexFromName('nome'),'Acima do teto')
    feature.setGeometry(geometria(circulo(LIMITES['geometry_vertices']+1,cx=-50.995,cy=-29.995)))
    layer.addFeature(feature)
    recusado=not layer.commitChanges(False)
    escritas=[p for p in estado.pedidos[marca:] if p['method']=='POST' and p['path'].endswith('/features')]
    found=getattr(layer.dataProvider(),'last_violations',None) or []
    c.log['teto_salvamento_recusa']={'recusado':recusado,'escritas':len(escritas),'violacoes':found,'erros':layer.commitErrors()}
    layer.rollBack()
    c.check('a geometria acima do teto anunciado é recusada antes de enviar, com geometry_too_large',
            recusado and not escritas and any(v.get('code')=='geometry_too_large' and v.get('field')=='$geometry' for v in found),
            c.log['teto_salvamento_recusa'])


def teto_conflito(c):
    """O item cuja geometria a página de itens adiou (`geometry_deferred`) é lido pela rota
    da geometria do item, um lado por pedido, ao abrir na tela; a resolução vai em WKB e
    leva a geometria do lado escolhido.

    Como reprova o código anterior: a tela mostrava o item sem geometria e "Manter a
    minha" mandava o resultado com a geometria nula, que apagaria a geometria da feição."""
    import prova_conflitos
    estado=c.estado; sf=c.servidor_falso
    fid=sf._id(); n=3000
    lados={'base':circulo(n),'ours':circulo(n,desvio=0.0004),'theirs':circulo(n,desvio=-0.0004)}
    def lado(nome):
        return {'id':fid,'properties':{'nome':'Vegetação '+nome,'tipo_massa_dagua':1,'subfase_id':7},'geometry':None}
    item={'dataset':COBTER,'feature_id':fid,'status':'conflict',
          'conflicts':[{'field':'$geometry','reason':'concurrent_geometry_update','kind':'concurrent_geometry_update'}],
          'base':lado('base'),'ours':lado('ours'),'theirs':lado('theirs'),'result':None,
          'geometry_deferred':True,'geometry_vertices':{'base':n,'ours':n,'theirs':n},
          'ours_meta':dict(prova_conflitos.OUTRO_META),'theirs_meta':dict(prova_conflitos.MEU_META)}
    estado.geometrias_item[(COBTER,fid)]=lados
    marca=len(estado.pedidos)
    dialog=prova_conflitos.abrir(c,[item])
    pedidos=[p for p in estado.pedidos[marca:] if p['method']=='GET' and p['path'].endswith('/geometry')]
    lido=(dialog.current() or {}).get('theirs') or {}
    # Desde 2026-12-11 "Usar a minha" só preenche o Resultado, e "Gravar o resultado" grava.
    dialog.allMine.click(); dialog.reason.setText('fica a geometria da atividade'); dialog.edit.click()
    enviado=prova_conflitos.resolves(c,marca)
    result=(enviado[-1]['body'].get('result') if enviado else None) or {}
    guardada=sf.geojson_de_wkb(base64.b64decode(result['geometry_wkb'])) if result.get('geometry_wkb') else result.get('geometry')
    c.log['teto_conflito']={'pedidos':[p['query'].get('side') for p in pedidos],'lida':bool(lido.get('geometry')),
                            'resolves':len(enviado),'chaves':sorted(result),'vertices':len((guardada or {}).get('coordinates',[[]])[0])}
    dialog.done(0)
    c.check('a tela lê a geometria adiada por lado e resolve em WKB com a geometria da atividade',
            sorted(p['query'].get('side') for p in pedidos)==['base','ours','theirs'] and bool(lido.get('geometry')) and
            len(enviado)==1 and 'geometry_wkb' in result and 'geometry' not in result and
            prova_conflitos.coords(guardada)==prova_conflitos.coords(lados['theirs']),c.log['teto_conflito'])
