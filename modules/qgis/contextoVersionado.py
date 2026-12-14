"""O CONTEXTO da atividade versionada (4.15.0, SAP 3.68.0): o que o operador vê somente
leitura ao redor do que edita, lido do clone do LOTE.

O pacote da atividade traz `versionamento.contexto` = {repo_id (o clone do lote), datasets
(todas as classes do clone do lote), editaveis (as classes do clone da atividade),
area_edicao (GeoJSON da unidade de trabalho), margem_m}. As classes do contexto abrem pelo
provedor `dsgversioning` com o endereço `somente_leitura=1` (nada se grava nelas, e o SAP
também recusa a escrita do operador no clone do lote), num grupo próprio, com o snapping
ligado a elas. A classe que a atividade edita aparece duas vezes: dentro da unidade de
trabalho, a camada editável do clone da atividade; fora dela (a margem), a de contexto. Para
a mesma feição não aparecer nas duas, a camada de contexto dessa classe esconde as feições
que tocam a área de edição, pelo filtro de camada do provedor (`setSubsetString`, uma
expressão QGIS avaliada sobre o cache: `NOT intersects($geometry, geom_from_wkt(...))`), que
vai no endereço e sobrevive ao projeto salvo.

Mora fora de `modules/versionamento/` de propósito: aquela pasta é copiada igual para o SAP
Gerente, e o contexto é só da atividade do operador.
"""
import json

from qgis.core import (Qgis, QgsCoordinateReferenceSystem, QgsCoordinateTransform, QgsGeometry, QgsMessageLog,
                       QgsProject, QgsSnappingConfig, QgsVectorLayer)

from SAP_Operador.modules.versionamento import camadas
from SAP_Operador.modules.versionamento import provider as versioning

LOG_TAG = 'SAP Versionamento'
# O grupo das camadas de contexto na árvore de camadas.
GRUPO = 'Contexto (somente leitura)'
# O nome da camada de contexto leva o sufixo, para não se confundir com a camada editável da
# mesma classe (a mesma tabela) no painel de camadas, no snapping e na identificação.
SUFIXO = ' (contexto)'
# Propriedade da camada de contexto (vai no projeto salvo): {repo_id, dataset, schema, nome}.
PROPRIEDADE = 'sap_versionamento/contexto'
# Propriedade da camada editável aberta por "Liberar camada" (a classe, `schema.nome`).
PROPRIEDADE_EXCECAO = 'sap_versionamento/excecao_escopo'
# O SRID da área de edição quando o GeoJSON não diz (a unidade de trabalho do SAP é 4674).
SRID_PADRAO = 4674
# Mínimo da justificativa da exceção de escopo, o mesmo CHECK do banco do SAP.
JUSTIFICATIVA_MINIMA = 10


def _log(texto, nivel=Qgis.MessageLevel.Warning):
    QgsMessageLog.logMessage(texto, LOG_TAG, nivel)


def entradaDeClasse(item):
    """{schema, nome, dataset} de uma classe do contexto: o texto `schema.nome` (o nome do
    dataset no serviço) ou o dicionário {schema, nome, dataset} da seção `datasets`. None
    quando não se lê."""
    if isinstance(item, dict):
        nome = str(item.get('nome') or '').strip()
        schema = str(item.get('schema') or '').strip()
        dataset = str(item.get('dataset') or '').strip()
        if not nome and dataset:
            schema, nome = (dataset.split('.', 1) if '.' in dataset else ('', dataset))
        if not nome:
            return None
        return {'schema': schema, 'nome': nome, 'dataset': dataset or (schema + '.' + nome if schema else nome)}
    texto = str(item or '').strip()
    if not texto:
        return None
    schema, nome = texto.split('.', 1) if '.' in texto else ('', texto)
    return {'schema': schema, 'nome': nome, 'dataset': texto}


