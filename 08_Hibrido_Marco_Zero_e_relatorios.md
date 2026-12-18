# Painéis paralelos (Marco Zero e Híbrido), relatórios e widget

Praticagem do Porto de Santos (ZP-16) · versão de 18/12/2026

Este documento descreve o que roda no protótipo além do painel E2D principal. Os painéis paralelos são **estudos**: servem para a Praticagem avaliar cenários antes de decidir. Não fazem parte do escopo mínimo de produção (01), mas usam o mesmo motor e as mesmas regras (02). Em caso de dúvida, vale o código em `codigo_referencia/`.

Todos rodam **depois** do `gerar_2026.py` normal, a partir dos arquivos de entrada do motor que ele acabou de gravar, e **não mexem** em nenhum arquivo do painel principal. Cada um tem a sua pasta, o seu congelamento e os seus arquivos `motor_e2d/_*_<painel>.*`.

| Painel | Página publicada | Código |
|---|---|---|
| E2D (principal) | `index.html` | `ep_atualizar.py`, `gerar_2026.py`, `motor_e2d/` |
| Marco Zero | `marco0.html` | `painel_marco0.py`, `gerar_marco0.py` |
| Híbrido | `hibrido.html` | `painel_hibrido.py`, `gerar_hibrido.py` |
| Pauta por bigrama (um por painel) | `pauta.html`, `pauta_marco0.html`, `pauta_hibrido.html` | `pauta_bigrama.py` |

O `atualizar.bat` chama tudo, nesta ordem: `ep_atualizar.py`, `snap_previsao.py`, `publicar_widget.py`, `painel_marco0.py`, `painel_hibrido.py`, `pauta_bigrama.py` (três vezes) e, no fim, `sincronizar_repo.bat`. Os relatórios "Pauta por bigrama" só são refeitos quando a página tem mais de 55 min.

## 1. Marco Zero (desde 10/11/2026)

A E2D começa num horário definido (`marco0/inicio.json`, campo `marco`); antes disso não existe E2D neste painel.

- **Fila inicial:** a seta da E12 naquele momento (`fila`), com os pendentes primeiro.
- **Quem estava a bordo pela E12** (`ocupados`) só fica disponível pela regra normal (início + T + margem + lancha) a partir da última manobra real antes do marco.
- Daí em diante é o motor de sempre, com as mesmas regras e a mesma pauta do painel principal. Congelamento próprio: `marco0/escalacao_finalizada.csv`.
- Marco em uso: 01/12/2026.

## 2. Híbrido (desde 07/12/2026)

Cenário em que só parte dos práticos participa da E2D.

### 2.1 Configuração (`hibrido/config.json`, não versionado)

```json
{
 "inicio": "2026-01-01 07:30",
 "minimo_participantes": 4,
 "nao_participantes": ["AD", "AG", "..."],
 "obs": "texto livre"
}
```

O arquivo fica fora do repositório porque o `.gitignore` exclui todo `config.json`. Em 18/12/2026: 38 participantes e 20 não participantes (AC, FA, HB e ZI incluídos nos dias em que aparecem na escala).

### 2.2 Regras

1. **Não participantes seguem sempre a vez da E12**, como as tarjas pretas: fazem exatamente as manobras que a E12 dá a eles; a E2D nunca os chama. No motor eles entram no lugar das tarjas (`ESP_SET`).
2. **Participantes rodam a E2D entre si**, com as regras do painel principal.
3. **Mínimo por dia:** dia operacional com menos de `minimo_participantes` participantes na escala roda **todo pela E12**, inclusive para os participantes. Mínimo 4 desde 11/12/2026 (antes 6).
4. **Recomeço depois de um dia pela E12 (11/12/2026):** no dia em que a E2D volta, os não participantes seguem a seta da E12; os participantes que **entram** vão na frente, na ordem da escala do dia; os que **permanecem** vão atrás, pela hora de **início** da última manobra no dia pela E12. Todos começam zerados (todo mundo faz A; créditos mantidos; B pendente dispensada).
5. **Navio de 2 práticos:** o não participante fica na mesma função (1º ou 2º prático) que tem na E12 (10/12/2026).
6. **Reordenação das 07:30:** vale o ajuste "lugar físico" (02, 5.21) também para não participantes; o ajuste "sainte devendo B → fim" **não** vale no Híbrido (`REORD_PEND=herda`).
7. **Vez da E12 sem nomes repetidos:** o Híbrido usa uma cópia da previsão da E12 que não repete o mesmo prático na lista de espera (`_especiais_live_hib.xlsx`, 02, 5.23).

