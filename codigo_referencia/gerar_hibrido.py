"""
gerar_hibrido.py — E2D HÍBRIDA (painel paralelo, 07/12/2026)

Cenário: um grupo de práticos NÃO participa da E2D (lista em hibrido/config.json).
Regras (pedido de 07/12/2026):
  - os não participantes seguem SEMPRE a vez da E12, intocáveis, como os tarjas pretas
    (fazem exatamente as manobras que a E12 dá a eles; a E2D nunca os chama);
  - os participantes rodam a E2D entre si;
  - dia operacional (07:30 a 07:30) com menos de "minimo_participantes" participantes na escala:
    o dia todo roda pela E12 (os participantes também ficam com as manobras da vez da E12).
Começa em "inicio" (01/01/2026), com a mesma pauta, escala, T e regras do painel normal.

Roda DEPOIS do gerar_2026.py normal (usa os arquivos de entrada do motor que ele acabou de gravar)
e NÃO mexe em nenhum arquivo do painel normal nem do marco zero. Tudo o que grava fica em:
  hibrido/                          (congelamento próprio, saída para o painel)
  motor_e2d/_*_hibrido.*            (entrada/saída próprias do motor)
"""
import os, sys, json, pickle, subprocess, time
import datetime as dt
from pathlib import Path
from collections import defaultdict
import pandas as pd
import openpyxl, xlsxwriter

DIR = Path(__file__).resolve().parent
MOTOR = DIR / 'motor_e2d'
HB = DIR / 'hibrido'
(HB / 'ao_vivo').mkdir(parents=True, exist_ok=True)
t0 = time.time()

cfg = json.loads((HB / 'config.json').read_text(encoding='utf-8'))
TARJAS = {'JA', 'SI', 'CH'}
NAO_PART = {str(x).strip().upper() for x in cfg['nao_participantes'] if str(x).strip()}
ESP_H = TARJAS | NAO_PART                     # todos que seguem a vez da E12
MINIMO = int(cfg.get('minimo_participantes', 4))
T0 = pd.Timestamp(cfg.get('inicio', '2026-01-01 07:30'))
D0 = pd.Timedelta(hours=7, minutes=30)
dia_op = lambda t: (pd.Timestamp(t) - D0).date()

# ── 1. Escala de cada dia e dias que rodam pela E12 (menos de MINIMO participantes) ─────
turnos = pickle.load(open(MOTOR / '_turnos_live.pkl', 'rb'))
escala_dia = {}
for t in turnos:
    d = t['dt_ini']
    while d < t['dt_fim']:
        escala_dia[d.date()] = [x for x in (t['dia1'] if d < t['dt_d2'] else t['dia2']) if x]
        d += pd.Timedelta(days=1)
part_dia = {d: [x for x in esc if x not in ESP_H] for d, esc in escala_dia.items()}
DIAS_E12 = sorted(d for d, ps in part_dia.items() if len(ps) < MINIMO and pd.Timestamp(d) + D0 >= T0)

# ── 2. Vez da E12 (a mesma do painel normal: E12 real onde há prático, vez simulada no resto) ──
pauta = pd.read_excel(MOTOR / '_pauta_live.xlsx', dtype=str)
# 10/12/2026: usa a previsão da E12 sem repetidos, feita só para o híbrido (gerar_2026); se não existir, a do oficial
_ESPF = MOTOR / '_especiais_live_hib.xlsx'
if not _ESPF.exists() or _ESPF.stat().st_mtime < (MOTOR / '_especiais_live.xlsx').stat().st_mtime - 60:
    _ESPF = MOTOR / '_especiais_live.xlsx'
esp_ws = openpyxl.load_workbook(_ESPF, read_only=True).worksheets[0]
pred = {}
for r in esp_ws.iter_rows(min_row=2, values_only=True):
    if isinstance(r[0], int):
        pred[r[0] - 1] = str(r[2] or '').strip()
if len(pred) != len(pauta):
    sys.exit(f'[hibrido] _especiais_live.xlsx ({len(pred)}) e _pauta_live.xlsx ({len(pauta)}) não batem')
