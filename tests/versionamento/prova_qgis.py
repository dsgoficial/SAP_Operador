"""Prova do SAP Operador com o versionamento, no QGIS 4 real e sem interface.

Roda o plugin de verdade (controladores, provedor `dsgversioning`, algoritmos
reais do DsgTools) contra o servidor falso deste diretório. Nenhum sistema
real é tocado: o servidor sobe no loopback, em porta livre, só durante a prova.

Uso (Windows, QGIS 4.0.0):
    set QT_QPA_PLATFORM=offscreen
    set DSGTOOLS_PATH=<pasta que contém o pacote DsgTools>
    "<QGIS>\\bin\\python-qgis.bat" prova_qgis.py <cenario> <saida.json> [<pasta que contém o pacote SAP_Operador>]

Cenários:
- `versionado`: carrega a atividade do tipo 4 pelo provedor, confere
  `uri().schema()/table()`, domínios do modelo, estilos, apelidos, ações,
  regras de formatação, temas e estatística de regras (algoritmos reais do
  DsgTools, sem mudança neles), o filtro de subfase, a leitura pela página
  DSGP/1, a grade de revisão gravada pelo provedor (com a recusa da etapa
  mostrada antes), a lista de rotinas sem FME (com e sem a chave `fme` na
  resposta do servidor), o insumo de banco PostGIS recusado, edita e salva,
  recebe recusa por campo (`permission`), desfaz, divide, funde, lê o
  histórico e finaliza com 409, resolve o conflito na tela e finaliza de novo.
  Dividir e fundir sem motivo são recusados no formulário e em
  `split()`/`fuse()`, sem pedido ao serviço; com motivo, ele chega aparado.
  A justificativa da resolução: "Manter o meu", "Manter o deles" e a
  depreciação sem ela gravam com o nome da decisão ("... (sem justificativa)"),
  e o valor digitado em "Editar" com justificativa em branco é recusado na
  tela, sem pedido ao serviço.
  O pacote é lido com `tipo_dado_producao_id` = 4 e depois sem ele, sem
  `configuracao_producao` e sem `login_info` (o servidor 3.38.0 em diante), e
  a senha do SAP não entra no pacote.
- `recusa`: o servidor antigo manda atividade do tipo 2 (PostGIS fictício),
  3, 1, ou do tipo 4 sem a seção `versionamento`. O plugin (4.4.0, só a base
  versionada) recusa cada uma com o motivo, sem exceção, sem painel, sem
  camada e sem chamada de processing, ao abrir a atividade, no projeto
  reaberto, pelo outro plugin (`loadDockWidgetExternally`) e no
  carregamento; o pacote sem o tipo e com a base versionada é aceito.
- `gerente` (4.5.0, "Abrir Atividade do Operador" no SAP Gerente): SEM login
  neste plugin, `main.startPluginExternally(pacote, sessao)` abre a atividade
  com o servidor e o token da sessão (o servidor falso vê o Bearer dela em todo
  pedido ao repasse), as camadas abrem só para ver (sem capacidade de edição,
  `startEditing` recusado, escrita direta no provedor recusada sem pedido, o
  painel sem Finalizar, Reportar, Desfazer, Dividir e Fundir, sem
  microcontrole e sem grade de revisão gravada) e acompanham a geração: o
  falso muda uma feição e sobe a geração, e a camada mostra o estado novo sem
  ninguém recarregar. Depois, com o login do plugin e SEM sessão, o caminho
  antigo: camadas editáveis, sem `somente_leitura` no endereço.
- `moldura` (4.5.0): a unidade de trabalho vem em EPSG:31982 e a camada
  versionada em 4674. A feição adquirida dentro da UT fica, a de fora sai com
  "fora da moldura"; a geometria mudada para dentro fica e a mudada para fora é
  desfeita. O código anterior comparava a moldura em UTM com a feição em graus
  e apagava também a de dentro.
- `conflitos` (4.5.0): a tela de conflitos campo a campo (meu, deles e editar
  por campo, a geometria à parte, a exclusão, os atalhos, a depreciação, a
  geometria inválida, o lado do operador no pull e no merge, a prévia no mapa
  em EPSG:31982 e o tamanho que cabe na tela), "Atualizar com o lote" (recusa
  com buffer não salvo, 409 que abre os conflitos, sucesso que relê a camada) e
  "Conflitos pendentes" (pela rota do SAP e, sem ela, pelo clone). A revisão do
  modelo (4.10.0): o painel mostra a do clone, a do lote e a da base, com o selo
  ATRASADO só no clone atrás do lote; o Atualizar sobe o clone e diz de qual
  revisão para qual; o 409 `modelo_com_perda` pede o aceite com motivo e repete
  o pedido com `aceitar_perda`.
- `salvamento` (4.5.0): edição sobre geração vencida (a tela de sobreposição
  lista o campo que o serviço também mudou), o salvamento sem resposta
  (registro no perfil que sobrevive ao fechamento, aviso ao reabrir se chegou
  ou não, repetição com o mesmo request_id noutra instância do provedor), a
  frase própria do 409 `request_reused`, o desfazer com marcas de revisão
  pendentes na grade (não bloqueiam e ficam no buffer) e a senha fora do
  projeto (D6).
- `desfazer` (4.5.0, decisão do chefe de 2026-12-05, janela J5b): o desfazer
  cuja resposta se perde e o operador repete, pelo painel, pelo botão e pelo
  provedor. O desfazer nomeia o salvamento (`revision`), o alvo sem resposta
  fica no perfil e a repetição recebe o recibo do primeiro (`replayed`) em vez
  de desfazer o salvamento anterior; o alvo que não é mais o último é recusado
  com `undo_target_moved` e nada se desfaz; um salvamento novo apaga o alvo.
- Ferramenta de conflito (obra F1 a F4, dezembro de 2026) e o recibo do
  salvamento, em `prova_conflitos.py` (o mesmo comando, com o nome do cenário):
  `arvore_e_teclado`, `justificativa_ao_descartar`, `mudar_decisao`,
  `ambas_na_inclusao`, `ambas_lado_renumerado`, `sentido_inverter`, `editar_no_mapa`,
  `validacao_bloqueia`, `aplicar_filtrados`, `revisado_persistente`,
  `divergencia_e_previa`, `presenca`, `somente_leitura` e `recibo`; e o painel
  encaixado (decisões do chefe de 2026-12-11): `painel_encaixado`,
  `resultado_composto`, `mudou_ao_redor` e `finalizar_pelo_painel`; e o
  acompanhamento do versionamento (obra de 2026-12-11): `composto_automatico`,
  `divergencia_por_classe`, `presenca_ao_iniciar`, `motivos_do_complementar` e
  `revisao_so_nas_etapas_de_revisao`, com as capturas em
  `SAP_PROVA_CAPTURA`. Cada um diz no cabeçalho como reprova o código anterior.
- Pendências decididas pelo chefe em 2026-12-05, em `prova_pendencias.py` (o
  mesmo comando, com o nome do cenário): `fila_vazia` (D8),
  `estatistica_regras` (D10), `finalizar_sem_salvar`, `microcontrole_fila`
  (J14/D9), `tempo_limite` (D7) e `caminho_longo`; e os quatro achados que
  o chefe mandou entrar: `troca_de_atividade`, `linhagem_depois_da_queda`
  e `linhagem_servico_antigo` (J6, com o `not_alive` e com o `conflict`),
  `microcontrole_chave`, `sessao_pendente_por_data` e o verificador real na
  `fila_vazia`.
- A operação que continua no servidor (decisão do chefe de 2026-12-06), em
  `prova_andamento.py` (o mesmo comando, com o nome do cenário):
  `espera_finalizar`, `parar_de_esperar`, `parar_na_fila`, `recusa_aviso`,
  `sem_sessao_nao_abre_conflitos` e `atualizar_com_a_base` (a integração do
  lote diz "Atualizar com a base", decisão do chefe de 2026-12-07).
- A recarga dos campos (obra "o motor de versionamento versiona o modelo", fase 2,
  4.11.0), em `prova_evolucao.py` (o mesmo comando, com o nome do cenário):
  `recarga_campos` (campo novo na camada aberta, edição pendente que sobrevive,
  classe nova pelo pacote relido) e `classe_recebida` (P12: a classe cadastrada
  chega à atividade em curso no Atualizar e carrega; a edição pendente em outra
  camada sobrevive; o campo novo da camada de apontamento nasce somente leitura).
  Na fase 3 (roteiro declarado, 4.12.0), no mesmo arquivo: `perda_atualizar` (a
  perda medida antes, não aceita e aceita no diálogo real, o recibo, a camada com
  edição pendente parada no modelo de antes e a guarda do salvamento) e
  `perda_finalizar` (a recusa `script_invalid` com as pendências, o Finalizar sem
  aceite e com a medida que mudou na aplicação). Na linha de produção editável
  (4.14.0), no mesmo arquivo: `escrita_perdida` (a camada que o gerente tira da
  subfase trava no Atualizar, a com edição não salva espera o operador, a posta de
  volta se libera, o projeto reaberto e o Finalizar) e `escrita_perdida_conflito` (o
  `permissoes` no 409 do Atualizar e do Finalizar).
- Os três modos de produção (4.15.0, SAP 3.68.0), em `prova_modos.py` (o mesmo comando,
  com o nome do cenário): `contexto` (as classes do clone do lote somente leitura, no grupo
  "Contexto (somente leitura)", com o snapping, e a classe editável sem a área de edição no
  contexto), `liberar_camada` (a exceção de escopo: a classe liberada abre editável do clone
  da atividade, e o contexto dela perde a área de edição; relida numa sessão nova) e
  `liberar_recusa` (a justificativa curta, a recusa do SAP, o SAP sem a rota e a atividade só
  para ver) e `liberar_adiada` (a exceção gravada com a entrega ao clone para depois: o 409
  `operacao_em_andamento` e o erro com `dados.excecao`, e a camada que abre no Atualizar).
- A produção avulsa (4.17.0, SAP 3.81.0), em `prova_avulsa.py` (o mesmo comando, com o nome
  do cenário): `avulsa_cartao` (o cartão, Pausar, Finalizar e a próxima), `avulsa_recusa`
  (as recusas do SAP e o cartão relido), `avulsa_troca` (da base para a avulsa e de volta),
  `avulsa_tile` (a anotação, que é do DSGEdit) e `avulsa_servidor_antigo` (sem as rotas novas).
- Teto de uma geometria (decisão do chefe de 2026-12-05), em `prova_teto.py`
  (o mesmo comando, com o nome do cenário): `teto_leitura`,
  `teto_falha_leitura`, `teto_salvamento` e `teto_conflito`.
- Uma parte por feição (decisão do chefe da DGEO de 2026-12-16), em `prova_parte.py`
  (o mesmo comando, com o nome do cenário): `parte_nova` (a feição nova de duas partes
  vira duas feições), `parte_existente` (a existente editada em duas partes vai a
  `lineage/split`), `parte_recusa` (a recusa `multipart_not_allowed` diz o que fazer) e
  `parte_desfazer` (o desfazer do salvamento que dividiu é recusado, e o seguinte desfaz).
- Salvamento em partes, tudo ou nada com retomada (decisão do chefe de
  2026-12-05), em `prova_partes.py`, contra o serviço REAL (o binário
  `dsg-service` em modo SAP, endereço e token pelo ambiente; o modo de rodar
  está no cabeçalho dela): `partes_inteiro`, `partes_operacoes`,
  `partes_morte` e `partes_recusa`.
Cada verificação nova diz, no texto da função, como reprova o código anterior.

Sem o terceiro argumento, o plugin é o deste repositório. Para reprovar o
estado anterior, extraia o HEAD (`git archive HEAD`) numa pasta chamada
SAP_Operador e passe a pasta-mãe dela.
"""
import inspect
import json
import os
import sys
import traceback
from pathlib import Path

os.environ.setdefault('QT_QPA_PLATFORM','offscreen')

HERE=Path(__file__).resolve().parent
SCENARIO=sys.argv[1]
OUTPUT=Path(sys.argv[2])
PLUGIN_PARENT=Path(sys.argv[3]).resolve() if len(sys.argv)>3 else HERE.parents[2]

from qgis.core import QgsApplication  # noqa: E402

app=QgsApplication([],True)
app.initQgis()

log={'cenario':SCENARIO,'plugin':str(PLUGIN_PARENT.name),'checks':{},'processing':[],'mensagens':[]}


def check(name,condition,detail=None):
    log['checks'][name]={'ok':bool(condition),'detalhe':detail}
    if not condition:
        raise AssertionError(name+(': '+str(detail) if detail is not None else ''))


