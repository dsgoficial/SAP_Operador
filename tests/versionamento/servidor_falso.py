"""Servidor FALSO do SAP 3.0 com o repasse do versionamento, para as provas do plugin.

Ferramenta de conflito (obra F1 a F4, contrato de 2026-12-03): os itens levam
`ours_meta`/`theirs_meta` e `review`; a sessão guarda a posição (`cursor`);
o resolve aceita `choice: "both"` na inclusão concorrente (com `renumbered`
e o lado renumerado em `renumbered.side`, como o `both_renumbers` do item, pela
capacidade `resolve_both_side`; as identidades de `ambas_fora` respondem 409
`selection`, as duas inclusões fora da seleção do destino) e recusa as identidades de `recusar_resolve`; `GET .../decisions`; as rotas do
SAP `atividade/:id/previa_conflitos`, `divergencia`, `sessao/decisoes`,
`sessao/cursor`, `sessao/itens/:classe/:dsg_id/revisao`, `lote/:id/presenca` e
`divergencia/feicoes` (o que mudou no lote ao redor, contrato da obra da tela de
conflito de 2026-12-11: `mudou_ao_redor` é a resposta, ou 404/409/503)
(rota ausente: 404, como o servidor anterior); e o recibo do salvamento
`GET /repos/{repo}/saves/{request_id}` com a capability `save_receipt_read`.

O desfazer nomeado (decisão do chefe de 2026-12-05, capability `undo_target`),
como `save.rs`: `GET /saves` traz `undoable`, a revisão do último salvamento; o
`POST /undo` com `revision` já desfeita responde o recibo do primeiro
(`replayed`, nada desfeito de novo), e com outra que não a última, 409
`undo_target_moved`. `perder_resposta_desfazer` faz o próximo desfazer ser
gravado e a conexão cair sem resposta (o QGIS vê o servidor inacessível).

Teto de uma geometria (decisão do chefe de 2026-12-05), ligado por cenário:
`limites` e `capacidades_extra` entram no `/info`; `orcamento_pagina` monta as
páginas como o serviço (a feição acima do orçamento vai sozinha); o salvamento
aceita `geometry_wkb` e recusa com 413 o corpo acima de `limits.body_bytes`;
`falhar_leitura` responde 500 à leitura das classes listadas; e
`GET .../sessions/{sid}/items/{classe}/{id}/geometry?side=` responde a
geometria adiada de `geometrias_item` em WKB base64.

Uma parte por feição (decisão do chefe da DGEO de 2026-12-16), ligada por cenário:
com `uma_parte`, o salvamento e o `lineage/split` recusam a geometria de mais de uma
parte com 409 `multipart_not_allowed` e a violação de mesmo código (classe,
identidade, campo e partes), como o motor num modelo com `single_part`; o documento do
modelo diz `single_part: true`, a não ser com `uma_parte_no_documento` False (o
serviço recusa sem o cliente saber da regra, para a prova da mensagem).

Responde, só em memória e só no endereço de loopback que o sistema escolher,
às rotas que o SAP Operador usa numa atividade versionada (tipo 4) e no
pacote de um servidor antigo, do tipo 2 (modo `recusa`), que o plugin recusa: login, `distribuicao/verifica`, `distribuicao/finaliza` (409 com
`sessao_id` enquanto houver conflito), microcontrole, e o repasse
`/api/versionamento/servico/*` com as rotas do serviço (info, datasets, model,
extent, features em JSON e na página binária DSGP/1, salvamento com recusa por
campo, status, undo, history, lineage, split e fuse com a recusa do motivo
ausente ou em branco, sessões, resolve com a recusa da justificativa em
branco, 409 como o serviço).

A página DSGP/1 é montada por `encode_page`, conferida pelo decodificador do
próprio plugin (`modules/versionamento/feature_page.py`) em `checar_codificador`.

Suposições do contrato que este servidor encena (contrato-sap.md):
- o 409 do `finaliza` vem no envelope do SAP: `{message, dados: {sessao_id, repo_id, conflitos}}`,
  com `repo_id` onde a sessão mora: o PAI no merge, o próprio clone no pull
  (`server/src/versionamento/ciclo_atividade.js`); o servidor só responde a
  sessão nesse repositório, e o repasse deixa o operador ler e resolver nela;
- o SAP põe `X-Dsg-Actor`; o plugin não manda `actor` no corpo.
"""
import base64
import copy
import hashlib
import json
import struct
import threading
import uuid
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import parse_qs,urlsplit

MEDIA_TYPE='application/vnd.dsg.features.v1'
TYPES={'Point':1,'LineString':2,'Polygon':3,'MultiPoint':4,'MultiLineString':5,'MultiPolygon':6}
REQUIRED=['batch_write','children','discard','extent','features_bbox','features_ids','merge_closes_clone',
          'save_request_id','shallow_clone','undo_last_save','undo_target','uuid_identity','error_codes']
SERVICE='/api/versionamento/servico'
USER='operador.teste'


# DSGP/1 ---------------------------------------------------------------------------

def _rings(geometry):
    """[[ring de pontos] por parte] e o código do tipo."""
    kind=geometry['type']; c=geometry['coordinates']
    if kind=='Point': return [[[c]]]
    if kind=='LineString': return [[c]]
    if kind=='Polygon': return [c]
    if kind=='MultiPoint': return [[[p]] for p in c]
    if kind=='MultiLineString': return [[line] for line in c]
    if kind=='MultiPolygon': return c
    raise ValueError(kind)


