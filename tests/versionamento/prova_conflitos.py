"""Cenários da ferramenta de conflito do Operador (obra F1 a F4, dezembro de 2026) e
do recibo do salvamento sem resposta (J3 com `save_receipt_read`).

Roda pelo `prova_qgis.py`, com o mesmo comando e o nome do cenário:

    set QT_QPA_PLATFORM=offscreen
    set DSGTOOLS_PATH=<pasta que contém o pacote DsgTools>
    "<QGIS>\\bin\\python-qgis.bat" tests/versionamento/prova_qgis.py <cenario> <saida.json>

O servidor é o `servidor_falso.py` (loopback, porta livre). Cada cenário diz no
cabeçalho como reprova o código anterior. As caixas de mensagem viram registro
(`prova_qgis.main`); o formulário da justificativa é preenchido por `preencher`.
"""
import copy
import json
import uuid
from types import SimpleNamespace

SCENARIOS=('arvore_e_teclado','justificativa_ao_descartar','mudar_decisao','ambas_na_inclusao','ambas_lado_renumerado','sentido_inverter',
           'editar_no_mapa','validacao_bloqueia','aplicar_filtrados','revisado_persistente','divergencia_e_previa',
           'presenca','somente_leitura','recibo')

COBTER='cobter_massa_dagua_a'
DRENAGEM='elemnat_trecho_drenagem_l'
OUTRO_META={'actor':'cb.silva','nome':'Cb Silva','at':'2026-12-02T17:10:00Z'}     # 14:10 em Brasília
MEU_META={'actor':'operador.teste','nome':'Sd Teste','at':'2026-12-02T18:00:00Z'}


def run(name,check,log,context):
    c=SimpleNamespace(check=check,log=log,**context)
    from qgis.core import QgsSettings
    from SAP_Operador.modules.versionamento.conflitos import dialogo
    QgsSettings().setValue(dialogo.AUTO_ADVANCE_KEY,False)
    try:
        globals()[name](c)
    finally:
        QgsSettings().remove(dialogo.AUTO_ADVANCE_KEY)


# Apoio ----------------------------------------------------------------------------

def esperar(ms):
    from qgis.PyQt import QtCore
    loop=QtCore.QEventLoop(); QtCore.QTimer.singleShot(ms,loop.quit); loop.exec()


def novo_id():
    return str(uuid.uuid4())


def estado_lago(c,fid,nome,tipo=1,geometry=None):
    return {'id':fid,'properties':{'nome':nome,'tipo_massa_dagua':tipo,'subfase_id':7},
            'geometry':copy.deepcopy(geometry or c.servidor_falso.square(-51.0,-30.0))}


def item_edicao(c,nome_outro='Lago do lote',nome_meu='Lago da atividade',tipo_outro=1,meta=True,status='conflict'):
    """`nome` mudado dos dois lados (conflito), `tipo_massa_dagua` mudado pelo outro quando
    `tipo_outro` != 1. Na sessão de merge (push) o outro é `ours` (o lote) e o meu `theirs`."""
    fid=novo_id()
    item={'dataset':COBTER,'feature_id':fid,'status':status,'conflicts':[{'field':'nome','reason':'concurrent_update:nome','kind':'concurrent_update'}],
          'base':estado_lago(c,fid,'Lago'),'ours':estado_lago(c,fid,nome_outro,tipo_outro),'theirs':estado_lago(c,fid,nome_meu),
          'result':None}
    if meta: item['ours_meta']=dict(OUTRO_META); item['theirs_meta']=dict(MEU_META)
    if status=='resolved': item['result']=copy.deepcopy(item['ours'])
    return item


def item_geometria(c):
    fid=novo_id(); sf=c.servidor_falso
    return {'dataset':COBTER,'feature_id':fid,'status':'conflict',
            'conflicts':[{'field':'$geometry','reason':'concurrent_geometry_update','kind':'concurrent_geometry_update'}],
            'base':estado_lago(c,fid,'Lago G'),'ours':estado_lago(c,fid,'Lago G',geometry=sf.square(-51.001,-30.0)),
            'theirs':estado_lago(c,fid,'Lago G',geometry=sf.square(-50.999,-30.0)),'result':None,
            'ours_meta':dict(OUTRO_META),'theirs_meta':dict(MEU_META)}


def item_ponto(c):
    fid=novo_id()
    def ponto(descricao):
        return {'id':fid,'properties':{'descricao':descricao,'subfase_id':7,'situacao_correcao':None,'justificativa':None},
                'geometry':{'type':'Point','coordinates':[-50.99,-29.995]}}
    return {'dataset':'aux_revisao_p','feature_id':fid,'status':'conflict','conflicts':[{'field':'descricao','reason':'concurrent_update:descricao','kind':'concurrent_update'}],
            'base':ponto('ponto'),'ours':ponto('ponto do lote'),'theirs':ponto('ponto da atividade'),'result':None}


def item_exclusao(c,quem_excluiu):
    """Exclusão contra edição: 'eu' excluí e o outro editou, ou o contrário."""
    fid=novo_id()
    base=estado_lago(c,fid,'Lago X'); editado=estado_lago(c,fid,'Lago X editado')
    ours,theirs=(editado,None) if quem_excluiu=='eu' else (None,editado)
    return {'dataset':COBTER,'feature_id':fid,'status':'conflict','conflicts':[{'field':'$existence','reason':'delete_update','kind':'delete_update'}],
            'base':base,'ours':ours,'theirs':theirs,'result':None,'ours_meta':dict(OUTRO_META)}


def item_inclusao(c,both_allowed=None):
    fid=novo_id(); sf=c.servidor_falso
    item={'dataset':COBTER,'feature_id':fid,'status':'conflict','conflicts':[{'field':'$existence','reason':'concurrent_insert','kind':'concurrent_insert'}],
          'base':None,'ours':estado_lago(c,fid,'Lago novo do lote',geometry=sf.square(-50.95,-30.0)),
          'theirs':estado_lago(c,fid,'Lago novo meu',geometry=sf.square(-50.94,-30.0)),'result':None,'ours_meta':dict(OUTRO_META)}
    if both_allowed is not None: item['both_allowed']=both_allowed
    return item


def cliente(c):
    from SAP_Operador.modules.versionamento import painel
    return painel.connection_for(c.ctrl.getVersioningServiceBase()).client


def abrir(c,items,sap=True,**kwargs):
    """A tela de conflitos da sessão de merge (no lote), com as rotas do SAP da atividade."""
    from SAP_Operador.modules.versionamento import painel
    c.estado.items=items; c.estado.sessao_repo=c.estado.lote
    resolver=painel.SessionResolver(cliente(c),c.estado.lote,c.estado.sessao,c.estado.atividade,
                                    sap=c.sap.sessionRoutes() if sap else None)
    return painel.ConflictDialog(None,resolver,iface=c.iface,**kwargs)


def escritas(c,desde):
    return [p for p in c.estado.pedidos[desde:] if p['method'] in ('POST','PUT','DELETE')]


def resolves(c,desde=0):
    return [p for p in c.estado.pedidos[desde:] if p['method']=='POST' and p['path'].endswith('/resolve')]


def chave(dialog):
    from SAP_Operador.modules.versionamento.conflitos import nucleo
    return nucleo.item_key(dialog.current())


def folhas(dialog):
    from qgis.PyQt.QtCore import Qt
    from SAP_Operador.modules.versionamento.conflitos import nucleo
    return [nucleo.item_key(dialog.items[leaf.data(0,Qt.ItemDataRole.UserRole)]) for leaf in dialog.table.leaves()]


def chave_de(item):
    return (item['dataset'],item['feature_id'])


