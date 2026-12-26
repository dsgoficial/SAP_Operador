# CHANGELOG

## 4.18.0

- Ao abrir uma atividade, o plugin consulta o catálogo e o modelo uma vez para o conjunto de camadas e confere se o clone mudou antes de exibi-las.
- A leitura de feições negocia até 5.000 por página DSGP1 e usa shuffle-v1 e Zstandard quando disponíveis. Permanece compatível com o transporte anterior.

## 4.17.1

Correções:
- Finalizar com o SAP que atende uma finalização por vez em cada lote (decisão do chefe da DGEO de 2026-12-24): enquanto a atividade espera a vez, a barra diz que outra do mesmo lote está sendo finalizada. **Parar de esperar** avisa que a atividade sai da fila e continua aberta, e não mais que a operação segue no servidor. Contra o SAP anterior, nada muda.

## 4.17.0

A produção avulsa do SAP 3.81.0: o trabalho sem banco, sem camada e sem projeto, só com início, pausa e fim. Contra o SAP anterior, nada muda.

Novas funcionalidades:
- Ao entrar e ao pedir trabalho, o plugin pergunta ao SAP pelo trabalho de qualquer modo de produção (`distribuicao/trabalho` e `distribuicao/proximo`). A atividade da base abre como sempre. Contra o SAP sem essas rotas, vale o pedido de antes.
- Atividade avulsa: o painel mostra o cartão dela (nome com o número, trabalho, lote, os primeiros produtos, orientação, situação e desde quando está aberta), com **Pausar** e **Finalizar**, cada um com observação opcional. Pausada, o cartão oferece **Pedir trabalho**. Finalizada, o plugin pede a próxima, sem limpar o projeto que a pessoa tiver aberto.
- Anotação de tiles: o plugin diz o lote e que ela se faz no DSGEdit, sem iniciar nada.
- Ao passar da atividade da base para a avulsa, saem as camadas, o menu de aquisição, os estilos e o monitoramento da anterior. Com alterações não salvas, as camadas ficam no projeto, com o aviso.
- Se a atividade avulsa mudou por fora (o gerente a pausou, por exemplo), a mensagem do SAP aparece e o cartão se atualiza.

Correções:
- A janela de login mostrava a versão 4.15.0 na 4.16.0.

## 4.16.0

Uma parte por feição (decisão do chefe da DGEO de 2026-12-16: a EDGV Topo 2.0 1.1.0 não tem mais o gatilho que dividia a multiparte, e quem divide é o SAP). Vale com o motor de versionamento do SAP 3.71.0, que anuncia `single_part`; contra o motor anterior nada muda.

Novas funcionalidades:
- Ao salvar numa classe cujo modelo exige uma parte por feição, a feição NOVA de várias partes vira uma feição nova por parte, com os mesmos atributos, num pedido só; a feição EXISTENTE editada em várias partes vai ao `lineage/split` do serviço, com os atributos editados e o motivo fixo da divisão ao salvar, e a camada mostra as sucessoras.
- A recusa `multipart_not_allowed` do serviço (de um caminho que não dividiu) vira frase com a feição e o que fazer: "Dividir feição", no painel, ou apagar as partes que sobram.
- O "Desfazer último salvamento" depois de um salvamento que dividiu feição é recusado com a frase, sem pedido ao serviço: cada divisão é um salvamento próprio, e desfazer só a última deixaria o salvamento pela metade.

## 4.15.0

Requer o SAP 3.68.0 (os três modos de produção: linha de produção, empreitada e correção pontual; o clone do lote passa a levar todas as classes da base, com a margem, e o pacote da atividade traz o contexto). Contra o SAP 3.67.0, o pacote não traz `versionamento.contexto`, nenhum contexto carrega, "Liberar camada" não aparece, e o plugin segue como na 4.14.0.

Novas funcionalidades:
- Contexto: ao carregar as camadas da atividade, as classes do clone do LOTE (todas as da base, na área das unidades de trabalho do lote e na margem) abrem no grupo "Contexto (somente leitura)", com o nome seguido de "(contexto)", somente leitura pelo endereço (nada se grava nelas, e o SAP também recusa a escrita no clone do lote) e com o snapping ligado a elas e às camadas da atividade. A classe que a atividade edita aparece nas duas: dentro da unidade de trabalho, a camada editável; fora dela, o contexto, que esconde as feições que tocam a área de edição pelo filtro da camada (vai no projeto salvo). O contexto acompanha o lote: quando o lote muda, as camadas de contexto se releem sozinhas.
- Liberar camada (exceção de escopo): no painel da atividade, a ação lista as classes do contexto que a subfase não edita, pede a justificativa (pelo menos 10 caracteres) e libera a classe nesta atividade. O SAP grava a exceção e amplia o clone da atividade com a classe; a camada dela abre editável, do clone da atividade, no grupo da atividade, com o verificador da moldura, e o contexto da mesma classe passa a esconder a área de edição. A mensagem diz que a edição dessa classe vai à reconfirmação: a conclusão não a atesta, e cada feição editada nela entra na fila de reconfirmação marcada "editada fora do escopo". A recusa do SAP (a atividade em campo, a classe já liberada) aparece com a frase dele, e nada muda. Ao abrir a atividade de novo, as classes liberadas se releem do SAP e a camada delas volta editável.
- "Liberar camada" não aparece na atividade aberta só para ver nem em campo, e recusa sem pedido ao SAP.
- Liberação registrada com a entrega ao clone para depois (o 409 `operacao_em_andamento`, a ampliação do clone que segue no serviço, ou a falha da ampliação depois de o SAP gravar a exceção): a mensagem diz que a liberação foi registrada e que a camada abre no próximo "Atualizar com o lote"; a classe sai do diálogo, e o Atualizar seguinte (o do painel do versionamento e o da prévia do Finalizar) abre a camada dela editável, com o contexto filtrado. A camada que não abriu logo depois da liberação também abre nesse Atualizar.

## 4.14.0

Requer o SAP 3.67.0 (a linha de produção se edita com o lote rodando: o gerente põe e tira camada da subfase, e o Atualizar e o Finalizar regravam a permissão do clone da atividade com a da etapa, pela tarefa `clone_permissions_replace` do motor). Contra o SAP 3.66.0, a resposta não traz `permissoes`, e o plugin segue como na 4.13.0. A resposta traz também o estado (`somente_leitura_atual`), e o plugin trava a camada a cada Atualizar, mesmo quando o pedido que mudou a permissão se perdeu no 409 do pull longo; o aviso do SAP sozinho (a recusa do motor) aparece.

Novas funcionalidades:
- Camada que o gerente tira da subfase com a atividade em curso: no "Atualizar com o lote" (e no "Atualizar com o lote antes" do Finalizar), a camada aberta da classe sai do modo de edição e fica somente leitura no QGIS, e a mensagem diz quais classes e por quê. O que o operador já salvou nela continua e integra no Finalizar; nada mais se grava nela.
- Camada com edição não salva nessa classe: nada se descarta sem o operador. Ela fica com a edição na tela, e o salvamento recusa antes de enviar, com a saída (copiar para outra camada o que quiser aproveitar e descartar); descartada a edição, a camada trava. O Finalizar e a pausa, que salvam antes, param na mesma recusa.
- Dividir, fundir, depreciar e mudar de classe na camada travada recusam antes de enviar.
- O 409 com conflito do Atualizar e do Finalizar também trava a camada (a permissão do clone se regrava antes da integração) e diz numa caixa de aviso. No Finalizar concluído, a mensagem diz a classe que ficou somente leitura antes de integrar.
- O pacote se relê quando a permissão muda: a camada tirada sai de "Carregar camadas" (ao abrir a atividade de novo ela não carrega, como qualquer camada fora da subfase), e o menu de aquisição aberto se refaz. No projeto do QGIS salvo e reaberto, a camada que ficou somente leitura volta somente leitura.
- Classe posta de volta na subfase: no Atualizar seguinte, a camada travada volta a aceitar edição, e a mensagem diz.
- A 3.67.0 sobe o piso do SAP Operador para 4.14.0.

## 4.13.0

Requer o SAP 3.66.0 (o motor de versionamento na fase 4: classe e geometria, com o renome, a retirada, a divisão e a fusão de classe, a troca do tipo geométrico e a precisão das coordenadas; obra "o motor de versionamento versiona o modelo"). Contra o SAP 3.65.0, nenhuma revisão mexe em classe, e o plugin segue como na 4.12.0.

