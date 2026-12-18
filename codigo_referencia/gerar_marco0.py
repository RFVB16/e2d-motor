"""
gerar_marco0.py — E2D com MARCO ZERO (painel paralelo, 10/11/2026)

Roda DEPOIS do gerar_2026.py normal (usa os arquivos de entrada do motor que ele acabou de gravar)
e NÃO mexe em nenhum arquivo do painel normal. Tudo o que grava fica em:
  marco0/                         (congelamento próprio, saída para o painel)
  motor_e2d/_*_marco0.*           (entrada/saída próprias do motor)

Regra do marco zero (marco0/inicio.json):
  - a E2D começa no horário "marco"; antes disso não existe E2D neste painel;
  - a fila inicial é a seta da E12 naquele momento ("fila", pendentes primeiro);
  - quem estava a bordo pela E12 ("ocupados") só fica disponível pela regra normal
    (início + T + margem + lancha) a partir da última manobra real antes do marco.
Daí em diante é o motor de sempre, com as mesmas regras e a mesma pauta do painel normal.
Congelamento igual ao do painel normal (manobra que já começou/terminou não muda mais),
mas num arquivo próprio: marco0/escalacao_finalizada.csv.
"""
import os, sys, json, pickle, subprocess, time
import datetime as dt
from pathlib import Path
from collections import defaultdict
import pandas as pd
import openpyxl, xlsxwriter

DIR = Path(__file__).resolve().parent
MOTOR = DIR / 'motor_e2d'
M0 = DIR / 'marco0'
(M0 / 'ao_vivo').mkdir(parents=True, exist_ok=True)
ESP = {'JA', 'SI', 'CH'}
t0 = time.time()

cfg = json.loads((M0 / 'inicio.json').read_text(encoding='utf-8'))
T0 = pd.Timestamp(cfg['marco'])

# ── 1. Turnos: o turno do marco começa no marco, com a fila da seta da E12 ─────────────
turnos = pickle.load(open(MOTOR / '_turnos_live.pkl', 'rb'))
prim = next(t for t in turnos if t['dt_ini'] <= T0 < t['dt_fim'])
t_m = dict(prim)
if T0 >= prim['dt_d2']:          # marco no D2: o turno do marco vai do marco até o fim do turno, com o grupo do D2
    g = list(prim['dia2'])
    t_m.update(dt_ini=T0, dt_d2=prim['dt_fim'], dia1=g, dia2=g)
else:                            # marco no D1: mantém a troca D1 -> D2 normal
    t_m.update(dt_ini=T0)
t_m['Y'] = list(cfg['fila'])
turnos_m = [t_m] + [t for t in turnos if t['dt_ini'] >= prim['dt_fim']]
pickle.dump(turnos_m, open(MOTOR / '_turnos_marco0.pkl', 'wb'))

# ── 2. Quem estava a bordo pela E12 no marco ────────────────────────────────────────────
lg = {p: {'start': pd.Timestamp(v['start']).to_pydatetime(), 'fr': v['fr'], 'to': v['to'],
          'fim': pd.Timestamp(v['fim']).to_pydatetime()} for p, v in cfg.get('ocupados', {}).items()}
pickle.dump(lg, open(MOTOR / '_lastg_marco0.pkl', 'wb'))


# ── 3. Congelamento próprio (mesma regra do painel normal) ──────────────────────────────
def _ler_csv(path):
    if not path.exists():
        return pd.DataFrame()
    d = pd.read_csv(path, encoding='utf-8-sig')
    d['DT'] = pd.to_datetime(d['datetime'], errors='coerce')
    d = d.dropna(subset=['DT']).copy()
    d['Vessel'] = d['Vessel'].astype(str).str.strip()
    return d


