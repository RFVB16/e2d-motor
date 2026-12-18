"""
painel_hibrido.py — gera o painel da E2D HÍBRIDA (ep_painel_hibrido.html), em paralelo ao painel normal (07/12/2026).

Não participantes (hibrido/config.json) seguem sempre a vez da E12, como os tarjas pretas; dia com menos de
4 participantes roda todo pela E12. Feito sobre o painel do marco zero (mesma estrutura).

Usa o próprio ep_atualizar.py (lido a cada rodada, então qualquer melhoria no painel normal vale aqui também),
só trocando os caminhos para a pasta hibrido/ e desligando o que coleta dados ou mexe nos arquivos do painel normal:
  - não faz login nem coleta nada (usa o histórico e a pauta que o painel normal acabou de baixar);
  - roda gerar_hibrido.py no lugar do gerar_2026.py;
  - registros (escalação 1 h antes, observações, log semanal, log de posições) ficam em hibrido/;
  - a simulação de margem extra (M) fica desligada.
Rodar DEPOIS do painel normal (atualizar.bat). Não altera o painel normal.
"""
import sys, subprocess, pathlib, re
from datetime import datetime

DIR = pathlib.Path(__file__).resolve().parent
M0 = DIR / 'hibrido'

src = (DIR / 'ep_atualizar.py').read_text(encoding='utf-8')
TROCAS = [
    ("XLSX_OUT    = _DIR / 'ao_vivo' / 'E2D_2026_v6.xlsx'", "XLSX_OUT    = _DIR / 'hibrido' / 'ao_vivo' / 'E2D_2026_hibrido.xlsx'"),
    ("PAINEL_PATH = _DIR / 'ep_painel.html'", "PAINEL_PATH = _DIR / 'ep_painel_hibrido.html'"),
    ("PAINEL_PUBLICO_PATH = _DIR / 'ep_painel_publico.html'", "PAINEL_PUBLICO_PATH = _DIR / 'ep_painel_hibrido_publico.html'"),
    ("f = _DIR / 'ao_vivo' / 'canceladas_painel.csv'", "f = _DIR / 'hibrido' / 'ao_vivo' / 'canceladas_painel.csv'"),
    ("_DIR / 'ao_vivo' / 'alertas_escala.json'", "_DIR / 'hibrido' / 'ao_vivo' / 'alertas_escala.json'"),
    ("pasta = _DIR / 'dados'; pasta.mkdir(exist_ok=True)", "pasta = _DIR / 'hibrido' / 'dados'; pasta.mkdir(parents=True, exist_ok=True)"),
    ("open(_DIR / 'log_posicoes.txt', 'w'", "open(_DIR / 'hibrido' / 'log_posicoes.txt', 'w'"),
    ("LOG_SEM_PATH = _DIR / 'log_semanal_efetivo.csv'", "LOG_SEM_PATH = _DIR / 'hibrido' / 'log_semanal_efetivo.csv'"),
    # 10/11/2026: relatório do marco zero começa no marco (nada da E12 nem da E2D antes dele)
    ("        if not _seq: _seq = [od(W1)]\n",
     "        if not _seq: _seq = [od(W1)]\n        _seq = [x for x in _seq if pd.Timestamp(x) + D0 >= MARCO0_T0]   # marco zero\n"
     "        if not _seq: continue   # 11/11/2026: quem só trabalhou antes do início das médias fica fora do relatório\n"),
    ("        g12, s12 = calc(l12, ini, fimw, a12, p); g2, s2 = calc(l2, ini, fimw, a2, p)\n",
     "        if ini <= MARCO0_T0: a2 = a12 = None   # marco zero: nada antes do marco\n"
     "        g12, s12 = calc(l12, ini, fimw, a12, p); g2, s2 = calc(l2, ini, fimw, a2, p)\n"),
    # 11/11/2026: médias (Δt médio, posições médias após B, log semanal) só a partir do início das médias
    ("            _processadas.add(chave)\n",
     "            if dt_m < MARCO0_T_MEDIAS: continue   # marco zero: dia de transição fora das médias\n            _processadas.add(chave)\n"),
    ("                    if row['Status'] != 'B':\n                        continue\n                    sem_i = int(row['_sem'])\n",
     "                    if row['Status'] != 'B':\n                        continue\n                    if row['dt'] < MARCO0_T_MEDIAS:   # marco zero: dia de transição fora das médias\n                        continue\n                    sem_i = int(row['_sem'])\n"),
    ("open(_DIR / 'log_posicoes.txt', 'a'", "open(_DIR / 'hibrido' / 'log_posicoes.txt', 'a'"),
    # 07/12/2026: híbrido — não participantes contam como especiais (seguem a E12, fora das contas da E2D)
    ("ESPECIAIS   = {'JA', 'SI', 'CH'}", "ESPECIAIS   = set(HIB_ESP)"),
    ("                ESP = {'JA', 'SI', 'CH'}", "                ESP = set(HIB_ESP)"),
    ("def _simular_margem_extra_varios(casos):", "def _simular_margem_extra_varios(casos):\n    return [None for _ in casos]\n\n\ndef _simular_margem_extra_varios_desligada(casos):"),
]
for a, b in TROCAS:
    if src.count(a) != 1:
        sys.exit(f'[hibrido] ep_atualizar.py mudou: trecho não encontrado uma única vez: {a[:60]}')
    src = src.replace(a, b)