ESP_F = MOTOR / '_especiais_hibrido.xlsx'
wb = xlsxwriter.Workbook(str(ESP_F)); ws = wb.add_worksheet()
ws.write_row(0, 0, ['Seq', 'Navio', 'Pratico'])
for i in range(len(pauta)):
    ws.write_row(i + 1, 0, [i + 1, str(pauta.Vessel.iat[i]).strip(), pred.get(i, '')])
wb.close()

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
CONG = HB / 'escalacao_finalizada.csv'
_cg = pd.read_csv(CONG, dtype=str) if CONG.exists() else pd.DataFrame(columns=['DT', 'Vessel', 'Pratico', 'registrado_em'])
_DESC = DIR / 'dados' / 'descongelar.json'
if _DESC.exists() and len(_cg):
    _n0 = len(_cg)
    _dtc = pd.to_datetime(_cg['DT'], errors='coerce'); _rgc = pd.to_datetime(_cg['registrado_em'], errors='coerce')
    _drop = pd.Series(False, index=_cg.index)
    for _it in json.loads(_DESC.read_text(encoding='utf-8')):
        _drop |= (_dtc >= pd.Timestamp(_it['de'])) & (_rgc < pd.Timestamp(_it['registradas_antes_de']))
    _cg = _cg[~_drop]
    if _n0 - len(_cg):
        print(f'[hibrido congela] {_n0 - len(_cg)} escalação(ões) congelada(s) desconsiderada(s) por dados/descongelar.json')
_fz = defaultdict(list)
for _r in _cg.itertuples():
    _d = pd.Timestamp(_r.DT)
    _fz[(_d.strftime('%d/%m/%Y'), _d.strftime('%H:%M'), str(_r.Vessel).strip())].append(str(_r.Pratico).strip())
# dia com menos de MINIMO participantes: os participantes ficam com as manobras da vez da E12
_e12 = defaultdict(list)
_dset = set(DIAS_E12)
for i in range(len(pauta)):
    _d = pd.to_datetime(f'{pauta.Data.iat[i]} {pauta.Hora.iat[i]}', dayfirst=True)
    if dia_op(_d) in _dset and pred.get(i) and pred[i] not in ESP_H:
        _e12[(pauta.Data.iat[i], pauta.Hora.iat[i], str(pauta.Vessel.iat[i]).strip())].append(pred[i])
for k, v in _e12.items():
    _fz[k] = v
pickle.dump(dict(_fz), open(MOTOR / '_congeladas_hibrido.pkl', 'wb'))
# 11/12/2026: (a) manobras dos dias que rodam todo pela E12 — o motor também respeita o participante do navio
# de 2 práticos; (b) dia que volta para a E2D depois de um dia pela E12 recomeça pela ordem da seta.
pickle.dump(set(_e12.keys()), open(MOTOR / '_e12dia_hibrido.pkl', 'wb'))
_PRED_T = sorted((pd.to_datetime(f'{pauta.Data.iat[i]} {pauta.Hora.iat[i]}', dayfirst=True), i, pred.get(i, ''))
                 for i in range(len(pauta)))
def _ordem_seta(_t, _dop):
    _o = []
    for _tt, _i, _p in _PRED_T:
        if _tt >= _t and _p and _p in escala_dia.get(_dop, []) and _p not in _o:
            _o.append(_p)
        if _tt > _t + pd.Timedelta(hours=48):
            break
    return _o + [p for p in escala_dia.get(_dop, []) if p not in _o]
_REIN = {}
for _dd in sorted(escala_dia):
    if _dd not in _dset and (_dd - dt.timedelta(days=1)) in _dset:
        _REIN[_dd] = list(escala_dia.get(_dd, []))   # 11/12/2026: entrantes na ordem da escala do dia (P1 primeiro)
pickle.dump(_REIN, open(MOTOR / '_reinicio_hibrido.pkl', 'wb'))
if _REIN:
    print(f'[hibrido] {len(_REIN)} dia(s) que recomeçam a E2D (entrantes na frente, pela escala): ' + ', '.join(f'{d:%d/%m}' for d in sorted(_REIN)))
print(f'[hibrido] {len(NAO_PART)} não participantes; {len(DIAS_E12)} dia(s) pela E12 (menos de {MINIMO} participantes): '
      + ', '.join(f'{d:%d/%m}' for d in DIAS_E12))