def preencher(values):
    """`Form.exec` falso: preenche, aperta OK e devolve o que a tela devolveria (OK recusado: Rejected)."""
    from qgis.PyQt import QtWidgets
    shown={}
    def run(dialog):
        for name,value in values.items():
            widget,kind=dialog.controls[name]
            if kind=='choice': widget.setCurrentIndex(widget.findData(value))
            else: widget.setPlainText(value)
        dialog.accept()
        shown['problema']=dialog.problem.text() if dialog.problem.isVisible() or dialog.problem.text() else None
        shown['aceito']=dialog.result()==QtWidgets.QDialog.DialogCode.Accepted.value
        return QtWidgets.QDialog.DialogCode.Accepted if shown['aceito'] else QtWidgets.QDialog.DialogCode.Rejected
    run.shown=shown
    return run


def linha(dialog,name):
    return dialog.rows.index(name)


def coords(geometry,digits=7):
    def walk(value):
        if isinstance(value,(list,tuple)):
            if value and isinstance(value[0],(int,float)): return [round(float(v),digits) for v in value[:2]]
            return [walk(v) for v in value]
        return value
    return walk((geometry or {}).get('coordinates'))


# F1 -------------------------------------------------------------------------------

def arvore_e_teclado(c):
    """Árvore classe > tipo > feição com contagens e situação, filtros, contador, teclado,
    avanço automático no perfil, rótulos sem "meu/deles" e a reabertura na posição do servidor.

    Como reprova o código anterior: a tela antiga é uma tabela plana, sem árvore
    (`table.leaves`), sem filtros (`filterClass`), sem contador "N pendentes de M",
    sem atalhos (`shortcuts`) nem Enter, com as colunas "Meu"/"Deles" e sem
    `PUT .../cursor`: o primeiro acesso a esses nomes levanta AttributeError e o
    cenário para nele (log `erro`), e a reabertura cai sempre na primeira linha."""
    from qgis.PyQt.QtCore import Qt
    from qgis.PyQt.QtTest import QTest
    from qgis.core import QgsSettings
    from SAP_Operador.modules.versionamento.conflitos import dialogo
    check=c.check
    a=item_edicao(c); b=item_edicao(c,meta=False); g=item_geometria(c); p=item_ponto(c); r=item_edicao(c,status='resolved')
    itens=c.estado.itens_sap
    dialog=abrir(c,[a,b,g,p,r])
    tops=[dialog.table.topLevelItem(i) for i in range(dialog.table.topLevelItemCount())]
    arvore={top.text(0):[top.child(k).text(0) for k in range(top.childCount())] for top in tops}
    check('árvore: classe > tipo, com "pendentes de" por nó',
          arvore=={'aux_revisao_p (1 de 1)':['Edição concorrente (1 de 1)'],
                   COBTER+' (3 de 4)':['Geometria concorrente (1 de 1)','Edição concorrente (2 de 3)']},arvore)
    situacoes=sorted(leaf.text(1) for leaf in dialog.table.leaves())
    check('árvore: uma folha por feição, com a situação',situacoes==['pendente']*4+['resolvido'],situacoes)
    check('contador "4 pendentes de 5" e o repetir desligado com pendente',
          dialog.counter.text()=='4 pendentes de 5' and not dialog.retry.isEnabled(),(dialog.counter.text(),dialog.retry.isEnabled()))
    check('itens lidos pela rota do SAP (com o nome do operador)',c.estado.itens_sap>itens,c.estado.itens_sap-itens)

    # Rótulos: "Minha edição", "Edição de <nome>, <dd MMM HH:mm>" (Brasília) e "Original".
    dialog.select_item(*chave_de(a))
    cabecalho=[dialog.fields.horizontalHeaderItem(k).text() for k in range(dialog.fields.columnCount())]
    check('rótulos: "Edição de Cb Silva, 02 DEZ 14:10" (17:10 UTC em Brasília), "Minha edição" e "Original"',
          cabecalho[1:4]==['Original','Minha edição','Edição de Cb Silva, 02 DEZ 14:10'],cabecalho)
    dialog.select_item(*chave_de(b))
    check('rótulo sem theirs_meta: "Outra edição"',dialog.fields.horizontalHeaderItem(3).text()=='Outra edição',
          dialog.fields.horizontalHeaderItem(3).text())
    servico=abrir(c,[a,b,g,p,r],sap=False); servico.select_item(*chave_de(a))
    check('rótulo pelo serviço (sem o nome do SAP): o login do ator',
          servico.fields.horizontalHeaderItem(3).text()=='Edição de cb.silva, 02 DEZ 14:10',servico.fields.horizontalHeaderItem(3).text())
    servico.done(0)

    # Filtros por classe, tipo e campo.
    def filtrar(combo,value):
        combo.setCurrentIndex(max(0,combo.findData(value)))
        return sorted(folhas(dialog))
    so_ponto=filtrar(dialog.filterClass,'aux_revisao_p'); filtrar(dialog.filterClass,None)
    so_geometria=filtrar(dialog.filterKind,'geometria'); filtrar(dialog.filterKind,None)
    so_nome=filtrar(dialog.filterField,'nome'); filtrar(dialog.filterField,None)
    dialog.only.setChecked(True); pendentes=sorted(folhas(dialog)); dialog.only.setChecked(False)
    check('filtros: classe, tipo de conflito, campo e "só pendentes"',
          so_ponto==[chave_de(p)] and so_geometria==[chave_de(g)] and so_nome==sorted(chave_de(i) for i in (a,b,r)) and
          pendentes==sorted(chave_de(i) for i in (a,b,g,p)),(so_ponto,so_geometria,so_nome,pendentes))

    # N e P: próximo e anterior pendente, na ordem da árvore, pulando o resolvido.
    ordem=folhas(dialog); pend={chave_de(i) for i in (a,b,g,p)}
    seq=[k for k in ordem if k in pend]
    dialog.select_item(*seq[0])
    teclas={k:dialog.shortcuts[k].key().toString() for k in dialog.shortcuts}
    dialog.shortcuts['N'].activated.emit(); depois_n=chave(dialog)
    dialog.shortcuts['N'].activated.emit(); depois_nn=chave(dialog)
    dialog.shortcuts['P'].activated.emit(); depois_p=chave(dialog)
    check('atalhos N/P/1/2/3 na tela, e N e P andam entre os pendentes',
          teclas=={'N':'N','P':'P','1':'1','2':'2','3':'3'} and depois_n==seq[1] and depois_nn==seq[2] and depois_p==seq[1],
          (teclas,seq,depois_n,depois_nn,depois_p))

    # 1, 2 e 3 no campo em foco; Enter grava.
    dialog.select_item(*chave_de(a))
    escolhas=[]
    for tecla in ('2','3','1','3'):
        dialog.fields.setCurrentCell(linha(dialog,'nome'),4)
        dialog.shortcuts[tecla].activated.emit(); escolhas.append(dialog.combos['nome'].currentData())
    check('1, 2 e 3: Minha, Outra e Original no campo em foco',escolhas==['theirs','base','mine','base'],escolhas)
    dialog.autoAdvance.setChecked(True)
    guardado=QgsSettings().value(dialogo.AUTO_ADVANCE_KEY,False,type=bool)
    dialog.reason.setText('nome do original confirmado na carta')
    sent=len(resolves(c))
    QTest.keyClick(dialog,Qt.Key.Key_Return)
    gravado=c.estado.decisoes[-1] if len(resolves(c))>sent else None
    esperado=next(k for k in seq[seq.index(chave_de(a))+1:]+seq if k!=chave_de(a))
    check('Enter grava o que está na tela (nome do Original) e o avanço automático abre o próximo pendente',
          gravado is not None and gravado['id']==a['feature_id'] and gravado['result']['properties']['nome']=='Lago' and
          chave(dialog)==esperado,(gravado,chave(dialog),esperado,dialog.notice.text()))
    outra=abrir(c,c.estado.items)
    check('avanço automático guardado no perfil do QGIS',guardado and outra.autoAdvance.isChecked(),guardado)
    outra.done(0)
    dialog.autoAdvance.setChecked(False)

    # A posição na fila fica no servidor e a tela reabre nela.
    alvo=[k for k in folhas(dialog) if k in pend and k!=chave_de(a)][-1]
    dialog.select_item(*alvo)
    cursor=dict(c.estado.cursor or {}); via=c.estado.cursores[-1][0] if c.estado.cursores else None
    reaberta=abrir(c,c.estado.items)
    primeiro=next(k for k in folhas(reaberta) if k in pend and k!=chave_de(a))
    check('posição na fila: PUT pelo SAP e a reabertura no item guardado, não no primeiro pendente',
          cursor=={'class':alvo[0],'dsg_id':alvo[1]} and via=='sap' and chave(reaberta)==alvo and alvo!=primeiro,
          (cursor,via,chave(reaberta),alvo,primeiro))
    reaberta.done(0)

    # Repetir liga só com zero pendente.
    for k in [k for k in folhas(dialog) if k in pend and k!=chave_de(a)]:
        dialog.select_item(*k); dialog.guard(lambda:dialog.decide('theirs'))
    check('zero pendente: contador "0 pendentes de 5" e o repetir ligado',
          dialog.counter.text()=='0 pendentes de 5' and dialog.retry.isEnabled(),(dialog.counter.text(),dialog.notice.text()))
    dialog.done(0)