# nenhuma gravação pode sobrar apontando para os arquivos do painel normal
for alvo in ("'ep_painel.html'", "'E2D_2026_v6.xlsx'", "pasta = _DIR / 'dados'", "_DIR / 'log_posicoes.txt'"):
    if alvo in src:
        sys.exit(f'[hibrido] ainda há referência ao painel normal: {alvo}')

import json as _jh
_cfgh = _jh.loads((M0 / 'config.json').read_text(encoding='utf-8'))
HIB_NP = sorted({str(x).strip().upper() for x in _cfgh['nao_participantes'] if str(x).strip()})
ns = {'__name__': 'ep_atualizar_hibrido', '__file__': str(DIR / 'ep_atualizar.py'), 'HIB_ESP': {'JA', 'SI', 'CH'} | set(HIB_NP)}
exec(compile(src, 'ep_atualizar_hibrido', 'exec'), ns)
INICIO_MEDIAS = _cfgh.get('inicio', '2026-01-01 07:30')
ns['MARCO0_T0'] = ns['pd'].Timestamp(INICIO_MEDIAS)
ns['MARCO0_T_MEDIAS'] = ns['pd'].Timestamp(INICIO_MEDIAS)

print(f'\n=== PAINEL HÍBRIDO — {datetime.now():%d/%m/%Y %H:%M} ===')
r = subprocess.run([sys.executable, str(DIR / 'gerar_hibrido.py')], cwd=str(DIR), capture_output=True,
                   text=True, encoding='utf-8', errors='replace')
print(r.stdout[-1500:])
if r.returncode != 0:
    print(r.stderr[-2000:]); sys.exit(1)

manobras = ns['ler_planilha']()
print(f'[hibrido] {len(manobras)} manobras lidas')
try:
    ns['_ALERTAS_PAINEL'] = ns['conferir_fila'](manobras)
except Exception as _e:
    ns['_ALERTAS_PAINEL'] = [f'conferência da fila não feita: {_e}']
rt_idx = ns['info_pauta_rt']()
passadas, futuras, historico, ultima_esc, deltas, pos_b = ns['montar_dados'](manobras, rt_idx)
try:
    ns['marcar_observacao'](manobras)
except Exception as _e:
    print(f'[hibrido observação] {_e}')
estado = ns['ler_estado_info']()
try:
    ns['montar_relatorio'](manobras)
except Exception as _e:
    print(f'[hibrido relatório] {_e}')
ns['gerar_painel'](passadas, futuras, historico, ultima_esc, estado, deltas, pos_b)

# 07/12/2026: quadro "Participação" abaixo dos Disponíveis: quantos participam da E2D em cada dia e quem fica na E12
import pickle as _pkh, html as _hh
import pandas as _pdh
_TJ = {'JA', 'SI', 'CH'}; _NPs = set(HIB_NP); _MIN = int(_cfgh.get('minimo_participantes', 4))
_D0 = _pdh.Timedelta(hours=7, minutes=30)
_esc = {}
try:
    for _t in _pkh.load(open(DIR / 'motor_e2d' / '_turnos_live.pkl', 'rb')):
        _d = _t['dt_ini']
        while _d < _t['dt_fim']:
            _esc[_d.date()] = [x for x in (_t['dia1'] if _d < _t['dt_d2'] else _t['dia2']) if x]
            _d += _pdh.Timedelta(days=1)
except Exception as _e:
    print(f'[hibrido participação] escala indisponível: {_e}')
_hoje = (_pdh.Timestamp(datetime.now()) - _D0).date()
def _cel(sig, cor):
    return f'<span style="display:inline-block;min-width:20px;margin:1px;padding:0 2px;border-radius:3px;background:{cor};font-weight:600;font-size:10px;text-align:center">{_hh.escape(sig)}</span>'
