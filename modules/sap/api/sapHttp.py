import json, requests, socket, time

from SAP_Operador.modules.sap.interfaces.ISapApi import ISapApi
from SAP_Operador.modules.versionamento import andamento
from SAP_Operador.modules.versionamento import evolucao

TIMEOUT = 60 * 3

# O 409 da operação que continua no servidor (contrato do versionamento no SAP
# 3.0, seção 20) e o da tarefa que o serviço recusou. O primeiro, o
# `_requestWithRetry` espera sozinho, com a barra de progresso
# (`modules/versionamento/andamento.py`, decisão do chefe de 2026-12-06); só
# chega a quem chama quando o operador para de esperar (`avisado`) ou quando a
# operação do 409 é outra (o `atualizar` com o Finalizar em andamento). O
# segundo não se repete: é aviso com a frase do serviço.
OPERACAO_EM_ANDAMENTO = andamento.IN_PROGRESS
RECUSA_VERSIONAMENTO = andamento.REFUSAL
# O lote atrás da base na revisão do modelo (409 `modelo_atrasado` do finaliza
# da integração, obra "o motor de versionamento versiona o modelo", fase 1): nada
# quebrou, o gerente atualiza o modelo do lote e a integração segue; é aviso.
MODELO_ATRASADO = evolucao.CODIGO_ATRASADO
# A perda na subida do modelo que o operador não aceitou (o código do motor): nada
# mudou, e o pedido se repete com o aceite; é aviso.
PERDA_NAO_ACEITA = 'model_loss_unaccepted'
# Código do SAP para "sem atividades disponíveis para iniciar" (D8).
FILA_VAZIA = 'fila_vazia'
# As recusas da fila e da produção avulsa (SAP 3.81.0): a frase do servidor já diz o
# que houve, e nada quebrou.
RECUSAS_DE_TRABALHO = ('trabalho_aberto', 'atividade_bloqueada', 'atividade_ja_iniciada', 'atividade_nao_aberta',
                       'atividade_de_outro', 'lote_encerrado')


def avisoDoVersionamento(error):
    """O aviso de uma recusa do SAP que não é erro: None quando `error` não é o
    409 de andamento nem a recusa do serviço ou da fila (quem chama mostra o erro); '' quando
    a espera já avisou (nada mais a mostrar); senão a frase do SAP, para uma
    caixa de AVISO, com o botão habilitado."""
    if getattr(error, 'codigo', None) not in (OPERACAO_EM_ANDAMENTO, RECUSA_VERSIONAMENTO, MODELO_ATRASADO,
                                                 PERDA_NAO_ACEITA) + RECUSAS_DE_TRABALHO:
        return None
    if getattr(error, 'avisado', False):
        return ''
    return str(error)


class VersioningConflict(Exception):
    """409 do `finaliza` de atividade versionada: o merge do clone tem
    conflitos. `answer` é o JSON inteiro da resposta (o contrato diz
    `{ sessao_id, conflitos }`; o envelope do SAP o põe em `dados`)."""
    def __init__(self, message, answer):
        super().__init__(message)
        self.answer = answer

class SapHttpError(Exception):
    """Recusa do SAP com o status HTTP (`status`): quem chama distingue a rota
    ausente (404 de servidor anterior) do resto. A mensagem é a do servidor.
    `codigo` é o identificador estável que o SAP põe no corpo (`codigo`), ou
    None: quem decide pelo caso lê o código, nunca a frase (D8, 4.5.0)."""
    def __init__(self, message, status=0, codigo=None, avisado=False, dados=None):
        super().__init__(message)
        self.status = status
        self.codigo = codigo
        # `avisado`: a espera do andamento já mostrou o aviso (o operador parou
        # de esperar); quem chama não mostra outra caixa.
        self.avisado = avisado
        self.dados = dados if isinstance(dados, dict) else {}


