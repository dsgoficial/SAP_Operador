"""A operação que continua no servidor (decisão do chefe da DGEO de 2026-12-06), no
QGIS 4 real e sem interface: o plugin repete sozinho o pedido que o SAP responde
com 409 `operacao_em_andamento` (contrato do versionamento no SAP 3.0, seção 20),
com a barra de progresso e o "Parar de esperar"; a recusa do serviço
(`recusa_versionamento`) é aviso; e nenhum 409 sem `sessao_id` abre a tela de
conflitos.

Roda pelo mesmo comando da prova_qgis.py, com o nome do cenário:
    "<QGIS>\\bin\\python-qgis.bat" prova_qgis.py <cenario> <saida.json> [<pasta-mãe do SAP_Operador>]

Para reprovar o código anterior, extraia o commit anterior (`git archive`) numa
pasta chamada SAP_Operador e passe a pasta-mãe. A captura de tela da barra vai
para `SAP_PROVA_CAPTURA` (ou para a pasta temporária), e o caminho fica no log.

- `espera_finalizar`: o Finalizar REAL contra um SAP que responde três 409
  `operacao_em_andamento` (etapas 1, 2 e 3 de 4, com a fase do serviço) e
  depois 201. Um clique só: o plugin repete o MESMO pedido aos 2, 3 e 4,5 s, a
  barra mostra "Etapa X de 4" com a fase e o tempo, o relógio dela anda sem
  travar, e o diálogo fecha aceito, sem caixa nenhuma. O início da atividade
  (`/distribuicao/inicia`, etapa `clone`) passa pela mesma espera. O anterior
  mostrava o 409 como erro (o código novo ele não conhecia) e não repetia.
- `parar_de_esperar`: o segundo pedido fica preso no SAP (os 25 s de espera de
  cada pedido); "Parar de esperar" fecha a barra na hora, ABORTA a conexão (o
  servidor vê o cliente desistir), não sai pedido nenhum depois, e o aviso diz
  que a operação continua no servidor e que o mesmo botão retoma; o botão fica
  habilitado com o nome digitado, e o clique seguinte finaliza. O anterior não
  repetia (um pedido só) e mostrava o erro.
- `parar_na_fila` (decisão do chefe de 2026-12-24): o 409 com a etapa
  `espera_da_vez` (a fila do lote, sem tarefa no serviço) se repete igual, mas a
  barra diz que a vez vem depois, e "Parar de esperar" avisa que a atividade sai
  da fila e continua aberta. O anterior dizia que a operação seguia no servidor.
- `recusa_aviso`: o 409 `recusa_versionamento` do finaliza sai como AVISO com a
  frase do serviço, sem repetir, com o botão habilitado; no "Atualizar com o
  lote", aviso em âmbar. O anterior mostrava erro.
- `sem_sessao_nao_abre_conflitos`: o 409 de andamento parado, a recusa e o 409
  do `atualizar` cuja operação em andamento é o `finaliza` (não se repete: um
  pedido só, aviso âmbar com a frase do SAP) não abrem a tela de conflitos; o
  controle positivo, o 409 com `sessao_id`, abre.
- `atualizar_com_a_base` (decisão do chefe de 2026-12-07): na atividade do lote
  (pacote com `versionamento.papel` 'atividade') o botão diz "Atualizar com o
  lote" e a barra, "integração no lote"; na INTEGRAÇÃO do lote (papel
  'integracao', o pull vem da base) o botão diz "Atualizar com a base", a barra
  diz "atualização com a base" e "integração na base" (também pelo
  `integracao_id` do 409 do portão, sem o aviso do controlador), o clique pede
  a rota uma vez e avisa "Lote atualizado com a base", e sem a função do
  controlador a frase nomeia a base. O anterior dizia "o lote" nos dois.
"""
import json
import os
import select
import socket
import tempfile
import threading
import time
from types import SimpleNamespace
from urllib.parse import urlsplit

SCENARIOS=('espera_finalizar','parar_de_esperar','parar_na_fila','recusa_aviso','sem_sessao_nao_abre_conflitos','atualizar_com_a_base')

FINALIZA='/api/distribuicao/finaliza'
INICIA='/api/distribuicao/inicia'