# ── 4. Motor: o mesmo motor_e2d.py, com os não participantes no lugar dos tarjas ───────
# Cópia do motor só para o híbrido (o motor normal não muda): especial que entra só no D2 do serviço
# (troca) também ganha a sua vez de E12. Com os tarjas pretas isso não acontece; com não participantes, sim.
_sim = (MOTOR / 'ep_sim_v3_corrigido.py').read_text(encoding='utf-8')
_a = "    next_slot = {p: man_count_prev + _esc_d1.index(p) for p in _esp_sorted}\n"
_b = (_a + "    for _p2 in sorted(ESPECIAIS):   # híbrido: especial só no D2 do serviço\n"
           "        _l2 = list(turno.get('dia2') or [])\n"
           "        if _p2 not in next_slot and _p2 in _l2:\n"
           "            next_slot[_p2] = man_count_prev + _l2.index(_p2)\n")
_mot = (MOTOR / 'motor_e2d.py').read_text(encoding='utf-8')
if _sim.count(_a) != 1 or _mot.count('ep_sim_v3_corrigido') < 1:
    sys.exit('[hibrido] motor mudou: ponto de inserção não encontrado')
_c = "            base = _rr_orig.pop(prat, next_slot[prat])\n"
_d = "            base = _rr_orig.pop(prat, next_slot.get(prat, man_count))   # híbrido: fez manobra fora da escala do serviço\n"
if _sim.count(_c) != 1:
    sys.exit('[hibrido] motor mudou: ponto de inserção 2 não encontrado')
# 10/12/2026: no navio de 2 práticos, o não participante fica na MESMA função (1º ou 2º prático) que teve na E12.
# O mapa da E12 sabe a linha (função) de cada um; a chave por navio perdia isso e ele ia sempre como 1º.
_e = """                    for _c in _candidatos:
                        if _c not in _ja_atrib_v:
                            _esp_forcado = _c
                            break
"""
_f = """                    _rmap = globals().get('_ESP_ATRIB_ROLE')
                    _vk = [kk for kk in grupo if str(man_t.iloc[kk]['Vessel']).strip() == _key_force[2]]
                    if _rmap is not None and len(_vk) == 2 and k in _vk:   # híbrido 10/12: mesma função (1º/2º) da E12
                        _c = _rmap.get((_key_force, _vk.index(k)))
                        if _c and _c not in _ja_atrib_v:
                            _esp_forcado = _c
                    else:
                        for _c in _candidatos:
                            if _c not in _ja_atrib_v:
                                _esp_forcado = _c
                                break
"""
_g = "sim._ESP_ATRIB_FORCADAS_KEY = dict(esp_atrib_key)\n"
_h = _g + """# híbrido 10/12/2026: função (linha 1 ou 2 do navio) de cada especial/não participante no mapa da E12
_rk = defaultdict(list)
for _i, (_dd, _hh, _vv) in enumerate(zip(man_df['Data'], man_df['Hora'], man_df['Vessel'])):
    _ds = _dd if isinstance(_dd, str) else (_dd.strftime('%d/%m/%Y') if hasattr(_dd, 'strftime') else str(_dd))
    _rk[(_ds, str(_hh), str(_vv).strip())].append(_i)
sim._ESP_ATRIB_ROLE = {}
for idx, especial in esp_atrib.items():
    m = man_df.iloc[idx]
    data_str = m['Data'] if isinstance(m['Data'], str) else m['Data'].strftime('%d/%m/%Y') if hasattr(m['Data'], 'strftime') else str(m['Data'])
    key = (data_str, str(m['Hora']), str(m['Vessel']).strip())
    sim._ESP_ATRIB_ROLE[(key, _rk[key].index(idx))] = especial
"""
if _sim.count(_e) != 1 or _mot.count(_g) != 1:
    sys.exit('[hibrido] motor mudou: ponto de inserção 3 (função 1º/2º) não encontrado')