def mesmaClasse(a, b):
    """As duas referências de classe ({schema, nome, dataset} ou texto) são a mesma classe:
    pelo dataset, ou pelo nome sem o schema quando um dos lados não o traz."""
    a = entradaDeClasse(a); b = entradaDeClasse(b)
    if a is None or b is None:
        return False
    if a['dataset'] == b['dataset']:
        return True
    if a['nome'] != b['nome']:
        return False
    return not a['schema'] or not b['schema'] or a['schema'] == b['schema']


def normalizarContexto(contexto):
    """O `versionamento.contexto` do pacote, lido: {repo_id, datasets: [{schema, nome,
    dataset}], editaveis: [{...}], area_edicao, margem_m}; None sem contexto (SAP anterior à
    3.68.0) ou sem o repositório do lote."""
    if not isinstance(contexto, dict) or not contexto.get('repo_id'):
        return None
    datasets = [e for e in (entradaDeClasse(i) for i in contexto.get('datasets') or []) if e]
    editaveis = [e for e in (entradaDeClasse(i) for i in contexto.get('editaveis') or []) if e]
    return {
        'repo_id': str(contexto['repo_id']),
        'datasets': datasets,
        'editaveis': editaveis,
        'area_edicao': contexto.get('area_edicao'),
        'margem_m': contexto.get('margem_m'),
    }


def classesLiberaveis(contexto, liberadas=()):
    """As classes do contexto que a atividade não edita e que ainda não foram liberadas: o que
    "Liberar camada" oferece, em ordem de nome."""
    if not contexto:
        return []
    fora = [d for d in contexto['datasets']
            if not any(mesmaClasse(d, e) for e in contexto['editaveis'])
            and not any(mesmaClasse(d, l) for l in liberadas or [])]
    return sorted(fora, key=lambda d: (d['nome'], d['schema']))


def classesDasExcecoes(resposta):
    """As classes das exceções de escopo de uma resposta do SAP: a lista em `dados`, ou em
    `dados.excecoes`; cada item é o registro ({classe, justificativa, ...}) ou o texto."""
    if isinstance(resposta, dict):
        resposta = resposta.get('excecoes')
    classes = []
    for item in resposta or []:
        classe = item.get('classe') if isinstance(item, dict) else item
        entrada = entradaDeClasse(classe)
        if entrada and not any(mesmaClasse(entrada, c) for c in classes):
            classes.append(entrada)
    return classes


# A área de edição -----------------------------------------------------------------

def _srid_do_geojson(geojson):
    try:
        nome = str(((geojson.get('crs') or {}).get('properties') or {}).get('name') or '')
    except AttributeError:
        return None
    digitos = ''.join(ch for ch in nome.split(':')[-1] if ch.isdigit())
    return int(digitos) if digitos else None


def _geometria_de_geojson(geojson):
    """QgsGeometry de um GeoJSON (geometria, Feature ou FeatureCollection), ou None."""
    from osgeo import ogr
    if isinstance(geojson, str):
        try:
            geojson = json.loads(geojson)
        except ValueError:
            return None
    if not isinstance(geojson, dict):
        return None
    tipo = geojson.get('type')
    if tipo == 'Feature':
        return _geometria_de_geojson(geojson.get('geometry'))
    if tipo == 'FeatureCollection':
        partes = [g for g in (_geometria_de_geojson(f) for f in geojson.get('features') or []) if g is not None]
        return QgsGeometry.unaryUnion(partes) if partes else None
    sem_crs = {k: v for k, v in geojson.items() if k != 'crs'}
    ogrGeometry = ogr.CreateGeometryFromJson(json.dumps(sem_crs))
    if ogrGeometry is None:
        return None
    geometria = QgsGeometry.fromWkt(ogrGeometry.ExportToWkt())
    return None if geometria is None or geometria.isNull() or geometria.isEmpty() else geometria