_quadro = ''
if _hoje in _esc:
    _e = _esc[_hoje]
    _part = [x for x in _e if x not in _TJ and x not in _NPs]
    _fora = [x for x in _e if x in _NPs]; _tj = [x for x in _e if x in _TJ]
    _modo = 'E2D' if len(_part) >= _MIN else 'E12 (dia todo)'
    _linhas = ''
    for _k in range(-2, 3):
        _d = _hoje + _pdh.Timedelta(days=_k).to_pytimedelta()
        if _d not in _esc:
            continue
        _n = len([x for x in _esc[_d] if x not in _TJ and x not in _NPs])
        _nf = len([x for x in _esc[_d] if x in _NPs]); _nt = len([x for x in _esc[_d] if x in _TJ])
        _st = 'font-weight:700;background:#eef6f6' if _k == 0 else ''
        _cor = '#b00' if _n < _MIN else '#0f5c5c'
        _linhas += (f'<tr style="{_st}"><td style="padding:1px 2px">{_d:%d/%m}</td>'
                    f'<td style="text-align:center;color:{_cor};font-weight:700">{_n}</td>'
                    f'<td style="text-align:center">{_nf}</td><td style="text-align:center">{_nt}</td></tr>')
    _quadro = ('<div class="panel" style="flex:0 0 auto">'
               f'<div class="panel-title" style="background:#0f5c5c;color:#fff" title="Escala do dia operacional (07:30 a 07:30). '
               f'Com menos de {_MIN} participantes o dia todo roda pela E12.">Participação · {_hoje:%d/%m}</div>'
               '<div style="padding:5px 6px;font-size:11px;line-height:1.35">'
               f'<div style="font-size:13px;margin-bottom:3px"><b style="font-size:16px;color:{"#0f5c5c" if len(_part) >= _MIN else "#b00"}">{len(_part)}</b> na E2D<br><span style="font-size:10px;color:#555">modo: <b>{_modo}</b></span></div>'
               '<div><b>E2D</b></div><div>' + ''.join(_cel(x, '#d9f0ea') for x in _part) + '</div>'
               '<div style="margin-top:4px"><b>E12</b> (não participantes)</div><div>'
               + (''.join(_cel(x, '#e6e6e6') for x in _fora) or '<span style="color:#999">—</span>') + '</div>'
               + ('<div style="margin-top:4px"><b>Tarjas pretas</b></div><div>' + ''.join(_cel(x, '#333;color:#fff') for x in _tj) + '</div>' if _tj else '')
               + '<table style="width:100%;margin-top:5px;border-collapse:collapse;font-size:10px">'
               '<tr style="color:#555"><th style="text-align:left;padding:1px 2px">Dia</th><th>E2D</th><th>E12</th><th>Tj</th></tr>'
               + _linhas + '</table></div></div>\n')
for p in (DIR / 'ep_painel_hibrido.html', DIR / 'ep_painel_hibrido_publico.html'):
    if p.exists() and _quadro:
        html = p.read_text(encoding='utf-8')
        _alvo = '    <div class="panel side indisp">'
        if html.count(_alvo) == 1:
            html = html.replace(_alvo, '    ' + _quadro + _alvo, 1)
            p.write_text(html, encoding='utf-8')
        else:
            print('[hibrido participação] ponto de inserção não encontrado no painel')

# faixa de identificação no topo (os dois arquivos: local e público)
try:
    _de12 = _jh.loads((M0 / 'ao_vivo' / 'dias_e12.json').read_text(encoding='utf-8')).get('dias_e12', [])
except Exception:
    _de12 = []
_ini = datetime.strptime(INICIO_MEDIAS, '%Y-%m-%d %H:%M')
faixa = ('<div style="background:#0f5c5c;color:#fff;font:600 14px system-ui,sans-serif;padding:8px 12px;text-align:center">'
         f'PAINEL HÍBRIDO — {len(HIB_NP)} práticos não participam da E2D e seguem sempre a vez da E12, como os tarjas pretas. '
         f'Dia com menos de {_cfgh.get("minimo_participantes", 4)} participantes roda todo pela E12'
         f' ({len(_de12)} dia(s) desde {_ini:%d/%m/%Y}).<br>'
         f'Simulação paralela desde {_ini:%d/%m/%Y às %H:%M}; o painel oficial continua o mesmo. '
         'Os não participantes aparecem na fila com o número da vez da E12 e ficam fora do relatório e das médias.</div>')
for p in (DIR / 'ep_painel_hibrido.html', DIR / 'ep_painel_hibrido_publico.html'):
    if p.exists():
        html = p.read_text(encoding='utf-8')
        html = re.sub(r'(<body[^>]*>)', r'\1' + faixa, html, count=1)
        html = html.replace('<title>', '<title>HÍBRIDO · ', 1)
        # 12/12/2026: o botão 'Acessar relatório' abre o relatório desta simulação
        html = html.replace('href="ep_pauta.html"', 'href="ep_pauta_hibrido.html"').replace('href="pauta.html"', 'href="pauta_hibrido.html"')
        p.write_text(html, encoding='utf-8')
print('[hibrido] ep_painel_hibrido.html gerado')
