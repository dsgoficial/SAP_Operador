"""Prova SEM QGIS da revisão do modelo nos plugins (SAP Operador 4.10.0, obra "o motor de
versionamento versiona o modelo", fase 1, 2026-12-12).

Roda com o Python do sistema (3.12), sem QGIS e sem rede fora do loopback:

    python -X utf8 tests/versionamento/prova_modelo.py [<saida.json>] [--provar] [<pasta-mãe de um SAP_Operador>]

O que prova, cada grupo com o estado anterior que reprova:

- `frases` (`evolucao.py`, puro): o rótulo "r<N>, <EDGV>", as três linhas do painel
  (clone, lote e base) com o selo ATRASADO SÓ no repositório atrás do pai e a frase do
  que fazer (o Atualizar e o Finalizar sobem a atividade; o lote, o gerente), a linha da
  integração, a subida "de r<N> para r<M>" com o resumo das mudanças por tipo, lida de
  `dados.modelo` e de `dados.versionamento.modelo`, cada recusa da seção 3.4 do contrato
  e as do SAP em frase própria com o código (também a do serviço dentro do 409
  `recusa_versionamento`), as perdas do 409 `modelo_com_perda`, o motivo do aceite
  com o piso de 10 caracteres depois de aparar, a coluna "Modelo" e o que fazer do
  Gerente, a tarefa da atualização na forma do acompanhamento, a última publicação em
  horário de Brasília e a devolução de campo com o lote à frente.
- `kinds`: a tabela `MUDANCAS` tem EXATAMENTE os `kind` que o motor emite, lidos do
  código (`versionamento/backend/sync/src/evolution.rs` do worktree do SAP 3.0, ou
  SAP_MOTOR_EVOLUTION_RS), e o tipo desconhecido sai com o nome cru. Sem o arquivo, a
  checagem sai marcada NÃO CONFERIDO.
- `arquivo`: a revisão do GeoPackage de campo (a última linha de `dsg_model_revisions`;
  sem a tabela, r1 implícita com o rótulo do `dsg_model`) e o aviso de que o clone do
  servidor sobe só na finalização, depois da devolução.
- `servico` (contra o servidor falso em loopback, pelo `client.Client` do plugin): a
  leitura das três revisões (status pelo repasse, base pela rota do SAP), o serviço e
  o SAP anteriores sem exceção (revisão "não informada" e aviso), a recusa do serviço
  no `atualizar` traduzida, o 409 `modelo_com_perda` com a lista e o pedido repetido
  com `aceitar_perda`, e o `model.Models` lembrando o digest e a revisão POR
  REPOSITÓRIO (o clone atrás do pai tem documento próprio).

Reprova a 4.9.0: sem `evolucao.py` (nenhuma revisão na tela, nenhuma recusa do modelo
traduzida) e o `Models` com um digest só para a família.

`--provar` degrada a saída real (troca, uma por vez, uma função provada por uma versão
errada plausível) e exige que cada degradação reprove pelo menos uma checagem.
"""
import importlib.util
import json
import os
import re
import sqlite3
import sys
import tempfile
import traceback
from pathlib import Path

HERE=Path(__file__).resolve().parent
ARGS=[a for a in sys.argv[1:] if not a.startswith('--')]
PROVAR='--provar' in sys.argv
OUTPUT=Path(ARGS[0]) if ARGS else None
PLUGIN=(Path(ARGS[1]).resolve()/'SAP_Operador') if len(ARGS)>1 else HERE.parents[1]
PACKAGE=PLUGIN/'modules'/'versionamento'

# Os códigos da seção 3.4 do contrato da obra (recusas do motor) e os do SAP (seção 6.3).
CODIGOS_MOTOR=('model_behind','model_ahead','model_chain_diverged','script_missing','script_extra','script_mismatch',
               'script_invalid','label_reused','phase_unsupported','model_loss_unaccepted','open_session','field_out',
               'srid_change_refused','rules_out_of_model')
CODIGOS_SAP=('modelo_atrasado','modelo_com_perda','modelo_divergente')
# Os `kind` que o motor emite, lidos do CÓDIGO (não do contrato): `evolution.rs` do
# serviço, no worktree do SAP 3.0 ao lado dos plugins (ou em SAP_MOTOR_EVOLUTION_RS).
EVOLUTION_RS=Path(os.environ.get('SAP_MOTOR_EVOLUTION_RS') or
                  PLUGIN.parent/'controle_acervo-qualidade'/'versionamento'/'backend'/'sync'/'src'/'evolution.rs')
# A tabela da 4.10.0 antes da conferência contra o motor (deduzida do contrato): a
# degradação que o censo do motor tem de reprovar.
KINDS_DE_ANTES=('value_added','label_changed','domain_added','allowed_widened','max_length_widened','range_widened',
                'default_changed','domain_unused','field_added','class_added','value_retired','allowed_narrowed',
                'field_removed','field_required','domain_swapped','kind_changed','class_retired','class_renamed',
                'geometry_changed')