def main():
    sys.path.insert(0,str(PLUGIN_PARENT))
    sys.path.insert(0,str(HERE))
    # O registro do salvamento sem resposta (J3) nunca no perfil do QGIS de quem roda a prova.
    import tempfile
    os.environ['SAP_VERSIONAMENTO_PENDENTES']=tempfile.mkdtemp(prefix='sap-pendentes-')
    from qgis.testing import mocked
    import qgis.utils
    iface=mocked.get_iface()
    qgis.utils.iface=iface
    from qgis import processing as _qp  # noqa: F401
    from qgis.core import QgsProject,QgsVectorLayer,QgsFeature,QgsGeometry,Qgis,QgsDataSourceUri
    from qgis.PyQt import QtWidgets
    sys.path.insert(0,os.path.join(QgsApplication.prefixPath(),'python','plugins'))
    from processing.core.Processing import Processing
    Processing.initialize()
    dsgtools=os.environ.get('DSGTOOLS_PATH')
    if not dsgtools: raise SystemExit('Defina DSGTOOLS_PATH (pasta que contém o pacote DsgTools).')
    sys.path.insert(0,dsgtools)
    from DsgTools.core.DSGToolsProcessingAlgs.dsgtoolsProcessingAlgorithmProvider import DSGToolsProcessingAlgorithmProvider
    dsgProvider=DSGToolsProcessingAlgorithmProvider()
    QgsApplication.processingRegistry().addProvider(dsgProvider)

    # Caixas de mensagem modais não bloqueiam a prova: viram registro.
    def note(kind):
        def show(parent,title,text,*args,**kwargs):
            log['mensagens'].append({'tipo':kind,'titulo':title,'texto':str(text)})
            return QtWidgets.QMessageBox.StandardButton.Ok
        return show
    for kind in ('critical','information','warning'):
        setattr(QtWidgets.QMessageBox,kind,staticmethod(note(kind)))
    QtWidgets.QMessageBox.question=staticmethod(lambda *a,**k:QtWidgets.QMessageBox.StandardButton.Yes)

    import servidor_falso
    server,estado,url=servidor_falso.iniciar('recusa' if SCENARIO=='recusa' else 'versionado')

    import processing
    realRun=processing.run
    project=QgsProject.instance()

    def layerName(value):
        layer=project.mapLayer(value) if isinstance(value,str) else None
        return 'camada:'+layer.name() if layer is not None else value

    def normalize(value):
        if isinstance(value,dict): return {k:normalize(v) for k,v in value.items()}
        if isinstance(value,list): return [normalize(v) for v in value]
        if isinstance(value,str): return layerName(value)
        return value

    def recordingRun(algorithm,parameters,*args,**kwargs):
        algorithmId=algorithm if isinstance(algorithm,str) else algorithm.id()
        entry={'alg':algorithmId,'params':normalize(parameters)}
        log['processing'].append(entry)
        if SCENARIO=='recusa':
            # Nada deve chegar aqui; o rastro é a prova, e o algoritmo não roda
            # (o plugin anterior pediria o banco fictício).
            return {'OUTPUT':[]}
        return realRun(algorithm,parameters,*args,**kwargs)
    processing.run=recordingRun

    from SAP_Operador.modules.qgis.qgisApi import QgisApi
    from SAP_Operador.modules.sap.controllers.remoteSapCtrl import RemoteSapCtrl
    from SAP_Operador.controllers.remoteProdToolsDockCtrl import RemoteProdToolsDockCtrl
    from SAP_Operador.modules.dsgTools.factories.processingQgisFactory import ProcessingQgisFactory

    class Recorder:
        def __init__(self,name): self.name=name
        def __getattr__(self,attribute):
            def call(*args,**kwargs):
                log.setdefault('stubs',[]).append(self.name+'.'+attribute)
                return Recorder(self.name+'.'+attribute)
            return call

    class Database:
        def createPostgres(self,*args):
            log['banco']=[str(a) for a in args]
            return self
        def getAttributeValueMap(self,name,schema):
            return {'tipo_massa_dagua':{'Lago (1)':1}} if name=='cobter_massa_dagua_a' else {}

    from SAP_Operador.modules.dsgTools.toolbarLaunchers.reviewToolbar import ReviewToolBar

    class ReviewToolBarDaProva(ReviewToolBar):
        # O ReviewToolBar do plugin (grava a grade nova na camada); só a barra
        # do DsgTools, que pede a interface, é trocada por um registro.
        def getTool(self):
            class Barra:
                def setState(self,**kwargs):
                    log.setdefault('revisao',[]).append({k:(v.name() if hasattr(v,'name') else v) for k,v in kwargs.items()})
            return Barra()

    class Tools:
        def getTool(self,name,controller):
            log.setdefault('ferramentas',[]).append(name)
            if name=='ReviewToolBar' and SCENARIO=='versionado':
                return ReviewToolBarDaProva(controller)
            return Recorder(name)

    qgisApi=QgisApi(); qgisApi.load=lambda:None
    # A ação "Mostrar feição" pede a janela principal como QObject pai; o iface
    # simulado não é um. Fica registrada a chamada, igual nos dois cenários.
    qgisApi.loadLayerActions=lambda layerIds:log.setdefault('acoes_de_camada',[]).append(sorted(layerName(i) for i in layerIds))
    try:
        from SAP_Operador.modules import versionamento
        versionamento.registrar(iface)
        log['registro']='modules.versionamento.registrar'
    except ImportError as error:
        log['registro']='ausente: '+str(error)
    sap=RemoteSapCtrl(qgisApi)
    kwargs=dict(sap=sap,qgis=qgisApi,processingFactoryDsgTools=ProcessingQgisFactory(),
                prodToolsSettings=Recorder('settings'),toolFactoryDsgTools=Tools())
    parameters=inspect.signature(RemoteProdToolsDockCtrl.__init__).parameters
    if 'databaseFactory' in parameters:
        kwargs['databaseFactory']=Database()  # plugin anterior à 4.4.0, para reprovar o estado anterior
    if 'fme' in parameters:
        kwargs['fme']=Recorder('fme')  # plugin anterior à 4.3.0, para reprovar o estado anterior
    ctrl=RemoteProdToolsDockCtrl(**kwargs)
    if SCENARIO=='gerente':
        # Sem login neste plugin: o servidor e o token vêm da sessão do outro plugin.
        gerente(ctrl,estado,url,project,qgisApi,iface)
        return
    if SCENARIO=='salvamento':
        # Projeto anterior à 4.5.0: a senha do SAP em base64 numa variável do projeto (D6).
        qgisApi.setProjectVariable('productiontools:password','senha-de-teste')
    check('login',ctrl.authUser(servidor_falso.USER,'senha-de-teste',url))
    import prova_conflitos
    import prova_teto
    import prova_parte
    import prova_pendencias
    import prova_andamento
    import prova_evolucao
    import prova_modos
    import prova_avulsa
    if SCENARIO in prova_avulsa.SCENARIOS:
        prova_avulsa.run(SCENARIO,check,log,dict(ctrl=ctrl,sap=sap,estado=estado,iface=iface,project=project,
                                                 qgisApi=qgisApi,servidor_falso=servidor_falso,url=url))
        return
    if SCENARIO in prova_modos.SCENARIOS:
        # O contexto e a exceção de escopo (os três modos de produção, 4.15.0): prova_modos.py.
        prova_modos.run(SCENARIO,check,log,dict(ctrl=ctrl,sap=sap,estado=estado,iface=iface,project=project,
                                                qgisApi=qgisApi,servidor_falso=servidor_falso,url=url))
        return
    if SCENARIO in prova_evolucao.SCENARIOS:
        # A recarga dos campos (fase 2 da evolução do modelo): prova_evolucao.py.
        prova_evolucao.run(SCENARIO,check,log,dict(ctrl=ctrl,sap=sap,estado=estado,iface=iface,project=project,
                                                   qgisApi=qgisApi,servidor_falso=servidor_falso,url=url))
        return
    if SCENARIO in prova_andamento.SCENARIOS:
        # A operação que continua no servidor (decisão do chefe de 2026-12-06): prova_andamento.py.
        prova_andamento.run(SCENARIO,check,log,dict(ctrl=ctrl,sap=sap,estado=estado,iface=iface,project=project,
                                                    qgisApi=qgisApi,servidor_falso=servidor_falso,url=url))
        return
    if SCENARIO in prova_pendencias.SCENARIOS:
        # Pendências decididas pelo chefe em 2026-12-05 (D7, D8, D10, J14/D9, caminho longo, Finalizar): prova_pendencias.py.
        prova_pendencias.run(SCENARIO,check,log,dict(ctrl=ctrl,sap=sap,estado=estado,iface=iface,project=project,
                                                     qgisApi=qgisApi,servidor_falso=servidor_falso,url=url))
        return
    if SCENARIO in prova_teto.SCENARIOS:
        # Teto de uma geometria (2026-12-05): os limites do serviço novo antes de abrir a atividade.
        prova_teto.preparar(SCENARIO,estado,servidor_falso)
        ctrl.sapActivity=sap.getActivity()
        ctrl.loadActivityLayers()
        layers={layer.name():layer for layer in project.mapLayers().values() if isinstance(layer,QgsVectorLayer) and layer.name()!='moldura'}
        prova_teto.run(SCENARIO,check,log,dict(ctrl=ctrl,sap=sap,estado=estado,layers=layers,iface=iface,project=project,
                                               qgisApi=qgisApi,servidor_falso=servidor_falso))
        return
    if SCENARIO in prova_parte.SCENARIOS:
        # Uma parte por feição (2026-12-16): a classe em MultiPolygon e o serviço com a regra antes de abrir.
        prova_parte.preparar(SCENARIO,estado,servidor_falso)
        ctrl.sapActivity=sap.getActivity()
        ctrl.loadActivityLayers()
        layers={layer.name():layer for layer in project.mapLayers().values() if isinstance(layer,QgsVectorLayer) and layer.name()!='moldura'}
        prova_parte.run(SCENARIO,check,log,dict(ctrl=ctrl,sap=sap,estado=estado,layers=layers,iface=iface,project=project,
                                                qgisApi=qgisApi,servidor_falso=servidor_falso))
        return
    if SCENARIO in prova_conflitos.SCENARIOS:
        # Ferramenta de conflito (obra F1 a F4) e o recibo do salvamento: prova_conflitos.py.
        if SCENARIO=='recibo': estado.com_recibo=True
        ctrl.sapActivity=sap.getActivity()
        ctrl.loadActivityLayers()
        layers={layer.name():layer for layer in project.mapLayers().values() if isinstance(layer,QgsVectorLayer) and layer.name()!='moldura'}
        prova_conflitos.run(SCENARIO,check,log,dict(ctrl=ctrl,sap=sap,estado=estado,layers=layers,iface=iface,project=project,
                                                    qgisApi=qgisApi,servidor_falso=servidor_falso))
        return
    if SCENARIO in ('conflitos','salvamento','desfazer'):
        ctrl.sapActivity=sap.getActivity()
        ctrl.loadActivityLayers()
        layers={layer.name():layer for layer in project.mapLayers().values() if isinstance(layer,QgsVectorLayer) and layer.name()!='moldura'}
        {'conflitos':conflitos,'salvamento':salvamento,'desfazer':desfazer}[SCENARIO](ctrl,sap,estado,layers,iface,project,qgisApi)
        return
    if SCENARIO=='recusa':
        recusa(ctrl,sap,estado,project,qgisApi)
        return
    if SCENARIO=='moldura':
        moldura(ctrl,sap,estado,project,iface)
        return
    ctrl.sapActivity=sap.getActivity()
    check('pacote lido (tipo 4 em dado_producao)',ctrl.sapActivity is not None and
          ctrl.sapActivity.getData()['dados']['atividade']['dado_producao'].get('tipo_dado_producao_id')==4)
    check('a senha e o login do SAP não entram no pacote da atividade',
          'senha' not in ctrl.sapActivity.getData() and 'login' not in ctrl.sapActivity.getData(),sorted(ctrl.sapActivity.getData()))
    # O servidor 3.38.0 mantém o tipo 4 por uma versão e não manda mais
    # login_info nem configuracao_producao: o plugin não depende desses campos.
    def semTipo(dados):
        dados['atividade']['dado_producao'].pop('tipo_dado_producao_id',None)
        dados['atividade']['dado_producao'].pop('configuracao_producao',None)
        dados.pop('login_info',None)
        return dados
    estado.ajuste=semTipo
    before=len(log['mensagens'])
    ctrl.sapActivity=sap.getActivity()
    check('pacote sem tipo_dado_producao_id, configuracao_producao e login_info aceito',
          ctrl.sapActivity is not None and ctrl.sapActivity.getData()['dados']['atividade']['dado_producao']=={} and
          'login_info' not in ctrl.sapActivity.getData()['dados'] and not log['mensagens'][before:],
          (ctrl.sapActivity.getData()['dados']['atividade'].get('dado_producao') if ctrl.sapActivity else None,log['mensagens'][before:]))
    # A primeira carga cria a grade de revisão e a etapa a recusa no serviço;
    # a recusa tem de chegar ao operador (gradeDeRevisao).
    estado.recusar_grade=SCENARIO=='versionado'
    ctrl.loadActivityLayers()
    layers={layer.name():layer for layer in project.mapLayers().values() if isinstance(layer,QgsVectorLayer) and layer.name()!='moldura'}
    log['camadas']={name:{'provedor':layer.providerType(),'valida':layer.isValid(),'fonte_tem_service':'service=' in layer.source()}
                    for name,layer in layers.items()}
    versionado(ctrl,sap,estado,layers,iface,project)


def recusa(ctrl,sap,estado,project,qgisApi):
    """Servidor antigo: atividade de dado de produção que não é a base
    versionada (tipos 1, 2 e 3, ou o tipo 4 sem a seção `versionamento`). O
    plugin anterior aceitava e abria o banco (tipos 2 e 3) com a credencial."""
    from qgis.core import QgsVectorLayer
    import servidor_falso
    from SAP_Operador.modules.sap.controllers.remoteSapCtrl import RemoteSapCtrl

    def tipo(numero,semLogin=False,semConfiguracao=False,versionamento=False):
        def ajustar(dados):
            if numero is None: dados['atividade']['dado_producao'].pop('tipo_dado_producao_id',None)
            else: dados['atividade']['dado_producao']['tipo_dado_producao_id']=numero
            if semLogin: dados.pop('login_info',None)
            if semConfiguracao: dados['atividade']['dado_producao'].pop('configuracao_producao',None)
            if versionamento:
                dados['versionamento']={'repo_id':estado.atividade,'servico':servidor_falso.SERVICE,'papel':'atividade',
                                        'datasets':[{'schema':'edgv','nome':n,'dataset':n} for n in estado.specs]}
            return dados
        return ajustar

    def criticas(before):
        return [m['texto'] for m in log['mensagens'][before:] if m['tipo']=='critical']

    variantes=[
        ('tipo 2 (banco PostGIS com controle de permissões, com login_info)',tipo(2),'tipo 2'),
        ('tipo 3 (banco PostGIS, senha do SAP como credencial)',tipo(3,semLogin=True),'tipo 3'),
        ('tipo 1 (dado não controlado pelo SAP)',tipo(1,semLogin=True,semConfiguracao=True),'tipo 1'),
        ('tipo 4 sem a seção versionamento',tipo(4,semLogin=True,semConfiguracao=True),'não enviou a base versionada'),
    ]
    resultados={}
    for nome,ajuste,trecho in variantes:
        estado.ajuste=ajuste
        before=len(log['mensagens'])
        try:
            model=sap.getActivity(); erro=None
        except Exception as error:
            model=None; erro=type(error).__name__+': '+str(error)
        textos=criticas(before)
        resultados[nome]={'aceito':model is not None,'erro':erro,'mensagens':textos}
        check('recusa ao abrir a atividade, '+nome+': sem pacote, sem exceção e com o motivo',
              model is None and erro is None and len(textos)==1 and trecho in textos[0] and 'base versionada' in textos[0] and
              not qgisApi.getProjectVariable('productiontools:activityName'),resultados[nome])
    log['recusas']=resultados

    # O botão do plugin (login): o painel não monta, e nada quebra.
    estado.ajuste=tipo(2)
    before=len(log['mensagens'])
    try:
        dock=ctrl.loadDockWidget(); erro=None
    except Exception as error:
        dock=None; erro=type(error).__name__+': '+str(error)
    check('painel não monta para o tipo 2, sem exceção e com o motivo',
          dock is None and erro is None and ctrl.productionTools is None and len(criticas(before))==1,(erro,criticas(before)))

    # Projeto reaberto com a atividade do tipo 2 em execução: recusado.
    qgisApi.setProjectVariable('productiontools:activityName','Aquisição de hidrografia')
    before=len(log['mensagens'])
    try:
        valid=sap.isValidActivity(); erro=None
    except Exception as error:
        valid=None; erro=type(error).__name__+': '+str(error)
    check('projeto reaberto com atividade do tipo 2 recusado com o motivo',
          valid is False and erro is None and any('tipo 2' in t for t in criticas(before)),(valid,erro,criticas(before)))

    # O outro plugin entrega o pacote (main.startPluginExternally).
    externo=RemoteSapCtrl(qgisApi)
    externo.setupActivityDataModelExternally({'dados':estado.pacote()})
    before=len(log['mensagens'])
    try:
        dock=ctrl.loadDockWidgetExternally(externo.getActivityDataModel(),externo); erro=None
    except Exception as error:
        dock=None; erro=type(error).__name__+': '+str(error)
    check('pacote do tipo 2 entregue por outro plugin recusado, sem painel',
          dock is None and erro is None and any('tipo 2' in t for t in criticas(before)),(erro,criticas(before)))

    # Carregar camadas com o pacote do tipo 2 (nenhum caminho deve chegar aqui,
    # e se chegar não abre banco).
    ctrl.sapActivity=externo.getActivityDataModel()
    before=len(log['mensagens'])
    try:
        ctrl.loadActivityLayers(); erro=None
    except Exception as error:
        erro=type(error).__name__+': '+str(error)
    check('carregar camadas do tipo 2: nada carrega, sem exceção e com o motivo',
          erro is None and any('tipo 2' in t for t in criticas(before)),(erro,criticas(before)))

    vetores=[l.name() for l in project.mapLayers().values() if isinstance(l,QgsVectorLayer)]
    check('nenhuma camada, nenhum processing e nenhum pedido ao versionamento nas recusas',
          not vetores and not log['processing'] and not [p for p in estado.pedidos if p['path'].startswith(servidor_falso.SERVICE)],
          (vetores,[p['alg'] for p in log['processing']]))

    # Controle: sem o tipo (o servidor depois da 3.38.0) e com a base versionada, aceito.
    estado.ajuste=tipo(None,semLogin=True,semConfiguracao=True,versionamento=True)
    before=len(log['mensagens'])
    model=sap.getActivity()
    check('controle: pacote sem o tipo e com a base versionada aceito',
          model is not None and model.isVersioned() and not criticas(before),criticas(before))


