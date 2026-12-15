@echo off
REM ============================================================
REM atualizar.bat - Atualiza o painel local E publica no GitHub.
REM Faz tudo: roda ep_atualizar.py + copia + git push.
REM
REM USO: duplo clique neste arquivo (depois de clicar no favorito
REM      "EP Salvar Pauta" no Chrome com SPPILOTS aberto).
REM ============================================================
setlocal
REM Saida em UTF-8 (sem isso, rodando escondido pelo agendador, o Python falha ao imprimir acentos/simbolos)
set "PYTHONIOENCODING=utf-8"
REM O painel so e aberto pelo proprio .bat (modo manual); o Python nao abre aba
set "E2D_NAO_ABRIR=1"
REM Pasta do projeto = a propria pasta deste .bat (funciona em qualquer computador)
set "PROJETO=%~dp0"
set "PROJETO=%PROJETO:~0,-1%"
REM Copia local do repositorio do site (git clone de github.com/rfvb16/ep-santos)
set "PUBLICO=%USERPROFILE%\ep-santos-publico"

cd /d "%PROJETO%"

REM 05/11/2026: nao roda duas atualizacoes ao mesmo tempo (uma le arquivo que a outra esta gravando)
set "LOCK=%PROJETO%\atualizando.lock"
if exist "%LOCK%" (
    powershell -NoProfile -Command "if(((Get-Date)-(Get-Item -LiteralPath $env:LOCK).LastWriteTime).TotalMinutes -lt 15){exit 1}else{exit 0}"
    if errorlevel 1 (
        echo [AVISO] Ja existe uma atualizacao rodando. Aguarde uns minutos e tente de novo.
        if /i not "%~1"=="auto" pause
        exit /b 0
    )
)
echo %date% %time%> "%LOCK%"

echo.
echo ====================================================
echo  ATUALIZAR PAINEL EP - Local + Online
echo ====================================================
echo.

REM 1. Roda ep_atualizar.py
echo [1/4] Rodando ep_atualizar.py...
echo.
python ep_atualizar.py
if errorlevel 1 (
    echo.
    echo [ERRO] Falha em ep_atualizar.py. Abortando.
    if /i not "%~1"=="auto" (pause) else (timeout /t 5 /nobreak >nul)
    del /f /q "%LOCK%" >nul 2>&1 & exit /b 1
)

echo.
echo ====================================================
echo  Painel local atualizado. Publicando online...
echo ====================================================
echo.

REM 2. Verifica se ep_painel.html existe
if not exist "%PROJETO%\ep_painel.html" (
    echo [ERRO] ep_painel.html nao foi gerado.
    if /i not "%~1"=="auto" (pause) else (timeout /t 5 /nobreak >nul)
    del /f /q "%LOCK%" >nul 2>&1 & exit /b 1
)

REM Modo manual: abre o painel local logo que ele fica pronto (05/11/2026), mesmo que a publicacao falhe depois
if /i not "%~1"=="auto" start "" "%PROJETO%\ep_painel.html"

REM 09/12/2026: guarda a previsao do painel E2D e a escalacao E12 publicada (estudos\previsao_log), para medir a previsibilidade. Nao mexe no painel.
python "%PROJETO%\snap_previsao.py" >nul 2>&1

REM 15/12/2026: widget de celular "Vez E12" (posicao na vez da E12 e proxima manobra). So le o que o gerar_2026.py gravou; grava ao_vivo\widget_e12.json e copia para o site (widget_e12.json). Nao mexe em nenhum painel. Registro: ao_vivo\widget_e12.log
python "%PROJETO%\publicar_widget.py" >nul 2>&1

REM 12/12/2026: publica o painel principal ja aqui, antes do Marco Zero, do hibrido e do relatorio (o site nao espera ~6 min).
REM Se falhar, nada muda: o envio completo do fim (com os reparos do git) publica tudo de novo.
if exist "%PROJETO%\ep_painel_publico.html" (copy /Y "%PROJETO%\ep_painel_publico.html" "%PUBLICO%\index.html" >nul) else (copy /Y "%PROJETO%\ep_painel.html" "%PUBLICO%\index.html" >nul)
pushd "%PUBLICO%"
git rev-parse --verify -q HEAD >nul 2>&1 && git add index.html >nul 2>&1 && (if exist widget_e12.json git add widget_e12.json >nul 2>&1) & git rev-parse --verify -q HEAD >nul 2>&1 && git commit -m "Painel principal" >nul 2>&1 && git push origin main >nul 2>&1
popd