def kinds_do_motor(caminho):
    """(kinds, soltos) do `evolution.rs`: os literais que entram no `kind` de `Change`
    (`change`, `f`, `class`, `value`, `field`, `field_change` e os dois `if` que escolhem o
    `kind`), e os literais snake_case com sublinhado fora desses lugares, fora das chaves
    do JSON (`.int("from_rev", ...)`) e das comparações (`kind == "..."`): uma forma nova de
    emitir aparece em `soltos` e reprova, em vez de passar por omissão."""
    texto=re.sub(r'//[^\n]*','',caminho.read_text(encoding='utf-8'))
    nome=r'"([a-z][a-z0-9_]*)"'
    kinds=set(re.findall(r'\b(?:change|f|class|value|field|field_change)\(\s*'+nome,texto))
    for a,b in re.findall(r'let\s+kind\s*=\s*if\b[^{]*\{\s*'+nome+r'\s*\}\s*else\s*\{\s*'+nome+r'\s*\}',texto):
        kinds|={a,b}
    for a,b in re.findall(r'let\s*\(\s*kind\s*,\s*phase\s*\)\s*=\s*if\b[^{]*\{\s*\(\s*'+nome+r'\s*,\s*\d+\s*\)\s*\}'
                          r'\s*else\s*\{\s*\(\s*'+nome+r'\s*,\s*\d+\s*\)\s*\}',texto):
        kinds|={a,b}
    chaves=set(re.findall(r'\.\w+\(\s*'+nome,texto))|set(re.findall(r'==\s*'+nome,texto))
    soltos={n for n in re.findall(nome,texto) if '_' in n}-kinds-chaves
    # Os outros crates chamam `evolution::change("...")` (o `migration_script` do
    # `service/src/model_ops.rs`): a pasta `backend` inteira, só nessa forma.
    backend=caminho.parents[2]
    if backend.name=='backend':
        for outro in backend.glob('*/src/**/*.rs'):
            if outro.resolve()==caminho.resolve(): continue
            kinds|=set(re.findall(r'evolution::change\(\s*'+nome,re.sub(r'//[^\n]*','',outro.read_text(encoding='utf-8'))))
    return kinds,soltos


def carregar():
    """O pacote `versionamento` pelo caminho do arquivo, sem o QGIS, com os imports relativos."""
    for name in [n for n in sys.modules if n=='vm' or n.startswith('vm.')]: del sys.modules[name]
    spec=importlib.util.spec_from_file_location('vm',PACKAGE/'__init__.py',submodule_search_locations=[str(PACKAGE)])
    module=importlib.util.module_from_spec(spec); sys.modules['vm']=module; spec.loader.exec_module(module)
    import importlib as il
    return {name:il.import_module('vm.'+name) for name in ('evolucao','client','model')}


RESULTS=[]


def check(name,ok,detail=None):
    RESULTS.append({'check':name,'ok':bool(ok),'detail':None if ok else detail})
    return bool(ok)


def rev(n,rotulo=None):
    return {'rev':n,'rotulo':rotulo,'digest':None}


ROTULO1='EDGV Topo 2.0 0.20.0'; ROTULO2='EDGV Topo 2.0 0.21.0'


