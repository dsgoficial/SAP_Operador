"""Cenários de uma parte por feição (decisão do chefe da DGEO de 2026-12-16) no plugin do Operador.

A EDGV Topo 2.0 1.1.0 não tem o gatilho `explode_geom`, e uma feição multiparte não pode
existir na base: o motor recusa a gravação de geometria de várias partes num modelo com
`single_part` (`multipart_not_allowed`), e o plugin divide ao salvar. Roda pelo
`prova_qgis.py`, com o mesmo comando e o nome do cenário:

    set QT_QPA_PLATFORM=offscreen
    set DSGTOOLS_PATH=<pasta que contém o pacote DsgTools>
    "<QGIS>\\bin\\python-qgis.bat" tests/versionamento/prova_qgis.py <cenario> <saida.json>

O servidor é o `servidor_falso.py` com `uma_parte` (o salvamento e o `lineage/split`
recusam a geometria de mais de uma parte, como o motor) e a classe de massa d'água em
MultiPolygon. Cada cenário diz no cabeçalho como reprova o código anterior (o plugin
do HEAD extraído por `git archive`, terceiro argumento do `prova_qgis.py`).
"""
import base64
from types import SimpleNamespace

SCENARIOS=('parte_nova','parte_existente','parte_recusa','parte_desfazer')

COBTER='cobter_massa_dagua_a'


def quadrado(x,y,lado=0.005):
    pontos=((x,y),(x+lado,y),(x+lado,y+lado),(x,y+lado),(x,y))
    return '(('+', '.join('%r %r'%p for p in pontos)+'))'


def multi(*quadrados):
    return 'MultiPolygon ('+', '.join(quadrados)+')'


def preparar(name,estado,servidor_falso):
    """Antes de abrir a atividade: a classe em MultiPolygon (cada feição, a coleção de uma
    parte) e o serviço que recusa a geometria de várias partes. No `parte_recusa` o
    documento do modelo não diz a regra: o plugin não divide, e a recusa do serviço chega."""
    estado.trocar_geometria(COBTER,'MultiPolygon')
    estado.uma_parte=True
    estado.uma_parte_no_documento=name!='parte_recusa'


def run(name,check,log,context):
    globals()[name](SimpleNamespace(check=check,log=log,**context))


def enviada(c,feature):
    """A geometria GeoJSON de uma feição do pedido, venha em GeoJSON ou em WKB."""
    if 'geometry_wkb' in feature:
        return c.servidor_falso.geojson_de_wkb(base64.b64decode(feature['geometry_wkb']))
    return feature.get('geometry')


def partes(geometry):
    return len((geometry or {}).get('coordinates') or []) if str((geometry or {}).get('type','')).startswith('Multi') else 1


def posts(c,marca,final):
    return [p for p in c.estado.pedidos[marca:] if p['method']=='POST' and p['path'].endswith(final)]


def parte_nova(c):
    """A feição NOVA desenhada com duas partes vira duas feições novas, uma por parte, com os
    mesmos atributos, num pedido só; a primeira fica com a identidade do buffer, e a camada
    mostra as duas depois do salvamento.

    Como reprova o código anterior: o plugin mandava uma inclusão com o MultiPolygon de
    duas partes, o serviço recusava com `multipart_not_allowed` e nada era gravado."""
    from qgis.core import QgsFeature,QgsGeometry
    estado=c.estado; layer=c.layers[COBTER]
    marca=len(estado.pedidos)
    layer.startEditing()
    feature=QgsFeature(layer.fields())
    index=layer.fields().indexFromName('dsg_id')
    identidade=layer.dataProvider().defaultValue(index)
    feature.setAttribute(index,identidade)
    feature.setAttribute(layer.fields().indexFromName('nome'),'Lago em duas partes')
    feature.setAttribute(layer.fields().indexFromName('tipo_massa_dagua'),1)
    feature.setGeometry(QgsGeometry.fromWkt(multi(quadrado(-50.94,-30.0),quadrado(-50.92,-30.0))))
    layer.addFeature(feature)
    salvo=layer.commitChanges(False)
    pedidos=[p for p in posts(c,marca,'/features') if (p['body'] or {}).get('dataset')==COBTER]
    inseridas=[f for p in pedidos for f in (p['body'].get('inserts') or [])]
    gravadas=[f for f in estado.features[COBTER].values() if (f.get('properties') or {}).get('nome')=='Lago em duas partes']
    na_camada=[f for f in layer.getFeatures() if f['nome']=='Lago em duas partes']
    c.log['parte_nova']={'salvo':salvo,'erros':layer.commitErrors(),'pedidos':len(pedidos),
                         'inseridas':[(f['id'],partes(enviada(c,f)),(f.get('properties') or {}).get('nome')) for f in inseridas],
                         'gravadas':len(gravadas),'na_camada':len(na_camada),'identidade':str(identidade)}
    c.check('a feição nova de duas partes vira duas feições novas, uma por parte, com os mesmos atributos, num pedido',
            salvo and len(pedidos)==1 and len(inseridas)==2 and all(partes(enviada(c,f))==1 for f in inseridas) and
            all(f.get('properties')==inseridas[0].get('properties') for f in inseridas) and
            str(inseridas[0]['id'])==str(identidade) and len({f['id'] for f in inseridas})==2 and
            len(gravadas)==2 and len(na_camada)==2,c.log['parte_nova'])