Novas funcionalidades:
- Classe renomeada com a camada aberta: a MESMA camada segue a classe, com o nome novo, o estilo, o menu de aquisição e a edição não salva; o salvamento grava na classe de nome novo e, salva ou descartada a edição, a camada passa ao endereço novo, sem fechar o projeto.
- Classe que sai do modelo (retirada, transferida, dividida ou fundida): a camada sem edição sai do projeto, e a mensagem diz por quê; a camada com edição não salva fica, e o salvamento recusa ANTES de enviar, com a saída (nada se grava em classe que deixou de existir). Na divisão, na fusão e na transferência, as camadas de destino carregam com as feições e com o estilo e o menu que o SAP mandou.
- O diálogo da perda mostra, à parte dos valores, as feições que saem da classe: quantas mudam de classe (com o destino), quantas se depreciam, quantas se cortam em partes e quantas ficam sem destino, por classe e somando o total; o renome aparece à parte, sem pedir aceite. Sem valor perdido, o cabeçalho pede o aceite pelas feições, em vez de dizer que falta a medida.
- Tipo geométrico trocado: a camada com edição não salva fica com ela, e o salvamento converte a geometria ao tipo novo (simples para multi); a feição de várias partes numa classe que passou a simples não se grava, e o salvamento diz a saída. Salva a edição, a camada se recria no tipo novo, com o mesmo estilo.
- Precisão `degrees7-v1`: o salvamento grava as coordenadas já na grade de 1e-7 grau, e o arredondamento que a subida fez nas coordenadas lidas não vira sobreposição falsa com a edição não salva.
- A consulta da feição diz a antecessora e a sucessora da linhagem no topo, e a versão criada pela migração do modelo aparece como "migração do modelo".
- Com o SAP 3.66.0, o pacote diz as classes da atividade que a base tirou do modelo (`classes_retiradas`), e a mensagem do Atualizar traz o que se faz quando nenhuma classe da atividade segue no modelo.
- A 3.66.0 sobe o piso do SAP Operador para 4.13.0.
- Painel de conflitos: o lado gravado numa revisão anterior do modelo, com a geometria como foi gravada (`geometry_as_recorded`, por exemplo várias partes numa classe que virou de uma parte só), aparece marcado e explicado e não se usa como está; "Editar no mapa" abre uma feição por parte, e o resultado com a geometria corrigida grava. No conflito de depreciação (a feição editada que a revisão cortou por partes), a geometria gravada só se mostra, para o operador ver o que refazer, e a saída dita é aceitar a depreciação e refazer nas sucessoras. A geometria de várias partes numa classe de uma parte só deixou de virar, em silêncio, a primeira parte.
- O aceite da perda: a recusa repetida com os mesmos valores e outras feições saindo da classe (identidade) é medida nova, e o diálogo pede o aceite de novo, em vez de subir como recusa.

## 4.12.0

Requer o SAP 3.65.0 (o motor de versionamento na fase 3: o roteiro declarado da migração, que tira campo, troca tipo e domínio e retira valor, com a perda medida antes, aceita com motivo e guardada no recibo; obra "o motor de versionamento versiona o modelo", decisões do chefe da DGEO de 2026-12-12). Contra o SAP 3.64.0, nenhuma revisão perde valor, e o plugin segue como na 4.11.0.

Novas funcionalidades:
- O diálogo da perda deixa de ser só encaixe. Quando a subida do modelo do clone, no "Atualizar com o lote" ou no "Finalizar", perde valor de edição ainda não integrada, o operador vê a medida ANTES, por classe e com o total (nada mudou ainda), escreve o motivo e aceita, ou não aceita e nada muda (decisão do chefe P2). Abaixo da medida, a amostra que o SAP manda (até 50 valores, com a feição, o campo, o antes e o depois). Não aceitar nunca deixa a atividade sem saída: o aviso diz o que se perderia, que a atividade segue em execução no modelo de antes, com edição e salvamento, e que o Atualizar ou o Finalizar repetem a medida e o pedido do aceite. Se o SAP mede de novo na aplicação e a medida mudou desde o aceite, o diálogo reabre com a medida nova, em vez de falhar.
- Depois da subida com perda aceita, a mensagem do Atualizar e do Finalizar diz o que se perdeu por classe, o motivo e o recibo ("Recibo: atualização do modelo nº 77"), onde cada valor perdido fica com o antes e o depois.
- As recusas do roteiro que o operador só lê dizem o que travou: `script_invalid` com as pendências `todo` (o passo e o texto) e os erros, `script_missing` (a revisão destrutiva sem roteiro) com os passos que faltam, `script_extra` com o passo a mais e `script_mismatch` com as versões que o roteiro declara e as da passagem. O resumo da subida diz pelo nome o campo renomeado (`field_renamed`) e o passo do roteiro de fase que o motor ainda não executa (`script_step`).
- A perda que o operador aceita é só a da edição dele ainda não integrada (a régua do motor na subida do clone). A perda que veio da base, e que a base já aceitou na publicação do modelo, aparece no diálogo à parte, como informação, com quem a aceitou, quando (hora de Brasília) e o motivo, sem entrar na contagem nem no aceite; o cabeçalho, a tabela por classe e a amostra dizem a mesma perda (antes, o cabeçalho dizia 2 e a tabela 412). Contra o SAP 3.65.0 da primeira entrega, a classe do aceite sai da amostra filtrada, ou fica "não informada" quando a amostra não cobre a perda; a classe da base só aparece quando soma o total.
- Os avisos de regra de topologia (a regra que cita um código que sai do domínio), quando o SAP os manda (`avisos_de_regra`) ou o relatório do motor os traz (`rules.warnings`), aparecem na mensagem da subida do modelo como aviso que não bloqueia. Com a perda por classe da edição não integrada medida pelo motor (`losses.unintegrated_by_class`), a classe da perda do aceite é exata; "classe não informada" fica só para o SAP de antes.
- A 3.65.0 sobe o piso do SAP Operador para 4.12.0 (o defeito do "manter o meu" na troca de domínio): abaixo dele, o login recusa com a frase do SAP.

Mudanças de comportamento:
- Camada com edição não salva quando o modelo do clone tira campo, troca o tipo ou troca o domínio de um campo: ela fica no modelo de antes (como na 4.11.0) e agora também na troca de domínio, em que o código no buffer seria lido no domínio novo (na 4.11.0, "manter o meu" na tela de sobreposição gravava o código antigo com o significado novo). O salvamento dessa camada recusa, antes de enviar, a edição nos campos afetados e a feição desenhada que não se monta no modelo novo, e diz a saída (desfazer essa edição ou descartar, e recarregar a camada); as demais edições se salvam.

## 4.11.0

Requer o SAP 3.64.0 (o motor de versionamento na fase 2: campo e classe acrescentados numa revisão do modelo, e a classe nova que chega à atividade em curso; obra "o motor de versionamento versiona o modelo", decisões do chefe da DGEO de 2026-12-12). A 3.64.0 tem migração de banco e sobe o piso do servidor. Contra o SAP 3.63.0, a recarga também refaz os mapas de valor quando a revisão traz valor novo de domínio, nenhuma classe chega pelo Atualizar, e o resto segue como na 4.10.0.

Novas funcionalidades:
- Recarga dos campos: quando o clone sobe para uma revisão que acrescenta campo, as camadas abertas no QGIS passam a ter o campo novo sem o operador fechar o projeto, com o valor inicial que o serviço projetou nas feições existentes e o mapa de valores do domínio dele no formulário. Vale no "Atualizar com o lote", no "Recarregar camada" (também depois da recusa de geração vencida) e na camada só para ver, que acompanha o clone. Os campos que a camada já tinha ficam na mesma posição e o novo entra no fim, seja qual for a ordem em que o serviço o lista: a edição não salva sobrevive, na mesma feição e no mesmo campo. A feição desenhada antes de o campo existir já mostra, na recarga, o padrão de feição nova do modelo no campo novo (o mesmo que o salvamento grava), sem passar a contar como alterada a feição que não estava. Na camada de apontamento da revisão, em que só a justificativa e a situação da correção se editam, o campo novo nasce somente leitura, também depois de trocar o estilo. A mensagem do Atualizar diz as camadas que ganharam campo.
- Classe nova na atividade em curso (decisão do chefe P12): depois que o gerente cadastra a camada na subfase e o lote a recebe, o próximo "Atualizar com o lote" a traz ao clone da atividade (e o Finalizar a força). O plugin relê o pacote, e a classe fica disponível em "Carregar camadas", com o estilo e o menu que o SAP mandar (o menu de aquisição aberto se refaz). A mensagem diz as classes que chegaram, a cadastrada que espera o gerente atualizar o lote, a que espera a integração em curso terminar (o conflito decidido que ainda não se aplicou; também no Finalizar) e a classe nova do modelo que não é camada desta subfase. A camada de apontamento recebida na Correção carrega como a de antes, somente leitura fora das duas colunas de resposta.
- A consulta da feição ganha a coluna Modelo na aba Versões: a revisão em que a versão nasceu e, quando ela é lida projetada, em qual revisão e com quais campos de valor inicial ("r1, projetada em r2 (valor inicial, sem edição: situacao_fisica)"), pelos nomes que o SAP 3.64.0 manda (`modelo_rev`, `projetada`, `campos_projetados`).
- A integração da atividade aberta no lote (SAP 3.64.0): com a sessão de merge da atividade aberta, o "Atualizar com o lote" não puxa, e o plugin diz isso como aviso, nunca como atualização: a frase do SAP diz que o caminho é o Finalizar, e as classes a receber não chegam a este clone. Com a sessão ainda sem decisão, o painel de conflitos abre nela, no lote, com "Finalizar". O Finalizar diz as classes que o clone não recebeu e por quê (`ampliacao.dispensadas`). A sessão que o SAP descartou por superada aparece numa caixa de aviso própria, porque a decisão gravada nela pode precisar ser refeita. A caixa também sai quando o aviso chega no 409 do Atualizar ou do Finalizar (o pull do mesmo pedido reabriu o conflito), junto com o painel de conflitos. A recusa que o SAP já reescreveu em frase própria (`dados.frase_do_sap`: a `open_session` da própria atividade, com Finalizar para o merge e Atualizar para o pull, e as recusas da ampliação) mostra a frase do SAP, e não a genérica do plugin.
- Histórico de decisões da ferramenta de conflito: a coluna Escolha diz o lado que a decisão relida guardou (`result_kind`), na orientação da sessão (no merge o lote é a outra edição), em vez do `outcome` cru.