def justificativa_ao_descartar(c):
    """Justificativa obrigatória quando o resultado descarta a edição do outro lado (campo,
    geometria, exclusão da feição que o outro editou, manter a que o outro excluiu).

    Como reprova o código anterior: "Manter o meu" em branco gravava com "Manter o meu
    (sem justificativa)", a composição que descarta o campo do outro gravava com o resumo,
    e o item de exclusão contra edição não tinha painel (`special_buttons`): a primeira
    verificação acha um POST e as do painel levantam AttributeError."""
    from SAP_Operador.modules.versionamento import painel
    from SAP_Operador.modules.versionamento.conflitos import nucleo
    check=c.check
    a=item_edicao(c,tipo_outro=2); x=item_exclusao(c,'eu'); y=item_exclusao(c,'outro')
    # A geometria só eu mudei: guardar o nome e o tipo do outro com ela é composição de
    # verdade. Sem uma mudança só minha, o resultado que guarda tudo o que o outro mudou é o
    # lado dele inteiro, que `painel.compose` grava como "Manter o deles", não composição.
    a['theirs']['geometry']=c.servidor_falso.square(-51.0,-30.0,0.02)
    dialog=abrir(c,[a,x,y])
    dialog.select_item(*chave_de(a)); sent=len(resolves(c))
    dialog.reason.setText(''); dialog.mine.click()
    aviso=dialog.notice.text()
    check('"Manter a minha" em branco descartando a edição do outro: recusado na tela, com o nome do outro e os campos',
          len(resolves(c))==sent and aviso.startswith(nucleo.DISCARD_REASON_REQUIRED) and 'Edição de Cb Silva' in aviso and
          'nome' in aviso and 'tipo_massa_dagua' in aviso,(len(resolves(c))-sent,aviso))
    dialog.set_choice('nome','theirs'); dialog.set_choice('tipo_massa_dagua','mine'); dialog.edit.click()
    check('composição que descarta um campo do outro (tipo): recusada sem justificativa',
          len(resolves(c))==sent and 'tipo_massa_dagua' in dialog.notice.text() and 'nome' not in dialog.notice.text().split(' em ')[-1],
          dialog.notice.text())
    dialog.set_choice('tipo_massa_dagua','theirs'); dialog.edit.click()
    decision=c.estado.decisoes[-1] if len(resolves(c))>sent else {}
    resultado=decision.get('result') or {}
    check('composição que guarda tudo o que o outro mudou: grava sem justificativa, com o resumo',
          decision.get('id')==a['feature_id'] and str(decision.get('reason','')).startswith(painel.COMPOSED_UNJUSTIFIED+': ') and
          resultado.get('properties',{}).get('nome')=='Lago do lote' and resultado.get('properties',{}).get('tipo_massa_dagua')==2 and
          resultado.get('geometry')==a['theirs']['geometry'],decision)

    # Exclusão contra edição: painel próprio.
    dialog.select_item(*chave_de(x)); sent=len(resolves(c))
    painel_visivel=dialog.special.isVisibleTo(dialog) and dialog.mine.isHidden() and dialog.fields.isHidden() and \
        sorted(dialog.special_buttons)==['delete','keep','original']
    dialog.special_buttons['delete'].click()
    recusa=dialog.notice.text()
    dialog.reason.setText('duplicada no lote'); dialog.special_buttons['delete'].click()
    decision=c.estado.decisoes[-1] if len(resolves(c))>sent else {}
    check('exclusão contra edição: painel próprio; aceitar a minha exclusão da feição que o outro editou exige justificativa',
          painel_visivel and recusa.startswith(nucleo.DISCARD_REASON_REQUIRED) and 'feição' in recusa and
          decision.get('delete') is True and decision.get('result') is None and decision.get('reason')=='duplicada no lote',
          (painel_visivel,recusa,decision))
    dialog.select_item(*chave_de(y)); sent=len(resolves(c))
    dialog.special_buttons['keep'].click(); recusa=dialog.notice.text()
    dialog.reason.setText('a feição existe na imagem'); dialog.special_buttons['keep'].click()
    decision=c.estado.decisoes[-1] if len(resolves(c))>sent else {}
    check('manter a feição que o outro excluiu: exige justificativa e grava a minha edição',
          recusa.startswith(nucleo.DISCARD_REASON_REQUIRED) and 'exclusão' in recusa and
          (decision.get('result') or {}).get('properties',{}).get('nome')=='Lago X editado' and decision.get('delete') is False,
          (recusa,decision))
    dialog.done(0)


def mudar_decisao(c):
    """Item decidido fica travado; "Mudar decisão" libera e a nova decisão vai como outra
    entrada do histórico (append-only), lido com as datas em Brasília.

    Como reprova o código anterior: a tela antiga não tem `change` ("Mudar decisão") nem
    `show_decisions`: AttributeError na primeira verificação."""
    check=c.check
    a=item_edicao(c)
    dialog=abrir(c,[a])
    dialog.reason.setText('nome da atividade confere com a carta'); dialog.mine.click()
    travado=(not dialog.mine.isEnabled() and not dialog.combos['nome'].isEnabled() and dialog.change.isVisibleTo(dialog)
             and dialog.change.isEnabled())
    sent=len(resolves(c)); dialog.guard(dialog.record)
    check('item decidido: travado, sem regravar por Enter, com "Mudar decisão" à mostra',
          travado and len(resolves(c))==sent and 'Mudar decisão' in dialog.notice.text(),(travado,dialog.notice.text()))
    dialog.change.click()
    dialog.set_choice('nome','theirs'); dialog.edit.click()
    posts=[p['body'] for p in resolves(c) if p['body'].get('id')==a['feature_id']]
    check('"Mudar decisão": libera a grade e a nova decisão sai como outro resolve do mesmo item',
          len(posts)==2 and posts[-1]['result']['properties']['nome']=='Lago do lote',[p.get('result') for p in posts])
    historico=dialog.show_decisions(show=False)
    linhas=[[historico.table.item(r,k).text() for k in range(5)] for r in range(historico.table.rowCount())]
    check('histórico de decisões: as duas, a mais nova primeiro, em Brasília, com o nome',
          len(linhas)==2 and linhas[0][0]=='03 DEZ 2026 08:00' and linhas[1][0]=='03 DEZ 2026 07:00' and linhas[0][1]=='Sd Teste' and
          linhas[1][3]=='nome da atividade confere com a carta',linhas)
    dialog.done(0)