def run(name,check,log,context):
    falhas=[]

    def ver(nome,condicao,detalhe=None):
        try:
            check(nome,condicao,detalhe)
        except AssertionError as error:
            falhas.append(str(error))
    c=SimpleNamespace(check=ver,log=log,**context)
    globals()[name](c)
    if falhas:
        raise AssertionError('{0} verificação(ões) falharam: {1}'.format(len(falhas),' | '.join(falhas)[:3000]))


# Apoio ----------------------------------------------------------------------------

def andamento_mod():
    try:
        from SAP_Operador.modules.versionamento import andamento
        return andamento
    except ImportError:
        return None


def mensagens(c,desde,tipo=None):
    return [m for m in c.log['mensagens'][desde:] if tipo is None or m['tipo']==tipo]


def esperar_eventos(segundos):
    from qgis.core import QgsApplication
    fim=time.monotonic()+segundos
    while time.monotonic()<fim:
        QgsApplication.processEvents(); time.sleep(0.02)


def andamento_409(operacao,etapa,numero,total,fase=None,concluidos=None,frase=None):
    progresso={'phase':fase,'completed':concluidos} if fase else None
    return (409,{'version':'3.56.0','success':False,
                 'message':frase or ('A etapa {0} leva mais que 25 s no serviço de versionamento (tarefa t-9). '
                                     'A operação continua no servidor; repita o pedido em alguns instantes.'.format(etapa)),
                 'codigo':'operacao_em_andamento',
                 'dados':{'operacao':operacao,'etapa':etapa,'etapa_numero':numero,'etapas_total':total,'job_id':'t-9',
                          'repo_id':'r-1','estado_da_tarefa':'running','progresso':progresso}})


def recusa_409(frase,codigo_servico='unresolved_conflicts'):
    return (409,{'version':'3.56.0','success':False,'message':frase,'codigo':'recusa_versionamento',
                 'dados':{'codigo_servico':codigo_servico,'job_id':'t-10'}})


def desistiu(handler,segundos):
    """Segura a resposta (os 25 s de espera do SAP) e devolve True quando o cliente fecha a conexão antes."""
    fim=time.monotonic()+segundos
    while time.monotonic()<fim:
        prontos,_,_=select.select([handler.connection],[],[],0.05)
        if prontos:
            try: dado=handler.connection.recv(1,socket.MSG_PEEK)
            except OSError: return True
            if dado==b'': return True
    return False


class Rota:
    """Troca a rota `caminho` do servidor falso por uma fila de respostas, registrando cada
    pedido (instante, corpo, cabeçalho) e, com `segurar`, prendendo o pedido de número `n`."""
    def __init__(self,c,caminho,respostas,segurar=None,depois=None):
        self.c=c; self.caminho=caminho; self.respostas=list(respostas); self.pedidos=[]
        self.segurar=segurar or {}; self.depois=depois; self.abortados=[]; self.chegou=threading.Event()
        sf=c.servidor_falso; self.base=self.original=sf.Handler._route; rota=self

        def route(handler,method):
            path=urlsplit(handler.path).path
            if path!=rota.caminho or method!='POST':
                return rota.original(handler,method)
            corpo=handler._body()
            with handler.estado.lock:
                n=len(rota.pedidos)+1
                rota.pedidos.append({'t':time.monotonic(),'corpo':corpo,'auth':handler.headers.get('Authorization')})
                handler.estado.pedidos.append({'method':method,'path':path,'query':{},'body':corpo})
            rota.chegou.set()
            if n in rota.segurar:
                if desistiu(handler,rota.segurar[n]):
                    rota.abortados.append({'n':n,'t':time.monotonic()})
                    handler.close_connection=True
                    return None
            if rota.respostas:
                status,payload=rota.respostas.pop(0)
            elif rota.depois:
                status,payload=rota.depois()
            else:
                status,payload=200,{'version':'3.56.0','success':True,'message':'ok','dados':None}
            try: return handler._send(status,payload)
            except OSError: rota.abortados.append({'n':n,'t':time.monotonic(),'escrita':True})
        sf.Handler._route=route

    def restaurar(self):
        self.c.servidor_falso.Handler._route=self.base