Mudanças de comportamento:
- O mapa de valores que vem do modelo do repositório vale sobre o do estilo guardado na camada: o estilo prendia o mapa da época em que foi guardado, e o código novo do domínio (fase 1) não aparecia no formulário nem depois de recarregar. Agora aparece, também ao trocar de estilo.
- Campo que sai ou muda de tipo (fases 3 e 4 do motor) não se refaz numa camada com edição pendente: ela fica como estava e diz que é preciso salvar ou descartar e recarregar.
- A recusa `phase_unsupported` diz a fase que a revisão pede e, quando o motor a manda (`max_phase`), até qual fase o repositório aplica (a base e os clones PostGIS podem estar numa fase abaixo da dos GeoPackage); não afirma mais o teto do motor. A recusa nova `class_unknown` (classe pedida que o pai ainda não tem) tem frase própria, e a mudança nova `rule_added` (regra nova para campo ou classe que o repositório já tem) aparece pelo nome no resumo da subida.

## 4.10.0

Requer o SAP 3.63.0 (a revisão do modelo no `status` e no `model` do serviço, a rota `GET /versionamento/modelo/base/:dado_producao_id` e o `aceitar_perda` no `atualizar` e no `finaliza`; obra "o motor de versionamento versiona o modelo", fase 1, decisão do chefe da DGEO de 2026-12-12). Contra um SAP anterior, as revisões aparecem como "não informada", com o aviso de que o SAP é anterior à 3.63.0, e o resto segue como na 4.9.0.

Novas funcionalidades:
- O painel do versionamento mostra, sempre, a revisão do modelo do clone da atividade, a do lote e a da base ("r2, EDGV Topo 2.0 0.21.0"), também no modo só para ver. O repositório atrás do pai leva o selo ATRASADO e a frase do que fazer: a atividade, "o Atualizar traz o modelo novo, e o Finalizar o traz sozinho antes de integrar"; o lote, "quem sobe o lote é o gerente". O atraso é só do lote (chefe, 2026-12-12): a atividade na revisão do lote dela está em dia, mesmo com o lote atrás da base, e leva só a nota "em dia com o lote; o lote está atrás da base; o gerente atualiza o lote", sem selo e sem a cor de alerta, que fica para o clone atrás do próprio pai. Na integração do lote, as linhas são a do lote e a da base, e o Finalizar recusa até o gerente atualizar o lote.
- O "Atualizar com o lote" sobe o modelo do clone sozinho, e o "Finalizar" o força antes de integrar. Cada um diz de qual revisão para qual, com o resumo das mudanças por tipo ("2 valores novos de domínio e 1 rótulo de valor trocado"), quando o SAP o manda em `dados.modelo`; sem ele, o painel diz a subida pelas revisões que leu antes e depois.
- O diálogo da perda na subida do modelo (409 `modelo_com_perda`): a lista dos valores que se perdem (classe, feição, campo, antes, depois, se a edição era não integrada; com o SAP 3.63.0, que manda só a contagem por classe, uma linha por classe com a quantidade) e o motivo do aceite, com pelo menos 10 caracteres; aceito, o pedido se repete com `aceitar_perda`; recusado, nada muda e o aviso diz como seguir. Na fase 1 do motor nenhuma revisão perde valor, e o diálogo fica pronto para as fases seguintes.
- Modo campo: o quadro "Modelo" do painel local diz em que revisão do modelo o arquivo saiu (a última linha de `dsg_model_revisions`; sem a tabela, r1 implícita) e avisa que, se o lote subir com o arquivo fora, o clone do servidor fica nessa revisão até a devolução e sobe na finalização.

Mudanças de comportamento:
- As recusas do modelo versionado saem em frase de gente, com o que fazer e o código entre colchetes: as do motor (`model_behind`, `model_ahead`, `model_chain_diverged`, `script_*`, `label_reused`, `phase_unsupported`, `model_loss_unaccepted`, `open_session`, `field_out`, `srid_change_refused`, `rules_out_of_model`), também dentro do 409 `recusa_versionamento` (`dados.codigo_servico`), e as do SAP (`modelo_atrasado`, `modelo_com_perda`, `modelo_divergente`). O `modelo_atrasado` e a perda não aceita são aviso, não erro.
- O cache dos modelos (`model.Models`) lembra o digest e a revisão por repositório: o clone atrás do pai não usa mais o documento do pai.

## 4.9.0

Requer o SAP 3.62.0 (rotas `/api/qualidade` e `lineage/reclassify` no repasse). Contra um SAP anterior, a consulta da feição e os gestos respondem 404 e a mudança de classe é recusada pelo repasse; o resto segue como na 4.8.0.

Novas funcionalidades (obra do metadado de qualidade, decisão do chefe da DGEO de 2026-12-12: a qualidade sai da feição e mora no SAP):
- "Consulta da feição" no painel do versionamento, no lugar do "Histórico da feição": a partir da feição selecionada, uma tela com abas Estado (validação, confirmação da geometria e dos atributos, acurácias, em dúvida, caduca, confiabilidade, escala máxima), Eventos (com atividade, subfase, etapa, operador e insumos), Fontes, Versões, Linhagem e Decisões, lidas de `GET /api/qualidade/feicao/:classe/:geocodigo`. Duplo clique numa antecessora ou sucessora consulta a outra feição, e "Voltar" retorna. Vale também para a camada do GeoPackage de campo e no modo só para ver. O histórico antigo parava em 100 eventos e não mostrava a atividade.
- Gestos de exceção sobre a feição selecionada, na atividade do próprio operador: "Marcar em dúvida" (com motivo obrigatório), "Resolver dúvida" e "Vista e confirmada", por `POST /api/qualidade/gesto`, no painel e na consulta (habilitados pelo estado). A conclusão da atividade atesta a UT inteira, menos o que estiver em dúvida: não há percorrer feição a feição.
- "Depreciar feição": a feição deixa de existir sem sucessora, com o motivo na linhagem (`lineage/deprecate`, que o serviço já tinha sem botão).
- "Mudar de classe": a feição passa a outra classe do clone com geocódigo novo e linhagem (`lineage/reclassify`). A tela escolhe a classe de destino, traz os atributos da classe nova (os de mesmo nome preenchidos, domínios em lista) e pede o motivo. A geometria muda de tipo só de polígono ou linha para ponto e entre simples e múltipla; ponto ou linha para polígono é redesenho.
- Redesenho no salvamento: quando a edição apaga feições e desenha outras no mesmo lugar, em qualquer camada do repositório (mesma classe ou outra, mesmo tipo geométrico ou outro), o salvamento pergunta numa tela só, par a par, se a desenhada é a mesma feição (a identidade e o histórico ficam, com a geometria nova), a mesma coisa em outra classe (reclassificação com linhagem, feita na hora) ou outra coisa (segue como está). "Mesmo lugar" é a sobreposição das pegadas alargadas em 5 m (0,2 mm em 1:25.000): IoU de pelo menos 0,5 na mesma dimensão e 80% da pegada da de menor dimensão dentro da outra entre dimensões. Sem par, nenhuma tela; cancelar não grava nada.
- Modo campo: o quadro "Qualidade" do painel local grava os três gestos na tabela `sap_gestos` do próprio GeoPackage (contrato `sapcampo` na versão 2, fora do `gpkg_contents`), e o SAP Gerente os manda ao SAP na devolução. O arquivo da versão 1 continua lido, e a tabela nasce no primeiro gesto.

Mudanças de comportamento:
- O "Dividir feições" e o "Mesclar feições selecionadas" do QGIS ficam desligados quando a camada ativa é versionada, com a dica que aponta "Dividir feição" e "Fundir feições" do painel. O salvamento também recusa, com o motivo e sem pedido nenhum ao serviço, a feição nova que copia a identidade de outra, a DIVISÃO em qualquer número de partes (a feição que encolheu, ou foi apagada, e as novas que refazem a forma dela, como no dividir nativo e no "apagar uma e desenhar N") e a FUSÃO de qualquer número de feições (a que cresceu, ou nasceu, sobre as excluídas, como no mesclar nativo com ou sem alvo e no "apagar N e desenhar a união"). As contas somam todas as partes, e a ilha desenhada dentro de um lago redesenhado não é divisão.
- O redesenho nunca exclui uma feição calado: duas ou mais apagadas no lugar de uma desenhada, em qualquer classe, são recusadas como fusão feita à mão; e sem tela para perguntar (o QGIS sem interface) o salvamento com par de redesenho é recusado, nunca gravado sem a escolha.
- A consulta da feição mostra no topo os avisos do SAP (o serviço de versionamento fora do ar, por exemplo) e, na aba Estado, a confirmação mais antiga e a última confirmação, ao lado da última edição.
- Os gestos de campo gravam o instante com o milissegundo: o SAP descarta o evento repetido no mesmo instante, e a dúvida remarcada no mesmo segundo se perdia.
- As nove colunas de qualidade saíram da feição na EDGV: o formulário as perde sozinho, porque os campos vêm do `spec` do repositório.