class SapHttp(ISapApi):

    def __init__(self):
        super(SapHttp, self).__init__()
        self.server = None
        self.token = None
        self._loginCredentials = None
        self._isReAuthenticating = False
        self._session = requests.Session()
        self._session.trust_env = False

    def _reAuth(self):
        if not self._loginCredentials:
            return False
        self._isReAuthenticating = True
        try:
            response = self.httpPostJson(
                url="{0}/login".format(self.getServer()),
                postData={
                    "usuario" : self._loginCredentials['user'],
                    "senha" : self._loginCredentials['password'],
                    'plugins' : self._loginCredentials['pluginsVersion'],
                    'qgis' : self._loginCredentials['gisVersion'],
                    'cliente' : 'sap_fp'
                }
            )
            responseJson = response.json()
            if not self.validVersion(responseJson):
                return False
            self.setToken(responseJson['dados']['token'])
            return True
        except Exception:
            return False
        finally:
            self._isReAuthenticating = False

    def _requestWithRetry(self, method, url, **kwargs):
        headers = kwargs.get('headers', {})
        if self.getToken():
            headers['authorization'] = self.getToken()
        kwargs['headers'] = headers
        kwargs['timeout'] = TIMEOUT
        inicio = time.monotonic()
        response = getattr(self._session, method)(url, **kwargs)
        # No SAP 3.0 o token vencido responde 401; o 403 é falta de perfil, e
        # refazer o login não o resolve.
        if response.status_code == 401 and not self._isReAuthenticating and self._reAuth():
            kwargs['headers']['authorization'] = self.getToken()
            response = getattr(self._session, method)(url, **kwargs)
        response = self._esperarAndamento(response, method, url, kwargs, inicio)
        self.checkError(response)
        return response

    def _esperarAndamento(self, response, method, url, kwargs, inicio):
        # O 409 `operacao_em_andamento` da mesma operação: o plugin repete o
        # pedido sozinho, com a barra de progresso, até a resposta final
        # (decisão do chefe de 2026-12-06). Parar de esperar sobe como
        # SapHttpError `avisado`, com o código do andamento.
        if not andamento.should_wait(response, url, method):
            return response
        try:
            return andamento.wait(
                response, method, url,
                body=kwargs.get('data'),
                headers=lambda: dict(kwargs.get('headers') or {}, authorization=self.getToken()),
                renew_login=lambda: not self._isReAuthenticating and self._reAuth(),
                timeout=TIMEOUT,
                started=inicio
            )
        except andamento.WaitStopped as parada:
            raise SapHttpError(parada.message, 409, OPERACAO_EM_ANDAMENTO, avisado=True, dados=parada.data)

    def httpPost(self, url, postData, headers):
        return self._requestWithRetry('post', url, data=json.dumps(postData), headers=headers)

    def httpGet(self, url):
        return self._requestWithRetry('get', url, headers={})

    def httpPut(self, url, postData=None, headers=None):
        return self._requestWithRetry('put', url, data=json.dumps(postData or {}), headers=headers or {})

    def httpDelete(self, url, postData=None, headers=None):
        return self._requestWithRetry('delete', url, data=json.dumps(postData or {}), headers=headers or {})

    def setServer(self, server):
        self.server = "{0}/api".format(server)

    def getServer(self):
        return self.server

    def setToken(self, token):
        self.token = token

    def getToken(self):
        return self.token
    
    def loginUser(self, user, password, gisVersion, pluginsVersion):
        self._loginCredentials = {
            'user': user,
            'password': password,
            'gisVersion': gisVersion,
            'pluginsVersion': pluginsVersion
        }
        response = self.httpPostJson(
            url="{0}/login".format(self.getServer()),
            postData={
                "usuario" : user,
                "senha" : password,
                'plugins' : pluginsVersion,
                'qgis' : gisVersion,
                'cliente' : 'sap_fp'
            }
        )
        responseJson = response.json()
        if not self.validVersion(responseJson):
            raise Exception("Versão do servidor SAP incompatível: este plugin exige o SAP 3.x.")
        self.setToken(responseJson['dados']['token'])
        return responseJson

    def validVersion(self, responseJson):
        return ('version' in responseJson and responseJson['version'].split('.')[0] == '3')

    def httpPostJson(self, url, postData):
        headers = {
            'content-type' : 'application/json'
        }
        return  self.httpPost(
            url, 
            postData,
            headers
        )

    def _serverMessage(self, response):
        try:
            return response.json()['message']
        except Exception:
            return None

    def _serverCode(self, response):
        """O `codigo` do corpo da resposta do SAP (texto), ou None."""
        try:
            codigo = response.json().get('codigo')
        except Exception:
            return None
        return codigo if isinstance(codigo, str) and codigo else None

    def checkError(self, response):
        # SapHttpError com o status também aqui: o microcontrole separa a
        # recusa do servidor (413) da falha que passa (401, 504) pelo status.
        if response.status_code == 413:
            raise SapHttpError('Request Entity Too Large!', 413)
        if response.status_code == 504:
            raise SapHttpError('Tempo excedido!', 504)
        if response.status_code == 401:
            raise SapHttpError('Sessão expirada, faça o login novamente!', 401)
        if response.ok:
            return
        if response.status_code == 409:
            try:
                answer = response.json()
            except Exception:
                answer = None
            if isinstance(answer, dict) and (
                    answer.get('sessao_id') or (isinstance(answer.get('dados'), dict) and answer['dados'].get('sessao_id'))
                ):
                raise VersioningConflict(
                    answer.get('message') or 'A integração da atividade tem conflitos a resolver.',
                    answer
                )
        # O SAP 3.0 responde 404 com mensagem própria (atividade ou versão não
        # encontrada) e 403 quando falta o perfil de operador no módulo de
        # produção: a frase do servidor diz o que houve.
        message = self._serverMessage(response)
        if response.status_code == 404 and not message:
            raise SapHttpError('Servidor não encontrado!', 404)
        codigo = self._serverCode(response)
        dados = (andamento.body_of(response) or {}).get('dados')
        # As recusas do modelo versionado (do SAP e, no 409 `recusa_versionamento`,
        # do serviço em `dados.codigo_servico`) em frase de gente com o que fazer
        # (`evolucao.RECUSAS`); as demais vão como o servidor disse.
        message = evolucao.traduzir(codigo, message, dados if isinstance(dados, dict) else None)
        raise SapHttpError(
            message or 'Erro {0} no servidor SAP.'.format(response.status_code),
            response.status_code,
            codigo,
            dados=dados
        )

    def httpPutJson(self, url, postData):
        headers = {
            'content-type' : 'application/json'
        }
        return  self.httpPut(
            url, 
            postData,
            headers
        )

    def httpDeleteJson(self, url, postData):
        headers = {
            'content-type' : 'application/json'
        }
        return  self.httpDelete(
            url, 
            postData,
            headers
        )

    def getActivity(self):
        response = self.httpGet(
            url="{0}/distribuicao/verifica".format(self.getServer())
        )
        if response:
            return response.json()
        return {}

    def initActivity(self):
        response = self.httpPostJson(
            url="{0}/distribuicao/inicia".format(self.getServer()),
            postData={}
        )
        if response:
            return response.json()
        return {}

    # A fila entre todos os modos de produção (4.17.0, SAP 3.81.0): `dados` é None ou
    # { tipo, dados }, com o pacote do `verifica` ('atividade'), o cartão da avulsa
    # ('avulsa') ou { lote_id, lote } ('tile').

    def _workOrActivity(self, askWork, askActivity):
        """A única ponte com o SAP anterior à 3.81.0, que não tem as rotas da fila entre os
        modos (404): vale a da base, na forma da rota nova."""
        try:
            return askWork().json()
        except SapHttpError as error:
            if error.status != 404:
                raise
        answer = askActivity()
        package = answer.get('dados')
        return dict(answer, dados={'tipo': 'atividade', 'dados': package} if package else None)

    def getWork(self):
        """O trabalho aberto da pessoa, de qualquer modo."""
        return self._workOrActivity(
            lambda: self.httpGet("{0}/distribuicao/trabalho".format(self.getServer())),
            self.getActivity
        )

    def nextWork(self):
        """Escolhe e inicia o próximo trabalho (o tile não se inicia). A fila vazia sai como no
        `inicia`: SapHttpError com o código `fila_vazia`."""
        answer = self._workOrActivity(
            lambda: self.httpPostJson("{0}/distribuicao/proximo".format(self.getServer()), {}),
            self.initActivity
        )
        if not answer.get('dados'):
            raise SapHttpError('Sem atividades disponíveis para iniciar', 400, FILA_VAZIA)
        return answer

    def _postLooseActivity(self, activityId, action, note):
        return self._data(self.httpPostJson(
            "{0}/avulsa/atividade/{1}/{2}".format(self.getServer(), activityId, action),
            {'observacao': note} if note else {}
        ))

    def pauseLooseActivity(self, activityId, note=''):
        """Pausa a atividade avulsa: o cartão atualizado."""
        return self._postLooseActivity(activityId, 'pausar', note)

    def endLooseActivity(self, activityId, note=''):
        """Finaliza a atividade avulsa: o cartão atualizado."""
        return self._postLooseActivity(activityId, 'finalizar', note)

    def getLooseWork(self):
        """As atividades avulsas da pessoa: {aberto, liberadas, esperando, finalizadas}."""
        return self._data(self.httpGet("{0}/avulsa/meu_trabalho".format(self.getServer())))

    def endActivity(self, data):
        response = self.httpPostJson(
            url="{0}/distribuicao/finaliza".format(self.getServer()),
            postData=data
        )
        return response.json()['message']

    def reportError(self, activityId, errorId, errorDescription, wkt):
        response = self.httpPostJson(
            url="{0}/distribuicao/problema_atividade".format(self.getServer()),
            postData={
                'atividade_id' : activityId,
                'tipo_problema_id' : errorId,
                'descricao' : errorDescription,
                'polygon_ewkt': wkt
            }
        )
        return response.json()['message']

    def getErrorsTypes(self):
        response = self.httpGet(
            url="{0}/distribuicao/tipo_problema".format(self.getServer())
        )
        if response:
            return response.json()
        return {}

    def saveLayerTrack(self, data):
        response = self.httpPostJson(
            url="{0}/microcontrole/feicao".format(self.getServer()),
            postData=data
        )
        return response.json()['message']

    def saveScreenTrack(self, data):
        response = self.httpPostJson(
            url="{0}/microcontrole/tela".format(self.getServer()),
            postData=data
        )
        return response.json()['message']

    def incorrectEnding(self, description):
        response = self.httpPostJson(
            url="{0}/distribuicao/finalizacao_incorreta".format(self.getServer()),
            postData={
                'descricao' : description
            }
        )
        return response.json()['message']

    def getRemotePluginsPath(self):
        response = self.httpGet(
            url="{0}/distribuicao/plugin_path".format(self.getServer())
        )
        if response:
            return response.json()
        return {}

    def getKeywordTypes(self):
        response = self.httpGet(
            url="{0}/metadados/tipo_palavra_chave".format(self.getServer())
        )
        if response:
            return response.json()
        return {}

    def saveEditionMetadata(self, metadados):
        response = self.httpPostJson(
            url="{0}/distribuicao/metadados_edicao".format(self.getServer()),
            postData={'metadados': metadados}
        )
        return response.json()['message']

    # Ferramenta de conflito (obra F1 a F4, contrato de 2026-12-03): rotas do SAP
    # sob /api/versionamento, que repassam o serviço com o nome do usuário no
    # lugar do uuid. Devolvem o `dados` do envelope; rota ausente (servidor
    # anterior) sai como SapHttpError com status 404.

    def _versioningUrl(self, path, **params):
        from urllib.parse import quote, urlencode
        parts = [quote(str(part), safe='') for part in path]
        url = '{0}/versionamento/{1}'.format(self.getServer(), '/'.join(parts))
        return url + ('?' + urlencode(params) if params else '')

    def _data(self, response):
        try:
            answer = response.json()
        except ValueError:
            return None
        return answer.get('dados') if isinstance(answer, dict) and 'dados' in answer else answer

    def getConflictPreview(self, activityId):
        """Ensaio do merge do clone no lote (na integração, na base), sem sessão: {conflicts, features, by_kind, by_class}."""
        return self._data(self.httpGet(self._versioningUrl(['atividade', activityId, 'previa_conflitos'])))

    def getDivergence(self, activityId):
        """Feições do lote alteradas na área da atividade desde a última atualização: {changed, by_class, since_generation}."""
        return self._data(self.httpGet(self._versioningUrl(['atividade', activityId, 'divergencia'])))

    def getSessionItems(self, activityId, params=None):
        """Itens da sessão de conflito da atividade, com o nome do operador em `ours_meta`/`theirs_meta`."""
        return self._data(self.httpGet(self._versioningUrl(['atividade', activityId, 'sessao', 'itens'], **(params or {}))))

    def getSessionDecisions(self, activityId):
        """Decisões já gravadas na sessão de conflito da atividade (append-only)."""
        return self._data(self.httpGet(self._versioningUrl(['atividade', activityId, 'sessao', 'decisoes'])))

    def putSessionItemReview(self, activityId, dataset, dsgId, reviewed, note=None):
        """Marca "revisado" (com nota) num item da sessão da atividade."""
        return self._data(self.httpPutJson(
            self._versioningUrl(['atividade', activityId, 'sessao', 'itens', dataset, dsgId, 'revisao']),
            {'reviewed': bool(reviewed), 'note': note}
        ))

    def putSessionCursor(self, activityId, dataset, dsgId):
        """Guarda a posição na fila de conflitos da sessão da atividade."""
        return self._data(self.httpPutJson(
            self._versioningUrl(['atividade', activityId, 'sessao', 'cursor']), {'class': dataset, 'dsg_id': dsgId}
        ))

    def getLotPresence(self, lotId):
        """GeoJSON 4326 das UTs do lote com clone vivo e salvamento não integrado."""
        return self._data(self.httpGet(self._versioningUrl(['lote', lotId, 'presenca'])))

    def getLotConflicts(self, lotId):
        """Conflitos por tipo, operador e idade da sessão mais velha, no lote."""
        return self._data(self.httpGet(self._versioningUrl(['lote', lotId, 'conflitos'])))

    def exportConflicts(self, level, levelId, formato='geojson'):
        """Conflitos de `level` ('atividade' ou 'lote') em GeoJSON ou CSV (o texto da resposta)."""
        if formato not in ('geojson', 'csv'):
            raise ValueError('Formato de exportação: geojson ou csv.')
        return self.httpGet(self._versioningUrl([level, levelId, 'exportar_conflitos'], formato=formato)).text

    # Exceção de escopo (4.15.0, SAP 3.68.0): o operador libera sozinho, com
    # justificativa, uma classe fora da subfase na atividade aberta. O SAP grava a
    # exceção, amplia o clone da atividade com a classe (`clone_extend`, com a
    # permissão inteira) e responde no formato do Atualizar (`ampliacao`,
    # `permissoes`) com a lista `excecoes`.

    def postScopeException(self, activityId, classe, justificativa):
        """Libera `classe` (`schema.nome`) na atividade, com a justificativa: o `dados` da resposta."""
        return self._data(self.httpPostJson(
            self._versioningUrl(['atividade', activityId, 'excecao_escopo']),
            {'classe': classe, 'justificativa': justificativa}
        ))

    def getScopeExceptions(self, activityId):
        """As exceções de escopo da atividade (o `dados` da resposta)."""
        return self._data(self.httpGet(self._versioningUrl(['atividade', activityId, 'excecao_escopo'])))

    def getEditionJson(self, versaoUuid):
        # No SAP 3.0 o parâmetro da rota é o uuid da VERSÃO (acervo.versao.uuid_versao):
        # o que se publica é a edição, e não a folha.
        response = self.httpGet(
            url="{0}/metadados/json_edicao/produto/{1}".format(self.getServer(), versaoUuid)
        )
        if response:
            return response.json()
        return {}