h = _ler_csv(DIR / 'historico_2026.csv'); rt = _ler_csv(DIR / 'pauta_rt.csv')
STATUS_FIXO = {'PROXIMO', 'CONFIRMADO', 'AGENDADO', 'EXECUTADO'}
_mn = lambda t: pd.Timestamp(t).floor('min')
_fixas = set()
if not h.empty:
    _fixas |= {(_mn(t), v) for t, v in zip(h.DT, h.Vessel)}
if not rt.empty and 'Status' in rt:
    _fixas |= {(_mn(t), v) for t, v, s_ in zip(rt.DT, rt.Vessel, rt.Status) if str(s_).strip().upper() in STATUS_FIXO}
CONG = M0 / 'escalacao_finalizada.csv'
_cg = pd.read_csv(CONG, dtype=str) if CONG.exists() else pd.DataFrame(columns=['DT', 'Vessel', 'Pratico', 'registrado_em'])
# Períodos descongelados (dados/descongelar.json, os mesmos do painel normal; 24/11/2026): escalações congeladas
# geradas com escala errada não valem e são refeitas.
_DESC = DIR / 'dados' / 'descongelar.json'
if _DESC.exists() and len(_cg):
    _n0 = len(_cg)
    _dtc = pd.to_datetime(_cg['DT'], errors='coerce'); _rgc = pd.to_datetime(_cg['registrado_em'], errors='coerce')
    _drop = pd.Series(False, index=_cg.index)
    for _it in json.loads(_DESC.read_text(encoding='utf-8')):
        _drop |= (_dtc >= pd.Timestamp(_it['de'])) & (_rgc < pd.Timestamp(_it['registradas_antes_de']))
    _cg = _cg[~_drop]
    if _n0 - len(_cg):
        print(f'[marco0 congela] {_n0 - len(_cg)} escalação(ões) congelada(s) desconsiderada(s) por dados/descongelar.json')
_fz = defaultdict(list)
for _r in _cg.itertuples():
    _d = pd.Timestamp(_r.DT)
    _fz[(_d.strftime('%d/%m/%Y'), _d.strftime('%H:%M'), str(_r.Vessel).strip())].append(str(_r.Pratico).strip())
pickle.dump(dict(_fz), open(MOTOR / '_congeladas_marco0.pkl', 'wb'))

# ── 4. Motor: o mesmo motor_e2d.py, só com a disponibilidade inicial do marco ──────────
src = (MOTOR / 'motor_e2d.py').read_text(encoding='utf-8')
gancho = ("last_g = {}\n"
          "if os.environ.get('MARCO0_LASTG'):\n"
          "    import pickle as _pk0\n"
          "    last_g.update(_pk0.load(open(os.environ['MARCO0_LASTG'], 'rb')))\n")
if src.count('last_g = {}\n') != 1:
    sys.exit('[marco0] motor_e2d.py mudou: ponto de inserção não encontrado')
(MOTOR / '_motor_marco0.py').write_text(src.replace('last_g = {}\n', gancho, 1), encoding='utf-8')
OUT_M = '_E2D_marco0.xlsx'
env = dict(os.environ, PAUTA_FILE=str(MOTOR / '_pauta_live.xlsx'), ESP_FONTE=str(MOTOR / '_especiais_live.xlsx'),
           TURNOS=str(MOTOR / '_turnos_marco0.pkl'), MARGEM_ENTRADA=os.environ.get('MARGEM_ENTRADA', '45'),
           MARGEM_OUTRAS=os.environ.get('MARGEM_OUTRAS', '25'), E2D_OUT=OUT_M,
           FB_OUT=str(MOTOR / '_fallback_marco0.pkl'), PYTHONIOENCODING='utf-8', BTP_OV=str(MOTOR / '_giro_T.pkl'),
           FROZEN=str(MOTOR / '_congeladas_marco0.pkl'), CANCEL=str(MOTOR / '_canceladas.pkl'),
           CONG_FORA_OUT=str(MOTOR / '_cong_fora_marco0.pkl'), MARCO0_LASTG=str(MOTOR / '_lastg_marco0.pkl'))