class Observador:
    """Lê a barra da espera a cada 100 ms pela linha principal (um QTimer): se a interface
    travar, os tiques param. Guarda os textos, os valores e uma captura de tela."""
    def __init__(self,andamento,captura=None,quando=None):
        from qgis.PyQt import QtCore
        self.andamento=andamento; self.captura=captura; self.quando=quando; self.capturado=None
        self.tiques=[]; self.textos=[]; self.valores=[]; self.botoes=[]
        self.timer=QtCore.QTimer(); self.timer.setInterval(100); self.timer.timeout.connect(self.tique); self.timer.start()

    def tique(self):
        self.tiques.append(time.monotonic())
        espera=self.andamento.active() if self.andamento else None
        if espera is None: return
        dialogo=espera.dialog
        texto=dialogo.labelText()
        if not self.textos or self.textos[-1]!=texto: self.textos.append(texto)
        valor=(dialogo.value(),dialogo.maximum())
        if not self.valores or self.valores[-1]!=valor: self.valores.append(valor)
        if self.captura and self.capturado is None and self.quando and self.quando(texto,dialogo):
            dialogo.grab().save(self.captura,'PNG'); self.capturado=self.captura

    def parar(self):
        self.timer.stop()

    def maior_intervalo(self,de,ate):
        tiques=[t for t in self.tiques if de<=t<=ate]
        return max((b-a for a,b in zip(tiques,tiques[1:])),default=None)


def botao_parar(andamento):
    from qgis.PyQt import QtWidgets
    espera=andamento.active() if andamento else None
    if espera is None: return None
    for botao in espera.dialog.findChildren(QtWidgets.QPushButton):
        if botao.text()=='Parar de esperar': return botao
    return None


def dialogo_finalizar(c):
    from SAP_Operador.modules.sap.widgets.endActivityDialog import EndActivityDialog
    c.sap.getActivity()
    dialogo=EndActivityDialog(c.sap,False,1)
    nome=c.sap.getUserName().lower()
    dialogo.nameLe.setText(nome); dialogo.updateEndButton()
    return dialogo,nome


def caminho_captura(nome):
    pasta=os.environ.get('SAP_PROVA_CAPTURA') or tempfile.gettempdir()
    os.makedirs(pasta,exist_ok=True)
    return os.path.join(pasta,nome)


# Cenários -------------------------------------------------------------------------

