"""
painel_marco0.py — gera o painel E2D com MARCO ZERO (ep_painel_marco0.html), em paralelo ao painel normal.

Usa o próprio ep_atualizar.py (lido a cada rodada, então qualquer melhoria no painel normal vale aqui também),
só trocando os caminhos para a pasta marco0/ e desligando o que coleta dados ou mexe nos arquivos do painel normal:
  - não faz login nem coleta nada (usa o histórico e a pauta que o painel normal acabou de baixar);
  - roda gerar_marco0.py no lugar do gerar_2026.py;
  - registros (escalação 1 h antes, observações, log semanal, log de posições) ficam em marco0/;
  - a simulação de margem extra (M) fica desligada.
Rodar DEPOIS do painel normal (atualizar.bat). Não altera o painel normal.
"""
import sys, subprocess, pathlib, re
from datetime import datetime

DIR = pathlib.Path(__file__).resolve().parent
M0 = DIR / 'marco0'

src = (DIR / 'ep_atualizar.py').read_text(encoding='utf-8')
TROCAS = [
    ("XLSX_OUT    = _DIR / 'ao_vivo' / 'E2D_2026_v6.xlsx'", "XLSX_OUT    = _DIR / 'marco0' / 'ao_vivo' / 'E2D_2026_marco0.xlsx'"),
    ("PAINEL_PATH = _DIR / 'ep_painel.html'", "PAINEL_PATH = _DIR / 'ep_painel_marco0.html'"),
    ("PAINEL_PUBLICO_PATH = _DIR / 'ep_painel_publico.html'", "PAINEL_PUBLICO_PATH = _DIR / 'ep_painel_marco0_publico.html'"),
    ("f = _DIR / 'ao_vivo' / 'canceladas_painel.csv'", "f = _DIR / 'marco0' / 'ao_vivo' / 'canceladas_painel.csv'"),
    ("_DIR / 'ao_vivo' / 'alertas_escala.json'", "_DIR / 'marco0' / 'ao_vivo' / 'alertas_escala.json'"),
    ("pasta = _DIR / 'dados'; pasta.mkdir(exist_ok=True)", "pasta = _DIR / 'marco0' / 'dados'; pasta.mkdir(parents=True, exist_ok=True)"),
    ("open(_DIR / 'log_posicoes.txt', 'w'", "open(_DIR / 'marco0' / 'log_posicoes.txt', 'w'"),
    ("LOG_SEM_PATH = _DIR / 'log_semanal_efetivo.csv'", "LOG_SEM_PATH = _DIR / 'marco0' / 'log_semanal_efetivo.csv'"),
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
    ("def _simular_margem_extra_varios(casos):", "def _simular_margem_extra_varios(casos):\n    return [None for _ in casos]\n\n\ndef _simular_margem_extra_varios_desligada(casos):"),
]
for a, b in TROCAS:
    if src.count(a) != 1:
        sys.exit(f'[marco0] ep_atualizar.py mudou: trecho não encontrado uma única vez: {a[:60]}')
    src = src.replace(a, b)
# nenhuma gravação pode sobrar apontando para os arquivos do painel normal
for alvo in ("'ep_painel.html'", "'E2D_2026_v6.xlsx'", "pasta = _DIR / 'dados'"):
    if alvo in src:
        sys.exit(f'[marco0] ainda há referência ao painel normal: {alvo}')

ns = {'__name__': 'ep_atualizar_marco0', '__file__': str(DIR / 'ep_atualizar.py')}
exec(compile(src, 'ep_atualizar_marco0', 'exec'), ns)
import json as _json0
_cfg0 = _json0.loads((M0 / 'inicio.json').read_text(encoding='utf-8'))
# 11/11/2026 (aprovado pela Praticagem): o 1º dia (10/11) foi o D2 de um serviço que começou pela E12, com a fila
# herdada da seta da E12; é dia de transição. Relatório e médias contam a partir do 1º serviço completo pela E2D.
INICIO_MEDIAS = _cfg0.get('inicio_medias', '2026-11-11 07:30')
ns['MARCO0_T0'] = ns['pd'].Timestamp(INICIO_MEDIAS)
ns['MARCO0_T_MEDIAS'] = ns['pd'].Timestamp(INICIO_MEDIAS)

print(f'\n=== PAINEL MARCO ZERO — {datetime.now():%d/%m/%Y %H:%M} ===')
r = subprocess.run([sys.executable, str(DIR / 'gerar_marco0.py')], cwd=str(DIR), capture_output=True,
                   text=True, encoding='utf-8', errors='replace')
print(r.stdout[-1500:])
if r.returncode != 0:
    print(r.stderr[-2000:]); sys.exit(1)

manobras = ns['ler_planilha']()
print(f'[marco0] {len(manobras)} manobras lidas')
try:
    ns['_ALERTAS_PAINEL'] = ns['conferir_fila'](manobras)
except Exception as _e:
    ns['_ALERTAS_PAINEL'] = [f'conferência da fila não feita: {_e}']
rt_idx = ns['info_pauta_rt']()
passadas, futuras, historico, ultima_esc, deltas, pos_b = ns['montar_dados'](manobras, rt_idx)
try:
    ns['marcar_observacao'](manobras)
except Exception as _e:
    print(f'[marco0 observação] {_e}')
estado = ns['ler_estado_info']()
try:
    ns['montar_relatorio'](manobras)
except Exception as _e:
    print(f'[marco0 relatório] {_e}')
ns['gerar_painel'](passadas, futuras, historico, ultima_esc, estado, deltas, pos_b)

# faixa de identificação no topo (os dois arquivos: local e público)
import json
cfg = json.loads((M0 / 'inicio.json').read_text(encoding='utf-8'))
_m = datetime.strptime(cfg['marco'], '%Y-%m-%d %H:%M')
faixa = ('<div style="background:#5b2a86;color:#fff;font:600 14px system-ui,sans-serif;padding:8px 12px;text-align:center">'
         f'PAINEL MARCO ZERO — E2D começando em {_m:%d/%m/%Y às %H:%M}, a partir da seta da E12. '
         'Simulação paralela; o painel oficial continua o mesmo.<br>'
         + (f'Relatório e médias contam desde o marco (o marco é o início de um serviço, D1).</div>'
            if INICIO_MEDIAS == cfg['marco'] else
            f'Relatório e médias contam a partir de {datetime.strptime(INICIO_MEDIAS, "%Y-%m-%d %H:%M"):%d/%m/%Y às %H:%M} '
            '(1º serviço completo pela E2D). O dia anterior foi de transição (fila herdada da E12) e fica fora das contas.</div>'))
for p in (DIR / 'ep_painel_marco0.html', DIR / 'ep_painel_marco0_publico.html'):
    if p.exists():
        html = p.read_text(encoding='utf-8')
        html = re.sub(r'(<body[^>]*>)', r'\1' + faixa, html, count=1)
        html = html.replace('<title>', '<title>MARCO ZERO · ', 1)
        # 12/12/2026: o botão 'Acessar relatório' abre o relatório desta simulação
        html = html.replace('href="ep_pauta.html"', 'href="ep_pauta_marco0.html"').replace('href="pauta.html"', 'href="pauta_marco0.html"')
        p.write_text(html, encoding='utf-8')
print('[marco0] ep_painel_marco0.html gerado')