## 4.8.0

Novas funcionalidades:
- "Composto automaticamente": depois do "Atualizar com o lote" e do "Finalizar" com sucesso, uma janela (sem modal) lista o que o serviço compôs sozinho, sem conflito. Cada linha traz o número e o rótulo da feição como o painel de conflito (nome original ou classe legível), a classe, a operação, o que veio de mim e o que veio do lote ("da base" na integração); a geometria composta pelos trechos dos dois lados (`metodo_geometria` 'ancestral_segments_v1' do SAP, ou `geometry_method` do item da sessão) aparece nas duas colunas, "geometria (trecho seu)" e "geometria (trecho do lote)"; o lado sem campo mudado mostra "-", com a dica "O lote não mudou campo desta feição.". Clicar numa linha aproxima o mapa principal da feição, também depois do Finalizar, porque a geometria é guardada antes de o projeto se limpar. A lista vem de `dados.compostas` (no finaliza, também de `dados.versionamento`), com as contagens do SAP, e dos itens `merged` da sessão de conflito aceita, que antes eram descartados; a linha do SAP e a da sessão da mesma feição se fundem campo a campo. A operação do SAP (`inclusao`, `alteracao`, `exclusao`) sai acentuada, e a feição sem nome leva a classe legível e o id curto, nunca o rótulo "<tabela> <id>" do SAP. Sem nenhum dos dois (SAP anterior), fica a mensagem de sempre.
- O aviso âmbar "O lote mudou N feições na sua área" (na barra de mensagens e no painel do versionamento) traz a contagem por classe (`by_class`) e o botão "Ver no mapa", que desenha "Mudou no lote ao redor" (rota `divergencia/feicoes`) no mapa principal, só leitura, sem abrir conflito nenhum.
- A "Presença no lote" carrega sozinha ao iniciar a atividade quando outra UT viva do lote toca a minha, com o aviso discreto na barra ("Sd Souza está editando a UT vizinha."), sem janela e sem trocar a camada ativa.
- Os motivos do merge complementar (sempre ligado no SAP) ganham tipo e texto em português e nunca caem em "Outro conflito": `invalid_result_geometry:repeated_vertex` e `invalid_result_geometry:not_simple` ("Geometria inválida": "a composição dos trechos repetiria um vértice" / "faria a linha se cruzar"), `simplicity_budget_exceeded` ("Geometria concorrente", "grande demais para compor sozinho"), `unsupported_complementary_geometry` (multiparte) e as demais recusas do núcleo (anel, furo, orientação, coordenada inválida). Motivo de geometria que esta versão não conhece sai em português, com o código do serviço entre parênteses.

Correções:
- A ferramenta de revisão sem a classe `aux_grid_revisao_a` no repositório só avisa na barra ("Ferramenta de revisão não carregada") nas etapas que revisam (Revisão, Correção, Revisão/Correção e Revisão final). Na Execução e na Integração, onde a grade não é esperada, o motivo fica só no log, em nível de informação, como no SAP Operador não versionado, que sai calado sem a camada.

## 4.7.0

Mudanças de comportamento:
- A tela de conflito do versionamento vira um painel encaixado à direita do mapa principal, no lugar da janela modal (decisão do chefe da DGEO, 2026-12-11). O mapa principal mostra a moldura da UT, a "Presença no lote", os conflitos numerados como na lista e o grupo "Mudou no lote ao redor" (o que o lote mudou na UT desde o clone, com o autor; fora da lista de decisão). "Editar no mapa" edita no mapa principal sem fechar o painel.
- O Resultado vai ao centro: a grade fica Campo, Resultado, Minha edição, Outra edição, Original; o Resultado começa pela minha edição e é editável; "Usar a minha", "Usar a outra" e "Começar da original" preenchem o campo ou todos. A justificativa vem começada pela escolha e continua obrigatória ao descartar a edição do outro.
- Cada conflito tem um rótulo só (número e nome original da feição) na lista, no aviso, na camada de edição e no mapa; o UUID fica na dica. O botão final diz o que a sessão pede ("Finalizar" ou "Atualizar com o lote").
- Requer o SAP 3.0 com a rota `divergencia/feicoes`; contra um SAP anterior, "Mudou no lote ao redor" mostra só o aviso e a decisão segue.

## 4.6.0

Mudanças de comportamento:
- O bloco sai do SAP 3.0 e tudo passa a pendurar no lote (decisão do chefe da DGEO, 2026-12-07). A produção fica com dois níveis: o lote, que é a unidade de entrega e de integração, e a atividade sobre a unidade de trabalho. O clone da atividade é filho do clone do lote, a finalização integra o trabalho no lote e a integração do lote vai à base. Requer o SAP 3.57.0, que recusa no login o SAP Operador abaixo da 4.6.0; esta versão, contra um SAP anterior, não acha a presença (a rota do lote não existe lá) e mostra o motivo.
- "Atualizar com o bloco" vira "Atualizar com o lote" no painel do versionamento, na prévia de conflitos do Finalizar ("Atualizar com o lote antes") e na tela de conflitos ("Conflitos da atualização com o lote"). A rota não muda (`POST /api/versionamento/atividade/:id/atualizar`): o SAP faz o pull do clone do lote. As frases do aviso de divergência ("O lote mudou N feições na sua área..."), da barra de progresso da operação que continua no servidor ("A atualização com o lote", "preparação da integração no lote") e das mensagens do painel também passam ao lote.
- Na atividade de INTEGRAÇÃO do lote (o pacote traz `versionamento.papel` 'integracao') o pull vem da base, e o botão diz "Atualizar com a base" (decisão do chefe da DGEO, 2026-12-07); nas demais atividades fica "Atualizar com o lote". Acompanham a base a tela de conflitos reaberta por "Conflitos pendentes", as frases do painel ("A atualização com a base é pedida pelo SAP", "Salve ou descarte ... antes de atualizar com a base"), a mensagem do clique ("Lote atualizado com a base; as camadas da integração foram relidas.") e a barra da operação que continua no servidor ("A atualização com a base", "preparação da integração na base"). A barra sabe que é a integração pelo pacote aberto e também pelo `integracao_id` do 409 de andamento do portão. O SAP 3.57.0 já responde "Atividade N atualizada com a base" no `atualizar` da integração.
- "Presença no bloco" vira "Presença no lote": o lote vem de `atividade.lote_id` do pacote e a camada se lê de `GET /api/versionamento/lote/:id/presenca`. Pacote sem `lote_id` não pede nada e diz o que falta. A camada se acha pela propriedade, e não pelo nome: uma "Presença no bloco" ainda aberta no projeto é reaproveitada com o nome que tinha, já com as UTs do lote.

Remoção:
- A linha "Bloco:" do painel da atividade (o painel já mostra o lote) e o `getBlock` do controlador e dos modelos da atividade remota e de campo: o pacote do SAP 3.57.0 não traz mais `atividade.bloco`.
- `getBlockPresence` (rota `bloco/:id/presenca`), trocado por `getLotPresence`, e `getBlockConflicts` (rota `bloco/:id/conflitos`, que saiu do SAP e que ninguém chamava). O `exportConflicts` aceita só `atividade` e `lote`.

Novas funcionalidades:
- Ferramentas de Edição na atividade de Edição (decisão do chefe da DGEO, 2026-12-07, "Botão na atividade"): na atividade de Edição em execução do próprio operador (`atividade.tipo_fase_id` 4 no pacote), o painel ganha a seção "Ferramentas de Edição:" com "Gerar carta" e "Ferramentas de edição". Os dois chamam a Ferramentas de Edição INSTALADA, que continua plugin separado e não é importada no carregamento deste plugin: ela é achada no QGIS pelo objeto do plugin, e o contrato é lido nele (`INTEGRACAO_SAP_OPERADOR`, `abrirCartaDaAtividade` e `mostrarFerramentasDeEdicao`; `modules/qgis/ferramentasEdicao.py`).
- "Gerar carta" manda a sessão deste plugin (o servidor, o token lido a cada pedido e o novo login num 401), o lote da atividade (`atividade.lote_id`) e as folhas da unidade de trabalho (as do `metadado_edicao` do pacote, pelo `uuid_versao`), e a Ferramentas abre a exportação na aba "Produtos do SAP 3.0" com o projeto, o lote e essas folhas marcados. O operador escolhe a pasta de saída e confirma lá: nada se exporta sozinho. A conexão do versionamento é registrada antes da chamada, para a carta ler o clone da atividade mesmo sem camada carregada. "Ferramentas de edição" mostra a barra da Ferramentas, sem ativar ferramenta.
- Sem a Ferramentas instalada, desativada, ou em versão sem a integração, o botão diz o que falta, a versão mínima (Ferramentas de Edição 2.6.0) e onde obter; pacote sem `lote_id` ou sem folha no `metadado_edicao` também diz o motivo, sem chamar a Ferramentas. Só para ver ("Abrir Atividade do Operador" no SAP Gerente), aberta por outro plugin ou no modo campo, a seção não aparece.