def provar_frases(E):
    check('rótulo da revisão: "r<N>, <EDGV>", só o número sem rótulo, e "não informada" sem número',
          E.rotulo(3,ROTULO1)=='r3, '+ROTULO1 and E.rotulo(3)=='r3' and E.rotulo(None)=='não informada' and
          E.rotulo(0,'x')=='não informada' and E.rotulo(True)=='não informada',(E.rotulo(3,ROTULO1),E.rotulo(True)))
    # O painel: a atividade atrás do lote, o lote em dia com a base.
    info={'papel':'atividade','clone':rev(1,ROTULO1),'lote':rev(2,ROTULO2),'base':rev(2,ROTULO2),'avisos':[]}
    linhas=E.linhas_painel(info)
    check('painel: três linhas, clone ATRASADO com o que fazer, lote e base sem selo',
          len(linhas)==3 and linhas[0][1] is True and linhas[1][1] is False and linhas[2][1] is False and
          linhas[0][0].startswith('Modelo do clone da atividade: r1, '+ROTULO1) and 'ATRASADO: o lote está em r2' in linhas[0][0] and
          'O Atualizar traz o modelo novo' in linhas[0][0] and 'Finalizar' in linhas[0][0] and
          linhas[1][0]=='Modelo do lote: r2, '+ROTULO2 and linhas[2][0]=='Modelo da base: r2, '+ROTULO2,linhas)
    # O lote atrás da base: o selo vai no lote, e quem age é o gerente.
    info={'papel':'atividade','clone':rev(1),'lote':rev(1),'base':rev(2),'avisos':[]}
    linhas=E.linhas_painel(info)
    check('painel: lote atrás da base leva o selo e a ordem do gerente; o clone em dia com o lote não leva',
          [a for _,a in linhas]==[False,True,False] and 'ATRASADO: a base está em r2' in linhas[1][0] and
          'gerente' in linhas[1][0] and 'ATRASADO' not in linhas[0][0],linhas)
    # P7 (chefe, 2026-12-12): o atraso é só do lote. A atividade em dia com o lote atrasado diz
    # "em dia" com a nota, e o alerta da tela (a cor) não acende.
    check('P7: atividade em dia com o lote, lote atrás da base: nota discreta, sem selo e sem alerta na tela',
          linhas[0][0]=='Modelo do clone da atividade: r1 · em dia com o lote; o lote está atrás da base; o gerente atualiza o lote.'
          and not E.clone_atrasado(info) and E.algum_atrasado(info),linhas[0][0])
    check('P7 na coluna do Gerente: a atividade em dia com o lote atrasado diz "em dia", sem selo; atrás do próprio lote, o selo',
          E.coluna_modelo({'papel':'atividade','modelo_rev':1,'pai_modelo_rev':1},
                          {'papel':'lote','modelo_rev':1,'pai_modelo_rev':2,'modelo_atrasado':True})==
          'r1, em dia com o lote (lote atrás da base)' and
          E.nota_do_lote({'papel':'atividade','modelo_rev':1,'pai_modelo_rev':1},
                         {'papel':'lote','modelo_rev':1,'pai_modelo_rev':2})=='O lote está atrás da base; o gerente atualiza o lote.' and
          not E.linha_atrasada({'papel':'atividade','modelo_rev':1,'pai_modelo_rev':1}) and
          E.coluna_modelo({'papel':'atividade','modelo_rev':1,'pai_modelo_rev':2},
                          {'papel':'lote','modelo_rev':2,'pai_modelo_rev':3})=='r1, atrasado: pai em r2' and
          E.nota_do_lote({'papel':'atividade','modelo_rev':2,'pai_modelo_rev':2},{'papel':'lote','modelo_rev':2,'pai_modelo_rev':2})=='' and
          E.coluna_modelo({'papel':'lote','modelo_rev':1,'pai_modelo_rev':2})=='r1, atrasado: pai em r2',
          E.coluna_modelo({'papel':'atividade','modelo_rev':1,'pai_modelo_rev':1},{'papel':'lote','modelo_rev':1,'pai_modelo_rev':2}))
    integ_atras={'papel':'integracao','clone':rev(1),'lote':None,'base':rev(2),'avisos':[]}
    check('P7: na integração o clone É o lote, e o lote atrás da base acende o alerta',
          E.clone_atrasado(integ_atras) and E.clone_atrasado({'papel':'atividade','clone':rev(1),'lote':rev(2),'base':rev(2)}),
          E.linhas_painel(integ_atras))
    em_dia={'papel':'atividade','clone':rev(2),'lote':rev(2),'base':rev(2),'avisos':[]}
    check('painel em dia: nenhum selo, nenhuma frase de o que fazer',
          not E.algum_atrasado(em_dia) and 'ATRASADO' not in E.texto_painel(em_dia) and 'gerente' not in E.texto_painel(em_dia),
          E.texto_painel(em_dia))
    # O clone à frente do pai (não deveria acontecer; o motor recusa `model_ahead`) não é atrasado.
    frente={'papel':'atividade','clone':rev(3),'lote':rev(2),'base':rev(2),'avisos':[]}
    check('clone à frente do pai: sem selo de atrasado, no painel e na coluna do Gerente',
          not E.algum_atrasado(frente) and E.coluna_modelo({'modelo_rev':3,'pai_modelo_rev':2})=='r3' and
          not E.linha_atrasada({'modelo_rev':3,'pai_modelo_rev':2}),E.texto_painel(frente))
    integ={'papel':'integracao','clone':rev(1),'lote':None,'base':rev(2),'avisos':[]}
    linhas=E.linhas_painel(integ)
    check('painel da integração: o lote (clone da integração) atrás da base, com o Finalizar recusando até o gerente agir',
          len(linhas)==2 and linhas[0][1] is True and linhas[0][0].startswith('Modelo do lote (o clone desta integração): r1') and
          'Finalizar' in linhas[0][0] and 'gerente' in linhas[0][0] and linhas[1][0]=='Modelo da base: r2',linhas)
    sem={'papel':'atividade','clone':rev(None),'lote':rev(None),'base':rev(None),'avisos':['Revisão da base não lida.']}
    check('painel sem número: "não informada" e o aviso, sem selo',
          E.texto_painel(sem).count('não informada')==3 and 'Revisão da base não lida.' in E.texto_painel(sem) and
          not E.algum_atrasado(sem),E.texto_painel(sem))
    # A subida.
    mudancas=[{'kind':'value_added'},{'kind':'value_added'},{'kind':'label_changed'},{'kind':'tipo_novo'}]
    check('resumo das mudanças por tipo, no singular e no plural, e o tipo desconhecido com o nome cru',
          E.resumo_mudancas(mudancas)=='2 valores novos de domínio, 1 rótulo de valor trocado e 1 mudança de tipo não traduzido ("tipo_novo")' and
          E.resumo_mudancas([{'kind':'x_novo'},{'kind':'x_novo'}])=='2 mudanças de tipo não traduzido ("x_novo")' and
          E.resumo_mudancas([{'kind':'value_added'}])=='1 valor novo de domínio' and E.resumo_mudancas([])=='',
          E.resumo_mudancas(mudancas))
    relatorio={'from_rev':1,'to_rev':2,'changes':mudancas[:3],'losses':{'total':0}}
    frase=E.frase_subida(1,2,ROTULO2,relatorio)
    check('frase da subida: de qual revisão para qual, com o rótulo e o resumo',
          frase=='O modelo do clone da atividade subiu de r1 para r2 ('+ROTULO2+'): 2 valores novos de domínio e 1 rótulo de valor trocado.',
          frase)
    check('sem subida, sem frase (mesma revisão ou números ausentes)',
          E.frase_subida(2,2)=='' and E.frase_subida(None,2)=='' and E.frase_subida(3,2)=='')
    topo={'modelo':{'de':1,'para':2,'rotulo':ROTULO2,'relatorio':relatorio}}
    fin={'versionamento':{'repositorio_id':'x','modelo':{'de':1,'para':2,'relatorio':relatorio}}}
    nomes_motor={'modelo':{'relatorio':{'from_rev':2,'to_rev':3}}}
    check('subida lida de dados.modelo, de dados.versionamento.modelo (finaliza) e dos nomes do relatório do motor',
          E.modelo_da_resposta(topo)['para']==2 and E.modelo_da_resposta(fin)['de']==1 and
          (E.modelo_da_resposta(nomes_motor) or {}).get('para')==3 and E.modelo_da_resposta({})is None,
          (E.modelo_da_resposta(fin),E.modelo_da_resposta(nomes_motor)))
    check('frase pela resposta; sem dados.modelo, pelas revisões lidas antes e depois',
          'de r1 para r2' in E.frase_da_resposta(topo,quando='antes de integrar') and 'antes de integrar' in E.frase_da_resposta(topo,quando='antes de integrar') and
          E.frase_da_resposta({},rev(1),rev(2,ROTULO2))=='O modelo do clone da atividade subiu de r1 para r2 ('+ROTULO2+').',
          E.frase_da_resposta({},rev(1),rev(2,ROTULO2)))
    # As recusas.
    faltam=[c for c in CODIGOS_MOTOR+CODIGOS_SAP if not (E.frase_da_recusa(c) or '').endswith('['+c+']')]
    check('toda recusa da seção 3.4 e do SAP tem frase própria, com o código entre colchetes',not faltam,faltam)
    cruas=[c for c in CODIGOS_MOTOR+CODIGOS_SAP if len((E.frase_da_recusa(c) or '').split())<12]
    check('as frases dizem o que houve e o que fazer (não repetem o código cru)',not cruas,cruas)
    check('frase das três pedidas pelo chefe: o que fazer em cada uma',
          'Atualizar' in E.frase_da_recusa('model_behind') and 'gerente' in E.frase_da_recusa('model_behind') and
          'sessão s-1' in E.frase_da_recusa('open_session',None,{'sessions':['s-1']}) and
          'finalização' in E.frase_da_recusa('field_out') and 'devolução' in E.frase_da_recusa('field_out') and
          '2 valores novos de domínio' in E.frase_da_recusa('phase_unsupported',None,{'changes':mudancas[:2]}),
          E.frase_da_recusa('open_session',None,{'sessions':['s-1']}))
    # O detalhe do motor no `result` da tarefa (Desvios da MOTOR): as sessões como objetos,
    # a fase e as mudanças, o rótulo repetido e as revisões; solto em `dados` (o 409 do SAP)
    # ou inteiro em `detalhe` (a linha de `atualizacao_modelo` no Gerente).
    sessao={'id':'s-1','mode':'pull','source_id':'lote-10','target_id':'atividade-90'}
    aberta=E.frase_da_recusa('open_session','O clone tem sessão preparada com decisão (open_session)',{'sessions':[sessao]})
    check('detalhe do motor: a sessão como objeto, com o modo e o par, e sem a mensagem repetida',
          'sessão s-1 (atualização com o pai, de lote-10 para atividade-90)' in aberta and 'Mensagem do serviço' not in aberta and
          'sessões s-1 (integração no pai, de atividade-90 para lote-10); s-2' in
          E.frase_da_recusa('open_session',None,{'sessions':[dict(sessao,mode='merge',source_id='atividade-90',target_id='lote-10'),'s-2']}),
          aberta)
    fase=E.frase_da_recusa('phase_unsupported',None,{'detalhe':{'phase':3,'changes':[{'kind':'migration_script'},{'kind':'model_revision'}]}})
    check('detalhe do motor: a fase e as mudanças com nome de gente, lidas de dados.detalhe',
          '(fase 3: 1 roteiro de migração e 1 revisão do modelo que muda os dados)' in fase and
          'não traduzido' not in fase,fase)
    check('detalhe do motor: o rótulo repetido e as revisões de model_behind',
          '("EDGV Topo 2.0 0.21.0", o da r2)' in E.frase_da_recusa('label_reused',None,{'label':ROTULO2,'model_rev':2}) and
          '(r1, e o pai em r2)' in E.frase_da_recusa('model_behind',None,{'model_rev':1,'parent_model_rev':2}),
          E.frase_da_recusa('label_reused',None,{'label':ROTULO2,'model_rev':2}))
    vazias=[E.frase_da_recusa(c,'O motor recusou: motivo do motor ('+c+')',d) for c,d in
            (('open_session',{'sessions':[]}),('phase_unsupported',{'phase':3,'changes':[]}),('label_reused',None),('model_behind',{}))]
    check('sem detalhe (ausente ou vazio): a frase de gente seguida da mensagem do motor, sem o código do fim e sem lista vazia',
          all('Mensagem do serviço: O motor recusou: motivo do motor.' in v and '()' not in v and 'sessão )' not in v and
              '(fase 3: )' not in v for v in vazias),vazias)
    traduzida=E.frase_da_recusa('open_session',None,{})
    check('a mensagem já traduzida (com o [código]) não volta como mensagem do serviço',
          'Mensagem do serviço' not in E.frase_da_recusa('open_session',traduzida,{}) and
          'Mensagem do serviço' not in E.frase_da_recusa('open_session','',{}),E.frase_da_recusa('open_session',traduzida,{}))
    check('código desconhecido não tem frase: fica a do servidor',E.frase_da_recusa('outro') is None and
          E.traduzir('outro','frase do servidor')=='frase do servidor')
    class Erro(Exception):
        def __init__(self,codigo,dados):
            super().__init__('frase do servidor'); self.codigo=codigo; self.dados=dados
    codigo,dados=E.codigo_e_dados(Erro('recusa_versionamento',{'codigo_servico':'open_session','sessions':['s-9']}))
    check('o 409 recusa_versionamento vale pelo código do serviço em dados.codigo_servico',
          codigo=='open_session' and E.frase_do_erro(Erro('recusa_versionamento',{'codigo_servico':'open_session'})).endswith('[open_session]') and
          E.traduzir('recusa_versionamento','x',{'codigo_servico':'field_out'}).endswith('[field_out]'),codigo)
    perdas,total,atualizacao=E.perdas_da_recusa({'atualizacao_id':7,'total':3,'perdas':[
        {'class':'c','dsg_id':'g','step':1,'field':'f','before':'"a"','after':None,'unintegrated':True}]})
    linha=E.linha_perda(perdas[0])
    check('perdas do 409 modelo_com_perda: a linha do motor lida, o total do SAP mantido e a edição não integrada dita',
          total==3 and atualizacao==7 and linha==('c','g','f','a','(sem valor)','não integrada') and
          'A lista mostra 1 de 3' in E.texto_perdas(total,len(perdas)),(linha,total))
    # A forma do SAP 3.63.0 (`modelo.recusaComPerda`): a contagem por classe, sem as linhas.
    perdas,total,_=E.perdas_da_recusa({'atualizacao_id':8,'total':5,'perdas':[{'classe':'a','total':3},{'classe':'b','total':1}]})
    check('perdas por classe (forma do SAP 3.63.0): a contagem na linha, sem "veio do pai" nem "mostra N de M"',
          [E.linha_perda(p) for p in perdas]==[('a','','','','','3 valores perdidos na classe'),('b','','','','','1 valor perdido na classe')] and
          total==5 and 'por classe' in E.texto_perdas(total,len(perdas),por_classe=True) and
          'mostra' not in E.texto_perdas(total,len(perdas),por_classe=True),[E.linha_perda(p) for p in perdas])
    try: E.corpo_aceite('  123456789  '); curto=False
    except ValueError: curto=True
    check('motivo do aceite: piso de 10 caracteres depois de aparar, e o corpo com o motivo aparado',
          curto and E.corpo_aceite('  1234567890 ')=={'motivo':'1234567890'} and
          E.com_aceite({'a':1},' motivo bem dito ')=={'a':1,'aceitar_perda':{'motivo':'motivo bem dito'}} and
          E.com_aceite({},None)=={},curto)
    # O Gerente.
    check('coluna Modelo: "r<N>", e o atrasado "r<N>, atrasado: pai em r<M>"; sem número, "não informada"',
          E.coluna_modelo({'modelo_rev':2,'pai_modelo_rev':2})=='r2' and
          E.coluna_modelo({'modelo_rev':1,'pai_modelo_rev':2,'modelo_atrasado':True})=='r1, atrasado: pai em r2' and
          E.coluna_modelo({'modelo_rev':1,'pai_modelo_rev':3})=='r1, atrasado: pai em r3' and
          E.coluna_modelo({})=='não informada',E.coluna_modelo({'modelo_rev':1,'pai_modelo_rev':2,'modelo_atrasado':True}))
    check('o que fazer: a frase do SAP quando vem; senão o lote pelo gerente, a atividade sozinha, o campo na finalização',
          E.o_que_fazer({'o_que_fazer':'Frase do SAP.','modelo_atrasado':True})=='Frase do SAP.' and
          'gerente' in E.o_que_fazer({'papel':'lote','modelo_rev':1,'pai_modelo_rev':2}) and
          'Atualizar ou Finalizar' in E.o_que_fazer({'papel':'atividade','modelo_rev':1,'pai_modelo_rev':2}) and
          'finalização' in E.o_que_fazer({'papel':'atividade','em_campo':True,'modelo_atrasado':True}) and
          E.o_que_fazer({'papel':'lote','modelo_rev':2,'pai_modelo_rev':2})=='')
    estados={e:E.job_da_atualizacao({'id':5,'estado':e})['state'] for e in ('andamento','simulada','atualizado','recusada','falhou')}
    check('a atualização na forma da tarefa do serviço: andamento corre, simulada e atualizado terminam bem, recusada e falhou mal',
          estados=={'andamento':'running','simulada':'succeeded','atualizado':'succeeded','recusada':'failed','falhou':'failed'},estados)
    texto=E.texto_publicacao({'base':{'modelo_rev':2,'rotulo':ROTULO2},'publicacoes':[
        {'id':1,'rotulo_para':ROTULO1,'estado':'publicada','modelo_rev_para':1,'pedida_em':'2026-12-01T12:00:00Z'},
        {'id':2,'rotulo_para':ROTULO2,'estado':'publicada','modelo_rev_para':2,'pedida_em':'2026-12-12T13:30:00Z'}]})
    check('última publicação: a mais nova, com o estado, a revisão e a hora de Brasília; publicar fica na web',
          texto.startswith('Base em r2, '+ROTULO2+'.') and 'Última publicação: '+ROTULO2+' (publicada, r2), pedida em 12/12/2026 10:30.' in texto and
          'SAP web' in texto,texto)
    check('devolução com o lote à frente: o clone do servidor se atualiza na finalização',
          'se atualiza na finalização' in E.texto_campo_devolvido(rev(1),{'rev_arquivo':1,'rev_lote':2,'atrasado':True}) and
          E.texto_campo_devolvido(rev(2),{'rev_arquivo':2,'rev_lote':2,'atrasado':False})=='O arquivo voltou na revisão r2 do modelo, a mesma do lote.' and
          'finalização' in E.texto_campo_devolvido(rev(1),{'rev_lote':3}),
          E.texto_campo_devolvido(rev(1),{'rev_arquivo':1,'rev_lote':2,'atrasado':True}))