def versionado(ctrl,sap,estado,layers,iface,project):
    from qgis.core import QgsFeature,QgsFeatureRequest,QgsGeometry,Qgis,QgsVectorLayer
    from qgis.PyQt import QtWidgets
    import servidor_falso
    from SAP_Operador.modules.versionamento import camadas, painel, provider as versioning, feature_page

    servidor_falso.checar_codificador(feature_page.decode)
    check('codificador DSGP/1 do servidor falso lido pelo decodificador do plugin',True)
    algs=[p['alg'] for p in log['processing']]
    check('sem LoadLayersFromPostgis',not any('postgis' in a for a in algs),algs)
    cobter=layers.get('cobter_massa_dagua_a'); revisao=layers.get('aux_revisao_p')
    check('camadas abertas pelo provedor',cobter is not None and revisao is not None and cobter.providerType()=='dsgversioning' and cobter.isValid(),
          {n:(l.providerType(),l.isValid()) for n,l in layers.items()})
    uri=cobter.dataProvider().uri()
    check('uri().schema() e uri().table() preenchidos',(uri.schema(),uri.table())==('edgv','cobter_massa_dagua_a'),(uri.schema(),uri.table(),cobter.source()))
    check('tabelaDaCamada',camadas.tabelaDaCamada(cobter)==('edgv','cobter_massa_dagua_a'))
    check('três feições lidas',cobter.featureCount()==3 and len(list(cobter.getFeatures()))==3,cobter.featureCount())
    binary=[p for p in estado.pedidos if p['path'].endswith('/features') and p['query'].get('format')=='dsgp1']
    check('leitura pela página DSGP/1',len(binary)>0,len(binary))
    service=[p for p in estado.pedidos if p['path'].startswith(servidor_falso.SERVICE)]
    check('Bearer do SAP em todo pedido ao repasse',all(p['authorization']=='Bearer '+estado.token for p in service),len(service))
    check('sem X-Dsg-Actor do cliente',all(p['actor_header'] is None for p in service))
    tipo=cobter.fields().indexFromName('tipo_massa_dagua')
    setup=cobter.editorWidgetSetup(tipo)
    check('domínio do modelo no formulário (ValueMap)',setup.type()=='ValueMap' and 'Lago (1)' in json.dumps(setup.config(),ensure_ascii=False),
          [setup.type(),setup.config()])
    check('nenhum mapa de valores do PostgreSQL',not log.get('banco') and 'dsgtools:assignvaluemaptolayersalgorithm' not in algs,log.get('banco'))
    check('estilo do pacote',cobter.styleManager().currentStyle()=='padrao',cobter.styleManager().styles())
    alias=cobter.attributeAlias(cobter.fields().indexFromName('nome'))
    check('apelido pelo DsgTools (casa por uri().table())',alias=='Nome da massa d água',alias)
    actions=[a.name() for a in cobter.actions().actions()]
    check('ação pelo DsgTools (casa por uri().table())','Doc MGCP' in actions,actions)
    styles=cobter.conditionalStyles().fieldStyles('tipo_massa_dagua')
    check('regras de formatação no versionado (pelo plugin)',len(styles)==1 and cobter.fields().indexFromName('attribute_error_description')>=0,
          [s.rule() for s in styles])
    check('algoritmo de formatação do DsgTools não chamado no versionado','dsgtools:assignformatrulestolayersalgorithm' not in algs)
    errors=[f['attribute_error_description'] for f in cobter.getFeatures()]
    check('campo virtual das regras calcula',sorted(errors)==['','','Tipo de massa d água vazio'],errors)
    themes=project.mapThemeCollection().mapThemes()
    check('tema pelo DsgTools (casa por uri().schema()/table())','Hidrografia' in themes and cobter.id() in project.mapThemeCollection().mapThemeVisibleLayerIds('Hidrografia'),themes)
    from SAP_Operador.modules.dsgTools.factories.processingQgisFactory import ProcessingQgisFactory
    statistics=ProcessingQgisFactory().createProcessing('RuleStatistics',ctrl).run({'rules':ctrl.sapActivity.getRules()[0]['regra'],'layers':ctrl.sapActivity.getLayers()})
    flat=json.dumps(statistics,ensure_ascii=False)
    check('estatística de regras do DsgTools acha a camada versionada','cobter_massa_dagua_a' in flat,statistics)
    log['estatistica']=statistics
    gaps=getattr(ctrl,'versioningGaps',{})
    check('subfase vira expressão QGIS',[l['filter'] for l in ctrl.sapActivity.getLayers() if l['nome']=='aux_revisao_p']==['"subfase_id" = \'7\''])
    subfase='"subfase_id" = \'7\''
    check('filtro de subfase aplicado pelo provedor (setSubsetString)',not gaps.get('unfiltered') and revisao.subsetString()==subfase,
          (gaps,revisao.subsetString()))
    check('filtro de subfase: só o apontamento da subfase',[f['descricao'] for f in revisao.getFeatures()]==['da subfase'] and revisao.featureCount()==1,
          ([f['descricao'] for f in revisao.getFeatures()],revisao.featureCount()))
    others=[row[0] for row in revisao.dataProvider()._cache.db.execute('SELECT f.fid FROM features f WHERE f.subfase_id=8')]
    check('filtro de subfase: feição de outra subfase não sai nem pelo fid',
          len(others)==1 and not list(revisao.getFeatures(QgsFeatureRequest(others[0]))) and
          [f['descricao'] for f in revisao.dataProvider().getFeatures(QgsFeatureRequest().setFlags(Qgis.FeatureRequestFlag.NoGeometry)
                                                                      .setSubsetOfAttributes(['descricao'],revisao.fields()))]==['da subfase'],others)
    pages=[p for p in estado.pedidos if p['path'].endswith('/features') and p['query'].get('dataset')=='aux_revisao_p']
    check('filtro de subfase: leitura pela página DSGP/1, sem filtro no pedido ao serviço',
          pages and all(p['query'].get('format')=='dsgp1' for p in pages) and
          not any(k in p['query'] for p in pages for k in ('sql','filter','subset','where')),[p['query'] for p in pages])
    reopened=QgsVectorLayer(revisao.source(),'reaberta','dsgversioning')
    check('filtro de subfase: o endereço guarda o filtro (projeto reaberto)',
          'sql=' in revisao.source() and reopened.subsetString()==subfase and reopened.featureCount()==1 and
          camadas.tabelaDaCamada(reopened)==('edgv','aux_revisao_p'),(revisao.source(),reopened.subsetString()))
    del reopened
    check('filtro inválido recusado, o anterior fica',not revisao.setSubsetString('"campo_que_nao_existe" = 1') and
          not revisao.setSubsetString('"subfase_id" = ') and revisao.subsetString()==subfase)
    # Endereço antigo (urlencode): o provedor ainda lê, e é ele que o DsgTools não casaria.
    from urllib.parse import urlencode
    oldUri=urlencode({'service':versioning.parse_uri(cobter.source())['service'],'repo':estado.atividade,'dataset':'cobter_massa_dagua_a'})
    old=QgsVectorLayer(oldUri,'antigo','dsgversioning')
    check('endereço antigo ainda abre',old.isValid() and old.featureCount()==3)
    check('endereço antigo: uri().table() vazio, tabelaDaCamada pelo dataset',
          old.dataProvider().uri().table()=='' and camadas.tabelaDaCamada(old)==('','cobter_massa_dagua_a'),
          (old.dataProvider().uri().table(),camadas.tabelaDaCamada(old)))
    del old

    gradeDeRevisao(ctrl,estado,project)
    rotinasSemFme(ctrl)
    insumoPostgis(ctrl,project)

    # Editar e salvar -------------------------------------------------------------
    before=estado.generation
    target=next(f for f in cobter.getFeatures() if f['dsg_id']==estado.f2)
    check('editar',cobter.startEditing())
    cobter.changeAttributeValue(target.id(),cobter.fields().indexFromName('nome'),'Lago B renomeado')
    cobter.changeAttributeValue(target.id(),tipo,2)
    added=QgsFeature(cobter.fields())
    for index in range(cobter.fields().count()):
        value=cobter.dataProvider().defaultValue(index)
        if value is not None: added.setAttribute(index,value)
    added.setAttribute(cobter.fields().indexFromName('nome'),'Lago novo'); added.setAttribute(tipo,1)
    added.setGeometry(QgsGeometry.fromWkt('POLYGON((-50.94 -30,-50.93 -30,-50.93 -29.99,-50.94 -29.99,-50.94 -30))'))
    check('adicionar',cobter.addFeature(added))
    committed=cobter.commitChanges(False)
    check('salvar',committed,cobter.commitErrors())
    saves=[p for p in estado.pedidos if p['method']=='POST' and p['path'].endswith('/features') and p['body'].get('dataset')=='cobter_massa_dagua_a']
    check('um POST /features por salvamento',len(saves)==1,len(saves))
    body=saves[-1]['body']
    check('salvamento sem actor e com request_id','actor' not in body and bool(body.get('request_id')),sorted(body))
    stored=estado.features['cobter_massa_dagua_a'][estado.f2]['properties']
    check('relido no destino',stored['nome']=='Lago B renomeado' and stored['tipo_massa_dagua']==2 and estado.generation==before+1,stored)
    check('feição nova no destino',any(f['properties'].get('nome')=='Lago novo' for f in estado.features['cobter_massa_dagua_a'].values()))
    tracked=json.dumps(estado.microcontrole,ensure_ascii=False)
    check('microcontrole por feição com o nome da camada (tabelaDaCamada)','"camada": "cobter_massa_dagua_a"' in tracked,estado.microcontrole)

    # Recusa por campo ------------------------------------------------------------
    target=next(f for f in cobter.getFeatures() if f['dsg_id']==estado.f3)
    cobter.changeAttributeValue(target.id(),cobter.fields().indexFromName('nome'),'PROIBIDO')
    refused=cobter.commitChanges(False)
    found=cobter.dataProvider().last_violations
    check('recusa por campo: salvamento recusado',not refused and estado.features['cobter_massa_dagua_a'][estado.f3]['properties']['nome']=='Lago C')
    check('recusa por campo: código permission',[v.get('code') for v in found]==['permission'] and found[0]['field']=='nome',found)
    reports=versioning_reports()
    last=reports.last if reports else None
    check('aviso de salvamento com as recusas',last is not None and last[1]=='refused' and last[3]==found and 'permission' in last[2],last)
    dialog=painel.ViolationsDialog(None,'cobter',found)
    check('tabela de recusas por campo',dialog.table.rowCount()==1 and dialog.table.item(0,3).text()=='permission' and dialog.table.item(0,2).text()=='nome')
    cobter.rollBack()

    # Desfazer, dividir, fundir, histórico ----------------------------------------------
    serviceBase=ctrl.getVersioningServiceBase()
    client=painel.connection_for(serviceBase).client
    result=painel.undo_last_save(client,serviceBase,estado.atividade)
    check('desfazer último salvamento',estado.features['cobter_massa_dagua_a'][estado.f2]['properties']['nome']=='Lago B' and
          not any(f['properties'].get('nome')=='Lago novo' for f in estado.features['cobter_massa_dagua_a'].values()),result)
    check('camada relida depois do desfazer',sorted(f['nome'] for f in cobter.getFeatures())==['Lago A','Lago B','Lago C'])
    iface.activeLayer.return_value=cobter
    panel=painel.VersioningPanel(None,iface,serviceBase,ctrl.sapActivity.getVersioning())
    # Sem a função do controlador (o SAP é chamado por ele), o painel não oferece a
    # atualização; o painel do controlador a oferece (cenário `conflitos`).
    check('botão de atualizar com o lote escondido no painel sem a função do SAP',panel.pull.isHidden())
    target=next(f for f in cobter.getFeatures() if f['dsg_id']==estado.f1)
    cobter.selectByIds([target.id()])
    cut='LINESTRING(-50.995 -30.01,-50.995 -29.98)'
    motivo_em_branco(panel,painel,estado,QtWidgets,'split','Dividir feição','versioningSplit',{'line':cut,'reason':'  '},
                     lambda:panel.split(cut,''))
    # Com motivo, pelo formulário: divide, e o motivo vai sem os espaços das pontas.
    shown={}; realExec=painel.Form.exec
    try:
        painel.Form.exec=preencher(QtWidgets,{'line':cut,'reason':'  divisão de teste  '},shown)
        panel.findChild(QtWidgets.QPushButton,'versioningSplit').click()
    finally:
        painel.Form.exec=realExec
    check('dividir',estado.f1 not in estado.features['cobter_massa_dagua_a'] and len(estado.lineage.get(estado.f1,{}).get('successors',[]))==2,panel.notice.text())
    pieces=[f for f in cobter.getFeatures() if f['dsg_id'] in estado.lineage[estado.f1]['successors']]
    check('partes relidas na camada',len(pieces)==2)
    cobter.selectByIds([f.id() for f in pieces])
    motivo_em_branco(panel,painel,estado,QtWidgets,'fuse','Fundir feições','versioningFuse',{'prevail':pieces[0]['dsg_id'],'reason':''},
                     lambda:panel.fuse(pieces[0]['dsg_id'],'   '))
    panel.fuse(pieces[0]['dsg_id'],'fusão de teste')
    fused=estado.lineage[pieces[0]['dsg_id']]['successors'][0]
    check('fundir',fused in estado.features['cobter_massa_dagua_a'] and pieces[0]['dsg_id'] not in estado.features['cobter_massa_dagua_a'],panel.notice.text())
    lineageBodies=[p['body'] for p in estado.pedidos if '/lineage/' in p['path']]
    check('linhagem sem actor',all('actor' not in b for b in lineageBodies) and len(lineageBodies)==2)
    check('dividir e fundir com motivo: o motivo chega ao serviço, sem os espaços das pontas',
          [b.get('reason') for b in lineageBodies]==['divisão de teste','fusão de teste'] and not estado.linhagens_recusadas,
          ([b.get('reason') for b in lineageBodies],estado.linhagens_recusadas))
    target=next(f for f in cobter.getFeatures() if f['dsg_id']==estado.f2)
    cobter.selectByIds([target.id()])
    # 4.9.0 (obra do metadado de qualidade): a "Consulta da feição" substitui o histórico e lê
    # GET /api/qualidade/feicao do SAP; as versões são as do histórico do clone.
    query=panel.query(show=False)
    check('consulta da feição: versões da feição lidas do SAP',query.versions.rowCount()>=2 and
          any(p['path']=='/api/qualidade/feicao/cobter_massa_dagua_a/'+estado.f2 for p in estado.pedidos),query.versions.rowCount())
    panel.atividade_id=99
    panel.gesture('duvida',motivo=' margem incerta ')
    check('gesto "Marcar em dúvida" sobre a feição selecionada chega ao SAP com motivo e atividade',
          estado.gestos[-1:]==[{'classe':'cobter_massa_dagua_a','geocodigo':estado.f2,'tipo':'duvida','atividade_id':99,
                                'motivo':'margem incerta'}],estado.gestos)
    query.close(); panel.atividade_id=None

    # Finalizar com 409 e resolver ------------------------------------------------------
    # Desde 2026-12-11 o painel é encaixado e não espera: o finaliza para na hora com
    # `painelDeConflitos`, e "Finalizar" no painel (zero pendente) chama a segunda vez.
    from qgis.PyQt.QtCore import QTimer
    chosen={}; fim=[]
    sap.afterEndActivity=lambda message:fim.append(message)
    realOpen=painel.ConflictDialog.open
    def run(dialog):
        realOpen(dialog)
        chosen['rotulo']=dialog.retry.text()
        dialog.table.selectRow(0)
        chosen['item']=dialog.current()
        dialog.decide('mine',reason='o meu vale',ask=False)
        chosen['pendentes']=dialog.pending
        QTimer.singleShot(0,dialog.retry.click)
        return dialog
    def finalizar(abrir):
        painel.ConflictDialog.open=abrir; antes=len(estado.finalizacoes); fim.clear()
        try:
            try:
                sap.endActivity({'atividade_id':101,'sem_correcao':False}); parado=None
            except Exception as error:
                parado=str(error) if getattr(error,'painelDeConflitos',False) else 'outro: '+str(error)
            na_hora=len(estado.finalizacoes)-antes
            esperar(300)
        finally:
            painel.ConflictDialog.open=realOpen
        return parado,na_hora,len(estado.finalizacoes)-antes
    parado,na_hora,chamadas=finalizar(run)
    message=fim[0] if fim else ''
    check('finaliza: 409, o painel abre com "Finalizar" e o finaliza para na hora; "Finalizar" no painel chama a segunda vez',
          parado and 'continua em execução' in parado and na_hora==1 and chosen.get('rotulo')=='Finalizar' and chamadas==2 and
          'finalizada' in message,(parado,na_hora,chamadas,chosen.get('rotulo'),fim))
    sessionCalls=[p['path'] for p in estado.pedidos if '/sessions/' in p['path']]
    check('sessão do merge lida no repositório que o 409 diz (o pai)',sessionCalls and all('/repos/'+estado.lote+'/' in p for p in sessionCalls),sessionCalls)
    decision=estado.decisoes[-1]
    check('resolvido com o meu (origem)',decision['result']['properties']['nome']=='Lago A da atividade' and decision['delete'] is False
          and 'actor' not in decision and decision['reason']=='o meu vale',decision)
    check('sem conflito pendente depois',chosen.get('pendentes')==0)
    # Conflito do PULL: a sessão mora no próprio clone, e o 409 diz o repo_id dele.
    before=len(estado.pedidos); estado.sessao_repo=estado.atividade; estado.items[0]['status']='conflict'
    finalizar(run); message=fim[0] if fim else ''
    pullCalls=[p['path'] for p in estado.pedidos[before:] if '/sessions/' in p['path']]
    check('sessão do pull lida no próprio clone (repo_id do 409 igual ao do pacote)',
          pullCalls and all('/repos/'+estado.atividade+'/' in p for p in pullCalls) and 'finalizada' in message and estado.items[0]['status']=='resolved',
          (pullCalls,message))
    # No pull o lado do operador é o DESTINO (`ours`, o clone): "o meu" grava o
    # que a atividade gravou, e não o lote.
    decision=estado.decisoes[-1]
    check('pull: "o meu" é o que a atividade gravou',decision['result']['properties']['nome']=='Lago A da atividade',decision)
    estado.sessao_repo=estado.lote
    from SAP_Operador.modules.versionamento.painel import ConflictPayload
    check('sem repo_id no 409, a sessão é a do pai (status.parent_id)',
          painel.session_repository(client,estado.atividade,ConflictPayload({'dados':{'sessao_id':estado.sessao}}))==estado.lote)
    # Fechar o painel sem resolver mantém a atividade e diz por quê.
    estado.items[0]['status']='conflict'
    def fechar(dialog):
        realOpen(dialog); QTimer.singleShot(0,dialog.reject); return dialog
    parado,na_hora,chamadas=finalizar(fechar)
    check('fechar o painel de conflito mantém a atividade em execução: nenhum finaliza a mais',
          parado and 'continua em execução' in parado and chamadas==1 and not fim,(parado,chamadas,fim))
    # "Finalizar" chamado com pendente (o botão desligado, ou direto): nada segue.
    def com_pendente(dialog):
        realOpen(dialog); chosen['aceito']=dialog.accept(); QTimer.singleShot(0,dialog.reject); return dialog
    parado,na_hora,chamadas=finalizar(com_pendente)
    check('"Finalizar" no painel com pendente: recusado, nenhum finaliza a mais',
          chosen.get('aceito') is False and chamadas==1 and not fim,(chosen.get('aceito'),chamadas,fim))
    sap.afterEndActivity=None
    justificativa(client,estado,painel,QtWidgets)

    # Botão "Versionamento" no quadro da atividade -----------------------------------
    from SAP_Operador.widgets.activityInfo import ActivityInfo
    ctrl.qgis.getMainWindow=lambda:None
    info=ActivityInfo(ctrl); info.setButtons()
    check('botão Versionamento visível na atividade versionada',not info.versioningButton.isHidden())
    info.versioningButton.click()
    check('botão abre o painel do versionamento',isinstance(getattr(ctrl,'versioningPanel',None),painel.VersioningPanel))

    # Projeto reaberto: a camada abre antes do login e volta depois dele -------------
    source=cobter.source()
    with versioning._connections_lock: versioning._connections.clear()
    again=QgsVectorLayer(source,'reaberta','dsgversioning'); project.addMapLayer(again)
    check('sem conexão, a camada reaberta fica inválida',not again.isValid())
    reopened=ctrl.reconnectVersionedLayers()
    check('depois do login a camada reabre',again.id() in reopened and again.isValid() and again.featureCount()>0,reopened)


