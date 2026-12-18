# Histórico de versões

## 18/12/2026
Pacote atualizado com o protótipo em uso em 18/12/2026. Resumo das mudanças desde 11/11 (detalhes na especificação, seções indicadas, e em `08_Hibrido_Marco_Zero_e_relatorios.md`):

- **Reordenação das 07:30, dois ajustes aprovados pela comissão em 17/12 (02, 5.6 e 5.21; `motor_e2d/regras_reordenacao.json`):**
  - *Sainte devendo a B* (status `HH:MM` depois das 07:30): o entrante do slot dele não herda a posição; vai para o fim da fila, na ordem em que os saintes estavam.
  - *Entrante no slot de uma tarja preta*: fica no lugar que a tarja ocupava na fila (antes ia sempre para o fim).
  - Sem o arquivo de regras, valem as regras anteriores. O Híbrido usa só o segundo ajuste.
- **Draga como manobra normal (11/12; 02, 5.13):** cada pernada é uma manobra, escalada pela fila. A regra de 27/10 (mesmo prático na ida e na volta) está desativada.
- **Manobra executada sem prático no SPPilots (11/12; 02, 5.22):** prático dispensado; a manobra sai da pauta do motor e não anda a vez da E12.
- **Vez da E12, seta por grupo (10/12; 02, 5.3.3 e 5.23):** uma seta por grupo de escala; o D1 retoma de onde o mesmo grupo parou 12 dias antes; quem é pulado não fica em lista de espera; tarja fora da vez é pulada uma vez depois. Previsão das 36 h seguintes: 45,6% → 78,0% de acerto.
- **Trocas anotadas na OBS do SPPilots (17/12; 02, 5.24):** "FO X LG" = FO fez no lugar do LG. A vez da E12 anda como se o LG tivesse manobrado; nos relatórios a manobra conta para o LG. Novo `raspar_obs_2026.py`; `raspar_historico.py` passa a achar as colunas pelo cabeçalho (desde maio a tela tem uma coluna a mais).
- **Cancelamentos (25/11 e 09/12; 02, 5.17):** navio de 2 práticos cancelado põe os dois na frente, na ordem em que estavam; vários cancelamentos vão à frente mantendo a ordem entre si.
- **Escala (24/11 a 18/12; 02, 5.25):** quem manobrou fora da escala entra na vaga de leitura menos confiável e a troca fica fixa (`dados/escala_substituicoes.json`); pilha com dois nomes sem risco usa o último e avisa; se a escala de um dia já começado muda, o período é recalculado (`dados/descongelar.json`); alerta de imagem da escala desatualizada; correção manual por dia em `dados/escala_manual.json` (vale por cima da leitura da imagem).
- **Painéis paralelos (estudo) e relatórios (08):** Marco Zero (10/11), Híbrido (07/12; mínimo de 4 participantes por dia desde 11/12; recomeço com entrantes na frente), página "Pauta por bigrama" para os três painéis (10/12 em diante; trocas, madrugada com início entre 00h e 06h00, variação da média), widget de celular "Vez E12" (15/12).
- **Código no repositório:** passam a ir também `gerar_hibrido.py`, `painel_hibrido.py`, `gerar_marco0.py`, `painel_marco0.py`, `pauta_bigrama.py`, `raspar_obs_2026.py`, `publicar_widget.py`, `snap_previsao.py`, `motor_e2d/sistema_creditos.py` e `motor_e2d/regras_reordenacao.json` (`sincronizar_repo.bat`).
- **`testes/esperado` regerado** com o código de 18/12 (com `regras_reordenacao.json`). Em relação ao esperado de 11/11, 9.496 das 11.320 manobras mudaram de prático (a primeira diferença no começo do ano muda a fila e tudo o que vem depois). `esperado_alternativo` (troca direta, `REORD=direto`) também regerado. Conferido: `rodar_referencia.py` + `comparar.py` 100% (Prático, Status e Escalação) e reprodutível; `testar_congelamento.py` (3 testes) e `testar_cancelamento.py` (2 testes) passam.