def ambas_na_inclusao(c):
    """Inclusão concorrente: painel com "Ficar com as duas" (`choice: "both"`, sem
    `result`/`delete`), a resposta com `renumbered`; o botão desliga com
    `both_allowed: false`, e o 400 do servidor sem a escolha vira o aviso.

    Como reprova o código anterior: sem painel (`special_buttons`) nem a escolha 'both'
    no `SessionResolver.resolve`: AttributeError, ou nenhum POST com choice both."""
    from SAP_Operador.modules.versionamento import painel
    check=c.check
    i=item_inclusao(c)
    dialog=abrir(c,[i])
    painel_ok=(dialog.special.isVisibleTo(dialog) and dialog.mine.isHidden() and dialog.theirs.isHidden() and dialog.edit.isHidden()
               and dialog.fields.isHidden() and sorted(dialog.special_buttons)==['both','mine','theirs'] and
               dialog.special_buttons['both'].isEnabled())
    sent=len(resolves(c))
    dialog.special_buttons['both'].click()
    body=resolves(c)[-1]['body'] if len(resolves(c))>sent else {}
    novo=(c.estado.renumeradas.get(id(c.estado.decisoes[-1])) or {}).get('to') if c.estado.decisoes else None
    check('"Ficar com as duas": choice both sem result/delete, com o nome da decisão, e o identificador novo na tela',
          painel_ok and body.get('choice')=='both' and 'result' not in body and 'delete' not in body and
          body.get('reason')==painel.BOTH_UNJUSTIFIED and novo and novo in dialog.notice.text() and i['status']=='resolved',
          (painel_ok,body,dialog.notice.text()))
    dialog.done(0)
    j=item_inclusao(c,both_allowed=False)
    dialog=abrir(c,[j]); sent=len(resolves(c))
    desligado=not dialog.special_buttons['both'].isEnabled()
    dialog.guard(dialog.decide_both)
    check('both_allowed falso: botão desligado e nada sai',desligado and len(resolves(c))==sent,(desligado,dialog.notice.text()))
    dialog.done(0)
    c.estado.aceita_ambas=False
    k=item_inclusao(c,both_allowed=True)
    dialog=abrir(c,[k]); sent=len(resolves(c))
    dialog.special_buttons['both'].click()
    check('servidor que recusa (400): o aviso diz que o servidor não oferece, e o item segue pendente',
          len(resolves(c))==sent+1 and dialog.notice.text().startswith(painel.BOTH_UNSUPPORTED) and k['status']=='conflict',
          dialog.notice.text())
    c.estado.aceita_ambas=True
    dialog.done(0)


def abrir_no_modo(c,items,modo):
    """A tela da sessão de merge (no lote) ou da de pull (no clone da atividade), com as rotas do SAP."""
    from SAP_Operador.modules.versionamento import painel
    if modo=='merge': return abrir(c,items)
    c.estado.items=items; c.estado.sessao_repo=c.estado.atividade
    resolver=painel.SessionResolver(cliente(c),c.estado.atividade,c.estado.sessao,c.estado.atividade,sap=c.sap.sessionRoutes())
    return painel.ConflictDialog(None,resolver,iface=c.iface)


def texto_especial(dialog):
    from qgis.PyQt.QtWidgets import QLabel
    rotulos=[w for w in dialog.findChildren(QLabel) if w.objectName()=='conflictSpecialText']
    return rotulos[-1].text() if rotulos else ''


def ambas_lado_renumerado(c):
    """"Ficar com as duas" diz qual lado ganha o identificador novo (decisão do chefe de
    2026-12-06, contrato seção 14): o painel lê o `both_renumbers` do item e a mensagem
    depois da decisão lê o `renumbered.side` da resposta, os dois em ours/theirs da
    sessão, e a tela fala do lado do OPERADOR ("a sua" ou "a outra"). Nos dois modos
    (merge, onde o meu é `theirs`, e pull, onde o meu é `ours`) e com os dois lados
    renumerados. Sem a chave (serviço anterior), o `theirs` da sessão. As duas inclusões
    fora da seleção do destino: 409 `selection`, a frase própria, o item pendente.

    Como reprova o código anterior: o texto fixo "(a outra ganha identificador novo)"
    erra sempre que o renumerado é o do operador (no merge, o padrão do serviço), a
    mensagem depois da decisão não diz o lado, e o 409 `selection` saía cru."""
    from SAP_Operador.modules.versionamento import painel
    check=c.check
    vistos=[]
    for modo in ('merge','pull'):
        # Na orientação guardada no falso (a do merge), `theirs` é o meu; no pull ele inverte.
        for guardado,meu in (('theirs',True),('ours',False)):
            i=item_inclusao(c); i['both_renumbers']=guardado
            dialog=abrir_no_modo(c,[i],modo)
            texto=texto_especial(dialog)
            esperado=('a sua ganha identificador novo, e a outra fica com esta identidade' if meu else
                      'a outra ganha identificador novo, e a sua fica com esta identidade')
            check('{0}, renumera {1}: o painel diz "{2}"'.format(modo,'a minha' if meu else 'a outra',esperado),
                  esperado in texto,texto)
            dialog.special_buttons['both'].click()
            novo=(c.estado.renumeradas.get(id(c.estado.decisoes[-1])) or {}).get('to') if c.estado.decisoes else None
            depois=('A sua edição entrou com o identificador novo {0}, e a outra ficou com {1}.' if meu else
                    'A outra edição entrou com o identificador novo {0}, e a sua ficou com {1}.').format(novo,i['feature_id'])
            check('{0}, renumera {1}: a mensagem depois da decisão diz o lado'.format(modo,'a minha' if meu else 'a outra'),
                  bool(novo) and depois in dialog.notice.text() and i['status']=='resolved',dialog.notice.text())
            vistos.append((modo,guardado,texto,dialog.notice.text()))
            dialog.done(0)
    # O serviço anterior: sem `both_renumbers` nem `side`, renumera o `theirs` da sessão.
    c.estado.sem_lado=True
    try:
        for modo,meu in (('merge',True),('pull',False)):
            i=item_inclusao(c)
            dialog=abrir_no_modo(c,[i],modo)
            texto=texto_especial(dialog)
            esperado='a sua ganha identificador novo' if meu else 'a outra ganha identificador novo'
            check('serviço anterior, {0}: o theirs da sessão é renumerado ("{1}")'.format(modo,esperado),esperado in texto,texto)
            dialog.special_buttons['both'].click()
            check('serviço anterior, {0}: a mensagem sem o lado, com o identificador novo'.format(modo),
                  'entrou também com o identificador novo' in dialog.notice.text(),dialog.notice.text())
            dialog.done(0)
    finally:
        c.estado.sem_lado=False
    # As duas inclusões fora da seleção do destino: 409 `selection`, nada gravado.
    i=item_inclusao(c); c.estado.ambas_fora.add(i['feature_id'])
    dialog=abrir(c,[i]); antes=len(c.estado.decisoes); sent=len(resolves(c))
    dialog.special_buttons['both'].click()
    check('409 selection: a frase própria, o item pendente e nada gravado',
          len(resolves(c))==sent+1 and dialog.notice.text().startswith(getattr(painel,'BOTH_SELECTION','<sem a frase>')) and
          i['status']=='conflict' and len(c.estado.decisoes)==antes,dialog.notice.text())
    dialog.done(0)
    c.log['ambas_lado_renumerado']=vistos