def justificativa(client,estado,painel,QtWidgets):
    """Justificativa da resolução (decisão de 2026-10-15, revista em 2026-12-03): opcional
    em "Manter o deles" e na depreciação que não descarta a edição do outro, que em branco
    vão com o nome da decisão (os textos do dsg-edit); obrigatória em "Editar resultado" e
    sempre que o resultado descarta a edição do outro ("Manter o meu" sobre um campo que o
    lote mudou), recusada na tela antes de enviar. O servidor falso recusa a
    justificativa em branco como o serviço (409)."""
    item=estado.items[0]
    def aberta(row=0):
        item['status']='conflict'; item['result']=None
        dialog=painel.ConflictDialog(None,painel.SessionResolver(client,estado.lote,estado.sessao))
        dialog.table.selectRow(row)
        return dialog
    def resolves(): return sum(1 for p in estado.pedidos if p['method']=='POST' and p['path'].endswith('/resolve'))
    realExec=painel.Form.exec
    def form(reason='',result=None,shown=None):
        def run(dialog):
            if result is not None: dialog.controls['result'][0].setPlainText(json.dumps(result,ensure_ascii=False))
            dialog.controls['reason'][0].setPlainText(reason)
            dialog.accept()
            if shown is not None:
                problem=getattr(dialog,'problem',None)
                shown['problema']=problem.text() if problem is not None else None
            accepted=dialog.result()==QtWidgets.QDialog.DialogCode.Accepted.value
            return QtWidgets.QDialog.DialogCode.Accepted if accepted else QtWidgets.QDialog.DialogCode.Rejected
        return run

    # "Usar a outra" em todos os campos e gravar, sem completar a justificativa: fica com a edição
    # do outro, nada se descarta, e vai a justificativa que a escolha sugere (decisão do chefe de
    # 2026-12-11; antes, o nome da decisão "Manter o deles (sem justificativa)").
    dialog=aberta(); decided=len(estado.decisoes); refused=len(estado.resolucoes_recusadas)
    dialog.allTheirs.click(); dialog.edit.click()
    decision=estado.decisoes[-1] if len(estado.decisoes)>decided else None
    check('"Usar a outra" em todos e gravar sem completar: grava com a sugerida "Usei a do lote."',
          decision is not None and decision['reason']=='Usei a do lote.' and
          decision['result']['properties']['nome']=='Lago A do lote' and len(estado.resolucoes_recusadas)==refused and
          item['status']=='resolved',(decision,estado.resolucoes_recusadas[refused:],dialog.notice.text()))
    # "Manter o meu" descarta a edição do outro (decisão do chefe de 2026-12-03): em branco,
    # ou só de espaços, recusado na tela, sem pedido; com a justificativa, grava.
    for typed in ('','   '):
        dialog=aberta(); sent=resolves()
        dialog.allMine.click(); dialog.reason.setText(typed); dialog.edit.click()
        check('"Usar a minha" em todos com justificativa '+('em branco' if not typed else 'só de espaços')+
              ': recusado na tela (descarta a edição do outro), sem pedido',
              resolves()==sent and item['status']=='conflict' and
              dialog.notice.text().startswith(painel.conflict_rules.DISCARD_REASON_REQUIRED),(resolves()-sent,dialog.notice.text()))
    dialog=aberta(); decided=len(estado.decisoes)
    dialog.guard(lambda:dialog.decide('mine',reason='  o meu vale  ',ask=False))
    check('"Manter o meu" com justificativa: grava a atividade inteira com a digitada, sem os espaços',
          len(estado.decisoes)>decided and estado.decisoes[-1]['reason']=='o meu vale' and
          estado.decisoes[-1]['result']['properties']['nome']=='Lago A da atividade',(estado.decisoes[decided:],dialog.notice.text()))
    dialog=aberta(); decided=len(estado.decisoes)
    dialog.guard(lambda:dialog.decide('theirs',reason='  o lote vale  ',ask=False))
    check('"Manter o deles" com justificativa: vai a digitada',
          len(estado.decisoes)>decided and estado.decisoes[-1]['reason']=='o lote vale',(estado.decisoes[decided:],dialog.notice.text()))

    # Valor digitado em "Editar" (tabela campo a campo) com justificativa em branco:
    # recusado na tela, nada vai ao serviço.
    edited=dict(json.loads(json.dumps(item['ours'])),properties=dict(item['ours']['properties'],nome='Lago A corrigido'))
    dialog=aberta(); sent=resolves()
    dialog.set_choice('nome','edit'); dialog.set_typed('nome','Lago A corrigido'); dialog.reason.setText('  ')
    dialog.edit.click()
    check('"Editar" em branco: recusado na tela, antes de enviar',
          resolves()==sent and item['status']=='conflict' and dialog.notice.text()==painel_text(painel,'EDIT_REASON_REQUIRED'),
          (resolves()-sent,item['status'],dialog.notice.text(),estado.resolucoes_recusadas[-1:]))
    dialog=aberta(); sent=resolves()
    dialog.guard(lambda:dialog.decide('edit',reason='',edited=edited,ask=False))
    check('"Editar resultado" em branco sem o formulário: recusado antes de enviar, com a mensagem',
          resolves()==sent and item['status']=='conflict' and dialog.notice.text()==painel_text(painel,'EDIT_REASON_REQUIRED'),
          (resolves()-sent,dialog.notice.text()))
    # Com justificativa, a edição grava (controle).
    dialog=aberta(); decided=len(estado.decisoes)
    dialog.set_choice('nome','edit'); dialog.set_typed('nome','Lago A corrigido'); dialog.reason.setText('nome conferido no campo')
    dialog.edit.click()
    decision=estado.decisoes[-1] if len(estado.decisoes)>decided else None
    check('"Editar" com justificativa grava o resultado composto com o valor digitado',
          decision is not None and decision['reason']=='nome conferido no campo' and decision['result']['properties']['nome']=='Lago A corrigido',
          (decision,dialog.notice.text()))

    # Depreciação: a justificativa é opcional, e em branco vai "Aceitar a depreciação (sem justificativa)".
    absent={'dataset':'cobter_massa_dagua_a','feature_id':estado.f2,'status':'conflict','only_absent':True,
            'conflicts':[{'field':'$feature','reason':'deprecate_update','kind':'deprecate_update','message':'A feição foi depreciada no lote.'}],
            'base':copy_of(estado.features['cobter_massa_dagua_a'][estado.f2]),'ours':None,
            'theirs':copy_of(estado.features['cobter_massa_dagua_a'][estado.f2]),'result':None}
    estado.items.append(absent)
    try:
        item['status']='resolved'
        dialog=painel.ConflictDialog(None,painel.SessionResolver(client,estado.lote,estado.sessao))
        # A árvore ordena por classe, tipo e feição: abre pela identidade, não pela posição.
        dialog.select_item('cobter_massa_dagua_a',estado.f2)
        decided=len(estado.decisoes)
        try:
            painel.Form.exec=form(reason='')
            dialog.deprecation.click()
        finally:
            painel.Form.exec=realExec
        decision=estado.decisoes[-1] if len(estado.decisoes)>decided else None
        check('depreciação sem justificativa: grava "Aceitar a depreciação (sem justificativa)" e a feição ausente',
              decision is not None and decision['reason']=='Aceitar a depreciação (sem justificativa)' and decision['delete'] is True
              and decision['result'] is None and absent['status']=='resolved',(decision,dialog.notice.text()))
    finally:
        estado.items.remove(absent)
    item['status']='resolved'


def preencher(QtWidgets,values,shown):
    """`Form.exec` falso: preenche os campos, aperta OK e devolve o que a tela devolveria
    (o OK recusado pela validação deixa o formulário aberto; aqui, Rejected)."""
    def run(dialog):
        for name,value in values.items():
            widget,kind=dialog.controls[name]
            if kind=='choice': widget.setCurrentIndex(widget.findData(value))
            else: widget.setPlainText(value)
        dialog.accept()
        problem=getattr(dialog,'problem',None)
        shown['problema']=problem.text() if problem is not None else None
        shown['aceito']=dialog.result()==QtWidgets.QDialog.DialogCode.Accepted.value
        return QtWidgets.QDialog.DialogCode.Accepted if shown['aceito'] else QtWidgets.QDialog.DialogCode.Rejected
    return run


def motivo_em_branco(panel,painel,estado,QtWidgets,operation,name,button,values,direct):
    """Dividir e fundir sem motivo: o serviço recusa (409 "Motivo obrigatório", e o
    servidor falso também); o plugin recusa antes, no formulário (o OK não fecha) e em
    `split()`/`fuse()` (ValueError), sem pedido de linhagem nem salvamento."""
    def posts(): return sum(1 for p in estado.pedidos if p['method']=='POST' and '/lineage/' in p['path'])
    messages=painel_text(painel,'LINEAGE_REASON_REQUIRED')
    expected=messages.get(operation) if isinstance(messages,dict) else messages
    sent=posts(); generation=estado.generation; shown={}; realExec=painel.Form.exec
    try:
        painel.Form.exec=preencher(QtWidgets,values,shown)
        panel.findChild(QtWidgets.QPushButton,button).click()
    finally:
        painel.Form.exec=realExec
    check('"'+name+'" sem motivo: recusado no formulário, antes de enviar',
          posts()==sent and estado.generation==generation and shown.get('problema')==expected and not shown.get('aceito'),
          (posts()-sent,estado.linhagens_recusadas[-1:],shown,panel.notice.text()))
    sent=posts()
    panel.guard(direct)
    check('"'+name+'" sem motivo, sem o formulário: recusado antes de enviar, com a mensagem',
          posts()==sent and estado.generation==generation and panel.notice.text()==expected,
          (posts()-sent,estado.linhagens_recusadas[-1:],panel.notice.text()))


def painel_text(painel,name):
    """Texto da mensagem do plugin; o plugin anterior à 4.4.1 não o tem."""
    return getattr(painel,name,'(ausente no plugin: '+name+')')


def copy_of(value):
    return json.loads(json.dumps(value))


def gradeDeRevisao(ctrl,estado,project):
    """Grade de revisão no versionado remoto: mora na classe aux_grid_revisao_a do
    clone da atividade e é gravada pelo provedor, pelas rotas do SAP."""
    from SAP_Operador.modules.versionamento import camadas, model as model_rules
    grid=next((l for l in project.mapLayers().values() if camadas.tabelaDaCamada(l)[1]=='aux_grid_revisao_a'),None)
    check('grade de revisão aberta pelo provedor, do clone da atividade',
          grid is not None and grid.providerType()=='dsgversioning' and grid.isValid() and
          grid.subsetString()=='unidade_trabalho_id = 55 AND etapa_id = 9',
          (grid.providerType() if grid else None,grid.subsetString() if grid else None,getattr(ctrl,'reviewGridGap',None)))
    # 1. A etapa recusa a grade (servidor falso, `recusar_grade`): o operador vê o
    # motivo, nada fica no buffer e a barra do DsgTools não é ligada.
    refused=[m for m in log['mensagens'] if m['tipo']=='critical' and 'grade de revisão não foi gravada' in m['texto']]
    check('grade recusada pelo serviço: motivo mostrado ao operador',
          refused and 'permission' in refused[-1]['texto'] and not grid.isEditable() and not grid.isModified() and
          not estado.features['aux_grid_revisao_a'] and not log.get('revisao'),
          ([m['texto'] for m in refused],grid.isEditable(),len(estado.features['aux_grid_revisao_a']),log.get('revisao')))
    # 2. Sem a recusa, a mesma ação grava a grade nova pelo provedor.
    estado.recusar_grade=False
    before=len(estado.pedidos)
    ctrl.loadReviewTool()
    posts=[p for p in estado.pedidos[before:] if p['method']=='POST' and p['path'].endswith('/features')]
    stored=list(estado.features['aux_grid_revisao_a'].values())
    check('grade nova gravada pelo provedor (POST /features do clone, pelo repasse do SAP)',
          len(posts)==1 and posts[0]['body']['dataset']=='aux_grid_revisao_a' and
          posts[0]['path']=='/api/versionamento/servico/repos/'+estado.atividade+'/features' and
          len(posts[0]['body'].get('inserts') or [])==len(stored)>0 and 'actor' not in posts[0]['body'],
          [(p['path'],p['body'].get('dataset'),len(p['body'].get('inserts') or [])) for p in posts])
    check('células da grade no destino: identidade, unidade de trabalho, etapa e posição',
          all(model_rules.is_canonical_uuid(f['id']) and f['properties']['unidade_trabalho_id']==55 and
              f['properties']['etapa_id']==9 and f['properties']['visited'] is False for f in stored) and
          sorted(f['properties']['rank'] for f in stored)==list(range(len(stored))) and
          all(f['properties']['atividade_id']==101 for f in stored),
          [f['properties'] for f in stored][:3])
    check('grade relida na camada (filtrada) e barra de revisão ligada nela',
          grid.featureCount()==len(stored) and not grid.isEditable() and
          log.get('revisao') and log['revisao'][-1]['layer']==grid.name() and log['revisao'][-1]['rankFieldName']=='rank',
          (grid.featureCount(),len(stored),log.get('revisao')))
    # 3. A barra do DsgTools marca a célula visitada pelo commit da camada.
    cell=next(iter(grid.getFeatures()))
    grid.startEditing(); grid.changeAttributeValue(cell.id(),grid.fields().indexOf('visited'),True)
    check('célula visitada gravada pelo provedor',grid.commitChanges() and
          estado.features['aux_grid_revisao_a'][cell['dsg_id']]['properties']['visited'] is True,grid.commitErrors())
    # 4. Recarregar a ferramenta com a grade cheia não cria outra.
    before=len(estado.pedidos)
    ctrl.loadReviewTool()
    check('grade cheia: a ferramenta não grava outra',
          not [p for p in estado.pedidos[before:] if p['method']=='POST'] and len(estado.features['aux_grid_revisao_a'])==len(stored))
    log['grade']={'celulas':len(stored),'filtro':grid.subsetString()}