`gerar_hibrido.py` gera, a cada rodada, cópias próprias do motor (`motor_e2d/_ep_sim_hibrido.py` e `_motor_hibrido.py`) com pequenas inserções sobre o código do motor principal. Se o motor principal mudar nos pontos de inserção, o script para com erro em vez de rodar uma versão errada.

### 2.3 Em estudo, não instalado (18/12/2026)

Regra de ajuda quando falta participante: se nenhum participante está disponível pela conta da E2D, vai o que fica livre primeiro, se realmente livre (início + T + lancha, sem margem); se nenhum está realmente livre, puxa-se o próximo **não participante** livre na vez da E12, que depois é pulado uma vez. Tarjas nunca são puxadas. Em 2026 não haveria nenhuma puxada; no teste de estresse até 70 manobras por dia, no máximo cerca de 2 puxadas por dia, e as tarjas ficaram intactas em todas as rodadas.

## 3. Relatório "Pauta por bigrama" (`pauta_bigrama.py`, desde 10/12/2026)

Página única por painel: escolhe-se um bigrama e um período e vê-se a pauta dele na simulação, ao lado da E12 real, com botão de imprimir / salvar em PDF. Só lê a planilha do painel; não mexe em nenhum arquivo do motor. Considera só **dias fechados**.

- **E12 real:** histórico do SPPILOTS e, depois dele, as manobras da pauta atual que já têm prático.
- **Trocas (17/12/2026):** "A X B" na OBS conta para B (02, 5.24). Fontes: `dados/obs_sppilots_2026.csv`, coluna Obs do histórico e fim de "Celulas" da `pauta_rt.csv`. O painel (relatório ao clicar no bigrama) usa as mesmas fontes e a mesma regra.
- **Madrugada (17/12/2026):** noites e manobras de madrugada contam manobras com **início entre 00h e 06h00** (acionamento até as 05h). O tempo trabalhado na madrugada continua sendo as horas de trabalho entre 0h e 5h.
- **Variação da média (17/12/2026):** ao lado do total de manobras aparece, entre parênteses, a diferença em relação ao esperado. O esperado é a soma, em cada dia de serviço do prático no período (e nos filtros), da média de manobras dos colegas de serviço naquele dia, sem tarjas e, no modelo E2D do Híbrido, sem não participantes. O mesmo vale para a madrugada. Para comparar práticos que trabalharam em dias diferentes, olha-se esse número, e não os totais.
- Tarjas pretas não entram nas médias.

## 4. Widget de celular "Vez E12" (`publicar_widget.py`, desde 15/12/2026)

Só lê os arquivos que o `gerar_2026.py` gravou (pauta do motor, previsão da E12, estado da vez, turnos e `pauta_rt.csv`) e grava `ao_vivo/widget_e12.json`, copiado para o site como `widget_e12.json`. Para cada prático: dia de serviço (D1/D2), posição na vez da E12, próxima manobra prevista e próximo turno; e a lista dos próximos 30 navios. Erros vão só para `ao_vivo/widget_e12.log`; o script nunca interrompe a atualização.

## 5. Outros

- `snap_previsao.py`: a cada rodada guarda a previsão do painel E2D (prático simulado em cada manobra das próximas 36 h) e a escalação da E12 publicada no SPPILOTS (`estudos/previsao_log/`), para medir depois com quanta antecedência cada previsão acerta. Não muda nada no painel.
- `raspar_obs_2026.py`: recoleta a coluna OBS do histórico (02, 5.24). A senha é digitada por quem roda; nada é gravado.