def sentido_inverter(c):
    """Sentido de drenagem: setas ligadas, o resultado com o sentido invertido não grava,
    e "Inverter o resultado" corrige antes de gravar.

    Como reprova o código anterior: sem validação do sentido o POST sai com a linha
    invertida, e sem o painel próprio (`special_buttons['invert']`) a inversão levanta
    AttributeError."""
    from SAP_Operador.modules.versionamento.conflitos import nucleo
    check=c.check; estado=c.estado
    estado.specs[DRENAGEM]={'name':DRENAGEM,'geometry_type':'LineString','srid':4674,'z':False,
                            'fields':[{'name':'nome','kind':'text','nullable':True}]}
    estado.features.setdefault(DRENAGEM,{})
    fid=novo_id()
    base=[[-51.0,-30.0],[-50.99,-30.0],[-50.98,-30.002]]
    outro=[[-51.0,-30.0],[-50.99,-30.001],[-50.98,-30.002]]
    meu=list(reversed(base))
    def estado_linha(points): return {'id':fid,'properties':{'nome':'Arroio'},'geometry':{'type':'LineString','coordinates':points}}
    item={'dataset':DRENAGEM,'feature_id':fid,'status':'conflict',
          'conflicts':[{'field':'$geometry','reason':'direction_reversed:theirs','kind':'direction_reversed'}],
          'base':estado_linha(base),'ours':estado_linha(outro),'theirs':estado_linha(meu),'result':None,'ours_meta':dict(OUTRO_META)}
    dialog=abrir(c,[item])
    check('sentido: tipo "Sentido de linha", setas ligadas e o botão de inverter',
          nucleo.item_kind(dialog.current())=='sentido' and dialog.arrows.isChecked() and 'invert' in dialog.special_buttons,
          (nucleo.item_kinds(dialog.current()),dialog.arrows.isChecked(),sorted(dialog.special_buttons)))
    dialog.set_choice('$geometry','mine'); dialog.reason.setText('traçado conferido'); sent=len(resolves(c))
    dialog.guard(dialog.record)
    check('resultado com o sentido invertido: não grava, com o motivo à mostra',
          len(resolves(c))==sent and nucleo.DIRECTION_PROBLEM in dialog.problems.text() and not dialog.problems.isHidden(),
          (dialog.problems.text(),dialog.notice.text()))
    dialog.special_buttons['invert'].click()
    corrigido=dialog.combos['$geometry'].currentData()=='edit' and dialog.problems.isHidden()
    dialog.reason.setText('traçado conferido, sentido do original'); dialog.guard(dialog.record)
    decision=estado.decisoes[-1] if len(resolves(c))>sent else {}
    check('"Inverter o resultado": a geometria editada no sentido do original grava',
          corrigido and coords((decision.get('result') or {}).get('geometry'))==coords({'coordinates':base}),
          (corrigido,(decision.get('result') or {}).get('geometry'),dialog.notice.text()))
    dialog.done(0)


# F2 -------------------------------------------------------------------------------

def editar_no_mapa(c):
    """"Editar no mapa": a tela modal sai do caminho, a camada temporária fica em edição com
    snapping nas camadas da atividade, "Usar esta geometria" traz o resultado e a tela volta.

    Como reprova o código anterior: sem `editMap` nem `map_edit` (AttributeError), e a
    tela antiga, modal, não deixava mexer no mapa principal."""
    from qgis.PyQt.QtCore import QTimer
    from qgis.core import Qgis,QgsGeometry,QgsProject
    from SAP_Operador.modules.versionamento.conflitos import mapa
    check=c.check; project=QgsProject.instance(); estado=c.estado
    g=item_geometria(c)
    antes=project.snappingConfig()
    dialog=abrir(c,[g])
    visto={}
    nova=QgsGeometry.fromWkt('POLYGON((-51.0 -30.0,-50.98 -30.0,-50.98 -29.98,-51.0 -29.98,-51.0 -30.0))')
    def clicar_editar():
        dialog.editMap.click()
    def no_mapa():
        edit=dialog.map_edit
        visto['edit']=edit is not None
        if edit is None: return
        layer=edit.layer
        visto['tela_fechada']=not dialog.isVisible()
        visto['camada']=project.mapLayer(layer.id()) is not None and bool(layer.customProperty(mapa.EDIT_LAYER_PROPERTY)) and layer.isEditable()
        config=project.snappingConfig(); cobter=c.layers.get(COBTER)
        visto['snapping']=(config.enabled() and config.mode()==Qgis.SnappingMode.AdvancedConfiguration and cobter is not None and
                           config.individualLayerSettings(cobter).enabled() and config.individualLayerSettings(layer).enabled())
        visto['camada_id']=layer.id()
        fid=next(layer.getFeatures()).id(); layer.changeGeometry(fid,nova)
        botoes=[]
        try: botoes=[call.args[0] for call in edit.bar_item.layout.return_value.addWidget.call_args_list]
        except AttributeError: pass
        usar=next((b for b in botoes if getattr(b,'objectName',lambda:'')()=='conflictMapUse'),None)
        visto['botao']=usar is not None
        if usar is not None: usar.click()
        else: edit.finish(True)
    def de_volta():
        visto['tela_de_volta']=dialog.isVisible()
        visto['escolha']=dialog.combos['$geometry'].currentData()
        visto['camada_removida']=project.mapLayer(visto.get('camada_id','')) is None
        visto['snapping_de_volta']=project.snappingConfig()==antes
        dialog.reason.setText('contorno conferido na imagem'); visto['enviados']=len(resolves(c)); dialog.guard(dialog.record)
        QTimer.singleShot(50,dialog.reject)
    def socorro():
        if dialog.map_edit is not None: dialog.map_edit.finish(False)
        if dialog.isVisible(): dialog.reject()
    QTimer.singleShot(100,clicar_editar); QTimer.singleShot(400,no_mapa); QTimer.singleShot(900,de_volta); QTimer.singleShot(15000,socorro)
    dialog.exec()
    decision=estado.decisoes[-1] if len(resolves(c))>visto.get('enviados',10**6) else {}
    check('"Editar no mapa": a tela sai, a camada temporária fica em edição com snapping na camada da atividade',
          visto.get('edit') and visto.get('tela_fechada') and visto.get('camada') and visto.get('snapping'),visto)
    check('"Usar esta geometria" (botão da barra): a tela volta com a geometria editada, sem a camada temporária e com o snapping de antes',
          visto.get('botao') and visto.get('tela_de_volta') and visto.get('escolha')=='edit' and visto.get('camada_removida') and
          visto.get('snapping_de_volta'),visto)
    check('o resultado gravado é a geometria desenhada no mapa',
          coords((decision.get('result') or {}).get('geometry'),6)==coords(json.loads(nova.asJson()),6),
          ((decision.get('result') or {}).get('geometry'),dialog.notice.text()))


def validacao_bloqueia(c):
    """Validação antes de gravar: geometria inválida (GEOS), anel com menos de 4 vértices,
    tipo diferente do da classe; o resultado válido grava (controle).

    Como reprova o código anterior: o resolve saía com qualquer geometria (o servidor
    falso aceita), e `set_override` não existia (AttributeError)."""
    check=c.check; estado=c.estado
    g=item_geometria(c)
    dialog=abrir(c,[g])
    def gravar(geometry):
        result=dict(copy.deepcopy(g['theirs']),geometry=geometry)
        sent=len(resolves(c)); dialog.guard(lambda:dialog.decide('edit',reason='conferido',edited=result,ask=False))
        return len(resolves(c))-sent,dialog.notice.text()
    gravata={'type':'Polygon','coordinates':[[[-51.0,-30.0],[-50.99,-29.99],[-50.99,-30.0],[-51.0,-29.99],[-51.0,-30.0]]]}
    dialog.set_override(g,gravata); dialog.reason.setText('conferido'); sent=len(resolves(c)); dialog.guard(dialog.record)
    check('geometria inválida editada: o motivo à mostra e nada sai',
          len(resolves(c))==sent and 'Geometria inválida' in dialog.problems.text() and 'Geometria inválida' in dialog.notice.text(),
          (dialog.problems.text(),dialog.notice.text()))
    enviados,aviso=gravar({'type':'Polygon','coordinates':[[[-51.0,-30.0],[-50.99,-30.0],[-51.0,-30.0]]]})
    check('anel com menos de 4 vértices: nada sai',enviados==0 and 'menos de 4 vértices' in aviso,aviso)
    enviados,aviso=gravar({'type':'LineString','coordinates':[[-51.0,-30.0],[-50.99,-30.0]]})
    check('tipo diferente do da classe: nada sai',enviados==0 and 'não é o da classe' in aviso,aviso)
    enviados,aviso=gravar(c.servidor_falso.square(-51.0,-30.0,0.02))
    check('controle: o resultado válido grava',enviados==1 and estado.decisoes[-1]['id']==g['feature_id'],aviso)
    dialog.done(0)