def espera_finalizar(c):
    from qgis.PyQt import QtWidgets
    andamento=andamento_mod()
    respostas=[andamento_409('finaliza','pull_preparo',1,4,'pull_preparo',1200),
               andamento_409('finaliza','pull_aplicacao',2,4,'apply',36000),
               andamento_409('finaliza','merge_preparo',3,4,'merge_preparo',51000),
               (201,{'version':'3.56.0','success':True,'message':'Atividade finalizada com sucesso','dados':None})]
    rota=Rota(c,FINALIZA,respostas)
    captura=caminho_captura('barra_andamento_operador.png')
    if os.path.exists(captura): os.remove(captura)
    observador=Observador(andamento,captura,lambda texto,dialogo:'Etapa 3 de 4' in texto and 'Esperando há' in texto)
    try:
        dialogo,nome=dialogo_finalizar(c)
        n=len(c.log['mensagens'])
        inicio=time.monotonic()
        dialogo.endBtn.click()
        fim=time.monotonic()
        esperar_eventos(0.3)
        observador.parar()
        tempos=[p['t'] for p in rota.pedidos]
        intervalos=[round(b-a,2) for a,b in zip(tempos,tempos[1:])]
        c.log['espera_finalizar']={'intervalos':intervalos,'textos':observador.textos,'valores':observador.valores,
                                   'captura':observador.capturado,'duracao':round(fim-inicio,2)}
        c.check('um clique: quatro pedidos ao finaliza (três 409 de andamento e o 201)',len(rota.pedidos)==4,len(rota.pedidos))
        c.check('o MESMO pedido repetido: corpo e token iguais aos do primeiro',
                len(rota.pedidos)==4 and all(p['corpo']==rota.pedidos[0]['corpo'] and p['auth']==rota.pedidos[0]['auth'] for p in rota.pedidos),
                [(p['corpo'],bool(p['auth'])) for p in rota.pedidos])
        esperados=(2.0,3.0,4.5)
        c.check('intervalo crescente de 2 s: 2, 3 e 4,5 s entre os pedidos (folga de 0,7 s)',
                len(intervalos)==3 and all(e-0.05<=i<=e+0.7 for i,e in zip(intervalos,esperados)),intervalos)
        for numero,etapa,fase in ((1,'preparação da atualização com o lote','pull_preparo, 1200 concluído(s)'),
                                  (2,'aplicação da atualização no clone','apply, 36000 concluído(s)'),
                                  (3,'preparação da integração no lote','merge_preparo, 51000 concluído(s)')):
            alvo='Etapa {0} de 4: {1}'.format(numero,etapa)
            achado=[t for t in observador.textos if alvo in t and 'Fase no serviço: '+fase in t]
            c.check('a barra mostra "{0}" com a fase do serviço'.format(alvo),bool(achado),observador.textos[-6:])
        c.check('a barra diz a operação, o tempo de espera e que parar não cancela',
                any('A finalização da atividade continua no servidor.' in t and 'Esperando há' in t and
                    'Parar de esperar não cancela a operação' in t for t in observador.textos),observador.textos[:2])
        c.check('a barra avança com a etapa: 1/8, 3/8 e 5/8',
                [v for v in ((1,8),(3,8),(5,8)) if v in observador.valores]==[(1,8),(3,8),(5,8)],observador.valores)
        relogio=[t for t in observador.textos if 'Esperando há' in t]
        c.check('o relógio da barra anda (textos de tempo diferentes durante a espera)',len(set(relogio))>=5,len(set(relogio)))
        gap=observador.maior_intervalo(inicio+0.5,fim-0.1)
        c.check('a interface não trava: o temporizador da linha principal tiquetaqueia (maior intervalo < 0,5 s)',
                gap is not None and gap<0.5,gap)
        c.check('o 201 finaliza: diálogo aceito, nenhuma caixa (erro ou aviso), a barra fechada',
                dialogo.result()==QtWidgets.QDialog.DialogCode.Accepted and not mensagens(c,n) and
                (andamento is None or andamento.active() is None),(dialogo.result(),mensagens(c,n)))
        c.check('a captura de tela da barra foi gravada',bool(observador.capturado) and os.path.getsize(captura)>1000,captura)
    finally:
        observador.parar(); rota.restaurar()

    # O início da atividade passa pela mesma espera (`inicia`, etapa `clone`).
    rota=Rota(c,INICIA,[andamento_409('inicia','clone',1,1)],
              depois=lambda:(200,{'version':'3.56.0','success':True,'message':'ok','dados':c.estado.pacote()}))
    sf=c.servidor_falso; original=rota.original

    def sem_atividade(handler,method):
        if urlsplit(handler.path).path=='/api/distribuicao/verifica':
            with handler.estado.lock:
                return handler._send(200,{'version':'3.56.0','success':True,'message':'ok','dados':None})
        return original(handler,method)
    rota.original=sem_atividade
    observador=Observador(andamento)
    try:
        n=len(c.log['mensagens'])
        atividade=c.sap.getActivity()
        observador.parar()
        c.check('inicia: o 409 do clone se repete sozinho e a atividade abre (dois pedidos, nenhuma caixa de erro)',
                len(rota.pedidos)==2 and atividade is not None and not mensagens(c,n,'critical') and not mensagens(c,n,'warning'),
                (len(rota.pedidos),atividade,mensagens(c,n)))
        c.check('inicia: a barra mostrou "Etapa 1 de 1: criação do clone da atividade"',
                any('O início da atividade continua no servidor.' in t and 'Etapa 1 de 1: criação do clone da atividade' in t
                    for t in observador.textos),observador.textos[:3])
    finally:
        observador.parar(); rota.restaurar()