def rotinasSemFme(ctrl):
    """O FME saiu do SAP 3.0 (4.3.0): a lista de rotinas da atividade traz só os
    modelos e as regras, sem quebrar, com a chave `fme` na resposta (o servidor
    de hoje) e sem ela (o servidor sem FME). O plugin anterior listava a rotina
    que o gerenciador devolvia e, sem a chave, dava KeyError."""
    atividade=ctrl.sapActivity.getData()['dados']['atividade']
    tinha='fme' in atividade; original=atividade.get('fme')
    rotina={'id':11,'rotina':'verifica_no_banco','descricao':'Verifica no banco','routineType':'fme','server':'http://fme.invalid',
            'parameters':['dbarea','sapsubfase'],'description':'verifica_no_banco: Verifica no banco'}

    class GerenciadorFalso:
        # Só o plugin anterior o consulta; responde como o gerenciador respondia.
        def getSapRoutines(self,config):
            return [dict(rotina)] if config else []
    ctrl.fme=GerenciadorFalso()
    esperado=[r.get('routineType') for r in ctrl.sapActivity.getQgisModels()+ctrl.sapActivity.getRuleRoutines()]
    resultados={}
    for nome,chave in (('com a chave fme',[{'servidor':'http://fme.invalid','rotina':'verifica_no_banco'}]),('sem a chave fme',None)):
        if chave is None: atividade.pop('fme',None)
        else: atividade['fme']=chave
        try:
            resultados[nome]={'tipos':[r.get('routineType') for r in ctrl.getActivityRoutines()],'erro':None}
        except Exception as error:
            resultados[nome]={'tipos':None,'erro':type(error).__name__+': '+str(error)}
    if tinha: atividade['fme']=original
    else: atividade.pop('fme',None)
    log['rotinas']=resultados
    for nome,resultado in resultados.items():
        check('rotinas da atividade '+nome+': só modelos e regras, sem erro',
              resultado['erro'] is None and resultado['tipos']==esperado,{'esperado':esperado,**resultado})
    check('nenhuma rotina FME disparada no cenário',
          not [p for p in log['processing'] if p['alg']=='dsgtools:runremotefme'])


def insumoPostgis(ctrl,project):
    """Insumo de banco PostGIS (tipo de insumo 3): até a 4.3.0 recebia a
    credencial do banco da atividade (na base versionada, None) e o carregamento
    tentava o banco. Agora o insumo vem como o SAP o manda e é recusado com o
    motivo, sem camada."""
    banco=[i for i in ctrl.getActivityInputs() if i['tipo_insumo_id']==3]
    check('insumo PostGIS sem a credencial do banco da atividade',
          len(banco)==1 and not any(k in banco[0] for k in ('usuario','senha','workUnitGeometry')),banco)
    before=set(project.mapLayers()); n=len(log['mensagens'])
    try:
        ctrl.loadActivityInputs([dict(banco[0])]); erro=None
    except Exception as error:
        erro=type(error).__name__+': '+str(error)
    textos=[m['texto'] for m in log['mensagens'][n:] if m['tipo']=='critical']
    check('insumo PostGIS recusado com o motivo, nada carregado',
          erro is None and len(textos)==1 and 'banco PostGIS' in textos[0] and 'insumo_banco' in textos[0] and set(project.mapLayers())==before,
          (erro,textos))


def esperar(ms):
    """Roda o laço de eventos por `ms` (os timers do plugin disparam nele)."""
    from qgis.PyQt import QtCore
    loop=QtCore.QEventLoop()
    QtCore.QTimer.singleShot(ms,loop.quit)
    loop.exec()


def gerente(ctrl,estado,url,project,qgisApi,iface):
    """"Abrir Atividade do Operador" (decisão de 2026-12-03): o SAP Gerente chama
    `startPluginExternally(pacote, sessao)` sem login neste plugin. Antes, o
    método não aceitava a sessão (TypeError), e o caminho sem ela abria as camadas
    pelo login deste plugin, que não existe aqui: sem servidor, nenhuma camada."""
    from types import SimpleNamespace
    from qgis.core import QgsFeature,QgsGeometry,QgsVectorLayer,Qgis,QgsApplication
    from qgis.PyQt import QtWidgets
    import servidor_falso
    from SAP_Operador.main import Main
    from SAP_Operador.modules.versionamento import provider as versioning

    # Volta curta do acompanhamento, para a prova não esperar 10 s.
    versioning.FOLLOW_INTERVAL_MS=300

    class Estilos(QtWidgets.QWidget):
        # A ferramenta de estilos que o initGui do plugin cria; aqui, sem barra.
        def clearStyles(self): pass
        def loadStyles(self,*args): pass
    ctrl.changeStyleWidget=Estilos()
    plugin=SimpleNamespace(remoteProdToolsDockCtrl=ctrl,qgisCtrl=qgisApi)
    lidos=[]
    def token():
        lidos.append(1)
        return estado.token
    sessao={'servidor':url,'token':token,'reautenticar':lambda:False,'somente_leitura':True}
    check('sem login neste plugin (o SAP Gerente não loga no Operador)',not ctrl.sap.sapApi.getToken() and not ctrl.sap.sapApi.getServer())

    def servico(): return [p for p in estado.pedidos if p['path'].startswith(servidor_falso.SERVICE)]
    def escritas(): return [p for p in servico() if p['method'] in ('POST','PUT','DELETE')]

    # 1. Com a sessão, só para ver -------------------------------------------------
    try:
        dock=Main.startPluginExternally(plugin,{'dados':estado.pacote()},sessao); erro=None
    except Exception as error:
        dock=None; erro=type(error).__name__+': '+str(error)
    check('startPluginExternally aceita a sessão e monta o painel',dock is not None and erro is None,erro)
    check('sessão só para ver guardada no controlador',ctrl.isReadOnly() and ctrl.externalSession['servidor']==url)
    info=dock.getActivityWidget('Atividade:')
    check('painel sem Finalizar e sem Reportar problema',info is not None and info.endActivityButton.isHidden() and info.reportErrorButton.isHidden())
    ctrl.loadActivityLayers()
    layers={l.name():l for l in project.mapLayers().values() if isinstance(l,QgsVectorLayer) and l.providerType()=='dsgversioning'}
    cobter=layers.get('cobter_massa_dagua_a')
    check('camadas abertas pela sessão, sem login neste plugin',cobter is not None and cobter.isValid() and cobter.featureCount()==3,
          {n:(l.isValid(),getattr(l.dataProvider(),'open_error',None)) for n,l in layers.items()})
    pedidos=servico()
    check('o repasse recebeu o Bearer da sessão em todo pedido',pedidos and lidos and
          all(p['authorization']=='Bearer '+estado.token for p in pedidos),(len(pedidos),len(lidos),{p['authorization'] for p in pedidos}))
    log['gerente']={'pedidos_ao_repasse':len(pedidos),'leituras_do_token':len(lidos)}

    # Só para ver: endereço, capacidades, camada e provedor ------------------------
    source=cobter.dataProvider()
    caps=source.capabilities(); c=Qgis.VectorProviderCapability
    check('endereço com somente_leitura e provedor só para ver','somente_leitura' in cobter.source() and source.read_only,cobter.source())
    check('provedor sem capacidade de edição',not any(caps&flag for flag in (c.AddFeatures,c.DeleteFeatures,c.ChangeAttributeValues,c.ChangeGeometries,c.ChangeFeatures)))
    check('camada só de leitura: startEditing recusado',cobter.readOnly() and not cobter.supportsEditing() and not cobter.startEditing() and not cobter.isEditable())
    names=sorted(f['nome'] for f in cobter.getFeatures())
    check('leitura do clone do operador',names==['Lago A','Lago B','Lago C'],names)
    target=next(f for f in cobter.getFeatures() if f['dsg_id']==estado.f2)
    nome=cobter.fields().indexFromName('nome')
    antes=len(escritas())
    okAttr=source.changeAttributeValues({target.id():{nome:'gravado pelo gerente'}})
    novo=QgsFeature(cobter.fields()); novo.setAttribute(cobter.fields().indexFromName('dsg_id'),source.defaultValue(cobter.fields().indexFromName('dsg_id')))
    novo.setGeometry(QgsGeometry.fromWkt('POLYGON((-50.94 -30,-50.93 -30,-50.93 -29.99,-50.94 -29.99,-50.94 -30))'))
    okAdd,_=source.addFeatures([novo])
    okDel=source.deleteFeatures([target.id()])
    try:
        source.undo_last_save(); desfazer=None
    except ValueError as error:
        desfazer=str(error)
    check('escrita direta no provedor recusada com o motivo, sem pedido ao repasse',
          not okAttr and not okAdd and not okDel and len(escritas())==antes and
          estado.features['cobter_massa_dagua_a'][estado.f2]['properties']['nome']=='Lago B' and
          desfazer and 'só para ver' in desfazer and any('só para ver' in e for e in source.errors()),
          (okAttr,okAdd,okDel,len(escritas())-antes,desfazer,list(source.errors())[-1:]))
    check('sem microcontrole e sem grade de revisão gravada',not ctrl.layersMonitoring and ctrl.screenMonitoring is None and
          not estado.features['aux_grid_revisao_a'] and not escritas(),(len(ctrl.layersMonitoring),len(escritas())))
    n=len(log['mensagens'])
    ctrl.showEndActivityDialog(); ctrl.showReportErrorDialog()
    avisos=[m['texto'] for m in log['mensagens'][n:]]
    check('Finalizar e Reportar recusados com o motivo, sem chamada ao SAP',
          len(avisos)==2 and all('só para ver' in t for t in avisos) and not estado.finalizacoes,avisos)
    ctrl.qgis.getMainWindow=lambda:None
    panel=ctrl.showVersioningPanel()
    history=panel.findChild(QtWidgets.QPushButton,'versioningQuery')
    check('painel do versionamento só com a consulta da feição',panel.somenteLeitura and panel.undoButton.isHidden() and
          panel.splitButton.isHidden() and panel.fuseButton.isHidden() and panel.deprecateButton.isHidden() and
          panel.reclassifyButton.isHidden() and all(b.isHidden() for b in panel.gestureButtons.values()) and
          panel.pull.isHidden() and not history.isHidden())
    panel.guard(panel.undo)
    check('desfazer pelo painel recusado, sem pedido','só para ver' in panel.notice.text() and not escritas(),panel.notice.text())
    panel.close()

    # Acompanha a geração -----------------------------------------------------------
    loads=source.loads
    with estado.lock:
        estado.features['cobter_massa_dagua_a'][estado.f1]['properties']['nome']='Lago A do operador'
        estado.generation+=1
    esperar(1500)
    names=sorted(f['nome'] for f in cobter.getFeatures())
    status=[p for p in servico() if p['path'].endswith('/status')]
    check('a camada acompanha a geração: o salvamento do operador aparece sem recarregar à mão',
          'Lago A do operador' in names and source.loads>loads and status and
          all(p['authorization']=='Bearer '+estado.token for p in status),(names,loads,source.loads,len(status)))
    loads=source.loads; consultas=len(status)
    esperar(1000)
    status=[p for p in servico() if p['path'].endswith('/status')]
    check('sem geração nova, nada se relê (só a consulta do status)',source.loads==loads and len(status)>consultas,(loads,source.loads))
    log['gerente'].update(acompanhamento=versioning.follower().ticks,releituras=versioning.follower().reloads)

    # 2. Sem a sessão: o caminho antigo, com o login deste plugin -------------------
    project.removeAllMapLayers()
    check('login do plugin (caminho antigo)',ctrl.authUser(servidor_falso.USER,'senha-de-teste',url))
    dock=Main.startPluginExternally(plugin,{'dados':estado.pacote()})
    check('sem sessão: painel montado, sem sessão externa e editável',dock is not None and ctrl.externalSession is None and not ctrl.isReadOnly())
    ctrl.loadActivityLayers()
    again=next((l for l in project.mapLayers().values() if isinstance(l,QgsVectorLayer) and l.name()=='cobter_massa_dagua_a'),None)
    check('sem sessão: camada editável como antes',again is not None and again.isValid() and 'somente_leitura' not in again.source() and
          not again.dataProvider().read_only and again.supportsEditing() and again.startEditing(),
          again.source() if again is not None else None)
    again.rollBack()


def moldura(ctrl,sap,estado,project,iface):
    """Verificador da moldura com a UT em EPSG:31982 e a camada em 4674 (achado do
    piloto de 2026-12-03). O código anterior cortava o `SRID=` da UT e comparava as
    coordenadas UTM com a feição em graus: nada intersectava, e a feição adquirida
    DENTRO da UT era apagada com "fora da moldura"."""
    from qgis.core import (QgsApplication,QgsCoordinateReferenceSystem,QgsCoordinateTransform,QgsFeature,QgsGeometry,
                           QgsVectorLayer)
    capturado=[]
    # O QGIS 4.2.1 emite só o messageReceivedWithFormat; o messageReceived de três
    # argumentos não dispara mais (medido em 2026-12-05).
    mensagens=QgsApplication.messageLog()
    if hasattr(mensagens,'messageReceivedWithFormat'):
        mensagens.messageReceivedWithFormat.connect(lambda message,tag,level,fmt:capturado.append((tag,message)))
    else:
        mensagens.messageReceived.connect(lambda message,tag,level:capturado.append((tag,message)))
    ut=QgsGeometry.fromWkt('POLYGON((-51.02 -30.02,-50.9 -30.02,-50.9 -29.95,-51.02 -29.95,-51.02 -30.02))')
    ut.transform(QgsCoordinateTransform(QgsCoordinateReferenceSystem('EPSG:4674'),QgsCoordinateReferenceSystem('EPSG:31982'),project))
    ewkt='SRID=31982;'+ut.asWkt()
    def emUtm(dados):
        dados['atividade']['geom']=ewkt
        return dados
    estado.ajuste=emUtm
    ctrl.sapActivity=sap.getActivity()
    check('UT do pacote em EPSG:31982',ctrl.sapActivity.getEPSG()=='31982',ctrl.sapActivity.getWorkUnitGeometry()[:40])
    ctrl.loadActivityLayers()
    cobter=next((l for l in project.mapLayers().values() if isinstance(l,QgsVectorLayer) and l.name()=='cobter_massa_dagua_a'),None)
    check('camada versionada em EPSG:4674',cobter is not None and cobter.crs().authid()=='EPSG:4674')
    iface.activeLayer.return_value=cobter
    dentro='POLYGON((-50.96 -29.99,-50.955 -29.99,-50.955 -29.985,-50.96 -29.985,-50.96 -29.99))'
    fora='POLYGON((-50.5 -29.5,-50.49 -29.5,-50.49 -29.49,-50.5 -29.49,-50.5 -29.5))'

    def adquirir(wkt):
        feature=QgsFeature(cobter.fields())
        index=cobter.fields().indexFromName('dsg_id')
        feature.setAttribute(index,cobter.dataProvider().defaultValue(index))
        feature.setGeometry(QgsGeometry.fromWkt(wkt))
        cobter.addFeature(feature)
        return len(cobter.editBuffer().addedFeatures())

    def criticas(n): return [m['texto'] for m in log['mensagens'][n:] if m['tipo']=='critical']

    n=len(log['mensagens'])
    check('editar',cobter.startEditing())
    ficou=adquirir(dentro)
    check('feição adquirida DENTRO da UT (UT em 31982, camada em 4674) fica',ficou==1 and not criticas(n),(ficou,criticas(n)))
    cobter.rollBack()
    n=len(log['mensagens'])
    cobter.startEditing()
    ficou=adquirir(fora)
    check('feição adquirida FORA da UT sai com "fora da moldura"',ficou==0 and any('fora da moldura' in t for t in criticas(n)),(ficou,criticas(n)))
    cobter.rollBack()

    alvo=next(f for f in cobter.getFeatures() if f['dsg_id']==estado.f1)
    n=len(log['mensagens'])
    cobter.startEditing()
    cobter.changeGeometry(alvo.id(),QgsGeometry.fromWkt('POLYGON((-50.97 -29.98,-50.965 -29.98,-50.965 -29.975,-50.97 -29.975,-50.97 -29.98))'))
    mudou=alvo.id() in cobter.editBuffer().changedGeometries()
    check('geometria mudada para DENTRO da UT fica',mudou and not criticas(n),(mudou,criticas(n)))
    cobter.rollBack()
    n=len(log['mensagens'])
    cobter.startEditing()
    cobter.changeGeometry(alvo.id(),QgsGeometry.fromWkt(fora))
    mudou=alvo.id() in cobter.editBuffer().changedGeometries()
    check('geometria mudada para FORA da UT é desfeita com o aviso',not mudou and any('fora da moldura' in t for t in criticas(n)),(mudou,criticas(n)))
    cobter.rollBack()

    # Moldura sem EPSG (o verificador não sabe comparar): nada se apaga, e o motivo vai ao log.
    ctrl.validateUserOperations.setWorkspaceWkt(ctrl.sapActivity.getFrameWkt())
    ctrl.validateUserOperations.start()
    n=len(log['mensagens'])
    cobter.startEditing()
    ficou=adquirir(fora)
    check('moldura sem EPSG: a feição do operador não é apagada, e o log diz por quê',
          ficou==1 and not criticas(n) and any('Verificação da moldura desligada' in m for _,m in capturado),
          (ficou,criticas(n),capturado[-3:]))
    cobter.rollBack()


