"""Prova SEM QGIS da obra do metadado de qualidade (SAP Operador 4.9.0, 2026-12-12).

Roda com o Python do sistema (3.12), sem QGIS e sem rede fora do loopback:

    python -X utf8 tests/versionamento/prova_qualidade.py [<saida.json>] [--provar] [<pasta-mãe de um SAP_Operador>]

O que prova, cada grupo com o estado anterior que reprova:

- `redesenho` (regras puras do salvamento): os pares de redesenho com pegadas
  retangulares (mesmo lugar por IoU a partir de 0,5 na mesma dimensão e por
  fração da menor dimensão a partir de 0,8 entre dimensões, o limiar exato
  incluído; longe, nenhum par; cada feição em um par só, pela maior
  pontuação), as saídas por par (identidade só na mesma classe,
  reclassificação só entre classes), o plano das escolhas (escolha inválida e
  faltante recusadas), o motivo padrão, a identidade copiada e a divisão e a
  fusão nativas. Reprova a 4.8.0 (sem o módulo: o salvamento não cruzava
  apagadas e inseridas e o redesenho perdia a identidade em silêncio). Na
  rodada de conserto (2026-12-12): a divisão em N e a fusão de N somando
  todas as partes, o "apagar uma e desenhar N" e o "apagar N e desenhar a
  união", a ilha que não é divisão e a disputa (duas apagadas e uma
  desenhada); as degradações "par a par" e "disputa calada" reprovam.
- `sapcampo` (contrato do arquivo de campo, versão 2): a `sap_gestos` criada
  na preparação, fora do `gpkg_contents`, sem `sqlite_sequence`, com nome fora
  dos padrões de controle do serviço; o arquivo da versão 1 lido e a tabela
  criada no primeiro gesto; dúvida sem motivo e geocódigo fora do UUID
  canônico recusados; a marca de enviado idempotente; o corpo de
  `POST /api/qualidade/gestos`. Reprova a 4.8.0 (VERSAO_CONTRATO 1, sem gesto
  em campo).
- `qualidade` e `client.sap_post` contra o servidor falso em loopback: a
  consulta por feição normalizada, o 404 da feição desconhecida, o gesto com e
  sem motivo (sem motivo não sai pedido nenhum), a resposta `{estados}` (Desvios
  do contrato, frente SERVIDOR), os corpos de depreciação e reclassificação, a
  hora em Brasília e a leitura dos domínios. Reprova a 4.8.0 (sem rota de
  qualidade no plugin; o histórico lia só o clone).

`--provar` degrada a saída real (troca, uma por vez, uma função provada por
uma versão errada plausível) e exige que cada degradação reprove pelo menos
uma checagem; sem isso a prova não vale.

O terceiro argumento aponta outro plugin (por exemplo, `git archive HEAD`
extraído numa pasta `SAP_Operador`), para reprovar o estado anterior.
"""
import fnmatch
import importlib.util
import json
import os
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


def carregar():
    """O pacote `versionamento` pelo caminho do arquivo, sem o QGIS (o `__init__` só importa
    o QGIS dentro das funções), com os imports relativos funcionando."""
    for name in [n for n in sys.modules if n=='vq' or n.startswith('vq.')]: del sys.modules[name]
    spec=importlib.util.spec_from_file_location('vq',PACKAGE/'__init__.py',submodule_search_locations=[str(PACKAGE)])
    module=importlib.util.module_from_spec(spec); sys.modules['vq']=module; spec.loader.exec_module(module)
    import importlib as il
    return {name:il.import_module('vq.'+name) for name in ('redesenho','sapcampo','qualidade','client')}


RESULTS=[]


def check(name,ok,detail=None):
    RESULTS.append({'check':name,'ok':bool(ok),'detail':None if ok else detail})
    return bool(ok)


# Pegadas retangulares: (xmin, ymin, xmax, ymax) em metros -----------------------

def area(r): return max(0.0,r[2]-r[0])*max(0.0,r[3]-r[1])


def comum(a,b):
    return area((max(a[0],b[0]),max(a[1],b[1]),min(a[2],b[2]),min(a[3],b[3])))


def medir(a,b):
    return area(a.caixa),area(b.caixa),comum(a.caixa,b.caixa)


def grow(r,t=5.0): return (r[0]-t,r[1]-t,r[2]+t,r[3]+t)


