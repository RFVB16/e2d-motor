"""
raspar_obs_2026.py — recoleta a coluna OBS do histórico do SPPilots (17/12/2026).

Por que: desde ~maio/2026 a tela de histórico ganhou uma coluna e o raspar_historico.py
(que lê as colunas por posição fixa) passou a gravar o AGENTE no lugar da OBS.
A OBS é onde ficam as trocas ("FO X LG" = FO fez no lugar do LG).

Este script NÃO altera nada do painel: não mexe no historico_2026.csv nem no motor.
Ele só grava um arquivo novo: dados/obs_sppilots_2026.csv
  datetime, Data, Hora, Vessel, ES, PRA (práticos como estão na pauta), OBS, cor, celulas (linha inteira)

Uso (no PC, na pasta E2D NOVA):  python raspar_obs_2026.py            (ano todo)
                                  python raspar_obs_2026.py 15/01/2026 (continua a partir dessa data)
A senha é digitada por você (não fica gravada por este script).
"""
import re, time, getpass, unicodedata
from datetime import datetime, timedelta
from pathlib import Path
import pandas as pd
from bs4 import BeautifulSoup
from raspar_historico import fazer_login, extrair_cor, HIST_URL

DATA_INICIO = datetime(2026, 1, 1)
DATA_FIM = datetime.now()
BLOCO_DIAS = 7
PAUSA_S = 2
SAIDA = Path(__file__).resolve().parent / 'dados' / 'obs_sppilots_2026.csv'


def _norm(s):
    s = unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode()
    return re.sub(r'\s+', ' ', s).strip().upper()


def _cabecalho(tr):
    """Nomes das colunas do cabeçalho, expandindo colspan, para achar cada coluna pelo nome."""
    nomes = []
    for c in tr.find_all(['td', 'th']):
        n = int(c.get('colspan', 1) or 1)
        nomes.extend([_norm(c.get_text(' ', strip=True))] * n)
    return nomes


def _indice(nomes, *alvos):
    for a in alvos:
        for i, n in enumerate(nomes):
            if n == a:
                return i
    return None


_mostrou = False


def raspar_bloco(sessao, dt_ini, dt_fim, ano=2026):
    global _mostrou
    url = f"{HIST_URL}?cmd=&act=ALL&dti={dt_ini:%d/%m/%Y}&dtf={dt_fim:%d/%m/%Y}&x=4&y=4"
    for tentativa in range(3):
        try:
            r = sessao.get(url, timeout=60); break
        except Exception as e:
            print(f'  [ERRO tentativa {tentativa + 1}/3] {e}')
            if tentativa == 2: return []
            time.sleep(5)
    soup = BeautifulSoup(r.text, 'html.parser')
    regs = []
    if 'NOME DO NAVIO' not in r.text:
        return None   # página sem a tabela (sessão caiu?): quem chamou faz login de novo
    for trh in soup.find_all('tr'):
        if not ('#cccccc' in (trh.get('style', '') or '') and 'NOME DO NAVIO' in trh.get_text()):
            continue
        nomes = _cabecalho(trh)
        i_obs = _indice(nomes, 'OBS', 'OBS.', 'OBSERVACAO', 'OBSERVACOES')
        i_pra = _indice(nomes, 'PRA', 'PRA.', 'PRATICO', 'PRATICOS')
        if not _mostrou:
            print('  Cabeçalho encontrado:', ' | '.join(f'{i}:{n}' for i, n in enumerate(nomes)))
            print(f'  -> OBS na coluna {i_obs}, PRA na coluna {i_pra}')
            _mostrou = True
        tabela = trh.find_parent('table')
        for tr in tabela.find_all('tr'):
            tds = tr.find_all('td')
            if len(tds) < 7:
                continue
            txt = [td.get_text(' ', strip=True) for td in tds]
            es = txt[3].upper()
            if es not in ('E', 'S', 'M'):
                continue
            try:
                dt = datetime.strptime(f'{txt[6]}/{ano}', '%d/%m %H:%M/%Y')
            except Exception:
                continue
            vessel = re.sub(r'\(2\s*PR[AaÁá]TICOS?\)', '', txt[2], flags=re.I).strip()
            obs = txt[i_obs] if i_obs is not None and i_obs < len(txt) else txt[-1]
            pra = txt[i_pra] if i_pra is not None and i_pra < len(txt) else txt[11] if len(txt) > 11 else ''
            regs.append(dict(datetime=pd.Timestamp(dt), Data=dt.strftime('%d/%m/%Y'), Hora=dt.strftime('%H:%M'),
                             Vessel=vessel, ES=es, PRA=pra, OBS=obs, cor=extrair_cor(tr.get('style', '')),
                             celulas=' ¦ '.join(txt)))
    return regs