## 11/11/2026
- **Pacote atualizado com o protótipo em uso:** `codigo_referencia/` (painel, orquestrador e motor), as tabelas de T (`Tempo_T__2025_.xlsx`, com a tabela de mudanças de 314 pares de 06/11) e as listas de navios de passageiros passam a ser as mesmas do painel. Entram `vez_e12.py` e `tempos_passageiros.py`. O histórico em `dados/` vai até 11/11/2026.
- **`testes/esperado` regerado** com as regras em vigor (lancha por distância de 05/11, tabela de T das mudanças e par novo de 06/11). Em relação ao esperado de 29/10, 9.054 das 11.320 manobras mudaram de prático: uma diferença de T ou de lancha no começo do ano muda a fila e tudo o que vem depois. `esperado_alternativo` (troca direta) também regerado. Conferido: `comparar.py` 100% nos dois; `testar_congelamento.py` e `testar_cancelamento.py` passam.
- **Especificação:** lancha por distância descrita em 02, 3.8 (exemplo de 3.11 refeito, mesmo resultado); fila exibida do painel em 06, 6.2; posição da cancelada em 02, 5.17.

## 10/11/2026
- **Painel, coluna Escalação, a fila mostra a posição naquele momento, não é previsão (decisão da Praticagem):** a fila de cada linha fica congelada no momento da escalação (1 h antes); o número de cada especial é a posição dele na vez da E12 naquele momento, contando primeiro os pendentes e depois a volta a partir da seta, e pode passar de 12 (06, 6.2; `vez_e12.py`).

## 08/11/2026
- **Manobra cancelada na ordem da pauta:** a cancelada entra no motor na posição que tem na pauta ao vivo, e não no fim do grupo do mesmo horário; o prático dela fica fixo (02, 5.17).
- **Painel, relatório:** vai até a hora da rodada (a manobra que começa no último minuto já aparece) e mostra o total de manobras do porto em cada dia operacional (06).

## 07/11/2026
- **T automático de navio de passageiros:** a mudança de T fica só no registro interno (`dados/T_passageiros_mudancas.csv`) e não aparece mais no painel (02, 5.20).

## 06/11/2026
- **T das mudanças, método registrado e grupos reais (02, 5.19 e A.2):** tabela de 293 pares calculada com 717 mudanças reais (2025 + jan–set/2026). Ordem: berço → berço; grupo → berço ou berço → grupo; grupo → grupo (mediana); zona → zona (P60, Z3 sul e norte); padrão. Mínimo de 5 mudanças por nível, valores arredondados para cima em múltiplos de 5, sempre no sentido da mudança. Os berços numerados deixam de ser agrupados por zona e passam aos grupos definidos pela Praticagem (29–34, 35–39, 12P–20/21, 23–OUT etc.); EMBR. passa à Z3 norte. 67 pares mudaram, nenhum em 30 min ou mais.
- **T das mudanças, nível 5 (02, 5.19):** o "padrão do motor" dá lugar a uma regra provisória para mudanças dentro da Alemoa (destino AL 1/AL 2: 90; AL 3/AL 4: 75) e dentro do BTP (80), com todas as combinações na tabela (314 pares). Provisória: substituída pelo valor calculado quando houver 5 mudanças reais. Mudanças entre Alemoa, BTP e Cosipa não ocorrem.
- **T de mudança para par novo (02, 3.7, 5.19, 8.3; `ep_algoritmo.tm_par_novo`):** par que não está na tabela usa o berço vizinho mais próximo (mesma zona, mesmo sentido), depois o par inverso, depois o P60 do par de zonas (`TM_ZONA` refeito com 717 mudanças e a Z3 dividida). Erro médio em teste: 9,5 → 5,6 min. Nenhuma escalação atual muda (não há par novo na pauta).
- **Atualização das tabelas de T (02, 5.19):** janela móvel de 24 meses completos, recalculada a cada 3 meses (jan, abr, jul, out) com meses fechados; lista de mudanças de 15 min ou mais para aprovação da Praticagem; o sistema deve gravar o término real de toda manobra. No protótipo as tabelas ainda são recalculadas à mão.
- **T de navio de passageiros (02, 5.20):** 25 com entrada 75 / saída 60 para navio de passageiros; T automático por navio pelos tempos reais do SPPilots (3+ manobras, 10+ min de diferença); navio de carga fora.