def copia(value):
    return json.loads(json.dumps(value))


def item_campo_a_campo(estado,servidor_falso):
    """Item de merge com três diferenças: `nome` mudado dos dois lados (conflito),
    `tipo_massa_dagua` mudado só no lote e a geometria mudada só na atividade.
    No merge o lote é `ours` (deles) e a atividade `theirs` (meu)."""
    base={'id':estado.f1,'properties':{'nome':'Lago A','tipo_massa_dagua':1,'subfase_id':7},'geometry':servidor_falso.square(-51.0,-30.0)}
    lote=dict(copia(base),properties={'nome':'Lago A do lote','tipo_massa_dagua':2,'subfase_id':7})
    atividade=dict(copia(base),properties={'nome':'Lago A da atividade','tipo_massa_dagua':1,'subfase_id':7},
                   geometry=servidor_falso.square(-51.002,-30.0))
    return {'dataset':'cobter_massa_dagua_a','feature_id':estado.f1,'status':'conflict',
            'conflicts':[{'field':'nome','reason':'concurrent_update:nome','kind':'concurrent_update'}],'base':base,'ours':lote,'theirs':atividade,'result':None}


def conflitos(ctrl,sap,estado,layers,iface,project,qgisApi):
    """Tela de conflitos campo a campo, "Atualizar com o lote" e "Conflitos pendentes".

    Como reprova o código anterior: a tela antiga não tem a tabela de campos
    (`fields`, `set_choice`, `decide_composed`) nem a prévia no mapa (`preview`),
    e abre com 900x600, maior que a tela de 800x600 do QGIS sem interface; o
    painel antigo esconde "Atualizar com o lote" (PULL_ROUTE_AVAILABLE falso) e
    responde "O SAP ainda não oferece a atualização", sem pedido ao SAP; o painel
    aberto pelo controlador não tinha "Conflitos pendentes" (sem `conflicts`)."""
    from qgis.core import QgsCoordinateReferenceSystem
    from qgis.PyQt import QtWidgets
    import servidor_falso
    from SAP_Operador.modules.versionamento import painel, provider as versioning

    serviceBase=ctrl.getVersioningServiceBase()
    client=painel.connection_for(serviceBase).client
    cobter=layers['cobter_massa_dagua_a']
    utm=QgsCoordinateReferenceSystem('EPSG:31982')
    try: iface.mapCanvas().setDestinationCrs(utm)
    except Exception: pass
    project.setCrs(utm)

    def resolves(): return [p for p in estado.pedidos if p['method']=='POST' and p['path'].endswith('/resolve')]
    def aberta(item,repo=None):
        item['status']='conflict'; item['result']=None
        estado.items=[item]
        dialog=painel.ConflictDialog(None,painel.SessionResolver(client,repo or estado.sessao_repo,estado.sessao,estado.atividade))
        dialog.table.selectRow(0)
        return dialog

    # 1. A tabela campo a campo, as escolhas iniciais e o tamanho ----------------------
    estado.sessao_repo=estado.lote
    item=item_campo_a_campo(estado,servidor_falso)
    dialog=aberta(item)
    check('tela de conflitos: uma linha por campo e a da geometria',
          getattr(dialog,'rows',None)==['nome','tipo_massa_dagua','subfase_id','$geometry'],getattr(dialog,'rows',None))
    check('escolhas iniciais: conflito fica no meu, o campo que só o lote mudou vem do lote, a geometria que só eu mudei é a minha',
          dialog.choices()=={'nome':'mine','tipo_massa_dagua':'theirs','subfase_id':'mine','$geometry':'mine'},dialog.choices())
    # A ordem da grade desde 2026-12-11: Campo, Resultado, Minha edição, a outra e Original.
    check('campo em conflito marcado na tabela, e o Resultado logo depois do Campo, começando pela minha',
          dialog.fields.item(0,0).text()=='nome (conflito)' and dialog.fields.item(0,1).text()=='Lago A da atividade' and
          dialog.fields.item(0,2).text()=='Lago A da atividade' and dialog.fields.item(0,3).text()=='Lago A do lote' and
          dialog.fields.item(0,4).text()=='Lago A',[dialog.fields.item(0,c).text() for c in range(5)])
    screen=QtWidgets.QApplication.primaryScreen().availableGeometry()
    hint=dialog.minimumSizeHint()
    check('o painel cabe na tela disponível (1366x768 e menores)',hint.width()<=screen.width() and hint.height()<=screen.height(),
          (hint.width(),hint.height(),screen.width(),screen.height()))

    # 2. A prévia no mapa: três bandas no SRC do mapa (EPSG:31982), transformadas de 4674.
    drawn=sorted(dialog.preview.geometries)
    box=dialog.preview.geometries.get('result').boundingBox() if 'result' in dialog.preview.geometries else None
    check('prévia no mapa: meu, deles e resultado, no SRC do mapa',
          drawn==['mine','result','theirs'] and dialog.preview.crs.authid()=='EPSG:31982' and box is not None and
          100000<box.xMinimum()<900000 and 6000000<box.yMinimum()<7500000 and
          all(band.numberOfVertices()>0 for band in dialog.preview.bands.values()),
          (drawn,dialog.preview.crs.authid(),box.toString() if box else None))
    mine_box=dialog.preview.geometries['mine'].boundingBox(); theirs_box=dialog.preview.geometries['theirs'].boundingBox()
    check('prévia: o resultado segue a escolha da geometria (meu)',box==mine_box and box!=theirs_box,(box.toString(),mine_box.toString()))
    dialog.set_choice('$geometry','theirs')
    check('prévia: trocar a geometria para "deles" redesenha o resultado',
          dialog.preview.geometries['result'].boundingBox()==dialog.preview.geometries['theirs'].boundingBox())
    dialog.set_choice('$geometry','mine')

    # 3. Editar um campo exige justificativa: recusa na tela, nada ao serviço.
    sent=len(resolves())
    dialog.set_choice('nome','edit'); dialog.set_typed('nome','Lago A conferido')
    dialog.reason.setText('   '); dialog.edit.click()
    check('campo editado sem justificativa: recusado na tela, sem pedido',
          len(resolves())==sent and dialog.notice.text()==painel.EDIT_REASON_REQUIRED and item['status']=='conflict',
          (len(resolves())-sent,dialog.notice.text()))

    # 4. Composição com campo editado, campo do lote e geometria minha: o corpo do resolve.
    dialog.reason.setText('nome conferido em campo'); dialog.edit.click()
    decision=estado.decisoes[-1] if len(resolves())>sent else None
    check('composição campo a campo: nome digitado, tipo do lote, geometria da atividade',
          decision is not None and decision['result']['properties']=={'nome':'Lago A conferido','tipo_massa_dagua':2,'subfase_id':7} and
          decision['result']['geometry']==item['theirs']['geometry'] and decision['result']['id']==estado.f1 and
          decision['delete'] is False and decision['reason']=='nome conferido em campo',(decision,dialog.notice.text()))

    # 5. Mistura sem digitação que guarda tudo o que o lote mudou: justificativa
    # opcional, vai o resumo da composição. (Desde 2026-12-03, a mistura que descarta
    # a mudança do lote num campo exige justificativa: ver justificativa_ao_descartar.)
    dialog=aberta(item)
    dialog.set_choice('nome','theirs'); dialog.edit.click()
    decision=estado.decisoes[-1]
    # Desde 2026-12-11 vai a justificativa que a escolha sugere ("Valor composto: ...").
    check('mistura dos lados sem digitar: grava, com a sugerida "Valor composto: ..."',
          decision['result']['properties']=={'nome':'Lago A do lote','tipo_massa_dagua':2,'subfase_id':7} and
          decision['result']['geometry']==item['theirs']['geometry'] and
          decision['reason']=='Valor composto: nome da outra; tipo_massa_dagua da outra; geometria da minha.',decision)

    # 6. Geometria do lote com os campos meus: a geometria é escolha à parte.
    dialog=aberta(item)
    dialog.set_choice('tipo_massa_dagua','mine'); dialog.set_choice('$geometry','theirs')
    dialog.reason.setText('tipo conferido na imagem'); dialog.edit.click()
    decision=estado.decisoes[-1]
    check('geometria escolhida à parte: a do lote, com os atributos da atividade',
          decision['result']['geometry']==item['ours']['geometry'] and decision['result']['properties']['nome']=='Lago A da atividade',decision)

    # 7. Os atalhos e a exclusão.
    dialog=aberta(item); dialog.allMine.click(); dialog.reason.setText('o meu vale'); dialog.edit.click()
    check('"Usar a minha" em todos e gravar: a atividade inteira (no merge, a origem)',
          estado.decisoes[-1]['result']==item['theirs'] and estado.decisoes[-1]['reason']=='o meu vale',estado.decisoes[-1])
    dialog=aberta(item); dialog.allTheirs.click(); dialog.edit.click()
    check('"Usar a outra" em todos e gravar: o lote inteiro',estado.decisoes[-1]['result']==item['ours'],estado.decisoes[-1])
    dialog=aberta(item); sent=len(resolves())
    dialog.delete.setChecked(True); dialog.edit.click()
    check('excluir no resultado sem justificativa: recusado (nenhum lado excluiu)',len(resolves())==sent and
          dialog.notice.text()==painel.EDIT_REASON_REQUIRED,dialog.notice.text())
    dialog.reason.setText('feição duplicada'); dialog.edit.click()
    decision=estado.decisoes[-1]
    check('excluir no resultado com justificativa: delete verdadeiro e resultado nulo',
          decision['delete'] is True and decision['result'] is None and decision['reason']=='feição duplicada',decision)

    # 8. Geometria inválida e sentido de linha: o motivo na tela, a geometria marcada.
    invalid=dict(item_campo_a_campo(estado,servidor_falso),conflicts=[
        {'field':'$geometry','reason':'invalid_result_geometry:result:self_intersection:Self-intersection at or near point','kind':'invalid_result_geometry'},
        {'field':'$geometry','reason':'direction_reversed:theirs','kind':'direction_reversed'}])
    dialog=aberta(invalid)
    check('geometria inválida e sentido de linha: motivos na tela e a geometria marcada',
          'geometria inválida' in dialog.reasons.text() and 'sentido da linha' in dialog.reasons.text() and
          dialog.fields.item(3,0).text()=='Geometria (conflito)',(dialog.reasons.text(),dialog.fields.item(3,0).text()))

    # 9. Depreciação: só "Aceitar a depreciação", a tabela travada.
    absent={'dataset':'cobter_massa_dagua_a','feature_id':estado.f2,'status':'conflict','only_absent':True,
            'conflicts':[{'field':'$feature','reason':'deprecate_update','kind':'deprecate_update','message':'A feição foi depreciada no lote.'}],
            'base':copia(estado.features['cobter_massa_dagua_a'][estado.f2]),'ours':None,
            'theirs':copia(estado.features['cobter_massa_dagua_a'][estado.f2]),'result':None}
    dialog=aberta(absent)
    check('depreciação: só "Aceitar a depreciação", sem os atalhos e com a tabela travada',
          not dialog.deprecation.isHidden() and dialog.allMine.isHidden() and dialog.useTheirs.isHidden() and dialog.edit.isHidden() and
          not any(dialog.result_editable(name) for name in dialog.rows))
    realExec=painel.Form.exec
    try:
        painel.Form.exec=preencher(QtWidgets,{'reason':''},{})
        dialog.deprecation.click()
    finally:
        painel.Form.exec=realExec
    check('depreciação aceita: feição ausente com "Aceitar a depreciação (sem justificativa)"',
          estado.decisoes[-1]['delete'] is True and estado.decisoes[-1]['result'] is None and
          estado.decisoes[-1]['reason']=='Aceitar a depreciação (sem justificativa)',estado.decisoes[-1])

    # 10. No pull o lado do operador é o destino (`ours`, o clone): "Meu" é a atividade.
    estado.sessao_repo=estado.atividade
    dialog=aberta(item_campo_a_campo(estado,servidor_falso))
    check('pull: a coluna "Meu" mostra o que a atividade gravou',dialog.fields.item(0,2).text()=='Lago A da atividade',
          dialog.fields.item(0,2).text())
    dialog.set_choice('tipo_massa_dagua','mine'); dialog.reason.setText('a atividade vale'); dialog.edit.click()
    check('pull: tudo "Minha" grava a atividade inteira',
          estado.decisoes[-1]['result']['properties']['nome']=='Lago A da atividade' and
          estado.decisoes[-1]['result']['properties']['tipo_massa_dagua']==1 and
          estado.decisoes[-1]['reason']=='a atividade vale',estado.decisoes[-1])

    # Atualizar com o lote ---------------------------------------------------------------
    ctrl.qgis.getMainWindow=lambda:None
    # A revisão do modelo (4.10.0): o lote e a base em r2, o clone em r1.
    estado.rev_lote=2; estado.rev_base=2
    panel=ctrl.showVersioningPanel()
    check('painel do controlador com "Atualizar com o lote" e "Conflitos pendentes"',
          not panel.pull.isHidden() and not panel.conflictsButton.isHidden(),(panel.pull.isHidden(),panel.conflictsButton.isHidden()))
    modelo=panel.findChild(QtWidgets.QLabel,'versioningModel')
    linhas=modelo.text().split('\n') if modelo else []
    check('modelo no painel: clone r1 ATRASADO com o que fazer, lote e base em r2 sem selo',
          modelo is not None and not modelo.isHidden() and len(linhas)>=3 and
          linhas[0].startswith('Modelo do clone da atividade: r1, EDGV Topo 2.0 0.20.0') and 'ATRASADO: o lote está em r2' in linhas[0] and
          'O Atualizar traz o modelo novo' in linhas[0] and
          linhas[1]=='Modelo do lote: r2, EDGV Topo 2.0 0.21.0' and linhas[2]=='Modelo da base: r2, EDGV Topo 2.0 0.21.0',linhas)
    alertaAtras=(modelo.property('atrasado'),modelo.styleSheet())
    # P7 (chefe, 2026-12-12): o atraso é só do lote. Clone e lote em r1, base em r2: a atividade
    # está em dia, com a nota discreta e sem a cor de alerta; o selo fica na linha do lote.
    estado.rev_lote=1; estado.rev_base=2
    panel.refresh_model()
    linhas=modelo.text().split('\n')
    check('P7: em dia com o lote, lote atrás da base: nota sem selo na atividade, selo no lote, e o alerta da tela apagado',
          alertaAtras[0] is True and '#a23434' in alertaAtras[1] and
          linhas[0]=='Modelo do clone da atividade: r1, EDGV Topo 2.0 0.20.0 · em dia com o lote; o lote está atrás da base; o gerente atualiza o lote.' and
          'ATRASADO: a base está em r2' in linhas[1] and modelo.property('atrasado') is False and '#a23434' not in modelo.styleSheet(),
          (alertaAtras,linhas,modelo.property('atrasado'),modelo.styleSheet()))
    estado.rev_lote=2; estado.rev_base=2
    panel.refresh_model()
    estado.items=[]
    target=next(f for f in cobter.getFeatures() if f['dsg_id']==estado.f3)
    cobter.startEditing(); cobter.changeAttributeValue(target.id(),cobter.fields().indexFromName('nome'),'não salvo')
    asked=len(estado.atualizacoes)
    panel.pull.click()
    check('atualizar com buffer não salvo: recusado com a camada, sem pedido ao SAP',
          len(estado.atualizacoes)==asked and panel.notice.text().startswith(painel.PULL_UNSAVED) and 'cobter_massa_dagua_a' in panel.notice.text(),
          panel.notice.text())
    cobter.rollBack()

    changed=copia(estado.features['cobter_massa_dagua_a'][estado.f3]); changed['properties']['nome']='Lago C do lote'
    estado.pull_mudancas={'cobter_massa_dagua_a':{estado.f3:changed}}
    panel.pull.click()
    names=sorted(f['nome'] for f in cobter.getFeatures())
    check('atualizar sem conflito: rota do SAP chamada e a camada relida',
          len(estado.atualizacoes)==asked+1 and estado.atualizacoes[-1]=='/api/versionamento/atividade/101/atualizar' and
          'Lago C do lote' in names and 'atualizado' in panel.notice.text(),(estado.atualizacoes[asked:],names,panel.notice.text()))
    check('atualizar sobe o modelo do clone e diz de qual revisão para qual, com o resumo; o selo some',
          estado.rev_clone==2 and 'O modelo do clone da atividade subiu de r1 para r2 (EDGV Topo 2.0 0.21.0): '
          '2 valores novos de domínio e 1 rótulo de valor trocado.' in panel.notice.text() and
          panel.notice.text().count('subiu de r1 para r2')==1 and 'ATRASADO' not in modelo.text() and
          modelo.text().startswith('Modelo do clone da atividade: r2, EDGV Topo 2.0 0.21.0'),(panel.notice.text(),modelo.text()))
    # A perda na subida (409 `modelo_com_perda`): não aceita, nada muda; aceita com motivo, repete com `aceitar_perda`.
    estado.rev_lote=3; estado.perdas_modelo=[{'class':'cobter_massa_dagua_a','dsg_id':estado.f1,'step':0,'field':'tipo_massa_dagua',
                                              'before':'1','after':None,'unintegrated':True}]
    vistos=[]
    painel.set_loss_decider(lambda dados,acao:(vistos.append((dados,acao)),None)[1])
    try:
        asked=len(estado.atualizacoes)
        panel.pull.click()
        recusada=panel.notice.text()
        check('perda não aceita: nada muda, o aviso diz como seguir e o pedido não se repete',
              len(estado.atualizacoes)==asked+1 and estado.rev_clone==2 and not estado.aceites and
              recusada.startswith('Perda não aceita') and len(vistos)==1 and vistos[0][1]=='Atualizar' and
              vistos[0][0].get('total')==1,(recusada,estado.atualizacoes[asked:],vistos))
        painel.set_loss_decider(lambda dados,acao:'  valor retirado pela EDGV nova  ')
        asked=len(estado.atualizacoes)
        panel.pull.click()
        check('perda aceita: o pedido se repete com aceitar_perda e o motivo aparado, e o clone sobe',
              len(estado.atualizacoes)==asked+2 and estado.rev_clone==3 and
              estado.aceites==[{'origem':'atualizar','aceitar_perda':{'motivo':'valor retirado pela EDGV nova'}}] and
              'subiu de r2 para r3' in panel.notice.text() and
              'Perda aceita: 1 valor (cobter_massa_dagua_a: 1), com o motivo "valor retirado pela EDGV nova". Recibo: '
              'atualização do modelo nº '+str(estado.atualizacao_seq) in panel.notice.text(),
              (estado.aceites,panel.notice.text()))
        dialogo=painel.LossDialog(None,{'atualizacao_id':77,'perdas':estado.perdas_modelo,'total':1})
        dialogo.reason.setPlainText(' curto ')
        dialogo.accept()
        check('diálogo da perda: lista a perda e recusa motivo curto sem fechar',
              dialogo.table.rowCount()==1 and dialogo.table.item(0,2).text()=='tipo_massa_dagua' and
              dialogo.table.item(0,5).text()=='não integrada' and not dialogo.problem.isHidden() and
              dialogo.result()!=QtWidgets.QDialog.DialogCode.Accepted,dialogo.problem.text())
        dialogo.close()
        # Os dados que o 409 trouxe, na forma do SAP 3.63.0 (`modelo.recusaComPerda`: a contagem por classe).
        porClasse=painel.LossDialog(None,vistos[0][0])
        # 4.12.0 (fase 3): a medida por classe em duas colunas, a classe e o total, e "nada mudou ainda".
        check('diálogo da perda com os dados do 409 do SAP: a classe e a contagem, sem "mostra N de M"',
              porClasse.table.rowCount()==1 and porClasse.table.columnCount()==2 and
              porClasse.table.item(0,0).text()=='cobter_massa_dagua_a' and porClasse.table.item(0,1).text()=='1' and
              'por classe' in porClasse.findChild(QtWidgets.QLabel,'modelLossHeader').text() and
              porClasse.findChild(QtWidgets.QLabel,'modelLossHeader').text().startswith('Nada mudou ainda.'),
              (vistos[0][0],[porClasse.table.item(0,c).text() for c in range(porClasse.table.columnCount())]))
        porClasse.close()
    finally:
        painel.set_loss_decider(None); estado.perdas_modelo=None

    # 409 do pull: abre a tela de conflitos (sessão no clone); resolvida, atualiza de novo.
    estado.items=[item_campo_a_campo(estado,servidor_falso)]; estado.sessao_repo=estado.atividade
    seen={}
    from qgis.PyQt.QtCore import QTimer
    realOpen=painel.ConflictDialog.open
    def resolver(dialog):
        realOpen(dialog)
        seen['repo']=dialog.resolver.repo; seen['rotulo']=dialog.retry.text()
        dialog.table.selectRow(0); dialog.decide('mine',reason='o meu vale',ask=False)
        QTimer.singleShot(0,dialog.retry.click)
        return dialog
    try:
        painel.ConflictDialog.open=resolver
        asked=len(estado.atualizacoes)
        panel.pull.click(); seen['na_hora']=panel.notice.text()
        esperar(300)
    finally:
        painel.ConflictDialog.open=realOpen
    # O botão final diz o que a sessão pede (2026-12-11): "Atualizar com o lote", não "Atualizar de novo".
    # O painel não espera (2026-12-11): na hora, o aviso de que os conflitos estão no painel.
    check('atualizar com 409: o painel abre na sessão do clone, com "Atualizar com o lote", e o pedido se repete ao aceitar',
          seen.get('repo')==estado.atividade and seen.get('rotulo')=='Atualizar com o lote' and len(estado.atualizacoes)==asked+2 and
          seen.get('na_hora','').startswith('Conflitos a decidir no painel') and
          estado.items[0]['status']=='resolved' and 'atualizado' in panel.notice.text(),(seen,estado.atualizacoes[asked:],panel.notice.text()))

    # Conflitos pendentes ---------------------------------------------------------------
    estado.items=[item_campo_a_campo(estado,servidor_falso)]
    def fechar(dialog):
        realOpen(dialog); QTimer.singleShot(0,dialog.reject); return dialog
    try:
        painel.ConflictDialog.open=fechar
        panel.pull.click(); esperar(300)
    finally:
        painel.ConflictDialog.open=realOpen
    check('atualizar com 409 e o painel fechado: o aviso aponta "Conflitos pendentes"','Conflitos pendentes' in panel.notice.text(),panel.notice.text())
    for rota in (True,False):
        estado.rota_sessao=rota; sap.lastConflict=None; seen.clear(); before=len(estado.pedidos)
        try:
            painel.ConflictDialog.open=lambda dialog:(seen.update(repo=dialog.resolver.repo,sessao=dialog.resolver.session),
                                                       realOpen(dialog),dialog.reject())[1]
            panel.conflictsButton.click()
        finally:
            painel.ConflictDialog.open=realOpen
        paths=[p['path'] for p in estado.pedidos[before:]]
        via=('/api/versionamento/atividade/101/sessao' in paths) if rota else any(p.endswith('/repos/'+estado.atividade+'/sessions') for p in paths)
        check('"Conflitos pendentes" reabre a sessão '+('guardada pelo SAP' if rota else 'de pull do clone (servidor sem a rota)'),
              seen=={'repo':estado.atividade,'sessao':estado.sessao} and via,(seen,paths[:8]))
    estado.items=[]; estado.sessao_guardada=None
    panel.conflictsButton.click()
    check('"Conflitos pendentes" sem sessão: diz que não há',panel.notice.text()=='Nenhuma sessão com conflito pendente nesta atividade.',
          panel.notice.text())


