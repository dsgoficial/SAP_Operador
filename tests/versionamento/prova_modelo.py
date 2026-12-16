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

- `parte` (uma parte por feição, decisão do chefe da DGEO de 2026-12-16; `model.py`,
  puro): a divisão da geometria GeoJSON de várias partes em partes do mesmo tipo, na
  ordem (`split_parts`), nada a dividir na de uma parte, na simples e na nula, o motivo
  fixo da divisão de feição existente (`split_reason`), a recusa reconhecida pelo código
  do erro ou de uma violação (`is_multipart_refusal`), a dica do que fazer, e
  `ClassRules.single_part` lido só do `true` do documento. Reprova o plugin anterior
  (as funções e o atributo não existem).

- `linha` (4.14.0, linha de produção editável, SAP 3.67.0): o `permissoes` do Atualizar e
  do Finalizar, as classes que perderam a escrita só com `mudou` e as frases da camada
  que ficou somente leitura (quais e por quê, a travada, a com edição não salva e a
  saída, a que voltou a aceitar edição, o Finalizar). Reprova a 4.13.0 (as funções não
  existem).

Reprova a 4.9.0: sem `evolucao.py` (nenhuma revisão na tela, nenhuma recusa do modelo
traduzida) e o `Models` com um digest só para a família.