Mudanças de comportamento:
- Modo campo sem PostgreSQL local (decisão do chefe da DGEO, 2026-12-03). O login "Local" virou "Campo" ("Abrir campo"): o operador escolhe o GeoPackage de campo que o SAP Gerente 2.5.0 preparou, e o plugin lê tudo dele. O pacote da atividade mora na tabela `sap_campo` do próprio arquivo, e o SHA-256 do arquivo pronto, em `<arquivo>.sha256` ao lado, que tem de viajar junto. O contrato da tabela está num lugar só, `modules/versionamento/sapcampo.py`, que vai igual para o SAP Gerente.
- A conferência do arquivo (SHA-256 antes da primeira abertura, `repo_id` do pacote e clone não encerrado) roda no "Abrir campo", antes do painel; arquivo sem a `sap_campo`, sem o `.sha256` ou com outros bytes é recusado com o motivo, e a janela fica aberta para escolher outro. As camadas abrem do arquivo escolhido, sem o diálogo que pedia o GeoPackage pelo nome.
- O quadro "Controle" grava início, fim (em UTC, ISO 8601), nome e UUID do usuário na `sap_campo` do arquivo, relê o que gravou e mostra o erro em vez de "Salvo com sucesso!" quando a gravação não volta igual; instante sem fuso é recusado.
- Microcontrole no modo campo: não é coletado nem enviado (ele sai pela API do SAP, e no campo não há rede nem login), e o operador é avisado na barra de mensagens quando a atividade pede monitoramento. Antes, cada lote tentava a rede e ia para a fila do QSettings.
- "Abrir Atividade do Operador" no SAP Gerente abre a atividade versionada SÓ PARA VER (decisão do chefe da DGEO, 2026-12-03). `startPluginExternally(activityData, sessao=None)` aceita a sessão de quem abre, `{'servidor', 'token', 'reautenticar', 'somente_leitura'}` (o token e o novo login são funções): as camadas versionadas falam com o SAP pelo servidor e pelo token dela, sem login neste plugin. Com `somente_leitura`, o endereço da camada leva `somente_leitura=1`, o provedor não oferece edição (o QGIS recusa `startEditing`), toda escrita direta no provedor e o desfazer são recusados com o motivo e sem pedido ao SAP, e o painel fica sem "Finalizar", "Reportar problema", "Editar metadados" e, no painel do versionamento, sem "Desfazer", "Dividir" e "Fundir" (fica o histórico). O microcontrole não liga e a grade de revisão não é criada. A camada acompanha o operador: a cada 10 s, um GET de `status` por repositório confere a geração do clone e a camada que ficou para trás se relê, como em "Recarregar camada". Corrigir continua pelos fluxos de pausar ou transferir a atividade. Sem a sessão, tudo como antes.
- Reportar problema salva antes de pausar: as camadas versionadas gravam no clone, como no "Finalizar", e com o salvamento recusado (ou com outra camada com alteração não salva) a atividade NÃO pausa e o operador vê o motivo. Antes a pausa limpava o projeto e descartava a edição não salva.
- Atualização do plugin conferida depois do login: o `/plugin_path` do SAP 3.0 exige operador, e a conferência antes do login levava 401 e era engolida, então nunca achava atualização. Agora ela roda ao abrir a atividade (já com o token), no projeto reaberto depois do novo login, e sem token não vai ao servidor; a falha da conferência vai para o log do QGIS.
- Insumo "Download via HTTP" (tipo 9): baixa o arquivo para a pasta que o operador escolhe (como o tipo 1), com progresso e cancelamento, e o abre como raster ou vetor; o que não abre como camada fica na pasta, com o caminho no aviso. O token do SAP vai no pedido só quando a URL é do mesmo servidor do SAP (esquema, host e porta). Antes o tipo 9 era ignorado em silêncio.
- Só para ver ("Abrir Atividade do Operador"): o painel também fica sem o menu de aquisição, sem o botão da ferramenta de revisão e sem as rotinas.
- Suavizador de linhas: não recusa mais camada fora de metros; o `smooth(2, 0.3)` é proporcional e vale igual na base de extração em 4674.
- Microcontrole por feição: o `comprimento` vai em metros, medido no elipsoide do SRC da camada (perímetro no polígono). Antes ia o `length()` cru, em graus na 4674 e em metros planos na UTM, e o SAP somava os dois.
- Tela de conflitos do versionamento campo a campo: cada item mostra uma tabela com base, meu, deles e o resultado de cada campo, e cada campo escolhe "Meu", "Deles" ou "Editar" (valor digitado na célula); a geometria escolhe à parte, meu ou deles. Ao lado, um mapa mostra meu (azul tracejado), deles (laranja pontilhado) e o resultado (verde), no SRC do mapa do QGIS, transformados do SRID da classe, com "Aproximar do item". "Gravar o resultado composto" manda o estado inteiro composto; "Manter tudo o meu" e "Manter tudo o deles" continuam; "Excluir a feição no resultado" exclui. A justificativa é obrigatória com valor digitado e com a exclusão que nenhum lado fez; a mistura dos lados sem digitação vai, em branco, com "Composição por campo (sem justificativa)" e o resumo do que veio de cada lado. A depreciação só aceita "Aceitar a depreciação", com a tabela travada. A tela se ajusta à tela disponível (1366x768 inclusive). O lado do operador segue o modo da sessão: no pull "meu" é o clone, no merge é a origem.
- "Atualizar com o bloco" no painel do versionamento: pede o pull pelo SAP (`POST /api/versionamento/atividade/:id/atualizar`), relê as camadas do clone ao atualizar e, com conflito (409 com a sessão), abre a tela de conflitos com "Atualizar de novo". Com edição não salva em alguma camada da atividade, recusa e diz quais, sem pedido ao SAP. As marcas de revisão pendentes do DsgTools (`DsgTools/reviewMarksPending`) não contam: a camada da grade se relê só no provedor e o buffer com as marcas fica.
- "Conflitos pendentes" no painel do versionamento: reabre a sessão com conflito da atividade, a que o SAP guarda (`GET /api/versionamento/atividade/:id/sessao`), a do último 409 desta sessão do QGIS ou a sessão de pull preparada no clone, quando o servidor ainda não tem a rota.
- Edição sobre geração vencida: depois de "Recarregar camada", o salvamento confere os campos que o operador mudou contra o que o serviço mudou desde a leitura em que ele editou; quando os dois mexeram no mesmo campo, uma tela lista feição, campo, valor lido, valor no serviço e o do operador, e ele escolhe manter o seu, ficar com o do serviço ou cancelar. Antes o valor do operador sobrescrevia o do serviço em silêncio.
- Salvamento sem resposta: antes do envio o plugin grava no perfil do QGIS um registro (request_id, resumo do corpo, classe, geração esperada, identidades e o instante), apagado a qualquer resposta. Ao reabrir a atividade, o registro que sobrou é conferido no serviço e o operador sabe se o salvamento chegou (não redesenhe) ou não (refaça); repetir o mesmo salvamento, mesmo noutra instância da camada, reusa o request_id, e o serviço não grava duas vezes.
- Salvamento em partes, tudo ou nada com retomada (decisão do chefe da DGEO, 2026-12-05): com o serviço que anuncia `save_parts`, o salvamento maior que um pedido (48 MiB de corpo ou 10 mil operações) vai em partes com a mesma chave (`request_id`) e `part: {index, count}`, e o serviço só grava quando chega a última, num salvamento só (uma revisão, um desfazer). Antes cada parte era um salvamento independente: se o QGIS morria no meio, parte ficava no clone e parte se perdia, e acima de 10 mil operações o plugin recusava. A recusa de qualquer parte recusa o salvamento inteiro, com a mensagem de hoje, e nada fica no clone. Antes da primeira parte, o corpo de cada uma vai ao perfil do QGIS com o registro do salvamento pendente (pasta `<registro>.partes`); ao reabrir a atividade, o plugin manda só as partes que faltam, conclui o salvamento, avisa o operador e relê as camadas. Sem `save_parts`, o plugin divide como antes.
- O 409 `request_reused` do serviço (identificador de pedido reusado com outro conteúdo) tem frase própria: nada foi gravado, e salvar de novo manda um identificador novo.
- O desfazer do painel do versionamento não espera mais as marcas de revisão pendentes do DsgTools: desfaz o último salvamento do operador sem salvá-las nem desfazê-las, e avisa que elas continuam no buffer.
- Fila vazia (D8): o plugin decide pelo `codigo: 'fila_vazia'` que o SAP manda no 400 do `/distribuicao/inicia`, e não mais pela frase "Sem atividades disponíveis para iniciar". Com o código, "Não há atividades disponíveis" e a janela fecha, qualquer que seja a frase; sem ele (inclusive com a frase antiga), é erro e a frase do servidor aparece. O `SapHttpError` traz o `codigo` do corpo, e o 401, o 413 e o 504 também saem como `SapHttpError`, com o status e a mesma frase de antes. Requer o SAP com o D8.
- Tempo limite do salvamento (D7): o POST ao serviço de versionamento (salvamento, cada parte do salvamento em partes, desfazer, divisão, fusão e resolução de conflito) espera até 120 s, e não mais 30 s, igual ao teto de cada instrução da transação do serviço; com o lote grande sob carga, o plugin desistia antes de o serviço terminar. A leitura continua em 30 s.
- Estatística de Regras (D10): o "não rodou" é um estado próprio, e não mais o número 1. O Finalizar continua barrado até a estatística rodar e dar zero, fora da etapa de revisão, como antes; a frase agora diz o caso: "Rode a rotina de Estatística de Regras antes de finalizar: ela ainda não rodou nesta atividade." ou "... não possuir erros: há N violação(ões) de regra.". A estatística também volta a "não rodada" toda vez que a atividade corrente muda: próxima atividade, início pelo botão, atividade aberta por outro plugin, projeto novo ou reaberto, login e fila vazia (a atividade sem regras começa em 0). Antes, a estatística rodada com zero numa atividade liberava o Finalizar da seguinte na mesma sessão do QGIS.
- Fila do microcontrole por usuário e atividade: a chave no QSettings passa a ser `productiontools:monitoring:feicao:buffer:<usuario>:<atividade>` (e a de tela, igual). No início do microcontrole, a fila global antiga (a chave sem usuário nem atividade) é enviada ao SAP, o envio que ele recusa sai com registro no log, e a chave antiga é apagada quando esvazia; sem rede ela fica para o próximo início, e a ilegível sai com o conteúdo no log. As filas de atividades anteriores do mesmo usuário são reenviadas; a de outro usuário fica para o login dele. Antes, a fila era uma só por máquina, e o envio guardado de um operador saía no login do seguinte.
- Caminho longo: com a pasta do perfil ou de plugins do QGIS acima de 200 caracteres, o plugin avisa ao abrir o QGIS (barra de mensagens e log, aba "SAP Operador") e no primeiro "Entrar" da sessão, com a orientação (perfil numa pasta curta e o QGIS aberto com `--profiles-path`). No Windows o `qgis-bin.exe` não abre arquivo acima de 260 caracteres, e o DsgTools, de módulos fundos, falha ao carregar. Só no Windows.
- Desfazer com a resposta perdida (decisão do chefe da DGEO, 2026-12-05): o desfazer nomeia o salvamento que desfaz (`revision`, o `undoable` de `GET /saves`), e o plugin exige do serviço a capability `undo_target`. O alvo de um desfazer sem resposta fica no perfil do QGIS e é o que o próximo desfazer leva, no painel e na camada, também depois de fechar o QGIS; se o primeiro chegou, o serviço responde o recibo dele e o painel avisa que nada foi desfeito de novo. Antes, repetir o desfazer relia a geração e desfazia o salvamento ANTERIOR. Um salvamento novo apaga o alvo guardado.