## 05/11/2026
- **Margem extra (regra aprovada, a implementar):** prático escalado ainda a bordo da A e dentro do T da tabela pode pedir +1 h na disponibilidade, mantendo a posição na fila (02, 5.18).
- **Painel (já em produção), ainda não no código de referência:** lancha por distância (Atalaia → berço a 20 nós; embarque 12 min, desembarque 8 min), nova tabela de T das mudanças (mínimo 5 manobras por par, senão terminal, depois zona com P60), EMB-1/2 e 37.2 no cadastro de zonas. O `codigo_referencia` e o `testes/esperado` continuam com a regra anterior até serem atualizados.

## 03/11/2026
- **Tampermonkey v1.5, login automático:** quando a sessão do SPPilots cai, o login é refeito como na tela (formulário de verdade, o navegador grava o cookie novo), depois abre o contexto OPR e a pauta. Nova tentativa a cada 3 min, sem limite; a senha não é mais apagada sozinha e só é pedida com a página visível. Antes, o login pelo fetch dizia "ok" mas a pauta continuava sem sessão e a página ficava parada em "nova tentativa" (03).
- **Pauta sem depender do Chrome:** se a pauta enviada pelo Tampermonkey tiver mais de 8 min, a atualização entra no SPPilots com o próprio login e baixa a página da pauta (psh.asp), gravando pauta_rt.csv no mesmo formato do Tampermonkey (conferido byte a byte com a mesma página). O Chrome continua funcionando como antes; a validação da pauta (29/10) vale para as duas origens (03).

## 02/11/2026
- **Painel, cor das manobras:** a linha só fica vermelha (executada) quando o SPPilots já finalizou: está no histórico ou vermelha na pauta. Manobra em andamento (azul), lilás ou branca continua com a cor da pauta, mesmo passados 30 min do horário (antes ficava vermelha só pelo relógio). Fora da pauta e do histórico, vale o horário, como antes (06).

## 01/11/2026
- **Relatório enxuto:** saem as explicações do topo, as duas linhas "todos os práticos" e as linhas "Quantos" e "Abaixo de 5 h" do quadro; ficam descanso típico, manobras, trabalho na madrugada e a linha do tempo (06).
- **Relatório, dia a dia:** o relatório cobre os dias seguidos de serviço do prático até hoje (volta até a última folga, no máximo 8 dias = 4 turnos). Uma barra por dia, de 07:30 a 07:30; a de hoje (em azul) vai até agora e o resto fica "ainda não aconteceu", sem repetir o dia anterior. Descanso que passa para o dia vizinho mostra o número inteiro com ↔. A madrugada (0h–5h) fica sombreada. O quadro conta todos os dias da sequência (06).
- **Relatório, barra fixa de 48 h:** a barra mostra sempre exatamente as últimas 48 h, para todos os práticos (antes recuava até a última manobra de quem emendou). Descanso que começou antes aparece cortado, com o número inteiro (◂). Sai o "<2h" do amarelo (06).
- **Relatório, barra:** no trecho amarelo (dentro do ciclo, A→B), quando o tempo livre na Atalaia é de 2 h ou mais, a barra mostra esse tempo — o mesmo Δt da B na pauta (06).
- **Relatório por prático = últimas 48 h** (até onde a E12 já tem nome), não mais por turno: com as trocas, o prático emenda dias em qualquer ordem (D2 + D1 etc.). Intervalo que atravessa um dia de folga (pela escala do dia) fica fora da comparação, em cinza; se não houve folga, o 1º descanso conta da última manobra antes das 48 h e a barra recua até ela. Linhas pretas = virada do dia (07:30). Linha do dia: ontem e hoje (06).