def provar_redesenho(R):
    Item=R.Item
    sq=lambda x,y,s=100.0:grow((x,y,x+s,y+s))
    pt=lambda x,y:grow((x,y,x,y))
    # 1. Mesma classe, redesenhado 1 m ao lado: um par, mesma classe, saídas (mesma, outra).
    a=[Item(('A',1),'cobter_massa_dagua_a','Polygon',sq(0,0),'lago',identidade='o1')]
    i=[Item(('A',-1),'cobter_massa_dagua_a','Polygon',sq(1,0),'novo')]
    found=R.pares(a,i,medir)
    check('redesenho na mesma classe: um par, mesma classe, saídas mesma e outra',
          len(found)==1 and found[0].mesma_classe and R.opcoes(found[0])==(R.OPCAO_MESMA,R.OPCAO_OUTRA) and
          R.sugestao(found[0])==R.OPCAO_MESMA,[(p.apagada.rotulo,p.inserida.rotulo,p.pontuacao) for p in found])
    # 2. Longe: nenhum par (sem tela).
    check('apagada e inserida longe: nenhum par, nenhuma tela',R.pares(a,[Item(('A',-1),'cobter_massa_dagua_a','Polygon',sq(5000,0))],medir)==[])
    # 3. O limiar da mesma dimensão, exato: IoU 0,5 é par, logo abaixo não (a inserida
    # dentro da apagada, IoU = altura/100, sem arredondamento).
    base=(0.0,0.0,100.0,100.0)
    on=R.pares([Item(('A',1),'c','Polygon',base)],[Item(('A',-1),'c','Polygon',(0.0,0.0,100.0,50.0))],medir)
    off=R.pares([Item(('A',1),'c','Polygon',base)],[Item(('A',-1),'c','Polygon',(0.0,0.0,100.0,49.0))],medir)
    check('limiar explícito da mesma dimensão: IoU 0,5 é mesmo lugar, 0,49 não',
          R.LIMIAR_MESMA_DIMENSAO==0.5 and len(on)==1 and abs(on[0].pontuacao-0.5)<1e-9 and off==[],
          (R.LIMIAR_MESMA_DIMENSAO,[p.pontuacao for p in on],[p.pontuacao for p in off]))
    # 4. Entre dimensões: o polígono apagado redesenhado como ponto dentro dele.
    poly=[Item(('A',1),'cobter_massa_dagua_a','Polygon',sq(0,0),'lago',identidade='o1')]
    dentro=R.pares(poly,[Item(('B',-1),'aux_revisao_p','Point',pt(50,50),'ponto')],medir)
    check('polígono redesenhado como ponto dentro: par entre classes, saídas reclassificar e outra',
          len(dentro)==1 and not dentro[0].mesma_classe and R.opcoes(dentro[0])==(R.OPCAO_RECLASSIFICAR,R.OPCAO_OUTRA),
          [(p.pontuacao,R.opcoes(p)) for p in dentro])
    fora=R.pares(poly,[Item(('B',-1),'aux_revisao_p','Point',pt(300,50))],medir)
    borda=R.pares(poly,[Item(('B',-1),'aux_revisao_p','Point',pt(105,50))],medir)
    check('ponto fora do polígono, ou só meio dentro (0,5 < 0,8): nenhum par',fora==[] and borda==[],
          ([p.pontuacao for p in fora],[p.pontuacao for p in borda]))
    limiar_dif=R.pares(poly,[Item(('B',-1),'aux_revisao_p','Point',(97.0,40.0,107.0,50.0))],medir)
    check('limiar explícito entre dimensões: 0,8 da pegada do ponto dentro é mesmo lugar',
          R.LIMIAR_DIMENSAO_DIFERENTE==0.8 and len(limiar_dif)==1 and abs(limiar_dif[0].pontuacao-0.8)<1e-9,
          [p.pontuacao for p in limiar_dif])
    # 5. Casamento: cada feição em um par só, pela maior pontuação; ordem das listas na saída.
    apagadas=[Item(('A',1),'c','Polygon',sq(0,0),'a1'),Item(('A',2),'c','Polygon',sq(60,0),'a2')]
    inseridas=[Item(('A',-1),'c','Polygon',sq(58,0),'n1'),Item(('A',-2),'c','Polygon',sq(2,0),'n2')]
    casados=R.pares(apagadas,inseridas,medir)
    check('casamento guloso: a1 com n2 e a2 com n1, cada feição uma vez, na ordem das apagadas',
          [(p.apagada.rotulo,p.inserida.rotulo) for p in casados]==[('a1','n2'),('a2','n1')],
          [(p.apagada.rotulo,p.inserida.rotulo,round(p.pontuacao,3)) for p in casados])
    disputa=R.pares([Item(('A',1),'c','Polygon',sq(0,0),'a1')],
                    [Item(('A',-1),'c','Polygon',sq(20,0),'longe'),Item(('A',-2),'c','Polygon',sq(1,0),'perto')],medir)
    check('duas desenhadas sobre uma apagada: só o par de maior pontuação',
          [(p.apagada.rotulo,p.inserida.rotulo) for p in disputa]==[('a1','perto')],
          [(p.apagada.rotulo,p.inserida.rotulo,round(p.pontuacao,3)) for p in disputa])
    # Classe sem geometria não entra.
    check('classe sem geometria não forma par',R.pares([Item(('A',1),'t',None,sq(0,0))],[Item(('A',-1),'t',None,sq(0,0))],medir)==[])
    # 6. Plano das escolhas.
    lista=[found[0],dentro[0]]
    plano=R.plano(lista,{0:R.OPCAO_MESMA,1:R.OPCAO_RECLASSIFICAR})
    check('plano: mesma e reclassificar nas listas certas',len(plano.mesma)==1 and len(plano.reclassificar)==1 and not plano.outra)
    for escolhas,rotulo in (({0:R.OPCAO_RECLASSIFICAR,1:R.OPCAO_OUTRA},'reclassificar na mesma classe'),
                            ({0:R.OPCAO_MESMA,1:R.OPCAO_MESMA},'mesma feição entre classes'),
                            ({0:R.OPCAO_MESMA},'escolha faltando')):
        try: R.plano(lista,escolhas); recusou=False
        except ValueError: recusou=True
        check('plano recusa '+rotulo,recusou)
    # 7. Motivo padrão com as classes.
    motivo=R.motivo_reclassificacao('  ',dentro[0])
    check('motivo padrão da reclassificação traz as duas classes',
          'cobter_massa_dagua_a' in motivo and 'aux_revisao_p' in motivo and R.motivo_reclassificacao(' meu ',dentro[0])=='meu',motivo)
    # 8. Identidade copiada.
    copiadas=R.identidades_copiadas([(-1,'u1'),(-2,''),(-3,'u2'),(-4,'u2'),(-5,None)],{'u1'})
    check('identidade copiada: a de feição viva e a repetida entre as novas; vazia não conta',
          copiadas==[(-1,'u1'),(-4,'u2')],copiadas)
    # 9. Divisão nativa: 100x100 partido ao meio (áreas exatas, polígono sem tolerância).
    check('divisão nativa: a original encolhe e a parte nova cabe no que ela perdeu',
          R.e_divisao(2,10000,5000,[(5000,5000,0)]) and not R.e_divisao(2,10000,5000,[(5000,0,0)]) and
          not R.e_divisao(0,10000,5000,[(5000,5000,0)]) and not R.e_divisao(2,10000,10000,[(5000,5000,0)]))
    # 9b. Divisão em N (2026-12-12): a soma de TODAS as partes refaz a original. Par a par, a
    # original (3000) mais uma parte (3000 ou 4000) nunca refaz os 10000, e a divisão passava.
    tres=[(3000,3000,0),(4000,4000,0)]
    check('divisão em três: a original encolhe a 3000 e as duas partes novas somam o resto',
          R.e_divisao(2,10000,3000,tres) and not R.e_divisao(2,10000,3000,tres[:1]) and
          not R.e_divisao(2,10000,3000,[(3000,3000,0),(4000,0,0)]),R.partes_da_divisao(tres))
    check('apagar uma e desenhar N no lugar dela é divisão; uma só é redesenho (pergunta), e a ilha no lago também',
          R.e_divisao(2,10000,0,[(5000,5000,0),(5000,5000,0)]) and
          R.e_divisao(2,10000,0,[(3000,3000,0),(3000,3000,0),(4000,4000,0)]) and
          not R.e_divisao(2,10000,0,[(10000,10000,0)]) and
          not R.e_divisao(2,10000,0,[(10000,10000,0),(500,500,0)]))
    # 10. Fusão nativa: a original 50x100 cresce sobre a apagada vizinha 50x100.
    check('fusão nativa: a original cresce sobre a excluída que estava fora dela',
          R.e_fusao(2,5000,10000,[(5000,5000,0)]) and not R.e_fusao(2,5000,10000,[(5000,0,0)]) and
          not R.e_fusao(2,5000,5000,[(5000,5000,0)]) and not R.e_fusao(0,5000,10000,[(5000,5000,0)]))
    # 10b. Fusão de N: o alvo 5000 cresce a 15000 sobre DUAS excluídas de 5000 (par a par,
    # 15000 passava de (5000+5000)*1,1 e a fusão de três passava).
    check('fusão de três: o alvo cresce sobre as duas excluídas, e a soma de todas conta',
          R.e_fusao(2,5000,15000,[(5000,5000,0),(5000,5000,0)]) and not R.e_fusao(2,5000,15000,[(5000,5000,0)]))
    check('apagar N e desenhar a união é fusão; uma só é redesenho, e a ilha excluída dentro do lago redesenhado não',
          R.e_fusao(2,0,10000,[(5000,5000,0),(5000,5000,0)]) and not R.e_fusao(2,0,10000,[(10000,10000,0)]) and
          not R.e_fusao(2,0,10000,[(10000,10000,0),(500,500,0)]) and not R.e_fusao(2,0,30000,[(5000,5000,0),(5000,5000,0)]))
    # 10c. Disputa: duas apagadas vizinhas e uma desenhada sobre as duas (fusão à mão). O
    # casamento 1:1 dava um par só e a outra apagada saía calada.
    apagadas=[Item(('A',1),'c','Polygon',sq(0,0),'a1'),Item(('A',2),'c','Polygon',sq(100,0),'a2')]
    uniao=[Item(('A',-1),'c','Polygon',grow((0.0,0.0,200.0,100.0)),'uniao')]
    achados,disputas=R.pares_e_disputas(apagadas,uniao,medir)
    check('duas apagadas e uma desenhada sobre as duas: um par e a outra apagada em disputa (o salvamento recusa)',
          len(achados)==1 and len(disputas)==1 and disputas[0][1] is achados[0] and
          {disputas[0][0].rotulo,achados[0].apagada.rotulo}=={'a1','a2'} and 'a1' in R.texto_disputa(disputas) and
          'a2' in R.texto_disputa(disputas),([(p.apagada.rotulo,p.pontuacao) for p in achados],[(d[0].rotulo) for d in disputas]))
    check('sem disputa no caso comum (dois redesenhos lado a lado)',R.pares_e_disputas(
          [Item(('A',1),'c','Polygon',sq(0,0),'a1'),Item(('A',2),'c','Polygon',sq(60,0),'a2')],
          [Item(('A',-1),'c','Polygon',sq(58,0),'n1'),Item(('A',-2),'c','Polygon',sq(2,0),'n2')],medir)[1]==[])
    # 10d. Os textos das recusas dizem quantas partes e quais feições.
    check('textos: divisão em três, fusão de duas numa nova, sem tela com a contagem',
          'em três' in R.texto_divisao('x',3) and 'em duas' in R.texto_divisao('x',2) and 'foi apagada' in R.texto_divisao('x',2,True) and
          'as feições a e b numa feição nova' in R.texto_fusao(None,['a','b'],nova=True) and
          'a feição a na feição x' in R.texto_fusao('x',['a']) and '2 pares de redesenho' in R.texto_sem_tela(2),
          (R.texto_divisao('x',3),R.texto_fusao(None,['a','b'],nova=True)))
    # 11. Tolerância em grau no SRC geográfico.
    check('tolerância de 5 m vira grau no SRC geográfico',abs(R.tolerancia(True)-5.0/111320.0)<1e-15 and R.tolerancia(False)==5.0)