def salvamento(ctrl,sap,estado,layers,iface,project,qgisApi):
    """Edição sobre geração vencida, salvamento sem resposta (J3), `request_reused`,
    marcas de revisão pendentes no desfazer e a senha fora do projeto (D6).

    Como reprova o código anterior: depois de "Recarregar camada" o salvamento
    sobrescrevia em silêncio o campo que o serviço também mudou (sem tela de
    sobreposição); a chave do salvamento só vivia na memória (nenhum registro
    no perfil, nenhum aviso ao reabrir, e a repetição noutra instância saía com
    request_id novo); o `request_reused` caía na frase genérica de recusa; o
    desfazer recusava com as marcas de revisão no buffer da grade; e a senha
    ficava em base64 na variável `productiontools:password` do projeto, e o
    projeto reaberto entrava sozinho com ela."""
    import tempfile
    from pathlib import Path
    from qgis.core import QgsExpressionContextUtils,QgsFeature,QgsGeometry,QgsVectorLayer
    from qgis.PyQt import QtWidgets
    import servidor_falso
    from SAP_Operador.modules.versionamento import camadas, painel, provider as versioning
    from SAP_Operador.modules.versionamento.client import ServiceError

    def senha_no_projeto():
        return QgsExpressionContextUtils.projectScope(project).hasVariable('productiontools:password')
    # Os registros de salvamento sem resposta numa pasta só desta prova (vazia).
    pasta=Path(tempfile.mkdtemp(prefix='sap-pendentes-'))
    versioning.PENDING_DIRECTORY=pasta

    # D6: login ------------------------------------------------------------------------
    check('D6: depois do login o projeto não tem a variável da senha (a de um projeto antigo saiu)',not senha_no_projeto())
    check('D6: a senha do login fica só na memória',ctrl.getRememberedPassword()=='senha-de-teste')

    serviceBase=ctrl.getVersioningServiceBase()
    cobter=layers['cobter_massa_dagua_a']
    nome=cobter.fields().indexFromName('nome')
    reports=versioning_reports()

    # Edição sobre geração vencida -------------------------------------------------------
    realOverlap=painel.OverlapDialog.exec
    def sobreposicao(decision,seen):
        def run(dialog):
            seen['linhas']=[(dialog.table.item(r,0).text(),dialog.table.item(r,1).text(),dialog.table.item(r,3).text(),dialog.table.item(r,4).text())
                            for r in range(dialog.table.rowCount())]
            dialog.choose(decision)
            return QtWidgets.QDialog.DialogCode.Accepted
        return run
    for decision,mine,server,expected in ((versioning.OVERLAP_TAKE_SERVER,'Lago B meu','Lago B do serviço','Lago B do serviço'),
                                          (versioning.OVERLAP_KEEP_MINE,'Lago B meu de novo','Lago B do serviço 2','Lago B meu de novo')):
        target=next(f for f in cobter.getFeatures() if f['dsg_id']==estado.f2)
        cobter.startEditing(); cobter.changeAttributeValue(target.id(),nome,mine)
        with estado.lock:
            estado.features['cobter_massa_dagua_a'][estado.f2]['properties']['nome']=server
            estado.generation+=1
        check('geração vencida: o salvamento é recusado ('+decision+')',not cobter.commitChanges(False) and cobter.isModified())
        painel.reload_layers([cobter])
        seen={}
        try:
            painel.OverlapDialog.exec=sobreposicao(decision,seen)
            saved=cobter.commitChanges(False)
        finally:
            painel.OverlapDialog.exec=realOverlap
        stored=estado.features['cobter_massa_dagua_a'][estado.f2]['properties']['nome']
        check('recarregada: a tela lista o campo que o serviço também mudou, e vale a escolha ('+decision+')',
              saved and seen.get('linhas')==[(estado.f2,'nome',server,mine)] and stored==expected,
              (saved,seen,stored,cobter.commitErrors()))
        cobter.commitChanges(True)
    # Campos diferentes: o operador muda o nome, o serviço muda o tipo; nada a perguntar.
    target=next(f for f in cobter.getFeatures() if f['dsg_id']==estado.f2)
    cobter.startEditing(); cobter.changeAttributeValue(target.id(),nome,'Lago B final')
    with estado.lock:
        estado.features['cobter_massa_dagua_a'][estado.f2]['properties']['tipo_massa_dagua']=2
        estado.generation+=1
    cobter.commitChanges(False); painel.reload_layers([cobter]); seen={}
    try:
        painel.OverlapDialog.exec=sobreposicao(None,seen)
        saved=cobter.commitChanges(True)
    finally:
        painel.OverlapDialog.exec=realOverlap
    stored=estado.features['cobter_massa_dagua_a'][estado.f2]['properties']
    check('campos diferentes: sem pergunta, o nome do operador e o tipo do serviço ficam',
          saved and not seen and stored['nome']=='Lago B final' and stored['tipo_massa_dagua']==2,(saved,seen,stored))

    # Salvamento sem resposta (J3) ----------------------------------------------------------
    def registros(): return sorted(pasta.glob('*.json'))
    def cortar(depois):
        """POST /features sem resposta: `depois` o servidor grava e a resposta se perde;
        senão o pedido não chega. Devolve a função que desfaz o corte."""
        client=painel.connection_for(serviceBase).client; real=client.request_text
        def request_text(path,body_text=None,method=None,timeout=30):
            if method=='POST' and path.endswith('/features'):
                if depois: real(path,body_text,method,timeout)
                raise ServiceError('Servidor SAP inacessível: tempo esgotado')
            return real(path,body_text,method,timeout)
        client.request_text=request_text
        return lambda:setattr(client,'request_text',real)
    def adicionar(layer,identity=None,name='Lago J3'):
        feature=QgsFeature(layer.fields())
        index=layer.fields().indexFromName('dsg_id')
        feature.setAttribute(index,identity or layer.dataProvider().defaultValue(index))
        feature.setAttribute(layer.fields().indexFromName('nome'),name); feature.setAttribute(layer.fields().indexFromName('tipo_massa_dagua'),1)
        feature.setGeometry(QgsGeometry.fromWkt('POLYGON((-50.94 -30,-50.93 -30,-50.93 -29.99,-50.94 -29.99,-50.94 -30))'))
        layer.addFeature(feature)
        return str(feature['dsg_id'])
    def reabrir():
        for layer in [l for l in project.mapLayers().values() if l.providerType()=='dsgversioning' and camadas.tabelaDaCamada(l)[1]=='cobter_massa_dagua_a']:
            if layer.isEditable(): layer.rollBack()
            project.removeMapLayer(layer.id())
        n=len(log['mensagens'])
        loaded,_=camadas.abrirCamadas(serviceBase,ctrl.sapActivity.getVersioning(),[{'schema':'edgv','nome':'cobter_massa_dagua_a'}])
        return project.mapLayer(loaded[0]),[m for m in log['mensagens'][n:] if m['titulo']=='Salvamento sem resposta']

    for depois,trecho in ((True,'chegou ao servidor: 1 inclusão(ões), 0 alteração(ões), 0 exclusão(ões). Não redesenhe'),
                          (False,'não chegou: refaça essas edições')):
        cobter.startEditing(); identity=adicionar(cobter,name='Lago J3 '+('chegou' if depois else 'perdido'))
        undo=cortar(depois)
        try: saved=cobter.commitChanges(False)
        finally: undo()
        files=registros()
        record=json.loads(files[0].read_text(encoding='utf-8')) if len(files)==1 else {}
        check('J3 ('+('gravado' if depois else 'não gravado')+'): sem resposta, o registro fica no perfil antes do fechamento',
              not saved and record.get('inserts')==[identity] and record.get('dataset')=='cobter_massa_dagua_a' and
              (identity in estado.features['cobter_massa_dagua_a'])==depois,(saved,record,cobter.commitErrors()))
        # "Fechamento" do QGIS: o buffer e a instância do provedor se vão, o arquivo fica.
        cobter,avisos=reabrir()
        check('J3 ('+('gravado' if depois else 'não gravado')+'): o registro sobrevive ao fechamento e a reabertura avisa',
              len(avisos)==1 and trecho in avisos[0]['texto'] and not registros(),(avisos,[f.name for f in registros()]))

    # A repetição do mesmo pedido noutra instância do provedor reusa o request_id.
    cobter.startEditing(); identity=adicionar(cobter,name='Lago repetido')
    undo=cortar(False)
    try: cobter.commitChanges(False)
    finally: undo()
    first=json.loads(registros()[0].read_text(encoding='utf-8'))['request_id']
    cobter.rollBack(); project.removeMapLayer(cobter.id())
    # Outra instância do provedor, aberta como abrirCamadas abre, sem a conferência
    # da reabertura (o serviço que não respondeu a ela deixa o registro no disco).
    again=QgsVectorLayer(versioning.make_uri(serviceBase,estado.atividade,'cobter_massa_dagua_a','edgv','cobter_massa_dagua_a'),
                         'cobter_massa_dagua_a','dsgversioning')
    versioning.attach_layer(again); project.addMapLayer(again)
    again.startEditing(); adicionar(again,identity,'Lago repetido')
    saved=again.commitChanges(False)
    posts=[p for p in estado.pedidos if p['method']=='POST' and p['path'].endswith('/features')]
    check('J3: o mesmo pedido, noutra instância do provedor, sai com o mesmo request_id e grava uma vez',
          saved and posts[-1]['body']['request_id']==first and identity in estado.features['cobter_massa_dagua_a'] and not registros(),
          (saved,posts[-1]['body'].get('request_id'),first,again.commitErrors()))
    cobter=again

    # request_reused: frase própria, e o salvamento seguinte sai com identificador novo.
    used=next(iter(estado.pedidos_salvamento))
    target=next(f for f in cobter.getFeatures() if f['dsg_id']==estado.f3)
    cobter.startEditing(); cobter.changeAttributeValue(target.id(),nome,'Lago C reusado')
    client=painel.connection_for(serviceBase).client; real=client.request_text
    def reusar(path,body_text=None,method=None,timeout=30):
        if method=='POST' and path.endswith('/features'):
            body=json.loads(body_text); body['request_id']=used; body_text=json.dumps(body)
        return real(path,body_text,method,timeout)
    client.request_text=reusar
    try: saved=cobter.commitChanges(False)
    finally: client.request_text=real
    last=reports.last if reports else None
    check('request_reused: recusa com a frase própria, não a genérica',
          not saved and last is not None and 'já tinha sido usado com outro conteúdo' in last[2] and 'Nada foi gravado neste salvamento' not in last[2],last)
    saved=cobter.commitChanges(True)
    posts=[p for p in estado.pedidos if p['method']=='POST' and p['path'].endswith('/features')]
    check('request_reused: salvar de novo manda identificador novo e grava',
          saved and posts[-1]['body']['request_id']!=used and estado.features['cobter_massa_dagua_a'][estado.f3]['properties']['nome']=='Lago C reusado',
          (saved,cobter.commitErrors()))

    # Marcas de revisão pendentes não bloqueiam o desfazer -----------------------------------
    gridIds,_=camadas.abrirCamadas(serviceBase,ctrl.sapActivity.getVersioning(),[{'schema':'edgv','nome':'aux_grid_revisao_a'}])
    grid=project.mapLayer(gridIds[0])
    cell=servidor_falso._id()
    with estado.lock:
        estado.features['aux_grid_revisao_a'][cell]={'id':cell,'properties':{'rank':0,'visited':False,'atividade_id':101,'unidade_trabalho_id':55,'etapa_id':9},
                                                     'geometry':servidor_falso.square(-51.0,-30.0)}
        estado.generation+=1
    painel.reload_layers([cobter,grid])
    target=next(f for f in cobter.getFeatures() if f['dsg_id']==estado.f3)
    cobter.startEditing(); cobter.changeAttributeValue(target.id(),nome,'Lago C a desfazer'); check('salvar a edição a desfazer',cobter.commitChanges(True))
    mark=next(f for f in grid.getFeatures() if f['dsg_id']==cell)
    grid.startEditing(); grid.changeAttributeValue(mark.id(),grid.fields().indexFromName('visited'),True)
    grid.setCustomProperty(painel.REVIEW_MARKS_PROPERTY,True)
    iface.activeLayer.return_value=cobter
    panel=painel.VersioningPanel(None,iface,serviceBase,ctrl.sapActivity.getVersioning())
    panel.undoButton.click()
    buffered=grid.editBuffer().changedAttributeValues() if grid.isEditable() else {}
    check('marcas de revisão pendentes: o desfazer da edição do operador passa, e as marcas ficam no buffer, sem ir ao serviço',
          estado.features['cobter_massa_dagua_a'][estado.f3]['properties']['nome']=='Lago C reusado' and grid.isModified() and
          mark.id() in buffered and estado.features['aux_grid_revisao_a'][cell]['properties']['visited'] is False and
          'marcas de revisão' in panel.notice.text(),(panel.notice.text(),buffered,estado.features['aux_grid_revisao_a'][cell]['properties']))
    check('marcas de revisão salvas depois do desfazer: vão sobre o estado relido',grid.commitChanges(True) and
          estado.features['aux_grid_revisao_a'][cell]['properties']['visited'] is True,grid.commitErrors())
    grid.setCustomProperty(painel.REVIEW_MARKS_PROPERTY,False)

    # D6: projeto salvo e reaberto ------------------------------------------------------------
    arquivo=Path(tempfile.mkdtemp(prefix='sap-projeto-'))/'atividade.qgs'
    check('D6: projeto salvo',project.write(str(arquivo)))
    check('D6: o arquivo do projeto não guarda a senha','productiontools:password' not in arquivo.read_text(encoding='utf-8'))
    qgisApi.setProjectVariable('productiontools:password','senha-de-teste')
    sap.sapApi._loginCredentials=None
    pedidas=[]
    realGetText=QtWidgets.QInputDialog.getText
    class Ajustes:
        def checkPluginUpdates(self): return False
        def initSaveTimer(self): pass
    class Monitor:
        def start(self): pass
        def stop(self): pass
    settings,monitor=ctrl.prodToolsSettings,getattr(ctrl,"canvasMonitoring",None)
    ctrl.prodToolsSettings=Ajustes(); ctrl.canvasMonitoring=Monitor()
    logins=len([p for p in estado.pedidos if p['path']=='/api/login'])
    try:
        QtWidgets.QInputDialog.getText=staticmethod(lambda *a,**k:(pedidas.append(a[1:3]) or ('senha-de-teste',True)))
        ctrl.readProjectCallback()
    finally:
        QtWidgets.QInputDialog.getText=realGetText
        ctrl.prodToolsSettings,ctrl.canvasMonitoring=settings,monitor
    check('D6: projeto reaberto pede a senha de novo e tira a variável antiga',
          len(pedidas)==1 and not senha_no_projeto() and len([p for p in estado.pedidos if p['path']=='/api/login'])==logins+1 and
          ctrl.getRememberedPassword()=='senha-de-teste',(pedidas,senha_no_projeto()))