# F3 -------------------------------------------------------------------------------

def aplicar_filtrados(c):
    """"Aplicar aos filtrados": contagem, confirmação, uma justificativa (obrigatória se
    descarta), um resolve por item, e a parada no primeiro erro com o relato.

    Como reprova o código anterior: sem `applyMine`/`apply_filtered` (AttributeError);
    o lote antigo não existia, e cada item era decidido um a um."""
    from qgis.PyQt import QtWidgets
    from SAP_Operador.modules.versionamento import painel
    from SAP_Operador.modules.versionamento.conflitos import nucleo
    check=c.check; estado=c.estado
    lagos=[item_edicao(c) for _ in range(4)]; ponto=item_ponto(c)
    dialog=abrir(c,lagos+[ponto])
    dialog.filterClass.setCurrentIndex(dialog.filterClass.findData(COBTER))
    texto=dialog.applyMine.text()
    realQuestion=QtWidgets.QMessageBox.question; realForm=painel.Form.exec
    try:
        QtWidgets.QMessageBox.question=staticmethod(lambda *a,**k:QtWidgets.QMessageBox.StandardButton.No)
        sent=len(resolves(c)); dialog.applyMine.click()
        check('aplicar aos filtrados: o botão diz quantos, e "Não" na confirmação não envia nada',
              texto=='Aplicar a minha aos 4' and len(resolves(c))==sent,(texto,len(resolves(c))-sent))
        QtWidgets.QMessageBox.question=staticmethod(lambda *a,**k:QtWidgets.QMessageBox.StandardButton.Yes)
        branco=preencher({'reason':''}); painel.Form.exec=branco; dialog.applyMine.click()
        check('a minha descarta a edição do outro: justificativa em branco recusada no formulário, nada sai',
              len(resolves(c))==sent and not branco.shown.get('aceito') and nucleo.DISCARD_REASON_REQUIRED in (branco.shown.get('problema') or ''),
              branco.shown)
        painel.Form.exec=preencher({'reason':'conferido em lote na carta'}); dialog.applyMine.click()
    finally:
        QtWidgets.QMessageBox.question=realQuestion; painel.Form.exec=realForm
    lote=[p['body'] for p in resolves(c,0)][-4:] if len(resolves(c))>=sent+4 else []
    check('lote: um resolve por item do filtro, cada um com a mesma justificativa, e o ponto fora do filtro intacto',
          len(resolves(c))==sent+4 and sorted(b['id'] for b in lote)==sorted(i['feature_id'] for i in lagos) and
          all(b['reason']=='conferido em lote na carta' and b['result']['properties']['nome']=='Lago da atividade' for b in lote) and
          ponto['status']=='conflict' and dialog.last_batch=={'total':4,'done':4,'skipped':0,'stopped':False,'failed':None},
          (len(resolves(c))-sent,dialog.last_batch,dialog.notice.text()))
    dialog.done(0)

    # Parada no primeiro erro.
    tres=[item_edicao(c) for _ in range(3)]
    estado.recusar_resolve={tres[1]['feature_id']}
    dialog=abrir(c,tres); sent=len(resolves(c))
    dialog.apply_filtered('theirs',ask=False,reason='')
    ids=[p['body']['id'] for p in resolves(c,0)][sent:]
    check('lote para no primeiro erro: o seguinte não sai, e o relato diz onde parou',
          ids==[tres[0]['feature_id'],tres[1]['feature_id']] and dialog.last_batch['done']==1 and
          dialog.last_batch['failed'][0]==chave_de(tres[1]) and 'Parou em '+tres[1]['feature_id'] in dialog.notice.text() and
          tres[2]['status']=='conflict',(ids,dialog.last_batch,dialog.notice.text()))
    estado.recusar_resolve=set()
    dialog.done(0)


def revisado_persistente(c):
    """"Revisado" com nota fica no servidor (pelo SAP, ou pelo serviço sem a rota do SAP),
    volta na reabertura e desliga sem a capability.

    Como reprova o código anterior: sem `reviewed` nem `PUT .../review` (AttributeError)."""
    from SAP_Operador.modules.versionamento import painel
    check=c.check; estado=c.estado
    a=item_edicao(c); b=item_edicao(c)
    dialog=abrir(c,[a,b]); dialog.select_item(*chave_de(a))
    dialog.reviewNote.setText('conferido na imagem'); dialog.reviewed.setChecked(True)
    ultima=estado.revisoes[-1] if estado.revisoes else None
    folha=dialog.table.currentItem().text(1)
    check('"Revisado" com nota: PUT pelo SAP e a situação "pendente, revisado"',
          ultima is not None and ultima[0]=='sap' and ultima[2]==a['feature_id'] and ultima[3]['reviewed'] and
          ultima[3]['note']=='conferido na imagem' and folha=='pendente, revisado',(ultima,folha))
    dialog.done(0)
    dialog=abrir(c,estado.items); dialog.select_item(*chave_de(a))
    check('reaberta: a marca e a nota voltam do servidor, com quem e quando (Brasília)',
          dialog.reviewed.isChecked() and dialog.reviewNote.text()=='conferido na imagem' and
          'Sd Teste' in dialog.reviewed.toolTip() and '03 DEZ 2026 12:00' in dialog.reviewed.toolTip(),
          (dialog.reviewed.isChecked(),dialog.reviewNote.text(),dialog.reviewed.toolTip()))
    dialog.reviewNote.setText('conferido na imagem e no campo'); dialog.reviewNote.editingFinished.emit()
    check('nota mudada com a marca: gravada de novo',estado.revisoes[-1][3]['note']=='conferido na imagem e no campo',estado.revisoes[-1])
    dialog.reviewed.setChecked(False)
    check('desmarcar grava reviewed falso',estado.revisoes[-1][3]['reviewed'] is False and not a['review']['reviewed'],estado.revisoes[-1])
    dialog.done(0)
    estado.rotas_sessao_sap=False
    dialog=abrir(c,estado.items); dialog.select_item(*chave_de(b)); dialog.reviewed.setChecked(True)
    check('SAP sem a rota: a marca vai pelo serviço',estado.revisoes[-1][0]=='servico' and estado.revisoes[-1][2]==b['feature_id'],
          estado.revisoes[-1])
    dialog.done(0)
    connection=painel.connection_for(c.ctrl.getVersioningServiceBase())
    estado.capacidades_conflito=False; connection._capabilities=None
    try:
        dialog=abrir(c,estado.items); dialog.select_item(*chave_de(a)); antes=len(estado.pedidos)
        dialog.reviewed.setChecked(True)
        servico=[p for p in escritas(c,antes) if p['path'].startswith(c.servidor_falso.SERVICE)]
        check('serviço sem session_review e SAP sem a rota (404): aviso, a marca volta e nenhum PUT vai ao serviço',
              not dialog.reviewed.isChecked() and dialog.notice.text()==painel.UNSUPPORTED['review'] and not servico,
              (dialog.notice.text(),servico))
        dialog.done(0)
    finally:
        estado.capacidades_conflito=True; connection._capabilities=None; estado.rotas_sessao_sap=True


# F4 -------------------------------------------------------------------------------