def main():
    import sys
    ini = datetime.strptime(sys.argv[1], '%d/%m/%Y') if len(sys.argv) > 1 else DATA_INICIO
    senha = getpass.getpass('Senha SPPILOTS: ')
    s = fazer_login(senha)
    todos, dt = [], ini
    if ini > DATA_INICIO and SAIDA.exists():   # continuação: mantém o que já foi coletado antes de ini
        ant = pd.read_csv(SAIDA, encoding='utf-8-sig', parse_dates=['datetime'])
        todos = ant[ant.datetime < ini].to_dict('records')
        print(f'  continuando a partir de {ini:%d/%m}; já havia {len(todos)} linhas antes disso')
    while dt <= DATA_FIM:
        fim = min(dt + timedelta(days=BLOCO_DIAS - 1), DATA_FIM)
        regs = raspar_bloco(s, dt, fim)
        if regs is None:
            print(f'  {dt:%d/%m}>{fim:%d/%m}: página sem tabela; entrando de novo...')
            time.sleep(5); s = fazer_login(senha); regs = raspar_bloco(s, dt, fim)
            if regs is None:
                print('  ainda sem tabela; parando aqui. Rode de novo com:  python raspar_obs_2026.py ' + f'{dt:%d/%m/%Y}')
                break
        todos.extend(regs)
        print(f'  {dt:%d/%m}>{fim:%d/%m}: {len(regs)} linhas (total {len(todos)})')
        dt += timedelta(days=BLOCO_DIAS)
        time.sleep(PAUSA_S)
    if not todos:
        print('Nada encontrado.'); return
    df = pd.DataFrame(todos).drop_duplicates().sort_values('datetime', kind='stable')
    df.to_csv(SAIDA, index=False, encoding='utf-8-sig')
    tro = df.OBS.str.upper().str.contains(r'\b[A-Z]{2}\s*X\s*[A-Z]{2}\b', regex=True, na=False)
    print(f'\n>>> {len(df)} linhas gravadas em {SAIDA}')
    print(f'    Linhas com anotação tipo "AA X BB": {tro.sum()}')
    print(df[tro][['Data', 'Hora', 'Vessel', 'PRA', 'OBS']].tail(10).to_string())


def atualizar(senha, dias=3):
    """Chamado pelo ep_atualizar.py a cada rodada: recoleta só os últimos dias e junta ao arquivo.
    Só grava dados/obs_sppilots_2026.csv (não mexe no histórico nem no motor)."""
    global _mostrou
    _mostrou = True                      # não imprime o cabeçalho a cada rodada
    if not SAIDA.exists():
        print('  [OBS] arquivo dados/obs_sppilots_2026.csv não existe: rode antes  python raspar_obs_2026.py')
        return
    ini = datetime.combine((datetime.now() - timedelta(days=dias)).date(), datetime.min.time())
    s = fazer_login(senha)
    regs = raspar_bloco(s, ini, datetime.now())
    if not regs:
        print('  [OBS] nada coletado nesta rodada (arquivo mantido)')
        return
    ant = pd.read_csv(SAIDA, encoding='utf-8-sig', parse_dates=['datetime'])
    df = pd.concat([ant[ant.datetime < ini], pd.DataFrame(regs)], ignore_index=True)
    df = df.drop_duplicates().sort_values('datetime', kind='stable')
    df.to_csv(SAIDA, index=False, encoding='utf-8-sig')
    print(f'  [OBS] {len(regs)} linhas recoletadas desde {ini:%d/%m}; arquivo com {len(df)}')


if __name__ == '__main__':
    main()