## 31/10/2026
- **Painel, Δt da B = tempo livre na Atalaia:** da chegada na Atalaia depois da A (início + T + lancha) até a saída da Atalaia para a B (início da B − lancha até o embarque), sem nenhum deslocamento; 0 se não sobra tempo (antes: entre inícios) (06).
- **Relatório, linha do tempo:** quem emendou do turno anterior tem a barra começando na última manobra dele (E2D ou E12, a mais cedo), para o descanso que atravessa a troca de turno aparecer inteiro; linhas pretas marcam o início do turno e a virada do dia; marcas de 3 em 3 h alinhadas às 07:30. Quem veio de folga continua começando às 07:30 (06).
- **Relatório, correção:** quando o prático estava de serviço no dia anterior ao turno (sem folga), o 1º descanso conta a partir da última manobra dele, como no Δt da pauta (ex.: AD, CARDIFF 30/10 09:00, 20h22). Antes aparecia só "antes da 1ª manobra" (06).
- **Painel, descanso padronizado:** o Δt da A na pauta (amarelo) e o relatório usam o mesmo critério: do **fim** da manobra anterior (início + T + lancha até a Atalaia) até o **início** da manobra seguinte, sem descontar a 1 h de acionamento (decisão da Praticagem). Na B o Δt continua entre inícios (06).
- **Painel, relatório por prático refeito:** compara o descanso longo da E2D (da B até a A) com **todos** os intervalos da E12 real (na E12 todo intervalo é descanso); linha do dia com todos os práticos (descanso típico e % abaixo de 5 h); **linha do tempo** comparando as duas escalas no turno; intervalos marcados como descanso longo, dentro do ciclo, emendado, antes da 1ª manobra e em andamento (os quatro últimos fora da comparação). Saem "maior descanso", "descanso útil total" e as tabelas de manobras e intervalos: a linha do tempo mostra tudo (passar o mouse ou tocar num trecho mostra a manobra ou o descanso) (06).
- **Painel, correção:** em navio de 2 práticos o Δt da A agora fica amarelo também quando o Δt do outro prático está em branco (antes, com uma parte só, o destaque se perdia) (06).
- **Painel, ⚠ "Escalado ainda em manobra":** aparece sempre que, na escalação (1 h antes), a manobra anterior do mesmo prático ainda não terminou pelo T, em A ou B (antes: "Escalado ainda a bordo", só na B e com mais de 30 min pela frente) (06).

