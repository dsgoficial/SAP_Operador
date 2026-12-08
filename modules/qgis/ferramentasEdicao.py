"""A Ferramentas de Edição chamada da atividade de Edição (4.6.0).

Decisão do chefe da DGEO de 2026-12-07 ("Botão na atividade"): na atividade de
Edição em execução, o painel ganha "Gerar carta" e "Ferramentas de edição", que
chamam a Ferramentas de Edição INSTALADA (plugin separado) com a sessão deste
plugin e as folhas da unidade de trabalho já escolhidas. Recusados na mesma
decisão: preparar a carta sozinho ao iniciar a atividade (mudaria dado do clone
sem o operador pedir) e copiar a Ferramentas para dentro deste plugin.

Por isso nada aqui importa o pacote da Ferramentas: ela é achada pelo objeto do
plugin que o QGIS carregou (`qgis.utils.plugins`), e o contrato é lido nele:
`INTEGRACAO_SAP_OPERADOR` (a versão), `abrirCartaDaAtividade(sessao, lote,
folhas, parent=None)` e `mostrarFerramentasDeEdicao(parent=None)`, que devolvem
{'ok', 'mensagem', 'avisado'} (o lado de lá está no `modules/sap/integracao.py`
da Ferramentas, branch sap3). Sem a Ferramentas, desativada ou anterior ao
contrato, o botão diz o que falta, a versão mínima e onde obter.

A atividade de Edição se reconhece por `atividade.tipo_fase_id` do pacote, o
código de `dominio.tipo_fase` da fase da subfase (4, Edição): é o campo que o
SAP 3.0 usa para mandar `metadado_edicao` (`distribuicao_ctrl.js`,
`dadosProducao`), e o código não muda quando o nome da fase muda.

As folhas são as do `metadado_edicao` do pacote: as versões que a unidade de
trabalho produz (`producao.relacionamento_versao`, a folha cujo interior toca
a UT), com o `uuid_versao` pelo qual a Ferramentas pede o JSON de edição.

Sem Qt neste módulo: o widget (`widgets/editionTools.py`) mostra as mensagens.
"""

NOME_DO_PLUGIN = 'ferramentas_edicao'
CONTRATO_MINIMO = 1
VERSAO_MINIMA = '2.6.0'
ONDE_OBTER = (
    'https://github.com/dsgoficial/ferramentas_edicao (branch sap3), ou o pacote de plugins da '
    'produção que o SAP distribui'
)
# dominio.tipo_fase, code da fase de Edição (TIPO_FASE.EDICAO no servidor).
TIPO_FASE_EDICAO = 4


def resposta(ok, mensagem='', avisado=False):
    return {'ok': bool(ok), 'mensagem': str(mensagem or ''), 'avisado': bool(avisado)}


def ehAtividadeDeEdicao(tipoFaseId):
    """A atividade é da fase de Edição? `tipo_fase_id` do pacote (int, ou o texto do número)."""
    try:
        return int(tipoFaseId) == TIPO_FASE_EDICAO
    except (TypeError, ValueError):
        return False


def _texto(valor):
    return str(valor or '').strip()


def folhasDaAtividade(metadadoEdicao):
    """[{'uuid_versao', 'mi', 'inom', 'nome'}] das folhas da UT, sem repetição e na
    ordem do pacote (a do INOM); a versão sem `uuid_versao` fica de fora."""
    vistas = set()
    folhas = []
    for item in metadadoEdicao or []:
        if not isinstance(item, dict):
            continue
        uuid = _texto(item.get('uuid_versao'))
        if not uuid or uuid in vistas:
            continue
        vistas.add(uuid)
        folhas.append({
            'uuid_versao': uuid,
            'mi': _texto(item.get('mi')) or None,
            'inom': _texto(item.get('inom')) or None,
            'nome': _texto(item.get('nome_produto')) or None,
        })
    return folhas


def _instalacao():
    """(plugins carregados, nomes ativos, nomes instalados) do QGIS, lidos na hora."""
    from qgis import utils
    return utils.plugins, list(getattr(utils, 'active_plugins', []) or []), list(getattr(utils, 'available_plugins', []) or [])


def _versaoInstalada(nome):
    try:
        from qgis.utils import pluginMetadata
        versao = pluginMetadata(nome, 'version')
    except Exception:
        return None
    return None if not versao or versao == '__error__' else str(versao)


def acharPlugin(plugins=None, ativos=None, instalados=None, versaoDe=None):
    """(objeto do plugin, '') quando a Ferramentas com o contrato está carregada; senão
    (None, motivo para o operador). Os parâmetros servem à prova; sem eles, o QGIS."""
    if plugins is None:
        plugins, ativos, instalados = _instalacao()
    versaoDe = versaoDe or _versaoInstalada
    nome = NOME_DO_PLUGIN
    plugin = plugins.get(nome)
    if plugin is None:
        # Instalada noutra pasta (um zip do GitHub, por exemplo): acha pelo contrato.
        for outro, objeto in plugins.items():
            if hasattr(objeto, 'INTEGRACAO_SAP_OPERADOR'):
                nome, plugin = outro, objeto
                break
    if plugin is None:
        if NOME_DO_PLUGIN in (instalados or []):
            return None, (
                'A Ferramentas de Edição está instalada, mas desativada: ative-a em Complementos > '
                'Gerenciar e instalar complementos e tente de novo.'
            )
        return None, (
            'A Ferramentas de Edição não está instalada neste QGIS. Instale a {0} ou mais nova '
            '({1}) e reinicie o QGIS.'.format(VERSAO_MINIMA, ONDE_OBTER)
        )
    contrato = getattr(plugin, 'INTEGRACAO_SAP_OPERADOR', None)
    if not isinstance(contrato, int) or isinstance(contrato, bool) or contrato < CONTRATO_MINIMO:
        versao = versaoDe(nome)
        return None, (
            'A Ferramentas de Edição instalada{0} não tem a integração com o SAP Operador. Atualize para '
            'a {1} ou mais nova ({2}) e reinicie o QGIS.'.format(
                ' ({0})'.format(versao) if versao else '', VERSAO_MINIMA, ONDE_OBTER
            )
        )
    return plugin, ''


def chamar(plugin, metodo, *args):
    """Chama `metodo` do contrato e devolve {'ok', 'mensagem', 'avisado'}; a falha
    da Ferramentas vira mensagem, e não derruba o painel."""
    funcao = getattr(plugin, metodo, None)
    if not callable(funcao):
        return resposta(False, (
            'A Ferramentas de Edição instalada não tem "{0}" do contrato com o SAP Operador. Atualize '
            'para a {1} ou mais nova ({2}).'.format(metodo, VERSAO_MINIMA, ONDE_OBTER)
        ))
    try:
        retorno = funcao(*args)
    except Exception as erro:
        return resposta(False, 'A Ferramentas de Edição falhou: {0}: {1}'.format(type(erro).__name__, erro))
    if not isinstance(retorno, dict):
        # Contrato 1 sempre devolve o dicionário; outro retorno conta como feito.
        return resposta(True)
    return resposta(retorno.get('ok'), retorno.get('mensagem'), retorno.get('avisado'))