def gpkg(pasta,nome,revisoes=None,modelo=True):
    caminho=str(Path(pasta)/nome)
    db=sqlite3.connect(caminho)
    db.execute('CREATE TABLE dsg_model (k INTEGER PRIMARY KEY, digest TEXT, document TEXT)')
    if modelo: db.execute('INSERT INTO dsg_model VALUES (1,?,?)',('d'*64,json.dumps({'name':'EDGV Topo 2.0','version':'0.20.0'})))
    if revisoes is not None:
        db.execute('CREATE TABLE dsg_model_revisions (model_rev INTEGER PRIMARY KEY, digest TEXT, parent_digest TEXT, '
                   'label TEXT, document TEXT, script TEXT, created_at TEXT, created_by TEXT)')
        for numero,rotulo in revisoes:
            db.execute('INSERT INTO dsg_model_revisions (model_rev,digest,label) VALUES (?,?,?)',(numero,str(numero)*64,rotulo))
    db.commit(); db.close()
    return caminho


def provar_kinds(E):
    """A tabela `MUDANCAS` contra os `kind` que o motor emite, lidos do código."""
    if not EVOLUTION_RS.is_file():
        check('censo dos kind do motor: NÃO CONFERIDO, evolution.rs ausente ('+EVOLUTION_RS.name+')',True)
        return
    kinds,soltos=kinds_do_motor(EVOLUTION_RS)
    check('censo dos kind do motor: a leitura do evolution.rs acha os kind e nenhum literal fica solto',
          len(kinds)>=30 and 'value_added' in kinds and not soltos,(len(kinds),sorted(soltos)))
    check('censo dos kind do motor: a tabela tem EXATAMENTE os kind que o motor emite',
          set(E.MUDANCAS)==kinds,{'faltam':sorted(kinds-set(E.MUDANCAS)),'sobram':sorted(set(E.MUDANCAS)-kinds)})
    check('censo dos kind do motor: cada kind tem singular e plural, e o resumo nunca cai no genérico',
          all(isinstance(v,tuple) and len(v)==2 and all(v) for v in E.MUDANCAS.values()) and
          not any('não traduzido' in E.resumo_mudancas([{'kind':k}]) for k in kinds),
          [k for k in kinds if 'não traduzido' in E.resumo_mudancas([{'kind':k}])])