r = subprocess.run([sys.executable, '_motor_marco0.py'], cwd=str(MOTOR), env=env, capture_output=True,
                   text=True, encoding='utf-8', errors='replace')
if r.returncode != 0:
    print(r.stdout[-1500:]); print(r.stderr[-3000:]); sys.exit(1)
print('[marco0 motor]', ' | '.join(l for l in r.stdout.splitlines() if 'Etapa' in l or 'Especiais' in l or 'Fallback' in l))

# ── 5. Grava o que já começou/terminou (congela) ────────────────────────────────────────
try:
    _agora = pd.Timestamp(dt.datetime.now())
    _ja = {(_mn(a), str(b).strip()) for a, b in zip(_cg.DT, _cg.Vessel)}
    _novos = defaultdict(list)
    for _row in openpyxl.load_workbook(MOTOR / OUT_M, read_only=True).worksheets[0].iter_rows(min_row=2, values_only=True):
        if not isinstance(_row[0], int):
            continue
        _d = pd.to_datetime(f'{_row[1]} {_row[2]}', dayfirst=True)
        if _d < T0:
            continue
        _pr, _nv = str(_row[4] or '').strip(), str(_row[5] or '').strip()
        if (_mn(_d), _nv) in _fixas and (_mn(_d), _nv) not in _ja and _pr and _pr not in ESP:
            _novos[(_d, _nv)].append(_pr)
    if _novos:
        _add = pd.DataFrame([{'DT': k[0].strftime('%Y-%m-%d %H:%M'), 'Vessel': k[1], 'Pratico': p_,
                              'registrado_em': _agora.strftime('%Y-%m-%d %H:%M')} for k, v in _novos.items() for p_ in v])
        pd.concat([_cg, _add], ignore_index=True).to_csv(CONG, index=False, encoding='utf-8')
        print(f'[marco0 congela] {len(_novos)} manobra(s)')
except Exception as _e:
    print(f'[marco0 congela] não gravado: {_e}')


# 10/11/2026: a fila exibida ("Escalação") de cada linha fica congelada no momento da escalação (1 h antes da manobra).
# O painel não reescreve o passado com informação que só apareceu depois (ex.: navio de especial escalado mais tarde).
# Chave = data/hora + navio + prático: se o prático da linha mudar antes de começar, a linha nova ganha a sua própria fila.
_DISP_F = M0 / 'escalacao_display_v2.csv'   # v2: especiais pela posição na vez da E12 (regra de 10/11/2026)
sys.path.insert(0, str(DIR))
import vez_e12
_vez = pickle.load(open(MOTOR / '_e12_vez.pkl', 'rb')) if (MOTOR / '_e12_vez.pkl').exists() else {}
_vez_e12 = lambda esc, d, nv: vez_e12.reescrever(esc, _vez.get((pd.Timestamp(d).floor('min'), str(nv).strip())))
_disp = {}
try:
    if _DISP_F.exists():
        _dd = pd.read_csv(_DISP_F, dtype=str, keep_default_na=False)
        # fila exibida também é refeita nos períodos descongelados (dados/descongelar.json; 24/11/2026)
        _DSC_D = DIR / 'dados' / 'descongelar.json'
        if _DSC_D.exists() and len(_dd) and 'registrado_em' in _dd:
            import json as _jd
            _dtd = pd.to_datetime(_dd['DT'], errors='coerce'); _rgd = pd.to_datetime(_dd['registrado_em'], errors='coerce')
            _drp = pd.Series(False, index=_dd.index)
            for _it in _jd.loads(_DSC_D.read_text(encoding='utf-8')):
                _drp |= (_dtd >= pd.Timestamp(_it['de'])) & (_rgd < pd.Timestamp(_it['registradas_antes_de']))
            _dd = _dd[~_drp]
        _disp = {(a, b, c): e for a, b, c, e in zip(_dd.DT, _dd.Vessel, _dd.Pratico, _dd.Escalacao)}
    _agora_d = pd.Timestamp(dt.datetime.now()); _novas_d = []
    for _row in openpyxl.load_workbook(MOTOR / OUT_M, read_only=True).worksheets[0].iter_rows(min_row=2, values_only=True):
        if not isinstance(_row[0], int) or str(_row[8] or '').startswith('C') or not _row[9]:
            continue
        _d = pd.to_datetime(f'{_row[1]} {_row[2]}', dayfirst=True)
        if _d - pd.Timedelta(minutes=60) > _agora_d:
            continue
        _k = (_d.strftime('%Y-%m-%d %H:%M'), str(_row[5] or '').strip(), str(_row[4] or '').strip())
        if _k not in _disp:
            _disp[_k] = _vez_e12(str(_row[9]), _d, _row[5])
            _novas_d.append({'DT': _k[0], 'Vessel': _k[1], 'Pratico': _k[2], 'Escalacao': _disp[_k],
                             'registrado_em': _agora_d.strftime('%Y-%m-%d %H:%M')})
    if _novas_d:
        _DISP_F.parent.mkdir(parents=True, exist_ok=True)
        pd.DataFrame(_novas_d).to_csv(_DISP_F, mode='a', header=not _DISP_F.exists(), index=False, encoding='utf-8')
        print(f'[fila congelada] {len(_novas_d)} linha(s) nova(s)')