Remoção:
- O modo local por banco: a leitura de `public.sap_local`, o login com conexão PostgreSQL salva no QGIS (`getDatabaseSettings`), o `postgresql.py` e o `psycopg2`, e os `getDatabase*` do modelo da atividade local. Atividade levada a campo por um SAP Gerente anterior à 2.5.0 (pacote em `public.sap_local`) não abre nesta versão.
- `campo.nomeDoArquivo` e `campo.localizarArquivo`, sem uso desde que o arquivo vem do "Abrir campo".
- A senha do SAP não fica mais no projeto (D6): a variável `productiontools:password`, em base64 (que não é cifra), não é gravada, e a de um projeto antigo sai no login e ao abrir o projeto. A senha vive só na memória da sessão do QGIS; o projeto reaberto pede a senha de novo (a do login desta sessão vale, do mesmo usuário), e sem ela as camadas da atividade ficam fechadas, com o aviso.
- As conferências de atualização antes do login (no "Entrar" e no projeto reaberto), que sobraram da conferência que agora roda depois do login.
- Código morto: o "Finalizar" do modo campo (chamava um `LocalSapCtrl.showEndActivityDialog` que não existe, atrás de um botão escondido), o provedor de processing desligado (`modules/qgis/processingAlgs/`, `fpProcessingProviderSingleton.py`, `processingProviderFactory.py`, `loadProcessingProvider`) com o corretor ortográfico `modules/spellchecker/` (13 MB), os lançadores do DsgTools sem uso (`MatchAndApplyQmlStylesToLayers`, `AssignConditionalStyleToLayers`, `SetRemoveDuplicateNodePropertyOnLayers`, `AssignDefaultFieldValueToLayers`, `AssignExpressionFieldToLayers`), os blocos comentados que os chamavam, `getLayersQml`, `getLayerConditionalStyle` e os auxiliares que só eles usavam, e os widgets `routinesDialog`, `loadLocalActivity` (com o builder), `managementWidget` e `activityDataSummary` (com os `.ui`).

Correção de bug:
- Verificador da moldura: a unidade de trabalho com EPSG diferente do da camada fazia o plugin apagar TODA feição adquirida, com "fora da moldura". O pacote traz a UT no EPSG dela (`SRID=31982;...`, por exemplo), o plugin cortava o `SRID=` e comparava as coordenadas com a feição no SRC da camada (a versionada em 4674) sem transformar, e nada intersectava; a geometria editada era desfeita do mesmo jeito. Agora o verificador recebe a moldura com o EPSG e a leva ao SRC da camada ativa antes de comparar, na aquisição e na edição de geometria, no modo remoto e no campo. Moldura sem EPSG, EPSG inválido ou transformação que falha desligam a verificação com o motivo no log, sem apagar nada do operador.
- `startPluginExternally` guardava com `if` só o fechamento do painel e usava o controlador logo depois de qualquer jeito; a guarda cobre agora o método inteiro, que devolve o painel aberto, ou None.
- Reportar problema: o polígono era capturado no SRC do canvas e mandado com `SRID=4326`, e o rubber band se desenhava com os pontos em 4326 sobre o canvas UTM; o transform era fixado uma vez na ferramenta, que é singleton. Agora o desenho fica no SRC do canvas e a passagem para 4326 acontece no envio, com o SRC do canvas daquele momento. O diálogo ligava o sinal da ferramenta a cada clique em "Marcar" e nunca desligava; liga uma vez e desliga ao fechar.
- Grade de revisão (remoto e campo): as células nascem no SRC da moldura (em geral UTM) e eram gravadas na `aux_grid_revisao_a` sem reprojetar; agora passam ao SRC da camada de grade antes do `addFeatures`.
- Insumos WFS (tipo 7), URL (tipo 5) e insumo físico (tipo 4): o carregamento recebe um insumo por vez (o dicionário do SAP) e iterava como lista; o WFS e a URL quebravam e o insumo físico mostrava os nomes das chaves.
- Convergir vértices: com mais de uma camada selecionada, o círculo era transformado no lugar a cada camada e acumulava as transformações; agora cada camada usa a sua cópia.
- Insumo raster por rede no Linux: a senha do SMB ia na linha de comando, legível por qualquer usuário da máquina; agora usuário, senha e domínio vão no ambiente do processo filho, e o comando sai sem shell.
- Microcontrole (J14/D9): a fila do QSettings parava no primeiro erro, e um envio que o SAP recusa (400, 413) ficava na frente para sempre, travando os seguintes até o corte de 1000. Agora a recusa do SAP a um envio o descarta, com registro no log, e a fila segue; a falta de rede, o 5xx, o 401 e o 403 param a fila e guardam tudo para o próximo envio. O envio novo recusado não entra mais na fila.
- Verificador da moldura: o `stop()` apagava as operações com `del`, e o segundo `stop()` sem `start()` no meio (duas filas vazias seguidas) levantava `AttributeError`, como o `start()` seguinte, que começa por `stop()`. Agora o `stop()` é idempotente (as operações viram None) e o `checkOperations()` parado não faz nada.
- Dividir e fundir depois de uma queda (J6): a operação que o serviço gravou e cuja resposta não chegou, repetida pelo operador, levava o 409 "não existe viva" cru, com a camada desatualizada. O plugin guarda no perfil a tentativa sem resposta (repositório, operação, classe e originais, sem a geração). No 409 da mesma operação, o código decide primeiro: `not_alive` (o serviço novo) ou `conflict` (o anterior, que não distingue) leva à leitura da linhagem das originais, como confirmação; depreciadas por um evento da mesma operação com o mesmo motivo, o operador vê "A operação já tinha sido gravada no servidor; a camada foi relida." e a camada é relida. O 409 de outro código (geração vencida) é erro sem ler a linhagem, e a tentativa continua guardada; o 409 sem queda anterior, ou com a original depreciada por outro evento, continua erro.
- "Conflitos pendentes": a sessão a retomar era a última pull preparada da listagem, supondo ordem de criação, mas o serviço lista por identificador (UUID aleatório), e com os UUIDs na ordem inversa o plugin retomava a sessão velha. Agora vale o `prepared_at` da listagem (a mais nova preparada primeiro, capacidade `session_order` do serviço); sem o campo, a ordem da listagem de trás para frente, como antes.

## 4.4.1