`--provar` degrada a saída real (troca, uma por vez, uma função provada por uma versão
errada plausível) e exige que cada degradação reprove pelo menos uma checagem.
"""
import importlib.util
import json
import os
import re
import shutil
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
               'srid_change_refused','rules_out_of_model','class_unknown','multipart_existing')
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


OPS_DO_MOTOR=set()


def kinds_do_motor(caminho):
    """(kinds, soltos) do `evolution.rs`: os literais que entram no `kind` de `Change`
    (`change`, `f`, `class`, `value`, `field`, `field_change` e os dois `if` que escolhem o
    `kind`), e os literais snake_case com sublinhado fora desses lugares, fora das chaves
    do JSON (`.int("from_rev", ...)`) e das comparações (`kind == "..."`): uma forma nova de
    emitir aparece em `soltos` e reprova, em vez de passar por omissão."""
    # Fase 3: os submódulos de `evolution` (a pasta `evolution/` ao lado, como o
    # `script.rs` do roteiro, que emite `field_renamed`) são o mesmo módulo.
    pasta=caminho.with_suffix('')
    partes=[caminho]+(sorted(pasta.glob('**/*.rs')) if pasta.is_dir() else [])
    texto='\n'.join(re.sub(r'//[^\n]*','',p.read_text(encoding='utf-8')) for p in partes)
    nome=r'"([a-z][a-z0-9_]*)"'
    kinds=set(re.findall(r'\b(?:change|f|class|value|field|field_change)\(\s*'+nome,texto))
    for a,b in re.findall(r'let\s+kind\s*=\s*if\b[^{]*\{\s*'+nome+r'\s*\}\s*else\s*\{\s*'+nome+r'\s*\}',texto):
        kinds|={a,b}
    for a,b in re.findall(r'let\s*\(\s*kind\s*,\s*phase\s*\)\s*=\s*if\b[^{]*\{\s*\(\s*'+nome+r'\s*,\s*\d+\s*\)\s*\}'
                          r'\s*else\s*\{\s*\(\s*'+nome+r'\s*,\s*\d+\s*\)\s*\}',texto):
        kinds|={a,b}
    chaves=set(re.findall(r'\.\w+\(\s*'+nome,texto))|set(re.findall(r'==\s*'+nome,texto))
    # Fase 3: o esqueleto do roteiro (`script_missing`) escreve o NOME DO PASSO (`op`), não
    # um `kind`: `one("narrow_allowed", ...)`, `.str("op", "retire_value")` e o `let op = if`.
    ops=set(re.findall(r'\bone\(\s*'+nome,texto))|set(re.findall(r'"op"\s*,\s*'+nome,texto))
    for a,b in re.findall(r'let\s+op\s*=\s*if\b[^{]*\{\s*'+nome+r'\s*\}\s*else\s*\{\s*'+nome+r'\s*\}',texto):
        ops|={a,b}
    # Fase 4: o par (op, pendência) do esqueleto (`let (op, todo) = if ... { ("rename_class",
    # "...") } else { ... }`) e o `op` dos passos que só a raiz executa (`let op: &str =
    # match st { Step::RetireClass { .. } => "retire_class", ... }`, `evolution/identity.rs`).
    for a,b in re.findall(r'let\s*\(\s*op\s*,\s*todo\s*\)\s*=\s*if\b[^{]*\{\s*\(\s*'+nome+r'\s*,\s*"[^"]*"\s*\)\s*\}'
                          r'\s*else\s*\{\s*\(\s*'+nome+r'\s*,\s*"[^"]*"\s*\)\s*\}',texto):
        ops|={a,b}
    for corpo in re.findall(r'let\s+op\b[^=;]*=\s*match\b[^{]*\{(.*?)\};',texto,re.S):
        ops|=set(re.findall(r'=>\s*'+nome,corpo))
    OPS_DO_MOTOR.clear(); OPS_DO_MOTOR.update(ops)
    soltos={n for n in re.findall(nome,texto) if '_' in n}-kinds-chaves-ops
    # Os outros crates chamam `evolution::change("...")` (o `migration_script` do
    # `service/src/model_ops.rs`): a pasta `backend` inteira, só nessa forma.
    backend=caminho.parents[2]
    if backend.name=='backend':
        for outro in backend.glob('*/src/**/*.rs'):
            if any(outro.resolve()==p.resolve() for p in partes): continue
            kinds|=set(re.findall(r'evolution::change\(\s*'+nome,re.sub(r'//[^\n]*','',outro.read_text(encoding='utf-8'))))
    return kinds,soltos


def carregar():
    """O pacote `versionamento` pelo caminho do arquivo, sem o QGIS, com os imports relativos."""
    for name in [n for n in sys.modules if n=='vm' or n.startswith('vm.')]: del sys.modules[name]
    spec=importlib.util.spec_from_file_location('vm',PACKAGE/'__init__.py',submodule_search_locations=[str(PACKAGE)])
    module=importlib.util.module_from_spec(spec); sys.modules['vm']=module; spec.loader.exec_module(module)
    import importlib as il
    return {name:il.import_module('vm.'+name) for name in ('evolucao','client','model','qualidade')}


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
    fase=E.frase_da_recusa('phase_unsupported',None,{'detalhe':{'phase':4,'changes':[{'kind':'script_step'},{'kind':'model_revision'}]}})
    check('detalhe do motor: a fase e as mudanças com nome de gente, lidas de dados.detalhe',
          '(fase 4: 1 passo do roteiro de fase que o motor ainda não executa e 1 revisão do modelo que muda os dados)' in fase and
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
    # Fase 3: os passos que o esqueleto do roteiro escreve têm nome de gente no plugin.
    check('censo dos passos do roteiro: cada `op` do esqueleto do motor tem nome em PASSOS',
          OPS_DO_MOTOR<=set(E.PASSOS),{'faltam':sorted(OPS_DO_MOTOR-set(E.PASSOS)),'ops':sorted(OPS_DO_MOTOR)})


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


def provar_fase2(E,Q,M):
    """Fase 2 (atributo e classe acrescentados): a classe nova da subida e o que fazer com
    ela (operador e gerente), as camadas que refizeram os campos, a revisão da versão no
    histórico e a chave (revisão, digest) com que a camada aberta compara o modelo."""
    rel={'from_rev':1,'to_rev':2,'changes':[
        {'kind':'field_added','class':'cobter_massa_dagua_a','field':'situacao_fisica'},
        {'kind':'class_added','class':'edgv.infra_nova_p'},{'kind':'class_added','class':'infra_outra_p'},
        {'kind':'class_added','class':'edgv.infra_nova_p'},{'kind':'value_added','class':None}]}
    novas=E.classes_novas(rel)
    check('fase 2: as classes novas da subida, na ordem e sem repetir',novas==['edgv.infra_nova_p','infra_outra_p'],novas)
    # P12 (rodada 2): a classe chega à atividade em curso no Atualizar. As três situações.
    camadas=[{'schema':'edgv','nome':'infra_nova_p'},{'schema':'edgv','nome':'cobter_massa_dagua_a'},
             {'schema':'edgv','nome':'infra_cadastrada_p'}]
    antes=['edgv.cobter_massa_dagua_a']; depois=['edgv.cobter_massa_dagua_a','edgv.infra_nova_p']
    situacao=E.situacao_classes(novas,camadas,antes,depois,None,['edgv.infra_cadastrada_p'])
    check('fase 2, P12: a classe que apareceu no clone chegou; a cadastrada fora do clone espera o lote; a de fora da subfase não é camada dela',
          situacao=={'chegaram':['edgv.infra_nova_p'],'esperam_sessao':[],'esperam_lote':['edgv.infra_cadastrada_p'],
                     'fora':['infra_outra_p']},situacao)
    texto=E.texto_situacao_classes(situacao)
    check('fase 2, P12: as três frases ao operador, sem a "chega às atividades iniciadas depois"',
          texto=='Classe recebida neste Atualizar, disponível em "Carregar camadas": edgv.infra_nova_p. Cadastrada na subfase, '
                 'mas o gerente ainda não atualizou o lote: edgv.infra_cadastrada_p. Ela chega no primeiro Atualizar depois disso. '
                 'Classe nova no modelo que não é camada desta subfase: infra_outra_p.' and 'iniciadas depois' not in texto,texto)
    # A forma do SAP 3.64.0 (`dados.ampliacao` do Atualizar da atividade).
    resposta={'ampliacao':{'atualizacao_id':5,'classes_recebidas':['edgv.infra_nova_p'],'ja_tinha':['edgv.cobter_massa_dagua_a'],
                           'feicoes':1,'aguardando_lote':['edgv.infra_cadastrada_p'],'aviso':'...'}}
    pelo_sap=E.situacao_classes([],camadas,None,None,E.classes_recebidas_da_resposta(resposta),
                                E.classes_aguardando_da_resposta(resposta))
    check('fase 2, P12: sem ler o clone, a ampliação do SAP diz o que chegou e o que espera o lote; já presente não conta',
          pelo_sap=={'chegaram':['edgv.infra_nova_p'],'esperam_sessao':[],'esperam_lote':['edgv.infra_cadastrada_p'],'fora':[]} and
          E.classes_recebidas_da_resposta({}) is None and E.classes_aguardando_da_resposta({})==[] and
          E.classes_recebidas_da_resposta({'ampliacao':{'added':['edgv.y'],'already':[]}})==['edgv.y'] and
          E.classes_recebidas_da_resposta({'classes_recebidas':[{'schema':'edgv','nome':'x'}]})==['edgv.x'],
          pelo_sap)
    # Rodada 3: a ampliação que esperou a integração em curso (`aguardando_sessao`), no
    # Atualizar e no Finalizar, e o plural das frases.
    # A forma canônica do SAP 3.64.0 (Desvios, SERVIDOR rodada 4): `{sessao_id, classes}`.
    sessao={'ampliacao':{'classes_recebidas':[],'aguardando_lote':[],
                         'aguardando_sessao':{'sessao_id':'s-1','classes':['edgv.infra_nova_p']}}}
    lidas=[E.classes_aguardando_sessao_da_resposta(d) for d in (
        sessao,{'versionamento':sessao},{'ampliacao':{'aguardando_sessao':{'sessao_id':'s-1','classes':[]}}},
        {'ampliacao':{'aguardando_sessao':None}},{},None,['edgv.y'],
        {'ampliacao':{'aguardando_sessao':{'sessao_id':'s','classes':[{'schema':'edgv','nome':'x_p'}]}}},
        {'ampliacao':{'aguardando_sessao':['edgv.z']}})]
    check('fase 2, P12: a espera da integração em curso lida no Atualizar (dados) e no Finalizar (dados.versionamento); só a subida esperando não tem classe',
          lidas==[['edgv.infra_nova_p'],['edgv.infra_nova_p'],[],[],[],[],[],['edgv.x_p'],['edgv.z']],lidas)
    com_sessao=E.situacao_classes(novas,camadas,antes,antes,None,['edgv.infra_cadastrada_p'],['edgv.infra_nova_p'])
    textos=[E.texto_situacao_classes(com_sessao),E.texto_aguardando_sessao(['edgv.infra_nova_p'],quando='finalizar'),
            E.texto_aguardando_sessao(['a','b']),E.texto_aguardando_sessao(['']),E.texto_aguardando_sessao([])]
    check('fase 2, P12: a classe que espera a integração em curso tem frase própria no Atualizar e no Finalizar, e não conta como espera do lote',
          com_sessao['esperam_sessao']==['edgv.infra_nova_p'] and com_sessao['esperam_lote']==['edgv.infra_cadastrada_p'] and
          'A classe edgv.infra_nova_p espera a integração em curso terminar' in textos[0] and
          'no primeiro Atualizar depois disso' in textos[0] and 'lote: edgv.infra_nova_p' not in textos[0] and
          textos[1].startswith('A classe edgv.infra_nova_p não foi recebida antes de integrar: o clone tem uma integração em curso') and
          textos[2].startswith('As classes a, b esperam') and 'elas chegam' in textos[2] and
          textos[3].startswith('A classe nova espera') and textos[4]=='',textos)
    plural=E.texto_situacao_classes({'chegaram':['a','b'],'esperam_lote':['c','d']})
    check('fase 2, P12: o plural das frases da classe recebida e da que espera o lote',
          'Classes recebidas neste Atualizar, disponíveis em' in plural and 'Cadastradas na subfase' in plural and
          'Elas chegam no primeiro Atualizar' in plural,plural)
    regra=E.resumo_relatorio({'from_rev':1,'to_rev':2,'changes':[{'kind':'rule_added','class':'edgv.x','field':'nome'},
                                                                 {'kind':'rule_added','class':'edgv.y'}]})
    check('fase 2: o rule_added (regra nova para o que o repositório já tem) no resumo, no plural',
          'Mudanças: 2 regras novas para campos ou classes que o repositório já tem.' in regra,regra)
    provar_merge_aberto(E)
    check('fase 2, P12: nada a dizer quando nada chegou nem espera',
          E.texto_situacao_classes(E.situacao_classes([],camadas,antes,antes,None,[]))=='' and E.texto_situacao_classes({})=='')
    gerente=E.texto_classes_novas(novas,gerente=True)
    check('fase 2: ao gerente, cadastrar a classe nova e fazer o lote recebê-la; nada sem classe nova',
          '"Importar Camadas"' in gerente and '"Gerenciador de Estilos"' in gerente and 'subfase' in gerente and
          'edgv.infra_nova_p, infra_outra_p' in gerente and '"Atualizar modelo do lote"' in gerente and
          'próximo Atualizar' in gerente and 'quando nasceu' not in gerente and
          E.texto_classes_novas([])=='' and E.texto_classes_novas(None,gerente=True)=='',gerente)
    # O aviso que dura no Gerente (P10 e P12): a coluna "Classes novas" da base e do lote.
    linhas=[{'papel':'base','classes_sem_camada':['edgv.infra_nova_p']},
            {'papel':'lote','classes_sem_camada':[],'classes_a_receber':['edgv.infra_cadastrada_p']},
            {'papel':'lote','classes_sem_camada':None},{'papel':'lote','classes_sem_camada':[],'classes_a_receber':[]},
            {'papel':'atividade','classes_a_receber':['x']},{'papel':'base'}]
    colunas=[E.coluna_classes(l) for l in linhas]
    check('fase 2, P10/P12: a coluna "Classes novas" diz sem camada e a receber na base e no lote; nulo é "não se sabe"',
          colunas==['sem camada: edgv.infra_nova_p','a receber: edgv.infra_cadastrada_p','não se sabe','','',''],colunas)
    dicas=[E.dica_classes(l) for l in linhas[:3]]
    check('fase 2, P10/P12: a dica diz o que fazer em cada caso, e a cor de alerta só com classe pendente',
          '"Importar Camadas"' in dicas[0] and '"Atualizar modelo do lote"' in dicas[1] and 'não conseguiu' in dicas[2] and
          [E.linha_com_classe_pendente(l) for l in linhas]==[True,True,False,False,True,False],dicas)
    base={'base':{'modelo_rev':2,'rotulo':ROTULO2,'classes_sem_camada':['edgv.infra_nova_p']},'publicacoes':[]}
    texto=E.texto_publicacao(base)
    check('fase 2, P10: a linha da base no painel do Gerente diz as classes sem camada',
          'Classes do modelo sem camada de subfase: edgv.infra_nova_p.' in texto and
          'Classes do modelo' not in E.texto_publicacao({'base':{'modelo_rev':2,'classes_sem_camada':None}}),texto)
    simulada={'classes_pedidas':['edgv.infra_nova_p','edgv.infra_outra_p'],'ampliacao':{'added':['edgv.infra_nova_p'],
              'already':['edgv.infra_outra_p'],'rows':1},'classes_recebidas':None}
    aplicada=dict(simulada,classes_recebidas=['edgv.infra_nova_p','edgv.infra_outra_p'],ampliacao={'rows':4})
    textos=[E.texto_recepcao(simulada,True,'lote-10'),E.texto_recepcao(aplicada,False,'lote-10'),
            E.texto_recepcao({'classes_pedidas':['x'],'ampliacao':{'added':[],'rows':0}},False,'lote-10')]
    check('fase 2, P12: o receber classes do lote diz o que receberia (o added do motor), o que recebeu e as feições',
          textos==['Simulação (nada mudou): o lote lote-10 recebe a classe edgv.infra_nova_p, com 1 feição.',
                   'O lote lote-10 recebeu as classes edgv.infra_nova_p, edgv.infra_outra_p, com 4 feições. As atividades '
                   'do lote as recebem no próximo Atualizar ou Finalizar.',
                   'O lote lote-10 não recebeu classe nova.'],textos)
    recusa=E.frase_da_recusa('class_unknown',None,{'classes':['edgv.infra_nova_p']})
    check('fase 2, P12: a recusa class_unknown diz a classe e que o gerente atualiza o lote antes',
          '(edgv.infra_nova_p)' in recusa and 'Atualizar modelo do lote' in recusa and recusa.endswith('[class_unknown]'),recusa)
    resumo=E.resumo_relatorio(rel)
    check('fase 2: o relatório do gerente lista as classes novas',
          'Classes novas: edgv.infra_nova_p, infra_outra_p.' in resumo and
          resumo[1]=='Mudanças: 1 campo novo, 3 classes novas e 1 valor novo de domínio.',resumo)
    relidas={'cobter_massa_dagua_a':{'novos':['situacao_fisica','operacional'],'recusa':None},
             'aux_revisao_p':{'novos':[],'recusa':None},
             'infra_via_l':{'novos':[],'saem':['revestimento'],'recusa':'O modelo do clone tirou ou mudou campos da camada infra_via_l.'}}
    texto=E.texto_campos_relidos(relidas)
    check('fase 2: as camadas que ganharam campo, e a recusa da camada com edição pendente',
          texto=='Campos novos nas camadas abertas, com o valor inicial nas feições existentes: cobter_massa_dagua_a '
                 '(situacao_fisica, operacional). O modelo do clone tirou ou mudou campos da camada infra_via_l.',texto)
    check('fase 2: sem camada relida, nada a dizer',E.texto_campos_relidos({})=='' and
          E.texto_campos_relidos({'a':{'novos':[],'recusa':None}})=='' and E.texto_campos_relidos(None)=='')
    versoes=[Q.modelo_da_versao(v,2) for v in ({'modelo_rev':1,'projetada':True,'campos_projetados':['situacao_fisica']},
                                                {'model_rev':1,'projected':True},{'model_rev':2,'projected':False},
                                                {'modelo_rev':2,'projetada':True,'campos_projetados':[]},
                                                {},{'modelo_rev':True,'projetada':True},{'modelo_rev':'x'})]
    check('fase 2: a versão do histórico diz a revisão em que nasceu, em qual é lida projetada e o valor inicial',
          versoes==['r1, projetada em r2 (valor inicial, sem edição: situacao_fisica)','r1, projetada em r2','r2',
                    'r2, projetada','','projetada',''],versoes)
    linha=Q.linha_versao({'seq':3,'operacao':'update','modelo_rev':1,'projetada':True},None)
    normal=Q.normalizar({'modelo_rev':3,'versoes':[]})
    check('fase 2: a linha da versão tem a coluna Modelo, a última, e a consulta guarda a revisão em que se lê',
          Q.COLUNAS_VERSOES[-1]=='Modelo' and len(linha)==len(Q.COLUNAS_VERSOES) and linha[-1]=='r1, projetada' and
          normal['modelo_rev']==3 and Q.normalizar({})['modelo_rev'] is None,(linha,normal))
    models=M.Models()
    vazio=models.key('clone-1')
    models.revisions['clone-1']={'rev':2,'rotulo':ROTULO2,'atrasado':False}; models.last['clone-1']='a'*64
    models.revisions['clone-2']={'rev':None,'rotulo':None,'atrasado':False}; models.last['clone-2']='b'*64
    check('fase 2: a chave do modelo de um repositório é (revisão, digest), None sem resposta',
          vazio is None and models.key('clone-1')==(2,'a'*64) and models.key('clone-2')==(None,'b'*64) and
          models.key('clone-1')!=(2,'b'*64),(vazio,models.key('clone-1'),models.key('clone-2')))
    frase=E.frase_da_recusa('phase_unsupported',None,{'phase':2,'max_phase':1,'changes':[{'kind':'field_added'}]})
    check('fase 2: a recusa de fase diz a fase pedida e o teto do repositório (max_phase), sem afirmar o teto do motor',
          '(fase 2, e este repositório aplica até a fase 1: 1 campo novo)' in frase and 'só valores' not in frase and
          'PostGIS' in frase,frase)


def provar_merge_aberto(E):
    """Rodada 4 (defeito C1 da prova ponta a ponta, SERVIDOR rodada 7): a integração da
    atividade aberta no lote no Atualizar, as classes que o Finalizar dispensou, as
    sessões descartadas e a recusa `open_session` da própria atividade."""
    aberta={'sessao_id':'m-1','repo_id':'lote-10','modo':'merge','decidida':False,'aviso':'Frase do SAP. Nada foi alterado.','avisos':['religada']}
    resposta={'repo_id':'ativ-1','sessao_id':None,'sessao_aberta':aberta,
              'ampliacao':{'aguardando_sessao':{'sessao_id':'m-1','classes':['edgv.a_p']},'aviso':'...'}}
    lidas=[E.sessao_aberta_da_resposta(d) for d in (resposta,{'versionamento':resposta},{'sessao_aberta':{'sessao_id':None}},{},None)]
    check('rodada 4: a sessão aberta no lote lida da resposta (e de dados.versionamento); sem id, nada',
          lidas==[aberta,aberta,None,None,None],lidas)
    textos=[E.texto_sessao_aberta(aberta),E.texto_sessao_aberta(dict(aberta,aviso=None)),
            E.texto_sessao_aberta(dict(aberta,aviso='',decidida=True)),E.texto_sessao_aberta(None)]
    check('rodada 4: a frase da sessão aberta é a do SAP; sem ela, a do plugin por decidida, sempre com o Finalizar',
          textos[0]=='Frase do SAP. Nada foi alterado.' and 'decida-o' in textos[1] and 'Finalizar' in textos[1] and
          'que você decidiu' in textos[2] and 'Finalizar' in textos[2] and textos[3]=='',textos)
    classes=E.texto_aguardando_sessao(E.classes_aguardando_sessao_da_resposta(resposta),merge=True)
    check('rodada 4: com o merge aberto, a classe não chega a este clone, e as atividades seguintes a recebem do lote',
          classes.startswith('A classe edgv.a_p não chega a este clone enquanto a integração da atividade estiver aberta') and
          'as atividades seguintes a recebem do lote' in classes and 'primeiro Atualizar' not in classes and
          E.texto_aguardando_sessao([],merge=True)=='',classes)
    final={'versionamento':{'ampliacao':{'dispensadas':['edgv.a_p','edgv.b_p'],
                                         'aviso':'As classes edgv.a_p, edgv.b_p não entraram no clone: o merge encerra a atividade.'},
                            'avisos_sessao':['A sessão de merge v-1, com 1 decisão(ões) gravada(s), foi descartada: superada.']}}
    sem_aviso={'versionamento':{'ampliacao':{'dispensadas':['edgv.a_p']}}}
    aviso_parcial={'versionamento':{'ampliacao':{'dispensadas':['edgv.a_p','edgv.c_p'],'aviso':'Só edgv.a_p.'}}}
    dispensa=[E.texto_dispensadas(d) for d in (final,sem_aviso,aviso_parcial,{})]
    check('rodada 4: o Finalizar diz as classes dispensadas e o porquê (o aviso do SAP, ou a frase do plugin com ele)',
          E.classes_dispensadas_da_resposta(final)==['edgv.a_p','edgv.b_p'] and
          dispensa[0]=='As classes edgv.a_p, edgv.b_p não entraram no clone: o merge encerra a atividade.' and
          dispensa[1].startswith('A classe edgv.a_p não foi recebida por este clone: o Finalizar aplicou a integração') and
          dispensa[2].startswith('As classes edgv.a_p, edgv.c_p não foram recebidas') and dispensa[2].endswith('Só edgv.a_p.') and
          dispensa[3]=='',dispensa)
    avisos=[E.avisos_sessao_da_resposta(d) for d in (final,resposta,{'avisos_sessao':['x','x'],'sessao_aberta':dict(aberta,avisos=['x','y'])},{})]
    texto=E.texto_avisos_sessao(avisos[0])
    check('rodada 4: as sessões descartadas ou religadas (avisos_sessao e os avisos da sessão aberta), em destaque e sem repetir',
          avisos==[['A sessão de merge v-1, com 1 decisão(ões) gravada(s), foi descartada: superada.'],['religada'],['x','y'],[]] and
          texto.startswith('Leia antes de seguir') and 'refeita' in texto and 'v-1' in texto and E.texto_avisos_sessao([])=='' and
          'refazer' in E.TITULO_AVISOS_SESSAO,(avisos,texto))
    propria='A sessão s-9 é desta atividade e tem decisão gravada: clique em Finalizar, que a aplica e encerra a atividade. Nada foi alterado.'
    frases=[E.traduzir('recusa_versionamento',propria,{'codigo_servico':'open_session','sessions':[{'id':'s-9','mode':'merge'}]}),
            E.traduzir('recusa_versionamento','A preparação falhou no serviço de versionamento: open session',
                       {'codigo_servico':'open_session','sessions':[{'id':'s-9','mode':'merge'}]}),
            E.traduzir('recusa_versionamento',propria,{'codigo_servico':'model_behind'})]
    class Erro(Exception):
        codigo='recusa_versionamento'; dados={'codigo_servico':'open_session'}
    check('rodada 4: a recusa open_session da própria atividade fica com a frase do SAP; a genérica segue para o resto',
          frases[0]==propria+' [open_session]' and 'a atualização do modelo espera' in frases[1] and
          frases[2]!=propria+' [open_session]' and E.frase_do_erro(Erro(frases[0]))==frases[0],frases)
    # Rodada 5 (SERVIDOR rodada 8): a CHAVE `dados.frase_do_sap` marca a frase do SAP; o fecho fica de reserva.
    ampliacao='O pai deste clone não tem as classes edgv.x_p: o gerente precisa atualizar o lote. Nada foi alterado.'
    sem_fecho='A sessão s-9 é desta atividade e tem decisão gravada: clique em Finalizar.'
    chave=[E.traduzir('recusa_versionamento',ampliacao,{'codigo_servico':'class_unknown','classes':['edgv.x_p'],'frase_do_sap':True}),
           E.traduzir('recusa_versionamento',sem_fecho,{'codigo_servico':'open_session','frase_do_sap':True}),
           E.traduzir('recusa_versionamento',ampliacao,{'codigo_servico':'class_unknown','classes':['edgv.x_p']}),
           E.traduzir('recusa_versionamento',sem_fecho,{'codigo_servico':'open_session','frase_do_sap':'sim'}),
           E.frase_propria_do_sap('open_session',propria+' [open_session]',{'frase_do_sap':True})]
    check('rodada 5: com frase_do_sap a frase do SAP vale para qualquer código, com o fecho ou sem; sem a chave, só a open_session com o fecho',
          chave[0]==ampliacao+' [class_unknown]' and chave[1]==sem_fecho+' [open_session]' and
          chave[2]!=ampliacao+' [class_unknown]' and '[class_unknown]' in chave[2] and
          chave[3]!=sem_fecho+' [open_session]' and chave[4]==propria+' [open_session]',chave)


def provar_fase3(E):
    """Fase 3 (roteiro declarado, 4.12.0): a perda medida antes, a recusa do aceite com a
    medida e a saída, a perda aceita com o recibo, as recusas do roteiro com o detalhe, o
    relatório da simulação do lote com a perda por classe e os passos, e a coluna "Perda
    aceita" do Gerente. As formas são as do SAP 3.64.0 (`modelo.recusaComPerda`) e as do
    contrato (3.2, 3.3, 3.4) e do pedido da PLUGINS nos Desvios da fase 3."""
    COB='edgv.cobter_massa_dagua_a'; FER='edgv.infra_ferrovia_l'
    recusa={'atualizacao_id':77,'perdas':[{'classe':FER,'total':3},{'classe':COB,'total':1}],'total':4}
    linhas={'atualizacao_id':77,'total':2,'perdas':[
        {'class':COB,'dsg_id':'a','step':0,'field':'tipo','before':'1','after':'9999','unintegrated':True},
        {'class':COB,'dsg_id':'b','step':1,'field':'obs','before':'"x"','after':None,'unintegrated':True}]}
    cabeca=E.texto_perdas(4,2,'Atualizar',True)
    check('fase3: o cabeçalho diz a medida antes (nada mudou ainda), o total e que o motivo é visível ao gerente',
          cabeca.startswith('Nada mudou ainda. 4 valores de edições não integradas se perdem') and
          'visível ao gerente' in cabeca and 'por classe' in cabeca,cabeca)
    gerente=E.texto_perdas(4,2,'Atualizar modelo do lote',True,gerente=True,mudou=True)
    check('fase3: no lote, o aceite é do gerente; a medida que mudou é dita',
          'A medida mudou desde o aceite anterior: 4 valores de edições não integradas do lote se perdem' in gerente and
          'visível ao gerente' not in gerente and '"Atualizar modelo do lote"' in gerente,gerente)
    vazio=E.texto_perdas(0,0)
    check('fase3: o pedido de aceite sem medida não afirma mais que nenhuma revisão perde valor',
          'não mandou a medida' in vazio and 'Nesta fase' not in vazio and 'Nada mudou ainda' in vazio,vazio)
    nao=E.texto_perda_nao_aceita(recusa,'Atualizar')
    check('fase3: perda não aceita, com a medida por classe e a saída do Atualizar',
          nao.startswith('Perda não aceita: nada mudou (perderia 4 valores: '+COB+': 1; '+FER+': 3), e o clone continua') and
          'segue em execução no modelo de antes' in nao and 'O "Atualizar" repete a medida' in nao,nao)
    fim=E.texto_perda_nao_aceita(linhas,'Finalizar')
    check('fase3: perda não aceita no Finalizar, com as linhas do motor contadas por classe',
          '(perderia 2 valores: '+COB+': 2)' in fim and '"Finalizar" repete a medida' in fim,fim)
    check('fase3: a medida compara total e classes, e a das linhas é a da contagem',
          E.medida_da_perda(recusa)==(4,[(COB,1),(FER,3)]) and E.medida_da_perda(linhas)==(2,[(COB,2)]) and
          E.medida_da_perda(recusa)!=E.medida_da_perda(dict(recusa,perdas=[{'classe':FER,'total':4}])),
          (E.medida_da_perda(recusa),E.medida_da_perda(linhas)))
    relatorio={'from_rev':1,'to_rev':2,'phase':3,
               'changes':[{'kind':'domain_swapped','class':FER,'field':'limite_legal','step':0},
                          {'kind':'domain_swapped','class':COB,'field':'limite_legal','step':0},
                          {'kind':'field_removed','class':COB,'field':'fontes','step':1}],
               'steps':[{'index':0,'op':'swap_domain','rows_rewritten':1834,'losses':412,'unintegrated_losses':3},
                        {'index':1,'op':'remove_field','rows_rewritten':1,'losses':1,'unintegrated_losses':1}],
               'losses':{'total':4,'unintegrated':4,'by_class':{FER:3,COB:1,'edgv.zero':0}},
               'accepted_loss':{'by':'sd.teste','reason':'O Sim vai a 9999 por decisão da EDGV','at':'2026-12-13T05:10:00Z'}}
    check('fase3: a perda por classe do relatório, sem a classe zerada',
          E.perdas_do_relatorio(relatorio)==[{'classe':COB,'total':1},{'classe':FER,'total':3}],E.perdas_do_relatorio(relatorio))
    aceita=E.texto_perda_aceita(relatorio,78)
    check('fase3: a perda aceita diz o total, a classe, o motivo e o recibo',
          aceita=='Perda aceita: 4 valores ('+COB+': 1; '+FER+': 3), com o motivo "O Sim vai a 9999 por decisão da EDGV". '
                  'Recibo: atualização do modelo nº 78; cada valor perdido, com o antes e o depois, fica nele.',aceita)
    check('fase3: sem perda, nada da perda',E.texto_perda_aceita({'losses':{'total':0}},78)=='',E.texto_perda_aceita({'losses':{'total':0}},78))
    frase=E.frase_da_resposta({'modelo':{'atualizacao_id':78,'de':1,'para':2,'rotulo':'EDGV Topo 2.0 0.21.0','relatorio':relatorio}})
    check('fase3: a frase da subida pela resposta do SAP leva o recibo da linha da trilha',
          frase.startswith('O modelo do clone da atividade subiu de r1 para r2 (EDGV Topo 2.0 0.21.0): 2 campos com domínio trocado '
                           'e 1 campo retirado. Perda aceita: 4 valores') and 'nº 78' in frase,frase)
    fin=E.frase_da_resposta({'versionamento':{'modelo':{'atualizacao_id':79,'de':1,'para':2,'relatorio':relatorio}}},
                            quando='antes de integrar')
    check('fase3: no finaliza (dados.versionamento.modelo), o mesmo recibo',
          'subiu de r1 para r2 antes de integrar' in fin and 'nº 79' in fin,fin)
    passos=E.resumo_passos(relatorio)
    check('fase3: os passos do roteiro com o alvo, as linhas regravadas e os valores perdidos',
          passos=='troca de domínio em '+FER+'.limite_legal, '+COB+'.limite_legal (1834 linhas regravadas, 412 valores perdidos); '
                  'retirada de campo em '+COB+'.fontes (1 linha regravada, 1 valor perdido)',passos)
    resumo=E.resumo_relatorio(dict(relatorio,dry_run=True))
    check('fase3: o relatório da simulação do lote com a perda por classe e os passos',
          'Perdas por classe na revisão: '+COB+': 1; '+FER+': 3.' in resumo and
          'Em edição não integrada deste clone, a perda que pede o aceite: 4 ('+COB+': 1; '+FER+': 3).' in resumo and any(l.startswith('Passos do roteiro: troca de domínio') for l in resumo),
          resumo)
    # As recusas do roteiro, que o operador e o gerente só leem.
    todo={'todo':[{'step':0,'op':'swap_domain','classes':[FER],'field':'limite_legal','todo':'decida o Sim (1)'},'revise o passo 2']}
    frases={
        'invalid':E.frase_da_recusa('script_invalid','roteiro com todo (script_invalid)',todo),
        'invalid_resultado':E.frase_da_recusa('script_invalid','x',{'detalhe':{'todos':['passo 3: decida o mapa']}}),
        'missing':E.frase_da_recusa('script_missing','x',{'steps_skeleton':[{'op':'remove_field','classes':'*','field':'fontes'},
                                                                             {'op':'retire_value','domain':'booleano','code':1}]}),
        'extra':E.frase_da_recusa('script_extra','x',{'steps':[2]}),
        'mismatch':E.frase_da_recusa('script_mismatch','x',{'from':{'version':'0.19.0'},'to':{'version':'0.20.0'},'expected':'0.20.0'}),
        # As formas finais da MOTOR (Desvios, fase 3).
        'invalid_motor':E.frase_da_recusa('script_invalid','x',{'errors':['passo 1 (narrow_allowed): falta map'],
                                                                'todo':[{'step':0,'op':'swap_domain','todo':'decida o destino de 1 (Sim)'}]}),
        'extra_motor':E.frase_da_recusa('script_extra','x',{'steps':[{'index':3,'op':'fill','class':'edgv.x','field':'y'}]}),
        'mismatch_motor':E.frase_da_recusa('script_mismatch','x',{'from':{'expected':'0.19.0','got':'0.18.0'},
                                                                  'to':{'expected':'0.20.0','got':'0.20.0'}}),
        'mismatch_modelo':E.frase_da_recusa('script_mismatch','x',{'from':{'expected':'0.19.0','got':'0.19.0'},
                                                                   'to':{'expected':'0.20.0','got':'0.20.0'},
                                                                   'model':{'expected':'EDGV Topo 2.0','got':'EDGV Orto 3.0'}}),
        'missing_motor':E.frase_da_recusa('script_missing','x',{'changes':[],'steps_skeleton':[
            {'op':'remove_field','classes':['edgv.infra_trecho_hidroviario_l'],'field':'situacao_fisica','todo':'motivo da perda (loss.reason)'}]}),
        # O renome de campo que o esqueleto do motor escreve sai pelo nome do passo (PASSOS).
        'missing_renome':E.frase_da_recusa('script_missing','x',{'changes':[],'steps_skeleton':[
            {'op':'rename_field','classes':['edgv.infra_trecho_hidroviario_l'],'field':'nome'}]}),
        'sem_detalhe':E.frase_da_recusa('script_invalid','O roteiro tem o todo do passo 0 (script_invalid)',{}),
    }
    check('fase3: script_invalid diz cada pendência todo com o passo, o alvo e o texto',
          'pendências: passo 0 (troca de domínio em '+FER+'.limite_legal): decida o Sim (1); revise o passo 2)' in frases['invalid'] and
          frases['invalid'].endswith('[script_invalid]') and 'pendências: passo 3: decida o mapa' in frases['invalid_resultado'],frases)
    check('fase3: script_missing (revisão destrutiva sem roteiro) diz os passos que faltam',
          'revisão destrutiva sem roteiro' in frases['missing'] and
          '(2 passos faltam: retirada de campo em *.fontes; retirada de valor do domínio)' in frases['missing'],frases['missing'])
    check('fase3: script_extra e script_mismatch com o passo a mais e o par de versões',
          '(passo a mais: passo 2)' in frases['extra'] and 'o roteiro vai de "0.19.0" para "0.20.0"' in frases['mismatch'],
          (frases['extra'],frases['mismatch']))
    check('rodada 2: script_mismatch de outra modelagem com o mesmo par diz as duas modelagens',
          '(o roteiro é da modelagem "EDGV Orto 3.0" e vai de "0.19.0" para "0.20.0", e a passagem é da "EDGV Topo 2.0", '
          'de "0.19.0" para "0.20.0")' in frases['mismatch_modelo'] and 'modelagem' not in frases['mismatch_motor'],
          (frases['mismatch_modelo'],frases['mismatch_motor']))
    check('fase3: as formas finais da MOTOR: os erros depois das pendências, o passo a mais com o índice, o par esperado e declarado',
          '(pendências: passo 0 (troca de domínio): decida o destino de 1 (Sim); erros: passo 1 (narrow_allowed): falta map)'
          in frases['invalid_motor'] and
          '(passo a mais: passo 3 (preenchimento de valor em edgv.x.y))' in frases['extra_motor'] and
          '(o roteiro vai de "0.18.0" para "0.20.0", e a passagem é de "0.19.0" para "0.20.0")' in frases['mismatch_motor'] and
          '(1 passo falta: retirada de campo em edgv.infra_trecho_hidroviario_l.situacao_fisica)' in frases['missing_motor'],
          {k:frases[k] for k in ('invalid_motor','extra_motor','mismatch_motor','missing_motor')})
    check('fase3: o passo de renome de campo que falta no roteiro sai pelo nome, nunca pelo op cru',
          '(1 passo falta: renome de campo em edgv.infra_trecho_hidroviario_l.nome)' in frases['missing_renome'] and
          'rename_field' not in frases['missing_renome'],frases['missing_renome'])
    amostra=E.amostra_da_recusa({'amostra':[{'classe':COB,'geocodigo':'g1','passo':0,'campo':'tipo','antes':'1','depois':'9999',
                                             'nao_integrada':True}]})
    check('fase3: a amostra do 409 do SAP 3.65.0 (nomes do SAP) vira linha do diálogo, com a legenda',
          [E.linha_perda(l) for l in amostra]==[(COB,'g1','tipo','1','9999','não integrada')] and
          E.amostra_da_recusa({'perdas':[]})==[] and E.texto_amostra(1,4)=='Amostra: 1 valor de 4, com o antes e o depois.',
          ([E.linha_perda(l) for l in amostra],E.texto_amostra(1,4)))
    check('fase3: o campo renomeado (rename_field) e o passo de fase 4 no resumo, pelo nome',
          E.resumo_mudancas([{'kind':'field_renamed'},{'kind':'field_renamed'}])=='2 campos renomeados' and
          'passo do roteiro de fase que o motor ainda não executa' in E.resumo_mudancas([{'kind':'script_step'}]),
          E.resumo_mudancas([{'kind':'field_renamed'},{'kind':'field_renamed'}]))
    check('fase3: sem o detalhe, a frase cai na mensagem do serviço, nunca em lista vazia',
          'pendências' not in frases['sem_detalhe'] and 'Mensagem do serviço: O roteiro tem o todo do passo 0.' in frases['sem_detalhe'],
          frases['sem_detalhe'])
    # Rodada 2 (achados 2 e 3 da revisão cruzada): o aceite cobre só a perda NÃO integrada.
    velha={'atualizacao_id':80,'total':2,'perdas':[{'classe':COB,'total':5},{'classe':FER,'total':2}],
           'amostra':[{'classe':COB,'geocodigo':'a','passo':0,'campo':'tipo','antes':'1','depois':'9999','nao_integrada':True},
                      {'classe':COB,'geocodigo':'b','passo':0,'campo':'tipo','antes':'1','depois':'9999','nao_integrada':True},
                      {'classe':COB,'geocodigo':'z','passo':0,'campo':'tipo','antes':'1','depois':'9999','nao_integrada':False}]}
    m=E.medida_do_aceite(velha)
    check('rodada 2: na forma da 3.65.0, o total do aceite manda, a classe vem da amostra filtrada, e a sobra é da base',
          m['total']==2 and m['por_classe']==[(COB,2)] and len(m['amostra'])==2 and
          m['base']=={'total':5,'por_classe':[(COB,3),(FER,2)],'por':None,'em':None,'motivo':None},m)
    sem_amostra=E.medida_do_aceite(dict(velha,amostra=[]))
    check('rodada 2: sem amostra que cubra o total, a classe do aceite não se sabe (nunca a da revisão inteira)',
          sem_amostra['total']==2 and sem_amostra['por_classe'] is None and sem_amostra['base']['total']==5 and
          sem_amostra['base']['por_classe'] is None,sem_amostra)
    nova=E.medida_do_aceite({'atualizacao_id':81,'total':2,'perdas':[{'classe':COB,'total':2}],'amostra':velha['amostra'][:2],
                             'ja_aceita_na_base':{'total':412,'perdas':[{'classe':FER,'total':412}],'por':'Cap Publicador',
                                                  'em':'2026-12-12T18:00:00Z','motivo':'Roteiro da EDGV'}})
    check('rodada 2: na forma nova, a perda do aceite e a da base (com quem, quando e o motivo) à parte',
          nova['total']==2 and nova['por_classe']==[(COB,2)] and nova['base']['total']==412 and nova['base']['por']=='Cap Publicador',nova)
    info=E.texto_perda_da_base(nova['base'])
    check('rodada 2: a informação da base diz o total, a classe, quem aceitou, a hora de Brasília e que não entra no aceite',
          info=='Só para informação: a revisão também perde 412 valores ('+FER+': 412) que vieram da base, e essa perda já foi '
                'aceita na publicação do modelo na base por Cap Publicador em 12/12/2026 15:00, com o motivo "Roteiro da EDGV". '
                'Ela não entra neste aceite nem nesta contagem.' and E.texto_perda_da_base(None)=='',info)
    check('rodada 2: a medida que compara o 409 de novo é a do aceite, não a da revisão',
          E.medida_da_perda(velha)==(2,[(COB,2)]) and E.medida_da_perda(dict(velha,perdas=[{'classe':COB,'total':6}]))==(2,[(COB,2)]),
          E.medida_da_perda(velha))
    so_base={'from_rev':1,'to_rev':2,'losses':{'total':412,'unintegrated':0,'by_class':{FER:412}}}
    lote={'from_rev':1,'to_rev':2,'losses':{'total':415,'unintegrated':3,'by_class':{FER:414,COB:1},'sample':[
        {'class':COB,'dsg_id':'c','step':0,'field':'tipo','before':'1','after':'9999','unintegrated':True},
        {'class':FER,'dsg_id':'f1','step':0,'field':'x','before':'1','after':'9999','unintegrated':True},
        {'class':FER,'dsg_id':'f2','step':0,'field':'x','before':'1','after':'9999','unintegrated':True},
        {'class':FER,'dsg_id':'f3','step':0,'field':'x','before':'1','after':'9999','unintegrated':False}]},
        'accepted_loss':{'by':'g','reason':'motivo do gerente','at':'2026-12-13T05:20:00Z'}}
    check('rodada 2: no relatório (lote), a régua é unintegrated: 0 sem aceite, 3 com a classe da amostra',
          E.medida_do_aceite(so_base)['total']==0 and E.medida_do_aceite(so_base)['base']['total']==412 and
          E.medida_do_aceite(lote)['total']==3 and E.medida_do_aceite(lote)['por_classe']==[(COB,1),(FER,2)] and
          E.medida_do_aceite(lote)['base']['por_classe']==[(FER,412)],(E.medida_do_aceite(so_base),E.medida_do_aceite(lote)))
    frases=(E.texto_perda_aceita(so_base,90),E.texto_perda_aceita(lote,91))
    check('rodada 2: a frase da subida nunca chama de aceita a perda da base, e a diz à parte',
          'Perda aceita' not in frases[0] and 'A revisão também perdeu 412 valores que vieram da base' in frases[0] and
          frases[1].startswith('Perda aceita: 3 valores ('+COB+': 1; '+FER+': 2), com o motivo "motivo do gerente". Recibo: '
                               'atualização do modelo nº 91;') and 'A revisão também perdeu 412 valores' in frases[1],frases)
    # A forma da SERVIDOR (rodada 2): a linha da trilha partida, `aceites` e a classe parcial.
    linha_sap={'id':93,'perdas_nao_integradas_medidas':3,'perdas':[{'classe':COB,'total':1},{'classe':FER,'total':1}],
               'amostra':lote['losses']['sample'][:2],'por_classe_parcial':True,
               'ja_aceita_na_base':{'total':412,'perdas':[{'classe':FER,'total':1}],'amostra':[],
                                    'aceites':[{'modelo_rev':3,'rotulo':'EDGV Topo 2.0 0.22.0','total':412,'motivo':'Roteiro',
                                                'por':'Cap Publicador','em':'2026-12-12T18:00:00Z'}]}}
    da_linha=E.medida_do_aceite(E.perda_da_linha(linha_sap))
    info=E.texto_perda_da_base(da_linha['base'])
    check('rodada 2: a linha da trilha do SAP: o total do aceite, a classe parcial calada, quem aceitou na base, e a classe da base só quando soma',
          E.perda_da_linha({'relatorio':{}}) is None and da_linha['total']==3 and da_linha['por_classe'] is None and
          info=='Só para informação: a revisão também perde 412 valores que vieram da base, e essa perda já foi aceita na '
                'publicação do modelo na base (r3, EDGV Topo 2.0 0.22.0: 412 valores por Cap Publicador em 12/12/2026 15:00, '
                'com o motivo "Roteiro"). Ela não entra neste aceite nem nesta contagem.',(da_linha,info))
    # Rodada 3: a classe exata do motor, a chave de decisão do SAP e os avisos de regra.
    exato={'from_rev':1,'to_rev':2,'losses':{'total':415,'unintegrated':3,'by_class':{FER:414,COB:1},
                                             'unintegrated_by_class':{FER:2,COB:1},'sample':[]}}
    m3=E.medida_do_aceite(exato)
    check('rodada 3: com unintegrated_by_class, a classe do aceite e a da base são exatas, sem amostra',
          m3['total']==3 and m3['por_classe']==[(COB,1),(FER,2)] and m3['base']['por_classe']==[(FER,412)] and
          E.medida_do_aceite(dict(exato,losses=dict(exato['losses'],unintegrated_by_class=None)))['por_classe'] is None,m3)
    check('rodada 3: a decisão do aceite é a chave exige_aceite do SAP; a medida só sem ela',
          E.exige_aceite({'exige_aceite':True},so_base) is True and E.exige_aceite({'exige_aceite':False},lote) is False and
          E.exige_aceite({},lote) is True and E.exige_aceite({},so_base) is False,
          (E.exige_aceite({'exige_aceite':True},so_base),E.exige_aceite({'exige_aceite':False},lote)))
    do_sap=[{'regra':'R-7','classe':FER,'campo':'limite_legal','codigo':'2','mensagem':'a regra R-7 lê o campo limite_legal'},
            {'regra':None,'classe':None,'campo':None,'codigo':None,'mensagem':'aviso do serviço anterior'}]
    do_motor={'rules':{'out_of_model':[],'warnings':[{'rule':'R-9','class':COB,'field':'tipo','code':'3','message':'msg R-9'},'texto solto']}}
    linha_aviso='Aviso de regra (não bloqueia): a regra R-7 lê o campo limite_legal (regra R-7; '+FER+'.limite_legal; código 2).'
    check('rodada 3: os avisos de regra do SAP e do relatório do motor, uma frase por aviso, que não bloqueia',
          E.avisos_de_regra({'avisos_de_regra':do_sap})==[linha_aviso,'Aviso de regra (não bloqueia): aviso do serviço anterior.'] and
          E.avisos_de_regra(do_motor)==['Aviso de regra (não bloqueia): msg R-9 (regra R-9; '+COB+'.tipo; código 3).',
                                        'Aviso de regra (não bloqueia): texto solto.'] and
          E.avisos_de_regra({'rules':{'warnings':[]}})==[],E.avisos_de_regra({'avisos_de_regra':do_sap}))
    resumo3=E.resumo_relatorio(dict(exato,dry_run=True),avisos=do_sap[:1])
    frase3=E.frase_subida(1,2,None,dict(exato,**do_motor),'lote')
    check('rodada 3: o resumo da simulação e a frase da subida levam os avisos de regra',
          linha_aviso in resumo3 and 'Aviso de regra (não bloqueia): msg R-9' in frase3 and
          'Aviso de regra' not in E.frase_subida(1,2,None,exato,'lote'),(resumo3,frase3))
    resposta=E.modelo_da_resposta({'modelo':{'de':1,'para':2,'relatorio':{},'avisos_de_regra':do_sap[:1]}})
    check('rodada 3: a resposta do Atualizar com avisos_de_regra chega à frase do operador',
          linha_aviso in E.frase_da_resposta({'modelo':{'de':1,'para':2,'relatorio':{},'avisos_de_regra':do_sap[:1]}}),resposta)
    check('rodada 2: o cabeçalho da finalização do campo diz de quem é a edição',
          'da atividade levada a campo se perde' in E.texto_perdas(1,1,'Finalizar com o servidor',True,'da atividade levada a campo') and
          'Finalizar com o servidor' in E.SAIDA_PERDA_NAO_ACEITA and 'Devolver campo' in E.SAIDA_PERDA_NAO_ACEITA,
          E.texto_perdas(1,1,'Finalizar com o servidor',True,'da atividade levada a campo'))
    # A coluna "Perda aceita" do Gerente (pedido da PLUGINS nos Desvios da fase 3).
    linha={'papel':'atividade','perdas_aceitas':[
        {'atualizacao_id':78,'de':1,'para':2,'total':3,'por_classe':[{'classe':FER,'total':3}],'motivo':'O Sim vai a 9999',
         'por':'Cb Silva','em':'2026-12-13T05:10:00Z','origem':'atualizar'},
        {'atualizacao_id':80,'de':2,'para':3,'total':1,'por_classe':[{'classe':COB,'total':1}],'motivo':'tira fontes',
         'por':'Sd Souza','em':'2026-12-13T15:00:00Z','origem':'finalizar'}]}
    colunas=(E.coluna_perda(linha),E.coluna_perda({'papel':'atividade','perdas_aceitas':[]}),E.coluna_perda({'papel':'atividade'}),
             E.coluna_perda({'papel':'base'}),E.coluna_perda({'papel':'lote','aceite_perda_motivo':'motivo solto','perdas_nao_integradas':2}))
    check('fase3: a coluna Perda aceita soma os aceites, diz quem aceitou por último e o "não informada" sem a chave',
          colunas==('4 valores, por Sd Souza (2 aceites)','','não informada','','2 valores'),colunas)
    dica=E.dica_perda(linha)
    check('fase3: a dica diz cada aceite com a revisão, quem, a hora de Brasília, a classe, o motivo e o recibo',
          dica.split('\n')[0]=='r1 para r2: 3 valores perdidos, aceita por Cb Silva em 13/12/2026 02:10 ('+FER+': 3). '
                               'Motivo: "O Sim vai a 9999". Recibo: atualização do modelo nº 78.' and
          '13/12/2026 12:00' in dica.split('\n')[1],dica)


def provar_fase4(E,Q):
    """Fase 4 (classe e geometria, 4.13.0): o destino das classes pelos três caminhos (a chave
    do SAP, os passos do roteiro ou do relatório e os `changes`, com o `class_renamed` na
    forma da MOTOR), a medida de identidade (regra 15) do objeto `identity` do motor e da
    forma do pedido, à parte dos valores e com o por classe que soma o total (regra 13), os
    textos da camada que segue a classe ou sai, o resumo da simulação do lote, a coluna do
    Gerente e a consulta com antecessora e sucessora."""
    COB='edgv.cobter_massa_dagua_a'; NOVA='edgv.cobter_massa_agua_a'; FER='edgv.infra_ferrovia_l'; HID='edgv.hid_trecho_drenagem_l'
    do_sap={'classes_destino':[{'classe':COB,'acao':'renomeada','para':[NOVA]},
                               {'classe':FER,'acao':'transferida','para':[HID],'motivo':'classe extinta'}]}
    passos={'steps':[{'index':0,'op':'rename_class','from':COB,'to':NOVA},
                     {'index':1,'op':'retire_class','class':FER,'disposition':'deprecate','reason':'classe extinta na EDGV'},
                     {'index':2,'op':'split_class','from':HID,'rules':[{'when':{'field':'tipo','in':[1]},'to':'edgv.a_l'}],
                      'else':{'to':'edgv.b_l'},'reason':'dividida pela EDGV'},
                     {'index':3,'op':'merge_classes','from':['edgv.x_a','edgv.y_a'],'to':'edgv.y_a','reason':'fundidas pela EDGV'},
                     {'index':4,'op':'change_geometry','class':'edgv.p_p','to':'MultiPoint','rule':'wrap'}]}
    # O passo como o relatório do motor o traz (Desvios da MOTOR): `from` e `to` em listas.
    do_relatorio={'steps':[{'index':0,'op':'rename_class','from':[COB],'to':[NOVA]},
                           {'index':1,'op':'retire_class','from':[FER],'to':[HID],'disposition':'transfer'},
                           {'index':2,'op':'split_class','from':[HID],'to':['edgv.a_l','edgv.b_l']}]}
    mudancas={'changes':[{'kind':'class_renamed','class':NOVA,'detail':COB},
                         {'kind':'class_retired','class':FER,'detail':{'disposition':'transfer','to':HID}},
                         {'kind':'geometry_changed','class':'edgv.p_p','field':'geom','detail':{'to':'MultiPoint','rule':'wrap'}}]}
    d1=E.destinos_de_classe(do_sap); d2=E.destinos_de_classe(passos); d3=E.destinos_de_classe(mudancas)
    d4=E.destinos_de_classe(do_relatorio)
    check('fase4: o destino das classes pela chave do SAP, pelos passos do roteiro e do relatório e pelos changes',
          d1[COB]=={'acao':'renomeada','para':[NOVA],'motivo':None} and d1[FER]['acao']=='transferida' and
          d2[COB]['acao']=='renomeada' and d2[FER]=={'acao':'retirada','para':[],'motivo':'classe extinta na EDGV'} and
          d2[HID]=={'acao':'dividida','para':['edgv.a_l','edgv.b_l'],'motivo':'dividida pela EDGV'} and
          d2['edgv.x_a']['acao']=='fundida' and 'edgv.y_a' not in d2 and
          d4[COB]['para']==[NOVA] and d4[FER]=={'acao':'transferida','para':[HID],'motivo':None} and
          d4[HID]['para']==['edgv.a_l','edgv.b_l'] and
          d3[COB]=={'acao':'renomeada','para':[NOVA],'motivo':None} and NOVA not in d3 and
          d3[FER]=={'acao':'transferida','para':[HID],'motivo':None} and
          E.destinos_de_classe(dict(passos,**do_sap))==d1 and E.destinos_de_classe({})=={},(d1,d2,d3,d4))
    check('fase4: o tipo geométrico trocado pelo passo e pelo change',
          E.geometrias_trocadas(passos)=={'edgv.p_p':{'para':'MultiPoint','regra':'wrap'}}==E.geometrias_trocadas(mudancas),
          E.geometrias_trocadas(passos))
    identidade={'total':6,'by_class':{COB:5,FER:1},'reclassified':3,'reclassified_by_class':{COB:{HID:3}},
                'deprecated':2,'deprecated_by_class':{COB:2},'split':1,'split_by_class':{FER:1},
                'without_destination':0,'without_destination_by_class':{},'unintegrated':1,'unintegrated_by_class':{COB:1},'sample':[]}
    m_motor=E.medida_identidade({'losses':{'total':0},'identity':identidade})
    m_sap=E.medida_identidade({'relatorio':{'identity':identidade}})
    m_pedido=E.medida_identidade({'reclassificadas':{'total':5,'por_classe':[{'de':COB,'para':HID,'total':5}]},
                                  'sem_destino':{'total':2,'por_classe':[{'classe':FER,'total':2}]}})
    m_torta=E.medida_identidade({'identity':dict(identidade,by_class={COB:4})})
    check('fase4: a medida de identidade do motor (`identity`), do SAP e da forma do pedido',
          m_motor==m_sap and m_motor['total']==6 and m_motor['por_classe']==[(COB,5),(FER,1)] and
          m_motor['por_destino']==[(COB,HID,3)] and m_motor['depreciadas_por_classe']==[(COB,2)] and
          m_motor['divididas_por_classe']==[(FER,1)] and m_motor['nao_integradas']==1 and
          m_pedido['total']==7 and m_pedido['sem_destino_por_classe']==[(FER,2)] and
          E.medida_identidade({'identity':dict(identidade,total=0,reclassified=0,deprecated=0,split=0)}) is None and
          E.medida_identidade({'losses':{'total':3}}) is None,(m_motor,m_pedido))
    # A forma do SAP 3.66.0 (`identidade.contagem`, Desvios da SERVIDOR na fase 4).
    sap={'total':5,'mudam_de_classe':4,'reclassificadas':3,'divididas':1,'depreciadas':1,'sem_destino':0,'nao_integradas':0,
         'perdem_valor':0,'classes_renomeadas':[{'de':COB,'para':NOVA}],
         'por_classe':[{'classe':HID,'total':4,'para':[{'classe':'edgv.a_l','total':3}],'depreciadas':0,'divididas':1,'sem_destino':0},
                       {'classe':FER,'total':1,'para':[],'depreciadas':1,'divididas':0,'sem_destino':0}],
         'nao_integradas_por_classe':[],'por_passo':[],
         'amostra':[{'passo':1,'op':'split_class','classe':HID,'geocodigo':'g-9','destino':'reclassified','para':'edgv.a_l'},
                    {'passo':2,'op':'retire_class','classe':FER,'geocodigo':'g-7','destino':'deprecated','para':None}]}
    m_sap366=E.medida_identidade({'identidade':sap})
    texto366=E.texto_identidade(m_sap366)
    fora=E.texto_identidade(E.medida_identidade({'identidade':dict(sap,amostra=[{'classe':'edgv.outra','geocodigo':'g'}])}))
    check('fase4: a medida da chave `identidade` do SAP 3.66.0: total, por classe, por desfecho, o renome à parte e a amostra do mesmo conjunto',
          m_sap366['total']==5 and m_sap366['por_classe']==[(HID,4),(FER,1)] and m_sap366['por_destino']==[(HID,'edgv.a_l',3)] and
          m_sap366['divididas_por_classe']==[(HID,1)] and m_sap366['depreciadas_por_classe']==[(FER,1)] and
          texto366=='Feições, à parte dos valores: 5 feições saem da classe em que estão ('+HID+': 4; '+FER+': 1): 3 mudam de '
                    'classe, com a linhagem ('+HID+' para edgv.a_l: 3); 1 se deprecia, com o motivo ('+FER+': 1); 1 se corta em '
                    'partes ('+HID+': 1). À parte, sem aceite, o renome (a mesma feição e o mesmo geocódigo): '+COB+' para '+NOVA+
                    '. Nada disso acontece sem o aceite, e cada uma fica no recibo da atualização. Amostra (2 de 5): '+HID+
                    ' g-9 muda de classe (edgv.a_l); '+FER+' g-7 se deprecia.' and
          fora.endswith('A amostra que veio não é do mesmo conjunto do total e não se mostra.') and
          E.medida_identidade({'identidade':dict(sap,total=0,reclassificadas=0,divididas=0,depreciadas=0)}) is None,(m_sap366,texto366))
    pacote=E.destinos_de_classe({'classes_retiradas':[{'classe':COB,'op':'split_class','para':['edgv.a_l'],'modelo_rev':3},
                                                      {'classe':FER,'op':'retire_class','para':[],'modelo_rev':3},
                                                      {'classe':HID,'op':'retire_class','para':['edgv.x_l'],'modelo_rev':3}]})
    check('fase4: o destino pelo pacote do SAP 3.66.0 (`classes_retiradas`) e a frase das camadas carregadas',
          pacote=={COB:{'acao':'dividida','para':['edgv.a_l'],'motivo':None},FER:{'acao':'retirada','para':[],'motivo':None},
                   HID:{'acao':'transferida','para':['edgv.x_l'],'motivo':None}} and
          E.texto_camadas_carregadas(['a_l','b_l'])=='As feições passaram às camadas a_l, b_l, carregadas com o estilo e o '
                                                    'menu que o SAP mandou.' and E.texto_camadas_carregadas([])=='',pacote)
    check('fase4: o por classe que não soma o total não vale (regra 13)',
          m_torta['por_classe'] is None and m_torta['total']==6,m_torta)
    ident=E.texto_identidade(m_motor)
    check('fase4: as feições à parte dos valores, rotuladas, por desfecho e por classe',
          ident=='Feições, à parte dos valores: 6 feições saem da classe em que estão ('+COB+': 5; '+FER+': 1): 3 mudam de '
                 'classe, com a linhagem ('+COB+' para '+HID+': 3); 2 se depreciam, com o motivo ('+COB+': 2); 1 se corta em '
                 'partes ('+FER+': 1). Destas, 1 tem edição deste clone ainda não integrada. Nada disso acontece sem o aceite, '
                 'e cada uma fica no recibo da atualização.' and E.texto_identidade(None)=='' and
          '(por classe, não informado)' in E.texto_identidade(m_torta),ident)
    cabeca=E.texto_perdas(0,0,'Atualizar',True,False,False,m_motor)
    check('fase4: sem valor perdido e com feição que sai da classe, o cabeçalho pede o aceite pelas feições',
          cabeca.startswith('Nada mudou ainda. Nenhum valor de edição se perde, mas a revisão nova do modelo muda feições') and
          'não mandou a medida' not in cabeca and 'não mandou a medida' in E.texto_perdas(0,0),cabeca)
    relatorio=dict(passos,from_rev=3,to_rev=4,dry_run=True,losses={'total':0,'unintegrated':0},identity=identidade)
    resumo=E.resumo_relatorio(relatorio)
    check('fase4: o resumo da simulação do lote diz o destino das classes, o tipo geométrico e as feições',
          any(l.startswith('Classes: a classe '+COB+' foi renomeada para '+NOVA+'; ') for l in resumo) and
          'Tipo geométrico: edgv.p_p para MultiPoint (wrap).' in resumo and ident in resumo and
          any('troca de geometria' in l for l in resumo),resumo)
    camadas=E.texto_camadas_de_classe({'cobter_massa_dagua_a':{'classe':{'acao':'renomeada','de':COB,'para':[NOVA]}},
                                      'infra_ferrovia_l':{'classe':{'acao':'retirada','de':FER,'para':[]},'remover':True},
                                      'p_p':{'geometria':{'de':'Point','para':'MultiPoint'},'recriada':True},
                                      'q_a':{'precisao':{'de':'source','para':'degrees7-v1'}},
                                      'r_a':{'classe':{'acao':'retirada','de':'edgv.r_a','para':[]},'recusa':'parada'}})
    check('fase4: a frase das camadas que seguiram a classe, saíram, se recriaram ou mudaram de precisão',
          'A camada cobter_massa_dagua_a segue: a classe '+COB+' foi renomeada para '+NOVA in camadas and
          'A camada infra_ferrovia_l saiu do projeto: a classe '+FER+' saiu do modelo.' in camadas and
          'A camada p_p foi recriada com o tipo geométrico novo (Point para MultiPoint).' in camadas and
          'passou à precisão degrees7-v1' in camadas and 'r_a' not in camadas,camadas)
    parada=E.texto_classe_saiu_pendente('infra_ferrovia_l',FER,{'acao':'transferida','para':[HID]},4)
    check('fase4: a camada com edição cuja classe saiu diz o que houve, que nada se grava e a saída',
          'O modelo do clone (r4) mudou a classe da camada infra_ferrovia_l: a classe '+FER+' saiu do modelo, e as feições '
          'passaram para '+HID+'.' in parada and 'nada se grava em classe que deixou de existir' in parada and
          'Saída:' in parada,parada)
    linha={'papel':'lote','classes_destino':do_sap['classes_destino']}
    check('fase4: a coluna do Gerente diz as classes renomeadas e as que saíram, e o fim da subida diz o que conferir',
          E.coluna_classes(linha)=='renomeadas: '+COB+' para '+NOVA+'; saíram: '+FER+' (retirada e transferida em '+HID+')' and
          E.coluna_classes({'papel':'lote'})=='' and
          E.coluna_classes(linha)!=E.coluna_classes({'papel':'lote','classes_destino':[]}),E.coluna_classes(linha))
    # A linha da publicação do SAP 3.66.0 (`identidade`: o que o SAP acompanhou e o que ficou para trás).
    publicacao={'id':31,'estado':'publicada','rotulo_para':'EDGV 0.22.0','modelo_rev_para':4,'pedida_em':'2026-12-13T15:00:00Z',
                'identidade':{'mudam_de_classe':5,'renomeadas':5,'reclassificadas':0,'sem_destino':0,
                              'acompanhado':{'renomes':[{'de':COB,'para':NOVA}],'camadas':1,'estilos':2,'definicoes':3,
                                             'para_tras':[{'tabela':'public.layer_styles','id':7,'nome':'padrao','classe':COB,
                                                           'motivo':'abra a camada pelo nome novo e salve o estilo de novo'}]},
                              'avisos_retirada':[{'classe':FER,'o_que_fazer':'A classe '+FER+' sai do modelo e é camada de 1 subfase(s).'}]}}
    gerente=E.texto_classes_para_o_gerente(publicacao)
    base=E.texto_publicacao({'modelo_rev':4,'rotulo':'EDGV 0.22.0','publicacoes':[publicacao]})
    check('fase4: o Acompanhar Versionamento diz a classe renomeada, o que o SAP acompanhou, o que ficou para trás e o aviso',
          gerente=='Classes do modelo: a classe '+COB+' foi renomeada para '+NOVA+'. O SAP passou ao nome novo 1 camada(s), '
                   '2 estilo(s) e 3 definição(ões) (menus, regras, temas, apelidos, colunas ocultas e fluxos). Ficou para o '
                   'gerente: public.layer_styles nº 7 "padrao" ('+COB+'): abra a camada pelo nome novo e salve o estilo de novo. '
                   'A classe '+FER+' sai do modelo e é camada de 1 subfase(s).' and gerente in base and
          E.texto_classes_para_o_gerente({'estado':'publicada'})=='',(gerente,base))
    dados=E.perda_da_linha({'id':9,'perdas_nao_integradas_medidas':0,'ja_aceita_na_base':{'total':0},
                            'identidade':{'total':6,'mudam_de_classe':6,'reclassificadas':6,'por_classe':[]}})
    check('fase4: a linha da trilha leva a medida de identidade ao diálogo do lote',
          (E.medida_identidade(dados) or {}).get('total')==6,dados)
    # Achado 9 da revisão cruzada: a recusa repetida com os mesmos valores e outra identidade
    # (o campo criou mais uma feição na classe que saiu) é medida nova; a amostra não conta.
    def recusa(n,amostra):
        return {'perdas':{'total':2,'por_classe':[{'classe':COB,'total':2}]},
                'identidade':{'total':n,'mudam_de_classe':n,'sem_destino':n,'nao_integradas':n-2,
                              'por_classe':[{'classe':FER,'total':n,'sem_destino':n}],
                              'amostra':[{'classe':FER,'geocodigo':'g-'+str(i),'destino':'sem_destino'} for i in amostra]}}
    a,b,c=recusa(3,[1,2]),recusa(4,[1,2]),recusa(3,[2,3])
    check('fase4: a medida que decide perguntar de novo inclui a identidade, sem a amostra (achado 9)',
          E.medida_da_perda(a)==E.medida_da_perda(b) and E.medida_para_comparar(a)!=E.medida_para_comparar(b)
          and E.medida_para_comparar(a)==E.medida_para_comparar(c),(E.medida_para_comparar(a),E.medida_para_comparar(b)))
    consulta={'classe':HID,'geocodigo':'g-2','estado':None,
              'linhagem':{'antecessoras':[{'classe':COB,'geocodigo':'g-1','tipo':'other'}],'sucessoras':[]}}
    check('fase4: a consulta da feição diz a antecessora e a sucessora da migração, e a atribuição `model`',
          Q.resumo(consulta)==HID+' · g-2 · sem evento de qualidade · antecessora '+COB+' g-1' and
          Q.ATRIBUICOES.get('model')=='migração do modelo',Q.resumo(consulta))


def provar_linha(E):
    """Linha de produção editável (4.14.0, SAP 3.67.0): o `permissoes` da resposta, no topo
    de `dados` (Atualizar) e em `dados.versionamento` (Finalizar); a lista só quando a
    permissão do clone mudou; a classe com e sem o schema; e as frases da escrita perdida
    (quais classes e por quê, as camadas travadas, a com edição não salva e a saída, a que
    voltou a aceitar edição, o Finalizar e o aviso do SAP sem repetir). Reprova a 4.13.0
    (as funções não existem: o grupo sai com exceção)."""
    COB='edgv.cobter_massa_dagua_a'; EXT='edgv.infra_extra_p'
    atualizar={'repo_id':'r1','permissoes':{'mudou':True,'somente_leitura':[COB,EXT],'aviso':None}}
    finalizar={'versionamento':{'repositorio_id':'r1','permissoes':{'mudou':True,'somente_leitura':[{'schema':'edgv','nome':'cobter_massa_dagua_a'}]}}}
    check('linha: o permissoes do Atualizar (topo) e do Finalizar (versionamento); None sem a chave',
          E.permissoes_da_resposta(atualizar)==atualizar['permissoes'] and
          E.permissoes_da_resposta(finalizar)==finalizar['versionamento']['permissoes'] and
          E.permissoes_da_resposta({'repo_id':'r1'}) is None and E.permissoes_da_resposta(None) is None,
          (E.permissoes_da_resposta(atualizar),E.permissoes_da_resposta(finalizar)))
    check('linha: as classes sem escrita só quando a permissão mudou, na forma de texto e de objeto',
          E.classes_sem_escrita(atualizar['permissoes'])==[COB,EXT] and
          E.classes_sem_escrita(E.permissoes_da_resposta(finalizar))==[COB] and
          E.classes_sem_escrita({'mudou':False,'somente_leitura':[COB]})==[] and E.classes_sem_escrita(None)==[],
          (E.classes_sem_escrita(atualizar['permissoes']),E.classes_sem_escrita(E.permissoes_da_resposta(finalizar))))
    # O ESTADO (achado da revisão cruzada): o pedido que mudou a permissão pode se
    # perder, e o Atualizar seguinte vem com `mudou` falso e o estado.
    estado={'mudou':False,'somente_leitura':[],'somente_leitura_atual':[COB],'aviso':None}
    check('linha: as classes sem escrita agora, mudando ou não, e [] sem a chave',
          E.classes_sem_escrita_atual(estado)==[COB] and E.classes_sem_escrita(estado)==[] and
          E.classes_sem_escrita_atual(atualizar['permissoes'])==[] and E.classes_sem_escrita_atual(None)==[],
          E.classes_sem_escrita_atual(estado))
    check('linha: a classe casa com e sem o schema, e não casa com outra',
          E.classe_da_lista('cobter_massa_dagua_a',[COB]) and E.classe_da_lista(COB,['cobter_massa_dagua_a']) and
          not E.classe_da_lista('cobter_massa_dagua_l',[COB]) and not E.classe_da_lista(COB,[]))
    uma=E.texto_somente_leitura([COB],travadas=['cobter_massa_dagua_a'])
    check('linha: uma classe, a camada travada, o porquê e que o salvo integra',
          uma==('A classe cobter_massa_dagua_a ficou somente leitura neste clone: o gerente a tirou desta subfase da linha '
                'de produção, e nada mais se grava nela. O que você já tinha salvo continua e integra no Finalizar. A camada '
                'cobter_massa_dagua_a saiu do modo de edição e está somente leitura no QGIS.'),uma)
    duas=E.texto_somente_leitura([COB,EXT],travadas=['cobter_massa_dagua_a'],pendentes=['infra_extra_p'])
    check('linha: duas classes no plural, e a camada com edição não salva fica com ela, com a saída',
          duas.startswith('As classes cobter_massa_dagua_a, infra_extra_p ficaram somente leitura neste clone: o gerente as '
                          'tirou desta subfase') and
          'A camada infra_extra_p tem edição não salva, que não se grava mais: ela fica na tela, e o salvamento recusa antes '
          'de enviar. Copie para outra camada o que quiser aproveitar e descarte a edição; descartada, a camada fica somente '
          'leitura.' in duas,duas)
    volta=E.texto_somente_leitura([],liberadas=['cobter_massa_dagua_a'])
    check('linha: a camada que volta a aceitar edição, sem frase de classe perdida',
          volta=='A camada cobter_massa_dagua_a voltou a aceitar edição: o gerente pôs a classe de novo nesta subfase.',volta)
    fim=E.texto_somente_leitura([COB],quando='finalizar')
    check('linha: no Finalizar, somente leitura antes de integrar, e o salvo integrou',
          fim==('A classe cobter_massa_dagua_a ficou somente leitura no clone antes de integrar: o gerente a tirou desta '
                'subfase da linha de produção. O que você já tinha salvo nela integrou.'),fim)
    aviso='A subfase não edita mais edgv.cobter_massa_dagua_a.'
    com=E.texto_somente_leitura([COB],aviso=aviso); repetido=E.texto_somente_leitura([COB],aviso='somente leitura neste clone')
    # O aviso SOZINHO aparece (achado da revisão cruzada): é a recusa do motor, e a
    # camada tirada continua editável. Reprova a entrega da frente, que o calava.
    check('linha: o aviso do SAP no fim, sem repetir o que a frase já diz, e sozinho sem classe',
          com.endswith(' '+aviso) and repetido.count('somente leitura neste clone')==1 and
          E.texto_somente_leitura([],aviso=aviso)==aviso and E.texto_somente_leitura([])=='',(com,repetido))
    pendente=E.texto_sem_escrita_pendente('infra_extra_p')
    check('linha: a recusa do salvamento da camada pendente diz o porquê e a saída',
          'A classe da camada infra_extra_p ficou somente leitura neste clone' in pendente and 'Saída: copie' in pendente and
          'descartada, ela fica somente leitura' in pendente,pendente)


def provar_parte(M):
    """Uma parte por feição (decisão do chefe da DGEO de 2026-12-16): o que o salvamento
    divide e como diz a recusa, sem QGIS."""
    a=[[[0,0],[1,0],[1,1],[0,1],[0,0]]]; b=[[[2,0],[3,0],[3,1],[2,1],[2,0]]]; c=[[[4,0],[5,0],[5,1],[4,1],[4,0]]]
    duas=M.split_parts({'type':'MultiPolygon','coordinates':[a,b]})
    check('parte: o MultiPolygon de duas partes vira dois MultiPolygon de uma, na ordem',
          duas==[{'type':'MultiPolygon','coordinates':[a]},{'type':'MultiPolygon','coordinates':[b]}],duas)
    linhas=M.split_parts({'type':'MultiLineString','coordinates':[[[0,0],[1,1]],[[2,2],[3,3]],[[4,4],[5,5]]]})
    check('parte: a MultiLineString de três partes vira três, cada uma no mesmo tipo',
          [g['type'] for g in linhas or []]==['MultiLineString']*3 and [len(g['coordinates']) for g in linhas]==[1,1,1],linhas)
    pontos=M.split_parts({'type':'MultiPoint','coordinates':[[0,0],[1,1]]})
    check('parte: o MultiPoint de dois pontos vira dois',
          pontos==[{'type':'MultiPoint','coordinates':[[0,0]]},{'type':'MultiPoint','coordinates':[[1,1]]}],pontos)
    colecao=M.split_parts({'type':'GeometryCollection','geometries':[{'type':'Point','coordinates':[0,0]},
                                                                     {'type':'Point','coordinates':[1,1]}]})
    check('parte: a coleção de dois membros vira duas coleções de um',
          [len(g['geometries']) for g in colecao or []]==[1,1],colecao)
    nada=[M.split_parts(g) for g in ({'type':'MultiPolygon','coordinates':[c]},{'type':'Polygon','coordinates':a},
                                     {'type':'MultiPolygon','coordinates':[]},None,'texto')]
    check('parte: nada a dividir no Multi de uma parte, na simples, na vazia, na nula e no que não é geometria',
          nada==[None]*5,nada)
    motivo=M.split_reason(3)
    check('parte: o motivo da divisão de feição existente diz as partes e a regra, e é o mesmo em toda tentativa',
          motivo==M.split_reason(3) and '3 partes' in motivo and 'uma parte por feição' in motivo and motivo!=M.split_reason(2),motivo)
    check('parte: a recusa é reconhecida pelo código do erro ou pelo de uma violação, e só por ele',
          M.is_multipart_refusal('multipart_not_allowed') and
          M.is_multipart_refusal('refused',[{'code':'domain'},{'code':'multipart_not_allowed'}]) and
          not M.is_multipart_refusal('refused',[{'code':'domain'}]) and not M.is_multipart_refusal(None,None),
          [M.MULTIPART])
    check('parte: a dica diz o que fazer (dividir pelo painel ou apagar as partes a mais) e salvar de novo',
          'Dividir feição' in M.MULTIPART_HINT and 'partes a mais' in M.MULTIPART_HINT and 'salve de novo' in M.MULTIPART_HINT,
          M.MULTIPART_HINT)
    spec={'name':'edgv.cobter_area_a','fields':[{'name':'nome','kind':'text'}]}
    lidas=[M.class_rules(doc,{},spec).single_part for doc in ({'single_part':True},{},{'single_part':False},{'single_part':'true'})]
    check('parte: ClassRules.single_part só com o true do documento',lidas==[True,False,False,False],lidas)


def rodar():
    RESULTS.clear()
    m=carregar()
    for nome,funcao in (('parte',lambda:provar_parte(m['model'])),
                        ('linha',lambda:provar_linha(m['evolucao'])),
                        ('fase3',lambda:provar_fase3(m['evolucao'])),
                        ('fase4',lambda:provar_fase4(m['evolucao'],m['qualidade'])),
                        ('fase2',lambda:provar_fase2(m['evolucao'],m['qualidade'],m['model'])),
                        ('frases',lambda:provar_frases(m['evolucao'])),
                        ('kinds',lambda:provar_kinds(m['evolucao'])),
                        ('arquivo',lambda:provar_arquivo(m['evolucao'],tempfile.mkdtemp(prefix='prova_modelo_'))),
                        ('servico',lambda:provar_servico(m['evolucao'],m['client'],m['model']))):
        try: funcao()
        except Exception:
            check('grupo '+nome+' sem exceção',False,traceback.format_exc())
    return m,list(RESULTS)


def degradacoes(m):
    """Versões erradas plausíveis da saída real, uma por vez (a prova tem de reprovar cada uma)."""
    E=m['evolucao']; M=m['model']; Q=m['qualidade']
    # Uma parte por feição (2026-12-16): a divisão que não divide, a que perde a última parte,
    # a que muda o tipo para o simples, o motivo com o número variável fora, a recusa não reconhecida.
    yield 'parte: nada se divide',M,'split_parts',lambda geometry:None
    yield 'parte: a última parte se perde',M,'split_parts',\
        (lambda orig:lambda geometry:(orig(geometry) or [None])[:-1] or None)(M.split_parts)
    yield 'parte: a parte no tipo simples',M,'split_parts',\
        (lambda orig:lambda geometry:[{'type':g['type'][5:],'coordinates':g['coordinates'][0]} if g.get('type','').startswith('Multi') else g
                                      for g in orig(geometry)] if orig(geometry) else None)(M.split_parts)
    yield 'parte: o motivo sem o número de partes',M,'split_reason',lambda parts:'Divisão ao salvar.'
    yield 'parte: a recusa só pelo código do erro',M,'is_multipart_refusal',lambda code,violations=():code==M.MULTIPART
    # Linha de produção editável (4.14.0): o permissoes lido só do topo (perde o do
    # Finalizar), a lista sem olhar `mudou`, a classe só pelo nome inteiro, a frase sem o
    # porquê e a camada pendente dita como travada.
    yield 'linha: permissoes lido só do topo de dados',E,'permissoes_da_resposta',\
        lambda dados:(dados or {}).get('permissoes') if isinstance((dados or {}).get('permissoes'),dict) else None
    yield 'linha: classes sem escrita sem olhar mudou',E,'classes_sem_escrita',\
        lambda permissoes:E._lista_classes((permissoes or {}).get('somente_leitura'))
    yield 'linha: o estado ignorado (só a mudança)',E,'classes_sem_escrita_atual',lambda permissoes:[]
    yield 'linha: classe só pelo nome inteiro',E,'classe_da_lista',lambda classe,lista:str(classe) in [str(c) for c in lista or []]
    yield 'linha: a frase sem o porquê nem as camadas',E,'texto_somente_leitura',\
        lambda classes,travadas=(),pendentes=(),liberadas=(),aviso=None,quando='atualizar':\
            ('Camadas somente leitura: '+', '.join(classes)+'.') if classes else ''
    yield 'linha: a recusa do salvamento sem a saída',E,'texto_sem_escrita_pendente',\
        lambda camada:'A camada '+camada+' está somente leitura.'
    # Fase 3 (4.12.0): o cabeçalho e a recusa da 4.11.0, a perda aceita da 4.11.0 (só a
    # contagem, sem classe nem recibo), o recibo calado, as recusas do roteiro sem o
    # detalhe, os passos calados, a coluna sem o "não informada" e a dica em UTC.
    yield 'fase3: o cabeçalho da 4.11.0 (sem a medida antes)',E,'texto_perdas',\
        lambda total,mostradas,acao='Atualizar',por_classe=False,gerente=False,mudou=False:\
            str(total)+' valores de edições não integradas se perdem na revisão nova do modelo. O "'+acao+'" só segue com o aceite.'
    yield 'fase3: a recusa do aceite sem a medida e sem a saída',E,'texto_perda_nao_aceita',\
        lambda dados=None,acao='Atualizar':E.PERDA_NAO_ACEITA
    yield 'fase3: a recusa do aceite com a saída do Atualizar no Finalizar',E,'SAIDA_PERDA_NAO_ACEITA',\
        {'Atualizar':E.SAIDA_PERDA_NAO_ACEITA['Atualizar']}
    yield 'fase3: a medida pela contagem de linhas (as linhas do motor e a contagem do SAP iguais)',E,'medida_da_perda',\
        lambda dados:(E.perdas_da_recusa(dados)[1],[])
    yield 'fase3: a perda aceita da 4.11.0 (só a contagem)',E,'texto_perda_aceita',\
        lambda relatorio,recibo=None,motivo=None:(str(E.total_perdas(relatorio))+' valores perdidos ficaram no recibo, com o motivo do aceite.'
                                                  if E.total_perdas(relatorio) else '')
    yield 'fase3: o recibo calado na resposta do SAP',E,'modelo_da_resposta',\
        (lambda orig:lambda dados:dict(orig(dados),atualizacao_id=None) if orig(dados) else None)(E.modelo_da_resposta)
    yield 'fase3: a perda por classe com a classe zerada',E,'perdas_do_relatorio',\
        lambda relatorio:[{'classe':c,'total':n} for c,n in sorted((((relatorio or {}).get('losses') or {}).get('by_class') or {}).items())]
    yield 'fase3: as recusas do roteiro sem o detalhe',E,'_detalhe_roteiro',lambda codigo,dados:''
    yield 'fase3: o detalhe do roteiro sem a reserva da mensagem do serviço',E,'COM_DETALHE',\
        tuple(c for c in E.COM_DETALHE if not c.startswith('script_'))
    yield 'fase3: os passos do roteiro calados',E,'resumo_passos',lambda relatorio:''
    def r1(orig):
        def medida(fonte):
            m=orig(fonte)
            f=fonte if isinstance(fonte,dict) else {}
            if isinstance(f.get('losses'),dict):
                m['total']=f['losses'].get('total') or 0
                m['por_classe']=E._contagem_por_classe(f['losses'].get('by_class')) or []
            else:
                m['por_classe']=E._contagem_por_classe(f.get('perdas'))
            m['base']=None
            return m
        return medida
    yield 'rodada 2: a medida do aceite pela revisão inteira (a entrega de 2026-12-13)',E,'medida_do_aceite',r1(E.medida_do_aceite)
    yield 'rodada 2: a informação da base calada',E,'texto_perda_da_base',lambda base,gerente=False:''
    yield 'rodada 2: a linha da trilha do SAP ignorada',E,'perda_da_linha',lambda linha:None
    yield 'fase4: a chave classes_destino ignorada',E,'destinos_de_classe',\
        (lambda orig:lambda fonte:orig({k:v for k,v in (fonte or {}).items() if k!='classes_destino'}
                                       if isinstance(fonte,dict) else fonte))(E.destinos_de_classe)
    yield 'fase4: só a chave do SAP, sem os passos do roteiro',E,'_destino_do_passo',lambda passo:[]
    yield 'fase4: a medida de identidade ignorada (a 4.12.0)',E,'medida_identidade',lambda fonte:None
    yield 'fase4: o por classe da identidade sem a regra 13',E,'_por_classe_valido',lambda pares,total:pares
    yield 'fase4: o class_renamed lido com o nome novo como origem',E,'destinos_de_classe',\
        (lambda orig:lambda fonte:{(k if k!='edgv.cobter_massa_dagua_a' else 'edgv.cobter_massa_agua_a'):v
                                   for k,v in orig(fonte).items()})(E.destinos_de_classe)
    yield 'fase4: as camadas da classe caladas',E,'texto_camadas_de_classe',lambda relidas:''
    yield 'fase4: a saída da camada parada calada',E,'texto_classe_saiu_pendente',lambda camada,classe,destino,rev=None:'parada'
    yield 'fase4: a coluna sem as classes mexidas',E,'classes_mexidas',lambda linha:''
    yield 'fase4: o Acompanhar sem as classes da publicação',E,'texto_classes_para_o_gerente',lambda linha:''
    yield 'fase4: a forma do SAP 3.66.0 ignorada',E,'_medida_do_sap',lambda sap:{'total':0}
    yield 'fase4: a amostra da identidade calada',E,'_texto_amostra',lambda medida:''
    yield 'fase4: as camadas carregadas caladas',E,'texto_camadas_carregadas',lambda nomes:''
    yield 'fase4: a consulta sem antecessora nem sucessora',Q,'parentes',lambda consulta:''
    yield 'rodada 3: unintegrated_by_class ignorado',E,'_contagem_por_classe',\
        (lambda orig:lambda valor:None if isinstance(valor,dict) and valor and all(isinstance(n,int) for n in valor.values())
         and sum(valor.values())==3 else orig(valor))(E._contagem_por_classe)
    yield 'rodada 3: a decisão pela conta do plugin (a entrega da rodada 2)',E,'exige_aceite',\
        lambda linha=None,relatorio=None:E.medida_do_aceite(relatorio if relatorio is not None else linha)['total']>0
    yield 'rodada 3: os avisos de regra calados',E,'avisos_de_regra',lambda fonte:[]
    yield 'rodada 3: só os avisos do relatório do motor',E,'avisos_de_regra',\
        (lambda orig:lambda fonte:orig({k:v for k,v in (fonte or {}).items() if k!='avisos_de_regra'}))(E.avisos_de_regra)
    yield 'rodada 2: a classe parcial do SAP lida como inteira',E,'medida_do_aceite',\
        (lambda orig:lambda fonte:orig(dict(fonte,por_classe_parcial=None,perdas=[{'classe':'x','total':(fonte or {}).get('total')}])
                                       if isinstance(fonte,dict) and fonte.get('por_classe_parcial') else fonte))(E.medida_do_aceite)
    yield 'rodada 2: o cabeçalho sem de quem é a edição',E,'texto_perdas',        (lambda orig:lambda total,mostradas,acao='Atualizar',por_classe=False,gerente=False,mudou=False:
         orig(total,mostradas,acao,por_classe,bool(gerente),mudou))(E.texto_perdas)
    yield 'rodada 2: a finalização do campo sem a saída própria',E,'SAIDA_PERDA_NAO_ACEITA',        {k:v for k,v in E.SAIDA_PERDA_NAO_ACEITA.items() if k in ('Atualizar','Finalizar')}

    yield 'fase3: a amostra do SAP ignorada',E,'amostra_da_recusa',lambda dados:[]
    yield 'fase3: os passos sem o renome de campo (o esqueleto do motor o escreve)',E,'PASSOS',\
        {k:v for k,v in E.PASSOS.items() if k!='rename_field'}
    yield 'fase3: script_invalid só com os todo (os erros calados)',E,'_detalhe_roteiro',\
        (lambda orig:lambda codigo,dados:orig(codigo,{k:v for k,v in dados.items() if k not in ('errors','erros')}))(E._detalhe_roteiro)
    yield 'fase3: script_mismatch lido só pelo version (a forma de antes)',E,'_detalhe_roteiro',\
        (lambda orig:lambda codigo,dados:orig(codigo,{k:({kk:vv for kk,vv in v.items() if kk not in ('got','expected')}
                                                         if isinstance(v,dict) and k in ('from','to') else v)
                                                      for k,v in dados.items()}))(E._detalhe_roteiro)
    yield 'rodada 2: script_mismatch sem a modelagem',E,'_detalhe_roteiro',\
        (lambda orig:lambda codigo,dados:orig(codigo,{k:v for k,v in dados.items() if k!='model'}))(E._detalhe_roteiro)
    yield 'fase3: a coluna Perda aceita vazia sem a chave',E,'perdas_aceitas_da_linha',\
        lambda linha:(linha or {}).get('perdas_aceitas') or []
    yield 'fase3: a coluna Perda aceita só com o primeiro aceite',E,'coluna_perda',\
        (lambda orig:lambda linha:orig(dict(linha,perdas_aceitas=(linha.get('perdas_aceitas') or [])[:1]))
         if isinstance((linha or {}).get('perdas_aceitas'),list) else orig(linha))(E.coluna_perda)
    # Fase 2: a classe de fora da subfase dada como pronta, a classe repetida, a recusa
    # da camada com edição pendente calada, a versão sem a revisão e a chave do modelo
    # só pelo digest (a revisão que muda sem o digest passaria).
    yield 'fase2: classe de fora da subfase dada como cadastrada',E,'_no_pacote',lambda classe,camadas:True
    yield 'fase2 P12: o que apareceu no clone não conta como chegada',E,'situacao_classes',\
        (lambda orig:lambda novas=None,camadas=None,antes=None,depois=None,recebidas=None,a_receber=None,a_sessao=None:
         orig(novas,camadas,None,None,recebidas,a_receber,a_sessao))(E.situacao_classes)
    yield 'fase2 P12: a espera da integração em curso ignorada',E,'classes_aguardando_sessao_da_resposta',lambda dados:[]
    yield 'fase2 P12: a espera da integração em curso só no topo de dados (o Finalizar a perde)',\
        E,'classes_aguardando_sessao_da_resposta',\
        lambda dados:E._lista_classes(((dados or {}).get('ampliacao') or {}).get('aguardando_sessao'))
    yield 'fase2 P12: a classe que espera a integração dada como esperando o lote',E,'situacao_classes',\
        (lambda orig:lambda novas=None,camadas=None,antes=None,depois=None,recebidas=None,a_receber=None,a_sessao=None:
         orig(novas,camadas,antes,depois,recebidas,a_receber,None))(E.situacao_classes)
    yield 'fase2 P12: o Finalizar com a frase do Atualizar',E,'texto_aguardando_sessao',\
        (lambda orig:lambda classes,quando='atualizar':orig(classes))(E.texto_aguardando_sessao)
    yield 'rodada 4: a sessão aberta no lote ignorada',E,'sessao_aberta_da_resposta',lambda dados:None
    yield 'rodada 4: a sessão aberta só no topo de dados',E,'sessao_aberta_da_resposta',\
        lambda dados:(dados or {}).get('sessao_aberta') if isinstance((dados or {}).get('sessao_aberta'),dict) and (dados or {})['sessao_aberta'].get('sessao_id') else None
    yield 'rodada 4: a frase do plugin no lugar da do SAP',E,'texto_sessao_aberta',\
        (lambda orig:lambda aberta:orig(dict(aberta,aviso=None)) if isinstance(aberta,dict) else orig(aberta))(E.texto_sessao_aberta)
    yield 'rodada 4: com o merge aberto, a classe chega no próximo Atualizar',E,'texto_aguardando_sessao',\
        (lambda orig:lambda classes,quando='atualizar',merge=False:orig(classes,quando))(E.texto_aguardando_sessao)
    yield 'rodada 4: as dispensadas ignoradas',E,'classes_dispensadas_da_resposta',lambda dados:[]
    yield 'rodada 4: as dispensadas sem o porquê',E,'texto_dispensadas',\
        lambda dados:('Classes não recebidas: '+', '.join(E.classes_dispensadas_da_resposta(dados))+'.') if E.classes_dispensadas_da_resposta(dados) else ''
    yield 'rodada 4: os avisos da sessão ignorados',E,'avisos_sessao_da_resposta',lambda dados:[]
    yield 'rodada 4: os avisos só do avisos_sessao do topo',E,'avisos_sessao_da_resposta',\
        lambda dados:[str(a) for a in ((dados or {}).get('avisos_sessao') or [])]
    yield 'rodada 4: a frase genérica sobre a do SAP na open_session',E,'frase_propria_do_sap',lambda codigo,mensagem,dados=None:None
    yield 'rodada 5: a chave frase_do_sap ignorada (só o fecho)',E,'frase_propria_do_sap',\
        (lambda orig:lambda codigo,mensagem,dados=None:orig(codigo,mensagem,None))(E.frase_propria_do_sap)
    yield 'rodada 5: sem a reserva do fecho (só a chave)',E,'frase_propria_do_sap',\
        (lambda orig:lambda codigo,mensagem,dados=None:orig(codigo,mensagem,dados) if isinstance(dados,dict) and dados.get('frase_do_sap') else None)(E.frase_propria_do_sap)
    yield 'rodada 4: a espera canônica sem a lista de classes',E,'classes_aguardando_sessao_da_resposta',\
        lambda dados:E._lista_classes(E._ampliacao(dados).get('aguardando_sessao')) if isinstance(E._ampliacao(dados).get('aguardando_sessao'),list) else []
    yield 'fase2 P12: o plural das frases no singular',E,'texto_situacao_classes',\
        (lambda orig:lambda s:orig(s).replace('Classes recebidas neste Atualizar, disponíveis','Classes recebidas neste Atualizar, disponível')
         .replace('Cadastradas na subfase','Cadastrada na subfase'))(E.texto_situacao_classes)
    yield 'fase2 P12: a frase de antes (chega às atividades iniciadas depois)',E,'texto_situacao_classes',\
        lambda s:' '.join(['Classe nova na subfase, mas fora do clone desta atividade: '+', '.join(s.get('esperam_lote') or [])+
                           '; ela chega às atividades iniciadas depois.'] if (s or {}).get('esperam_lote') else [])
    yield 'fase2 P10/P12: coluna sem as classes a receber',E,'coluna_classes',\
        (lambda orig:lambda linha:orig({k:v for k,v in (linha or {}).items() if k!='classes_a_receber'}))(E.coluna_classes)
    yield 'fase2 P10: nulo lido como nada pendente',E,'coluna_classes',\
        (lambda orig:lambda linha:orig({k:([] if v is None and k.startswith('classes_') else v)
                                        for k,v in (linha or {}).items()}))(E.coluna_classes)
    yield 'fase2 P10: a base sem a linha das classes sem camada',E,'texto_classes_da_base',lambda dados:''
    yield 'fase2 P12: class_unknown sem a classe',E,'_lista_classes',lambda valor:[]
    yield 'fase2 P12: o aguardando_lote do SAP ignorado',E,'classes_aguardando_da_resposta',lambda dados:[]
    yield 'fase2 P12: a simulação do receber classes lê as pedidas, não o added do motor',E,'classes_da_atualizacao',\
        lambda linha:(E._lista_classes((linha or {}).get('classes_pedidas')),E._lista_classes((linha or {}).get('classes_pedidas')),None)
    yield 'fase2: classe nova repetida',E,'classes_novas',\
        lambda relatorio:[m.get('class') for m in (relatorio or {}).get('changes') or [] if m.get('kind')=='class_added']
    yield 'fase2: campos relidos sem a recusa',E,'texto_campos_relidos',\
        (lambda orig:lambda relidas:orig({k:dict(v,recusa=None) for k,v in (relidas or {}).items()}))(E.texto_campos_relidos)
    yield 'fase2: versão sem a projeção',Q,'modelo_da_versao',\
        lambda v,corrente=None:'r'+str(v.get('modelo_rev') or v.get('model_rev')) if (v.get('modelo_rev') or v.get('model_rev')) else ''
    yield 'fase2: versão sem os campos projetados',Q,'modelo_da_versao',\
        (lambda orig:lambda v,corrente=None:orig(dict(v,campos_projetados=None),corrente))(Q.modelo_da_versao)
    yield 'fase2: chave do modelo só pelo digest',M.Models,'key',lambda self,repo:(None,self.last.get(str(repo))) if str(repo) in self.last else None
    yield 'fase2: recusa de fase com a frase da fase 1',E,'RECUSAS',\
        dict(E.RECUSAS,phase_unsupported='A revisão nova do modelo tem mudança que esta versão do motor ainda não executa{detalhe}. '
                                         'Nada mudou: nesta fase o motor sobe só valores e rótulos de domínio.')
    yield 'fase2: recusa de fase sem o teto do repositório',E,'_detalhe',\
        (lambda orig:lambda codigo,dados:orig(codigo,{k:v for k,v in E._fonte(dados).items() if k!='max_phase'}
                                               if isinstance(dados,dict) else dados))(E._detalhe)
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
        # Os submódulos (`evolution/`) vão junto: só o kind por constante pode reprovar.
        if EVOLUTION_RS.with_suffix('').is_dir():
            shutil.copytree(EVOLUTION_RS.with_suffix(''),outro.with_suffix(''))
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
                for funcao in (lambda:provar_parte(m['model']),lambda:provar_linha(m['evolucao']),
                               lambda:provar_fase3(m['evolucao']),lambda:provar_fase4(m['evolucao'],m['qualidade']),
                               lambda:provar_fase2(m['evolucao'],m['qualidade'],m['model']),
                               lambda:provar_frases(m['evolucao']),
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