# 11/12/2026: dia todo pela E12 (participante do navio de 2 práticos) e reinício pela seta
_FZ_A = "            _fz = [] if any(c in ESPECIAIS for c in _esp_k) else \\\n                  [c for c in globals().get('_FROZEN_KEY', {}).get(_kfz, []) if c not in set(atrib.values())]\n"
_FZ_B = "            # híbrido 11/12/2026: em dia que roda todo pela E12, o participante do navio de 2 práticos também\n            # fica com a manobra da E12 (antes, se o navio tinha um especial, o congelado era ignorado)\n            _vk_fz = [kk for kk in grupo if str(man_t.iloc[kk]['Vessel']).strip() == _kfz[2]]\n            _esp_row = (globals().get('_ESP_ATRIB_ROLE') or {}).get((_kfz, _vk_fz.index(k))) if (len(_vk_fz) == 2 and k in _vk_fz) else None\n            if _kfz in globals().get('_E12DIA_SET', set()) and not _esp_row:\n                _fz = [c for c in globals().get('_FROZEN_KEY', {}).get(_kfz, []) if c not in set(atrib.values()) and c not in ESPECIAIS]\n            else:\n                _fz = [] if any(c in ESPECIAIS for c in _esp_k) else \\\n                      [c for c in globals().get('_FROZEN_KEY', {}).get(_kfz, []) if c not in set(atrib.values())]\n"
_RE_A = '            next_slot.update(new_ns)\n'
_RE_B = "            next_slot.update(new_ns)\n\n        # híbrido 11/12/2026: o dia que volta para a E2D depois de um dia que rodou todo pela E12 recomeça do zero,\n        # (sem ciclo aberto; créditos mantidos). Regra de 11/12/2026 (Rodrigo): participantes que ENTRAM (não fizeram\n        # manobra no dia pela E12) vão na frente, na ordem da escala do dia (P1 primeiro, como na reordenação);\n        # os que PERMANECEM vão atrás, pela hora de INÍCIO da última manobra no dia pela E12 (posição na E12;\n        # atrasar a manobra não muda nada). Não participantes seguem a seta da E12, como as tarjas.\n        _rein = globals().get('_REINICIO') or {}\n        if _do in _rein and globals().get('_REINICIO_FEITO') != _do:\n            globals()['_REINICIO_FEITO'] = _do\n            _esc_ = [p for p in _rein[_do] if p in fila_display] + [p for p in fila_display if p not in _rein[_do]]\n            def _ini_ult_(p):\n                _f = (last_g.get(p) or {}).get('start')\n                return pd.Timestamp(_f) if (_f is not None and pd.Timestamp(_f) >= pd.Timestamp(_do) + pd.Timedelta(hours=7.5) - pd.Timedelta(days=1)) else pd.Timestamp('1900-01-01')\n            _ord = sorted(_esc_, key=lambda p: (_ini_ult_(p), _esc_.index(p)))\n            fila[:] = list(_ord); fila_display[:] = list(_ord)\n            for _p in list(pts_g): pts_g[_p] = 0.0\n            _pend_b_cross.clear()\n"
_MO_X = "sim._E12DIA_SET = pickle.load(open(os.environ['E12DIA'], 'rb')) if os.environ.get('E12DIA') and os.path.exists(os.environ['E12DIA']) else set()   # híbrido 11/12/2026\nsim._REINICIO = pickle.load(open(os.environ['REINICIO'], 'rb')) if os.environ.get('REINICIO') and os.path.exists(os.environ['REINICIO']) else {}   # híbrido 11/12/2026\n"
if _sim.count(_FZ_A) != 1 or _sim.count(_RE_A) != 1:
    sys.exit('[hibrido] motor mudou: ponto de inserção 4/5 (dia pela E12 / reinício) não encontrado')
(MOTOR / '_ep_sim_hibrido.py').write_text(_sim.replace(_a, _b, 1).replace(_c, _d, 1).replace(_e, _f, 1)
                                         .replace(_FZ_A, _FZ_B, 1).replace(_RE_A, _RE_B, 1), encoding='utf-8')