def divergencia_e_previa(c):
    """Aviso de divergência ao abrir o painel e depois de salvar (sem relógio), calado sem a
    rota ou com 409; "Prévia de conflitos" antes de finalizar.

    Como reprova o código anterior: o painel não pedia `.../divergencia` (nenhum pedido,
    sem `divergenceNotice`), o provedor nunca emitia 'saved', e o controlador não tinha
    `confirmConflictPreview`: AttributeError ou contagem zero."""
    from SAP_Operador.modules.versionamento.conflitos import atividade
    check=c.check; estado=c.estado; ctrl=c.ctrl
    estado.items=[]
    estado.divergencia={'changed':3,'by_class':{COBTER:3},'since_generation':9}
    ctrl.qgis.getMainWindow=lambda:None
    panel=ctrl.showVersioningPanel()
    check('painel aberto: um pedido de divergência e o aviso com "Atualizar"',
          estado.divergencias_pedidas==1 and panel.divergenceNotice.text()=='O lote mudou 3 feições na sua área desde a sua última atualização.'
          and panel.divergenceUpdate.isVisibleTo(panel),(estado.divergencias_pedidas,panel.divergenceNotice.text()))
    esperar(2500)
    check('sem relógio: parado, nenhum pedido novo',estado.divergencias_pedidas==1,estado.divergencias_pedidas)
    watch=ctrl.divergenceWatch; watch.debounce_ms=300; watch.min_interval=0
    bar=c.iface.messageBar(); pushes=bar.pushWidget.call_count
    cobter=c.layers[COBTER]; nome=cobter.fields().indexFromName('nome')
    def salvar(texto):
        target=next(f for f in cobter.getFeatures() if f['dsg_id']==estado.f3)
        cobter.startEditing(); cobter.changeAttributeValue(target.id(),nome,texto)
        return cobter.commitChanges(False)
    salvos=[salvar('Lago C um'),salvar('Lago C dois')]
    esperar(1200)
    check('depois de salvar: um pedido só pelos dois salvamentos, e a barra avisa a mudança',
          all(salvos) and estado.divergencias_pedidas==2 and bar.pushWidget.call_count==pushes+1,
          (salvos,estado.divergencias_pedidas,bar.pushWidget.call_count-pushes))
    watch.min_interval=60; salvar('Lago C três'); esperar(1200)
    check('intervalo mínimo: o salvamento seguinte não pede de novo antes dele',estado.divergencias_pedidas==2,estado.divergencias_pedidas)
    watch.stop()
    for situacao in (409,None):
        estado.divergencia=situacao; panel.notice.clear(); panel.refresh_divergence()
        check('divergência '+('409 (sem clone vivo)' if situacao else 'sem a rota (404)')+': aviso calado, sem erro na tela',
              not panel.divergenceNotice.isVisibleTo(panel) and not panel.notice.text(),(panel.divergenceNotice.text(),panel.notice.text()))

    # Prévia de conflitos antes de finalizar.
    estado.previa={'conflicts':4,'features':3,'by_kind':{'concurrent_update':3,'delete_update':1},
                   'by_class':{COBTER:{'features':3,'conflicts':4}},'mode':'pull'}
    vistos=[]
    realExec=atividade.PreviewDialog.exec
    def escolher(choice):
        def run(dialog):
            vistos.append(dialog); dialog.choose(choice); return 1 if choice else 0
        return run
    try:
        atividade.PreviewDialog.exec=escolher('finish'); segue=ctrl.confirmConflictPreview()
        d=vistos[-1] if vistos else None
        tipos=[(d.kinds.item(r,0).text(),d.kinds.item(r,1).text()) for r in range(d.kinds.rowCount())] if d else []
        classes=[(d.classes.item(r,0).text(),d.classes.item(r,1).text()) for r in range(d.classes.rowCount())] if d else []
        check('prévia: por tipo e por classe, e "Finalizar assim mesmo" segue',
              segue is True and tipos==[('Edição concorrente','3'),('Exclusão contra edição','1')] and classes==[(COBTER,'4')],
              (segue,tipos,classes))
        atividade.PreviewDialog.exec=escolher(None)
        check('prévia: cancelar não finaliza',ctrl.confirmConflictPreview() is False)
        atividade.PreviewDialog.exec=escolher('update'); pedidas=len(estado.atualizacoes)
        check('prévia: "Atualizar com o lote antes" atualiza e não finaliza',
              ctrl.confirmConflictPreview() is False and len(estado.atualizacoes)==pedidas+1,estado.atualizacoes[pedidas:])
        n=len(vistos)
        estado.previa={'conflicts':0,'features':0,'by_kind':{},'by_class':{}}
        sem_conflito=ctrl.confirmConflictPreview()
        estado.previa=None
        sem_rota=ctrl.confirmConflictPreview()
        check('prévia sem conflito, ou sem a rota no SAP: segue sem tela',sem_conflito is True and sem_rota is True and len(vistos)==n,
              (sem_conflito,sem_rota,len(vistos)-n))
    finally:
        atividade.PreviewDialog.exec=realExec


def presenca(c):
    """"Presença no lote": camada em memória, só leitura, rótulo pelo operador, e o mesmo
    botão atualiza a mesma camada.

    O lote vem de `atividade.lote_id` do pacote e a rota é `lote/:id/presenca` (SAP 3.57.0,
    o bloco saiu da produção).

    Como reprova o código anterior: a 4.5.0 procurava `bloco_id`, que o pacote não traz
    mais, e pedia `bloco/:id/presenca`; sem `bloco_id` não saía pedido nenhum e o aviso
    falava do bloco, e antes dela o painel não tinha `presenceButton`: AttributeError."""
    from qgis.core import QgsProject
    from SAP_Operador.modules.versionamento.conflitos import mapa
    check=c.check; estado=c.estado; ctrl=c.ctrl; sf=c.servidor_falso
    def ut(ut_id,operador,x):
        return {'type':'Feature','geometry':sf.square(x,-30.0,0.02),
                'properties':{'ut_id':ut_id,'operador':operador,'atividade_id':ut_id+100,'n_salvamentos':2,
                              'ultimo_salvamento':'2026-12-03T13:05:00Z'}}
    estado.lote_id=77
    ctrl.sapActivity=c.sap.getActivity()
    estado.presenca={'type':'FeatureCollection','features':[ut(1,'Cb Silva',-51.02),ut(2,'Sd Souza',-50.98)]}
    ctrl.qgis.getMainWindow=lambda:None
    panel=ctrl.showVersioningPanel(); antes=len(estado.pedidos)
    panel.presenceButton.click()
    layer=mapa.find_presence_layer()
    pedidos=[p['path'] for p in estado.pedidos[antes:] if 'presenca' in p['path']]
    operadores=sorted(f['operador'] for f in layer.getFeatures()) if layer else []
    check('presença: camada só leitura com uma UT por operador, rotulada pelo operador, pelo lote do pacote',
          layer is not None and layer.readOnly() and operadores==['Cb Silva','Sd Souza'] and layer.labelsEnabled() and
          layer.labeling().settings().fieldName=='operador' and pedidos==['/api/versionamento/lote/77/presenca'] and
          layer.crs().authid()=='EPSG:4326',(operadores,pedidos,panel.notice.text()))
    check('presença: o botão passa a "Atualizar a presença no lote"',panel.presenceButton.text()=='Atualizar a presença no lote')
    estado.presenca={'type':'FeatureCollection','features':[ut(2,'Sd Souza',-50.98)]}
    panel.presenceButton.click()
    camadas=[l for l in QgsProject.instance().mapLayers().values() if l.customProperty(mapa.PRESENCE_PROPERTY)]
    check('presença atualizada: a mesma camada, com as UTs de agora',
          len(camadas)==1 and layer is not None and camadas[0].id()==layer.id() and layer.featureCount()==1 and layer.readOnly(),
          (len(camadas),layer.featureCount() if layer else None))
    estado.presenca=None
    panel.presenceButton.click()
    check('presença sem a rota no SAP: o motivo na tela, a camada fica',
          panel.notice.text()!='' and mapa.find_presence_layer() is not None,panel.notice.text())
    estado.lote_id=None; ctrl.sapActivity=c.sap.getActivity()
    panel=ctrl.showVersioningPanel(); antes=len(estado.pedidos)
    panel.presenceButton.click()
    check('pacote sem lote_id: diz o que falta, sem pedido',
          'lote_id' in panel.notice.text() and not [p for p in estado.pedidos[antes:] if 'presenca' in p['path']],panel.notice.text())