def parar_de_esperar(c):
    from qgis.PyQt import QtCore,QtWidgets
    andamento=andamento_mod()
    rota=Rota(c,FINALIZA,[andamento_409('finaliza','merge_aplicacao',4,4,'apply',10)],segurar={2:20.0})
    observador=Observador(andamento)
    clique={}

    def clicar_quando_preso():
        # O segundo pedido chegou e está preso no SAP: 0,4 s depois, "Parar de esperar".
        if rota.chegou.is_set() and len(rota.pedidos)>=2 and 'agendado' not in clique:
            clique['agendado']=True
            QtCore.QTimer.singleShot(400,apertar)
        elif 'agendado' not in clique:
            QtCore.QTimer.singleShot(50,clicar_quando_preso)

    def apertar():
        botao=botao_parar(andamento)
        clique['botao']=botao.text() if botao else None
        clique['t']=time.monotonic()
        if botao: botao.click()
    try:
        dialogo,nome=dialogo_finalizar(c)
        n=len(c.log['mensagens'])
        QtCore.QTimer.singleShot(50,clicar_quando_preso)
        inicio=time.monotonic()
        dialogo.endBtn.click()
        voltou=time.monotonic()
        esperar_eventos(1.5)
        abortado=rota.abortados[0]['t'] if rota.abortados else None
        pedidos_no_clique=len(rota.pedidos)
        esperar_eventos(11.0)
        observador.parar()
        msgs=mensagens(c,n)
        c.log['parar_de_esperar']={'clique':clique,'voltou_em':round(voltou-clique['t'],2) if 't' in clique else None,
                                   'abortado_em':round(abortado-clique['t'],2) if abortado and 't' in clique else None,
                                   'pedidos':len(rota.pedidos),'mensagens':msgs}
        c.check('"Parar de esperar" na barra, com o segundo pedido preso no SAP',
                clique.get('botao')=='Parar de esperar' and pedidos_no_clique==2,(clique,pedidos_no_clique))
        c.check('a barra fecha na hora: o Finalizar volta em menos de 1 s depois do clique',
                't' in clique and voltou-clique['t']<1.0,(round(voltou-clique.get('t',inicio),2)))
        c.check('o pedido em curso é ABORTADO: o servidor vê o cliente desistir em menos de 1,5 s',
                abortado is not None and 't' in clique and abortado-clique['t']<1.5,rota.abortados)
        c.check('nenhum pedido depois de parar (11 s, mais que o intervalo máximo de 10 s), e nenhuma espera aberta',
                len(rota.pedidos)==2 and (andamento is None or andamento.active() is None),len(rota.pedidos))
        avisos=[m for m in msgs if m['tipo']=='warning']
        c.check('um aviso só: a operação continua no servidor e o mesmo botão retoma, sem erro',
                len(avisos)==1 and 'continua no servidor' in avisos[0]['texto'] and 'mesmo botão' in avisos[0]['texto'] and
                'Você parou de esperar' in avisos[0]['texto'] and not [m for m in msgs if m['tipo']=='critical'],msgs)
        c.check('o botão fica habilitado, com o nome digitado, e o diálogo aberto',
                dialogo.endBtn.isEnabled() and dialogo.nameLe.text()==nome and dialogo.result()!=QtWidgets.QDialog.DialogCode.Accepted,
                (dialogo.endBtn.isEnabled(),dialogo.nameLe.text(),dialogo.result()))
        gap=observador.maior_intervalo(inicio+0.3,clique.get('t',inicio))
        c.check('a interface não trava com o pedido preso no SAP (maior intervalo do temporizador < 0,5 s)',
                gap is not None and gap<0.5,gap)
        # O mesmo botão retoma: o servidor terminou, e o clique seguinte finaliza.
        n=len(c.log['mensagens'])
        rota.respostas=[(201,{'version':'3.56.0','success':True,'message':'Atividade finalizada com sucesso','dados':None})]
        rota.segurar={}
        dialogo.endBtn.click()
        esperar_eventos(0.2)
        c.check('o clique seguinte no mesmo botão finaliza (201), sem redigitar e sem caixa',
                len(rota.pedidos)==3 and dialogo.result()==QtWidgets.QDialog.DialogCode.Accepted and not mensagens(c,n),
                (len(rota.pedidos),dialogo.result(),mensagens(c,n)))
    finally:
        observador.parar(); rota.restaurar()