(MOTOR / '_motor_hibrido.py').write_text(_mot.replace('ep_sim_v3_corrigido', '_ep_sim_hibrido').replace(_g, _h + _MO_X, 1), encoding='utf-8')
OUT_M = '_E2D_hibrido.xlsx'
env = dict(os.environ, PAUTA_FILE=str(MOTOR / '_pauta_live.xlsx'), ESP_FONTE=str(ESP_F),
           ESP_SET=','.join(sorted(ESP_H)),
           TURNOS=str(MOTOR / '_turnos_live.pkl'), MARGEM_ENTRADA=os.environ.get('MARGEM_ENTRADA', '45'),
           MARGEM_OUTRAS=os.environ.get('MARGEM_OUTRAS', '25'), E2D_OUT=OUT_M,
           FB_OUT=str(MOTOR / '_fallback_hibrido.pkl'), PYTHONIOENCODING='utf-8', BTP_OV=str(MOTOR / '_giro_T.pkl'),
           FROZEN=str(MOTOR / '_congeladas_hibrido.pkl'), CANCEL=str(MOTOR / '_canceladas.pkl'),
           CONG_FORA_OUT=str(MOTOR / '_cong_fora_hibrido.pkl'),
           E12DIA=str(MOTOR / '_e12dia_hibrido.pkl'), REINICIO=str(MOTOR / '_reinicio_hibrido.pkl'),
           REORD_PEND='herda')   # 17/12/2026 (comissão): o ajuste "sainte devendo B -> fim" não vale no híbrido; o "lugar físico" vale
r = subprocess.run([sys.executable, '_motor_hibrido.py'], cwd=str(MOTOR), env=env, capture_output=True,
                   text=True, encoding='utf-8', errors='replace')
if r.returncode != 0:
    print(r.stdout[-1500:]); print(r.stderr[-3000:]); sys.exit(1)
print('[hibrido motor]', ' | '.join(l for l in r.stdout.splitlines() if 'Etapa' in l or 'Especiais' in l or 'Fallback' in l))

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
        if (_mn(_d), _nv) in _fixas and (_mn(_d), _nv) not in _ja and _pr and _pr not in ESP_H:
            _novos[(_d, _nv)].append(_pr)
    if _novos:
        _add = pd.DataFrame([{'DT': k[0].strftime('%Y-%m-%d %H:%M'), 'Vessel': k[1], 'Pratico': p_,
                              'registrado_em': _agora.strftime('%Y-%m-%d %H:%M')} for k, v in _novos.items() for p_ in v])
        pd.concat([_cg, _add], ignore_index=True).to_csv(CONG, index=False, encoding='utf-8')
        print(f'[hibrido congela] {len(_novos)} manobra(s)')
except Exception as _e:
    print(f'[hibrido congela] não gravado: {_e}')

# Fila exibida congelada 1 h antes (mesma regra do painel normal), com os não participantes
# mostrados como os tarjas: pela posição na vez da E12 naquele momento.
# 10/12/2026: o número de cada não participante/tarja passa a ser a contagem REAL de manobras até a próxima
# manobra dele (pela mesma vez da E12 que decide a atribuição). Antes vinha da vez simulada e não batia
# (ex.: 09/12 13:30 TK(12) e o TK fez a manobra seguinte). Arquivo novo de fila congelada (v3) para recalcular tudo.
_DISP_F = HB / 'escalacao_display_v3.csv'
import re as _re, bisect as _bis
_LIN = []          # (datetime, navio, prático) de cada linha não cancelada da saída do motor, em ordem
for _row in openpyxl.load_workbook(MOTOR / OUT_M, read_only=True).worksheets[0].iter_rows(min_row=2, values_only=True):
    if isinstance(_row[0], int) and not str(_row[8] or '').startswith('C'):
        _LIN.append((pd.to_datetime(f'{_row[1]} {_row[2]}', dayfirst=True), str(_row[5] or '').strip(), str(_row[4] or '').strip()))
_POS = {}
_IDX = {}
for _i, (_d, _nv, _pr) in enumerate(_LIN):
    _POS.setdefault(_pr, []).append(_i)
    _IDX[(_d.strftime('%Y-%m-%d %H:%M'), _nv, _pr)] = _i