def provar_arquivo(E,pasta):
    # A ordem de inserção ao contrário: vale o maior número, nunca a última linha gravada.
    caminho=gpkg(pasta,'com_revisoes.gpkg',[(2,ROTULO2),(1,ROTULO1)])
    lida=E.revisao_do_arquivo(caminho)
    check('arquivo de campo: a revisão mais alta de dsg_model_revisions, com o rótulo',
          lida and lida['rev']==2 and lida['rotulo']==ROTULO2 and lida.get('implicita') is False,lida)
    antigo=E.revisao_do_arquivo(gpkg(pasta,'sem_revisoes.gpkg'))
    check('arquivo de antes do modelo versionado: r1 implícita com o rótulo do dsg_model',
          antigo and antigo['rev']==1 and antigo['rotulo']=='EDGV Topo 2.0 0.20.0' and antigo.get('implicita') is True,antigo)
    check('arquivo sem modelo nenhum: sem revisão, e o quadro diz que não leu',
          E.revisao_do_arquivo(gpkg(pasta,'sem_modelo.gpkg',modelo=False)) is None and
          E.texto_campo(None)=='Revisão do modelo não lida neste arquivo.')
    texto=E.texto_campo(lida)
    check('quadro do modo campo: a revisão em que o arquivo saiu e que o clone do servidor sobe só na finalização, depois da volta',
          texto.startswith('Este arquivo saiu na revisão r2, '+ROTULO2+' do modelo.') and 'até a devolução' in texto and
          'finalização, depois da volta' in texto and 'r1' in E.texto_campo(antigo) and 'vale como r1' in E.texto_campo(antigo),texto)
    check('preparo no Gerente: a revisão em que o arquivo sai',
          E.texto_campo_preparado(lida)=='O arquivo sai na revisão r2, '+ROTULO2+' do modelo, a do lote.' and E.texto_campo_preparado(None)=='')


