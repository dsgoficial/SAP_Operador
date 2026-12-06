# CHANGELOG

## 3.31.5

Código que estava só na pasta de rede, trazido para o git:
- A pasta do repositório de plugins do SAP 2.3.5 servia aos operadores, como 3.31.1, uma cópia de trabalho de 26/10/2026 que não era nenhum commit do GitHub. O que ela tinha e o git não tinha volta para a qgis4 e segue na produção: o "Verificador de nomes" (revisão ortográfica em lote do atributo `nome`, com sugestões, palavras ignoradas na sessão, filtro de contexto para siglas e nomes próprios, e a marcação no formulário e na tabela de atributos), a ferramenta "Cortar feições" (divide feições sem copiar as colunas únicas com default no banco, o que evita a varredura de unicidade do corte nativo do QGIS) e a integração com o FME, que a 3.31.1 do git tinha removido e a produção nunca deixou de ter.
- Ficam também as correções da qgis4 posteriores à cópia: a 3.31.2, a 3.31.3 e o verificador da moldura da 3.31.4 (UT noutro EPSG não apaga mais as feições do operador).

## 3.31.4

Correção de bug:
- Verificador da moldura: com a unidade de trabalho num EPSG diferente do da camada, o plugin apagava TODA feição adquirida, com "A aquisição da camada ... está fora da moldura!", e desfazia toda geometria editada. O SAP manda a UT no EPSG dela (`SRID=31982;...`, por exemplo); o plugin cortava o `SRID=` e comparava as coordenadas da UT com a feição no SRC da camada (em geral 4674) sem transformar, e nada intersectava. Agora o verificador recebe a moldura com o EPSG e a leva ao SRC da camada ativa antes de comparar, na aquisição e na edição de geometria, no modo remoto e no local. Moldura sem EPSG, EPSG inválido ou transformação que falha desligam a verificação com o motivo no log (aba "SAP Operador"), sem apagar nada do operador. Mesmo conserto da 4.5.0 do SAP 3.0.

## 3.31.3

Correção de bug:
- Revisão por grade (DSGTools): ao carregar a camada de grade, o clique interno em "preparar" validava os campos antes de a seleção de 'visited' e 'rank' pegar, gerando o aviso "Invalid attribute filter! Select a boolean field.". O clique interno agora é bloqueado e refeito depois de garantir a seleção dos campos.

Melhorias:
- Colunas ocultas: o registro passa a usar a aba "SAP Operador" do painel de mensagens do QGIS, e colunas ocultas que não existem na camada deixam de gerar mensagem.

## 3.31.2

Correção de bug:
- Abrir um projeto salvo de atividade não retoma mais a edição. Antes, o projeto reaberto autenticava com as credenciais gravadas e deixava editar sem armar o microcontrole (feição e tela), gerando produção sem telemetria. Agora o plugin limpa o projeto e exibe o aviso para fazer login no SAP_Operador e carregar as camadas da atividade.

## 3.31.1

Melhorias:
- Remoção da integração com o FME. O DSGTools 5.3.5 retirou o algoritmo "Run Remote FME Workspace" (dsgtools:runremotefme), que o plugin chamava para rotinas do tipo FME, e o FME saiu de uso na produção. O plugin deixa de consultar o servidor FME ao montar a lista de rotinas da atividade; com o servidor FME fora de alcance, essa consulta levantava erro de conexão. Atividades que ainda trazem configuração de FME no SAP seguem funcionando, só sem essas rotinas na lista.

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