def _vez_e12(esc, d, nv, pr=''):
    if not esc:
        return esc
    _i = _IDX.get((pd.Timestamp(d).strftime('%Y-%m-%d %H:%M'), str(nv or '').strip(), str(pr or '').strip()))
    if _i is None:
        return esc
    _nome = lambda t: _re.sub(r'\(.*?\)', '', t).strip()
    toks = [t.strip() for t in str(esc).split(' > ') if t.strip()]
    out = [t for t in toks if _nome(t) not in ESP_H]
    _dop = dia_op(d)
    _no_dia = [x for x in escala_dia.get(_dop, []) if x in ESP_H] or [_nome(t) for t in toks if _nome(t) in ESP_H]
    _num, _sem = [], []
    for x in _no_dia:
        _l = _POS.get(x, [])
        _j = _bis.bisect_right(_l, _i)
        if _j < len(_l) and (dia_op(_LIN[_l[_j]][0]) - _dop).days <= 1:
            _num.append((_l[_j] - _i, x))
        else:
            _sem.append(x)
    for n_, x in sorted(_num):
        out.insert(min(n_ - 1, len(out)), f'{x}({n_})')
    return ' > '.join(out + _sem)
_disp = {}
try:
    if _DISP_F.exists():
        _dd = pd.read_csv(_DISP_F, dtype=str, keep_default_na=False)
        if _DESC.exists() and len(_dd) and 'registrado_em' in _dd:
            _dtd = pd.to_datetime(_dd['DT'], errors='coerce'); _rgd = pd.to_datetime(_dd['registrado_em'], errors='coerce')
            _drp = pd.Series(False, index=_dd.index)
            for _it in json.loads(_DESC.read_text(encoding='utf-8')):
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
            _disp[_k] = _vez_e12(str(_row[9]), _d, _row[5], _row[4])
            _novas_d.append({'DT': _k[0], 'Vessel': _k[1], 'Pratico': _k[2], 'Escalacao': _disp[_k],
                             'registrado_em': _agora_d.strftime('%Y-%m-%d %H:%M')})
    if _novas_d:
        pd.DataFrame(_novas_d).to_csv(_DISP_F, mode='a', header=not _DISP_F.exists(), index=False, encoding='utf-8')
        print(f'[hibrido fila congelada] {len(_novas_d)} linha(s) nova(s)')
except Exception as _e:
    print(f'[hibrido fila congelada] não gravado: {_e}')

# ── 6. Planilha no formato que o painel lê ──────────────────────────────────────────────
SAIDA = HB / 'ao_vivo' / 'E2D_2026_hibrido.xlsx'
src_ws = openpyxl.load_workbook(MOTOR / OUT_M, read_only=True).worksheets[0]
wb = xlsxwriter.Workbook(str(SAIDA)); ws = wb.add_worksheet('E2D 2026')
ws.write(0, 0, f'E2D 2026 — HÍBRIDA ({len(NAO_PART)} não participantes) desde {T0:%d/%m/%Y %H:%M} — gerado {dt.datetime.now():%d/%m/%Y %H:%M}')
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
    esc = _disp.get((_d.strftime('%Y-%m-%d %H:%M'), str(nav or '').strip(), str(prat or '').strip())) or _vez_e12(esc, _d, nav, prat)
    if dia_op(_d) in _dset:   # 11/12/2026: dia todo pela E12 — sem A/B e com a ordem da seta
        st = ''
        esc = ' > '.join(_ordem_seta(_d, dia_op(_d)))
    ws.write_row(ri, 0, [seq, data, hora, term or '', prat, nav, de, para, '', '', '', st or '', '', esc or ''])
    ri += 1; n += 1
wb.close()
pd.DataFrame(_cpain, columns=['DT', 'Vessel', 'Pratico', 'AB']).to_csv(HB / 'ao_vivo' / 'canceladas_painel.csv', index=False, encoding='utf-8')
(HB / 'ao_vivo' / 'alertas_escala.json').write_text('[]', encoding='utf-8')
json.dump({'dias_e12': [f'{d:%Y-%m-%d}' for d in DIAS_E12],
           'participantes_por_dia': {f'{d:%Y-%m-%d}': len(v) for d, v in sorted(part_dia.items())}},
          open(HB / 'ao_vivo' / 'dias_e12.json', 'w', encoding='utf-8'), ensure_ascii=False)
print(f'[hibrido ok] {SAIDA.name} — {n} manobras desde {T0:%d/%m %H:%M} — {time.time()-t0:.0f}s')