def parte_existente(c):
    """A feição que JÁ EXISTE editada com uma parte a mais (e um atributo mudado) vai a
    `lineage/split`: duas sucessoras, cada uma com uma parte e o atributo editado, o motivo
    fixo da divisão ao salvar, a original depreciada; nenhuma alteração dela vai a
    `/features`, e a camada mostra as sucessoras no lugar da original.

    Como reprova o código anterior: o plugin mandava a alteração com o MultiPolygon de duas
    partes, o serviço recusava com `multipart_not_allowed` e nada era gravado."""
    from qgis.core import QgsGeometry
    from SAP_Operador.modules.versionamento import model as model_rules
    estado=c.estado; layer=c.layers[COBTER]
    marca=len(estado.pedidos)
    layer.startEditing()
    fids={str(f['dsg_id']):f.id() for f in layer.getFeatures()}
    fid=fids[estado.f1]
    layer.changeGeometry(fid,QgsGeometry.fromWkt(multi(quadrado(-51.0,-30.0),quadrado(-50.99,-29.99))))
    layer.changeAttributeValue(fid,layer.fields().indexFromName('nome'),'Lago A em duas partes')
    salvo=layer.commitChanges(False)
    divisoes=posts(c,marca,'/lineage/split')
    corpo=(divisoes[-1]['body'] or {}) if divisoes else {}
    alteracoes=[f for p in posts(c,marca,'/features') for f in ((p['body'] or {}).get('updates') or [])
                if str(f.get('id'))==estado.f1]
    linhagem=estado.lineage.get(estado.f1) or {}
    sucessoras=linhagem.get('successors') or []
    na_camada={str(f['dsg_id']):f['nome'] for f in layer.getFeatures()}
    c.log['parte_existente']={'salvo':salvo,'erros':layer.commitErrors(),'divisoes':len(divisoes),
                              'partes':[(partes(p.get('geometry')),(p.get('properties') or {}).get('nome')) for p in corpo.get('parts') or []],
                              'motivo':corpo.get('reason'),'alteracoes':len(alteracoes),'sucessoras':sucessoras,'na_camada':na_camada}
    c.check('a feição existente editada em duas partes vai a lineage/split, com as duas partes e o atributo editado',
            salvo and len(divisoes)==1 and corpo.get('id')==estado.f1 and len(corpo.get('parts') or [])==2 and
            all(partes(p.get('geometry'))==1 and (p.get('properties') or {}).get('nome')=='Lago A em duas partes'
                for p in corpo['parts']) and not alteracoes,c.log['parte_existente'])
    c.check('o motivo é o fixo da divisão ao salvar, e a camada mostra as sucessoras no lugar da original',
            corpo.get('reason')==model_rules.split_reason(2) and linhagem.get('operation')=='split' and len(sucessoras)==2 and
            estado.f1 not in estado.features[COBTER] and estado.f1 not in na_camada and
            all(na_camada.get(s)=='Lago A em duas partes' for s in sucessoras),c.log['parte_existente'])