def parar_na_fila(c):
    from qgis.PyQt import QtCore
    andamento=andamento_mod()
    fila=andamento_409('finaliza','espera_da_vez',None,4,frase='Há outra conclusão no mesmo lote (na frente: 1).')
    fila[1]['dados'].update(job_id=None,estado_da_tarefa=None,na_frente=1)
    rota=Rota(c,FINALIZA,[fila,fila],segurar={3:20.0})
    observador=Observador(andamento)

    def apertar():
        # O terceiro pedido está preso no SAP: os dois primeiros disseram que há fila.
        botao=botao_parar(andamento) if len(rota.pedidos)>=3 else None
        if botao: botao.click()
        else: QtCore.QTimer.singleShot(50,apertar)
    try:
        dialogo,nome=dialogo_finalizar(c)
        n=len(c.log['mensagens'])
        QtCore.QTimer.singleShot(50,apertar)
        dialogo.endBtn.click()
        esperar_eventos(1.0)
        observador.parar()
        msgs=mensagens(c,n)
        c.log['parar_na_fila']={'textos':observador.textos,'mensagens':msgs}
        c.check('a espera da vez se repete sozinha (três pedidos), e a barra diz que a vez vem depois',
                len(rota.pedidos)==3 and observador.textos and
                all('a sua vez vem depois' in t and 'continua aberta' in t for t in observador.textos),observador.textos[:3])
        c.check('nada na barra nem no aviso diz que a operação está no servidor',
                not [t for t in observador.textos+[m['texto'] for m in msgs] if 'no servidor' in t],(observador.textos[:3],msgs))
        c.check('um aviso só: sai da fila, continua aberta, e o mesmo botão finaliza',
                len(msgs)==1 and msgs[0]['tipo']=='warning' and 'sai da fila e continua aberta' in msgs[0]['texto'] and
                'mesmo botão' in msgs[0]['texto'],msgs)
        c.check('o pedido preso se aborta, e o botão fica habilitado com o nome',
                bool(rota.abortados) and dialogo.endBtn.isEnabled() and dialogo.nameLe.text()==nome,rota.abortados)
    finally:
        observador.parar(); rota.restaurar()


def recusa_aviso(c):
    from qgis.PyQt import QtWidgets
    from SAP_Operador.modules.versionamento import painel
    frase=('A aplicação do merge falhou no serviço de versionamento: há conflitos não resolvidos na sessão '
           'do merge (unresolved_conflicts).')
    rota=Rota(c,FINALIZA,[recusa_409(frase)])
    conflitos=[]
    resolver=c.sap.resolveVersioningConflict
    c.sap.resolveVersioningConflict=lambda *a,**k:conflitos.append(a) or False
    try:
        dialogo,nome=dialogo_finalizar(c)
        n=len(c.log['mensagens'])
        dialogo.endBtn.click()
        esperar_eventos(2.5)
        msgs=mensagens(c,n)
        c.check('finaliza, 409 recusa_versionamento: a frase do serviço como AVISO, sem erro e sem tela de conflitos',
                [m['tipo'] for m in msgs]==['warning'] and msgs[0]['texto']==frase and not conflitos,(msgs,conflitos))
        c.check('a recusa não se repete (um pedido, nem depois de 2,5 s), e o botão fica habilitado com o nome',
                len(rota.pedidos)==1 and dialogo.endBtn.isEnabled() and dialogo.nameLe.text()==nome and
                dialogo.result()!=QtWidgets.QDialog.DialogCode.Accepted,(len(rota.pedidos),dialogo.endBtn.isEnabled()))
    finally:
        rota.restaurar()
    # O "Atualizar com o lote" recusado: aviso âmbar no painel, sem o "não foi atualizado".
    frase_pull='A preparação do pull falhou no serviço de versionamento: a sessão envelheceu (stale_generation).'
    caminho='/api/versionamento/atividade/{0}/atualizar'.format(c.sap.getActivityDataModel().getId())
    rota=Rota(c,caminho,[recusa_409(frase_pull,'stale_generation')])
    try:
        carregar(c)
        panel=painel.VersioningPanel(None,c.iface,c.ctrl.getVersioningServiceBase(),c.ctrl.sapActivity.getVersioning(),
                                     pull=lambda:c.sap.updateVersionedActivity(None))
        n=len(c.log['mensagens'])
        resposta=panel.guard(lambda:panel.update_from_parent())
        texto=panel.notice.text(); cor=panel.notice.styleSheet()
        c.check('atualizar, 409 recusa_versionamento: aviso âmbar com a frase do serviço, um pedido, sem caixa nem conflitos',
                texto==frase_pull and '#8a5a00' in cor and isinstance(resposta,dict) and resposta.get('aviso') is True and
                resposta.get('erro') is False and len(rota.pedidos)==1 and not mensagens(c,n) and not conflitos,
                (texto,cor,resposta,len(rota.pedidos),mensagens(c,n)))
    finally:
        rota.restaurar(); c.sap.resolveVersioningConflict=resolver