except Exception as _e:
    print(f'[fila congelada] não gravado: {_e}')

# ── 6. Planilha no formato que o painel lê (só a partir do marco) ──────────────────────
SAIDA = M0 / 'ao_vivo' / 'E2D_2026_marco0.xlsx'
src_ws = openpyxl.load_workbook(MOTOR / OUT_M, read_only=True).worksheets[0]
wb = xlsxwriter.Workbook(str(SAIDA)); ws = wb.add_worksheet('E2D 2026')
ws.write(0, 0, f'E2D 2026 — MARCO ZERO {T0:%d/%m/%Y %H:%M} — gerado {dt.datetime.now():%d/%m/%Y %H:%M}')
ws.write_row(1, 0, ['Seq', 'Data', 'Hora', 'Termino', 'Pratico', 'Navio', 'De', 'Para', 'Pts(cont)', 'Pts(real)', 'Total', 'Status', '#Pos', 'Escalacao'])
ri = 2; n = 0; _cpain = []
for row in src_ws.iter_rows(min_row=2, values_only=True):
    if not isinstance(row[0], int):
        continue
    seq, data, hora, term, prat, nav, de, para, st, esc = row[:10]
    _d = pd.to_datetime(f'{data} {hora}', dayfirst=True)
    if _d < T0:
        continue
    if str(st or '').startswith('C'):
        _cpain.append({'DT': _d.strftime('%Y-%m-%d %H:%M'), 'Vessel': str(nav).strip(), 'Pratico': str(prat).strip(), 'AB': str(st)[1:]})
        continue
    _dk = pd.to_datetime(f'{data} {hora}', dayfirst=True)
    esc = _disp.get((_dk.strftime('%Y-%m-%d %H:%M'), str(nav or '').strip(), str(prat or '').strip())) or _vez_e12(esc, _dk, nav)
    ws.write_row(ri, 0, [seq, data, hora, term or '', prat, nav, de, para, '', '', '', st or '', '', esc or ''])
    ri += 1; n += 1
wb.close()
pd.DataFrame(_cpain, columns=['DT', 'Vessel', 'Pratico', 'AB']).to_csv(M0 / 'ao_vivo' / 'canceladas_painel.csv', index=False, encoding='utf-8')
(M0 / 'ao_vivo' / 'alertas_escala.json').write_text('[]', encoding='utf-8')
print(f'[marco0 ok] {SAIDA.name} — {n} manobras desde {T0:%d/%m %H:%M} — {time.time()-t0:.0f}s')
