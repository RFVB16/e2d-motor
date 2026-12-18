# snap_previsao.py  (09/12/2026)
# Guarda, a cada rodada do atualizar.bat, a previsão do painel E2D (prático simulado em cada
# manobra) e a escalação E12 publicada no SPPilots (pauta_rt.csv), para medir depois com quanta
# antecedência cada previsão acerta. Não muda nada no painel. Se der erro, só registra e sai.
import pathlib, datetime, traceback
D = pathlib.Path(__file__).parent
OUT = D / 'estudos' / 'previsao_log'
OUT.mkdir(parents=True, exist_ok=True)
agora = datetime.datetime.now()
ts = agora.strftime('%Y-%m-%d %H:%M')
ini, fim = agora - datetime.timedelta(hours=2), agora + datetime.timedelta(hours=36)
def grava(nome, linhas, cab):
    f = OUT / f'{nome}_{agora:%Y-%m-%d}.csv'
    novo = not f.exists()
    with open(f, 'a', encoding='utf-8', newline='') as h:
        if novo: h.write(';'.join(cab) + '\n')
        for l in linhas: h.write(';'.join(str(x).replace(';', ',').replace('\n', ' ') for x in l) + '\n')
try:
    import openpyxl, pandas as pd
    wb = openpyxl.load_workbook(D / 'ao_vivo' / 'E2D_2026_v6.xlsx', read_only=True, data_only=True)
    L = []
    for r in wb.active.iter_rows(min_row=3, values_only=True):
        if not r[0] or not str(r[0]).strip().isdigit(): continue
        dt = pd.to_datetime(f'{r[1]} {r[2]}', dayfirst=True)
        if ini <= dt <= fim: L.append((ts, dt.strftime('%Y-%m-%d %H:%M'), r[5], r[6], r[7], r[4], r[11] or ''))
    wb.close()
    grava('e2d', L, ['snapshot', 'dt', 'navio', 'de', 'para', 'pratico_previsto', 'ab'])
    rt = pd.read_csv(D / 'pauta_rt.csv', dtype=str).fillna('')
    rt['dtx'] = pd.to_datetime(rt['datetime'], errors='coerce')
    rt = rt[(rt.dtx >= ini) & (rt.dtx <= fim)]
    grava('e12', [(ts, r.dtx.strftime('%Y-%m-%d %H:%M'), r.Vessel, r.From, r.To, r.Pratico, r.Status, r.dois_prat)
                  for r in rt.itertuples()], ['snapshot', 'dt', 'navio', 'de', 'para', 'pratico', 'status', 'dois_prat'])
    (OUT / 'ultima_rodada.log').write_text(f'{ts} ok: e2d {len(L)} linhas, e12 {len(rt)} linhas\n', encoding='utf-8')
except Exception:
    (OUT / 'ultima_rodada.log').write_text(f'{ts} ERRO\n' + traceback.format_exc(), encoding='utf-8')