Correção de bug:
- Conflito do versionamento: "Manter o meu" e "Manter o deles" mandavam a justificativa em branco, e "Editar resultado" mandava o que fosse digitado, inclusive nada. O serviço do versionamento recusa justificativa em branco (409 "Justificativa obrigatória para resolução."), então resolver um conflito sem texto falhava em produção; as provas não mostravam porque sempre passavam a justificativa e o servidor falso não a conferia. Agora (decisão de 2026-10-15) a justificativa é opcional em "Manter o meu", "Manter o deles" e na aceitação da depreciação, e, deixada em branco, vai com o nome da decisão, os mesmos textos do dsg-edit 0.5.1: "Manter o meu (sem justificativa)", "Manter o deles (sem justificativa)" e "Aceitar a depreciação (sem justificativa)". Em "Editar resultado" ela é obrigatória: em branco, o formulário não fecha, mostra o motivo e nada vai ao serviço. A justificativa digitada vai sem os espaços das pontas, e só espaços vale como em branco, como no serviço.
- Painel do versionamento: "Dividir feição" e "Fundir feições" mandavam o motivo em branco quando o campo ficava vazio, e o serviço recusa (409 "Motivo obrigatório: a operação de linhagem registra por que a feição original deixou de existir."). Agora o motivo é obrigatório: em branco ou só de espaços, o formulário não fecha, mostra a recusa e nenhum pedido sai; a mesma recusa vale em `split()`/`fuse()` chamados sem o formulário. O motivo digitado vai sem os espaços das pontas.

Melhorias:
- A tela de conflitos ganhou o campo "Justificativa", usado por "Manter o meu" e "Manter o deles" (antes esses botões não tinham onde receber uma) e trazido para o formulário de "Editar resultado" e da depreciação.

## 4.4.0

Remoção:
- O plugin atende só a base versionada (decisão de 2026-10-15: no SAP 3.0 toda produção é base versionada, o tipo 4 de `dominio.tipo_dado_producao`, e os tipos 1, 2 e 3 deixam de existir). Saíram o carregamento das camadas pelo PostGIS (`LoadLayersFromPostgis` com o filtro SQL da unidade de trabalho, o agrupamento e o filtro pelo DsgTools), o mapa de valores lido do banco, as regras de formatação pelo algoritmo do DsgTools, a grade de revisão aberta do banco, a credencial efêmera `login_info`, a senha e o login do SAP gravados no pacote da atividade como credencial do banco (tipo 3), a leitura de `configuracao_producao` como "servidor:porta/banco", os módulos `modules/database` e `modules/sap/api/sapPostgres.py` (este já sem uso) e os lançadores `LoadLayersFromPostgis`, `GroupLayers`, `AssingFilterToLayers`, `AssignValueMapToLayers` e `AssignFormatRulesToLayers`. O parâmetro `databaseFactory` saiu dos controladores e de `main.py`.
- O plugin não lê mais `tipo_dado_producao_id`, `login_info` nem `configuracao_producao` para trabalhar: o servidor 3.38.0 deixa de mandar os dois últimos e manda o tipo por mais uma versão. Antes, o insumo de banco PostGIS lia o tipo, e a atividade que tivesse um dava KeyError quando o tipo faltasse.

Mudanças de comportamento:
- Atividade de dado de produção do tipo 1, 2 ou 3, ou do tipo 4 sem a seção `versionamento` (servidor antigo), é recusada com o motivo, em português, sem painel, sem camada e sem exceção: ao abrir a atividade, no projeto reaberto, no pacote que outro plugin entrega e no carregamento de camadas. O pacote sem o tipo e com a seção `versionamento` é aceito.
- Modo local: o login recusa, com o motivo, o pacote de `public.sap_local` de outro tipo (SAP Gerente antigo). O modo local da base versionada continua como na 4.3.0: o pacote mora em `public.sap_local` no banco local do login, as camadas abrem do GeoPackage de campo e o quadro "Controle" grava início, fim e usuário nessa tabela.
- Insumo de banco PostGIS (tipo de insumo 3): não recebe mais a credencial do banco da atividade, que a base versionada não tem, e o carregamento o recusa com o motivo, sem camada.

Correção de bug:
- Modo local: a trava de apontamentos da etapa de correção estava invertida (`if stepTypeId == 3 and checkStep:`): barrava a finalização com todos os apontamentos resolvidos e deixava passar o apontamento não resolvido. Agora barra o não resolvido, como no modo remoto.

## 4.3.0

Remoção:
- O FME saiu do plugin (decisão de 2026-10-14: o FME foi abandonado no SAP 3.0 e o serviço gerenciador_fme, aposentado). A lista de rotinas da atividade traz só os modelos do QGIS e a estatística de regras, em todo tipo de dado; saíram o módulo `modules/fme`, o lançador `RunFMESAP` e a recusa da rotina FME na base versionada. A chave `fme` que o servidor ainda mande no pacote da atividade é ignorada, e o pacote sem ela não quebra mais a lista (antes dava KeyError). O DsgTools não muda.

## 4.2.1

Correção de bug:
- Modo local: o tipo de produto da atividade é lido de `subtipo_produto`, como no modo remoto e no pacote do SAP 3.0; antes lia `tipo_produto`, que o pacote não traz, e o painel mostrava "-".

## 4.2.0

Melhorias:
- Grade de revisão na atividade de base versionada (tipo 4): a grade mora na classe `aux_grid_revisao_a` do repositório da atividade (o clone que o SAP cria com as camadas da subfase), abre pelo provedor do versionamento filtrada por unidade de trabalho e etapa, e a grade nova é gravada pelo provedor, pelas rotas do SAP, com a cobrança do modelo e da permissão da etapa; na finalização ela sobe ao bloco com o resto do clone. Sem a classe no repositório, a ferramenta de revisão não carrega e o motivo aparece na barra de mensagens (a camada `aux_grid_revisao_a` precisa estar entre as camadas da subfase).
- Rotinas FME na atividade de base versionada: a rotina que pede a conexão do banco da atividade (parâmetros `dbname`, `dbhost`, `dbport`, `dbuser` ou `dbpassword`) não roda, com o motivo, e nada vai ao FME; na lista de rotinas ela aparece marcada. O gerenciador do FME roda a rotina em outro servidor e só recebe parâmetros de texto, e a base versionada não tem banco: o que a rotina gravasse não passaria pelo serviço. A rotina que pede só a área (`dbarea`) e a subfase roda como antes, sem credencial.
- Modo local da base versionada: os valores padrão literais do modelo do clone (`dsg_model` do GeoPackage de campo) entram no formulário das camadas, como no provedor remoto; o valor padrão por expressão do modelo continua ignorado.

Correção de bug:
- Grade de revisão: a gravação da grade nova que o servidor (ou o banco) recusa não fica mais pela metade no buffer da camada, com a ferramenta de revisão ligada a uma grade vazia; a edição é desfeita e o motivo aparece.
- Modo local: recarregar o painel (depois de reportar problema) chamava `getActivity()` sem o pacote e montava o painel do modo remoto com o painel no lugar do `sap`; agora refaz o painel do modo local com o pacote já lido.
- Modo local: o usuário da atividade (`ultimo_usuario` dos valores padrão por camada) é lido de `usuario_uuid` do SAP 3.0; antes lia `usuario_id`, que o pacote não traz.
- `SapActivityLocal.getScale` estava definido duas vezes, e a primeira definição não era usada: saiu.

## 4.1.1

Correção de bug:
- Conflito no pull (atualizar e finalizar a atividade versionada): a tela tomava sempre a origem como "o meu", e na sessão do pull, que mora no clone do operador, a origem é o trabalho do outro; escolher "o meu" gravava o trabalho alheio. O lado agora vem do modo da sessão (pull ou merge). Achado pelo roteiro de ponta a ponta do SAP 3.0.

## 4.1.0

Melhorias:
- Modo local da base versionada (dado de produção do tipo 4). O pacote local que o SAP Gerente grava em `public.sap_local` traz, em `versionamento`, o nome do GeoPackage de campo (`arquivo`) e o `sha256` dele. Ao carregar as camadas, o plugin procura o arquivo na pasta usada da última vez nesta atividade e na pasta do projeto, e, sem ele, pede ao operador que o escolha (uma vez; a pasta fica lembrada). Antes da primeira abertura o SHA-256 do arquivo tem de ser o do pacote; a conferência fica registrada ao lado do arquivo (`<arquivo>.sap-conferido.json`), porque o QGIS muda os bytes do GeoPackage ao abri-lo, e daí em diante vale a identidade do repositório (`repo_id`). Arquivo que não confere, de outro repositório ou de clone encerrado é recusado com o motivo, e nada é carregado.
- As camadas do modo local da base versionada abrem direto do GeoPackage, pelo provedor `ogr` e sem rede, e são reconhecidas pela tabela do pacote (schema e nome) também quando o projeto é reaberto. Valem nelas os estilos, os apelidos, as ações, as regras de formatação, o filtro de subfase das camadas de apontamento, os temas, os menus de aquisição, a estatística de regras, a grade de revisão e os domínios do modelo do clone no formulário.
- Edição no GeoPackage de campo: a feição nova recebe a identidade (`dsg_id`) no formulário, e a identidade copiada ou inválida é trocada antes de gravar; a edição é capturada pelo próprio arquivo e registrada no servidor quando o SAP Gerente devolve o arquivo. A permissão da etapa gravada no clone vale na hora: classe sem permissão abre só para leitura, campo fora da permissão fica só leitura no formulário, e inserir, excluir, mexer na geometria ou num campo que a etapa não libera é desfeito com aviso, em vez de o servidor recusar o arquivo na volta.
- Filtro de subfase nas camadas de apontamento da atividade versionada. O provedor do versionamento passa a aceitar filtro de camada (a expressão do QGIS é avaliada sobre o cache local, e a leitura pelo canal binário não muda), e o endereço da camada guarda o filtro, como o PostGIS.