def somente_leitura(c):
    """`ConflictDialog(..., somenteLeitura=True)` (o Gerente abre "só para ver"): navega, filtra
    e compara no mapa, e nenhum POST/PUT sai, nem a posição na fila.

    Como reprova o código anterior: o construtor não aceita `somenteLeitura` (TypeError),
    e a tela antiga gravava o cursor e as decisões."""
    import inspect
    from qgis.PyQt.QtCore import Qt
    from qgis.PyQt.QtTest import QTest
    from SAP_Operador.modules.versionamento import painel
    check=c.check
    check('o Gerente acha o parâmetro pela assinatura',
          'somenteLeitura' in inspect.signature(painel.ConflictDialog.__init__).parameters)
    a=item_edicao(c); g=item_geometria(c); x=item_exclusao(c,'eu'); i=item_inclusao(c); r=item_edicao(c,status='resolved')
    antes=len(c.estado.pedidos)
    dialog=abrir(c,[a,g,x,i,r],somenteLeitura=True)
    escondidos=all(w.isHidden() for w in (dialog.mine,dialog.theirs,dialog.edit,dialog.change,dialog.retry,dialog.applyMine,dialog.applyTheirs))
    desligados=not any(w.isEnabled() for w in (dialog.reason,dialog.reviewed,dialog.reviewNote,dialog.editMap,dialog.delete))
    visitados=[]
    for k in folhas(dialog):
        dialog.select_item(*k); visitados.append(chave(dialog))
        combos=[w.isEnabled() for w in dialog.combos.values()]
        especiais=[not b.isHidden() and b.isEnabled() for key,b in dialog.special_buttons.items() if key!='successor']
        if any(combos) or any(especiais): visitados.append(('ligado',k))
    dialog.filterKind.setCurrentIndex(dialog.filterKind.findData('geometria'))
    filtrado=folhas(dialog); dialog.filterKind.setCurrentIndex(0)
    for modo in range(dialog.mode.count()): dialog.mode.setCurrentIndex(modo)
    dialog.mode.setCurrentIndex(0); dialog.opacity.setValue(20)
    dialog.shortcuts['N'].activated.emit()
    for tecla in ('1','2','3'): dialog.shortcuts[tecla].activated.emit()
    QTest.keyClick(dialog,Qt.Key.Key_Return)
    for acao in (lambda:dialog.decide('mine',reason='x',ask=False),lambda:dialog.decide_both('x'),dialog.record,dialog.edit_on_map,
                 lambda:dialog.apply_filtered('mine',ask=False,reason='x'),dialog.change_decision):
        dialog.guard(acao)
    dialog.reviewed.setChecked(True)
    for botao in (dialog.mine,dialog.theirs,dialog.edit): botao.click()
    check('só para ver: decisões, justificativa, editar no mapa, aplicar aos filtrados e revisado desligados ou ocultos',
          escondidos and desligados,(escondidos,desligados))
    check('só para ver: navega por todas as feições, filtra e troca o modo do mapa',
          len([v for v in visitados if v and v[0]!='ligado'])==5 and not [v for v in visitados if v[0]=='ligado'] and
          filtrado==[chave_de(g)] and dialog.mode.isEnabled(),(visitados,filtrado))
    check('só para ver: nenhum POST/PUT saiu (nem a posição na fila)',not escritas(c,antes),
          [(p['method'],p['path']) for p in escritas(c,antes)])
    dialog.done(0)


# J3 -------------------------------------------------------------------------------

def recibo(c):
    """Reabertura depois de QGIS morto (J3) pelo recibo do salvamento
    (`GET /repos/{repo}/saves/{request_id}`, capability `save_receipt_read`): o aviso diz
    "o salvamento de HH:mm (Brasília) chegou ao servidor" ou "não chegou: refaça".

    O servidor falso aqui só responde pelo recibo: a lista de salvamentos e a leitura
    por identidade falham (503) e a geração já mudou por outro salvamento.

    Como reprova o código anterior: sem consultar o recibo, a conferência pela geração e
    pelas identidades não tem como saber e o aviso é "Não foi possível confirmar", nos
    dois casos; e o aviso antigo não dizia a hora do salvamento."""
    import tempfile
    from pathlib import Path
    from qgis.core import QgsFeature,QgsGeometry,QgsProject
    from SAP_Operador.modules.versionamento import camadas, painel, provider as versioning
    from SAP_Operador.modules.versionamento.client import ServiceError
    check=c.check; estado=c.estado; ctrl=c.ctrl; project=QgsProject.instance()
    pasta=Path(tempfile.mkdtemp(prefix='sap-pendentes-')); versioning.PENDING_DIRECTORY=pasta
    serviceBase=ctrl.getVersioningServiceBase()
    connection=painel.connection_for(serviceBase)
    check('serviço com a capability save_receipt_read',versioning.RECEIPT_CAPABILITY in connection.capabilities())
    cobter=c.layers[COBTER]

    def cortar(depois):
        client=connection.client; real=client.request_text
        def request_text(path,body_text=None,method=None,timeout=30):
            if method=='POST' and path.endswith('/features'):
                if depois: real(path,body_text,method,timeout)
                raise ServiceError('Servidor SAP inacessível: tempo esgotado')
            return real(path,body_text,method,timeout)
        client.request_text=request_text
        return lambda:setattr(client,'request_text',real)

    def adicionar(layer,name):
        feature=QgsFeature(layer.fields()); index=layer.fields().indexFromName('dsg_id')
        feature.setAttribute(index,layer.dataProvider().defaultValue(index))
        feature.setAttribute(layer.fields().indexFromName('nome'),name)
        feature.setAttribute(layer.fields().indexFromName('tipo_massa_dagua'),1)
        feature.setGeometry(QgsGeometry.fromWkt('POLYGON((-50.94 -30,-50.93 -30,-50.93 -29.99,-50.94 -29.99,-50.94 -30))'))
        layer.addFeature(feature)
        return str(feature['dsg_id'])

    def reabrir():
        for layer in [l for l in project.mapLayers().values() if l.providerType()=='dsgversioning' and camadas.tabelaDaCamada(l)[1]==COBTER]:
            if layer.isEditable(): layer.rollBack()
            project.removeMapLayer(layer.id())
        n=len(c.log['mensagens'])
        loaded,_=camadas.abrirCamadas(serviceBase,ctrl.sapActivity.getVersioning(),[{'schema':'edgv','nome':COBTER}])
        return project.mapLayer(loaded[0]),[m for m in c.log['mensagens'][n:] if m['titulo']=='Salvamento sem resposta']

    for depois,trecho in ((True,'O salvamento de 14:42 (Brasília) chegou ao servidor: 1 inclusão(ões)'),(False,'não chegou: refaça')):
        cobter.startEditing(); identity=adicionar(cobter,'Lago recibo '+('chegou' if depois else 'perdido'))
        undo=cortar(depois)
        try: saved=cobter.commitChanges(False)
        finally: undo()
        registros=sorted(pasta.glob('*.json'))
        record=json.loads(registros[0].read_text(encoding='utf-8')) if len(registros)==1 else {}
        # Outro operador grava no clone depois (a geração muda) e só o recibo responde.
        with estado.lock: estado.generation+=1
        estado.so_recibo=True; antes=len(estado.pedidos)
        try: cobter,avisos=reabrir()
        finally: estado.so_recibo=False
        recibos=[p['path'] for p in estado.pedidos[antes:] if '/saves/' in p['path']]
        texto=avisos[0]['texto'] if len(avisos)==1 else ''
        hora=texto.startswith('O salvamento de ') and '(Brasília)' in texto
        check('recibo ('+('gravado' if depois else 'não gravado')+'): o aviso vem do recibo do request_id, com a hora em Brasília',
              not saved and record.get('inserts')==[identity] and len(recibos)==1 and recibos[0].endswith('/saves/'+record.get('request_id','?'))
              and trecho in texto and hora and not sorted(pasta.glob('*.json')),(saved,recibos,avisos))
    versioning.PENDING_DIRECTORY=None