def carregar(c):
    c.ctrl.sapActivity=c.sap.getActivity()
    c.ctrl.loadActivityLayers()


def sem_sessao_nao_abre_conflitos(c):
    from qgis.PyQt import QtCore
    from SAP_Operador.modules.versionamento import painel
    andamento=andamento_mod()
    conflitos=[]
    resolver=c.sap.resolveVersioningConflict
    c.sap.resolveVersioningConflict=lambda *a,**k:conflitos.append(a) or False
    try:
        dialogo,nome=dialogo_finalizar(c)
        # 1. O andamento parado.
        rota=Rota(c,FINALIZA,[andamento_409('finaliza','pull_preparo',1,4)],segurar={2:20.0})

        def apertar():
            botao=botao_parar(andamento)
            if botao is not None: botao.click()
            elif len(rota.pedidos)<2 and andamento is not None: QtCore.QTimer.singleShot(100,apertar)
        QtCore.QTimer.singleShot(2600,apertar)
        try:
            dialogo.endBtn.click(); esperar_eventos(0.5)
        finally:
            rota.restaurar()
        c.check('409 de andamento sem sessao_id, parado: nenhuma tela de conflitos',not conflitos and len(rota.pedidos)>=1,conflitos)
        # 2. A recusa do serviço.
        rota=Rota(c,FINALIZA,[recusa_409('A integração foi recusada pelo serviço (closed_clone).','closed_clone')])
        try:
            dialogo.endBtn.click(); esperar_eventos(0.3)
        finally:
            rota.restaurar()
        c.check('409 recusa_versionamento sem sessao_id: nenhuma tela de conflitos',not conflitos and len(rota.pedidos)==1,conflitos)
        # 3. O atualizar com a finalização em andamento: a operação do 409 é o finaliza.
        frase=('A finalização desta atividade continua no servidor (preparação do merge, tarefa t-3): o clone não se '
               'atualiza enquanto ela não termina. Clique em Finalizar de novo para concluí-la. Nada foi alterado.')
        caminho='/api/versionamento/atividade/{0}/atualizar'.format(c.sap.getActivityDataModel().getId())
        rota=Rota(c,caminho,[andamento_409('finaliza','merge_preparo',3,4,frase=frase)])
        carregar(c)
        panel=painel.VersioningPanel(None,c.iface,c.ctrl.getVersioningServiceBase(),c.ctrl.sapActivity.getVersioning(),
                                     pull=lambda:c.sap.updateVersionedActivity(None))
        try:
            n=len(c.log['mensagens'])
            resposta=panel.guard(lambda:panel.update_from_parent())
            esperar_eventos(2.5)
        finally:
            rota.restaurar()
        c.check('atualizar com o 409 do finaliza: não se repete (um pedido em 2,5 s), aviso âmbar com a frase do SAP, sem conflitos',
                len(rota.pedidos)==1 and panel.notice.text()==frase and '#8a5a00' in panel.notice.styleSheet() and
                isinstance(resposta,dict) and resposta.get('aviso') is True and not resposta.get('avisado') and
                not mensagens(c,n) and not conflitos and (andamento is None or andamento.active() is None),
                (len(rota.pedidos),panel.notice.text(),resposta,mensagens(c,n),conflitos))
        # 4. O controle positivo: o 409 COM sessao_id abre a tela de conflitos.
        rota=Rota(c,FINALIZA,[(409,{'version':'3.56.0','success':False,'message':'A integração da atividade tem conflitos.',
                                    'dados':{'sessao_id':'s-1','repo_id':'r-1','conflitos':[]}})])
        try:
            dialogo.endBtn.click(); esperar_eventos(0.3)
        finally:
            rota.restaurar()
        c.check('controle: o 409 com sessao_id abre a tela de conflitos',len(conflitos)==1,conflitos)
    finally:
        c.sap.resolveVersioningConflict=resolver