def encode_page(spec,features,generation,next_cursor):
    """Página DSGP/1 (codificação f64, sem geometria de mapa) de `features`."""
    names=[f['name'] for f in spec['fields']]
    attributes={'ids':[f['id'] for f in features],'columns':{n:[f['properties'].get(n) for f in features] for n in names}}
    coordinates=[];rings=[0];parts=[0];offsets=[0];dims=3 if spec.get('z') else 2
    for feature in features:
        geometry=feature.get('geometry')
        if geometry:
            for part in _rings(geometry):
                for ring in part:
                    for point in ring: coordinates.extend(float(v) for v in point[:dims])
                    rings.append(len(coordinates)//dims)
                parts.append(len(rings)-1)
        offsets.append(len(parts)-1)
    sections=[json.dumps(attributes,ensure_ascii=False).encode('utf-8'),
              struct.pack('<'+str(len(coordinates))+'d',*coordinates),
              struct.pack('<'+str(len(rings))+'I',*rings),struct.pack('<'+str(len(parts))+'I',*parts),
              struct.pack('<'+str(len(offsets))+'I',*offsets)]
    body=b'';places=[]
    for index,data in enumerate(sections):
        body+=b'\0'*(-len(body)%8)
        places.append([len(body),len(data)]); body+=data
    head={'version':1,'count':len(features),'generation':generation,'dataset':spec['name'],'next':next_cursor,
          'schema':hashlib.sha256(json.dumps(spec,sort_keys=True).encode()).hexdigest(),'attributes':places[0],
          'source':{'type':TYPES.get(spec.get('geometry_type'),0),'dimensions':dims,'srid':int(spec.get('srid') or 4326),
                    'encoding':'f64','coordinates':places[1],'rings':places[2],'parts':places[3],'features':places[4]},'map':None}
    text=json.dumps(head,separators=(',',':')).encode('utf-8'); text+=b' '*(-len(text)%8)
    return b'DSGP'+struct.pack('<I',len(text))+text+body


WKB_TYPES={1:'Point',2:'LineString',3:'Polygon',4:'MultiPoint',5:'MultiLineString',6:'MultiPolygon'}


def wkb_de(geometry):
    """WKB ISO 2D (little endian) de uma geometria GeoJSON."""
    kind=geometry['type']; c=geometry['coordinates']
    def points(seq): return struct.pack('<I',len(seq))+b''.join(struct.pack('<2d',*p[:2]) for p in seq)
    def body(kind,c):
        if kind=='Point': return struct.pack('<2d',*c[:2])
        if kind=='LineString': return points(c)
        if kind=='Polygon': return struct.pack('<I',len(c))+b''.join(points(r) for r in c)
        simple=kind[5:]
        return struct.pack('<I',len(c))+b''.join(struct.pack('<BI',1,TYPES[simple])+body(simple,p) for p in c)
    return struct.pack('<BI',1,TYPES[kind])+body(kind,c)


def geojson_de_wkb(data):
    """A geometria GeoJSON de um WKB ISO 2D (little endian), como o serviço guarda."""
    at=[0]
    def take(fmt):
        values=struct.unpack_from(fmt,data,at[0]); at[0]+=struct.calcsize(fmt); return values
    def points():
        n,=take('<I'); flat=take('<'+str(2*n)+'d')
        return [[flat[i],flat[i+1]] for i in range(0,2*n,2)]
    def geometry():
        order,code=take('<BI')
        if order!=1 or code not in WKB_TYPES: raise ValueError('WKB fora do que o servidor falso lê')
        kind=WKB_TYPES[code]
        if kind=='Point': return kind,list(take('<2d'))
        if kind=='LineString': return kind,points()
        if kind=='Polygon':
            n,=take('<I'); return kind,[points() for _ in range(n)]
        n,=take('<I'); return kind,[geometry()[1] for _ in range(n)]
    kind,coordinates=geometry()
    if at[0]!=len(data): raise ValueError('WKB com bytes a mais')
    return {'type':kind,'coordinates':coordinates}


def vertices(geometry):
    return sum(len(ring) for part in _rings(geometry) for ring in part) if geometry else 0


def _bounds(geometry):
    points=[p for part in _rings(geometry) for ring in part for p in ring]
    return min(p[0] for p in points),min(p[1] for p in points),max(p[0] for p in points),max(p[1] for p in points)


# Dados de teste -------------------------------------------------------------------

def square(x,y,size=0.01):
    return {'type':'Polygon','coordinates':[[[x,y],[x+size,y],[x+size,y+size],[x,y+size],[x,y]]]}


def _id():
    return str(uuid.uuid4())


def composicao_sap(dataset,feature_id,nome=None,operacao='alteracao',campos_meus=(),campos_do_lote=(),
                   metodo_geometria=None,bbox=None):
    """Um item de `compostas` EXATAMENTE como `trilha.composicao` do controle_acervo
    (server/src/versionamento/trilha.js) o monta: `rotulo` é o nome ou "<tabela> <id curto>",
    `operacao` 'inclusao', 'alteracao' ou 'exclusao' sem acento, a geometria nos campos como
    'geometria', o método em `metodo_geometria` (nulo fora do método) e a `bbox`
    [xmin, ymin, xmax, ymax] na coordenada da classe (nula sem geometria)."""
    rotulo=nome or (str(dataset).split('.')[-1]+' '+str(feature_id)[:8]).strip()
    return {'dataset':dataset,'feature_id':feature_id,'rotulo':rotulo,'operacao':operacao,
            'campos_meus':list(campos_meus),'campos_do_lote':list(campos_do_lote),
            'metodo_geometria':metodo_geometria,'bbox':list(bbox) if bbox else None}


def contagens_sap(inseridas=0,alteradas=0,excluidas=0,compostas=0,conflitos=0,parcial=False):
    """As `contagens` da colheita do SAP (`trilha.colher`), com o `parcial`."""
    return {'inseridas':inseridas,'alteradas':alteradas,'excluidas':excluidas,'compostas':compostas,
            'conflitos':conflitos,'parcial':parcial}


class Estado:
    """Repositórios, feições, sessões e o registro de tudo que chegou."""

    def __init__(self,modo='versionado'):
        self.modo=modo
        self.token='tok-'+uuid.uuid4().hex
        self.lock=threading.RLock()
        self.pedidos=[]
        self.lote=_id(); self.atividade=_id(); self.sessao='sessao-'+uuid.uuid4().hex[:8]
        # Onde a sessão do conflito mora, como o SAP diz no `repo_id` do 409
        # (ciclo_atividade.js): o pai no merge, o próprio clone no pull.
        self.sessao_repo=self.lote
        self.generation=10
        self.specs={
            'cobter_massa_dagua_a':{'name':'cobter_massa_dagua_a','geometry_type':'Polygon','srid':4674,'z':False,'fields':[
                {'name':'nome','kind':'text','nullable':True},{'name':'tipo_massa_dagua','kind':'integer','nullable':True},
                {'name':'subfase_id','kind':'integer','nullable':True}]},
            'aux_revisao_p':{'name':'aux_revisao_p','geometry_type':'Point','srid':4674,'z':False,'fields':[
                {'name':'descricao','kind':'text','nullable':True},{'name':'subfase_id','kind':'integer','nullable':True},
                {'name':'situacao_correcao','kind':'integer','nullable':True},{'name':'justificativa','kind':'text','nullable':True}]},
            # A grade de revisão do versionado mora no clone da atividade (a
            # camada está na subfase): a ferramenta de revisão a abre pelo
            # provedor e grava nela a grade nova.
            'aux_grid_revisao_a':{'name':'aux_grid_revisao_a','geometry_type':'Polygon','srid':4674,'z':False,'fields':[
                {'name':'rank','kind':'integer','nullable':True},{'name':'visited','kind':'boolean','nullable':True},
                {'name':'atividade_id','kind':'integer','nullable':True},{'name':'unidade_trabalho_id','kind':'integer','nullable':True},
                {'name':'etapa_id','kind':'integer','nullable':True}]},
        }
        # Recusa a gravação na grade de revisão (permissão da etapa), para a
        # prova da recusa mostrada ao operador.
        self.recusar_grade=False
        self.f1=_id(); self.f2=_id(); self.f3=_id(); self.p1=_id(); self.p2=_id()
        self.features={
            'cobter_massa_dagua_a':{
                self.f1:{'id':self.f1,'properties':{'nome':'Lago A','tipo_massa_dagua':1,'subfase_id':7},'geometry':square(-51.0,-30.0)},
                self.f2:{'id':self.f2,'properties':{'nome':'Lago B','tipo_massa_dagua':None,'subfase_id':7},'geometry':square(-50.98,-30.0)},
                self.f3:{'id':self.f3,'properties':{'nome':'Lago C','tipo_massa_dagua':2,'subfase_id':7},'geometry':square(-50.96,-30.0)}},
            'aux_revisao_p':{
                self.p1:{'id':self.p1,'properties':{'descricao':'da subfase','subfase_id':7,'situacao_correcao':None,'justificativa':None},
                         'geometry':{'type':'Point','coordinates':[-50.99,-29.995]}},
                self.p2:{'id':self.p2,'properties':{'descricao':'de outra subfase','subfase_id':8,'situacao_correcao':None,'justificativa':None},
                         'geometry':{'type':'Point','coordinates':[-50.97,-29.995]}}},
            'aux_grid_revisao_a':{},
        }
        self.saves=[]; self.history=[]; self.lineage={}
        # O desfazer nomeado: a resposta de cada desfazer feito, pela revisão desfeita.
        self.desfeitos={}; self.perder_resposta_desfazer=False; self.desfazeres=[]
        base={'id':self.f1,'properties':{'nome':'Lago A','tipo_massa_dagua':1,'subfase_id':7},'geometry':square(-51.0,-30.0)}
        self.items=[{'dataset':'cobter_massa_dagua_a','feature_id':self.f1,'status':'conflict',
                     'conflicts':[{'field':'nome','reason':'concurrent_update:nome','kind':'concurrent_update'}],'base':base,
                     'ours':dict(copy.deepcopy(base),properties=dict(base['properties'],nome='Lago A do lote')),
                     'theirs':dict(copy.deepcopy(base),properties=dict(base['properties'],nome='Lago A da atividade')),'result':None}]
        self.decisoes=[]; self.resolucoes_recusadas=[]; self.linhagens_recusadas=[]; self.finalizacoes=[]; self.microcontrole=[]
        # Ajuste do pacote antes de responder (variantes de tipo e de campos).
        self.ajuste=None
        # "Atualizar com o lote" (POST /api/versionamento/atividade/:id/atualizar,
        # ciclo_atividade.js `atualizar`): cada pedido fica em `atualizacoes`; com
        # item em conflito e a sessão no clone, 409 como o `finaliza`; sem, o pull
        # aplica `pull_mudancas` ({dataset: {id: feição}}) e sobe a geração.
        self.atualizacoes=[]; self.pull_mudancas={}
        # A sessão com conflito que o SAP guarda no repositório da atividade, lida
        # por GET /api/versionamento/atividade/:id/sessao (rota pedida ao S1);
        # `rota_sessao` False responde 404, como o servidor sem a rota.
        self.sessao_guardada=None; self.rota_sessao=True
        # Idempotência do salvamento (save.rs `replay`): request_id -> (resumo, resposta).
        self.pedidos_salvamento={}
        # Ferramenta de conflito (obra F1 a F4, contrato de 2026-12-03) ------------------
        # Posição na fila (`PUT .../sessions/{sid}/cursor`, devolvida no GET da sessão),
        # cada PUT em `cursores`; revisões em `revisoes` (o `review` fica no item).
        self.cursor=None; self.cursores=[]; self.revisoes=[]; self.renumeradas={}
        # "Ficar com as duas" (choice 'both'): False responde 400, como o serviço sem ele.
        self.aceita_ambas=True
        # O lado que ele renumera (contrato seção 14, decisão de 2026-12-06): o item
        # guarda `both_renumbers` na orientação do merge ('theirs' por regra) e a
        # resposta leva `renumbered.side`; no pull os dois se invertem, como os lados.
        # `ambas_fora`: as identidades cujas duas inclusões estão fora da seleção (409
        # `selection`, nada gravado); `sem_lado`: o serviço anterior, sem a chave nem o side.
        self.ambas_fora=set(); self.sem_lado=False
        # Identidades cujo resolve o serviço recusa (409), para a parada no lote.
        self.recusar_resolve=set()
        # Rotas do SAP sob /api/versionamento: None (ou False) responde 404, como o servidor anterior.
        self.previa=None; self.divergencia=None; self.presenca=None; self.rotas_sessao_sap=True
        # O lote da atividade no pacote (`atividade.lote_id`), que a presença no lote usa;
        # None tira a chave do pacote.
        self.lote_id=12
        self.divergencias_pedidas=0; self.previas_pedidas=0; self.itens_sap=0
        # "Mudou no lote ao redor" (`GET .../atividade/:id/divergencia/feicoes`): a resposta
        # (`dados`), ou o status de erro (404 sem clone vivo, 409 clone sem pai, 503 serviço
        # fora); None responde 404 de rota ausente. Cada pedido fica com a consulta.
        self.mudou_ao_redor=None; self.feicoes_pedidas=[]
        # As composições automáticas no sucesso do `atualizar` (topo de `dados`) e do
        # `finaliza` (no topo de `dados` e em `dados.versionamento`), como o SAP 3.59.0 as
        # manda: `compostas` [composicao_sap(...)], `compostas_truncado` e `contagens`
        # [contagens_sap(...)]; None as tira, como o SAP anterior.
        self.compostas=None; self.contagens=None
        # Recibo do salvamento (`GET /repos/{repo}/saves/{request_id}`, capability
        # `save_receipt_read`): `com_recibo` declara a capability; `so_recibo` faz a
        # lista de salvamentos e a leitura por identidade falharem (503): com a geração
        # já mudada por outro salvamento, só o recibo responde. `recibo_em` é o `at`
        # da revisão no recibo.
        self.com_recibo=False; self.so_recibo=False; self.recibo_em='2026-12-03T17:42:00Z'
        # As capabilities da ferramenta de conflito no /info (serviço 3.56.0); False é o serviço anterior.
        self.capacidades_conflito=True
        # Teto de uma geometria (2026-12-05): limites e capabilities a mais no /info;
        # o orçamento da página em bytes (None: só a contagem, como antes); as
        # classes cuja leitura falha (500); as geometrias adiadas dos itens,
        # {(classe, id): {lado: GeoJSON}}; e o tamanho de cada corpo recebido.
        self.limites={}; self.capacidades_extra=[]; self.orcamento_pagina=None
        # Uma parte por feição (2026-12-16): ver o cabeçalho.
        self.uma_parte=False; self.uma_parte_no_documento=True
        self.falhar_leitura=set(); self.geometrias_item={}
        # Metadado de qualidade (obra de 2026-12-12, contrato seção 6 e Desvios): os
        # gestos recebidos (POST /api/qualidade/gesto e /gestos), o estado de qualidade
        # por (classe, geocódigo) e `qualidade_ausente` (True responde 404 de rota, como
        # o SAP anterior à 3.62.0).
        self.gestos=[]; self.estados_qualidade={}; self.qualidade_ausente=False; self.reclassificacoes=[]
        # A revisão do modelo (obra "o motor de versionamento versiona o modelo", fase 1,
        # contrato da obra, seções 5.4 e 6.3): a do clone da atividade, a do lote e a da
        # base. `modelo_servidor` False é o serviço e o SAP anteriores (sem as chaves no
        # `status` e no `model`, e 404 na rota da base). O `atualizar` e o `finaliza` sobem
        # o clone atrasado à revisão do lote antes do pull e da integração (resposta P1) e
        # dizem de qual para qual em `dados.modelo`; com `perdas_modelo` (lista de perdas),
        # respondem 409 `modelo_com_perda` até o pedido trazer `aceitar_perda` (cada aceite
        # fica em `aceites`). Na integração (`papel` 'integracao') o `finaliza` com o lote
        # atrás da base recusa 409 `modelo_atrasado`. `recusa_modelo` força a recusa do
        # serviço no `atualizar` (409 `recusa_versionamento` com `dados.codigo_servico`).
        self.modelo_servidor=True; self.rev_clone=1; self.rev_lote=1; self.rev_base=1
        self.rotulos={1:'EDGV Topo 2.0 0.20.0',2:'EDGV Topo 2.0 0.21.0',3:'EDGV Topo 2.0 0.22.0'}
        self.mudancas_modelo=[{'kind':'value_added','class':'cobter_massa_dagua_a','field':'tipo_massa_dagua','destructive':False,'step':None},
                              {'kind':'value_added','class':'cobter_massa_dagua_a','field':'tipo_massa_dagua','destructive':False,'step':None},
                              {'kind':'label_changed','class':'cobter_massa_dagua_a','field':'tipo_massa_dagua','destructive':False,'step':None}]
        self.perdas_modelo=None; self.aceites=[]; self.recusa_modelo=None; self.dado_producao_id=4
        # Fase 3 (roteiro declarado): `perdas_na_aplicacao` é a medida que a aplicação acha
        # depois do aceite (a recusa se repete uma vez com ela); `passos_modelo` vai em
        # `steps` do relatório; `atualizacao_seq` numera as linhas da trilha (a recusada e a
        # aplicada, cada uma com o seu id, como `versionamento.atualizacao_modelo`);
        # `recusa_detalhe` troca o detalhe da `recusa_modelo` (o `result` da tarefa);
        # `campos_estritos` faz o salvamento recusar campo a mais ou a menos, como o codec
        # do motor (`state.rs`, `field_unknown` e `field_missing`).
        self.perdas_na_aplicacao=None; self.forma_perda=None; self.perda_da_base_aceita=None; self.avisos_regra=None; self.passos_modelo=[]; self.atualizacao_seq=76; self.recusa_detalhe=None
        self.campos_estritos=False
        # Fase 4 (classe e geometria): `identidade_modelo` é a medida de identidade do 409
        # e do relatório ({reclassificadas, sem_destino} na forma do SAP pedida nos Desvios),
        # que pede o aceite mesmo sem valor perdido; `classes_destino` vai em `dados.modelo`;
        # `salvamentos_recusados` guarda o salvamento que chegou numa classe que não existe.
        self.identidade_modelo=None; self.classes_destino=None; self.salvamentos_recusados=[]
        # O pacote segue o que o SAP renomeia (`pacote_renomes`, nas camadas e nos estilos)
        # e tira (`pacote_fora`); `estilos_extra` são os estilos das classes de destino.
        self.pacote_renomes={}; self.pacote_fora=set(); self.estilos_extra=[]
        # `classes_retiradas` e `o_que_fazer` vão no `versionamento` do pacote (SAP 3.66.0).
        self.classes_retiradas=[]; self.o_que_fazer=None
        # Fase 2 (atributo e classe acrescentados): o documento do modelo muda com a
        # revisão (`digest_modelo`, os domínios e as regras de campo acrescentados) e a
        # subida do clone (`subir_modelo`) roda `ao_subir`, que acrescenta o campo ou a
        # classe como o motor: a tabela ganha a coluna, as linhas existentes recebem o
        # valor inicial (a projeção) e a geração sobe. `camadas_extra` entra nas camadas
        # do pacote, como o gerente põe a classe nova na subfase.
        self.digest_modelo='d'*64; self.dominios_extra={}; self.regras_extra={}; self.ao_subir=None; self.camadas_extra=[]
        # P12 (a classe nova chega à atividade em curso): `ao_atualizar` roda uma vez no
        # `atualizar` depois da subida, como a ampliação do clone (`clone_extend`), e o
        # que devolver entra em `dados` da resposta (as chaves do SAP para a classe).
        self.ao_atualizar=None
        # `ao_finalizar` roda uma vez no `finaliza` que conclui, e o que devolver entra em
        # `dados.versionamento` (a ampliação que esperou a integração em curso, P12).
        self.ao_finalizar=None
        # A sessão de merge da atividade aberta no lote (SAP 3.64.0, rodada 7 da SERVIDOR):
        # `merge_aberto` = {decidida, classes, avisos}; o `atualizar` não puxa, não sobe nem
        # amplia e responde 200 com `sessao_id` nulo e `sessao_aberta`, como
        # `respostaComMergeAberto` de `ciclo_atividade.js`. `recusa_frase` é a frase do SAP
        # na recusa `recusa_modelo` (a `open_session` da própria atividade).
        self.merge_aberto=None; self.recusa_frase=None
        # Linha de produção editável (SAP 3.67.0, 4.14.0): `sem_escrita` são as classes que
        # a permissão do clone deixou somente leitura (`clone_permissions_replace` do motor); o
        # salvamento nelas recusa com `permission`, como o motor, e fica em
        # `salvamentos_sem_permissao`. `dados_409` entra nos `dados` do 409 com sessão do
        # `atualizar` e do `finaliza` (o `permissoes` que o SAP manda junto).
        self.sem_escrita=set(); self.salvamentos_sem_permissao=[]; self.dados_409={}
        # O contexto e a exceção de escopo (SAP 3.68.0, 4.15.0). `contexto` entra no pacote como
        # `versionamento.contexto` (None: o SAP anterior, sem a chave); com ele, o clone do LOTE
        # responde à leitura do operador pelo repasse (datasets, model, status, extent,
        # features), com as classes e feições de `lote_specs` e `lote_features` (o nome é o do
        # serviço, `schema.nome`), e recusa a escrita com 403, como o SAP: o operador lê o clone
        # do lote e não grava nele (`escritas_no_lote`). `POST .../excecao_escopo` grava a exceção
        # em `excecoes` e amplia o clone da ATIVIDADE com a classe e as feições do lote que tocam
        # a UT (`clone_extend`); `recusar_excecao` = (status, codigo, frase) recusa;
        # `rota_excecao` False responde 404, como o SAP anterior. `excecao_adiada` = (status,
        # codigo, frase, com_excecao) grava a exceção e NÃO amplia o clone, e responde o erro,
        # como `excecao.registrar` quando a ampliação passa do teto (409 `operacao_em_andamento`)
        # ou falha (o erro com `dados.excecao`, `com_excecao`); a ampliação roda no `atualizar`
        # seguinte (`ao_atualizar`).
        self.contexto=None; self.lote_specs={}; self.lote_features={}; self.lote_generation=40
        self.escritas_no_lote=[]; self.excecoes=[]; self.excecoes_pedidas=[]; self.recusar_excecao=None
        self.rota_excecao=True; self.excecao_adiada=None
        self.ut_bbox=(-51.02,-30.02,-50.9,-29.95)

    # Campo e classe acrescentados (fase 2) ---------------------------------------------

    def _novo_digest(self):
        self.digest_modelo=hashlib.sha256(json.dumps([self.dominios_extra,self.regras_extra,sorted(self.specs)],
                                                     sort_keys=True).encode('utf-8')).hexdigest()

    def acrescentar_campo(self,dataset,campo,inicial,regra=None,posicao=None):
        """O campo novo na classe, com o valor inicial projetado nas feições existentes.
        `posicao` o põe no meio da lista do `/datasets` (o serviço não promete o fim)."""
        with self.lock:
            campos=self.specs[dataset]['fields']
            campos.insert(len(campos) if posicao is None else posicao,dict(campo))
            for feature in self.features[dataset].values():
                feature['properties'][campo['name']]=inicial
            if regra: self.regras_extra.setdefault(dataset,{})[campo['name']]=dict(regra)
            self.generation+=1; self._novo_digest()

    def acrescentar_valor(self,dominio,codigo,rotulo):
        """Valor novo de domínio (o documento do modelo muda, as tabelas não)."""
        with self.lock:
            self.dominios_extra.setdefault(dominio,[]).append({'code':codigo,'label':rotulo})
            self.generation+=1; self._novo_digest()

    def acrescentar_classe(self,spec,features=(),regras=None):
        """A classe nova no clone, com as feições dela."""
        with self.lock:
            self.specs[spec['name']]=copy.deepcopy(spec)
            self.features[spec['name']]={f['id']:copy.deepcopy(f) for f in features}
            if regras: self.regras_extra[spec['name']]=dict(regras)
            self.generation+=1; self._novo_digest()

    # A revisão do modelo (fase 1 da evolução do modelo) ------------------------------

    def subir_modelo(self,body,origem):
        """A subida do clone atrasado à revisão do lote: (status, corpo) da recusa, ou (None,
        `dados.modelo` ou None). Na integração o lote nunca sobe sozinho (decisão 3 do chefe):
        com o lote atrás da base, 409 `modelo_atrasado`."""
        if not self.modelo_servidor: return None,None
        integracao=getattr(self,'papel',None)=='integracao'
        de,para=(self.rev_lote,self.rev_base) if integracao else (self.rev_clone,self.rev_lote)
        if para<=de: return None,None
        if integracao:
            return 409,{'version':'3.63.0','success':False,'codigo':'modelo_atrasado',
                        'message':'O lote está em r'+str(de)+' e a base em r'+str(para)+': o gerente atualiza o modelo do lote.',
                        'dados':{'modelo_rev':de,'pai_modelo_rev':para}}
        aceite=(body or {}).get('aceitar_perda')
        if aceite and self.perdas_na_aplicacao is not None:
            # Fase 3 (regra 7: a perda se confere na aplicação): o clone mudou entre a medida
            # e o aceite, e a aplicação mede outra perda e recusa de novo, uma vez.
            medida_aceita={'total':len(self.perdas_modelo or []),
                           'nao_integradas':len([p for p in self.perdas_modelo or [] if p.get('unintegrated')])}
            self.perdas_modelo=self.perdas_na_aplicacao; self.perdas_na_aplicacao=None
            self.atualizacao_seq+=1
            return self._recusa_com_perda(medida_aceita)
        # A régua do motor na subida de clone: o aceite só da perda NÃO integrada (as perdas
        # com `unintegrated` falso são as dos valores que vieram da base, já aceitas lá).
        todas=list(self.perdas_modelo or [])
        proprias=[p for p in todas if p.get('unintegrated')]
        if (proprias or self.identidade_modelo) and not aceite:
            self.atualizacao_seq+=1
            return self._recusa_com_perda()
        if self.identidade_modelo and not proprias: self.aceites.append({'origem':origem,'aceitar_perda':copy.deepcopy(aceite)})
        if aceite and proprias: self.aceites.append({'origem':origem,'aceitar_perda':copy.deepcopy(aceite)})
        por_classe={}
        for perda in todas: por_classe[perda['class']]=por_classe.get(perda['class'],0)+1
        por_classe_propria={}
        for perda in proprias: por_classe_propria[perda['class']]=por_classe_propria.get(perda['class'],0)+1
        # O relatório 3.3 como o motor o devolve (fase 3): `by_class` conta TODAS as perdas
        # (`script.rs`, `measure`), `unintegrated` só as do clone, `sample` as linhas, e o
        # `accepted_loss` só se grava com perda não integrada (`upgrade_at`).
        relatorio={'from_rev':de,'to_rev':para,'phase':3 if todas else 1,'dry_run':False,
                   'changes':copy.deepcopy(self.mudancas_modelo),'steps':copy.deepcopy(self.passos_modelo),
                   'losses':{'total':len(todas),'unintegrated':len(proprias),'by_class':por_classe,
                             'unintegrated_by_class':por_classe_propria,
                             'sample':[dict(p) for p in sorted(todas,key=self._ordem_perda)][:50]},
                   # Rodada 3: `avisos_regra` na forma do Rust (`{rule, class, field, code, message}`).
                   'rules':{'out_of_model':[],'warnings':copy.deepcopy(self.avisos_regra or [])},
                   'accepted_loss':({'by':USER,'reason':str(aceite.get('motivo') or '').strip(),'at':'2026-12-13T05:10:00Z'}
                                    if aceite and proprias else None),'warnings':[]}
        self.rev_clone=para
        if callable(self.ao_subir):
            ao_subir=self.ao_subir; self.ao_subir=None; ao_subir(self)
        self.atualizacao_seq+=1
        # `perda.avisosDeRegra` do SAP: os nomes em português, o texto vira a mensagem.
        avisos=[{'regra':w.get('rule'),'classe':w.get('class'),'campo':w.get('field'),'codigo':w.get('code'),
                 'mensagem':w.get('message')} if isinstance(w,dict) else
                {'regra':None,'classe':None,'campo':None,'codigo':None,'mensagem':str(w)} for w in self.avisos_regra or []]
        resposta={'atualizacao_id':self.atualizacao_seq,'de':de,'para':para,'rotulo':self.rotulos.get(para),'relatorio':relatorio,
                  'avisos_de_regra':avisos}
        if self.classes_destino is not None: resposta['classes_destino']=copy.deepcopy(self.classes_destino)
        return None,resposta

    @staticmethod
    def _ordem_perda(p):
        return (p['class'],str(p.get('dsg_id')),p.get('step') or 0,p.get('field') or '')

    @staticmethod
    def _contar(perdas):
        por_classe={}
        for perda in perdas: por_classe[perda['class']]=por_classe.get(perda['class'],0)+1
        return [{'classe':c,'total':n} for c,n in sorted(por_classe.items())]

    def _recusa_com_perda(self,medida_aceita=None):
        """Como `modelo.recusaComPerda` do SAP. `forma_perda` '3.65.0' é a da entrega de
        2026-12-13 (achado 2 da revisão cruzada): por classe e na amostra a perda INTEIRA, no
        total só a não integrada. A forma da rodada 2 (o padrão): `total`, `perdas` e
        `amostra` só da perda não integrada do clone, e a já aceita na base à parte em
        `ja_aceita_na_base` (`perda_da_base_aceita` diz quem a aceitou na publicação). Com o
        aceite que não casou com a medida nova, a frase da perda que mudou e `medida_aceita`."""
        todas=list(self.perdas_modelo or [])
        proprias=[p for p in todas if p.get('unintegrated')]
        da_base=[p for p in todas if not p.get('unintegrated')]
        velha=self.forma_perda=='3.65.0'
        # A rodada 2 como `perda.daSubida` (a amostra do falso é inteira: a classe é exata).
        perdas=self._contar(todas if velha else proprias)
        total=len(proprias)
        amostra=[{'classe':p['class'],'geocodigo':p.get('dsg_id'),'passo':p.get('step'),'campo':p.get('field'),
                  'antes':p.get('before'),'depois':p.get('after'),'nao_integrada':bool(p.get('unintegrated'))}
                 for p in sorted(todas if velha else proprias,key=self._ordem_perda)][:50]
        if medida_aceita:
            mensagem=('A perda mudou desde a medida que se aceitou: eram '+str(medida_aceita['total'])+' valor(es) ('+
                      str(medida_aceita['nao_integradas'])+' não integrado[s]), e agora são '+str(len(todas))+' ('+str(total)+
                      ' não integrado[s]). Confira a perda nova e, se ela for aceitável, aceite de novo com o motivo. Nada foi alterado.')
        else:
            mensagem=('A atualização do modelo deste clone perde '+str(total)+' valor(es) de edição ainda não '
                      'integrada ('+', '.join(p['classe']+': '+str(p['total']) for p in perdas)+'). Confira a lista '
                      'e, se a perda for aceitável, repita o pedido com o motivo do aceite (aceitar_perda). Nada foi '
                      'alterado.')
        dados={'atualizacao_id':self.atualizacao_seq,'perdas':perdas,'total':total,'amostra':amostra}
        if not velha:
            dados['por_classe_parcial']=False
            dados['ja_aceita_na_base']={'total':len(da_base),'perdas':self._contar(da_base),
                                        'amostra':[dict(l,nao_integrada=False) for l in
                                                   [{'classe':p['class'],'geocodigo':p.get('dsg_id'),'passo':p.get('step'),
                                                     'campo':p.get('field'),'antes':p.get('before'),'depois':p.get('after')}
                                                    for p in sorted(da_base,key=self._ordem_perda)][:50]],'aceites':[dict({'modelo_rev':self.rev_lote,'rotulo':self.rotulos.get(self.rev_lote),
                                                                      'total':len(da_base)},**self.perda_da_base_aceita)]
                                        if da_base and self.perda_da_base_aceita else []}
        if medida_aceita: dados['medida_aceita']=medida_aceita
        if self.identidade_modelo:
            # A forma do SAP 3.66.0 (`identidade.contagem`, `versionamento/identidade.js`).
            dados['identidade']=copy.deepcopy(self.identidade_modelo)
            if not proprias:
                mensagem=('A atualização do modelo deste clone muda feições de classe ou as deixa sem destino. Confira e, '
                          'se for aceitável, repita o pedido com o motivo do aceite (aceitar_perda). Nada foi alterado.')
        if self.classes_destino is not None: dados['classes_destino']=copy.deepcopy(self.classes_destino)
        elif self.passos_modelo:
            # SAP 3.66.0 (`identidade.classesDestino`): o destino de cada classe, dos passos.
            acoes={'rename_class':'renomeada','split_class':'dividida','merge_classes':'fundida'}
            dados['classes_destino']=[{'classe':c,'acao':acoes.get(s['op']) or ('transferida' if s.get('to') else 'retirada'),
                                       'para':[x for x in ([s.get('to')] if isinstance(s.get('to'),str) else s.get('to') or [])],
                                       'passo':s.get('index'),'motivo':None}
                                      for s in self.passos_modelo if s.get('op') in ('rename_class','retire_class','split_class','merge_classes')
                                      for c in ([s['class']] if s.get('class') else [s['from']] if isinstance(s.get('from'),str) else s.get('from') or [])]
        return 409,{'version':'3.65.0','success':False,'codigo':'modelo_com_perda','message':mensagem,'dados':dados}

    # O roteiro declarado (fase 3): o que a subida faz nas tabelas do clone --------------

    # Classe e geometria (fase 4): o que a subida faz nas tabelas do clone ---------------

    def renomear_classe(self,de,para):
        """`rename_class`: a mesma classe (`class_id` estável) com outro nome; as feições ficam."""
        with self.lock:
            spec=self.specs.pop(de); spec['name']=para; spec['former_names']=[de]
            self.specs[para]=spec; self.features[para]=self.features.pop(de)
            if de in self.regras_extra: self.regras_extra[para]=self.regras_extra.pop(de)
            self.pacote_renomes[de]=para
            self.generation+=1; self._novo_digest()

    def retirar_classe(self,classe,para=None,aposentada=False):
        """`retire_class`: a classe sai do clone; com `para`, as feições passam à classe de
        destino (`transfer`, os campos de mesmo nome); `aposentada` a deixa na lista com
        `retired` (o catálogo, seção 2(i)), sem feição nenhuma."""
        with self.lock:
            spec=self.specs.pop(classe); feicoes=self.features.pop(classe)
            if para:
                nomes={f['name'] for f in self.specs[para]['fields']}
                for identidade,feicao in feicoes.items():
                    self.features[para][identidade]=dict(feicao,properties={k:v for k,v in feicao['properties'].items() if k in nomes})
            if aposentada:
                self.specs[classe]=dict(spec,retired=True); self.features[classe]={}
            self.pacote_fora.add(classe)
            self.generation+=1; self._novo_digest()

    def dividir_classe(self,de,destinos,estilo=None):
        """`split_class`: as feições de `de` vão às classes de `destinos` ({classe: [ids]}),
        com o schema de `de`; a classe de origem sai, e as de destino entram no pacote com
        o estilo `estilo` (o qml)."""
        with self.lock:
            spec=self.specs.pop(de); feicoes=self.features.pop(de)
            for para,ids in destinos.items():
                self.specs[para]=dict(copy.deepcopy(spec),name=para)
                self.features[para]={i:copy.deepcopy(feicoes[i]) for i in ids}
                self.camadas_extra.append({'schema':'edgv','nome':para})
                if estilo: self.estilos_extra.append({'f_table_schema':'edgv','f_table_name':para,'stylename':'padrao','styleqml':estilo})
            self.pacote_fora.add(de)
            self.generation+=1; self._novo_digest()

    def trocar_geometria(self,classe,tipo):
        """`change_geometry` `wrap`: o tipo da classe passa a multi, e cada geometria vira uma
        coleção de uma parte."""
        with self.lock:
            self.specs[classe]['geometry_type']=tipo
            for feicao in self.features[classe].values():
                g=feicao.get('geometry')
                if g and tipo.startswith('Multi') and not g['type'].startswith('Multi'):
                    feicao['geometry']={'type':'Multi'+g['type'],'coordinates':[g['coordinates']]}
                elif g and not tipo.startswith('Multi') and g['type'].startswith('Multi') and len(g['coordinates'])==1:
                    # `unwrap`: a coleção de uma parte volta à parte (a de várias, o corte da raiz).
                    feicao['geometry']={'type':g['type'][5:],'coordinates':g['coordinates'][0]}
            self.generation+=1; self._novo_digest()

    def trocar_precisao(self,classe):
        """`precision` `degrees7`: a classe passa à política `degrees7-v1`, e cada coordenada
        gravada se arredonda à grade de 1e-7 grau."""
        def walk(c):
            if c and isinstance(c[0],(int,float)): return [round(c[0],7),round(c[1],7)]+list(c[2:])
            return [walk(i) for i in c]
        with self.lock:
            self.specs[classe]['coordinate_policy']='degrees7-v1'
            for feicao in self.features[classe].values():
                if feicao.get('geometry'): feicao['geometry']=dict(feicao['geometry'],coordinates=walk(feicao['geometry']['coordinates']))
            self.generation+=1; self._novo_digest()

    def retirar_campo(self,dataset,nome):
        """`remove_field`: a coluna sai da classe e das feições, e a regra dela do modelo."""
        with self.lock:
            self.specs[dataset]['fields']=[f for f in self.specs[dataset]['fields'] if f['name']!=nome]
            for feature in self.features[dataset].values(): feature['properties'].pop(nome,None)
            self.regras_extra.get(dataset,{}).pop(nome,None)
            self.generation+=1; self._novo_digest()

    def trocar_tipo(self,dataset,nome,kind,converter):
        """`change_kind`: o tipo do campo e cada valor gravado convertido."""
        with self.lock:
            for campo in self.specs[dataset]['fields']:
                if campo['name']==nome: campo['kind']=kind
            for feature in self.features[dataset].values():
                if nome in feature['properties']: feature['properties'][nome]=converter(feature['properties'][nome])
            self.generation+=1; self._novo_digest()

    def trocar_dominio(self,dataset,campo,dominio,valores,mapa):
        """`swap_domain`: o campo passa ao domínio novo, e cada código gravado vai pelo mapa."""
        with self.lock:
            self.dominios_extra[dominio]=copy.deepcopy(valores)
            self.regras_extra.setdefault(dataset,{})[campo]={'domain':dominio}
            for feature in self.features[dataset].values():
                valor=feature['properties'].get(campo)
                if valor is not None: feature['properties'][campo]=mapa.get(str(valor),valor)
            self.generation+=1; self._novo_digest()

    def modelo_base(self):
        return {'base':{'repositorio_id':9,'repo_id':'base-falsa','modelo_rev':self.rev_base,'rotulo':self.rotulos.get(self.rev_base),
                        'digest':'e'*64},
                'revisoes':[{'model_rev':n,'label':self.rotulos.get(n),'digest':str(n)*64,'parent_digest':None}
                            for n in range(1,max(self.rev_base,self.rev_lote,self.rev_clone)+1)],
                'publicacoes':[],'criador':{'rotulo':self.rotulos.get(self.rev_base),'roteiro_arquivo':None,'roteiro_sha256':None}}

    # Qualidade (SAP 3.62.0) -------------------------------------------------------

    def conhece(self,classe,geocodigo):
        return (geocodigo in self.features.get(classe,{}) or geocodigo in self.lineage or
                any(e['dataset']==classe and e['feature_id']==geocodigo for e in self.history))

    def estado_qualidade(self,classe,geocodigo):
        return self.estados_qualidade.get((classe,geocodigo))

    def gestuar(self,gesto):
        """Aplica um gesto como o SAP (contrato, regra 2): dúvida marca, resolução e confirmação
        desmarcam; devolve o item de `estados`."""
        if gesto.get('tipo') not in ('duvida','duvida_resolvida','confirmada'):
            return None,'tipo de gesto desconhecido: '+str(gesto.get('tipo'))
        if gesto['tipo']=='duvida' and not str(gesto.get('motivo') or '').strip():
            return None,'A dúvida exige o motivo.'
        if not self.conhece(gesto.get('classe'),gesto.get('geocodigo')):
            return None,'Feição desconhecida: '+str(gesto.get('classe'))+'/'+str(gesto.get('geocodigo'))
        chave=(gesto['classe'],gesto['geocodigo'])
        estado=dict(self.estados_qualidade.get(chave) or {'ativo':True,'na_base':False,'validacao':None,'confirmacao_geometria':None,
                                                          'confirmacao_atributos':None,'em_duvida':False,'caduca_geometria':False,
                                                          'caduca_atributos':False})
        estado['em_duvida']=gesto['tipo']=='duvida'
        if gesto['tipo']=='confirmada': estado['data_confirmacao']='2026-12-12'
        self.estados_qualidade[chave]=estado
        self.gestos.append(copy.deepcopy(gesto))
        return {'classe':gesto['classe'],'geocodigo':gesto['geocodigo'],'estado':estado},None

    def consulta(self,classe,geocodigo):
        """`GET /api/qualidade/feicao/:classe/:geocodigo` no formato do contrato (seção 6)."""
        tipos={'duvida':(21,'Marcada em dúvida'),'confirmada':(22,'Vista e confirmada'),'duvida_resolvida':(23,'Dúvida resolvida')}
        eventos=[{'id':i+1,'tipo':tipos[g['tipo']][0],'tipo_nome':tipos[g['tipo']][1],'ocorrido_em':g.get('ocorrido_em') or '2026-12-12T13:00:00Z',
                  'autor':{'login':USER,'nome':'Operador de teste'},'atividade_id':g.get('atividade_id'),'subfase':'Hidrografia',
                  'etapa':'Execução','lote':'Lote de teste','unidade_trabalho':'UT 1','insumos':[],'detalhe':{'motivo':g.get('motivo')}}
                 for i,g in enumerate(self.gestos) if g['classe']==classe and g['geocodigo']==geocodigo]
        versoes=[{'seq':e['seq'],'operacao':e['operation'],'autor':e['actor'],'quando':e['occurred_at'],'atribuicao':'declared',
                  'revisao':None,'geometria_mudou':(e.get('before') or {}).get('geometry')!=(e.get('after') or {}).get('geometry'),
                  'atributos_mudaram':(e.get('before') or {}).get('properties')!=(e.get('after') or {}).get('properties'),
                  'atividade_id':None,'subfase':None,'etapa':None}
                 for e in self.history if e['dataset']==classe and e['feature_id']==geocodigo]
        sucessoras=[]; antecessoras=[]
        found=self.lineage.get(geocodigo)
        if found:
            sucessoras=[{'classe':found.get('target',classe),'geocodigo':s,'tipo':found['operation'],'motivo':found['reason'],
                         'quando':'2026-10-13T12:00:00Z'} for s in found['successors']]
        for original,event in self.lineage.items():
            if geocodigo in event['successors']:
                antecessoras.append({'classe':event.get('source',classe),'geocodigo':original,'tipo':event['operation'],
                                     'motivo':event['reason'],'quando':'2026-10-13T12:00:00Z'})
        return {'classe':classe,'geocodigo':geocodigo,'estado':self.estado_qualidade(classe,geocodigo),
                'eventos':list(reversed(eventos)),'fontes':[],'versoes':list(reversed(versoes)),
                'linhagem':{'antecessoras':antecessoras,'sucessoras':sucessoras},'decisoes':[]}

    def itens_da_sessao(self,q,pull,nomes=False):
        """A página de itens como o serviço (`kind` em cada conflito, `both_allowed` na inclusão
        concorrente) ou, com `nomes`, como o SAP (`nome` ao lado de `actor` nos `*_meta`, null
        para o ator fora do SAP)."""
        def meta(value):
            if not isinstance(value,dict): return value
            value={'actor':value.get('actor'),'at':value.get('at'),**({'nome':value.get('nome')} if nomes else {})}
            return value
        out=[]
        for i in self.items:
            if q.get('conflicts')=='true' and i['status']!='conflict': continue
            item=dict(i,conflicts=[dict(c,kind=c.get('kind') or str(c.get('reason') or '').split(':',1)[0]) for c in i.get('conflicts') or []],
                      ours_meta=meta(i.get('ours_meta')),theirs_meta=meta(i.get('theirs_meta')))
            if item.get('base') is None and any(c['kind']=='concurrent_insert' for c in item['conflicts']) and 'both_allowed' not in item:
                item['both_allowed']=self.aceita_ambas
            if self.sem_lado: item.pop('both_renumbers',None)
            elif 'both_renumbers' not in item and item.get('both_allowed'): item['both_renumbers']='theirs'
            if pull:
                item=dict(item,ours=item['theirs'],theirs=item['ours'],ours_meta=item.get('theirs_meta'),theirs_meta=item.get('ours_meta'))
                if item.get('both_renumbers') in ('ours','theirs'): item['both_renumbers']=INVERSO[item['both_renumbers']]
                if item.get('geometry_as_recorded'):
                    item['geometry_as_recorded']=[INVERSO.get(s,s) for s in item['geometry_as_recorded']]
            out.append(item)
        return {'items':out,'next':None,'counts':{'conflict':sum(1 for i in self.items if i['status']=='conflict')}}

    def registrar_decisao(self,body,renumbered=None):
        self.decisoes.append(body); self.renumeradas[id(body)]=renumbered

    def decisoes_da_sessao(self):
        # Como o `decision_brief` do serviço (sync_ops.rs): `outcome` diz como a decisão foi
        # tomada, e `result_kind` o lado relido, na orientação da SESSÃO (no merge `ours` é
        # o lote; no pull, o clone).
        return [{'class':d.get('dataset'),'dsg_id':d.get('id'),'actor':str(uuid.UUID(int=1)),'nome':'Sd Teste',
                 'at':'2026-12-03T1'+str(min(9,n))+':00:00Z','reason':d.get('reason'),
                 'outcome':'resolved','result_kind':self._lado_relido(d),'renumbered':self.renumeradas.get(id(d))}
                for n,d in enumerate(self.decisoes)]

    def _lado_relido(self,decisao):
        if decisao.get('choice')=='both': return 'both'
        if decisao.get('delete') or decisao.get('result') is None: return 'absent'
        item=next((i for i in self.items if i.get('feature_id')==decisao.get('id')),None) or {}
        lados={'ours':item.get('ours'),'theirs':item.get('theirs')}
        if self.sessao_repo==self.atividade: lados={'ours':lados['theirs'],'theirs':lados['ours']}
        propriedades=(decisao.get('result') or {}).get('properties')
        for lado in ('ours','theirs'):
            if isinstance(lados[lado],dict) and lados[lado].get('properties')==propriedades: return lado
        return 'state'

    # A recusa com frase própria do SAP (3.64.0, SERVIDOR rodada 8): `dados.frase_do_sap`.
    frase_do_sap=False
    # O aviso de decidir de novo também no 409 do mesmo pedido (SERVIDOR rodada 8).
    avisos_409=()

    # pacote ---------------------------------------------------------------------
    def pacote(self):
        regras={'grupo_estilo':[{'tipo_estilo':'Preencher atributo','cor_rgb':'255,170,0'}],
                'regras':[{'tipo_estilo':'Preencher atributo','descricao':'Tipo de massa d água vazio','regra':'"tipo_massa_dagua" is null',
                           'atributo':'tipo_massa_dagua','camadas':['edgv.cobter_*']}]}
        qml=('<!DOCTYPE qgis PUBLIC "http://mrcc.com/qgis.dtd" "SYSTEM"><qgis version="4.0.0" styleCategories="Symbology">'
             '<renderer-v2 type="singleSymbol" symbollevels="0" enableorderby="0" forceraster="0"><symbols>'
             '<symbol type="fill" name="0" alpha="1" clip_to_extent="1" force_rhr="0"><layer class="SimpleFill" enabled="1" locked="0" pass="0">'
             '<Option type="Map"><Option type="QString" name="color" value="0,90,200,255"/></Option></layer></symbol></symbols></renderer-v2></qgis>')
        atividade={
            'id':101,'unidade_trabalho_id':55,'etapa_id':9,'tipo_etapa_id':1,'subfase_id':7,'tipo_fase_id':1,
            'nome':'Aquisição de hidrografia','unidade_trabalho':'UT-TESTE-1','projeto':'Projeto teste','lote':'Lote teste',
            'subtipo_produto':'Carta topográfica','denominador_escala':25000,
            'geom':'SRID=4674;POLYGON((-51.02 -30.02,-50.9 -30.02,-50.9 -29.95,-51.02 -29.95,-51.02 -30.02))',
            'dado_producao':{'tipo_dado_producao_id':4 if self.modo=='versionado' else 2},
            'camadas':[{'schema':'edgv','nome':'cobter_massa_dagua_a','documentacao':'https://exemplo.invalid/doc/cobter'},
                       {'schema':'edgv','nome':'aux_revisao_p','camada_apontamento':True,'atributo_filtro_subfase':'subfase_id',
                        'atributo_situacao_correcao':'situacao_correcao','atributo_justificativa_apontamento':'justificativa'}]+
                      copy.deepcopy(self.camadas_extra),
            'estilos':[{'f_table_schema':'edgv','f_table_name':'cobter_massa_dagua_a','stylename':'padrao','styleqml':qml}],
            'alias':[{'definicao_alias':json.dumps([{'camadaNome':'cobter_massa_dagua_a','camadaApelido':'',
                                                      'atributosApelido':[{'nome':'nome','alias':'Nome da massa d água'}]}])}],
            'regras':[{'regra':json.dumps(regras,ensure_ascii=False)}],
            'temas':[{'nome':'Hidrografia','definicao_tema':json.dumps([{'nome':'Hidrografia','camadas':[{'schema':'edgv','camada':'cobter_massa_dagua_a'}]}])}],
            'menus':[],'workflow_dsgtools':[],'models_qgis':[],
            # Insumo de banco PostGIS (tipo de insumo 3), fictício: o plugin não o abre mais.
            'insumos':[{'id':1,'nome':'insumo_banco','caminho':'banco.invalid:5432/insumos/edgv/cobter_massa_dagua_a','epsg':'4674',
                        'tipo_insumo_id':3,'caminho_padrao':None}],'fme':[],'monitoramento':[1],'linhagem':[],
            'atalhos':[],'colunas_ocultas':[],'requisitos':[],'observacao_atividade':None,
        }
        # Fase 4: a camada da classe renomeada segue o nome novo; a da classe retirada sai.
        atividade['camadas']=[dict(c,nome=self.pacote_renomes.get(c['nome'],c['nome'])) for c in atividade['camadas']
                              if c['nome'] not in self.pacote_fora]
        atividade['estilos']=[dict(s,f_table_name=self.pacote_renomes.get(s['f_table_name'],s['f_table_name']))
                              for s in atividade['estilos'] if s['f_table_name'] not in self.pacote_fora]+copy.deepcopy(self.estilos_extra)
        if getattr(self,'lote_id',None) is not None: atividade['lote_id']=self.lote_id
        dados={'login':USER,'usuario_uuid':str(uuid.UUID(int=1)),'atividade':atividade}
        if self.modo=='versionado':
            # `papel`: 'atividade' nas atividades do lote; a prova da integração do lote
            # (prova_andamento.py, `atualizar_com_a_base`) põe 'integracao', como o
            # SAP 3.0 faz na atividade de etapa 6 (`completarPacote`).
            dados['versionamento']={'repo_id':self.atividade,'servico':SERVICE,'papel':getattr(self,'papel',None) or 'atividade',
                                    # A classe com o nome do serviço (`edgv.x`, a liberada por exceção) vem como o SAP a manda.
                                    'datasets':[{'schema':'edgv','nome':n.split('.')[-1],'dataset':n} for n in self.specs]}
            if self.dado_producao_id is not None: dados['versionamento']['dado_producao_id']=self.dado_producao_id
            # SAP 3.66.0 (`identidade.saidaDaAtividade`): as classes da atividade que a base tirou.
            dados['versionamento']['classes_retiradas']=copy.deepcopy(self.classes_retiradas)
            dados['versionamento']['o_que_fazer_classe_retirada']=self.o_que_fazer if self.classes_retiradas else None
            if self.contexto is not None:
                # Como `contextoDoPacote` (ciclo_atividade.js): `editaveis` são as classes do clone da
                # atividade, que passam a ter a liberada por exceção; o pacote lista as exceções.
                contexto=copy.deepcopy(self.contexto)
                contexto['editaveis']=list(contexto.get('editaveis') or [])+[
                    x['classe'] for x in self.excecoes if x['classe'] not in (contexto.get('editaveis') or [])]
                dados['versionamento']['contexto']=contexto
                dados['versionamento']['excecoes']=copy.deepcopy(self.excecoes)
        else:
            # Tipo 2 de um servidor antigo: banco de produção fictício (domínio
            # reservado .invalid) e a credencial efêmera.
            atividade['dado_producao']['configuracao_producao']='banco.invalid:5432/producao_teste'
            dados['login_info']={'login':'usuario_banco','senha':'senha_ficticia'}
        if self.ajuste:
            dados=self.ajuste(dados) or dados
        return dados

    # serviço --------------------------------------------------------------------
    def model(self):
        cobter=self.pacote_renomes.get('cobter_massa_dagua_a','cobter_massa_dagua_a')
        modelo={'digest':self.digest_modelo,'domains':{'tipo_massa_dagua':[{'code':1,'label':'Lago (1)'},{'code':2,'label':'Represa (2)'}]},
                'classes':{cobter:{'identity':{'kind':'uuid','field':'id'},
                                                   'fields':{'tipo_massa_dagua':{'domain':'tipo_massa_dagua'},'nome':{'max_length':80}}}}}
        if self.uma_parte and self.uma_parte_no_documento: modelo['single_part']=True
        # Fase 2: os valores, os domínios e as regras acrescentados pela revisão.
        for dominio,valores in self.dominios_extra.items():
            modelo['domains'].setdefault(dominio,[]).extend(copy.deepcopy(valores))
        for classe,regras in self.regras_extra.items():
            alvo=modelo['classes'].setdefault(classe,{'identity':{'kind':'uuid','field':'id'},'fields':{}})
            alvo['fields'].update(copy.deepcopy(regras))
        return modelo

    def page(self,dataset,q):
        rows=sorted(self.features[dataset].values(),key=lambda f:f['id'])
        if q.get('ids'):
            wanted=set(json.loads(q['ids'])); rows=[f for f in rows if f['id'] in wanted]
        if q.get('bbox'):
            x0,y0,x1,y1=[float(v) for v in q['bbox'].split(',')]
            rows=[f for f in rows if f.get('geometry') and not (lambda b:b[2]<x0 or b[0]>x1 or b[3]<y0 or b[1]>y1)(_bounds(f['geometry']))]
        after=q.get('after') or ''
        rows=[f for f in rows if f['id']>after]
        limit=int(q.get('limit') or 500)
        if self.orcamento_pagina:
            # Como o serviço (transport.rs): a página para no orçamento, e a
            # feição que sozinha passa dele vai sozinha na sua página.
            kept=[]; used=0
            for feature in rows[:limit]:
                size=16*vertices(feature.get('geometry'))+256
                if kept and used+size>self.orcamento_pagina: break
                kept.append(feature); used+=size
            return kept,(kept[-1]['id'] if len(kept)<len(rows) else None)
        nxt=rows[limit-1]['id'] if len(rows)>limit else None
        return rows[:limit],nxt

    def save(self,repo,body):
        # Como o serviço (save.rs `replay`): o mesmo request_id com o mesmo
        # conteúdo devolve a resposta guardada sem gravar; com outro conteúdo,
        # 409 `request_reused`. A conferência vem antes da geração.
        request_id=body.get('request_id')
        digest=hashlib.sha256(json.dumps(body,sort_keys=True,ensure_ascii=False).encode('utf-8')).hexdigest()
        if request_id in self.pedidos_salvamento:
            kept,answer=self.pedidos_salvamento[request_id]
            if kept==digest: return 200,answer
            return 409,{'error':'Pedido de salvamento '+str(request_id)+' já foi usado com outro conteúdo; nada foi gravado. '
                        'Envie cada salvamento novo com um identificador novo.','code':'request_reused'}
        status,answer=self._save(repo,body)
        if status==200 and request_id: self.pedidos_salvamento[request_id]=(digest,answer)
        return status,answer

    def _save(self,repo,body):
        dataset=body['dataset']
        if dataset not in self.specs or self.specs[dataset].get('retired'):
            # Como o serviço: a classe que não existe (ou aposentada, só leitura) recusa.
            self.salvamentos_recusados.append(copy.deepcopy(body))
            return 409,{'error':'Classe '+dataset+' ausente no repositório; nada foi gravado.','code':'class_not_found'}
        if dataset in self.sem_escrita:
            # Como o motor (`permissions.rs`): classe fora da permissão do clone, nada se grava.
            self.salvamentos_sem_permissao.append(copy.deepcopy(body))
            return 409,{'error':'Salvamento recusado.','code':'model_violation',
                        'violations':[{'dataset':dataset,'id':f.get('id') if isinstance(f,dict) else f,'field':None,'code':'permission',
                                       'detail':'a etapa desta atividade não edita '+dataset}
                                      for f in (body.get('inserts') or [])+(body.get('updates') or [])+(body.get('deletes') or [])]}
        if body.get('expected_generation')!=self.generation:
            return 409,{'error':'Geração vencida.','code':'stale_generation'}
        # `geometry_wkb` (capability `save_wkb`): guardado em GeoJSON, como o serviço o devolve.
        body=dict(body,**{key:[dict({k:v for k,v in f.items() if k!='geometry_wkb'},
                                    geometry=geojson_de_wkb(base64.b64decode(f['geometry_wkb'],validate=True)))
                               if 'geometry_wkb' in f else f for f in body.get(key) or []] for key in ('inserts','updates')})
        violations=[]
        for feature in (body.get('inserts') or [])+(body.get('updates') or []):
            if (feature.get('properties') or {}).get('nome')=='PROIBIDO':
                violations.append({'dataset':dataset,'id':feature['id'],'field':'nome','code':'permission',
                                   'detail':'campo nome não é editável na etapa desta atividade'})
        if dataset=='aux_grid_revisao_a' and self.recusar_grade:
            violations+=[{'dataset':dataset,'id':feature['id'],'field':None,'code':'permission',
                          'detail':'a etapa desta atividade não permite inserir feição em aux_grid_revisao_a'}
                         for feature in body.get('inserts') or []]
        if violations:
            return 409,{'error':'Salvamento recusado.','code':'model_violation','violations':violations}
        multipartes=self.multipartes(dataset,(body.get('inserts') or [])+(body.get('updates') or []))
        if multipartes:
            # Como o motor (`Model::check`, `single_part`): nada se grava, e o código vai no topo.
            return 409,{'error':'Salvamento recusado pelo modelo do repositório; nada foi gravado: '+str(len(multipartes))+
                        ' feição(ões) com geometria de mais de uma parte (o modelo aceita uma parte por feição: divida a feição).',
                        'code':'multipart_not_allowed','violations':multipartes}
        if self.campos_estritos:
            # Como o codec do motor (`ClassState::from_raw`): todo campo do schema, uma vez, e nenhum outro.
            nomes={f['name'] for f in self.specs[dataset]['fields']}
            for feature in (body.get('inserts') or [])+(body.get('updates') or []):
                dados=set((feature.get('properties') or {}).keys())
                if dados-nomes:
                    return 400,{'error':'campo inexistente no schema da classe: '+', '.join(sorted(dados-nomes)),'code':'field_unknown'}
                if nomes-dados:
                    return 400,{'error':'campo do schema ausente no estado: '+', '.join(sorted(nomes-dados)),'code':'field_missing'}
        before={}
        for feature in body.get('inserts') or []: before[feature['id']]=None; self.features[dataset][feature['id']]=feature
        for feature in body.get('updates') or []:
            before[feature['id']]=copy.deepcopy(self.features[dataset].get(feature['id'])); self.features[dataset][feature['id']]=feature
        for identity in body.get('deletes') or []:
            before[identity]=self.features[dataset].pop(identity,None)
        self.generation+=1
        revision=uuid.uuid4().hex
        self.saves.append({'dataset':dataset,'before':before,'revision':revision})
        for identity,state in before.items():
            self.history.append({'seq':len(self.history)+1,'dataset':dataset,'feature_id':identity,'actor':USER,
                                 'occurred_at':'2026-10-13T12:00:00Z','before':state,'after':self.features[dataset].get(identity),
                                 'operation':'insert' if state is None else 'delete' if identity not in self.features[dataset] else 'update'})
        return 200,{'generation':self.generation,'revision':revision}

    def undo(self,body):
        self.desfazeres.append(copy.deepcopy(body))
        target=body.get('revision')
        if target in self.desfeitos:
            return 200,dict(self.desfeitos[target],generation=self.generation,replayed=True)
        if body.get('expected_generation')!=self.generation:
            return 409,{'error':'Geração vencida.','code':'stale_generation'}
        if target is not None and (not self.saves or self.saves[-1]['revision']!=target):
            return 409,{'error':'Desfazer recusado; nada foi desfeito: o salvamento '+str(target)+' não é mais o último '
                        'salvamento a desfazer deste clone, e não foi desfeito.','code':'undo_target_moved'}
        if not self.saves: return 409,{'error':'Nada a desfazer.','code':'nothing_to_undo'}
        last=self.saves.pop()
        for identity,state in last['before'].items():
            current=self.features[last['dataset']].get(identity)
            if state is None: self.features[last['dataset']].pop(identity,None)
            else: self.features[last['dataset']][identity]=state
            # O desfazer é um salvamento novo: entra no histórico.
            self.history.append({'seq':len(self.history)+1,'dataset':last['dataset'],'feature_id':identity,'actor':USER,
                                 'occurred_at':'2026-10-13T12:05:00Z','before':current,'after':state,
                                 'operation':'delete' if state is None else 'insert' if current is None else 'update'})
        self.generation+=1
        answer={'generation':self.generation,'features':len(last['before']),'undone':last['revision'],
                'revision':uuid.uuid4().hex,'lineage_cancelled':[]}
        self.desfeitos[last['revision']]=answer
        return 200,answer

    def multipartes(self,dataset,features):
        """As violações `multipart_not_allowed` das feições com geometria de mais de uma parte,
        com `uma_parte` (como `Model::check` do motor num modelo com `single_part`)."""
        if not self.uma_parte: return []
        found=[]
        for feature in features:
            geometry=feature.get('geometry') or {}
            partes=len(geometry.get('coordinates') or []) if str(geometry.get('type','')).startswith('Multi') else 1
            if partes>1:
                found.append({'dataset':dataset,'id':feature.get('id'),'field':'geom','code':'multipart_not_allowed',
                              'detail':'geometria com '+str(partes)+' partes; o modelo do repositório aceita uma parte por '
                                       'feição: divida a feição (lineage/split na feição existente, uma feição nova por parte na inclusão)'})
        return found

    def lineage_op(self,operation,body):
        # Como o serviço real (service/src/lineage_ops.rs, `reason`): o motivo
        # ausente, não texto ou em branco é 409, antes da geração e da classe.
        if not isinstance(body.get('reason'),str) or not body['reason'].strip():
            self.linhagens_recusadas.append(dict(body,operation=operation))
            return 409,{'error':'Motivo obrigatório: a operação de linhagem registra por que a feição original deixou de existir.'}
        dataset=body['dataset']
        if body.get('expected_generation')!=self.generation:
            return 409,{'error':'Geração vencida.','code':'stale_generation'}
        # O original que não está vivo: o 409 do serviço real, com `not_alive`
        # (obra do desfazer, sync/src/lineage.rs, Error::NotAlive); com
        # `codigo_nao_viva='conflict'`, o do serviço anterior (medido no J6).
        for old in ([body['id']] if 'id' in body else body['ids']):
            if old not in self.features[dataset]:
                return 409,{'error':'A feição '+dataset+'/'+old+' não existe viva neste repositório: só uma feição presente é dividida, fundida ou depreciada.',
                            'code':getattr(self,'codigo_nao_viva','not_alive')}
        before={}
        if operation=='deprecate':
            # lineage_ops.rs `deprecate`: a feição sai sem sucessora.
            before[body['id']]=self.features[dataset].pop(body['id'])
            self.lineage[body['id']]={'operation':'deprecate','successors':[],'reason':body.get('reason','')}
            answer={'event':{'kind':'deprecate'}}
        elif operation=='reclassify':
            # lineage_ops.rs `reclassify` (obra da qualidade, M3): evento `other` com o motivo
            # prefixado por `reclassify: `; a leitura o devolve com `kind` reclassify.
            target=body.get('target_dataset')
            if target==dataset:
                return 409,{'error':'A reclassificação leva a feição para OUTRA classe; na mesma classe, edite a feição.'}
            if target not in self.features:
                return 404,{'error':'Classe de destino ausente.'}
            if not isinstance(body.get('attributes'),dict):
                return 409,{'error':'attributes deve ser o objeto com os campos da classe de destino.'}
            geometry=self.features[dataset][body['id']].get('geometry')
            if body.get('geometry'):
                geometry=geojson_de_wkb(bytes.fromhex(body['geometry']))
            elif self.specs[dataset].get('geometry_type')!=self.specs[target].get('geometry_type'):
                return 409,{'error':'A geometria de '+dataset+' não cabe em '+target+' (tipo, SRID ou dimensão diferentes): envie geometry.'}
            before[body['id']]=self.features[dataset].pop(body['id'])
            identity=_id(); before[identity]=None
            self.features[target][identity]={'id':identity,'properties':body['attributes'],'geometry':geometry}
            self.lineage[body['id']]={'operation':'reclassify','successors':[identity],'reason':'reclassify: '+body['reason'],
                                      'source':dataset,'target':target}
            self.reclassificacoes.append(copy.deepcopy(body))
            answer={'event_id':uuid.uuid4().hex,'deprecated':{'dataset':dataset,'id':body['id']},'successor':{'dataset':target,'id':identity}}
        elif operation=='split':
            if self.multipartes(dataset,body['parts']):
                # Como o motor (lineage.rs): cada sucessora precisa de uma geometria de uma parte.
                return 409,{'error':'Operação de linhagem recusada: cada sucessora precisa de uma geometria de uma parte '
                            '[multipart_not_allowed].','code':'multipart_not_allowed'}
            original=self.features[dataset].pop(body['id']); before[body['id']]=original; created=[]
            for part in body['parts']:
                identity=_id(); created.append(identity); before[identity]=None
                self.features[dataset][identity]={'id':identity,'properties':part['properties'],'geometry':part['geometry']}
            self.lineage[body['id']]={'operation':'split','successors':created,'reason':body.get('reason','')}
            answer={'parts':created}
        else:
            identity=_id(); before[identity]=None
            for old in body['ids']: before[old]=self.features[dataset].pop(old)
            self.features[dataset][identity]={'id':identity,'properties':body['result']['properties'],'geometry':body['result']['geometry']}
            for old in body['ids']: self.lineage[old]={'operation':'fuse','successors':[identity],'reason':body.get('reason','')}
            answer={'result':identity}
        self.generation+=1
        # Como o motor (lineage_ops.rs): a resposta é o status depois da operação, com a revisão.
        revision=uuid.uuid4().hex
        self.saves.append({'dataset':dataset,'before':before,'revision':revision})
        return 200,dict(answer,generation=self.generation,revision=revision)


class Handler(BaseHTTPRequestHandler):
    estado=None

    def log_message(self,*args): pass

    def _send(self,status,payload,content_type='application/json'):
        data=payload if isinstance(payload,bytes) else json.dumps(payload,ensure_ascii=False).encode('utf-8')
        self.send_response(status); self.send_header('Content-Type',content_type); self.send_header('Content-Length',str(len(data)))
        self.end_headers(); self.wfile.write(data)

    def _body(self):
        size=int(self.headers.get('Content-Length') or 0)
        raw=self.rfile.read(size) if size else b''
        self.tamanho=len(raw)
        return json.loads(raw.decode('utf-8')) if raw else None

    def do_GET(self): self._route('GET')
    def do_POST(self): self._route('POST')
    def do_PUT(self): self._route('PUT')

    def _route(self,method):
        estado=self.estado; url=urlsplit(self.path)
        q={k:v[-1] for k,v in parse_qs(url.query,keep_blank_values=True).items()}
        body=self._body() if method!='GET' else None
        with estado.lock:
            estado.pedidos.append({'method':method,'path':url.path,'query':q,'body':body,'bytes':getattr(self,'tamanho',0),
                                   'authorization':self.headers.get('Authorization'),'actor_header':self.headers.get('X-Dsg-Actor')})
            path=url.path
            if path=='/api/login' and method=='POST':
                return self._send(200,{'version':'3.32.0','success':True,'message':'ok','dados':{'token':estado.token}})
            auth=self.headers.get('Authorization') or ''
            if auth.replace('Bearer ','')!=estado.token:
                return self._send(401,{'version':'3.32.0','success':False,'message':'Token inválido'})
            if path=='/api/distribuicao/verifica':
                return self._send(200,{'version':'3.32.0','success':True,'message':'ok','dados':estado.pacote()})
            if path=='/api/distribuicao/finaliza':
                estado.finalizacoes.append(body)
                modelo=None
                if estado.modo=='versionado':
                    status,modelo=estado.subir_modelo(body,'finalizar')
                    if status: return self._send(status,modelo)
                pending=[i for i in estado.items if i['status']=='conflict']
                if estado.modo=='versionado' and pending:
                    return self._send(409,{'version':'3.32.0','success':False,'message':'A integração da atividade tem conflitos.',
                                           'dados':{'sessao_id':estado.sessao,'repo_id':estado.sessao_repo,
                                                    'conflitos':[{'dataset':i['dataset'],'id':i['feature_id']} for i in pending],
                                                    **({'avisos_sessao':list(estado.avisos_409)} if estado.avisos_409 else {}),
                                                    **copy.deepcopy(estado.dados_409)}})
                # As composições automáticas (3.59.0) como o `finaliza` do SAP as manda
                # (distribuicao_ctrl.js e ciclo_atividade.js): no topo de `dados` e dentro de
                # `versionamento`, a saída da integração, onde o 4.7.0 as procurava.
                if estado.compostas is not None:
                    colhida={'compostas':copy.deepcopy(estado.compostas),'compostas_truncado':False,
                             'contagens':copy.deepcopy(estado.contagens)}
                    integracao={'repositorio_id':estado.atividade,'ja_integrado':False,**copy.deepcopy(colhida)}
                    if modelo: integracao['modelo']=modelo
                    return self._send(200,{'version':'3.59.0','success':True,'message':'Atividade finalizada com sucesso.',
                                           'dados':{'versionamento':integracao,**colhida}})
                extra=None
                if callable(estado.ao_finalizar):
                    ao_finalizar=estado.ao_finalizar; estado.ao_finalizar=None
                    extra=ao_finalizar(estado) or {}
                if modelo or extra:
                    integracao={'repositorio_id':estado.atividade,**({'modelo':modelo} if modelo else {}),**(extra or {})}
                    return self._send(200,{'version':'3.64.0' if extra else '3.63.0','success':True,
                                           'message':'Atividade finalizada com sucesso.','dados':{'versionamento':integracao}})
                return self._send(200,{'version':'3.32.0','success':True,'message':'Atividade finalizada com sucesso.'})
            if path.startswith('/api/versionamento/atividade/') and path.endswith('/atualizar') and method=='POST':
                estado.atualizacoes.append(path)
                if estado.recusa_modelo:
                    return self._send(409,{'version':'3.63.0','success':False,'codigo':'recusa_versionamento',
                                           'message':estado.recusa_frase or 'O serviço de versionamento recusou a tarefa.',
                                           # O detalhe na forma do motor (`result` da tarefa, Desvios da MOTOR).
                                           'dados':{'codigo_servico':estado.recusa_modelo,
                                                    **({'frase_do_sap':True} if estado.frase_do_sap else {}),
                                                    **({'avisos_sessao':list(estado.avisos_409)} if estado.avisos_409 else {}),
                                                    **(copy.deepcopy(estado.recusa_detalhe) if estado.recusa_detalhe is not None else
                                                       {'sessions':[{'id':'s-9','mode':'pull','source_id':estado.lote,
                                                                     'target_id':estado.atividade}]})}})
                if estado.merge_aberto is not None:
                    aberto=estado.merge_aberto; classes=list(aberto.get('classes') or [])
                    sid=estado.sessao
                    aviso=(('A sessão de merge '+sid+', que você decidiu, está aberta no lote: clique em Finalizar, que a aplica '
                            'e encerra a atividade. O Atualizar não puxa o lote enquanto ela estiver aberta: o pull reabriria '
                            'o mesmo conflito, e a decisão se perderia. Nada foi alterado.') if aberto.get('decidida') else
                           ('A sessão de merge '+sid+' tem conflito aberto no lote: decida-o (Conflitos pendentes) e clique em '
                            'Finalizar, que a aplica e encerra a atividade. O Atualizar não puxa o lote enquanto ela estiver '
                            'aberta: o pull reabriria o mesmo conflito. Nada foi alterado.'))
                    dados={'repo_id':estado.atividade,'sessao_id':None,'compostas':[],'compostas_truncado':False,'contagens':None,
                           'sessao_aberta':{'sessao_id':sid,'repo_id':estado.lote,'modo':'merge','decidida':bool(aberto.get('decidida')),
                                            'aviso':aviso,'avisos':list(aberto.get('avisos') or [])}}
                    if classes or aberto.get('atrasado'):
                        dados['ampliacao']={'atualizacao_id':None,'classes_recebidas':[],'ja_tinha':[],'feicoes':0,'avisos':[],
                                            'aguardando_lote':[],'aguardando_sessao':{'sessao_id':sid,'classes':classes},
                                            'aviso':'A sessão '+sid+' se conclui antes: a subida do modelo'+
                                                    (' e as classes '+', '.join(classes) if classes else '')+
                                                    ' ficam para depois do Finalizar, que conclui o merge.'}
                    return self._send(200,{'version':'3.64.0','success':True,'message':'Clone da atividade atualizado','dados':dados})
                status,modelo=estado.subir_modelo(body,'atualizar')
                if status: return self._send(status,modelo)
                pending=[i for i in estado.items if i['status']=='conflict']
                if pending and estado.sessao_repo==estado.atividade:
                    estado.sessao_guardada={'sessao_id':estado.sessao,'repo_id':estado.atividade}
                    return self._send(409,{'version':'3.32.0','success':False,'message':'Há '+str(len(pending))+' conflito(s) entre o seu trabalho e o que já foi integrado.',
                                           'dados':{'sessao_id':estado.sessao,'repo_id':estado.atividade,'conflitos':len(pending),
                                                    **({'avisos_sessao':list(estado.avisos_409)} if estado.avisos_409 else {}),
                                                    **copy.deepcopy(estado.dados_409)}})
                for dataset,changes in estado.pull_mudancas.items():
                    for identity,feature in changes.items(): estado.features[dataset][identity]=copy.deepcopy(feature)
                if estado.pull_mudancas: estado.generation+=1
                estado.pull_mudancas={}; estado.sessao_guardada=None
                dados={'repo_id':estado.atividade,'sessao_id':estado.sessao}
                if modelo: dados['modelo']=modelo
                if callable(estado.ao_atualizar):
                    ao_atualizar=estado.ao_atualizar; estado.ao_atualizar=None
                    dados.update(ao_atualizar(estado) or {})
                if estado.compostas is not None:
                    dados.update(compostas=copy.deepcopy(estado.compostas),compostas_truncado=False,
                                 contagens=copy.deepcopy(estado.contagens))
                return self._send(200,{'version':'3.32.0','success':True,'message':'Clone da atividade atualizado','dados':dados})
            if path.startswith('/api/versionamento/atividade/') and path.endswith('/sessao') and method=='GET':
                if not estado.rota_sessao:
                    return self._send(404,{'message':'Rota ausente no servidor falso: '+path})
                return self._send(200,{'version':'3.32.0','success':True,'message':'ok','dados':estado.sessao_guardada})
            if path.startswith('/api/versionamento/atividade/') and path.endswith('/excecao_escopo'):
                return self._excecao(method,path,body)
            if path.startswith('/api/versionamento/atividade/') or path.startswith('/api/versionamento/lote/'):
                found=self._conflitos_sap(method,path,body)
                if found is not None: return found
            if path.startswith('/api/versionamento/modelo/base/') and method=='GET':
                if not estado.modelo_servidor:
                    return self._send(404,{'message':'Rota ausente no servidor falso: '+path})
                return self._send(200,{'version':'3.63.0','success':True,'message':'ok','dados':estado.modelo_base()})
            if path.startswith('/api/qualidade/'):
                return self._qualidade(method,path,body)
            if path.startswith('/api/microcontrole/'):
                estado.microcontrole.append(body)
                return self._send(200,{'version':'3.32.0','success':True,'message':'ok'})
            if path.startswith(SERVICE+'/'):
                return self._service(method,path[len(SERVICE):],q,body)
            return self._send(404,{'message':'Rota ausente no servidor falso: '+path})

    def _qualidade(self,method,path,body):
        """Rotas do SAP 3.62.0 que os plugins usam (contrato da obra, seção 6, e Desvios)."""
        from urllib.parse import unquote
        estado=self.estado
        envelope=lambda dados:self._send(200,{'version':'3.62.0','success':True,'message':'ok','dados':dados})
        recusa=lambda status,texto:self._send(status,{'version':'3.62.0','success':False,'message':texto})
        if estado.qualidade_ausente:
            return self._send(404,{'message':'Rota ausente no servidor falso: '+path})
        parts=[unquote(p) for p in path.strip('/').split('/')[2:]]  # depois de api/qualidade
        if method=='GET' and len(parts)==3 and parts[0]=='feicao':
            if not estado.conhece(parts[1],parts[2]): return recusa(404,'Feição desconhecida.')
            return envelope(estado.consulta(parts[1],parts[2]))
        if method=='POST' and parts==['gesto']:
            item,erro=estado.gestuar(body or {})
            if erro: return recusa(400 if 'desconhecid' not in erro else 404,erro)
            return envelope({'estados':[item]})
        if method=='POST' and parts==['gestos']:
            itens=[]
            for gesto in (body or {}).get('gestos') or []:
                item,erro=estado.gestuar(gesto)
                if erro: return recusa(400,erro)
                itens.append(item)
            return envelope({'estados':itens})
        return self._send(404,{'message':'Rota ausente no servidor falso: '+path})

    def _conflitos_sap(self,method,path,body):
        """Rotas do SAP da ferramenta de conflito (contrato de 2026-12-03): True quando respondeu,
        None quando não é uma delas."""
        estado=self.estado; parts=path.strip('/').split('/')[2:]  # depois de api/versionamento
        envelope=lambda dados:self._send(200,{'version':'3.56.0','success':True,'message':'ok','dados':dados}) or True
        ausente=lambda:self._send(404,{'message':'Rota ausente no servidor falso: '+path}) or True
        if parts[0]=='lote' and parts[2:]==['presenca'] and method=='GET':
            return envelope(estado.presenca) if estado.presenca is not None else ausente()
        if parts[0]!='atividade' or len(parts)<3: return None
        rest=parts[2:]
        if rest==['previa_conflitos'] and method=='GET':
            estado.previas_pedidas+=1
            return envelope(estado.previa) if estado.previa else ausente()
        if rest==['divergencia','feicoes'] and method=='GET':
            from urllib.parse import parse_qs,urlsplit
            estado.feicoes_pedidas.append({k:v[-1] for k,v in parse_qs(urlsplit(self.path).query).items()})
            resposta=estado.mudou_ao_redor
            if isinstance(resposta,int):
                textos={404:'A atividade não tem clone vivo.',409:'O clone da atividade não tem pai.',
                        503:'Serviço de versionamento indisponível.'}
                return self._send(resposta,{'version':'3.58.0','success':False,'message':textos.get(resposta,'Falha.')}) or True
            return envelope(resposta) if resposta is not None else ausente()
        if rest==['divergencia'] and method=='GET':
            estado.divergencias_pedidas+=1
            if estado.divergencia==409:
                return self._send(409,{'version':'3.56.0','success':False,'message':'A atividade não tem clone vivo.'}) or True
            return envelope(estado.divergencia) if estado.divergencia else ausente()
        if rest[:1]!=['sessao'] or not estado.rotas_sessao_sap: return None if rest[:1]!=['sessao'] else ausente()
        if rest==['sessao','itens'] and method=='GET':
            from urllib.parse import parse_qs,urlsplit
            q={k:v[-1] for k,v in parse_qs(urlsplit(self.path).query).items()}
            estado.itens_sap+=1
            return envelope(dict(estado.itens_da_sessao(q,estado.sessao_repo==estado.atividade,nomes=True),session_id=estado.sessao))
        if rest==['sessao','decisoes'] and method=='GET':
            return envelope({'decisions':estado.decisoes_da_sessao()})
        if rest==['sessao','cursor'] and method=='PUT':
            estado.cursor={'class':body.get('class'),'dsg_id':body.get('dsg_id')}; estado.cursores.append(('sap',dict(estado.cursor)))
            return envelope({'cursor':estado.cursor})
        if len(rest)==5 and rest[:2]==['sessao','itens'] and rest[4]=='revisao' and method=='PUT':
            return self._revisar(rest[2],rest[3],body,'sap',envelope)
        return ausente()

    def _revisar(self,dataset,identity,body,via,send):
        from urllib.parse import unquote
        estado=self.estado; dataset=unquote(dataset); identity=unquote(identity)
        item=next((i for i in estado.items if i['dataset']==dataset and i['feature_id']==identity),None)
        if item is None: return self._send(404,{'error':'Item ausente na sessão.'}) or True
        review={'reviewed':bool(body.get('reviewed')),'note':body.get('note'),'by':str(uuid.UUID(int=1)),'nome':'Sd Teste',
                'at':'2026-12-03T15:00:00Z'}
        item['review']=review; estado.revisoes.append((via,dataset,identity,dict(review)))
        return send({'review':review})

    def _excecao(self,method,path,body):
        """A exceção de escopo do SAP 3.68.0 (`/api/versionamento/atividade/:id/excecao_escopo`)."""
        estado=self.estado
        if not estado.rota_excecao:
            return self._send(404,{'message':'Rota ausente no servidor falso: '+path})
        if method=='GET':
            # Como `excecao.listarComAcesso`: {atividade_id, excecoes}.
            return self._send(200,{'version':'3.68.0','success':True,'message':'ok',
                                   'dados':{'atividade_id':101,'excecoes':copy.deepcopy(estado.excecoes)}})
        estado.excecoes_pedidas.append(copy.deepcopy(body))
        if estado.recusar_excecao:
            status,codigo,frase=estado.recusar_excecao
            return self._send(status,{'version':'3.68.0','success':False,'codigo':codigo,'message':frase})
        classe=str((body or {}).get('classe') or ''); justificativa=str((body or {}).get('justificativa') or '').strip()
        if len(justificativa)<10:
            return self._send(400,{'version':'3.68.0','success':False,
                                   'message':'A justificativa da exceção de escopo precisa de ao menos 10 caracteres: ela vai à '
                                             'reconfirmação com cada feição editada na classe.'})
        if classe not in estado.lote_specs:
            return self._send(409,{'version':'3.68.0','success':False,'codigo':'classe_fora_do_lote',
                                   'message':'O clone do lote não tem a classe '+classe+'. Nada foi alterado.'})
        existente=next((x for x in estado.excecoes if x['classe']==classe),None)
        if existente is not None:
            # Como `excecao.registrar`: o pedido repetido não grava de novo.
            return self._send(200,{'version':'3.68.0','success':True,'message':'Classe '+classe+' liberada na atividade',
                                   'dados':{'excecao':copy.deepcopy(existente),'excecoes':copy.deepcopy(estado.excecoes),
                                            'ja_registrada':True,'recebida':True,'ampliacao':None,'permissoes':None,'aviso':None}})
        # `clone_extend`: a classe chega ao clone da atividade com as feições do lote que tocam a UT.
        x0,y0,x1,y1=estado.ut_bbox
        dentro=[f for f in estado.lote_features[classe].values() if f.get('geometry') and
                not (lambda b:b[2]<x0 or b[0]>x1 or b[3]<y0 or b[1]>y1)(_bounds(f['geometry']))]
        registro={'id':len(estado.excecoes)+1,'atividade_id':101,'classe':classe,'justificativa':justificativa,
                  'usuario_uuid':str(uuid.UUID(int=1)),'data':'2026-12-14T21:00:00Z'}
        if estado.excecao_adiada:
            # A exceção gravada (o INSERT vem antes da ampliação) e a ampliação para o `atualizar`.
            status,codigo,frase,com_excecao=estado.excecao_adiada
            estado.excecoes.append(registro)

            def ampliar(est,classe=classe,dentro=dentro):
                est.acrescentar_classe(copy.deepcopy(est.lote_specs[classe]),dentro)
                return {'ampliacao':{'atualizacao_id':None,'classes_recebidas':[classe],'ja_tinha':[],'feicoes':len(dentro),
                                     'avisos':[],'aguardando_lote':[]}}
            estado.ao_atualizar=ampliar
            if com_excecao:
                dados={'excecao':copy.deepcopy(registro)}
            else:
                dados={'operacao':'atualizar','etapa':'clone_extend','etapa_numero':1,'etapas_total':2,'job_id':'j-ext',
                       'estado_da_tarefa':'running','progresso':None}
            return self._send(status,{'version':'3.68.0','success':False,'codigo':codigo,'message':frase,'dados':dados})
        estado.acrescentar_classe(copy.deepcopy(estado.lote_specs[classe]),dentro)
        estado.excecoes.append(registro)
        # A resposta de `excecao.registrar`: `ampliacao` e `permissoes` no formato do Atualizar.
        dados={'excecao':copy.deepcopy(registro),'excecoes':copy.deepcopy(estado.excecoes),'ja_registrada':False,'recebida':True,
               'ampliacao':{'atualizacao_id':None,'classes_recebidas':[classe],'ja_tinha':[],'feicoes':len(dentro),'avisos':[],
                            'aguardando_lote':[]},
               'permissoes':{'mudou':True,'somente_leitura':[],'somente_leitura_atual':[],'aviso':None},
               'aviso':None}
        return self._send(200,{'version':'3.68.0','success':True,'message':'Classe '+classe+' liberada na atividade','dados':dados})

    def _lote(self,method,rest,q,body):
        """O clone do LOTE na leitura do operador (o contexto, SAP 3.68.0): só leitura."""
        estado=self.estado; key=(method,rest[0])
        if method!='GET':
            estado.escritas_no_lote.append({'method':method,'rest':list(rest),'body':copy.deepcopy(body)})
            return self._send(403,{'error':'O operador lê o clone do lote e não grava nele.'})
        revisao={'model_rev':estado.rev_lote,'model_label':estado.rotulos.get(estado.rev_lote),
                 'model_digest':str(estado.rev_lote)*64,'parent_model_rev':estado.rev_base,'model_behind':False}
        if key==('GET','datasets'):
            return self._send(200,{'datasets':list(copy.deepcopy(estado.lote_specs).values())})
        if key==('GET','model'):
            extra={'model_rev':revisao['model_rev'],'label':revisao['model_label'],'behind':False}
            if q.get('known')==estado.digest_modelo:
                return self._send(200,dict({'model':{'digest':estado.digest_modelo,'unchanged':True},'required':{}},**extra))
            return self._send(200,dict({'model':estado.model(),'required':{}},**extra))
        if key==('GET','status'):
            return self._send(200,dict({'repo_id':estado.lote,'generation':estado.lote_generation,'parent_id':None,'closed':None},
                                       **revisao))
        if rest[0] not in ('datasets','status','model','features','feature','extent') or len(rest)!=1:
            # Como `repasse.js` (LEITURA_DE_CONTEXTO): só essas leituras do lote chegam ao operador.
            estado.escritas_no_lote.append({'method':method,'rest':list(rest),'body':None})
            return self._send(403,{'error':'Leitura do clone do lote fora do contexto: '+'/'.join(rest)})
        dataset=q.get('dataset')
        if key in (('GET','extent'),('GET','features')):
            if dataset not in estado.lote_features:
                return self._send(404,{'error':'Classe '+str(dataset)+' ausente no repositório.','code':'class_not_found'})
            rows=sorted(estado.lote_features[dataset].values(),key=lambda f:f['id'])
            if key==('GET','extent'):
                boxes=[_bounds(f['geometry']) for f in rows if f.get('geometry')]
                extent=[min(b[0] for b in boxes),min(b[1] for b in boxes),max(b[2] for b in boxes),max(b[3] for b in boxes)] if boxes else None
                return self._send(200,{'generation':estado.lote_generation,'count':len(rows),'extent':extent})
            if q.get('ids'):
                wanted=set(json.loads(q['ids'])); rows=[f for f in rows if f['id'] in wanted]
            if q.get('bbox'):
                x0,y0,x1,y1=[float(v) for v in q['bbox'].split(',')]
                rows=[f for f in rows if f.get('geometry') and not (lambda b:b[2]<x0 or b[0]>x1 or b[3]<y0 or b[1]>y1)(_bounds(f['geometry']))]
            after=q.get('after') or ''
            rows=[f for f in rows if f['id']>after]
            limit=int(q.get('limit') or 500)
            nxt=rows[limit-1]['id'] if len(rows)>limit else None
            rows=rows[:limit]
            if q.get('format')=='dsgp1':
                return self._send(200,encode_page(estado.lote_specs[dataset],rows,estado.lote_generation,nxt),MEDIA_TYPE)
            return self._send(200,{'generation':estado.lote_generation,'next':nxt,'items':[{'feature':f} for f in rows]})
        return self._send(404,{'error':'Rota ausente no clone do lote do servidor falso: '+method+' '+'/'.join(rest)})

    def _service(self,method,path,q,body):
        estado=self.estado
        if path=='/info':
            return self._send(200,{'service':{'version':'falso'},'auth':'sap','identity':'sap',
                                   'capabilities':REQUIRED+['features_dsgp1','repository_model','save_violations','lineage','history_operation']+
                                                  (['session_item_meta','session_review','session_cursor','resolve_both',
                                                    'decision_history','merge_preview','divergence','save_count']
                                                   if estado.capacidades_conflito else [])+
                                                  (['save_receipt_read'] if estado.com_recibo else [])+estado.capacidades_extra,
                                   'limits':dict({'batch_operations':1000},**estado.limites)})
        parts=path.strip('/').split('/')
        if parts[0]!='repos' or len(parts)<3:
            return self._send(404,{'error':'Rota ausente.'})
        repo=parts[1]; rest=parts[2:]
        if repo not in (estado.atividade,estado.lote):
            return self._send(403,{'error':'Repositório fora do alcance do operador.'})
        if repo==estado.lote and estado.contexto is not None and rest[0]!='sessions':
            return self._lote(method,rest,q,body)
        if repo==estado.lote and rest[0]!='sessions':
            return self._send(403,{'error':'O operador só lê sessões no repositório pai.'})
        key=(method,rest[0])
        if estado.so_recibo and ((key==('GET','saves') and len(rest)==1) or (key==('GET','features') and q.get('ids'))):
            return self._send(503,{'error':'Indisponível no servidor falso (só o recibo responde).'})
        if key==('GET','saves') and len(rest)==2:
            # Recibo do salvamento (save.rs `receipt`): 200 com o status e a revisão, 404 sem recibo.
            from urllib.parse import unquote
            request_id=unquote(rest[1])
            if request_id not in estado.pedidos_salvamento:
                return self._send(404,{'error':'Pedido de salvamento '+request_id+' sem recibo neste repositório: o salvamento não chegou.'})
            return self._send(200,{'repo_id':repo,'generation':estado.generation,'request_id':request_id,'revision':'r1',
                                   'actor':str(uuid.UUID(int=1)),'at':estado.recibo_em,'message':None})
        if key==('GET','datasets'): return self._send(200,{'datasets':list(estado.specs.values())})
        revisao={}
        if estado.modelo_servidor:
            # Na integração o repositório do pacote é o lote, e o pai dele é a base.
            rev,pai=((estado.rev_lote,estado.rev_base) if getattr(estado,'papel',None)=='integracao' else
                     (estado.rev_clone,estado.rev_lote))
            revisao={'model_rev':rev,'model_label':estado.rotulos.get(rev),'model_digest':str(rev)*64,
                     'parent_model_rev':pai,'model_behind':rev<pai}
        if key==('GET','model'):
            extra={'model_rev':revisao['model_rev'],'label':revisao['model_label'],'behind':revisao['model_behind']} if revisao else {}
            if q.get('known')==estado.digest_modelo:
                return self._send(200,dict({'model':{'digest':estado.digest_modelo,'unchanged':True},'required':{}},**extra))
            return self._send(200,dict({'model':estado.model(),'required':{}},**extra))
        if key==('GET','status'):
            return self._send(200,dict({'repo_id':repo,'generation':estado.generation,'parent_id':estado.lote,'closed':None},**revisao))
        if key in (('GET','extent'),('GET','features')) and q.get('dataset') and q['dataset'] not in estado.features:
            return self._send(404,{'error':'Classe '+q['dataset']+' ausente no repositório.','code':'class_not_found'})
        if key==('GET','extent'):
            rows=list(estado.features[q['dataset']].values())
            boxes=[_bounds(f['geometry']) for f in rows if f.get('geometry')]
            extent=[min(b[0] for b in boxes),min(b[1] for b in boxes),max(b[2] for b in boxes),max(b[3] for b in boxes)] if boxes else None
            return self._send(200,{'generation':estado.generation,'count':len(rows),'extent':extent})
        if key==('GET','features') and q.get('dataset') in estado.falhar_leitura:
            return self._send(500,{'error':'Falha interna na leitura (servidor falso).','code':'internal'})
        if key==('GET','features'):
            rows,nxt=estado.page(q['dataset'],q)
            if q.get('format')=='dsgp1':
                return self._send(200,encode_page(estado.specs[q['dataset']],rows,estado.generation,nxt),MEDIA_TYPE)
            return self._send(200,{'generation':estado.generation,'next':nxt,'items':[{'feature':f} for f in rows]})
        if key==('POST','features'):
            most=estado.limites.get('body_bytes')
            if isinstance(most,int) and self.tamanho>most:
                return self._send(413,{'error':'Corpo do pedido acima de '+str(most)+' bytes.','code':'too_large'})
            return self._send(*estado.save(repo,body))
        if key==('GET','saves'):
            # O último salvamento do clone (save.rs `saves`): as identidades que tocou.
            last=estado.saves[-1] if estado.saves else None
            undo=None if last is None else {'listed':[{'dataset':last['dataset'],'id':i} for i in last['before']],
                                            'features':len(last['before']),'kind':'save','revision':last['revision']}
            return self._send(200,{'undo':undo,'undoable':None if last is None else last['revision'],
                                   'generation':estado.generation})
        if key==('GET','sessions') and len(rest)==1:
            # As sessões cujo destino é este repositório (sync_ops.rs `sessions`).
            rows=[{'id':estado.sessao,'mode':'pull' if repo==estado.atividade else 'push','state':'prepared',
                   'target_id':repo}] if repo==estado.sessao_repo else []
            return self._send(200,{'sessions':rows,'next':None})
        if key==('POST','undo'):
            status,answer=estado.undo(body)
            if estado.perder_resposta_desfazer:
                # Gravado, e a resposta se perde: a conexão cai sem nada.
                estado.perder_resposta_desfazer=False
                self.close_connection=True
                return None
            return self._send(status,answer)
        if key==('GET','history'):
            events=[e for e in estado.history if e['dataset']==q.get('dataset') and (not q.get('id') or e['feature_id']==q['id'])]
            return self._send(200,{'events':events,'next':None})
        if key==('GET','lineage'):
            found=estado.lineage.get(q.get('id'))
            successors=[{'operation':found['operation'],'kind':found['operation'],
                         'successors':[{'id':s,'alive':True} for s in found['successors']],
                         'actor':USER,'at':'2026-10-13T12:00:00Z','reason':found['reason']}] if found else []
            # `alive` e `deprecated` como o serviço real (lineage_ops.rs, Side::Both).
            alive=q.get('id') in estado.features.get(q.get('dataset'),{})
            return self._send(200,{'feature':{'dataset':q.get('dataset'),'id':q.get('id')},'alive':alive,'deprecated':bool(found),
                                   'predecessors':[],'successors':successors})
        if key==('POST','lineage') and len(rest)==2:
            answer=estado.lineage_op(rest[1],body)
            if answer[0]==200 and getattr(estado,'cair_linhagem',0):
                # A queda depois do commit e antes da resposta (o ponto
                # `antes_de_responder` do serviço real): grava e fecha a conexão.
                estado.cair_linhagem-=1
                self.close_connection=True
                return None
            return self._send(*answer)
        if rest[0]=='sessions' and len(rest)>=2 and rest[1]==estado.sessao and repo==estado.sessao_repo:
            # A sessão do PULL mora no clone (destino): `ours` é o que a
            # atividade gravou e `theirs` o lote, como o serviço real responde
            # (medido no roteiro de ponta a ponta do controle_acervo). A do
            # merge mora no lote, com os lados ao contrário.
            pull=repo==estado.atividade
            if method=='GET' and len(rest)==2:
                conflicts=sum(1 for i in estado.items if i['status']=='conflict')
                return self._send(200,{'id':estado.sessao,'mode':'pull' if pull else 'push','state':'prepared',
                                       'target_id':repo,'source_id':estado.lote if pull else estado.atividade,
                                       'counts':{'conflict':conflicts} if conflicts else {},'cursor':estado.cursor})
            if method=='GET' and rest[2:]==['items']:
                return self._send(200,estado.itens_da_sessao(q,pull))
            if method=='GET' and len(rest)==6 and rest[2]=='items' and rest[5]=='geometry':
                # A geometria adiada de um item (sync_ops.rs `item_geometry`), um lado com `side`.
                from urllib.parse import unquote
                found=estado.geometrias_item.get((unquote(rest[3]),unquote(rest[4])))
                if found is None: return self._send(404,{'error':'Item ausente na sessão.','code':'not_found'})
                sides=('base','ours','theirs','result')
                if q.get('side') is not None and q['side'] not in sides:
                    return self._send(400,{'error':'side deve ser base, ours, theirs ou result.'})
                answer={'dataset':unquote(rest[3]),'feature_id':unquote(rest[4]),'encoding':'wkb_base64'}
                for side in sides:
                    if q.get('side') in (None,side):
                        geometry=found.get(side)
                        answer[side]=base64.b64encode(wkb_de(geometry)).decode('ascii') if geometry else None
                return self._send(200,answer)
            if method=='PUT' and rest[2:]==['cursor']:
                estado.cursor={'class':body.get('class'),'dsg_id':body.get('dsg_id')}; estado.cursores.append(('servico',dict(estado.cursor)))
                return self._send(200,{'cursor':estado.cursor})
            if method=='PUT' and len(rest)==6 and rest[2]=='items' and rest[5]=='review':
                return self._revisar(rest[3],rest[4],body,'servico',lambda answer:self._send(200,answer))
            if method=='GET' and rest[2:]==['decisions']:
                return self._send(200,{'decisions':estado.decisoes_da_sessao()})
            if method=='POST' and rest[2:]==['resolve'] and body.get('choice')=='both':
                # "Ficar com as duas" (contrato de 2026-12-03): só na inclusão concorrente.
                item=next(i for i in estado.items if i['feature_id']==body['id'] and i['dataset']==body['dataset'])
                inclusion=item.get('base') is None and any(c.get('reason')=='concurrent_insert' for c in item.get('conflicts') or [])
                if 'result' in body or 'delete' in body:
                    return self._send(400,{'error':'choice "both" não leva result nem delete.'})
                if not estado.aceita_ambas or not inclusion:
                    return self._send(400,{'error':'Escolha "both" só vale na inclusão concorrente.' if estado.aceita_ambas else
                                           'Parâmetro choice desconhecido.'})
                if body['id'] in estado.ambas_fora:
                    estado.resolucoes_recusadas.append(body)
                    return self._send(409,{'error':'Resolução recusada: '+body['dataset']+' '+body['id']+': ficar com as duas versões exige '
                                           'um dos lados dentro da seleção do destino, e as duas inclusões estão fora dela','code':'selection'})
                novo=_id(); renumbered={'from':body['id'],'to':novo}
                if not estado.sem_lado:
                    lado=item.get('both_renumbers') or 'theirs'
                    renumbered['side']=INVERSO[lado] if repo==estado.atividade else lado
                item['status']='resolved'; item['result']=item['ours']; estado.registrar_decisao(body,renumbered)
                return self._send(200,{'resolved':True,'id':body['id'],'renumbered':renumbered})
            if method=='POST' and rest[2:]==['resolve'] and body.get('id') in estado.recusar_resolve:
                estado.resolucoes_recusadas.append(body)
                return self._send(409,{'error':'Resolução recusada pelo modelo do repositório (servidor falso).'})
            if method=='POST' and rest[2:]==['resolve']:
                # Como o serviço real: `reason` ausente é 404 (sync_ops.rs `resolve`),
                # e o que não é texto, ou é texto em branco, 409 (exchange.rs `resolve`).
                if 'reason' not in body:
                    return self._send(404,{'error':'Parâmetro ausente: reason.','code':'missing_parameter'})
                if not isinstance(body['reason'],str) or not body['reason'].strip():
                    estado.resolucoes_recusadas.append(body)
                    return self._send(409,{'error':'Justificativa obrigatória para resolução.'})
                item=next(i for i in estado.items if i['feature_id']==body['id'] and i['dataset']==body['dataset'])
                # Depreciação (`lineage_ops.resolution_refusal`): toda resolução que mantém a feição
                # recusa 409, com a geometria corrigida ou não; só a feição ausente passa.
                depreciacao=item.get('only_absent') or any(str(c.get('reason') or '').split(':',1)[0] in
                                                           ('deprecate_update','deprecate_delete','concurrent_deprecation')
                                                           for c in item.get('conflicts') or [])
                if depreciacao and not body.get('delete'):
                    estado.resolucoes_recusadas.append(body)
                    return self._send(409,{'error':'Resolução recusada: '+body['dataset']+'/'+body['id']+'. A feição foi '
                                           'depreciada de um dos lados. A depreciação não se desfaz por resolução. Aceite a '
                                           'depreciação (resultado ausente: delete verdadeiro, sem result) e refaça a alteração '
                                           'nas feições sucessoras; se a operação de linhagem é deste clone e ainda não foi '
                                           'integrada, desfaça o salvamento dela e prepare a troca de novo.'})
                # Fase 4 (D2, `exchange.rs`): o lado gravado numa revisão anterior, cuja geometria não
                # cabe na classe atual, não se escolhe como está (os lados na orientação guardada).
                for lado in item.get('geometry_as_recorded') or []:
                    gravada=(item.get(lado) or {}).get('geometry'); resultado=body.get('result') or {}
                    pedida=resultado.get('geometry')
                    if pedida is None and resultado.get('geometry_wkb'):
                        pedida=geojson_de_wkb(base64.b64decode(resultado['geometry_wkb'],validate=True))
                    if gravada and pedida and json.dumps(gravada,sort_keys=True)==json.dumps(pedida,sort_keys=True) and not body.get('delete'):
                        estado.resolucoes_recusadas.append(body)
                        return self._send(400,{'error':'Resolução recusada: '+body['dataset']+'/'+body['id']+': o lado escolhido ('+lado+
                                               ') foi gravado numa revisão anterior do modelo e a geometria dele não cabe na classe '
                                               'atual (um Multi* de várias partes depois do corte por partes, ou uma geometria que '
                                               'colapsa na precisão nova); escolhê-lo gravaria a feição sem geometria. Escreva o '
                                               'resultado com a geometria corrigida, ou aceite a ausência.'})
                item['status']='resolved'; item['result']=body['result']; estado.decisoes.append(body)
                return self._send(200,{'resolved':True})
        return self._send(404,{'error':'Rota ausente no servidor falso: '+method+' '+path})


INVERSO={'ours':'theirs','theirs':'ours'}


def iniciar(modo='versionado'):
    """Sobe o servidor em thread, no loopback e em porta livre. Devolve (servidor, estado, url base)."""
    estado=Estado(modo)
    handler=type('H',(Handler,),{'estado':estado})
    server=ThreadingHTTPServer(('127.0.0.1',0),handler)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    return server,estado,'http://127.0.0.1:'+str(server.server_address[1])


def checar_codificador(decode):
    """O codificador deste servidor contra o decodificador do plugin: devolve as feições lidas."""
    estado=Estado()
    spec=estado.specs['cobter_massa_dagua_a']; rows=sorted(estado.features['cobter_massa_dagua_a'].values(),key=lambda f:f['id'])
    page=decode(encode_page(spec,rows,estado.generation,None))
    assert [i['feature']['id'] for i in page['items']]==[f['id'] for f in rows]
    assert page['items'][0]['feature']['geometry']['coordinates']==rows[0]['geometry']['coordinates']
    assert page['items'][0]['feature']['properties']==rows[0]['properties']
    return page