class ClienteDoModelo:
    """Duas revisões do modelo em dois repositórios (o clone atrás do pai), como o serviço
    responde `GET /repos/{id}/model?known=`: `unchanged` só quando o digest perguntado é o
    instalado NAQUELE repositório."""
    def __init__(self):
        self.docs={'lote':{'digest':'b'*64,'domains':{}},'ativ':{'digest':'a'*64,'domains':{}}}
        self.revs={'lote':(2,ROTULO2,False),'ativ':(1,ROTULO1,True)}
        self.paths=[]

    def request(self,path):
        self.paths.append(path)
        repo=path.split('/')[2]
        known=path.split('known=')[1] if 'known=' in path else None
        doc=self.docs[repo]; numero,rotulo,atras=self.revs[repo]
        modelo={'digest':doc['digest'],'unchanged':True} if known==doc['digest'] else dict(doc)
        return {'model':modelo,'required':{},'model_rev':numero,'label':rotulo,'behind':atras}


def provar_servico(E,C,M):
    sys.path.insert(0,str(HERE))
    import servidor_falso
    server,estado,url=servidor_falso.iniciar()
    try:
        client=C.Client(url+servidor_falso.SERVICE,estado.token)
        versionamento=estado.pacote()['versionamento']
        estado.rev_clone=1; estado.rev_lote=2; estado.rev_base=2
        info=E.ler_revisoes(client,estado.atividade,versionamento)
        pedidos=[p['path'] for p in estado.pedidos]
        check('as três revisões lidas: o status pelo repasse e a base pela rota do SAP, com o dado de produção do pacote',
              info['clone']['rev']==1 and info['clone']['rotulo']==ROTULO1 and info['lote']['rev']==2 and
              info['lote']['rotulo']==ROTULO2 and info['base']['rev']==2 and not info['avisos'] and
              servidor_falso.SERVICE+'/repos/'+estado.atividade+'/status' in pedidos and
              '/api/versionamento/modelo/base/4' in pedidos,(info,pedidos[-3:]))
        check('o clone atrás do lote sai ATRASADO no painel, e só ele',
              [a for _,a in E.linhas_painel(info)]==[True,False,False],E.linhas_painel(info))
        estado.rev_clone=2
        check('em dia, nada atrasado',not E.algum_atrasado(E.ler_revisoes(client,estado.atividade,versionamento)))
        estado.modelo_servidor=False
        antigo=E.ler_revisoes(client,estado.atividade,versionamento)
        check('serviço e SAP anteriores: sem exceção, "não informada" e o aviso de cada leitura',
              E.texto_painel(antigo).count('não informada')==3 and len(antigo['avisos'])==2 and
              'anterior à 3.63.0' in antigo['avisos'][1],antigo['avisos'])
        estado.modelo_servidor=True
        # O 409 modelo_com_perda e a repetição com o aceite, pela rota do SAP.
        estado.rev_clone=1; estado.perdas_modelo=[{'class':'cobter_massa_dagua_a','dsg_id':estado.f1,'step':0,
                                                   'field':'tipo_massa_dagua','before':'1','after':None,'unintegrated':True}]
        caminho='/versionamento/atividade/101/atualizar'
        try: client.sap_post(caminho,{}); erro=None
        except C.ServiceError as e: erro=e
        codigo,dados=E.codigo_e_dados(erro)
        perdas,total,_=E.perdas_da_recusa(dados)
        check('409 modelo_com_perda: o código do SAP lido (campo codigo), a frase própria e a lista das perdas',
              erro is not None and erro.status==409 and codigo=='modelo_com_perda' and total==1 and
              E.linha_perda(perdas[0])==('cobter_massa_dagua_a','','','','','1 valor perdido na classe') and
              C.refusal_message(erro).endswith('[modelo_com_perda]') and '(1 valor)' in C.refusal_message(erro),
              (codigo,str(erro)))
        resposta=client.sap_post(caminho,E.com_aceite({},'valor retirado pela EDGV nova'))
        check('repetido com aceitar_perda: o motivo chega e a resposta diz de qual revisão para qual',
              estado.aceites==[{'origem':'atualizar','aceitar_perda':{'motivo':'valor retirado pela EDGV nova'}}] and
              'subiu de r1 para r2' in E.frase_da_resposta(resposta) and estado.rev_clone==2,(estado.aceites,resposta))
        estado.perdas_modelo=None
        estado.recusa_modelo='open_session'
        try: client.sap_post(caminho,{}); erro=None
        except C.ServiceError as e: erro=e
        estado.recusa_modelo=None
        check('recusa do serviço no atualizar (409 recusa_versionamento + codigo_servico) em frase com o que fazer',
              erro is not None and C.refusal_message(erro).endswith('[open_session]') and 'sessão s-9' in C.refusal_message(erro),
              C.refusal_message(erro) if erro else None)
        # O integrador com o lote atrás da base: o finaliza recusa modelo_atrasado.
        estado.papel='integracao'; estado.rev_lote=1; estado.rev_base=2
        try: client.sap_post('/distribuicao/finaliza',{'atividade_id':101}); erro=None
        except C.ServiceError as e: erro=e
        integ=E.ler_revisoes(client,estado.atividade,dict(versionamento,papel='integracao'))
        estado.papel=None
        check('integração com o lote atrás: o finaliza recusa modelo_atrasado com frase do gerente, e o painel mostra o lote ATRASADO',
              erro is not None and C.refusal_message(erro).endswith('[modelo_atrasado]') and 'r1, e o pai em r2' in C.refusal_message(erro) and
              integ['clone']['rev']==1 and integ['base']['rev']==2 and E.linhas_painel(integ)[0][1] is True,
              (C.refusal_message(erro) if erro else None,integ))
    finally:
        server.shutdown()
    # O `Models` por repositório.
    models=M.Models(); cliente=ClienteDoModelo()
    models.repository(cliente,'lote'); models.repository(cliente,'ativ'); doc,_=models.repository(cliente,'lote')
    doc2,_=models.repository(cliente,'ativ')
    check('model.Models: cada repositório com o digest dele (o clone atrás do pai não usa o documento do pai)',
          cliente.paths[2]=='/repos/lote/model?known='+'b'*64 and cliente.paths[3]=='/repos/ativ/model?known='+'a'*64 and
          models.downloads==2 and doc['digest']=='b'*64 and doc2['digest']=='a'*64,(cliente.paths,models.downloads))
    check('model.Models: a revisão de cada repositório, com o atraso',
          models.revision('lote')=={'rev':2,'rotulo':ROTULO2,'atrasado':False} and
          models.revision('ativ')=={'rev':1,'rotulo':ROTULO1,'atrasado':True} and models.revision('outro') is None,
          (models.revision('lote'),models.revision('ativ')))