def parte_desfazer(c):
    """O salvamento que dividiu uma feição existente (o lote com outra alteração e o
    `lineage/split`, dois salvamentos no serviço) não se desfaz pela metade: o "desfazer o
    último salvamento" é recusado com a frase que diz por quê e o que fazer, e nenhum
    `POST /undo` sai. Controle: o salvamento comum seguinte desfaz normalmente.

    Como reprova o código anterior: o desfazer ia ao serviço, que cancelava só a divisão
    (a original voltava e as sucessoras sumiam) e deixava a alteração do lote gravada."""
    from qgis.core import QgsGeometry
    estado=c.estado; layer=c.layers[COBTER]
    provider=layer.dataProvider()
    layer.startEditing()
    fids={str(f['dsg_id']):f.id() for f in layer.getFeatures()}
    layer.changeGeometry(fids[estado.f1],QgsGeometry.fromWkt(multi(quadrado(-51.0,-30.0),quadrado(-50.99,-29.99))))
    layer.changeAttributeValue(fids[estado.f2],layer.fields().indexFromName('nome'),'Lago B renomeado')
    salvo=layer.commitChanges(False)
    sucessoras=list((estado.lineage.get(estado.f1) or {}).get('successors') or [])
    marca=len(estado.pedidos)
    try:
        provider.undo_last_save(); recusa=None
    except ValueError as error:
        recusa=str(error)
    desfazeres=posts(c,marca,'/undo')
    intacto=(estado.f1 not in estado.features[COBTER] and all(s in estado.features[COBTER] for s in sucessoras) and
             (estado.features[COBTER][estado.f2].get('properties') or {}).get('nome')=='Lago B renomeado')
    # Controle: um salvamento comum depois, e o desfazer volta esse.
    layer.startEditing()
    fids={str(f['dsg_id']):f.id() for f in layer.getFeatures()}
    layer.changeAttributeValue(fids[estado.f2],layer.fields().indexFromName('nome'),'Lago B de novo')
    salvo_depois=layer.commitChanges(False)
    marca_depois=len(estado.pedidos)
    try:
        provider.undo_last_save(); erro_depois=None
    except (ValueError,Exception) as error:
        erro_depois=str(error)
    desfez=posts(c,marca_depois,'/undo')
    c.log['parte_desfazer']={'salvo':salvo,'sucessoras':sucessoras,'recusa':(recusa or '')[:600],'desfazeres':len(desfazeres),
                             'intacto':intacto,'salvo_depois':salvo_depois,'erro_depois':erro_depois,'desfez':len(desfez),
                             'nome_f2':(estado.features[COBTER][estado.f2].get('properties') or {}).get('nome')}
    c.check('o desfazer do salvamento que dividiu é recusado com a frase, sem POST /undo, e nada muda',
            salvo and len(sucessoras)==2 and recusa is not None and estado.f1 in recusa and
            'uma feição por parte' in recusa and 'Nada foi desfeito' in recusa and not desfazeres and intacto,
            c.log['parte_desfazer'])
    c.check('o salvamento comum seguinte se desfaz normalmente (controle)',
            salvo_depois and erro_depois is None and len(desfez)==1 and
            (estado.features[COBTER][estado.f2].get('properties') or {}).get('nome')=='Lago B renomeado',
            c.log['parte_desfazer'])


def parte_recusa(c):
    """Sem a regra no documento do modelo o plugin não divide, e a recusa do serviço
    (`multipart_not_allowed`) chega ao operador com a feição, o código e o que fazer
    (dividir pelo painel ou apagar as partes a mais); nada é gravado.

    Como reprova o código anterior: a mensagem trazia só a recusa do modelo, sem dizer
    como sair dela."""
    from qgis.core import QgsGeometry
    estado=c.estado; layer=c.layers[COBTER]
    antes=dict(estado.features[COBTER][estado.f2])
    layer.startEditing()
    fids={str(f['dsg_id']):f.id() for f in layer.getFeatures()}
    layer.changeGeometry(fids[estado.f2],QgsGeometry.fromWkt(multi(quadrado(-50.98,-30.0),quadrado(-50.97,-29.99))))
    recusado=not layer.commitChanges(False)
    recusa=str(getattr(layer.dataProvider(),'_refusal',None) or '')+' '+' '.join(layer.commitErrors())
    found=getattr(layer.dataProvider(),'last_violations',None) or []
    c.log['parte_recusa']={'recusado':recusado,'recusa':recusa[:600],'violacoes':found}
    layer.rollBack()
    c.check('a recusa multipart_not_allowed diz a feição, o código e o que fazer, e nada é gravado',
            recusado and estado.f2 in recusa and 'multipart_not_allowed' in recusa and 'Dividir feição' in recusa and
            any(v.get('code')=='multipart_not_allowed' for v in found) and estado.features[COBTER][estado.f2]==antes,
            c.log['parte_recusa'])