UUID1='0f8fad5b-d9cb-469f-a165-70867728950e'
UUID2='7c9e6679-7425-40de-944b-e07fc1f90ae7'


def provar_sapcampo(S,pasta):
    caminho=os.path.join(pasta,'campo.gpkg')
    db=sqlite3.connect(caminho)
    db.execute('CREATE TABLE gpkg_contents (table_name TEXT PRIMARY KEY, data_type TEXT)')
    db.execute('CREATE TABLE dsg_meta (key TEXT PRIMARY KEY, value TEXT)')
    db.commit(); db.close()
    S.criar(caminho,42,{'dados':{'atividade':{'id':42}}},'POLYGON((0 0,1 0,1 1,0 0))')
    db=sqlite3.connect(caminho)
    tabelas={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    conteudos={r[0] for r in db.execute('SELECT table_name FROM gpkg_contents')}
    versao=db.execute('SELECT versao_contrato FROM sap_campo').fetchone()[0]
    db.close()
    check('contrato de campo na versão 2, com a sap_gestos criada na preparação',
          S.VERSAO_CONTRATO==2 and versao==2 and S.TABELA_GESTOS in tabelas,(S.VERSAO_CONTRATO,versao,sorted(tabelas)))
    check('sap_gestos fora do gpkg_contents (o QGIS não a abre como camada)',S.TABELA_GESTOS not in conteudos,sorted(conteudos))
    check('sap_gestos fora dos padrões de controle que o serviço compara na devolução',
          not any(fnmatch.fnmatch(S.TABELA_GESTOS,p) for p in ('dsg_*','v_*','*_dsg_*')))
    # Gestos.
    for args,rotulo in (((caminho,'cobter_massa_dagua_a',UUID1,'duvida',None),'dúvida sem motivo'),
                        ((caminho,'cobter_massa_dagua_a','nao-uuid','confirmada',None),'geocódigo fora do UUID canônico'),
                        ((caminho,'cobter_massa_dagua_a',UUID1,'aprovada',None),'tipo desconhecido'),
                        ((caminho,'',UUID1,'confirmada',None),'sem classe')):
        try: S.gravarGesto(*args); recusou=False
        except S.SapCampoError: recusou=True
        check('gesto de campo recusado: '+rotulo,recusou)
    g1=S.gravarGesto(caminho,'cobter_massa_dagua_a',UUID1.upper(),'duvida',' margem incerta ',ocorrido_em='2026-12-12T10:00:00Z')
    g2=S.gravarGesto(caminho,'cobter_massa_dagua_a',UUID1,'duvida_resolvida',None,ocorrido_em='2026-12-12T11:00:00Z')
    g3=S.gravarGesto(caminho,'aux_revisao_p',UUID2,'confirmada')
    lidos=S.lerGestos(caminho)
    check('gestos gravados na ordem, geocódigo em minúsculas e motivo aparado',
          [g['id'] for g in lidos]==[g1['id'],g2['id'],g3['id']] and lidos[0]['geocodigo']==UUID1 and lidos[0]['motivo']=='margem incerta',lidos)
    estado=S.estadoDosGestos(lidos)
    check('o que vale por feição é o último gesto',estado[('cobter_massa_dagua_a',UUID1)]['tipo']=='duvida_resolvida')
    db=sqlite3.connect(caminho)
    sem_sequencia=db.execute("SELECT count(*) FROM sqlite_master WHERE name='sqlite_sequence'").fetchone()[0]==0
    db.close()
    check('sem sqlite_sequence (sem AUTOINCREMENT, nenhuma tabela a mais no arquivo)',sem_sequencia)
    corpo=S.corpoDosGestos(42,S.lerGestos(caminho,pendentes=True))
    check('corpo de POST /api/qualidade/gestos: tudo pendente, com atividade e instante, motivo só quando há',
          corpo=={'gestos':[{'classe':'cobter_massa_dagua_a','geocodigo':UUID1,'tipo':'duvida','atividade_id':42,
                              'ocorrido_em':'2026-12-12T10:00:00Z','motivo':'margem incerta'},
                             {'classe':'cobter_massa_dagua_a','geocodigo':UUID1,'tipo':'duvida_resolvida','atividade_id':42,
                              'ocorrido_em':'2026-12-12T11:00:00Z'},
                             {'classe':'aux_revisao_p','geocodigo':UUID2,'tipo':'confirmada','atividade_id':42,
                              'ocorrido_em':g3['ocorrido_em']}]},corpo)
    marcados=S.marcarGestosEnviados(caminho,[g1['id'],g2['id']],'2026-12-12T12:00:00Z')
    again=S.marcarGestosEnviados(caminho,[g1['id'],g2['id']])
    pendentes=S.lerGestos(caminho,pendentes=True)
    check('marca de enviado: só os pendentes saem de novo, e marcar outra vez não muda nada',
          marcados==2 and again==0 and [g['id'] for g in pendentes]==[g3['id']],(marcados,again,pendentes))
    # Arquivo da versão 1: lido, sem gesto, e a tabela criada no primeiro gesto.
    v1=os.path.join(pasta,'campo_v1.gpkg')
    db=sqlite3.connect(v1)
    db.execute('CREATE TABLE gpkg_contents (table_name TEXT PRIMARY KEY, data_type TEXT)'); db.commit(); db.close()
    S.criar(v1,7,{'dados':{'atividade':{'id':7}}},'POLYGON((0 0,1 0,1 1,0 0))')
    db=sqlite3.connect(v1); db.execute('DROP TABLE '+S.TABELA_GESTOS); db.execute('UPDATE sap_campo SET versao_contrato = 1'); db.commit(); db.close()
    try: registro=S.ler(v1); lido=registro.get('atividade_id')==7
    except S.SapCampoError as erro: lido=False; registro=str(erro)
    check('arquivo da versão 1 do contrato ainda é lido',lido,registro)
    check('arquivo da versão 1 sem a tabela: nenhum gesto',S.lerGestos(v1)==[])
    S.gravarGesto(v1,'cobter_massa_dagua_a',UUID1,'confirmada')
    check('o primeiro gesto cria a sap_gestos no arquivo da versão 1',len(S.lerGestos(v1))==1)
    # O instante do gesto guarda o milissegundo (2026-12-12): o SAP grava os gestos da
    # devolução com o índice único (ato, classe, geocódigo, tipo, ocorrido_em) e ON CONFLICT
    # DO NOTHING, e a dúvida remarcada no mesmo segundo sumiria com o segundo truncado.
    ms=os.path.join(pasta,'campo_ms.gpkg')
    db=sqlite3.connect(ms)
    db.execute('CREATE TABLE gpkg_contents (table_name TEXT PRIMARY KEY, data_type TEXT)'); db.commit(); db.close()
    S.criar(ms,8,{'dados':{'atividade':{'id':8}}},'POLYGON((0 0,1 0,1 1,0 0))')
    for tipo,motivo,quando in (('duvida','m1','2026-12-12T10:00:00.100Z'),('duvida_resolvida',None,'2026-12-12T10:00:00.400Z'),
                               ('duvida','m2','2026-12-12T07:00:00.700-03:00')):
        S.gravarGesto(ms,'c',UUID1,tipo,motivo,ocorrido_em=quando)
    agora=S.gravarGesto(ms,'c',UUID2,'confirmada')
    itens=S.corpoDosGestos(8,S.lerGestos(ms))['gestos']
    chaves={(i['tipo'],i['ocorrido_em']) for i in itens[:3]}
    check('gestos no mesmo segundo ficam distintos: o instante guarda o milissegundo (em UTC), e o de agora sai do relógio com ele',
          [i['ocorrido_em'] for i in itens[:3]]==['2026-12-12T10:00:00.100Z','2026-12-12T10:00:00.400Z','2026-12-12T10:00:00.700Z'] and
          len(chaves)==3 and S.instanteDoGesto(agora['ocorrido_em'])==agora['ocorrido_em'] and
          S.instanteDoGesto('2026-12-12T10:00:00+00:00')=='2026-12-12T10:00:00Z',[i['ocorrido_em'] for i in itens])
    # Sem a sap_campo, o gesto é recusado (não é arquivo de campo do SAP).
    outro=os.path.join(pasta,'outro.gpkg'); sqlite3.connect(outro).close()
    try: S.gravarGesto(outro,'c',UUID1,'confirmada'); recusou=False
    except S.SapCampoError: recusou=True
    check('arquivo sem sap_campo: gesto recusado',recusou)


def provar_qualidade(Q,C):
    sys.path.insert(0,str(HERE))
    import servidor_falso
    server,estado,url=servidor_falso.iniciar()
    try:
        client=C.Client(url+servidor_falso.SERVICE,estado.token)
        # Rotas e normalização.
        caminho=Q.caminho_consulta('cobter_massa_dagua_a',estado.f1.upper(),'repo 1')
        check('caminho da consulta com geocódigo em minúsculas e repo_id na consulta',
              caminho=='/qualidade/feicao/cobter_massa_dagua_a/'+estado.f1+'?repo_id=repo+1',caminho)
        dados=Q.consultar(client,'cobter_massa_dagua_a',estado.f1,estado.atividade)
        check('consulta normalizada com todas as seções do contrato',
              set(dados)=={'classe','geocodigo','estado','eventos','fontes','versoes','linhagem','decisoes','avisos',
                           'modelo_rev'} and
              set(dados['linhagem'])=={'antecessoras','sucessoras'} and dados['estado'] is None,dados)
        # Avisos e as duas datas da confirmação (Desvios, frente SERVIDOR, (f) e conserto (2)).
        com_aviso=Q.normalizar({'avisos':['Versões indisponíveis: fora do ar',' ',None],'estado':{
            'data_confirmacao':'2026-12-01','data_ultima_confirmacao':'2026-12-09','data_ultima_edicao':'2026-12-10T13:00:00.000Z'}})
        linhas=dict(Q.linhas_estado(com_aviso['estado']))
        check('avisos do SAP preservados (vazios fora) e as datas da confirmação mais antiga, da última e da última edição',
              com_aviso['avisos']==['Versões indisponíveis: fora do ar'] and Q.normalizar({})['avisos']==[] and
              linhas.get('Confirmação mais antiga')=='01/12/2026' and linhas.get('Última confirmação')=='09/12/2026' and
              linhas.get('Última edição')=='10/12/2026 10:00',(com_aviso['avisos'],linhas))
        try: Q.consultar(client,'cobter_massa_dagua_a',UUID2); status=None
        except C.ServiceError as erro: status=erro.status
        check('feição desconhecida: 404 do SAP',status==404,status)
        # Gesto sem motivo: recusado ANTES de sair pedido.
        antes=len(estado.pedidos)
        try: Q.corpo_gesto('cobter_massa_dagua_a',estado.f1,'duvida',99,'  '); recusou=False
        except Q.ConsultaError: recusou=True
        try: Q.corpo_gesto('cobter_massa_dagua_a',estado.f1,'confirmada',None); sem_atividade=False
        except Q.ConsultaError: sem_atividade=True
        check('dúvida sem motivo e gesto sem atividade recusados sem pedido ao SAP',
              recusou and sem_atividade and len(estado.pedidos)==antes,(recusou,sem_atividade,len(estado.pedidos)-antes))
        corpo=Q.corpo_gesto('cobter_massa_dagua_a',estado.f1.upper(),'duvida','99',' margem incerta ')
        check('corpo de POST /api/qualidade/gesto no formato do contrato',
              corpo=={'classe':'cobter_massa_dagua_a','geocodigo':estado.f1,'tipo':'duvida','atividade_id':99,'motivo':'margem incerta'},corpo)
        resposta=Q.gestuar(client,corpo)
        novo=Q.estado_respondido(resposta,'cobter_massa_dagua_a',estado.f1)
        pedido=estado.pedidos[-1]
        check('gesto chega ao SAP por POST /api/qualidade/gesto com o token, e a resposta {estados} traz a feição em dúvida',
              pedido['method']=='POST' and pedido['path']=='/api/qualidade/gesto' and pedido['body']==corpo and
              pedido['authorization']=='Bearer '+estado.token and isinstance(novo,dict) and novo.get('em_duvida') is True,
              (pedido,resposta))
        check('em dúvida, o único gesto oferecido é resolver',Q.gestos_permitidos(novo)==('duvida_resolvida',) and
              Q.gestos_permitidos(None)==('duvida','confirmada'))
        dados=Q.consultar(client,'cobter_massa_dagua_a',estado.f1)
        linhas=[Q.linha_evento(e) for e in dados['eventos']]
        check('a consulta mostra o evento do gesto com atividade, subfase, etapa e operador',
              len(linhas)==1 and linhas[0][1]=='Marcada em dúvida' and linhas[0][2]=='99' and linhas[0][5]=='Operador de teste' and
              linhas[0][0]=='12/12/2026 10:00',linhas)
        estado_txt=dict(Q.linhas_estado(dados['estado']))
        check('a aba Estado diz que a feição está em dúvida',estado_txt.get('Em dúvida')=='sim' and 'EM DÚVIDA' in Q.resumo(dados),estado_txt)
        # Recusa do SAP vira ServiceError com a frase.
        try: Q.gestuar(client,{'classe':'cobter_massa_dagua_a','geocodigo':estado.f1,'tipo':'duvida','atividade_id':99}); erro=None
        except C.ServiceError as e: erro=e
        check('recusa do SAP ao gesto sobe com status e frase',erro is not None and erro.status==400 and 'motivo' in str(erro),str(erro))
        # Linhagem: corpos e a navegação.
        try: Q.corpo_depreciacao('c',estado.f1,' '); recusou=False
        except Q.ConsultaError: recusou=True
        check('depreciação sem motivo recusada',recusou and Q.corpo_depreciacao('c','x',' fim ')=={'dataset':'c','id':'x','reason':'fim'})
        corpo=Q.corpo_reclassificacao('cobter_massa_dagua_a',estado.f1,'aux_revisao_p',{'descricao':'x'},' era ponto ','0101')
        check('corpo da reclassificação no formato do motor (M3)',
              corpo=={'dataset':'cobter_massa_dagua_a','id':estado.f1,'target_dataset':'aux_revisao_p',
                      'attributes':{'descricao':'x'},'reason':'era ponto','geometry':'0101'},corpo)
        try: Q.corpo_reclassificacao('c','x','c',{},'m'); recusou=False
        except Q.ConsultaError: recusou=True
        check('reclassificação para a mesma classe recusada',recusou)
        itens=Q.itens_linhagem({'antecessoras':[{'classe':'a','geocodigo':'g1','tipo':'reclassify','motivo':'m','quando':'2026-12-12T03:00:00Z'}],
                                'sucessoras':[{'classe':'b','geocodigo':'g2','tipo':'split'}]})
        check('linhagem navegável: classe e geocódigo de cada lado, tipo traduzido, hora de Brasília',
              [(i['lado'],i['classe'],i['geocodigo'],i['linha'][3]) for i in itens]==[('antecessora','a','g1','reclassificação'),
                                                                                       ('sucessora','b','g2','divisão')] and
              itens[0]['linha'][5]=='12/12/2026 00:00',itens)
        dom=Q.dominio({'validacao':[{'code':1,'nome':'Não validada'},{'code':2,'code_name':'Validada'}]},'validacao')
        check('domínios de GET /qualidade/dominios lidos com code e nome',dom==[(1,'Não validada'),(2,'Validada')],dom)
        check('data sem hora fica sem hora',Q.hora_brasilia('2026-12-01')=='01/12/2026')
    finally:
        server.shutdown()


def rodar():
    RESULTS.clear()
    m=carregar()
    for nome,funcao in (('redesenho',lambda:provar_redesenho(m['redesenho'])),
                        ('sapcampo',lambda:provar_sapcampo(m['sapcampo'],tempfile.mkdtemp(prefix='prova_qualidade_'))),
                        ('qualidade',lambda:provar_qualidade(m['qualidade'],m['client']))):
        try: funcao()
        except Exception:
            check('grupo '+nome+' sem exceção',False,traceback.format_exc())
    return m,list(RESULTS)


def degradacoes(m):
    """Versões erradas plausíveis da saída real, uma por vez (a prova tem de reprovar cada uma)."""
    R=m['redesenho']; S=m['sapcampo']; Q=m['qualidade']
    yield 'mesmo_lugar sempre verdadeiro',R,'mesmo_lugar',lambda a,b,v:True
    yield 'limiar da mesma dimensão estrito (>)',R,'mesmo_lugar',lambda a,b,v:v>R.limiar(a,b)
    yield 'pontuação da mesma dimensão pela menor área',R,'pontuacao',lambda da,db,aa,ab,c:(min(1.0,c/min(aa,ab)) if min(aa,ab)>0 else 0.0)
    yield 'opções sem distinguir classe',R,'opcoes',lambda par:(R.OPCAO_MESMA,R.OPCAO_RECLASSIFICAR,R.OPCAO_OUTRA)
    yield 'identidade copiada só contra as vivas',R,'identidades_copiadas',lambda ins,ex:[(k,i) for k,i in ins if i and i in ex]
    yield 'divisão sem conferir o encolhimento',R,'e_divisao',lambda d,an,no,partes:d not in (None,0) and an>0 and bool(partes)
    # As contas par a par de até 2026-12-12 (a divisão em três e a fusão de três passavam).
    def divisao_par_a_par(d,an,no,partes,original=R.e_divisao):
        return any(original(d,an,no,[p]) for p in partes) if no>0 else False
    yield 'divisão par a par (só duas partes)',R,'e_divisao',divisao_par_a_par
    def fusao_par_a_par(d,an,no,apagadas,original=R.e_fusao):
        return any(original(d,an,no,[a]) for a in apagadas) if an>0 else False
    yield 'fusão par a par (só duas feições)',R,'e_fusao',fusao_par_a_par
    yield 'disputa calada (casamento 1:1 de antes)',R,'pares_e_disputas',(lambda orig:lambda *a,**k:(orig(*a,**k)[0],[]))(R.pares_e_disputas)
    yield 'gesto truncado ao segundo',S,'instanteDoGesto',lambda t=None:S.instante(t) if t else S.instante('2026-12-12T10:00:00Z')
    yield 'avisos do SAP descartados',Q,'normalizar',(lambda orig:lambda d:dict(orig(d),avisos=[]))(Q.normalizar)
    def sem_motivo(classe,geocodigo,tipo,motivo=None,original=S.conferirGesto):
        classe,geocodigo,_,texto=original(classe,geocodigo,'confirmada' if tipo=='duvida' else tipo,motivo)
        return classe,geocodigo,tipo,texto
    yield 'gesto de dúvida sem exigir motivo',S,'conferirGesto',sem_motivo
    yield 'DDL dos gestos com AUTOINCREMENT',S,'DDL_GESTOS',S.DDL_GESTOS.replace('id INTEGER PRIMARY KEY','id INTEGER PRIMARY KEY AUTOINCREMENT')
    yield 'marca de enviado que remarca',S,'marcarGestosEnviados',(lambda orig:lambda c,ids,e=None:orig(c,ids,e) or len(ids))(S.marcarGestosEnviados)
    yield 'consulta sem o repo_id',Q,'caminho_consulta',(lambda orig:lambda c,g,r=None:orig(c,g,None))(Q.caminho_consulta)
    yield 'gesto sem atividade aceito',Q,'SEM_ATIVIDADE',None
    yield 'estado respondido lido do topo',Q,'estado_respondido',lambda resposta,c,g:resposta if isinstance(resposta,dict) else None


def main():
    m,results=rodar()
    falhas=[r for r in results if not r['ok']]
    relatorio={'plugin':str(PLUGIN),'checagens':len(results),'falhas':falhas,'resultados':results}
    if PROVAR and not falhas:
        provas=[]
        for nome,modulo,atributo,valor in list(degradacoes(m)):
            if atributo=='SEM_ATIVIDADE':
                original=modulo.corpo_gesto
                def sem(c,g,t,a,mo=None,original=original): return original(c,g,t,a if a not in (None,'') else 1,mo)
                modulo.corpo_gesto=sem; restaurar=lambda modulo=modulo,original=original:setattr(modulo,'corpo_gesto',original)
                run=lambda:(RESULTS.clear(),provar_qualidade(modulo,m['client']))
            else:
                original=getattr(modulo,atributo); setattr(modulo,atributo,valor)
                restaurar=lambda modulo=modulo,atributo=atributo,original=original:setattr(modulo,atributo,original)
                grupo={'redesenho':lambda:provar_redesenho(m['redesenho']),
                       'sapcampo':lambda:provar_sapcampo(m['sapcampo'],tempfile.mkdtemp(prefix='prova_qualidade_')),
                       'qualidade':lambda:provar_qualidade(m['qualidade'],m['client'])}[modulo.__name__.split('.')[-1]]
                run=lambda grupo=grupo:(RESULTS.clear(),grupo())
            try:
                try: run()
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