def rodar():
    RESULTS.clear()
    m=carregar()
    for nome,funcao in (('frases',lambda:provar_frases(m['evolucao'])),
                        ('kinds',lambda:provar_kinds(m['evolucao'])),
                        ('arquivo',lambda:provar_arquivo(m['evolucao'],tempfile.mkdtemp(prefix='prova_modelo_'))),
                        ('servico',lambda:provar_servico(m['evolucao'],m['client'],m['model']))):
        try: funcao()
        except Exception:
            check('grupo '+nome+' sem exceção',False,traceback.format_exc())
    return m,list(RESULTS)


def degradacoes(m):
    """Versões erradas plausíveis da saída real, uma por vez (a prova tem de reprovar cada uma)."""
    E=m['evolucao']; M=m['model']
    # O censo dos `kind` do motor: a tabela de antes (deduzida do contrato), o tipo
    # desconhecido sem o nome cru (como na primeira 4.10.0, "1 outra mudança") e o
    # evolution.rs real com um `kind` emitido por uma forma que a leitura não conhece.
    # O detalhe da recusa: a sessão como texto cru, o detalhe só solto em `dados` e a
    # mensagem do motor calada quando o detalhe falta (a frase remetia a uma lista vazia).
    yield 'recusa: a sessão objeto como texto cru',E,'texto_sessao',str
    yield 'recusa: detalhe só solto em dados (ignora dados.detalhe)',E,'_fonte',lambda dados:dict(dados or {})
    yield 'recusa: sem detalhe, sem a mensagem do motor',E,'mensagem_do_servico',lambda mensagem,codigo=None:''
    yield 'kinds: a tabela de antes, deduzida do contrato',E,'MUDANCAS',\
        {k:E.MUDANCAS.get(k,(k,k)) for k in KINDS_DE_ANTES}
    yield 'kinds: o desconhecido sem o nome cru',E,'resumo_mudancas',\
        (lambda orig:lambda changes:re.sub(r' \("[^"]*"\)','',orig(changes)))(E.resumo_mudancas)
    if EVOLUTION_RS.is_file():
        outro=Path(tempfile.mkdtemp(prefix='prova_modelo_rs_'))/'evolution.rs'
        outro.write_text(EVOLUTION_RS.read_text(encoding='utf-8')+
                         '\nconst KIND_NOVO: &str = "class_split";\nfn novo() -> Change { change(KIND_NOVO, 4, String::new()) }\n',
                         encoding='utf-8')
        yield 'kinds: evolution.rs com um kind emitido por constante',sys.modules[__name__],'EVOLUTION_RS',outro
    yield 'selo no repositório em dia (atraso por diferença)',E,'atraso',lambda a,b:abs((E.rev_int(a) or 0)-(E.rev_int(b) or 0))
    yield 'selo invertido (pai atrás do filho)',E,'atraso',(lambda orig:lambda a,b:orig(b,a))(E.atraso)
    yield 'painel sem a linha da base',E,'linhas_painel',(lambda orig:lambda info:orig(info)[:-1])(E.linhas_painel)
    yield 'painel sem a frase do que fazer',E,'selo',lambda rev,pai,quem='o pai':'ATRASADO' if E.atraso(rev,pai) else ''
    yield 'subida sem o resumo das mudanças',E,'resumo_mudancas',lambda changes:''
    yield 'subida lida só do topo de dados (perde a do finaliza)',E,'modelo_da_resposta',\
        (lambda orig:lambda dados:orig({'modelo':(dados or {}).get('modelo')}))(E.modelo_da_resposta)
    yield 'recusa do serviço sem olhar dados.codigo_servico',E,'codigo_e_dados',\
        lambda erro:(getattr(erro,'codigo',None) or getattr(erro,'code',None),getattr(erro,'dados',None) or {})
    yield 'recusas sem frase (o servidor como veio)',E,'RECUSAS',{}
    yield 'motivo sem piso',E,'MOTIVO_MINIMO',0
    # As degradações do P7: o selo herdado da base (o comportamento de antes da decisão) e o
    # alerta da tela por qualquer linha atrasada.
    yield 'P7: atividade em dia acusa o atraso do lote',E,'lote_atras_da_base',lambda rev,lote_rev,base_rev:False
    yield 'P7: alerta da tela por qualquer linha',E,'clone_atrasado',E.algum_atrasado
    yield 'P7: coluna sem a nota do lote',E,'nota_do_lote',lambda linha,pai:''
    yield 'perdas por classe lidas como linhas',E,'perdas_da_recusa',\
        (lambda orig:lambda dados:orig({**(dados or {}),'perdas':[dict(p,dsg_id=None) for p in (dados or {}).get('perdas') or []]}))(E.perdas_da_recusa)
    yield 'motivo sem aparar',E,'corpo_aceite',lambda motivo:{'motivo':str(motivo or '')} if len(str(motivo or '').strip())>=10 else E.corpo_aceite(motivo)
    yield 'arquivo de campo pela primeira revisão',E,'revisao_do_banco',\
        lambda db:(lambda linha:E.revisao(linha[0],linha[1],implicita=False) if linha else None)(
            db.execute('SELECT model_rev,label FROM dsg_model_revisions ORDER BY rowid LIMIT 1').fetchone()
            if E._tabela(db,'dsg_model_revisions') else None)
    yield 'campo sem o aviso da finalização',E,'texto_campo',lambda r:'Este arquivo saiu na revisão '+E.rotulo((r or {}).get('rev'),(r or {}).get('rotulo'))+' do modelo.'
    yield 'coluna Modelo sem o pai',E,'coluna_modelo',lambda linha:'r'+str(linha.get('modelo_rev')) if linha.get('modelo_rev') else 'não informada'
    yield 'publicação pela primeira da lista, em UTC',E,'hora_brasilia',lambda texto:str(texto or '')
    yield 'simulada contada como em andamento',E,'ESTADOS_ATUALIZACAO',dict(E.ESTADOS_ATUALIZACAO,simulada='running')
    yield 'base lida sem o dado de produção (rota sem id)',E,'revisao_da_base',lambda dados:(E.revisao(),{})
    yield 'Models com um digest só para a família (o de antes)',M,'Models.repository',None