def geometriaDaArea(area, ewktReserva=None):
    """(QgsGeometry, QgsCoordinateReferenceSystem) da área de edição: o GeoJSON do pacote
    (`area_edicao`, com o SRID do `crs` dele ou 4674) ou, sem ele, o EWKT da unidade de
    trabalho (`ewktReserva`, 'SRID=n;WKT'). (None, None) quando nenhum se lê."""
    geometria = None; srid = None
    if isinstance(area, str) and area.strip().upper().startswith('SRID='):
        ewktReserva, area = area, None
    if area:
        try:
            geometria = _geometria_de_geojson(area)
        except Exception as error:
            _log('A área de edição do contexto não se leu ({0}).'.format(error))
            geometria = None
        srid = _srid_do_geojson(area if isinstance(area, dict) else {}) if geometria is not None else None
    if geometria is None and ewktReserva:
        texto = str(ewktReserva)
        if ';' in texto and texto.upper().startswith('SRID='):
            cabeca, wkt = texto.split(';', 1)
            digitos = ''.join(ch for ch in cabeca if ch.isdigit())
            srid = int(digitos) if digitos else None
        else:
            wkt = texto
        geometria = QgsGeometry.fromWkt(wkt)
        if geometria is None or geometria.isNull() or geometria.isEmpty():
            geometria = None
    if geometria is None:
        return None, None
    return geometria, QgsCoordinateReferenceSystem('EPSG:{0}'.format(srid or SRID_PADRAO))


def filtroForaDaArea(layer, geometria, crs):
    """A expressão do filtro da camada de contexto de uma classe editável: só as feições que
    NÃO tocam a área de edição (as que tocam estão no clone da atividade, na camada
    editável). A área vai no SRC da camada. '' sem área."""
    if geometria is None:
        return ''
    area = QgsGeometry(geometria)
    try:
        destino = layer.crs()
        if crs is not None and crs.isValid() and destino.isValid() and crs != destino:
            area.transform(QgsCoordinateTransform(crs, destino, QgsProject.instance()))
    except Exception as error:
        _log('A área de edição não passou ao SRC da camada {0} ({1}); o filtro usa a área como veio.'.format(
            layer.name(), error))
    return "NOT intersects($geometry, geom_from_wkt('{0}'))".format(area.asWkt())


def aplicarFiltroDaArea(layer, geometria, crs):
    """Põe na camada de contexto o filtro que esconde as feições da área de edição. True
    quando o provedor aceitou o filtro (ou não há área a filtrar)."""
    expressao = filtroForaDaArea(layer, geometria, crs)
    if not expressao:
        return True
    if layer.subsetString() == expressao:
        return True
    return camadas.aplicarFiltro(layer, expressao)


# As camadas de contexto -------------------------------------------------------------

def dadosDoContexto(layer):
    """{repo_id, dataset, schema, nome} de uma camada de contexto, ou None."""
    try:
        valor = layer.customProperty(PROPRIEDADE)
    except (AttributeError, RuntimeError):
        return None
    if not valor:
        return None
    try:
        dados = json.loads(valor) if isinstance(valor, str) else dict(valor)
    except (ValueError, TypeError):
        return None
    return dados if isinstance(dados, dict) and dados.get('dataset') else None


def ehContexto(layer):
    return dadosDoContexto(layer) is not None


def camadasDoContexto(repo=None):
    """As camadas de contexto do projeto (do repositório `repo`, quando dado)."""
    saida = []
    for layer in QgsProject.instance().mapLayers().values():
        if not isinstance(layer, QgsVectorLayer):
            continue
        dados = dadosDoContexto(layer)
        if dados is None or (repo is not None and str(dados.get('repo_id')) != str(repo)):
            continue
        saida.append(layer)
    return saida


def camadaDoContexto(entrada, repo=None):
    """A camada de contexto aberta da classe `entrada`, ou None."""
    for layer in camadasDoContexto(repo):
        if mesmaClasse(dadosDoContexto(layer), entrada):
            return layer
    return None