Correção de bug:
- Conflito na finalização da atividade versionada: a sessão é lida no repositório que o SAP informa no 409 (`repo_id`), inclusive quando é o próprio clone da atividade (sessão do pull); antes o plugin ia sempre ao repositório pai.
- Modo local: o painel não abria ("makeActivityDataWidget() missing 1 required positional argument: 'sap'", desde a 3.x) e o botão "Carregar camadas" não achava o modelo da atividade nem o carregamento por nomes. Também no modo local: temas e apelidos passam ao DsgTools no formato que ele lê, a escala nula do SAP 3.0 não interrompe mais o carregamento, a grade de revisão recebe a unidade de trabalho, a etapa e a atividade, e o pacote sem senha (o SAP Gerente não a grava mais) usa o banco do login do operador.
- `modules/database/postgres.py`: `getFilterValues` usava `currentDomain` antes de atribuí-lo (precedência do `:=`); a função não tem chamador.

## 4.0.0

4.0.0: contrato do SAP 3.0, só QGIS 4.

Requisito:
- Servidor SAP 3.x. O plugin recusa servidor 2.x no login ("Versão do servidor SAP incompatível"), e o SAP 3.0 recusa plugin antigo: os dois sobem juntos, sem compatibilidade com o SAP 2.3.x.
- Perfil de operador no módulo de produção do SAP 3.0. Sem ele o servidor responde 403, e o plugin mostra a mensagem do servidor.

Mudanças de contrato:
- Metadado de edição por EDIÇÃO, e não por folha: a tela "Editar metadados" grava por `versao_id` (era `produto_id`), e "Baixar JSON" pede `/metadados/json_edicao/produto/{uuid}` com o `uuid_versao` (era `produto_uuid`, que o SAP 3.0 não manda, e todas as folhas saíam "sem uuid, ignorado"). A lista mostra a versão ao lado da folha, e o arquivo baixado leva a versão no nome.
- Escala: no SAP 3.0 a escala é da folha, e o servidor manda `denominador_escala` derivado das folhas ligadas à unidade de trabalho, ou null quando elas têm escalas diferentes ou nenhuma. Com escala, o painel, as variáveis de projeto `escala` e `productiontools_scale` e a grade de revisão funcionam como antes. Com null, o painel mostra "Escala: -", as variáveis não são definidas (antes o carregamento de camadas falhava ao converter "-" em número) e a grade de revisão usa a das escalas menores que 1:10.000.
- Tipo de produto lido de `subtipo_produto` (era `tipo_produto`), que no SAP 3.0 vem da linha de produção.
- Usuário da atividade lido de `usuario_uuid` (era `usuario_id`).
- Acesso ao banco de produção (dado PostGIS com controle de permissão): quando o SAP 3.0 não consegue conceder o acesso, `login_info` chega como `{erro}`, e o plugin mostra essa frase em vez de falhar com KeyError. Sem `login_info`, avisa que o SAP não enviou o acesso.
- Rotinas FME: o gerenciador vem como `url` (era `servidor` e `porta`, que o SAP já não mandava).
- Sessão: o token vencido responde 401 no SAP 3.0, e é no 401 que o plugin refaz o login sozinho. O 403 (falta de perfil) e o 404 (atividade ou versão não encontrada) mostram a mensagem do servidor, em vez de "Token expirado" e "Servidor não encontrado".

## 3.31.0

Melhorias:
- Colunas ocultas por atividade. O SAP passa a enviar, na atividade, a lista de colunas que o projeto oculta por subfase e lote (configurada no SAP_Gerente). Ao carregar as camadas, o operador oculta essas colunas na tabela de atributos e no formulário de edição; nada é definido no plugin. Colunas que não existem na camada são ignoradas e registradas no painel de mensagens do QGIS, aba "SAP_Operador".
- Nova caixa "Exibir colunas ocultas" no painel do plugin (aparece só quando a atividade tem configuração). Marcada, reexibe as colunas na tabela e no formulário, com o estado original (inclusive listas de valores); desmarcada, volta a ocultá-las. Começa desmarcada a cada atividade.
- A troca de estilo do mapa reaplica o estado das colunas ocultas, pois o QGIS restaura o formulário salvo no estilo.

Requisito:
- Servidor SAP 2.3.6 ou superior. Em servidores anteriores o plugin funciona normalmente, sem colunas ocultas.

## 3.30.2

Correção de bug:
- Rotinas de modelo QGIS não falham mais com "TypeError: checkParameterValues(): argument 1 has unexpected type 'int'" quando o campo "parametros" do perfil de modelo é um valor JSON escalar (por exemplo "1"). Parâmetros vazios ou nulos são tratados como {}; JSON malformado ou que não seja um objeto exibe mensagem de erro clara.

## 3.30.1

Melhorias:
- O atualizador de plugins passa a consultar o metadata.txt de cada plugin do repositório de rede e ignora os que não declaram suporte à versão do QGIS em execução (qgisMinimumVersion/qgisMaximumVersion; sem máximo declarado, vale "<major do mínimo>.99"). Assim, builds para QGIS 3 não são mais instalados nem sobrescrevem plugins no QGIS 4. Cada plugin ignorado é registrado no painel de mensagens do QGIS, aba "SAP Operador".
- Remoção da ferramenta "Fechar linha", já incorporada ao DSGTools.
- Remoção de código sem uso: ferramentas "Aparar linha" e "Expandir linha", paginação de rasters (grupo "imagens_dinamicas"), ação vazia "Atualizador de plugins local" do menu e "Reclassify Mode" (desativado desde a 3.29.16; o atalho equivalente do DSGTools continua disponível).

Correção de bug:
- Versão exibida na tela de login sincronizada com o metadata.txt.

## 3.30.0

Melhorias:
- Captura de microcontrole da produção. Quando a subfase está configurada para monitoramento por feição, o operador acumula por camada as operações de inserção, remoção, atualização de atributo e atualização de geometria (com comprimento e vértices) e envia ao SAP no commit da camada e a cada 30 segundos. Quando configurada para monitoramento por tela, o operador amostra o extent e a escala do canvas a cada 30 segundos e envia em lote. Os envios que falham por falta de rede são bufferizados e reenviados no próximo envio bem-sucedido.

## 3.29.23

Correção de bug:
- Remoção do check de finalização de Workflow quando a etapa for de revisão.

## 3.29.22

Correção de bug:
- Correção do bug de necessitar relogar no SAP Operador ao finalizar uma atividade.

## 3.29.21

Melhorias:
- Remoção do check de regras quando etapa da atividade for Revisão.

## 3.29.20

Melhorias:
- Remoção da função de remover vértice duplicado direto na camada, pois estava quebrando o Snap;

## 3.29.19

Correção de bug:
- Corrige bug de integração com o DSGTools;

## 3.29.18

Correção de bug:
- Caso o operador finalize uma atividade e não exista outra disponível, ele recebe uma mensagem na tela do QGIS, fecha o SAP Operador e limpa o projeto.

## 3.29.17

Melhorias:
- Minor fix nos textos de representação das funções.

Correção de bug:
- Correção do bug de integração com o DSGTools;

## 3.29.16

Melhorias:
- Caso a subfase tenha Regras cadastradas, a atividade só poderá ser finalizada caso as regras de Atributo Incorreto e Atributo a ser Preenchido estiverem retornando zero erro.

## 3.29.15

Melhorias:
- Aviso no caso de Carregar Camadas não existam camadas associadas aquela subfase;

Correção de bug:
- Correção do bug de carregamento do aux_grid_revisao_a;

## 3.29.14

Melhorias:
- Altera a chave do grid de revisão para considerar unidade_trabalho_id e etapa_id, conforme modelagens Topo 1.4.3 e Orto 2.5.2. Alteração feita de forma a funcionar também com versões antigas do grid de revisão.

## 3.29.13

Correção de bug:

- Corrige bug camadas incomuns;

## 3.29.12

Correção de bug:

- Atualização na forma como o getPluginsVersions() realiza a leitura das versões de plugin no metadata.txt, utilizando o cp.read_file() e não o cp.readfp();
- Atualizado a função de carregar alias para as camadas.

## 3.29.9

Melhorias:

- Altera o comportamento default da configuração da ferramenta de revisão do dsgtools para Pan to Next;

Correção de bug:

- Corrige bug de limpar o projeto ao clicar em Finalizar atividade mesmo sem confirmar os dados de login;
- Corrige bug da construção do grid de revisão ao se carregar uma nova unidade de trabalho quando a moldura está em UTM;
- Corrige bug na integração do FP com o Workflow de Validação do DSGTools: erro python com atividades sequenciais terminadas;
- Corrige bug camadas incomuns;
- Ajusta mudança de API do estatísticas de regras do DSGTools;
- Corrige carregamento de domínios;
- Corrige bug com carregamento de temas;
- Corrige tamanho de grid para produtos de grandes escalas.
- Corrige bug para carregar atividade via SAP_Gerente;