def desfazer(ctrl,sap,estado,layers,iface,project,qgisApi):
    """O desfazer cuja resposta se perde (J5b, decisão do chefe de 2026-12-05).

    O servidor falso desfaz e derruba a conexão sem responder
    (`perder_resposta_desfazer`): o QGIS vê o servidor inacessível, e o operador
    clica de novo. O desfazer leva o salvamento que nomeia (`revision`, o
    `undoable` de GET /saves); o alvo do desfazer sem resposta fica no perfil do
    QGIS e é o que a repetição leva, e o serviço responde o recibo do primeiro
    (`replayed`) sem desfazer nada de novo.

    Como reprova o código anterior: a repetição relia a geração e mandava o
    desfazer sem nome, e o serviço desfazia o salvamento ANTERIOR (o nome da
    feição voltava dois salvamentos); nenhum alvo ficava no perfil, a mensagem
    do painel dizia "Salvamento desfeito" e nada recusava o alvo que mudou."""
    import tempfile
    from pathlib import Path
    from qgis.PyQt import QtWidgets
    from SAP_Operador.modules.versionamento import painel, provider as versioning
    from SAP_Operador.modules.versionamento.client import ServiceError
    pasta=Path(tempfile.mkdtemp(prefix='sap-pendentes-')); versioning.PENDING_DIRECTORY=pasta
    serviceBase=ctrl.getVersioningServiceBase()
    connection=painel.connection_for(serviceBase); client=connection.client
    check('o serviço declara undo_target','undo_target' in connection.capabilities())
    repo=estado.atividade
    cobter=layers['cobter_massa_dagua_a']; nome=cobter.fields().indexFromName('nome')

    def nome_no_servidor(): return estado.features['cobter_massa_dagua_a'][estado.f2]['properties']['nome']
    def nome_na_camada(): return next(f['nome'] for f in cobter.getFeatures() if f['dsg_id']==estado.f2)
    def alvos(): return sorted(pasta.glob('*.desfazer.json'))
    def alvo(): return json.loads(alvos()[0].read_text(encoding='utf-8')).get('revision') if len(alvos())==1 else None

    def salvar(valor):
        target=next(f for f in cobter.getFeatures() if f['dsg_id']==estado.f2)
        cobter.startEditing(); cobter.changeAttributeValue(target.id(),nome,valor)
        check('salvo: '+valor,cobter.commitChanges(True),cobter.commitErrors())
        return estado.saves[-1]['revision']

    def perdido(acao):
        estado.perder_resposta_desfazer=True
        try:
            acao(); return None
        except ServiceError as error:
            return error
        finally:
            estado.perder_resposta_desfazer=False

    antes=nome_no_servidor(); base=len(estado.saves)
    s1=salvar('Lago B um'); s2=salvar('Lago B dois')

    # Pelo painel: a resposta se perde, e o operador repete --------------------------------
    n=len(estado.desfazeres)
    erro=perdido(lambda:painel.undo_last_save(client,serviceBase,repo))
    check('desfazer sem resposta: o servidor desfez s2 e o QGIS viu o servidor inacessível',
          erro is not None and not erro.status and nome_no_servidor()=='Lago B um' and s2 in estado.desfeitos,
          (str(erro),getattr(erro,'status',None),nome_no_servidor()))
    check('o desfazer nomeou s2',estado.desfazeres[n].get('revision')==s2,estado.desfazeres[n:])
    check('o alvo do desfazer sem resposta fica no perfil do QGIS',alvo()==s2,[p.name for p in alvos()])
    n=len(estado.desfazeres)
    result=painel.undo_last_save(client,serviceBase,repo)
    check('a repetição leva o MESMO salvamento',[d.get('revision') for d in estado.desfazeres[n:]]==[s2],estado.desfazeres[n:])
    check('a repetição recebe o recibo do primeiro e NÃO desfaz s1',
          result.get('replayed') is True and result.get('undone')==s2 and nome_no_servidor()=='Lago B um' and
          estado.saves[-1]['revision']==s1,(result,nome_no_servidor()))
    check('a resposta apaga o alvo guardado, e a camada relida mostra o estado do servidor',
          alvos()==[] and nome_na_camada()=='Lago B um',([p.name for p in alvos()],nome_na_camada()))

    # Pelo botão do painel: o aviso diz que nada foi desfeito de novo ------------------------
    panel=painel.VersioningPanel(None,iface,serviceBase,ctrl.sapActivity.getVersioning())
    botao=panel.findChild(QtWidgets.QPushButton,'versioningUndo')
    estado.perder_resposta_desfazer=True
    try: botao.click()
    finally: estado.perder_resposta_desfazer=False
    check('botão: sem resposta, o aviso de servidor inacessível, s1 desfeito no servidor e o alvo guardado',
          'inacess' in panel.notice.text() and nome_no_servidor()==antes and alvo()==s1,
          (panel.notice.text(),nome_no_servidor(),alvo()))
    botao.click()
    check('botão: a repetição avisa que o desfazer anterior já tinha chegado, e nada foi desfeito de novo',
          panel.notice.text().startswith(painel.UNDO_REPLAYED_TEXT) and nome_no_servidor()==antes and len(estado.saves)==base and alvos()==[],
          (panel.notice.text(),nome_no_servidor(),len(estado.saves)))

    # O alvo que não é mais o último: recusado, nada desfeito ---------------------------------
    s3=salvar('Lago B três'); salvar('Lago B quatro')
    versioning.write_pending_undo(serviceBase,repo,s3)
    try:
        painel.undo_last_save(client,serviceBase,repo); movido=None
    except ServiceError as error:
        movido=error
    check('alvo que mudou: 409 undo_target_moved, nada desfeito, e o alvo apagado',
          movido is not None and movido.code=='undo_target_moved' and nome_no_servidor()=='Lago B quatro' and alvos()==[],
          (str(movido),getattr(movido,'code',None),nome_no_servidor()))

    # Um salvamento novo apaga o alvo guardado: o próximo desfazer é o dele ------------------
    versioning.write_pending_undo(serviceBase,repo,s3)
    s5=salvar('Lago B cinco')
    check('salvamento novo apaga o alvo de um desfazer sem resposta',alvos()==[])

    # Pelo provedor da camada --------------------------------------------------------------
    source=cobter.dataProvider()
    erro=perdido(source.undo_last_save)
    check('provedor: sem resposta, s5 desfeito no servidor e o alvo guardado',
          erro is not None and nome_no_servidor()=='Lago B quatro' and alvo()==s5,(str(erro),nome_no_servidor(),alvo()))
    result=source.undo_last_save()
    check('provedor: a repetição recebe o recibo, e o salvamento anterior fica',
          result.get('replayed') is True and result.get('undone')==s5 and nome_no_servidor()=='Lago B quatro' and alvos()==[],
          (result,nome_no_servidor()))
    result=source.undo_last_save()
    check('provedor: o desfazer seguinte desfaz o salvamento anterior, nomeado',
          result.get('replayed') is None and nome_no_servidor()=='Lago B três' and estado.desfazeres[-1].get('revision')!=s5,
          (result,nome_no_servidor()))


def versioning_reports():
    from SAP_Operador.modules import versionamento
    return versionamento._state.get('reports')


if __name__=='__main__':
    status=0
    try:
        main()
    except BaseException as error:
        status=1
        log['erro']=''.join(traceback.format_exception(type(error),error,error.__traceback__))[-4000:]
    finally:
        def _texto(o):
            # O objeto do QGIS guardado num detalhe pode ter sido apagado (o projeto
            # relido): o relatório sai assim mesmo, com a marca no lugar dele.
            try: return str(o)
            except RuntimeError as erro: return '<objeto apagado: '+str(erro)+'>'
        OUTPUT.write_text(json.dumps(log,ensure_ascii=False,indent=2,default=_texto),encoding='utf-8')
        print(json.dumps({'cenario':SCENARIO,'status':'ok' if status==0 else 'falhou','checks':sum(1 for c in log['checks'].values() if c['ok']),
                          'erro':(log.get('erro') or '').strip().splitlines()[-1:] },ensure_ascii=False),flush=True)
        os._exit(status)