REM 10/11/2026: painel paralelo MARCO ZERO (local: ep_painel_marco0.html; site: marco0.html).
REM Nao mexe no painel oficial; se falhar, o oficial e publicado normalmente. Registro: marco0\ultima_rodada.log
del /f /q "%PROJETO%\ep_painel_marco0_publico.html" >nul 2>&1
python "%PROJETO%\painel_marco0.py" > "%PROJETO%\marco0\ultima_rodada.log" 2>&1

REM 07/12/2026: painel paralelo HIBRIDO (local: ep_painel_hibrido.html; site: hibrido.html).
REM Nao participantes (hibrido\config.json) seguem a E12 como os tarjas pretas. Nao mexe nos outros paineis. Registro: hibrido\ultima_rodada.log
del /f /q "%PROJETO%\ep_painel_hibrido_publico.html" >nul 2>&1
python "%PROJETO%\painel_hibrido.py" > "%PROJETO%\hibrido\ultima_rodada.log" 2>&1

REM 12/12/2026: pagina "Pauta por bigrama" da E2D original x E12 real (local: ep_pauta.html), com descanso pelo criterio do relatorio.
REM So le a planilha da E2D; nao mexe em nenhum painel. Registro: pauta_bigrama.log
REM 12/12/2026: o relatorio e gerado no maximo 1 vez por hora (se ep_pauta.html tiver menos de 55 min, pula), para a rodada caber em 10 min.
set "PAUTA_H=%PROJETO%\ep_pauta.html"
powershell -NoProfile -Command "if((Test-Path -LiteralPath $env:PAUTA_H) -and (((Get-Date)-(Get-Item -LiteralPath $env:PAUTA_H).LastWriteTime).TotalMinutes -lt 55)){exit 1}else{exit 0}"
if not errorlevel 1 python "%PROJETO%\pauta_bigrama.py" > "%PROJETO%\pauta_bigrama.log" 2>&1
REM 12/12/2026: relatorio de cada simulacao (Marco Zero e hibrido), tambem 1 vez por hora; cada painel abre o seu.
set "PAUTA_H=%PROJETO%\ep_pauta_marco0.html"
powershell -NoProfile -Command "if((Test-Path -LiteralPath $env:PAUTA_H) -and (((Get-Date)-(Get-Item -LiteralPath $env:PAUTA_H).LastWriteTime).TotalMinutes -lt 55)){exit 1}else{exit 0}"
if not errorlevel 1 python "%PROJETO%\pauta_bigrama.py" "%PROJETO%\marco0\ao_vivo\E2D_2026_marco0.xlsx" "%PROJETO%\ep_pauta_marco0.html" Marco0 > "%PROJETO%\marco0\pauta_bigrama.log" 2>&1
set "PAUTA_H=%PROJETO%\ep_pauta_hibrido.html"
powershell -NoProfile -Command "if((Test-Path -LiteralPath $env:PAUTA_H) -and (((Get-Date)-(Get-Item -LiteralPath $env:PAUTA_H).LastWriteTime).TotalMinutes -lt 55)){exit 1}else{exit 0}"
if not errorlevel 1 python "%PROJETO%\pauta_bigrama.py" "%PROJETO%\hibrido\ao_vivo\E2D_2026_hibrido.xlsx" "%PROJETO%\ep_pauta_hibrido.html" Hibrido > "%PROJETO%\hibrido\pauta_bigrama.log" 2>&1

REM 3. Copia para pasta publica
echo [2/4] Copiando painel para pasta publica...
REM 05/11/2026: o site recebe a versao sem a margem extra (M); se ela nao existir, usa o painel completo
if exist "%PROJETO%\ep_painel_publico.html" (copy /Y "%PROJETO%\ep_painel_publico.html" "%PUBLICO%\index.html" >nul) else (copy /Y "%PROJETO%\ep_painel.html" "%PUBLICO%\index.html" >nul)
if exist "%PROJETO%\ep_painel_marco0_publico.html" copy /Y "%PROJETO%\ep_painel_marco0_publico.html" "%PUBLICO%\marco0.html" >nul
if exist "%PROJETO%\ep_painel_hibrido_publico.html" copy /Y "%PROJETO%\ep_painel_hibrido_publico.html" "%PUBLICO%\hibrido.html" >nul
REM 12/12/2026: relatorio "Pauta por bigrama" da E2D original (site: pauta.html; link no painel)
if exist "%PROJETO%\ep_pauta.html" copy /Y "%PROJETO%\ep_pauta.html" "%PUBLICO%\pauta.html" >nul
if exist "%PROJETO%\ep_pauta_marco0.html" copy /Y "%PROJETO%\ep_pauta_marco0.html" "%PUBLICO%\pauta_marco0.html" >nul
if exist "%PROJETO%\ep_pauta_hibrido.html" copy /Y "%PROJETO%\ep_pauta_hibrido.html" "%PUBLICO%\pauta_hibrido.html" >nul