def _models_de_antes(M):
    original=M.Models.repository
    def repository(self,client,repo):
        # A 4.9.0: um `last` só, de quem perguntou por último.
        self.last={str(repo):self.recent} if self.recent else {}
        return original(self,client,repo)
    return original,repository


def main():
    m,results=rodar()
    falhas=[r for r in results if not r['ok']]
    relatorio={'plugin':str(PLUGIN),'checagens':len(results),'falhas':falhas,'resultados':results}
    if PROVAR and not falhas:
        provas=[]
        for nome,modulo,atributo,valor in list(degradacoes(m)):
            if atributo=='Models.repository':
                original,valor=_models_de_antes(modulo)
                modulo.Models.repository=valor
                restaurar=lambda modulo=modulo,original=original:setattr(modulo.Models,'repository',original)
            else:
                original=getattr(modulo,atributo); setattr(modulo,atributo,valor)
                restaurar=lambda modulo=modulo,atributo=atributo,original=original:setattr(modulo,atributo,original)
            try:
                RESULTS.clear()
                for funcao in (lambda:provar_frases(m['evolucao']),
                               lambda:provar_kinds(m['evolucao']),
                               lambda:provar_arquivo(m['evolucao'],tempfile.mkdtemp(prefix='prova_modelo_')),
                               lambda:provar_servico(m['evolucao'],m['client'],m['model'])):
                    try: funcao()
                    except Exception: check('exceção na degradação',False,traceback.format_exc())
                reprovou=[r['check'] for r in RESULTS if not r['ok']]
            finally:
                restaurar()
            provas.append({'degradacao':nome,'reprovou':reprovou})
        relatorio['provar']=provas
        relatorio['degradacoes_nao_reprovadas']=[p['degradacao'] for p in provas if not p['reprovou']]
    texto=json.dumps(relatorio,ensure_ascii=False,indent=2,default=str)
    if OUTPUT: OUTPUT.write_text(texto,encoding='utf-8')
    print('checagens:',len(results),'falhas:',len(falhas))
    for f in falhas: print('FALHOU:',f['check'],'|',str(f['detail'])[:400])
    if PROVAR and 'provar' in relatorio:
        for p in relatorio['provar']:
            print('degradação:',p['degradacao'],'->',len(p['reprovou']),'checagem(ns) reprovada(s)')
        if relatorio['degradacoes_nao_reprovadas']:
            print('DEGRADAÇÕES NÃO REPROVADAS:',relatorio['degradacoes_nao_reprovadas'])
    ok=not falhas and not (PROVAR and relatorio.get('degradacoes_nao_reprovadas'))
    sys.exit(0 if ok else 1)


if __name__=='__main__':
    main()