def abrirContexto(serviceBase, contexto, editaveis, geometria, crs):
    """Abre as classes do contexto que ainda não estão no projeto, somente leitura, pelo
    clone do lote; a camada de classe editável (`editaveis`) ganha o filtro da área de
    edição, e a já aberta também (a classe liberada depois). Devolve {'abertas': [ids],
    'faltaram': [(nome, motivo)], 'filtradas': [nomes], 'sem_filtro': [nomes]}."""
    relato = {'abertas': [], 'faltaram': [], 'filtradas': [], 'sem_filtro': []}
    if not contexto:
        return relato
    repo = contexto['repo_id']
    aAbrir = [d for d in contexto['datasets'] if camadaDoContexto(d, repo) is None]
    if aAbrir:
        versionamento = {'repo_id': repo, 'datasets': [dict(d) for d in aAbrir]}
        ids, faltaram = camadas.abrirCamadas(
            serviceBase, versionamento, [{'schema': d['schema'], 'nome': d['nome']} for d in aAbrir], somenteLeitura=True
        )
        relato['faltaram'] = list(faltaram)
        projeto = QgsProject.instance()
        for layerId in ids:
            layer = projeto.mapLayer(layerId)
            if layer is None:
                continue
            schema, nome = camadas.tabelaDaCamada(layer)
            entrada = next((d for d in aAbrir if d['nome'] == nome and (not schema or d['schema'] in ('', schema))), None)
            if entrada is None:
                continue
            layer.setCustomProperty(PROPRIEDADE, json.dumps(dict(entrada, repo_id=repo)))
            layer.setName(entrada['nome'] + SUFIXO)
            relato['abertas'].append(layerId)
    for layer in camadasDoContexto(repo):
        dados = dadosDoContexto(layer)
        if not any(mesmaClasse(dados, e) for e in editaveis or []):
            continue
        if aplicarFiltroDaArea(layer, geometria, crs):
            relato['filtradas'].append(layer.name())
        else:
            relato['sem_filtro'].append(layer.name())
    return relato


def ligarSnapping(camadasDeContexto, outras=()):
    """O snapping do projeto passa a valer nas camadas de contexto. Com o snapping em todas
    as camadas e ligado, nada muda (elas já entram). Senão, o snapping se liga, na
    configuração avançada, com a tolerância e o tipo que o projeto já tinha, nas camadas de
    contexto e em `outras` (as da atividade, para o modo "só a camada ativa" não as perder).
    True quando configurou (ou já valia)."""
    camadasDeContexto = [l for l in camadasDeContexto or [] if l is not None]
    if not camadasDeContexto:
        return True
    try:
        projeto = QgsProject.instance()
        config = QgsSnappingConfig(projeto.snappingConfig())
        if config.enabled() and config.mode() == Qgis.SnappingMode.AllLayers:
            return True
        try:
            tipos = config.typeFlag()
        except AttributeError:
            tipos = Qgis.SnappingType.Vertex | Qgis.SnappingType.Segment
        if not tipos:
            tipos = Qgis.SnappingType.Vertex | Qgis.SnappingType.Segment
        tolerancia = config.tolerance() or 12
        unidade = config.units()
        if config.mode() != Qgis.SnappingMode.AdvancedConfiguration:
            alvo = list(outras or []) + camadasDeContexto
        else:
            alvo = camadasDeContexto
        config.setEnabled(True)
        config.setMode(Qgis.SnappingMode.AdvancedConfiguration)
        for layer in alvo:
            if layer is None:
                continue
            config.setIndividualLayerSettings(
                layer, QgsSnappingConfig.IndividualLayerSettings(True, tipos, tolerancia, unidade)
            )
        projeto.setSnappingConfig(config)
        return True
    except Exception as error:
        _log('Snapping nas camadas de contexto não configurado: {0}'.format(error))
        return False


def snappingLigado(layer):
    """O snapping do projeto vale na camada (ligado, e em todas as camadas ou nela)."""
    config = QgsProject.instance().snappingConfig()
    if not config.enabled():
        return False
    if config.mode() == Qgis.SnappingMode.AllLayers:
        return True
    if config.mode() != Qgis.SnappingMode.AdvancedConfiguration:
        return False
    return bool(config.individualLayerSettings(layer).enabled())


def ehSomenteLeitura(layer):
    """A camada do provedor aberta somente leitura pelo endereço (`somente_leitura=1`)."""
    try:
        return bool(versioning.parse_uri(layer.source()).get('read_only'))
    except (ValueError, RuntimeError):
        return False