def atualizar_com_a_base(c):
    from SAP_Operador.modules.versionamento import painel
    andamento=andamento_mod()
    caminho='/api/versionamento/atividade/{0}/atualizar'
    try:
        # 1. A atividade do lote (papel 'atividade'): o pull vem do lote.
        c.estado.papel=None
        carregar(c)
        versioning=c.ctrl.sapActivity.getVersioning()
        panel=painel.VersioningPanel(None,c.iface,c.ctrl.getVersioningServiceBase(),versioning,
                                     pull=lambda:c.sap.updateVersionedActivity(None))
        c.check('atividade do lote (papel atividade): o botão diz "Atualizar com o lote"',
                versioning.get('papel')=='atividade' and panel.pull.text()=='Atualizar com o lote',
                (versioning.get('papel'),panel.pull.text()))
        merge=andamento.stage_text({'etapa':'merge_preparo','etapa_numero':3,'etapas_total':4}) if andamento else None
        c.check('atividade do lote: a barra diz "preparação da integração no lote"',
                merge=='Etapa 3 de 4: preparação da integração no lote',merge)
        # 2. A integração do lote (papel 'integracao'): o pull vem da base, e o
        # controlador avisa a barra ao abrir a atividade (getActivity, setupActivityDataModel).
        c.estado.papel='integracao'
        carregar(c)
        versioning=c.ctrl.sapActivity.getVersioning()
        panel=painel.VersioningPanel(None,c.iface,c.ctrl.getVersioningServiceBase(),versioning,
                                     pull=lambda:c.sap.updateVersionedActivity(None))
        c.check('integração do lote (papel integracao): o botão diz "Atualizar com a base"',
                versioning.get('papel')=='integracao' and panel.pull.text()=='Atualizar com a base',
                (versioning.get('papel'),panel.pull.text()))
        textos=((andamento.stage_text({'etapa':'merge_preparo','etapa_numero':3,'etapas_total':4}),
                 andamento.stage_text({'etapa':'pull_preparo','etapa_numero':1,'etapas_total':2}),
                 andamento.operation_label({'operacao':'atualizar'})) if andamento else None)
        c.check('integração: a barra diz "integração na base" e "atualização com a base"',
                textos==('Etapa 3 de 4: preparação da integração na base','Etapa 1 de 2: preparação da atualização com a base',
                         'A atualização com a base'),textos)
        # 3. O 409 do portão traz `integracao_id`: a base mesmo sem o aviso do controlador.
        portao=None
        if andamento is not None and hasattr(andamento,'set_integration'):
            andamento.set_integration(False)
            portao=andamento.stage_text({'etapa':'merge_aplicacao','etapa_numero':4,'etapas_total':4,'integracao_id':7})
            c.sap.markIntegration()
        c.check('o 409 do portão (com integracao_id): "aplicação da integração na base"',
                portao=='Etapa 4 de 4: aplicação da integração na base',portao)
        # 4. O clique: um pedido à rota, e a mensagem do lote atualizado com a base.
        rota=Rota(c,caminho.format(c.sap.getActivityDataModel().getId()),
                  [(200,{'version':'3.57.0','success':True,'message':'Atividade atualizada com a base','dados':{}})])
        try:
            resposta=panel.guard(lambda:panel.update_from_parent())
        finally:
            rota.restaurar()
        c.check('integração: "Atualizar com a base" pede a rota uma vez e avisa "Lote atualizado com a base"',
                len(rota.pedidos)==1 and isinstance(resposta,dict) and resposta.get('atualizado') is True and
                panel.notice.text().startswith('Lote atualizado com a base'),
                (len(rota.pedidos),resposta,panel.notice.text()))
        # 5. Sem a função do controlador, a frase nomeia a base.
        sem=painel.VersioningPanel(None,c.iface,c.ctrl.getVersioningServiceBase(),versioning)
        sem.guard(lambda:sem.update_from_parent())
        c.check('integração sem a função do controlador: "A atualização com a base é pedida pelo SAP"',
                sem.notice.text().startswith('A atualização com a base é pedida pelo SAP'),sem.notice.text())
    finally:
        c.estado.papel=None
        if andamento is not None and hasattr(andamento,'set_integration'): andamento.set_integration(False)
