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
           'presenca','somente_leitura','recibo','painel_encaixado','resultado_composto','mudou_ao_redor',
           'finalizar_pelo_painel','composto_automatico','divergencia_por_classe','presenca_ao_iniciar',
           'motivos_do_complementar','revisao_so_nas_etapas_de_revisao','lado_como_foi_gravado','lado_gravado_na_depreciacao')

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


def item_edicao(c,nome_outro='Lago do lote',nome_meu='Lago da atividade',tipo_outro=1,meta=True,status='conflict',nome_base='Lago'):
    """`nome` mudado dos dois lados (conflito), `tipo_massa_dagua` mudado pelo outro quando
    `tipo_outro` != 1. Na sessão de merge (push) o outro é `ours` (o lote) e o meu `theirs`."""
    fid=novo_id()
    item={'dataset':COBTER,'feature_id':fid,'status':status,'conflicts':[{'field':'nome','reason':'concurrent_update:nome','kind':'concurrent_update'}],
          'base':estado_lago(c,fid,nome_base),'ours':estado_lago(c,fid,nome_outro,tipo_outro),'theirs':estado_lago(c,fid,nome_meu),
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


def contexto(c):
    """O contexto da atividade do pacote (id, lote e UT), como o controlador entrega ao painel."""
    from SAP_Operador.modules.versionamento.conflitos import atividade
    return atividade.ActivityContext.from_package(c.ctrl.sapActivity.getData())


def abrir(c,items,sap=True,**kwargs):
    """O painel de conflitos da sessão de merge (no lote), com as rotas do SAP da atividade e o
    contexto do pacote (a UT, o lote e o id para "Mudou no lote ao redor")."""
    from SAP_Operador.modules.versionamento import painel
    c.estado.items=items; c.estado.sessao_repo=c.estado.lote
    resolver=painel.SessionResolver(cliente(c),c.estado.lote,c.estado.sessao,c.estado.atividade,
                                    sap=c.sap.sessionRoutes() if sap else None)
    # O contexto só para a tela que o recebe: contra o código anterior, a prova chega à verificação.
    import inspect
    if 'atividade' in inspect.signature(painel.ConflictDialog.__init__).parameters: kwargs.setdefault('atividade',contexto(c))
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
    # A classe pelo nome legível (decisão do chefe de 2026-12-11), o nome da tabela no tooltip.
    check('árvore: classe legível > tipo, com "pendentes de" por nó',
          arvore=={'Revisão (ponto) (1 de 1)':['Edição concorrente (1 de 1)'],
                   "Massa d'água (área) (3 de 4)":['Geometria concorrente (1 de 1)','Edição concorrente (2 de 3)']} and
          sorted(top.toolTip(0) for top in tops)==sorted(['aux_revisao_p',COBTER]),arvore)
    # A feição pelo número (o mesmo da camada "Conflitos da sessão") e pelo nome ORIGINAL, o
    # rótulo estável da rodada de ponta a ponta de 2026-12-11; sem nome, a classe legível.
    textos={dialog.items[leaf.data(0,Qt.ItemDataRole.UserRole)]['feature_id']:(leaf.text(0),leaf.toolTip(0)) for leaf in dialog.table.leaves()}
    check('lista: número e nome original da feição (sem nome, a classe), o identificador só no tooltip',
          textos[a['feature_id']][0]=='1. Lago' and textos[p['feature_id']][0]=='4. Revisão (ponto)' and
          all(fid not in texto and fid in dica for fid,(texto,dica) in textos.items()),textos)
    situacoes=sorted(leaf.text(1) for leaf in dialog.table.leaves())
    check('árvore: uma folha por feição, com a situação',situacoes==['pendente']*4+['resolvido'],situacoes)
    check('contador "4 pendentes de 5" e o repetir desligado com pendente',
          dialog.counter.text()=='4 pendentes de 5' and not dialog.retry.isEnabled(),(dialog.counter.text(),dialog.retry.isEnabled()))
    check('itens lidos pela rota do SAP (com o nome do operador)',c.estado.itens_sap>itens,c.estado.itens_sap-itens)

    # Rótulos: "Minha edição", "Edição de <nome>, <dd MMM HH:mm>" (Brasília) e "Original".
    dialog.select_item(*chave_de(a))
    cabecalho=[dialog.fields.horizontalHeaderItem(k).text() for k in range(dialog.fields.columnCount())]
    # A ordem nova (2026-12-11): o Resultado logo depois do Campo; a outra edição em duas linhas.
    check('grade: Campo, Resultado, Minha edição, "Edição de Cb Silva,\\n02 DEZ 14:10" (17:10 UTC em Brasília) e Original',
          cabecalho==['Campo','Resultado','Minha edição','Edição de Cb Silva,\n02 DEZ 14:10','Original'] and
          dialog.fields.horizontalHeaderItem(3).toolTip()=='Edição de Cb Silva, 02 DEZ 14:10',cabecalho)
    dialog.select_item(*chave_de(b))
    check('rótulo sem theirs_meta: "Outra edição"',dialog.fields.horizontalHeaderItem(3).text()=='Outra edição',
          dialog.fields.horizontalHeaderItem(3).text())
    servico=abrir(c,[a,b,g,p,r],sap=False); servico.select_item(*chave_de(a))
    check('rótulo pelo serviço (sem o nome do SAP): o login do ator',
          servico.fields.horizontalHeaderItem(3).text()=='Edição de cb.silva,\n02 DEZ 14:10',servico.fields.horizontalHeaderItem(3).text())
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
        dialog.fields.setCurrentCell(linha(dialog,'nome'),1)
        dialog.shortcuts[tecla].activated.emit(); escolhas.append(dialog.sources['nome'])
    check('1, 2 e 3: a minha, a outra e a original no Resultado do campo em foco',escolhas==['theirs','base','mine','base'],escolhas)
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
    # "Usar a minha" em todos os campos só preenche o Resultado (decisão de 2026-12-11), e a
    # justificativa vem com o começo "Mantive a minha edição.": sem complemento, conta como em branco.
    dialog.allMine.click(); sugerida=dialog.reason.text(); dialog.edit.click()
    so_comeco=dialog.notice.text()
    dialog.reason.setText(''); dialog.edit.click()
    aviso=dialog.notice.text()
    check('"Usar a minha" em todos e gravar sem completar a justificativa (ou em branco): recusado, com o nome do outro e os campos',
          len(resolves(c))==sent and sugerida=='Mantive a minha edição. ' and so_comeco==aviso and
          aviso.startswith(nucleo.DISCARD_REASON_REQUIRED) and 'Edição de Cb Silva' in aviso and
          'nome' in aviso and 'tipo_massa_dagua' in aviso,(len(resolves(c))-sent,sugerida,so_comeco,aviso))
    dialog.set_choice('nome','theirs'); dialog.set_choice('tipo_massa_dagua','mine'); dialog.edit.click()
    check('composição que descarta um campo do outro (tipo): recusada sem justificativa',
          len(resolves(c))==sent and 'tipo_massa_dagua' in dialog.notice.text() and 'nome' not in dialog.notice.text().split(' em ')[-1],
          dialog.notice.text())
    dialog.set_choice('tipo_massa_dagua','theirs'); dialog.edit.click()
    decision=c.estado.decisoes[-1] if len(resolves(c))>sent else {}
    resultado=decision.get('result') or {}
    # Sem descartar nada, a justificativa sugerida pela escolha vai como está (2026-12-11).
    check('composição que guarda tudo o que o outro mudou: grava com a justificativa sugerida "Valor composto: ..."',
          decision.get('id')==a['feature_id'] and
          decision.get('reason')=='Valor composto: nome da outra; tipo_massa_dagua da outra; geometria da minha.' and
          resultado.get('properties',{}).get('nome')=='Lago do lote' and resultado.get('properties',{}).get('tipo_massa_dagua')==2 and
          resultado.get('geometry')==a['theirs']['geometry'],decision)

    # Exclusão contra edição: painel próprio.
    dialog.select_item(*chave_de(x)); sent=len(resolves(c))
    painel_visivel=dialog.special.isVisibleTo(dialog) and dialog.allMine.isHidden() and dialog.fields.isHidden() and \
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
    dialog.allMine.click(); dialog.reason.setText('nome da atividade confere com a carta'); dialog.edit.click()
    travado=(not dialog.allMine.isEnabled() and not dialog.result_editable('nome') and dialog.change.isVisibleTo(dialog)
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
    # A escolha relida (`result_kind`, na orientação do merge: `ours` é o lote): a primeira
    # ficou com a minha inteira; a segunda trocou um campo pelo do lote.
    check('histórico de decisões: a escolha relida pelo result_kind, com o lote como a outra edição no merge',
          linhas[1][2]=='Minha edição' and linhas[0][2] in (dialog.labels['theirs'],'Resultado editado') and
          linhas[0][2]!='Minha edição',([l[2] for l in linhas],dialog.labels['theirs']))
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
    painel_ok=(dialog.special.isVisibleTo(dialog) and dialog.allMine.isHidden() and dialog.useTheirs.isHidden() and dialog.edit.isHidden()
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
    import inspect
    extra={'atividade':contexto(c)} if 'atividade' in inspect.signature(painel.ConflictDialog.__init__).parameters else {}
    return painel.ConflictDialog(None,resolver,iface=c.iface,**extra)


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
    corrigido=dialog.sources['$geometry']=='edit' and dialog.problems.isHidden()
    dialog.reason.setText('traçado conferido, sentido do original'); dialog.guard(dialog.record)
    decision=estado.decisoes[-1] if len(resolves(c))>sent else {}
    check('"Inverter o resultado": a geometria editada no sentido do original grava',
          corrigido and coords((decision.get('result') or {}).get('geometry'))==coords({'coordinates':base}),
          (corrigido,(decision.get('result') or {}).get('geometry'),dialog.notice.text()))
    dialog.done(0)


# F2 -------------------------------------------------------------------------------

def editar_no_mapa(c):
    """"Editar no mapa" com o painel encaixado (2026-12-11): o painel FICA aberto, à direita do
    mapa principal, a camada temporária fica em edição com snapping nas camadas da atividade,
    "Usar esta geometria" traz o resultado, e a camada e o snapping saem.

    Como reprova o código anterior: a tela modal fechava (`done(7)`) para o mapa principal
    receber o mouse e só voltava depois de "Usar esta geometria" (`tela_aberta` falso), não era
    um `QgsDockWidget` encaixado, e não tinha o botão `mapUse` no próprio painel. E, depois de
    gravar (e ao reabrir), a prévia do Resultado voltava à geometria da minha edição, porque
    a origem do campo igual dos dois lados vencia o resultado gravado; a camada de edição
    levava o nome de um lado e o aviso o do outro (rodada de ponta a ponta de 2026-12-11)."""
    from qgis.PyQt.QtCore import Qt
    from qgis.PyQt.QtWidgets import QApplication
    from qgis.core import Qgis,QgsGeometry,QgsProject
    from qgis.gui import QgsDockWidget
    from SAP_Operador.modules.versionamento.conflitos import mapa
    check=c.check; project=QgsProject.instance(); estado=c.estado
    window=c.iface.mainWindow(); window.show()
    g=item_geometria(c)
    dialog=abrir(c,[g]); dialog.open(); esperar(100)
    # O snapping de antes da edição, lido com o painel já aberto: as camadas do próprio painel
    # ("Conflitos da sessão", "Presença no lote") entram na configuração ao serem adicionadas.
    antes=project.snappingConfig()
    visto={'encaixado':isinstance(dialog,QgsDockWidget) and window.dockWidgetArea(dialog)==Qt.DockWidgetArea.RightDockWidgetArea and
           not dialog.isFloating() and dialog.isVisible()}
    nova=QgsGeometry.fromWkt('POLYGON((-51.0 -30.0,-50.98 -30.0,-50.98 -29.98,-51.0 -29.98,-51.0 -30.0))')
    dialog.editMap.click()
    edit=dialog.map_edit
    visto['edit']=edit is not None
    if edit is not None:
        layer=edit.layer
        visto['tela_aberta']=dialog.isVisible() and dialog.is_open() and QApplication.activeModalWidget() is None
        visto['botoes_no_painel']=dialog.mapUse.isVisibleTo(dialog) and not dialog.editMap.isEnabled()
        visto['camada']=project.mapLayer(layer.id()) is not None and bool(layer.customProperty(mapa.EDIT_LAYER_PROPERTY)) and layer.isEditable()
        visto['camada_nome']=layer.name()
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
    visto['escolha']=dialog.sources.get('$geometry')
    visto['camada_removida']=project.mapLayer(visto.get('camada_id','')) is None
    visto['snapping_de_volta']=project.snappingConfig()==antes
    visto['botoes_saem']=not dialog.mapUse.isVisibleTo(dialog) and dialog.editMap.isEnabled()
    dialog.reason.setText(dialog.reason.text()+'contorno conferido na imagem'); enviados=len(resolves(c)); dialog.guard(dialog.record)
    decision=estado.decisoes[-1] if len(resolves(c))>enviados else {}
    check('painel encaixado à direita do mapa principal',visto['encaixado'],visto)
    check('"Editar no mapa": o painel fica aberto, sem modal, e a camada temporária fica em edição com snapping na camada da atividade',
          visto.get('edit') and visto.get('tela_aberta') and visto.get('botoes_no_painel') and visto.get('camada') and visto.get('snapping'),visto)
    check('"Usar esta geometria" (botão da barra): a geometria redesenhada no resultado, sem a camada temporária e com o snapping de antes',
          visto.get('botao') and visto.get('escolha')=='edit' and visto.get('camada_removida') and visto.get('snapping_de_volta') and
          visto.get('botoes_saem'),visto)
    check('o resultado gravado é a geometria desenhada no mapa',
          coords((decision.get('result') or {}).get('geometry'),6)==coords(json.loads(nova.asJson()),6),
          ((decision.get('result') or {}).get('geometry'),dialog.notice.text()))
    # Rodada de ponta a ponta de 2026-12-11: depois de gravar, a linha verde do Resultado no
    # mapa principal tinha voltado à geometria da minha edição; o rótulo da camada de edição
    # era o de um lado, e o aviso, o do outro.
    def previa_segue(painel):
        esperado=painel.preview._transformed(json.loads(nova.asJson()),4674,False)
        vistas={}
        for nome,view in (('lupa',painel.preview.view),('mapa principal',painel.preview.mirror)):
            banda=view.bands.get('result') if view is not None else None
            desenhada=banda.asGeometry() if banda is not None else None
            vistas[nome]=None if desenhada is None or desenhada.isEmpty() else round(desenhada.hausdorffDistance(esperado),9)
        linha=painel.rows.index('$geometry')
        return vistas,painel.sources.get('$geometry'),painel.fields.item(linha,1).text()
    depois=previa_segue(dialog)
    check('item decidido: a prévia do Resultado (lupa e mapa principal) é a geometria redesenhada, e a grade diz "(redesenhada)"',
          all(d is not None and d<1e-7 for d in depois[0].values()) and depois[1]=='edit' and depois[2].endswith('(redesenhada)'),depois)
    check('o mesmo rótulo na camada de edição e no aviso: o número e o nome original',
          visto.get('camada_nome')=='Resultado do conflito · 1. Lago G' and dialog.notice.text().startswith('Decisão gravada para 1. Lago G.'),
          (visto.get('camada_nome'),dialog.notice.text()))
    dialog.reject()
    reaberto=abrir(c,[g]); reaberto.open(); esperar(100)
    de_novo=previa_segue(reaberto)
    check('reaberto, o item decidido mostra a geometria gravada (a redesenhada) no Resultado e no mapa',
          all(d is not None and d<1e-7 for d in de_novo[0].values()) and de_novo[1]=='edit',de_novo)
    reaberto.reject()
    dialog=reaberto
    check('Fechar tira o painel do mapa principal',not dialog.isVisible() and window.dockWidgetArea(dialog)==Qt.DockWidgetArea.NoDockWidgetArea and
          dialog.result()==0,(dialog.isVisible(),window.dockWidgetArea(dialog)))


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
    # Desde a 4.8.0 (obra de acompanhamento, 2026-12-11) o aviso traz a contagem por classe do
    # `by_class` que o SAP já mandava e a 4.7.0 ignorava; o texto esperado mudou por isso.
    check('painel aberto: um pedido de divergência e o aviso com "Atualizar"',
          estado.divergencias_pedidas==1 and
          panel.divergenceNotice.text()=="O lote mudou 3 feições na sua área desde a sua última atualização: 3 em Massa d'água (área)."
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
    escondidos=all(w.isHidden() for w in (dialog.edit,dialog.change,dialog.retry,dialog.applyMine,dialog.applyTheirs)+dialog.use_buttons())
    desligados=not any(w.isEnabled() for w in (dialog.reason,dialog.reviewed,dialog.reviewNote,dialog.editMap,dialog.delete))
    visitados=[]
    for k in folhas(dialog):
        dialog.select_item(*k); visitados.append(chave(dialog))
        combos=[dialog.result_editable(n) for n in dialog.rows]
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
    for botao in (dialog.allMine,dialog.allTheirs,dialog.edit): botao.click()
    aceito=dialog.accept()
    check('só para ver: decisões, justificativa, editar no mapa, aplicar aos filtrados e revisado desligados ou ocultos',
          escondidos and desligados,(escondidos,desligados))
    check('só para ver: navega por todas as feições, filtra e troca o modo do mapa',
          len([v for v in visitados if v and v[0]!='ligado'])==5 and not [v for v in visitados if v[0]=='ligado'] and
          filtrado==[chave_de(g)] and dialog.mode.isEnabled(),(visitados,filtrado))
    check('só para ver: o painel não aceita (sem botão final) e segue aberto',aceito is False and dialog.is_open())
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


# Painel encaixado e resultado composto (decisões do chefe de 2026-12-11) ----------------

def painel_encaixado(c):
    """O painel encaixado à direita do mapa principal: sem modal, o fim por sinal, o botão
    final com o nome do que a sessão pede e o mesmo nome no aviso, "Finalizar" que não passa
    com pendente (nem chamado direto), o `exec()` de quem ainda espera a resposta, um painel
    por vez, e o mapa principal com a moldura da UT e os conflitos numerados.

    Como reprova o código anterior: a tela era um QDialog modal (não é QgsDockWidget, sem
    `open`, `finished(int)` sem `accepted` do botão com zero pendente relido), o botão dizia
    "Finalizar de novo" e o aviso mandava "repita a finalização (ou a atualização)"; o
    `accept()` direto fechava aceito com pendente; não havia moldura nem "Conflitos da
    sessão" (`main_context`): AttributeError na primeira verificação."""
    from qgis.PyQt.QtCore import Qt,QTimer
    from qgis.PyQt.QtWidgets import QApplication,QDialog
    from qgis.core import QgsProject
    from qgis.gui import QgsDockWidget
    check=c.check; project=QgsProject.instance()
    window=c.iface.mainWindow(); window.show()
    a=item_edicao(c); b=item_edicao(c,nome_outro='Lago B do lote',nome_meu='Lago B da atividade',nome_base='Lago B')
    dialog=abrir(c,[a,b])
    sinais=[]
    dialog.finished.connect(lambda code:sinais.append(('finished',code)))
    dialog.accepted.connect(lambda:sinais.append('accepted')); dialog.rejected.connect(lambda:sinais.append('rejected'))
    dialog.open(); esperar(100)
    check('painel: QgsDockWidget à direita do mapa principal, sem janela modal, botão "Finalizar" desligado com pendente',
          isinstance(dialog,QgsDockWidget) and window.dockWidgetArea(dialog)==Qt.DockWidgetArea.RightDockWidgetArea and
          QApplication.activeModalWidget() is None and dialog.retry.text()=='Finalizar' and not dialog.retry.isEnabled(),
          (window.dockWidgetArea(dialog),dialog.retry.text(),dialog.retry.isEnabled()))
    aceito=dialog.accept()
    check('"Finalizar" com pendente (chamado direto): não fecha, nenhum sinal, e o aviso diz quantos com o mesmo nome',
          aceito is False and dialog.is_open() and dialog.isVisible() and not sinais and
          dialog.notice.text()=='Ainda há 2 conflitos pendentes: "Finalizar" só segue com zero pendente.',(aceito,sinais,dialog.notice.text()))
    camada=dialog.main_context.conflicts
    numeros=sorted((f['numero'],f['feicao'],f['situacao']) for f in camada.getFeatures()) if camada is not None else []
    moldura=dialog.main_context.frame_extent()
    check('mapa principal: a moldura da UT do pacote e "Conflitos da sessão" com os números da lista',
          numeros==[(1,'Lago','pendente'),(2,'Lago B','pendente')] and camada.labelsEnabled() and
          project.mapLayer(camada.id()) is not None and moldura is not None and moldura.width()>0,(numeros,moldura))
    for item in (a,b):
        dialog.select_item(*chave_de(item)); dialog.guard(lambda:dialog.decide('theirs'))
    # Rodada de ponta a ponta de 2026-12-11: com o item decidido (o texto de "Decidido" a mais)
    # numa janela baixa, a grade encolhia por cima de "Neste campo:" e a rolagem dela cobria os
    # botões. A grade termina acima da linha dos botões, e a dos botões acima da seguinte.
    # Nas duas alturas (a da captura de ponta a ponta e uma baixa): o motivo, "Só o que
    # conflita", a grade e as duas linhas de botões empilhados, cada um abaixo do anterior.
    # Como no QGIS: o mapa no centro e o painel na largura dele (660 px), onde o texto quebra.
    canvas=c.iface.mapCanvas()
    if window.centralWidget() is not canvas: window.setCentralWidget(canvas)
    pilhas={}
    for largura,altura in ((1600,940),(1366,640)):
        window.resize(largura,altura); esperar(100)
        window.resizeDocks([dialog],[660],Qt.Orientation.Horizontal); esperar(200)
        pilha=[w.geometry() for w in (dialog.reasons,dialog.onlyConflicting,dialog.fields,dialog.useMine,dialog.allMine)]
        pilhas[altura]=([g.getRect() for g in pilha],
                        all(a.bottom()<b.top() for a,b in zip(pilha,pilha[1:])) and pilha[2].height()>=150)
    check('item decidido (o texto de "Decidido" a mais): a grade e a rolagem dela nunca sobre "Neste campo:", em 940 e em 640 px',
          dialog.fields.parentWidget() is dialog.useMine.parentWidget() and all(ok for _,ok in pilhas.values()),pilhas)
    window.resize(1600,940); esperar(100)
    numeros=sorted((f['numero'],f['situacao']) for f in camada.getFeatures())
    check('zero pendente: o aviso manda clicar em "Finalizar", o botão liga e os números ficam verdes (resolvidos)',
          dialog.retry.isEnabled() and dialog.notice.text().endswith('Nenhum conflito pendente: clique em "Finalizar" para finalizar a '
                                                                    'atividade com as decisões.') and
          numeros==[(1,'resolvido'),(2,'resolvido')],(dialog.notice.text(),numeros))
    camada_id=camada.id()
    dialog.retry.click()
    check('"Finalizar" com zero pendente: finished(1) e accepted, o painel sai do mapa e leva a moldura e os números',
          sinais==[('finished',1),'accepted'] and not dialog.isVisible() and window.dockWidgetArea(dialog)==Qt.DockWidgetArea.NoDockWidgetArea
          and project.mapLayer(camada_id) is None and dialog.main_context.frame is None,(sinais,dialog.isVisible()))

    # Veio da atualização: o botão e o aviso dizem "Atualizar com o lote"; `exec()` espera sem modal.
    d=item_edicao(c)
    painel=abrir(c,[d],retryLabel='Atualizar de novo')
    dentro={}
    def no_laco():
        dentro['modal']=QApplication.activeModalWidget(); dentro['visivel']=painel.isVisible()
        painel.guard(lambda:painel.decide('theirs')); dentro['aviso']=painel.notice.text(); painel.retry.click()
    QTimer.singleShot(200,no_laco); QTimer.singleShot(15000,lambda:painel.reject())
    codigo=painel.exec()
    check('da atualização: "Atualizar com o lote" no botão e no aviso; exec() espera o sinal com o QGIS usável e devolve Accepted',
          codigo==QDialog.DialogCode.Accepted and painel.retry.text()=='Atualizar com o lote' and dentro.get('modal') is None and
          dentro.get('visivel') and dentro.get('aviso','').endswith('Nenhum conflito pendente: clique em "Atualizar com o lote" para '
                                                                    'aplicar as decisões.'),(codigo,dentro))

    # Um painel por vez: abrir outro fecha o anterior sem aceitar.
    x=abrir(c,[item_edicao(c)]); x.open(); y=abrir(c,c.estado.items); y.open()
    check('um painel por vez: o anterior fecha sem aceitar',not x.is_open() and x.result()==0 and y.is_open() and y.isVisible(),
          (x.is_open(),y.is_open()))
    y.reject()


def item_divisa(c):
    """A L2 da rodada de ponta a ponta de 2026-12-11: o nome original "Rio Divisa", "Rio Divisa A"
    no lote (o outro) e "Rio Divisa B" na atividade (a minha). No merge, a minha é `theirs`."""
    estado=c.estado
    estado.specs[DRENAGEM]={'name':DRENAGEM,'geometry_type':'LineString','srid':4674,'z':False,
                            'fields':[{'name':'nome','kind':'text','nullable':True},{'name':'regime','kind':'integer','nullable':True}]}
    estado.features.setdefault(DRENAGEM,{})
    fid=novo_id()
    def lado(nome):
        return {'id':fid,'properties':{'nome':nome,'regime':1},
                'geometry':{'type':'LineString','coordinates':[[-51.0,-30.0],[-50.995,-30.001],[-50.99,-30.0]]}}
    return {'dataset':DRENAGEM,'feature_id':fid,'status':'conflict',
            'conflicts':[{'field':'nome','reason':'concurrent_update:nome','kind':'concurrent_update'}],
            'base':lado('Rio Divisa'),'ours':lado('Rio Divisa A'),'theirs':lado('Rio Divisa B'),'result':None,
            'ours_meta':dict(OUTRO_META),'theirs_meta':dict(MEU_META)}


def resultado_composto(c):
    """O resultado composto ao centro: o Resultado começa pela minha edição e é editável;
    "Usar a outra", dois cliques no original e digitar o valor de um lado só preenchem; um
    terceiro valor ("Arroio Divisa") vira valor digitado, a justificativa vem como "Valor
    composto: nome = Arroio Divisa." e só grava completada; o que o servidor guarda é o
    composto, nunca um lado inteiro.

    Como reprova o código anterior: a coluna Resultado era a última, com a escolha "Minha"
    num combo e a célula travada fora de "Editar" (`sources`, `result_editable`, `useTheirs`
    não existem: AttributeError), e a justificativa vinha vazia. Com a composição degradada
    para gravar o lado inteiro (a minha), o nome guardado sai "Rio Divisa B" e a última
    verificação reprova."""
    from qgis.PyQt.QtCore import Qt
    from qgis.PyQt.QtTest import QTest
    from SAP_Operador.modules.versionamento import painel
    check=c.check; estado=c.estado
    item=item_divisa(c)
    dialog=abrir(c,[item]); r=linha(dialog,'nome')
    def estado_nome(): return (dialog.fields.item(r,1).text(),dialog.sources['nome'],dialog.reason.text())
    inicio=estado_nome()+(dialog.result_editable('nome'),)
    check('o Resultado começa pela minha edição, editável, e a justificativa por "Mantive a minha edição."',
          inicio==('Rio Divisa B','mine','Mantive a minha edição. ',True),inicio)
    dialog.fields.setCurrentCell(r,1); dialog.useTheirs.click(); outra=estado_nome()
    dialog.fields.cellDoubleClicked.emit(r,4); original=estado_nome()
    dialog.set_typed('nome','Rio Divisa B'); digitada_minha=estado_nome()
    check('"Usar a outra", dois cliques no original e digitar o valor da minha: o Resultado e a justificativa acompanham',
          outra==('Rio Divisa A','theirs','Usei a do lote. ') and original[:2]==('Rio Divisa','base') and
          digitada_minha==('Rio Divisa B','mine','Mantive a minha edição. '),(outra,original,digitada_minha))
    dialog.set_typed('nome','Arroio Divisa'); composto=estado_nome()
    sent=len(resolves(c)); dialog.guard(dialog.record)
    check('terceiro valor: "Valor composto: nome = Arroio Divisa." e, sem completar, nada grava',
          composto==('Arroio Divisa','edit','Valor composto: nome = Arroio Divisa. ') and len(resolves(c))==sent and
          dialog.notice.text()==painel.EDIT_REASON_REQUIRED,(composto,dialog.notice.text()))
    dialog.reason.setText(dialog.reason.text()+'nome da carta de 1975, conferido em campo')
    QTest.keyClick(dialog,Qt.Key.Key_Return)
    guardada=estado.decisoes[-1] if len(resolves(c))>sent else {}
    resultado=guardada.get('result') or {}
    folha=next(iter(dialog.table.leaves()),None)
    rotulos=(folha.text(0) if folha is not None else None,dialog.notice.text().split(' Nenhum')[0],dialog.fields.item(r,1).text())
    check('um rótulo estável: a lista e o aviso dizem "1. Rio Divisa" (o original), e "Arroio Divisa" só no Resultado',
          rotulos==('1. Rio Divisa','Decisão gravada para 1. Rio Divisa.','Arroio Divisa'),rotulos)
    check('gravado no servidor: o composto (nome "Arroio Divisa", o resto da minha), com a justificativa completada',
          guardada.get('id')==item['feature_id'] and resultado.get('properties')=={'nome':'Arroio Divisa','regime':1} and
          coords(resultado.get('geometry'))==coords(item['theirs']['geometry']) and guardada.get('delete') is False and
          guardada.get('reason')=='Valor composto: nome = Arroio Divisa. nome da carta de 1975, conferido em campo' and
          item['status']=='resolved',(guardada,dialog.notice.text()))
    dialog.done(0)


def mudou_ao_redor(c):
    """"Mudou no lote ao redor" (fase 2): ao abrir, um pedido à rota do SAP
    `atividade/:id/divergencia/feicoes` com a caixa da UT em 4326; o antes e o depois de cada
    mudança em camadas do mapa principal (o autor no rótulo do depois, a operação traduzida),
    nunca na lista de decisão, e o item da própria sessão fora; 404, 409 e 503 viram a linha
    discreta, e a decisão segue.

    Como reprova o código anterior: nenhum pedido à rota (o cliente não tinha
    `divergence_features`) e nenhuma camada: a primeira verificação acha zero pedidos."""
    from qgis.core import QgsProject
    from SAP_Operador.modules.versionamento.conflitos import atividade,mapa
    check=c.check; estado=c.estado; sf=c.servidor_falso; project=QgsProject.instance()
    a=item_edicao(c)
    vizinho=novo_id(); ponto=novo_id()
    estado.mudou_ao_redor={'since_seq':40,'parent_seq':47,'truncado':False,'mudancas':[
        {'dataset':COBTER,'feature_id':vizinho,'operacao':'update','autor':'Cb Silva','quando':'2026-12-02T17:10:00Z',
         'antes':{'properties':{'nome':'Lago vizinho'},'geometry':sf.square(-50.97,-29.99)},
         'depois':{'properties':{'nome':'Lago vizinho'},'geometry':sf.square(-50.968,-29.99)}},
        {'dataset':'aux_revisao_p','feature_id':ponto,'operacao':'insert','autor':'Sd Souza','quando':'2026-12-02T18:00:00Z',
         'antes':None,'depois':{'properties':{'descricao':'novo'},'geometry':{'type':'Point','coordinates':[-50.95,-29.98]}}},
        {'dataset':'edgv.'+COBTER,'feature_id':a['feature_id'],'operacao':'update','autor':'Cb Silva','quando':'2026-12-02T17:10:00Z',
         'antes':copy.deepcopy(a['base']),'depois':copy.deepcopy(a['ours'])}]}
    pedidos=len(estado.feicoes_pedidas)
    dialog=abrir(c,[a])
    consulta=estado.feicoes_pedidas[pedidos:]
    caixa=[float(v) for v in consulta[0].get('bbox','').split(',')] if consulta and consulta[0].get('bbox') else []
    check('um pedido à rota, com a caixa da UT do pacote em EPSG:4326',
          len(consulta)==1 and len(caixa)==4 and all(abs(x-y)<1e-4 for x,y in zip(caixa,[-51.02,-30.02,-50.9,-29.95])) and
          consulta[0].get('srid')=='4326',consulta)
    camadas={layer.name():layer for layer in dialog.main_context.changed}
    areas=camadas.get(mapa.CHANGED_NAME+' (áreas)'); pontos=camadas.get(mapa.CHANGED_NAME+' (pontos)')
    linhas_area=sorted((f['estado'],f['feicao'],f['operacao'],f['rotulo']) for f in areas.getFeatures()) if areas else []
    linhas_ponto=[(f['estado'],f['autor'],f['operacao']) for f in pontos.getFeatures()] if pontos else []
    check('camadas "Mudou no lote ao redor": antes e depois do vizinho com o autor no depois, a inclusão nos pontos, o item da sessão fora',
          linhas_area==[('antes','Lago vizinho','alterada',''),('depois','Lago vizinho','alterada','Cb Silva, 02 DEZ 14:10 (alterada)')] and
          linhas_ponto==[('depois','Sd Souza','inserida')] and len(camadas)==2 and
          all(project.mapLayer(layer.id()) is not None and layer.readOnly() for layer in camadas.values()) and
          project.layerTreeRoot().findGroup(mapa.CHANGED_NAME) is not None,(sorted(camadas),linhas_area,linhas_ponto))
    check('fora da lista de decisão: a lista e o contador só com o item da sessão',
          len(dialog.items)==1 and folhas(dialog)==[chave_de(a)] and dialog.counter.text()=='1 pendente de 1',
          (folhas(dialog),dialog.counter.text()))
    check('a linha discreta resume o que mudou e quem mudou',
          dialog.contextNotice.text().startswith('Mudou no lote ao redor: 2 feições, de Cb Silva, Sd Souza'),dialog.contextNotice.text())
    ids=[layer.id() for layer in camadas.values()]
    dialog.reject()
    check('fechar o painel tira as camadas e o grupo',
          all(project.mapLayer(i) is None for i in ids) and project.layerTreeRoot().findGroup(mapa.CHANGED_NAME) is None)
    for status in (404,409,503):
        estado.mudou_ao_redor=status
        b=item_edicao(c); painel=abrir(c,[b])
        texto=painel.contextNotice.text(); vermelho='#a23434' in painel.notice.styleSheet()
        painel.allTheirs.click(); sent=len(resolves(c)); painel.edit.click()
        check('rota com '+str(status)+': aviso discreto, nenhuma camada, nada em vermelho, e a decisão grava',
              texto==atividade.CHANGED_UNAVAILABLE[status] and not painel.main_context.changed and not vermelho and
              len(resolves(c))==sent+1 and b['status']=='resolved',(texto,painel.notice.text()))
        painel.reject()
    estado.mudou_ao_redor=None


def finalizar_pelo_painel(c):
    """O controlador com o painel encaixado (2026-12-11): o "Finalizar" da tela de finalizar
    com 409 abre o painel e a tela FECHA (sem finalizar), "Finalizar" no painel só segue com
    zero pendente e chama o finaliza de novo; a sessão reaberta por "Conflitos pendentes" diz
    a origem pelo modo (merge: "Finalizar", que chama o fluxo do Finalizar; pull: "Atualizar
    com o lote", que repete o pedido e entrega a resposta).

    Como reprova o código anterior: o controlador chamava `exec()` e esperava (a tela de
    finalizar ficava aberta atrás e o finaliza só voltava depois do painel); a sessão de
    merge reaberta vinha sem botão final ("Finalizar" ausente), e `openPendingConflicts` não
    recebia `onFinish` nem `onSettled` (TypeError)."""
    from qgis.PyQt.QtCore import QTimer
    from SAP_Operador.modules.sap.widgets.endActivityDialog import EndActivityDialog
    check=c.check; estado=c.estado; sap=c.sap
    fim=[]; sap.afterEndActivity=lambda message:fim.append(message)
    estado.items=[item_edicao(c)]; estado.sessao_repo=estado.lote
    tela=EndActivityDialog(sap,False,1); tela.nameLe.setText(sap.getUserName().lower()); tela.updateEndButton()
    tela.show(); antes=len(estado.finalizacoes); avisos=len(c.log['mensagens'])
    tela.endBtn.click(); esperar(100)
    painel=getattr(sap,'conflictDialog',None)
    textos=[m['texto'] for m in c.log['mensagens'][avisos:]]
    check('Finalizar com 409: o painel abre com "Finalizar", a tela de finalizar fecha sem finalizar e diz onde concluir',
          painel is not None and painel.is_open() and painel.retry.text()=='Finalizar' and not tela.isVisible() and
          tela.result()==0 and len(estado.finalizacoes)==antes+1 and not fim and
          any('continua em execução' in t and 'painel de conflitos' in t for t in textos),
          (painel is not None and painel.retry.text(),tela.isVisible(),len(estado.finalizacoes)-antes,textos))
    aceito=painel.accept()
    check('"Finalizar" no painel com pendente: recusado, nenhum finaliza a mais',
          aceito is False and painel.is_open() and len(estado.finalizacoes)==antes+1 and not fim)
    painel.select_item(*chave_de(estado.items[0])); painel.guard(lambda:painel.decide('theirs'))
    painel.retry.click(); esperar(100)
    check('"Finalizar" no painel com zero pendente: o finaliza de novo e o fim chega ao controlador do projeto',
          len(estado.finalizacoes)==antes+2 and fim==['Atividade finalizada com sucesso.'] and not painel.is_open(),
          (len(estado.finalizacoes)-antes,fim))

    # Sessão de merge reaberta por "Conflitos pendentes": a origem é o Finalizar.
    estado.items=[item_edicao(c)]; estado.sessao_guardada=None; fluxo=[]; respostas=[]
    sap.lastConflict={'atividade_id':sap.getActivityDataModel().getId(),'sessao_id':estado.sessao,'repo_id':estado.lote}
    resposta=sap.openPendingConflicts(None,onSettled=respostas.append,onFinish=lambda:fluxo.append('finalizar'))
    painel=sap.conflictDialog
    check('"Conflitos pendentes" na sessão de merge: "Finalizar" no painel e o aviso diz o mesmo nome',
          painel.retry.text()=='Finalizar' and '"Finalizar" no próprio painel finaliza a atividade' in resposta.get('mensagem',''),
          (painel.retry.text(),resposta))
    painel.select_item(*chave_de(estado.items[0])); painel.guard(lambda:painel.decide('theirs')); painel.retry.click(); esperar(100)
    check('"Finalizar" no painel da sessão reaberta chama o fluxo do Finalizar (com as verificações)',fluxo==['finalizar'],fluxo)

    # Sessão de pull reaberta: a origem é o Atualizar.
    estado.sessao_repo=estado.atividade; estado.items=[item_edicao(c)]; antes=len(estado.atualizacoes)
    sap.lastConflict={'atividade_id':sap.getActivityDataModel().getId(),'sessao_id':estado.sessao,'repo_id':estado.atividade}
    resposta=sap.openPendingConflicts(None,onSettled=respostas.append)
    painel=sap.conflictDialog
    check('"Conflitos pendentes" na sessão de pull: "Atualizar com o lote" no painel e no aviso',
          painel.retry.text()=='Atualizar com o lote' and '"Atualizar com o lote" no próprio painel' in resposta.get('mensagem',''),
          (painel.retry.text(),resposta))
    painel.select_item(*chave_de(estado.items[0])); painel.guard(lambda:painel.decide('theirs')); painel.retry.click(); esperar(100)
    check('"Atualizar com o lote" no painel repete o pedido e entrega a resposta atualizada',
          len(estado.atualizacoes)==antes+1 and respostas and respostas[-1].get('atualizado') is True,
          (estado.atualizacoes[antes:],respostas))
    estado.sessao_repo=estado.lote; sap.afterEndActivity=None


# Acompanhamento do versionamento (obra de 2026-12-11, lacunas 1 e 7) -----------------------

def desenhar(canvas,teto_ms=4000):
    """Espera o mapa principal terminar de desenhar as camadas antes da captura. O mapa do iface
    simulado não tem a ponte com a árvore de camadas do projeto: a ordem da árvore vai à mão."""
    import time
    from qgis.core import QgsProject
    canvas.setLayers([layer for layer in QgsProject.instance().layerTreeRoot().layerOrder() if layer is not None and layer.isValid()])
    canvas.refresh(); esperar(150); fim=time.monotonic()+teto_ms/1000.0
    while canvas.isDrawing() and time.monotonic()<fim: esperar(100)
    esperar(150)


def captura(widget,nome):
    """Grava `widget.grab()` em PNG na pasta de `SAP_PROVA_CAPTURA` (ou no temporário); devolve o caminho."""
    import os
    import tempfile
    pasta=os.environ.get('SAP_PROVA_CAPTURA') or tempfile.gettempdir()
    os.makedirs(pasta,exist_ok=True)
    caminho=os.path.join(pasta,nome)
    widget.grab().save(caminho)
    return caminho


def janela_com_barra(c,largura=1366,altura=768):
    """A janela principal com uma barra de mensagens DE VERDADE acima do mapa (o iface simulado
    devolve um Mock), em EPSG:4674, mostrada; devolve (janela, barra, mapa)."""
    from qgis.PyQt.QtWidgets import QVBoxLayout,QWidget
    from qgis.core import QgsCoordinateReferenceSystem
    from qgis.gui import QgsMessageBar
    window=c.iface.mainWindow(); canvas=c.iface.mapCanvas()
    if window.centralWidget() is canvas: window.takeCentralWidget()
    container=QWidget(); layout=QVBoxLayout(container); layout.setContentsMargins(0,0,0,0)
    bar=QgsMessageBar(container); layout.addWidget(bar); layout.addWidget(canvas,1)
    window.setCentralWidget(container)
    c.iface.messageBar.return_value=bar
    canvas.setDestinationCrs(QgsCoordinateReferenceSystem('EPSG:4674'))
    window.resize(largura,altura); window.show(); esperar(150)
    return window,bar,canvas


def textos_da_barra(bar):
    return [item.text() for item in bar.items()]


def estado_lago_meu(c,fid,base_nome,base_tipo,nome=None,tipo=None):
    props=lambda n,t:{'nome':n,'tipo_massa_dagua':t,'subfase_id':7}
    feature=c.estado.features[COBTER][fid]
    def lado(n,t): return {'id':fid,'properties':props(n,t),'geometry':copy.deepcopy(feature['geometry'])}
    return lado(base_nome,base_tipo),lado(nome or base_nome,base_tipo),lado(base_nome,tipo if tipo is not None else base_tipo)


def item_composto(c,fid,base_nome,base_tipo,nome_meu,tipo_lote):
    """Um item `merged` da sessão: eu mudei o nome, o lote mudou o tipo; o serviço compôs. Na
    orientação do merge do servidor falso, `theirs` é a minha e `ours` a do lote."""
    base,meu,lote=estado_lago_meu(c,fid,base_nome,base_tipo,nome=nome_meu,tipo=tipo_lote)
    resultado={'id':fid,'properties':{'nome':nome_meu,'tipo_massa_dagua':tipo_lote,'subfase_id':7},'geometry':copy.deepcopy(base['geometry'])}
    return {'dataset':COBTER,'feature_id':fid,'status':'merged','conflicts':[],'base':base,'ours':lote,'theirs':meu,'result':resultado,
            'ours_meta':dict(OUTRO_META),'theirs_meta':dict(MEU_META)}


def linhas_da_janela(dialog):
    t=dialog.table
    return [tuple(t.item(r,col).text() for col in range(t.columnCount())) for r in range(t.rowCount())]


def contem(canvas,geometry):
    """O centro da caixa da geometria (no SRC do mapa, 4674 aqui) dentro da extensão do mapa principal."""
    centro=geometry.boundingBox().center()
    return canvas.extent().contains(centro)


def composto_automatico(c):
    """"Composto automaticamente" depois do Atualizar e do Finalizar (lacuna 1), com as
    `compostas` no formato EXATO do SAP (`composicao_sap`, o de `trilha.composicao`): a janela
    lista cada feição com o rótulo do painel de conflito (o nome; sem nome, a classe legível e o
    id curto, nunca o "<tabela> <id>" cru do SAP), a classe, a operação acentuada ('alteracao'
    vira "Alteração"), o que veio de mim e o que veio do lote. O `metodo_geometria`
    'ancestral_segments_v1' diz "geometria (trecho seu)" e "geometria (trecho do lote)" nas duas
    colunas; o lado sem campo mudado mostra "-" com a dica. A linha do SAP e o item `merged` da
    sessão da mesma feição se fundem campo a campo (o método e a geometria que faltam no SAP vêm
    da sessão); o `merged` que o SAP não trouxe entra no fim. Clicar aproxima o mapa principal
    (pela caixa do SAP, ou pela geometria da sessão). Sem `compostas` e sem `merged` (SAP
    anterior), a mensagem de sempre e nenhuma janela.

    Como reprova o código anterior: o 4.7.0 descartava os itens `merged` (`all_items`) e não
    tinha janela; o 4.8.0 antes do conserto de contrato lia `geometry_method` (não o
    `metodo_geometria`), deixava a linha do SAP ganhar da sessão inteira, não acentuava
    'alteracao' e mostrava o rótulo cru: a verificação da janela depois do Atualizar falha."""
    from qgis.core import QgsGeometry,QgsProject,QgsRectangle
    from SAP_Operador.modules.versionamento.conflitos import nucleo
    check=c.check; estado=c.estado; sap=c.sap; ctrl=c.ctrl
    window,bar,canvas=janela_com_barra(c)

    # SAP anterior: sem `compostas` e sem sessão, a mensagem de sempre, sem janela.
    estado.items=[]; estado.compostas=None; estado.sessao_repo=estado.atividade
    n=len(c.log['mensagens'])
    resposta=ctrl.settleUpdate(sap.updateVersionedActivity(None,onSettled=ctrl.settleUpdate))
    textos=[m['texto'] for m in c.log['mensagens'][n:]]
    check('SAP anterior (sem compostas, sem merged): a mensagem de sempre e nenhuma janela',
          resposta.get('atualizado') is True and not resposta.get('compostasMostradas') and getattr(sap,'composedDialog',None) is None and
          textos==['Clone atualizado com o lote; as camadas da atividade foram relidas.'],(resposta,textos))

    # Atualizar com conflito: o painel resolve, e a resposta do SAP traz as compostas.
    conflito=item_edicao(c)
    estado.items=[conflito,item_composto(c,estado.f2,'Lago B',None,'Lago B meu',None),
                  item_composto(c,estado.f3,'Lago C',2,'Lago C meu',3)]
    # f2: só eu mudei (o tipo do lote igual ao original).
    estado.items[1]['ours']=copy.deepcopy(estado.items[1]['base'])
    estado.items[1]['result']['properties']['tipo_massa_dagua']=None
    # f3: o serviço compôs a geometria pelo método, mas a linha do SAP veio sem ele (nem caixa);
    # a sessão o traz, e a fusão campo a campo o guarda.
    estado.items[2]['geometry_method']='ancestral_segments_v1'
    # f4: sem nome, fora da sessão; o SAP manda "<tabela> <id curto>" e a caixa.
    f4=novo_id(); caixa_f4=[-50.6,-29.6,-50.59,-29.59]
    sf=c.servidor_falso
    estado.compostas=[
        sf.composicao_sap(COBTER,estado.f1,'Lago A',campos_meus=['geometria','nome'],campos_do_lote=['geometria','tipo_massa_dagua'],
                          metodo_geometria='ancestral_segments_v1',bbox=[-51,-30,-50.99,-29.99]),
        sf.composicao_sap('edgv.'+COBTER,estado.f2,'Lago B',campos_meus=['nome'],
                          bbox=sf._bounds(estado.features[COBTER][estado.f2]['geometry'])),
        sf.composicao_sap(COBTER,estado.f3,'Lago C',campos_meus=['nome','geometria'],campos_do_lote=['tipo_massa_dagua','geometria']),
        sf.composicao_sap(COBTER,f4,None,campos_meus=['tipo_massa_dagua'],campos_do_lote=['geometria'],bbox=caixa_f4)]
    check('o SAP falso manda o rótulo cru da feição sem nome, como o trilha.js',
          estado.compostas[3]['rotulo']==COBTER+' '+f4[:8] and estado.compostas[0]['operacao']=='alteracao',estado.compostas[3])
    estado.contagens=sf.contagens_sap(inseridas=1,alteradas=2,compostas=4,conflitos=1)
    respostas=[]
    imediata=sap.updateVersionedActivity(None,onSettled=respostas.append)
    painel=sap.conflictDialog
    check('Atualizar com conflito: o painel abre só com o item em conflito (os merged fora da lista de decisão)',
          imediata.get('emConflito') and folhas(painel)==[chave_de(conflito)],(imediata,folhas(painel)))
    painel.select_item(*chave_de(conflito)); painel.guard(lambda:painel.decide('theirs')); painel.retry.click(); esperar(200)
    janela=getattr(sap,'composedDialog',None)
    linhas=linhas_da_janela(janela) if janela is not None else []
    cabecalho=[janela.table.horizontalHeaderItem(i).text() for i in range(janela.table.columnCount())] if janela is not None else []
    check('depois do Atualizar: a janela "Composto automaticamente" com as do SAP, fundidas à sessão campo a campo',
          janela is not None and janela.isVisible() and janela.windowTitle()=='Composto automaticamente' and
          cabecalho==['Feição','Classe','Operação','Veio de mim','Veio do lote'] and
          linhas==[('1. Lago A',"Massa d'água (área)",'Alteração','nome, geometria (trecho seu)',
                    'tipo_massa_dagua, geometria (trecho do lote)'),
                   ('2. Lago B',"Massa d'água (área)",'Alteração','nome','-'),
                   ('3. Lago C',"Massa d'água (área)",'Alteração','nome, geometria (trecho seu)',
                    'tipo_massa_dagua, geometria (trecho do lote)'),
                   ('4. '+"Massa d'água (área) "+f4[:8],"Massa d'água (área)",'Alteração','tipo_massa_dagua','geometria')] and
          janela.table.item(1,4).toolTip()=='O lote não mudou campo desta feição.',
          (cabecalho,linhas,janela.table.item(1,4).toolTip() if janela is not None else None))
    intro=janela.intro.text() if janela is not None else ''
    check('o resumo diz a mensagem de sempre, quantas, as contagens do SAP, e a resposta avisa que a janela já disse',
          intro.startswith('Clone atualizado com o lote; as camadas da atividade foram relidas. 4 feições foram compostas automaticamente') and
          'No total: 1 inserida, 2 alteradas, 0 excluídas, 4 compostas, 1 conflito.' in intro and
          respostas and respostas[-1].get('compostasMostradas') is True,(intro,respostas))
    captura(janela,'composto-atualizar-janela.png'); desenhar(canvas); captura(window,'composto-atualizar-principal.png')
    longe=QgsGeometry.fromWkt('POLYGON((-40 -10,-39 -10,-39 -9,-40 -9,-40 -10))').boundingBox()
    f1=QgsGeometry.fromWkt('POLYGON((-51 -30,-50.99 -30,-50.99 -29.99,-51 -29.99,-51 -30))')
    f3=nucleo.geometry_of(estado.features[COBTER][estado.f3]['geometry'])
    g4=QgsGeometry.fromRect(QgsRectangle(*caixa_f4))
    canvas.setExtent(longe); canvas.refresh()
    perto_a=janela.zoom_row(0) and contem(canvas,f1)
    canvas.setExtent(longe)
    janela.table.cellClicked.emit(2,0); esperar(50)
    perto_c=contem(canvas,f3) and janela.zoomed==2
    canvas.setExtent(longe)
    perto_d=janela.zoom_row(3) and contem(canvas,g4)
    check('clicar aproxima o mapa principal: pela caixa do SAP, e pela geometria da sessão quando o SAP não a trouxe',
          perto_a and perto_c and perto_d and janela.notice.text()=='Mapa aproximado de 4. '+"Massa d'água (área) "+f4[:8]+'.',
          (perto_a,perto_c,perto_d,janela.notice.text()))
    canvas.setExtent(longe); janela.table.cellClicked.emit(2,0); esperar(50)
    desenhar(canvas); captura(window,'composto-aproximado-principal.png')
    janela.close()

    # Finalizar: as compostas no topo de `dados` (e em `dados.versionamento`, como o SAP manda);
    # sem caixa (o SAP a manda nula sem geometria), a geometria guardada antes de limpar o projeto.
    from SAP_Operador.modules.sap.widgets.endActivityDialog import EndActivityDialog
    estado.items=[]; estado.sessao_repo=estado.lote
    estado.compostas=[sf.composicao_sap(COBTER,estado.f2,'Lago B',campos_meus=['nome'],campos_do_lote=['tipo_massa_dagua'])]
    estado.contagens=sf.contagens_sap(compostas=1)
    tela=EndActivityDialog(sap,False,1); tela.nameLe.setText(sap.getUserName().lower()); tela.updateEndButton()
    tela.show(); tela.endBtn.click(); esperar(100)
    # O resetProject do controlador: o projeto fica sem camada nenhuma. `takeMapLayer` tira sem
    # destruir, porque o registro da prova ainda cita camadas e o JSON dele as lê no fim.
    project=QgsProject.instance(); guardadas=[project.takeMapLayer(l) for l in list(project.mapLayers().values())]
    check('o projeto limpo, como depois do Finalizar',not project.mapLayers(),len(project.mapLayers()))
    janela=sap.showFinishComposed()
    linhas=linhas_da_janela(janela) if janela is not None else []
    f2=nucleo.geometry_of(estado.features[COBTER][estado.f2]['geometry'])
    canvas.setExtent(QgsGeometry.fromWkt('POLYGON((-40 -10,-39 -10,-39 -9,-40 -9,-40 -10))').boundingBox())
    perto=janela.zoom_row(0) and contem(canvas,f2) if janela is not None else False
    check('depois do Finalizar (projeto limpo): a janela com a composta do finaliza, e aproximar ainda vale',
          tela.result()==1 and janela is not None and linhas==[('1. Lago B',"Massa d'água (área)",'Alteração','nome','tipo_massa_dagua')] and
          janela.intro.text().startswith('Atividade finalizada com sucesso. 1 feição foi composta automaticamente') and perto,
          (tela.result(),linhas,janela.intro.text() if janela else None,perto))
    captura(janela,'composto-finalizar-janela.png')
    janela.close(); estado.compostas=None; estado.contagens=None


def divergencia_por_classe(c):
    """O aviso âmbar "O lote mudou N feições" com a contagem por classe (`by_class`) na barra e
    no painel, e "Ver no mapa", que desenha "Mudou no lote ao redor" no mapa principal sem
    abrir conflito nenhum; 503 vira o aviso discreto.

    Como reprova o código anterior: o texto ignorava `by_class` e a barra só tinha "Abrir o
    versionamento" (sem `dsgDivergenceMap`): a primeira verificação falha."""
    from qgis.PyQt.QtWidgets import QPushButton
    from qgis.core import QgsProject
    from SAP_Operador.modules.versionamento.conflitos import atividade,mapa
    check=c.check; estado=c.estado; ctrl=c.ctrl; sf=c.servidor_falso; project=QgsProject.instance()
    window,bar,canvas=janela_com_barra(c)
    estado.items=[]
    resposta={'changed':3,'by_class':{COBTER:2,DRENAGEM:1},'since_generation':9}
    esperado=("O lote mudou 3 feições na sua área desde a sua última atualização: 2 em Massa d'água (área), "
              "1 em Trecho de drenagem (linha).")
    estado.mudou_ao_redor={'since_seq':40,'parent_seq':47,'truncado':False,'mudancas':[
        {'dataset':COBTER,'feature_id':novo_id(),'operacao':'update','autor':'Sd Souza','quando':'2026-12-11T13:10:00Z',
         'antes':{'properties':{'nome':'Lago vizinho'},'geometry':sf.square(-50.97,-29.99)},
         'depois':{'properties':{'nome':'Lago vizinho'},'geometry':sf.square(-50.968,-29.99)}},
        {'dataset':DRENAGEM,'feature_id':novo_id(),'operacao':'insert','autor':'Sd Souza','quando':'2026-12-11T13:12:00Z','antes':None,
         'depois':{'properties':{'nome':'Arroio Novo'},'geometry':{'type':'LineString','coordinates':[[-50.96,-29.98],[-50.95,-29.975],[-50.94,-29.98]]}}}]}
    ctrl.lastDivergenceShown=None
    ctrl.showDivergence(resposta); esperar(100)
    widget=getattr(ctrl,'divergenceBarWidget',None)
    botao=widget.findChild(QPushButton,'dsgDivergenceMap') if widget is not None else None
    check('barra: o aviso âmbar com a contagem por classe e "Ver no mapa" ao lado de "Abrir o versionamento"',
          widget is not None and widget.text()==esperado and botao is not None and
          widget.findChild(QPushButton,'dsgDivergenceOpen') is not None,(widget.text() if widget else textos_da_barra(bar)))
    desenhar(canvas); captura(window,'divergencia-barra-principal.png')
    pedidos=len(estado.feicoes_pedidas)
    botao.click(); esperar(150)
    grupo=project.layerTreeRoot().findGroup(mapa.CHANGED_NAME)
    camadas=[l for l in project.mapLayers().values() if l.customProperty(mapa.CHANGED_PROPERTY)]
    aviso=[t for t in textos_da_barra(bar) if t.startswith('Mudou no lote ao redor')]
    painel_conflito=getattr(c.sap,'conflictDialog',None)
    check('"Ver no mapa": um pedido a divergencia/feicoes com a caixa da UT, o grupo no mapa principal, sem painel de conflito',
          len(estado.feicoes_pedidas)==pedidos+1 and estado.feicoes_pedidas[-1].get('bbox') and grupo is not None and
          len(camadas)==2 and all(l.readOnly() for l in camadas) and painel_conflito is None and
          aviso==['Mudou no lote ao redor: 2 feições, de Sd Souza (camadas "Mudou no lote ao redor" no mapa principal, só leitura).'],
          (estado.feicoes_pedidas[pedidos:],[l.name() for l in camadas],textos_da_barra(bar)))
    desenhar(canvas); captura(window,'divergencia-ver-no-mapa-principal.png')
    botao.click(); esperar(100)
    camadas=[l for l in project.mapLayers().values() if l.customProperty(mapa.CHANGED_PROPERTY)]
    check('"Ver no mapa" de novo: troca as camadas, sem duplicar o grupo',
          len(camadas)==2 and len([g for g in project.layerTreeRoot().findGroups() if g.name()==mapa.CHANGED_NAME])==1,
          [l.name() for l in camadas])

    estado.divergencia=resposta
    ctrl.qgis.getMainWindow=lambda:None
    panel=ctrl.showVersioningPanel()
    check('painel do versionamento: o mesmo texto por classe e "Ver no mapa" visível',
          panel.divergenceNotice.text()==esperado and panel.divergenceMap.isVisibleTo(panel),
          (panel.divergenceNotice.text(),panel.divergenceMap.isVisibleTo(panel)))
    panel.resize(620,260); panel.show(); esperar(100)
    captura(panel,'divergencia-painel.png')
    estado.mudou_ao_redor=503
    panel.divergenceMap.click(); esperar(100)
    check('"Ver no mapa" com o serviço fora (503): o aviso discreto no painel, nada em vermelho',
          panel.notice.text()==atividade.CHANGED_UNAVAILABLE[503] and '#a23434' not in panel.notice.styleSheet(),
          (panel.notice.text(),panel.notice.styleSheet()))
    panel.close(); estado.mudou_ao_redor=None; estado.divergencia=None
    if hasattr(ctrl,'divergenceWatch') and ctrl.divergenceWatch is not None: ctrl.divergenceWatch.stop()


def presenca_ao_iniciar(c):
    """A presença no lote carrega sozinha ao iniciar a atividade quando outra UT viva toca a
    minha, com o aviso discreto na barra ("Sd Souza está editando a UT vizinha."), sem janela e
    sem trocar a camada ativa; a UT que não toca não liga nada; sem a rota, nada na tela.

    Como reprova o código anterior: a presença só vinha no clique do painel: depois do
    `loadDockWidget`, nenhuma camada "Presença no lote" e nenhum pedido à rota."""
    from qgis.PyQt.QtWidgets import QApplication,QDockWidget
    from types import SimpleNamespace
    from SAP_Operador.modules.versionamento.conflitos import mapa
    from qgis.core import QgsProject
    check=c.check; estado=c.estado; ctrl=c.ctrl
    window,bar,canvas=janela_com_barra(c)
    minha=contexto(c).activity_id
    def ut(ut_id,atividade_id,operador,x0,x1):
        return {'type':'Feature','geometry':{'type':'Polygon','coordinates':[[[x0,-30.02],[x1,-30.02],[x1,-29.95],[x0,-29.95],[x0,-30.02]]]},
                'properties':{'ut_id':ut_id,'atividade_id':atividade_id,'operador':operador,'n_salvamentos':3,
                              'ultimo_salvamento':'2026-12-11T13:05:00Z'}}
    # O início da atividade sem a barra de estilos, os atalhos e o painel montado pelo diretor
    # (este controlador não tem o `main.py`): o resto do `loadDockWidget` é o de verdade.
    ctrl.loadShortcuts=lambda:None; ctrl.loadChangeStyleTool=lambda *a:None
    ctrl.guiFactory=SimpleNamespace(makeRemoteProductionToolsDock=lambda controller,sap:QDockWidget())
    ctrl.processingFactoryDsgTools=SimpleNamespace(createProcessing=lambda *a:SimpleNamespace(run=lambda *b:None))
    ativa=c.layers[COBTER]; c.iface.activeLayer.return_value=ativa; c.iface.setActiveLayer.reset_mock()
    def iniciar():
        antes=len(estado.pedidos)
        ctrl.loadDockWidget(c.sap.getActivity()); esperar(100)
        return [p['path'] for p in estado.pedidos[antes:] if p['path'].endswith('/presenca')]

    # A UT que não toca a minha: nada liga.
    estado.presenca={'type':'FeatureCollection','features':[ut(1,minha,'Sd Teste',-51.02,-50.9),ut(3,903,'Cb Lima',-50.5,-50.4)]}
    pedidos=iniciar()
    check('UT viva que não toca a minha: um pedido à presença, nenhuma camada, nenhum aviso',
          pedidos==['/api/versionamento/lote/12/presenca'] and mapa.find_presence_layer() is None and not textos_da_barra(bar),
          (pedidos,textos_da_barra(bar)))
    # Sem a rota: nada na tela, nenhuma caixa.
    estado.presenca=None; n=len(c.log['mensagens'])
    iniciar()
    check('SAP sem a rota de presença: nada na tela e nenhuma caixa',
          mapa.find_presence_layer() is None and not textos_da_barra(bar) and len(c.log['mensagens'])==n,c.log['mensagens'][n:])
    # A vizinha encosta na minha (a borda x = -50.9).
    estado.presenca={'type':'FeatureCollection','features':[ut(1,minha,'Sd Teste',-51.02,-50.9),ut(2,902,'Sd Souza',-50.9,-50.85),
                                                            ut(3,903,'Cb Lima',-50.5,-50.4)]}
    modais=QApplication.activeModalWidget()
    pedidos=iniciar()
    layer=mapa.find_presence_layer()
    operadores=sorted(f['operador'] for f in layer.getFeatures()) if layer else []
    raiz=QgsProject.instance().layerTreeRoot()
    check('UT vizinha viva: a "Presença no lote" carrega sozinha, no alto da árvore, com as UTs do lote',
          pedidos==['/api/versionamento/lote/12/presenca'] and layer is not None and layer.readOnly() and
          operadores==['Cb Lima','Sd Souza','Sd Teste'] and raiz.children()[0].layerId()==layer.id(),(pedidos,operadores))
    check('aviso discreto na barra, sem janela e sem trocar a camada ativa',
          textos_da_barra(bar)==['Sd Souza está editando a UT vizinha.'] and modais is None and QApplication.activeModalWidget() is None and
          c.iface.setActiveLayer.call_count==0,(textos_da_barra(bar),c.iface.setActiveLayer.call_args_list))
    canvas.setExtent(layer.extent()); canvas.refresh(); esperar(200)
    desenhar(canvas); captura(window,'presenca-ao-iniciar-principal.png')


MOTIVOS_DO_COMPLEMENTAR=(
    'overlapping_segment_edits','point_position_conflict','no_common_anchor','unsupported_complementary_geometry',
    'invalid_result_geometry:repeated_vertex','invalid_result_geometry:not_simple','simplicity_budget_exceeded',
    'geometry_type_conflict','ambiguous_orientation','vertex_budget_exceeded','request_budget_exceeded','no_common_ring_anchor',
    'insufficient_orientation_anchors','non_monotone_alignment','repeated_coordinate_ambiguity','ambiguous_hole_pairing',
    'hole_overlap_budget_exceeded','hole_pair_budget_exceeded','invalid_coordinates','invalid_polygon_coordinates',
    'invalid_ring_coordinates','invalid_ring_closure','invalid_ring_area','too_few_vertices','too_few_ring_vertices','empty_ring',
    'empty_polygon','invalid_position','invalid_ordinate','invalid_dimension','mixed_dimension')


def motivos_do_complementar(c):
    """Os motivos do merge complementar (sempre ligado no SAP desde 2026-12-11; os da recusa
    de `merge_geometry` em nucleo/src/geometry.rs e polygon.rs) nunca caem em "Outro conflito"
    e sempre se leem em português, com e sem o `kind`; os quatro que o coordenador da obra
    nomeou têm o texto exato.

    Como reprova o código anterior: `unsupported_complementary_geometry`,
    `invalid_result_geometry:not_simple` e `simplicity_budget_exceeded` saíam com o código
    cru do serviço no texto do conflito."""
    from SAP_Operador.modules.versionamento import painel
    from SAP_Operador.modules.versionamento.conflitos import nucleo
    check=c.check; tipos={}; crus=[]
    for motivo in MOTIVOS_DO_COMPLEMENTAR:
        stem=motivo.split(':',1)[0]
        for kind in (stem,None):
            tipos[(motivo,kind)]=nucleo.reason_kind('$geometry',motivo,kind)
            texto=painel.conflict_text({'field':'$geometry','reason':motivo,'kind':kind})
            if stem in texto or not texto.startswith('Geometria: '): crus.append((motivo,kind,texto))
    outros=[k for k,v in tipos.items() if v=='outro']
    check('nenhum motivo do complementar cai em "Outro conflito", com e sem o kind',not outros,outros)
    check('nenhum texto de conflito com o código cru do serviço',not crus,crus)
    textos={m:painel.conflict_text({'field':'$geometry','reason':m,'kind':m.split(':',1)[0]}) for m in
            ('invalid_result_geometry:repeated_vertex','invalid_result_geometry:not_simple','simplicity_budget_exceeded',
             'unsupported_complementary_geometry')}
    check('os nomeados: "repetiria um vértice", "faria a linha se cruzar", "grande demais para compor sozinho" e a multiparte',
          textos=={'invalid_result_geometry:repeated_vertex':'Geometria: a composição dos trechos repetiria um vértice. Decida pela resolução.',
                   'invalid_result_geometry:not_simple':'Geometria: a composição dos trechos faria a linha se cruzar. Decida pela resolução.',
                   'simplicity_budget_exceeded':('Geometria: as duas edições mudaram a geometria, e a edição é grande demais para compor '
                                                 'sozinho.'),
                   'unsupported_complementary_geometry':('Geometria: as duas edições mudaram a geometria, e a composição por trechos '
                                                         'não se aplica a este tipo (multiparte).')} and
          tipos[('invalid_result_geometry:not_simple','invalid_result_geometry')]=='invalida' and
          tipos[('simplicity_budget_exceeded','simplicity_budget_exceeded')]=='geometria',(textos,))


def revisao_so_nas_etapas_de_revisao(c):
    """A grade de revisão ausente do repositório (sem `aux_grid_revisao_a`) só AVISA na barra
    nas etapas que revisam (Revisão, Correção, Revisão/Correção, Revisão final); na Execução e
    na Integração fica no log, em nível de informação, como o SAP Operador não versionado, que
    sai calado sem a camada. Nas duas, o motivo fica em `reviewGridGap`.

    Como reprova o código anterior: o aviso "Ferramenta de revisão não carregada" ia à barra em
    qualquer etapa, e a Execução (tipo 1) o mostrava."""
    from qgis.core import Qgis,QgsApplication
    check=c.check; ctrl=c.ctrl
    window,bar,canvas=janela_com_barra(c)
    ctrl.sapActivity=c.sap.getActivity()
    sem_grade={**ctrl.sapActivity.getVersioning()}
    sem_grade['datasets']=[d for d in sem_grade.get('datasets') or [] if d.get('nome')!='aux_grid_revisao_a']
    ctrl.sapActivity.getVersioning=lambda:sem_grade
    ctrl.qgis.getLoadedVectorLayers=lambda:[]
    registro=[]
    # O QGIS 4.2.1 emite só o messageReceivedWithFormat (como em prova_qgis).
    mensagens=QgsApplication.messageLog()
    if hasattr(mensagens,'messageReceivedWithFormat'):
        sinal=mensagens.messageReceivedWithFormat; anotar=lambda texto,tag,nivel,fmt:registro.append((tag,nivel,texto))
    else:
        sinal=mensagens.messageReceived; anotar=lambda texto,tag,nivel:registro.append((tag,nivel,texto))
    sinal.connect(anotar)
    resultado={}
    try:
        for tipo in (1,6,2,3,4,5):
            bar.clearWidgets(); registro.clear(); ctrl.reviewGridGap=None
            ctrl.sapActivity.getStepTypeId=lambda tipo=tipo:tipo
            ctrl._loadVersionedReviewTool(); esperar(20)
            aviso=[t for t in textos_da_barra(bar) if 'Ferramenta de revisão não carregada' in t]
            log=[nivel for tag,nivel,texto in registro if 'Ferramenta de revisão não carregada' in texto]
            resultado[tipo]=(len(aviso),log,bool(ctrl.reviewGridGap))
    finally:
        sinal.disconnect(anotar)
    # Na barra, o QgsMessageBar repete a mensagem no log: o aviso aparece lá uma ou duas vezes.
    calado=(0,[Qgis.MessageLevel.Info],True)
    avisa=lambda r:r[0]==1 and r[1] and set(r[1])=={Qgis.MessageLevel.Warning} and r[2]
    check('Execução e Integração sem a grade: nada na barra, só o log em nível de informação',
          resultado[1]==calado and resultado[6]==calado,resultado)
    check('Revisão, Correção, Revisão/Correção e Revisão final sem a grade: o aviso na barra e no log',
          all(avisa(resultado[t]) for t in (2,3,4,5)),resultado)


# Fase 4 (D2 da prova ponta a ponta da MOTOR) ---------------------------------------------

def lado_como_foi_gravado(c):
    """O lado gravado FORA da depreciação (o caso do colapso no `degrees7`; aqui, um MultiPoint numa
    classe Point, sem conflito de linhagem): a sessão traz a minha edição com a geometria COMO FOI GRAVADA (MultiPoint de duas partes numa classe que
    virou Point) e a lista em `geometry_as_recorded` (contrato-sap.md, seção 28). O painel
    desenha e compara sem estourar, marca o lado e explica; "usar este lado" na geometria e a
    minha edição inteira recusam antes de enviar, com a saída; "Editar no mapa" abre uma feição
    por parte, recusa enquanto houver duas e grava o Point que sobra.

    Como reprova a 4.13.0: o painel não dizia nada do lado gravado e mandava a minha edição como
    está (o motor recusava com a frase dele); "Editar no mapa" abria a camada Point VAZIA (a
    camada temporária recusava o MultiPoint em silêncio); e a geometria de duas partes virava,
    em silêncio, a primeira parte (`convertToSingleType`)."""
    from SAP_Operador.modules.versionamento.conflitos import dialogo
    check=c.check; estado=c.estado
    fid=novo_id()
    def ponto(descricao,geometry):
        return {'id':fid,'properties':{'descricao':descricao,'subfase_id':7,'situacao_correcao':None,'justificativa':None},
                'geometry':geometry}
    gravada={'type':'MultiPoint','coordinates':[[-50.99,-29.995],[-50.98,-29.99]]}
    item={'dataset':'aux_revisao_p','feature_id':fid,'status':'conflict',
          'conflicts':[{'field':'descricao','reason':'concurrent_update:descricao','kind':'concurrent_update'}],
          'base':ponto('ponto',{'type':'Point','coordinates':[-50.99,-29.995]}),
          'ours':ponto('ponto do lote',{'type':'Point','coordinates':[-50.99,-29.995]}),
          'theirs':ponto('ponto da atividade',copy.deepcopy(gravada)),'result':None,
          'geometry_as_recorded':['theirs'],'ours_meta':dict(OUTRO_META)}
    visto={}
    try:
        dialog=abrir(c,[item]); dialog.open(); esperar(100)
        visto['abriu']=dialog.shown is not None
    except Exception as error:
        check('o painel abre o item com o lado de outro tipo geométrico sem estourar',False,repr(error)); return
    check('o painel abre o item com o lado de outro tipo geométrico sem estourar',visto['abriu'])
    texto=dialog.reasons.text()
    check('o lado gravado aparece marcado e explicado, com a saída',
          'aparece como foi gravada' in texto and 'minha edição' in texto and 'Editar no mapa' in texto,texto)
    linha=dialog.rows.index('$geometry'); celula=dialog.fields.item(linha,dialogo.SIDE_COLUMNS['mine'])
    check('a célula da geometria da minha edição diz que está como foi gravada',
          celula is not None and celula.text().endswith(getattr(dialogo,'RECORDED_CELL','(como foi gravada; não cabe na classe)')),
          celula.text() if celula is not None else None)
    try:
        dialog.set_choice('$geometry','mine'); recusou=None
    except ValueError as error:
        recusou=str(error)
    check('"usar este lado" na geometria gravada recusa, com a saída',recusou is not None and 'Editar no mapa' in recusou,recusou)
    antes=len(resolves(c))
    try:
        dialog.decide('mine',reason='minha edição conferida',ask=False); recusa_inteira=None
    except Exception as error:
        recusa_inteira=str(error)
    check('a minha edição inteira recusa antes de enviar, com a saída',
          recusa_inteira is not None and 'Editar no mapa' in recusa_inteira and len(resolves(c))==antes,(recusa_inteira,len(resolves(c))-antes))
    # A origem da geometria no resultado é a minha edição (a gravada), como a escolha padrão do
    # campo que só eu mudei: "Editar no mapa" parte dela.
    dialog.sources['$geometry']='mine'
    edit=dialog.edit_on_map(); layer=edit.layer
    feicoes=[f.id() for f in layer.getFeatures()]
    check('"Editar no mapa" da geometria gravada abre uma feição por parte na camada do tipo da classe',len(feicoes)==2,len(feicoes))
    edit.finish(True)
    check('"Usar esta geometria" com duas partes recusa (a classe aceita uma parte só) e nada vira resultado',
          'uma parte só' in dialog.notice.text() and dialog.sources.get('$geometry')!='edit',dialog.notice.text())
    edit=dialog.edit_on_map(); layer=edit.layer
    sobra=[f.id() for f in layer.getFeatures()]
    for fid_parte in sobra[1:]: layer.deleteFeature(fid_parte)
    edit.finish(True)
    dialog.reason.setText(dialog.reason.text()+'ponto conferido na imagem'); enviados=len(resolves(c)); dialog.guard(dialog.record)
    decisao=estado.decisoes[-1] if len(resolves(c))>enviados else {}
    geometria=(decisao.get('result') or {}).get('geometry') or {}
    check('o resultado com a geometria corrigida (Point) grava',geometria.get('type')=='Point',(geometria,dialog.notice.text()))
    dialog.reject()


def lado_gravado_na_depreciacao(c):
    """O caso provado ponta a ponta: a feição editada e não integrada que a revisão cortou por
    partes chega como `deprecate_update` (a raiz a depreciou, o clone a editou), com a minha edição
    como foi gravada em `geometry_as_recorded`. O painel mostra a geometria gravada (célula e
    prévia), para o operador ver o que refazer, e diz a saída da depreciação ("Aceitar a
    depreciação" e refazer nas sucessoras), sem mandar a "Editar no mapa", que fica desligado.
    No conflito de depreciação sem `only_absent` (afins), o motor recusa 409 com a frase de
    `lineage_ops.resolution_refusal` toda resolução que mantém a feição, mesmo com a geometria
    corrigida; a feição ausente grava.

    Como reprova o código anterior: a explicação mandava "Editar no mapa" (a saída que o motor
    recusa na depreciação), e a célula dizia "não cabe na classe", sem a saída da depreciação."""
    from SAP_Operador.modules.versionamento.conflitos import dialogo
    check=c.check; estado=c.estado
    gravada={'type':'MultiPoint','coordinates':[[-50.99,-29.995],[-50.98,-29.99]]}
    def item_dep(only_absent):
        fid=novo_id()
        def ponto(descricao,geometry):
            return {'id':fid,'properties':{'descricao':descricao,'subfase_id':7,'situacao_correcao':None,'justificativa':None},
                    'geometry':geometry}
        item={'dataset':'aux_revisao_p','feature_id':fid,'status':'conflict',
              'conflicts':[{'field':'$feature','reason':'deprecate_update','kind':'deprecate_update',
                            'message':'A feição foi depreciada no lote.'}],
              'base':ponto('ponto',{'type':'Point','coordinates':[-50.99,-29.995]}),'ours':None,
              'theirs':ponto('ponto da atividade',copy.deepcopy(gravada)),'result':None,
              'geometry_as_recorded':['theirs'],'ours_meta':dict(OUTRO_META)}
        if only_absent: item['only_absent']=True
        return item
    dep=item_dep(True); afim=item_dep(False)
    dialog=abrir(c,[dep,afim]); dialog.open(); esperar(100)
    dialog.select_item(dep['dataset'],dep['feature_id']); esperar(50)
    texto=dialog.reasons.text()
    check('na depreciação, a explicação diz a saída da depreciação e não manda a "Editar no mapa"',
          'depreciou a feição' in texto and 'Aceitar a depreciação' in texto and 'Editar no mapa' not in texto,texto)
    linha=dialog.rows.index('$geometry'); celula=dialog.fields.item(linha,dialogo.SIDE_COLUMNS['mine'])
    sufixo=getattr(dialogo,'RECORDED_CELL_DEPRECATION','(como foi gravada; a depreciação a descarta: refaça nas sucessoras)')
    check('a célula mostra a geometria gravada e a saída da depreciação',
          celula is not None and celula.text().endswith(sufixo) and not celula.text().startswith('(feição ausente)'),
          celula.text() if celula is not None else None)
    banda=dialog.preview.view.bands.get('mine') if getattr(dialog.preview,'view',None) is not None else None
    desenhada=banda.asGeometry() if banda is not None else None
    check('a prévia desenha a geometria gravada (as duas partes), para o operador ver o que refazer',
          desenhada is not None and not desenhada.isEmpty() and len(list(desenhada.vertices()))==2,
          None if desenhada is None else desenhada.asWkt(6))
    check('"Editar no mapa" fica desligado e "Aceitar a depreciação" à mostra',
          not dialog.editMap.isEnabled() and dialog.deprecation.isVisibleTo(dialog),
          (dialog.editMap.isEnabled(),dialog.deprecation.isVisibleTo(dialog)))
    # O afim sem `only_absent`: o motor recusa manter a feição, mesmo com a geometria corrigida.
    corrigida=copy.deepcopy(afim['theirs']); corrigida['geometry']={'type':'Point','coordinates':[-50.99,-29.995]}
    antes=len(estado.resolucoes_recusadas)
    try:
        dialog.resolver.resolve(afim,'edit','geometria corrigida',edited=corrigida); recusa=None
    except Exception as error:
        recusa=str(error)
    check('depreciação: a resolução que mantém a feição com a geometria corrigida volta com a recusa do motor e a saída',
          recusa is not None and 'Aceite a depreciação' in recusa and len(estado.resolucoes_recusadas)==antes+1,recusa)
    enviados=len(resolves(c))
    dialog.select_item(dep['dataset'],dep['feature_id']); esperar(50)
    dialog.guard(lambda:dialog.decide('absent',reason='depreciação aceita; refaço nas sucessoras',ask=False))
    decisao=estado.decisoes[-1] if len(resolves(c))>enviados else {}
    check('"Aceitar a depreciação" grava a feição ausente',
          decisao.get('delete') is True and decisao.get('result') is None,(decisao,dialog.notice.text()))
    dialog.reject()