REM 4. Commit + push
cd /d "%PUBLICO%"

echo [3/4] Commitando alteracoes...
REM Se o indice do git corrompeu (ex.: computador desligou no meio), reconstroi
git status >nul 2>&1
if errorlevel 1 (
    echo [AVISO] Indice do git corrompido - reconstruindo...
    del /f /q ".git\index" >nul 2>&1
    git reset >nul 2>&1
)
REM Marcador da versao (main) corrompido - acontece quando o computador desliga no meio do commit (25/10 e 30/10/2026).
REM Volta o marcador para a ultima versao enviada ao GitHub (origin/main) e segue normalmente.
git rev-parse --verify -q HEAD >nul 2>&1
if errorlevel 1 (
    echo [AVISO] Marcador da versao do site corrompido - voltando para a ultima versao enviada...
    REM 05/11/2026: os dois marcadores podem estar zerados; pega a versao certa direto do GitHub
    set "_OK="
    for /f "tokens=1" %%a in ('git ls-remote origin refs/heads/main 2^>nul') do (
        >.git\refs\heads\main echo %%a
        >.git\refs\remotes\origin\main echo %%a
        set "_OK=1"
    )
    if not defined _OK for /f "usebackq delims=" %%a in (".git\refs\remotes\origin\main") do echo %%a> .git\refs\heads\main
    git fetch origin >nul 2>&1
    git reset origin/main >nul 2>&1
)
git add index.html >nul
if exist marco0.html git add marco0.html >nul
if exist hibrido.html git add hibrido.html >nul
if exist pauta.html git add pauta.html >nul
if exist pauta_marco0.html git add pauta_marco0.html >nul
if exist pauta_hibrido.html git add pauta_hibrido.html >nul
if exist widget_e12.json git add widget_e12.json >nul
REM Data/hora pelo PowerShell (o wmic foi removido nas versoes novas do Windows)
for /f %%a in ('powershell -NoProfile -Command "Get-Date -Format yyyy-MM-dd_HH:mm"') do set "_TS=%%a"
git commit --allow-empty -m "Painel %_TS%" >nul 2>&1
if errorlevel 1 (
    echo [ERRO] Falha no commit. Veja: cd "%PUBLICO%" e rode git status
    if /i not "%~1"=="auto" pause
    del /f /q "%LOCK%" >nul 2>&1 & exit /b 1
)

echo [4/4] Enviando pro GitHub...
git push origin main
if errorlevel 1 (
    echo.
    echo [ERRO] Falha no push. Verifique sua conexao.
    if /i not "%~1"=="auto" (pause) else (timeout /t 5 /nobreak >nul)
    del /f /q "%LOCK%" >nul 2>&1 & exit /b 1
)

echo.
echo ====================================================
echo  Sucesso! Tudo atualizado.
echo.
echo  Local:  ep_painel.html
echo  Online: https://rfvb16.github.io/ep-santos/
echo  Marco zero: https://rfvb16.github.io/ep-santos/marco0.html
echo  Hibrido: https://rfvb16.github.io/ep-santos/hibrido.html
echo          ^(aguarde 30s pra propagar^)
echo ====================================================
echo.

REM 5. Repositorio do motor (GitHub privado): envia o codigo se mudou. Nao interrompe o painel se falhar.
call "%PROJETO%\sincronizar_repo.bat"

REM Modo automatico (agendador): nao abre o navegador nem espera
if /i "%~1"=="auto" (del /f /q "%LOCK%" >nul 2>&1 & exit /b 0)

REM (o painel local ja foi aberto logo depois de gerado)

timeout /t 3 /nobreak >nul
del /f /q "%LOCK%" >nul 2>&1