## 29/10/2026
- **Painel recusa pauta de outra página:** se a maioria das manobras já passadas da `pauta_rt.csv` não existe no histórico (mín. 5), ela é guardada em `dados/pauta_rejeitada_<data hora>.csv` e o painel usa a última pauta boa (`dados/pauta_rt_ultima_boa.csv`). Caso: 29/10 15:03, 73 manobras de outra consulta congeladas por engano (removidas).
- **Painel, relatório por prático:** o trecho das 07:30 até o 1º acionamento aparece como "07:30 → 1º acionamento" e não conta mais como descanso longo; a manobra cancelada entra no relatório (o descanso vai até o acionamento dela; não conta como manobra).
- **Painel:** a manobra cancelada depois da escalação aparece em verde, com o prático escalado e, na coluna A/B, o que ela seria (A ou B); o Δt (descanso) vai até o horário da cancelada, e a manobra seguinte conta a partir dela (06; 02, 5.17).
- **Correção:** manobra branca (`FUTURO`) atrasada, já passada do horário e ainda na pauta, continua no painel e no motor (antes sumia). Caso KACEY 29/10 11:30 (SI): sem ela a previsão da E12 punha o SI na manobra seguinte (SUPER TOMIYASU 15:00) (02, 5.16).
- **Manobra cancelada depois da escalação** (linha verde; decisão da Praticagem): não conta como manobra, o prático vai para a frente de todos e vale para a próxima manobra ainda não escalada (início a partir de 1 h depois de o cancelamento ser visto). Novo `dados/manobras_canceladas.csv`, variável `CANCEL` no motor, script do navegador v1.4 (envia a linha verde como `CANCELADA`) (02, 5.17). Novo `testes/testar_cancelamento.py`. Resultado do teste de 2026 não muda (100%).
- **Painel:** na coluna Δt, o valor da manobra A (descanso longo) aparece em negrito amarelo com contorno preto (06).
- **Painel:** em navio de 2 práticos a coluna A/B mostra sempre os dois status (A/A e B/B, além de A/B) (06).
- **Painel refeito do zero** com as regras corretas; o congelamento anterior (gerado com a troca direta) foi descartado e o congelamento recomeça a partir daí (02, 5.16).
- **Congelamento pela cor da linha** (decisão da Praticagem): a manobra fica fixa quando começa (azul) ou termina (vermelha), e não mais 1 h antes. Branca e lilás ainda podem mudar, inclusive com atraso. Novo arquivo `dados/escalacao_finalizada.csv` (02, 5.16).
- **Correção do congelamento:** manobra de especial (mapa da E12) nunca é congelada; o especial prevalece (02, 5.16). Caso: GOLDEN THETIS 29/10 10:30 (AG congelado no lugar do JA). Novo teste 3 em `testes/testar_congelamento.py`. Resultado do teste de 2026 não muda (100%).
- **Nova escalação volta ao modelo original (substituição indireta)**, o da apresentação e da planilha de 2025 (decisão da Praticagem). A troca direta, adotada em 24/10, fica disponível só com `REORD=direto`, para comparação (02, 5.6). Conferido: o código da regra indireta dá o mesmo resultado que a versão de 21/04/2026 em 30.000 casos aleatórios.
- `testes/esperado` regerado com a regra indireta. O esperado da troca direta foi mantido em `testes/esperado_alternativo/` e continua reproduzível (100% com `REORD=direto`).

## 28/10/2026
- **Escalação congelada** (decidida em 28/10): a partir de 1 h antes da manobra, o prático regular escalado fica fixo (`dados/escalacao_congelada.csv`, variável `FROZEN` no motor) (02, 5.16). Congelamento inicial 28/10 11:40; o passado anterior não foi reconstruído. Novo `testes/testar_congelamento.py`.
- **Manobras já iniciadas fora do histórico ("órfãs")** continuam no painel (02, 5.16).
- **Painel:** o ⚠ substitui o asterisco (passar o mouse ou tocar mostra "Risco de atraso" / "Escalado ainda a bordo"); especial escalado e não confirmado aparece em linha cinza (06).
- **Painel:** o giro sem atracar (FB → FB) passa a usar o T das linhas `GIRO …` no fim efetivo, na coluna lateral, no "⚠ livre hh:mm" e no ⚠ de observação (antes, 60 min) (02, 5.14).
- `testes/esperado` **não mudou**: o conjunto de teste não usa congelamento e continua 100% igual (11.320 manobras).
- **Regra da draga** (decidida em 27/10): manobras em sequência da draga ficam com o mesmo prático, como A e B (02, 5.13). Corrigido o caso de navio de 2 práticos ser tomado por draga.
- **Giro sem atracar** (FB → FB): linhas GIRO TECON 90, EMBRAPORT 135, BTP 155, ALEMOA 160 na tabela de T (02, 5.14).
- **Escala real** lida da escala gráfica do SPPILOTS (provisório; em produção, ler do banco) (02, 5.15).
- **Painel:** coluna Δt entre inícios (substitui "DL (efetivo)"); coluna Escalação oculta com botão; asterisco de observação (06).
- **Créditos removidos** de todo o código (já não tinham efeito). Resultado do motor idêntico.
- Arquitetura: integração direta com o banco do SPPILOTS, contingência com motor reserva, controle de versões (03, 3.3).
- `testes/esperado` regerado com o motor atual.

## 24/10/2026
- Nova escalação por troca direta (02, 5.6).

## 21/10/2026
- Primeira versão do pacote.
