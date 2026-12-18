"""
pauta_bigrama.py — página "Pauta por bigrama" do painel E2D (10/12/2026).

Lê a planilha da E2D (ao_vivo/E2D_2026_v6.xlsx), gravada pelo ep_atualizar.py na rodada, e gera uma página
HTML única (ep_pauta.html) onde se escolhe um bigrama e um período e se vê a pauta dele na E2D, como na
planilha, com botão de imprimir / salvar em PDF.
Só lê a planilha: não mexe em nenhum painel nem em nenhum arquivo do motor.
Comparativo com a E12 real: histórico do SPPilots (historico_2026.csv) e, depois dele, as manobras da pauta
atual (pauta_rt.csv) que já têm prático escalado.
Uso: python pauta_bigrama.py [planilha] [saída]
"""
import sys, json, re, html, pathlib
from datetime import datetime, timedelta
import pandas as pd

DIR = pathlib.Path(__file__).resolve().parent
PLAN = DIR / 'ao_vivo' / 'E2D_2026_v6.xlsx'
SAIDA = DIR / 'ep_pauta.html'
if len(sys.argv) > 1: PLAN = pathlib.Path(sys.argv[1])
if len(sys.argv) > 2: SAIDA = pathlib.Path(sys.argv[2])
ROTULO = {'Hibrido': 'Híbrido', 'Marco0': 'Marco Zero'}.get(sys.argv[3], sys.argv[3]) if len(sys.argv) > 3 else ''   # 12/12/2026: 'Marco Zero' / 'Híbrido' (cada painel tem o seu relatório)
TARJAS = {'JA', 'SI', 'CH'}

bruto = pd.read_excel(PLAN, header=None)
titulo = str(bruto.iat[0, 0])
m = re.search(r'gerado (\d{2}/\d{2}/\d{4} \d{2}:\d{2})', titulo)
gerado = datetime.strptime(m.group(1), '%d/%m/%Y %H:%M') if m else datetime.now()
m0 = re.search(r'MARCO ZERO (\d{2}/\d{2}/\d{4} \d{2}:\d{2})', titulo)
marco = datetime.strptime(m0.group(1), '%d/%m/%Y %H:%M') if m0 else None
df = pd.read_excel(PLAN, header=1)
df = df[df['Navio'].notna() & df['Pratico'].notna()].copy()

linhas = []
for r in df.itertuples(index=False):
    try:
        t = datetime.strptime(f'{r.Data} {r.Hora}'[:16], '%d/%m/%Y %H:%M')
    except Exception:
        continue
    p = str(r.Pratico).strip().upper()
    st = '' if pd.isna(r.Status) else str(r.Status).strip().upper()
    esc = '' if pd.isna(r.Escalacao) else str(r.Escalacao).strip()
    livre = ''
    mm = re.search(r'(?:^|>\s*)' + re.escape(p) + r'\((\d{2}:\d{2})\)', esc)
    if mm: livre = mm.group(1)
    linhas.append([t.strftime('%Y-%m-%d %H:%M'), p, str(r.Navio).strip(),
                   '' if pd.isna(r.De) else str(r.De).strip(), '' if pd.isna(r.Para) else str(r.Para).strip(),
                   st, livre, esc, int(t > gerado)])

# E12 real (SPPilots)
e12 = []
def _csv(f):
    try:
        d = pd.read_csv(f, encoding='utf-8-sig')
        d['DT'] = pd.to_datetime(d['datetime'], errors='coerce')
        return d.dropna(subset=['DT'])
    except Exception as _e:
        print(f'[pauta bigrama] {f.name} não lido: {_e}'); return pd.DataFrame()
_h = _csv(DIR / 'historico_2026.csv'); _r = _csv(DIR / 'pauta_rt.csv')
_hmax = _h['DT'].max() if len(_h) else None
if len(_r) and _hmax is not None:
    _r = _r[(_r['DT'] > _hmax) & (_r['Status'].astype(str).str.upper() != 'CANCELADA')]
for d, fut in ((_h, 0), (_r, 1)):
    for x in d.itertuples(index=False):
        p = '' if pd.isna(x.Pratico) else str(x.Pratico).strip().upper()
        if p in ('', 'NAN'): continue
        p = 'JA' if p in ('JÁ',) else p
        e12.append([x.DT.strftime('%Y-%m-%d %H:%M'), p, str(x.Vessel).strip(),
                    '' if pd.isna(getattr(x, 'From', None)) else str(x.From).strip(),
                    '' if pd.isna(getattr(x, 'To', None)) else str(x.To).strip(), fut])
# 17/12/2026 (Rodrigo): troca anotada na OBS do SPPilots ("FO X LG" = FO fez no lugar do LG) é desconsiderada
# na E12 real: a manobra conta para quem estava na vez (LG), em manobras, madrugada e descanso; na lista do LG
# o navio aparece com "(troca: feita por FO)". Fontes: dados\obs_sppilots_2026.csv (raspar_obs_2026.py) e a OBS
# da pauta_rt.csv. Só a E12 real muda; a E2D é simulada e não tem trocas.
def _trocas_obs():
    tro = {}
    # 17/12/2026: mesmas fontes do painel (ep_atualizar._trocas_obs), para o relatório e o painel coincidirem:
    # arquivo da OBS, coluna Obs do histórico e a observação no fim de "Celulas" da pauta_rt (lá a coluna OBS traz o agente)
    for f, cols in ((DIR / 'dados' / 'obs_sppilots_2026.csv', ('OBS',)), (DIR / 'historico_2026.csv', ('Obs',)),
                    (DIR / 'pauta_rt.csv', ('Celulas', 'OBS'))):
        try:
            d = pd.read_csv(f, encoding='utf-8-sig', dtype=str)
        except Exception:
            continue
        cs = [c for c in cols if c in d.columns]
        if not cs or 'datetime' not in d:
            continue
        dts = pd.to_datetime(d['datetime'], errors='coerce')
        for t_, nv, ob in zip(dts, d['Vessel'], d[cs].fillna('').agg(' '.join, axis=1)):
            if pd.isna(t_) or not ob:
                continue
            for mt in re.finditer(r'\b[A-Z]{2}(?:\s*X\s*[A-Z]{2})+\b', ob.upper()):
                bs = re.findall(r'[A-Z]{2}', mt.group(0))
                tro[(t_.strftime('%Y-%m-%d %H:%M'), str(nv).strip().upper(), bs[0])] = bs[1]
    return tro
try:
    _TRO = _trocas_obs()
    _big = {z[1] for z in e12}
    _nav = {}
    for z in e12:
        _nav.setdefault((z[0], z[2].upper()), set()).add(z[1])
    _nt = 0
    for z in e12:
        _v = _TRO.get((z[0], z[2].upper(), z[1]))
        if _v and _v in _big and _v not in _nav[(z[0], z[2].upper())]:
            z[2] = f'{z[2]} (troca: feita por {z[1]})'; z[1] = _v; _nt += 1
    print(f'[pauta bigrama] trocas da OBS desconsideradas na E12 real: {_nt}')
    # 18/12/2026 (Rodrigo): tarja segue a E12, então a troca entre duas tarjas ("SI X CH") vale também na E2D,
    # para a tarja ter na E2D exatamente o que tem na E12 real (troca de tarja com regular não muda a E2D)
    _navm = {}
    for z in linhas:
        _navm.setdefault((z[0], z[2].upper()), set()).add(z[1])
    _ntt = 0
    for z in linhas:
        if z[1] not in TARJAS: continue
        _v = _TRO.get((z[0], z[2].upper(), z[1]))
        if _v and _v in TARJAS and _v not in _navm[(z[0], z[2].upper())]:
            z[2] = f'{z[2]} (troca: feita por {z[1]})'; z[1] = _v; _ntt += 1
    print(f'[pauta bigrama] trocas entre tarjas aplicadas também na E2D: {_ntt}')
except Exception as _e:
    print(f'[pauta bigrama] trocas não aplicadas: {_e}')
e12.sort(key=lambda z: z[0])
if linhas: e12 = [z for z in e12 if z[0] >= linhas[0][0]]

# Descanso (mesmo critério do relatório do painel): fim da manobra = início + T de tabela + lancha até a Atalaia
# (função _fim_b_efetivo do ep_atualizar.py); descanso = do fim de uma manobra até o início da seguinte.
_fim = None
try:
    import importlib.util as _ilu
    _sp = _ilu.spec_from_file_location('_epa_pauta', str(DIR / 'ep_atualizar.py')); _epa = _ilu.module_from_spec(_sp); _sp.loader.exec_module(_epa)
    _fim = _epa._fim_b_efetivo
except Exception as _e:
    print(f'[pauta bigrama] fim das manobras não calculado (sem descanso): {_e}')
def _fs(t, de, para, canc=False):
    if _fim is None: return ''
    t = pd.Timestamp(t)
    try:
        return (t if canc else _fim(t, de, para)).strftime('%Y-%m-%d %H:%M')
    except Exception:
        return ''
# 12/12/2026 (Rodrigo): o relatório só alcança dias de serviço FECHADOS — até 07:29 do último dia de serviço completo
# (o serviço em andamento e a pauta futura não entram, nem na E2D nem na E12 real)
_CORTE = (datetime.combine((gerado - timedelta(hours=7, minutes=30)).date(), datetime.min.time()) + timedelta(hours=7, minutes=30)).strftime('%Y-%m-%d %H:%M')
linhas = [z for z in linhas if z[0] < _CORTE]
e12 = [z for z in e12 if z[0] < _CORTE and not z[5]]
for z in linhas: z.append(_fs(z[0], z[3], z[4], z[5] in ('CA', 'CB')))
for z in e12: z.append(_fs(z[0], z[3], z[4]))
# dias de serviço de cada prático (escala usada pelo motor): intervalo que atravessa folga não é descanso de serviço
serv = {}
try:
    import pickle as _pk
    for _t in _pk.load(open(DIR / 'motor_e2d' / '_turnos_live.pkl', 'rb')):
        for _d, _ps in ((_t['dt_ini'], _t['dia1']), (_t['dt_d2'], _t['dia2'])):
            _k = (pd.Timestamp(_d) - pd.Timedelta(hours=7, minutes=30)).strftime('%Y-%m-%d')
            for _p in _ps:
                if _p: serv.setdefault(str(_p).strip().upper(), set()).add(_k)
except Exception as _e:
    print(f'[pauta bigrama] escala não lida (descanso sem checar folga): {_e}')
serv = {k: sorted(v) for k, v in serv.items()}
# 12/12/2026: no híbrido, os não participantes seguem a vez da E12 — o relatório mostra só a E12 para eles
NAO_PART = []
if ROTULO == 'Híbrido':
    try:
        NAO_PART = sorted({str(x).strip().upper() for x in json.load(open(DIR / 'hibrido' / 'config.json', encoding='utf-8')).get('nao_participantes', [])})
    except Exception as _e:
        print(f'[pauta bigrama] lista de não participantes não lida: {_e}')

# 18/12/2026 (Rodrigo): AC, FA, ZI e HB saem da lista de seleção de bigramas (os dados deles continuam nas médias)
FORA_SELECAO = {'AC', 'FA', 'ZI', 'HB'}
praticos = sorted(({x[1] for x in linhas} | {x[1] for x in e12}) - FORA_SELECAO)
DADOS = {'gerado': gerado.strftime('%d/%m/%Y %H:%M'), 'marco': marco.strftime('%Y-%m-%d') if marco else '',
         'ini': linhas[0][0][:10] if linhas else '', 'fim': linhas[-1][0][:10] if linhas else '', 'tarjas': sorted(TARJAS),
         'praticos': praticos, 'm': linhas, 'e12': e12, 'serv': serv, 'rotulo': ROTULO, 'corte': _CORTE, 'np': NAO_PART}
js = json.dumps(DADOS, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')

PAGINA = r"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Pauta por bigrama · E2D</title>
<style>
* { box-sizing: border-box; margin: 0; padding: 0; }
body { font-family: "Segoe UI", Arial, sans-serif; font-size: 13px; background: #f0f2f5; color: #1a1a1a; }
.header { background: #1B4F72; color: #fff; padding: 10px 16px; display: flex; align-items: center; justify-content: space-between; gap: 10px; }
.header h1 { font-size: 15px; font-weight: 700; letter-spacing: 1px; }
.header .meta { font-size: 11px; opacity: .85; text-align: right; line-height: 1.5; }
.wrap { max-width: 900px; margin: 0 auto; padding: 12px; }
.filtros { background: #fff; border-radius: 6px; box-shadow: 0 1px 4px rgba(0,0,0,.12); padding: 12px; display: flex; flex-wrap: wrap; gap: 10px; align-items: flex-end; }
.filtros label { display: flex; flex-direction: column; font-size: 11px; color: #555; gap: 3px; }
.filtros select, .filtros input { font: inherit; padding: 6px 8px; border: 1px solid #c8d3e0; border-radius: 4px; background: #fff; min-width: 120px; }
.filtros button { font: inherit; padding: 7px 14px; border: 1px solid #2E86C1; background: #2E86C1; color: #fff; border-radius: 4px; cursor: pointer; }
.filtros button.sec { background: #fff; color: #2E86C1; }
.cards { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 8px; margin: 12px 0; }
.card { background: #fff; border-radius: 6px; box-shadow: 0 1px 4px rgba(0,0,0,.12); padding: 8px 10px; }
.card .l { font-size: 11px; color: #666; }
.card .v { font-size: 20px; font-weight: 700; color: #1B4F72; }
.cmp { display: flex; gap: 14px; margin-top: 2px; }
.cmp span { display: flex; flex-direction: column; }
.cmp i { font-style: normal; font-size: 10px; color: #888; }
.cmp b { font-size: 20px; color: #1B4F72; }
.cmp span + span b { color: #7b4f9e; }
.cmp b small.mm { display: block; font-size: inherit; font-weight: inherit; color: #7b4f9e; white-space: nowrap; } .cmp b small.var { font-size: 60%; font-weight: 600; color: #6b7785; white-space: nowrap; }
.m100 { width: 100%; margin-top: 8px; border-top: 1px solid #eee; font-size: 12px; border-collapse: collapse; }
.m100 caption { text-align: left; font-size: 12px; color: #555; padding: 6px 4px 2px; caption-side: top; }
.m100 td, .m100 th { white-space: normal !important; padding: 3px 4px; text-align: right; color: #555; font-weight: 400; } .m100 td:first-child { text-align: left; }
.m100 th { font-size: 11px; color: #888; } .m100 tr:nth-child(2) td { font-weight: 700; color: #222; } .m100 .e2 { color: #c0392b !important; }
.cmp small.mm .mmL { display: inline; } .cmp small.mm .mmS { display: none; }
.modos { display: flex; gap: 6px; align-items: center; margin: 0 0 10px; font-size: 12px; color: #555; flex-wrap: wrap; }
.modos button { font: inherit; padding: 5px 12px; border: 1px solid #2E86C1; background: #fff; color: #2E86C1; border-radius: 14px; cursor: pointer; }
.modos button.on { background: #2E86C1; color: #fff; }
.tag { font-size: 10px; font-weight: 700; padding: 1px 6px; border-radius: 8px; }
.tagE2D { background: #fdecea; color: #c0392b; } .tagE12 { background: #e8e8e8; color: #000; }
/* 12/12/2026: cores fortes por escala, para ler no celular: E2D em vermelho, E12 em preto */
tr.m td { color: #c0392b; font-weight: 600; }
tr.m.e12 td { color: #000; }
.cmp span:first-child b { color: #c0392b; } .cmp span:last-child b { color: #000; }
.dl-curto { background: #ffe08a; font-weight: 800; }
.ab { color: #888; font-weight: 400; font-style: italic; }
.panel { background: #fff; border-radius: 6px; box-shadow: 0 1px 4px rgba(0,0,0,.12); overflow-x: auto; }
.sm { display: none; }
.panel-title { background: #2E86C1; color: #fff; padding: 7px 12px; font-size: 12px; font-weight: 700; letter-spacing: .5px; display: flex; justify-content: space-between; }
table { width: 100%; border-collapse: collapse; }
th { text-align: left; font-size: 11px; color: #555; background: #eaf0fb; padding: 6px 8px; border-bottom: 1px solid #d0daf0; }
td { padding: 6px 8px; border-bottom: 1px solid #eee; vertical-align: top; }
tr.dia td { background: #f5f7fa; font-weight: 700; color: #1B4F72; font-size: 12px; border-top: 2px solid #d0daf0; }
tr.dia .ndia { font-weight: 400; color: #555; }
.filtros .faixa { display: flex; align-items: center; gap: 4px; } .filtros .faixa input { width: 64px; min-width: 0; }
tr.m { cursor: pointer; }
tr.m:hover td { background: #f7fbff; }
tr.fut td { font-style: italic; opacity: .7; }
tr.esc td { background: #fbfcfe; font-size: 11px; color: #444; font-family: Consolas, monospace; word-break: break-word; }
.st { font-weight: 700; text-align: center; width: 44px; }
.stA { color: #1a5276; } .stB { color: #7d6608; } .stT { color: #2d6a2d; } .stC { color: #b03a2e; }
.nav { font-weight: 600; }
.vazio { text-align: center; color: #888; padding: 24px; }
.nota { font-size: 11px; color: #666; margin: 8px 2px; line-height: 1.5; }
.so-print { display: none; }
td:first-child { white-space: nowrap; }
@media (max-width: 620px) {
  /* 12/12/2026: celular — tudo cabe na largura: sem a data na hora (já está no cabeçalho do dia), sem "Livre às", letra e espaços menores */
  .cards { grid-template-columns: repeat(2, minmax(0, 1fr)); } .dica, .col-lv, .dt { display: none; }
  .wrap { padding: 6px; } body { font-size: 12px; }
  td, th { padding: 5px 4px; } .st { width: 26px; }
  td.col-de { font-size: 11px; } .lg { display: none; } .sm { display: inline; } .cmp b small.mm { font-size: 12px; }
  .card { padding: 6px 7px; } .card .l { font-size: 10px; } .cmp { gap: 8px; } .cmp b { font-size: 15px; }
}
@media print {
  @page { size: A4; margin: 12mm; }
  body { background: #fff; font-size: 11px; }
  .header, .filtros, .nao-print { display: none !important; }
  .so-print { display: block; margin-bottom: 8px; }
  .so-print h2 { font-size: 14px; color: #1B4F72; }
  .wrap { max-width: none; padding: 0; }
  .card, .panel { box-shadow: none; border: 1px solid #ccc; }
  tr.esc { display: none !important; }
  tr { page-break-inside: avoid; }
  .col-de { display: table-cell !important; }
}
</style>
</head>
<body>
<div class="header"><h1 id="titpag">E2D — PAUTA POR BIGRAMA</h1><div class="meta" id="meta"></div></div>
<div class="wrap">
  <div class="filtros">
    <label>Bigrama<select id="fP"></select></label>
    <label>De<input type="date" id="fI"></label>
    <label>Até<input type="date" id="fF"></label>
    <label>Manobras no porto/dia<span class="faixa"><input type="number" id="fNa" step="1"> a <input type="number" id="fNb" step="1"></span></label>
    <label>Bloco de dias seguidos (1 = isolado)<span class="faixa"><input type="number" id="fBa" step="1"> a <input type="number" id="fBb" step="1"></span></label>
    <label id="lblP">Na E2D no dia (participantes)<span class="faixa"><input type="number" id="fPa" step="1"> a <input type="number" id="fPb" step="1"></span></label>
    <button id="bImp" type="button">Imprimir / PDF</button>
  </div>
  <div class="so-print" id="cab"></div>
  <div class="cards">
    <div class="card"><div class="l">Manobras <span style="font-weight:400">(variação da média)</span></div><div class="cmp"><span><i>E2D</i><b id="cM">–</b></span><span><i>E12</i><b id="eM">–</b></span></div></div>
    <div class="card"><div class="l">Dias de serviço (escala)</div><div class="cmp"><span><i>total</i><b id="dS" style="color:#1B4F72">–</b></span><span><i>isolados</i><b id="dI" style="color:#1B4F72">–</b></span><span style="display:none"><b id="cD"></b><b id="eD"></b></span></div></div>
    <div class="card"><div class="l">Madrugada (início 00h às 06h)</div><div class="cmp"><span><i>E2D</i><b id="cN">–</b></span><span><i>E12</i><b id="eN">–</b></span></div><table class="m100"><caption>Manobras de madrugada a cada 100 manobras</caption><tr><td></td><th class="e2">E2D</th><th>E12</th></tr><tr><td id="pNome">Prático</td><td id="cP" class="e2">–</td><td id="eP">–</td></tr><tr><td>Média do grupo</td><td id="ePg" colspan="2" style="text-align:center">–</td></tr><tr style="display:none"><td id="cPg"></td></tr></table></div>
    <div class="card" style="display:none"><div class="l">Ainda por fazer</div><div class="cmp"><span><i>E2D</i><b id="cF">–</b></span><span><i>E12</i><b id="eF">–</b></span></div></div>
    <div class="card"><div class="l">Descanso longo (mediana)</div><div class="cmp"><span><i>E2D</i><b id="cR">–</b></span><span><i>E12</i><b id="eR">–</b></span></div></div>
    <div class="card"><div class="l">Maior tempo livre no dia (mediana)</div><div class="cmp"><span><i>E2D</i><b id="cL">–</b></span><span><i>E12</i><b id="eL">–</b></span></div></div>
    <div class="card"><div class="l">Entre A e B (mediana)</div><div class="cmp"><span><i>E2D</i><b id="cAB">–</b></span><span><i>ciclos</i><b id="cABn" style="color:#555">–</b></span></div></div>
    <div class="card"><div class="l">Descansos abaixo de 5 h</div><div class="cmp"><span><i>E2D</i><b id="cB">–</b></span><span><i>E12</i><b id="eB">–</b></span></div></div>
  </div>
  <div id="avisoNP" style="display:none;background:#fff4cc;border:1px solid #e0c060;border-radius:6px;padding:8px 12px;margin:0 0 10px;font-weight:600"></div>
  <div class="modos nao-print"><span>Mostrar:</span><button type="button" data-m="E2D" class="on">E2D</button><button type="button" data-m="E12">E12 real</button><button type="button" data-m="AMB">As duas juntas</button></div>
  <div class="panel">
    <div class="panel-title"><span id="tit">Escolha um bigrama</span><span class="nao-print dica" style="font-weight:400">toque na manobra para ver a escalação</span></div>
    <table>
      <thead id="th"></thead>
      <tbody id="tb"><tr><td colspan="5" class="vazio">Escolha um bigrama e o período.</td></tr></tbody>
    </table>
  </div>
  <p class="nota">E12 real: manobras feitas segundo o SPPilots, mais as da pauta atual que já têm prático escalado. Dia de serviço: das 07:30 às 07:29 do dia seguinte. Madrugada: em cima, quantos dias de serviço tiveram alguma manobra com início entre 00h e 06h (acionamento até as 05h); embaixo, quantas manobras começaram nesse horário (um ciclo A→B na mesma madrugada conta 1 dia e 2 manobras). A tabela mostra, a cada 100 manobras feitas, quantas foram de madrugada, ao lado da média do grupo no mesmo período (sem tarjas pretas e sem não participantes). Serve para comparar sem a influência do total de manobras: quem faz mais manobras no total faz mais de madrugada também.
  Cores: <b style="color:#c0392b">vermelho = E2D</b>, <b>preto = E12 real</b>. Fundo amarelo no descanso: abaixo de 5 h.
  Maior tempo livre no dia: para cada dia de serviço (07:30 às 07:30), o maior intervalo sem manobra, contando também o tempo antes da primeira e depois da última manobra (fim = início + T + lancha até a Atalaia); mesma regra na E2D e na E12; mostra a mediana dos dias.
  Dias isolados: dias de serviço sem serviço no dia anterior nem no seguinte (pela escala). Período: só dias de serviço já encerrados (até 07:29 do último dia completo); o serviço em andamento e as manobras futuras não entram.
  Descanso longo (critério do relatório do painel): do fim de uma manobra (início + tempo de tabela + lancha até a Atalaia) até o início da seguinte, dentro do período escolhido e sem folga no meio. Na E2D conta só o descanso depois da B (o intervalo entre A e B fica de fora e aparece à parte, em cinza na linha da B: do fim da A ao início da B); na E12, todos os intervalos. Manobras ainda por fazer não entram.
  "E12": manobra de tarja preta, que segue a vez da E12. "Livre às": horário em que a E2D considera o prático disponível de novo, depois daquela manobra.</p>
</div>
<script>
const D = __DADOS__;
D.m = D.m.map(r => ({t: r[0], p: r[1], n: r[2], de: r[3], pa: r[4], st: r[5], lv: r[6], esc: r[7], fut: !!r[8], fim: r[9] || '', tj: D.tarjas.includes(r[1]), e: 'E2D'}));
D.e12 = D.e12.map(r => ({t: r[0], p: r[1], n: r[2], de: r[3], pa: r[4], st: '', lv: '', esc: '', fut: !!r[5], fim: r[6] || '', tj: false, e: 'E12'}));
const SERV = {}; Object.keys(D.serv || {}).forEach(p => SERV[p] = new Set(D.serv[p]));
const BLK = {}; let BMAX = 1;   // 15/12/2026: tamanho do bloco de dias de serviço seguidos de cada dia (1 = isolado), pela escala
Object.keys(D.serv || {}).forEach(q => { const v = [...new Set(D.serv[q])].sort(), m = {}; let i = 0; while (i < v.length) { let j = i; while (j + 1 < v.length && (new Date(v[j + 1] + 'T12:00:00Z') - new Date(v[j] + 'T12:00:00Z')) === 864e5) j++; for (let k = i; k <= j; k++) m[v[k]] = j - i + 1; BMAX = Math.max(BMAX, j - i + 1); i = j + 1; } BLK[q] = m; });
const madr = x => { const h = +x.t.slice(11, 13); return h < 6 || (h === 6 && +x.t.slice(14, 16) === 0); };   /* 17/12/2026: início 00h–06h00 */
const minu = t => Date.UTC(+t.slice(0, 4), +t.slice(5, 7) - 1, +t.slice(8, 10), +t.slice(11, 13), +t.slice(14, 16)) / 60000;
const hm = v => v == null ? '–' : Math.floor(v / 60) + 'h' + String(Math.round(v % 60)).padStart(2, '0');
function descansos(L, e2d, p) {   // marca em cada manobra o descanso longo antes dela (x.dl, em minutos)
  const s = SERV[p], arr = L.slice().sort((x, y) => x.t < y.t ? -1 : 1), out = [];
  arr.forEach(x => { x.dl = null; x.ab = null; });
  for (let i = 1; i < arr.length; i++) {
    const a = arr[i - 1], b = arr[i];
    if (!a.fim || !b.t) continue;
    if (e2d && a.st === 'A' && b.st === 'B') {   // 14/12/2026: intervalo entre A e B (fim da A até o início da B), sem folga no meio
      let ok = true;
      if (s) { let d = dia(a.t); const z = dia(b.t); while (d <= z) { if (!s.has(d)) { ok = false; break; } const q = new Date(d + 'T12:00:00Z'); q.setUTCDate(q.getUTCDate() + 1); d = q.toISOString().slice(0, 10); } }
      if (ok) b.ab = Math.max(0, minu(b.t) - minu(a.fim));
    }
    if (e2d && a.st !== 'B' && a.st !== '') continue; // E2D: só depois da B; manobra sem ciclo (pela vez da E12: tarja, não participante, dia pela E12) conta como na E12
    if (a.st === 'CA' || a.st === 'CB') continue;
    if (s) { let ok = true, d = dia(a.t); const z = dia(b.t);
      while (d <= z) { if (!s.has(d)) { ok = false; break; } const q = new Date(d + 'T12:00:00Z'); q.setUTCDate(q.getUTCDate() + 1); d = q.toISOString().slice(0, 10); }
      if (!ok) continue; }
    const g = minu(b.t) - minu(a.fim); b.dl = g; out.push(g);
  }
  return out;
}
const med = v => { if (!v.length) return null; const s = v.slice().sort((a, b) => a - b), k = s.length >> 1; return s.length % 2 ? s[k] : (s[k - 1] + s[k]) / 2; };
let MODO = 'E2D';
const $ = id => document.getElementById(id);
const esc = s => String(s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const dia = t => new Date(Date.UTC(+t.slice(0, 4), +t.slice(5, 7) - 1, +t.slice(8, 10), +t.slice(11, 13), +t.slice(14, 16)) - 450 * 60000).toISOString().slice(0, 10);
const br = iso => iso.slice(8, 10) + '/' + iso.slice(5, 7) + '/' + iso.slice(0, 4);
const _cf = D.corte ? (() => { const q = new Date(D.corte.slice(0, 10) + 'T12:00:00Z'); return br(q.toISOString().slice(0, 10)); })() : '';
const NDIA = {}; D.e12.forEach(x => { const dd = dia(x.t); NDIA[dd] = (NDIA[dd] || 0) + 1; });   // 15/12/2026: conta posições (um por prático, navio com 2 práticos conta 2; tarjas incluídas), como nas planilhas e estudos
const _fcN = D.corte ? dia(D.corte) : '9999', _vN = Object.keys(NDIA).filter(d => d < _fcN).map(d => NDIA[d]), NMIN = _vN.length ? Math.min(..._vN) : 0, NMAX = _vN.length ? Math.max(..._vN) : 99;
const HIB = !!(D.np && D.np.length), PDIA = {};   // 14/12/2026: híbrido — participantes de serviço no dia (escala), sem tarjas pretas
if (HIB) { const ex = new Set(D.np.concat(D.tarjas || [])); Object.entries(D.serv).forEach(([q, v]) => { if (!ex.has(q)) v.forEach(d => { PDIA[d] = (PDIA[d] || 0) + 1; }); }); }
const _vP = Object.keys(PDIA).filter(d => d < _fcN).map(d => PDIA[d]), PMIN = _vP.length ? Math.min(..._vP) : 0, PMAX = _vP.length ? Math.max(..._vP) : 99;
$('meta').innerHTML = 'Simulação desde ' + br(D.ini) + '<br>Até ' + _cf + ' 07:29 (dias fechados)';
if (D.rotulo) { $('titpag').textContent = 'E2D ' + D.rotulo.toUpperCase() + ' — PAUTA POR BIGRAMA'; document.title = 'Pauta por bigrama · ' + D.rotulo; }
$('fP').innerHTML = '<option value="">—</option>' + D.praticos.map(p => '<option>' + esc(p) + '</option>').join('');
$('fI').min = $('fF').min = D.ini; $('fI').max = $('fF').max = D.fim;
$('fI').value = D.ini; $('fF').value = D.fim;
$('fNa').min = $('fNb').min = NMIN; $('fNa').max = $('fNb').max = NMAX; $('fNa').value = NMIN; $('fNb').value = NMAX;
$('fBa').min = $('fBb').min = 1; $('fBa').max = $('fBb').max = BMAX; $('fBa').value = 1; $('fBb').value = BMAX;
if (HIB) { $('fPa').min = $('fPb').min = PMIN; $('fPa').max = $('fPb').max = PMAX; $('fPa').value = PMIN; $('fPb').value = PMAX; } else $('lblP').style.display = 'none';
try { const u = new URLSearchParams(location.search); if (u.get('p')) $('fP').value = u.get('p').toUpperCase(); if (u.get('de')) $('fI').value = u.get('de'); if (u.get('ate')) $('fF').value = u.get('ate'); if (u.get('n1')) $('fNa').value = u.get('n1'); if (u.get('n2')) $('fNb').value = u.get('n2'); if (u.get('b1')) $('fBa').value = u.get('b1'); if (u.get('b2')) $('fBb').value = u.get('b2'); if (HIB && u.get('p1')) $('fPa').value = u.get('p1'); if (HIB && u.get('p2')) $('fPb').value = u.get('p2'); } catch (e) {}
function stCell(x) {
  if (x.tj) return '<td class="st stT">E12</td>';
  if (x.st === 'A' || x.st === 'B') return '<td class="st st' + x.st + '">' + x.st + '</td>';
  if (x.st === 'CA' || x.st === 'CB') return '<td class="st stC" title="cancelada">' + x.st.slice(1) + ' canc.</td>';
  return '<td class="st">' + esc(x.st) + '</td>';
}
// 17/12/2026 (Rodrigo): variação em relação à média do grupo, entre parênteses, nas manobras e na madrugada.
// Média do grupo = soma, em cada dia de serviço fechado do prático (dentro do período e dos filtros), da média de
// manobras dos colegas de serviço naquele mesmo dia (sem tarjas pretas; no híbrido, na E2D, sem não participantes).
const CNT = {m: {}, e12: {}}, CNTM = {m: {}, e12: {}}, DUTY = {};
['m', 'e12'].forEach(k => D[k].forEach(x => { const kk = x.p + '|' + dia(x.t); CNT[k][kk] = (CNT[k][kk] || 0) + 1; if (madr(x)) CNTM[k][kk] = (CNTM[k][kk] || 0) + 1; }));
Object.entries(D.serv || {}).forEach(([q, v]) => new Set(v).forEach(d => { (DUTY[d] = DUTY[d] || []).push(q); }));
const VAR = (k, pr, ds, mad) => { const ex = new Set((D.tarjas || []).concat(k === 'm' ? (D.np || []) : [])), c = mad ? CNTM[k] : CNT[k]; let esp = 0, real = 0, n = 0;
  ds.forEach(d => { const ps = (DUTY[d] || []).filter(q => !ex.has(q)); if (!ps.length) return; let s = 0; ps.forEach(q => s += (c[q + '|' + d] || 0)); esp += s / ps.length; real += (c[pr + '|' + d] || 0); n++; });
  if (!n) return ''; const v = Math.round(real - esp); return ' <small class="var" title="Diferença para a média do grupo nos mesmos dias de serviço (dias fechados): ' + real + ' feitas, ' + esp.toFixed(1).replace('.', ',') + ' na média">(' + (v > 0 ? '+' + v : v < 0 ? '−' + (-v) : '0') + ')</small>'; };
function render() {
  const p = $('fP').value, a = $('fI').value, b = $('fF').value;
  const NP = !!p && (D.np || []).includes(p), MD = NP ? 'E12' : MODO;   // não participante do híbrido: só E12
  const amb = MD === 'AMB', so12 = MD === 'E12';
  $('th').innerHTML = '<tr><th>Hora</th>' + (amb ? '<th>Escala</th>' : '') + '<th>Navio</th><th class="col-de">De → Para</th>' + (so12 ? '' : '<th class="st">A/B</th><th class="col-lv">Livre às</th>') + '<th title="Descanso longo antes desta manobra (critério do relatório)"><span class="lg">Descanso antes</span><span class="sm">Desc.</span></th></tr>';
  const nc = 4 + (amb ? 1 : 0) + (so12 ? 0 : 2);
  if (!p) { $('avisoNP').style.display = 'none'; $('tb').innerHTML = '<tr><td colspan="' + nc + '" class="vazio">Escolha um bigrama e o período.</td></tr>'; ['cM','cD','cN','cF','cR','cB','eM','eD','eN','eF','eR','eB','dS','dI','cP','eP','cPg','ePg','cAB','cABn','cL','eL'].forEach(i => $(i).textContent = '–'); $('pNome').textContent = 'Prático'; $('tit').textContent = 'Escolha um bigrama'; return; }
  const na = $('fNa').value === '' ? NMIN : +$('fNa').value, nb = $('fNb').value === '' ? NMAX : +$('fNb').value, inteira0 = na <= NMIN && nb >= NMAX;
  const pa = !HIB || $('fPa').value === '' ? PMIN : +$('fPa').value, pb = !HIB || $('fPb').value === '' ? PMAX : +$('fPb').value, inteiraP = !HIB || (pa <= PMIN && pb >= PMAX), ba = $('fBa').value === '' ? 1 : +$('fBa').value, bb = $('fBb').value === '' ? BMAX : +$('fBb').value, inteiraB = ba <= 1 && bb >= BMAX, inteira = inteira0 && inteiraP && inteiraB;
  const txtF = (inteira0 ? '' : 'dias com ' + na + ' a ' + nb + ' manobras') + (inteiraP ? '' : (inteira0 ? '' : ' e ') + pa + ' a ' + pb + ' participantes na E2D') + (inteiraB ? '' : ((inteira0 && inteiraP) ? '' : ' e ') + (ba === bb ? (ba === 1 ? 'dias isolados' : 'blocos de ' + ba + ' dias') : 'blocos de ' + ba + ' a ' + bb + ' dias'));
  const okN = (d, pr = p) => { const n = NDIA[d] || 0, q = PDIA[d] || 0, k = (BLK[pr] || {})[d] || 0; return n >= na && n <= nb && (inteiraP || (q >= pa && q <= pb)) && (inteiraB || (k >= ba && k <= bb)); };   // 13/12/2026: filtro por manobras do porto no dia de serviço
  const selT = arr => arr.filter(x => x.p === p && dia(x.t) >= a && dia(x.t) <= b), sel = arr => selT(arr).filter(x => okN(dia(x.t)));
  const T2 = selT(D.m), T12 = selT(D.e12), L2 = sel(D.m), L12 = sel(D.e12);
  const conta = (L, ids) => { $(ids[0]).textContent = L.length; $(ids[1]).textContent = new Set(L.map(x => dia(x.t))).size;
    const mad = L.filter(madr);   /* 17/12/2026 (Rodrigo): madrugada = início 00h–06h00, acionamento até as 05h (antes < 07h) */ $(ids[2]).innerHTML = new Set(mad.map(x => dia(x.t))).size + ' dias<small class="mm">' + mad.length + ' <span class="mmL">manobras</span><span class="mmS">man.</span></small>'; $(ids[3]).textContent = L.filter(x => x.fut).length; };
  conta(L2, ['cM','cD','cN','cF']); conta(L12, ['eM','eD','eN','eF']);
  { const fc = D.corte ? dia(D.corte) : '9999', dsV = [...(SERV[p] || [])].filter(d => d >= a && d <= b && d < fc && okN(d));   // 17/12/2026: (+n) = diferença para a média do grupo
    [['m', 'cM', 'cN'], ['e12', 'eM', 'eN']].forEach(([k, iM, iN]) => { $(iM).innerHTML += VAR(k, p, dsV, false); const sm = $(iN).querySelector('small.mm'); if (sm) sm.innerHTML += VAR(k, p, dsV, true); }); }
  { const TJ = new Set((D.tarjas || []).concat(D.np || [])), noite = madr, pct = (n, t) => t ? Math.round(100 * n / t) : '–';
    const grp = arr => { const G = arr.filter(x => !TJ.has(x.p) && dia(x.t) >= a && dia(x.t) <= b && okN(dia(x.t), x.p)); return pct(G.filter(noite).length, G.length); };
    $('cP').textContent = pct(L2.filter(noite).length, L2.length); $('eP').textContent = pct(L12.filter(noite).length, L12.length);
    $('pNome').textContent = p; $('ePg').textContent = grp(D.e12); }
  // 12/12/2026: dia de serviço é o mesmo nas duas escalas — vem da escala do prático (dias fechados dentro do período)
  { const fc = D.corte ? dia(D.corte) : '9999', sv = SERV[p] || new Set(), ds = [...sv].filter(d => d >= a && d <= b && d < fc && okN(d));
    const viz = (d, k) => { const q = new Date(d + 'T12:00:00Z'); q.setUTCDate(q.getUTCDate() + k); return q.toISOString().slice(0, 10); };
    $('dS').textContent = ds.length;
    // 12/12/2026: dia isolado = dia de serviço sem serviço no dia anterior nem no seguinte (pela escala)
    $('dI').textContent = ds.filter(d => !sv.has(viz(d, -1)) && !sv.has(viz(d, 1))).length;
    // 15/12/2026: maior tempo livre no dia de serviço (07:30 às 07:30), todos os intervalos, inclusive antes da 1ª e depois da última manobra; mesma regra nos dois modelos
    const livre = rows => { const g = {}; rows.filter(x => !x.fut).forEach(x => { (g[dia(x.t)] = g[dia(x.t)] || []).push(x); });
      return ds.map(d => { const i0 = minu(d + ' 07:30'), i1 = i0 + 1440, m = (g[d] || []).slice().sort((u, v) => u.t < v.t ? -1 : 1); let cur = i0, mx = 0;
        m.forEach(x => { mx = Math.max(mx, minu(x.t) - cur); cur = Math.max(cur, x.fim ? minu(x.fim) : minu(x.t)); }); return Math.max(mx, i1 - cur); }); };
    $('cL').textContent = hm(med(livre(T2))); $('eL').textContent = hm(med(livre(T12))); }
  D.m.concat(D.e12).forEach(x => { x.dl = null; x.ab = null; });
  descansos(T2.filter(x => !x.fut && !x.tj), true, p); descansos(T12.filter(x => !x.fut), false, p);   // mede no período todo; conta só os que terminam num dia dentro da faixa
  const r2 = L2.filter(x => !x.fut && !x.tj && x.dl != null).map(x => x.dl), r12 = L12.filter(x => !x.fut && x.dl != null).map(x => x.dl);
  $('cR').textContent = hm(med(r2)); $('eR').textContent = hm(med(r12));
  { const ab = L2.filter(x => !x.fut && !x.tj && x.ab != null).map(x => x.ab); $('cAB').textContent = hm(med(ab)); $('cABn').textContent = ab.length || '–'; }
  $('cB').textContent = r2.length ? r2.filter(v => v < 300).length + ' de ' + r2.length : '–';
  $('eB').textContent = r12.length ? r12.filter(v => v < 300).length + ' de ' + r12.length : '–';
  $('avisoNP').style.display = NP ? '' : 'none'; document.querySelector('.modos').style.display = NP ? 'none' : '';
  if (NP) { $('avisoNP').textContent = p + ' é não participante da E2D híbrida: segue a vez da E12. Abaixo, só os dados da E12 real.'; ['cM','cN','cR','cB','cP','cPg','cAB','cABn','cL'].forEach(i => $(i).textContent = '–'); }
  const per = br(a) + ' a ' + br(b);
  const nomeModo = {E2D: 'E2D', E12: 'E12 real', AMB: 'E2D e E12 real'}[MD] + (NP ? ' (não participante)' : '');
  $('tit').textContent = p + ' · ' + per + (inteira ? '' : ' · ' + txtF) + ' · ' + nomeModo;
  $('cab').innerHTML = '<h2>E2D x E12 — ' + esc(p) + ' — ' + per + '</h2><div>Lista: ' + nomeModo + '. Atualizado ' + esc(D.gerado) + '. Dia de serviço: 07:30 às 07:29. Só dias de serviço fechados (até ' + _cf + ' 07:29).' + (inteira ? '' : ' Só ' + txtF + '.') + '</div>';
  const L = (MD === 'E2D' ? L2 : so12 ? L12 : L2.concat(L12)).slice().sort((x, y) => x.t < y.t ? -1 : x.t > y.t ? 1 : (x.e < y.e ? -1 : 1));
  if (!L.length) { $('tb').innerHTML = '<tr><td colspan="' + nc + '" class="vazio">Nenhuma manobra de ' + esc(p) + ' neste período.</td></tr>'; return; }
  let h = '', ult = '';
  L.forEach((x, i) => {
    const d = dia(x.t);
    if (d !== ult) { ult = d; h += '<tr class="dia"><td colspan="' + nc + '">Serviço de ' + br(d) + (NDIA[d] ? '<span class="ndia"> · ' + NDIA[d] + ' manobras no porto' + (HIB ? ' · ' + (PDIA[d] || 0) + ' na E2D' : '') + ((BLK[p] || {})[d] ? ' · ' + (BLK[p][d] === 1 ? 'dia isolado' : 'bloco de ' + BLK[p][d] + ' dias') : '') + '</span>' : '') + '</td></tr>'; }
    h += '<tr class="m' + (x.fut ? ' fut' : '') + (x.e === 'E12' ? ' e12' : '') + '" data-i="' + i + '"><td><span class="dt">' + x.t.slice(8, 10) + '/' + x.t.slice(5, 7) + ' </span>' + x.t.slice(11) + '</td>' +
         (amb ? '<td><span class="tag tag' + x.e + '">' + x.e + '</span></td>' : '') + '<td class="nav">' + esc(x.n) +
         '</td><td class="col-de">' + esc(x.de) + ' → ' + esc(x.pa) + '</td>' + (so12 ? '' : (x.e === 'E12' ? '<td class="st"></td><td class="col-lv"></td>' : stCell(x) + '<td class="col-lv">' + esc(x.lv) + '</td>')) + '<td' + (x.dl != null && x.dl < 300 ? ' class="dl-curto"' : '') + '>' + (x.dl != null ? hm(x.dl) : (x.ab != null ? '<span class="ab" title="Tempo entre o fim da A e o início desta B">A→B ' + hm(x.ab) + '</span>' : '')) + '</td></tr>';
    if (x.e === 'E2D') h += '<tr class="esc" data-e="' + i + '" style="display:none"><td colspan="' + nc + '">Escalação E2D: ' + esc(x.esc || '—') + '</td></tr>';
  });
  $('tb').innerHTML = h;
  try { history.replaceState(null, '', '?p=' + encodeURIComponent(p) + '&de=' + a + '&ate=' + b + '&ver=' + MODO + (inteira0 ? '' : '&n1=' + na + '&n2=' + nb) + (inteiraP ? '' : '&p1=' + pa + '&p2=' + pb) + (inteiraB ? '' : '&b1=' + ba + '&b2=' + bb)); } catch (e) {}
}
document.querySelectorAll('.modos button').forEach(bt => bt.addEventListener('click', () => { MODO = bt.dataset.m; document.querySelectorAll('.modos button').forEach(z => z.classList.toggle('on', z === bt)); render(); }));
try { const v = new URLSearchParams(location.search).get('ver'); if (['E2D','E12','AMB'].includes(v)) { MODO = v; document.querySelectorAll('.modos button').forEach(z => z.classList.toggle('on', z.dataset.m === v)); } } catch (e) {}
$('tb').addEventListener('click', ev => { const tr = ev.target.closest('tr.m'); if (!tr) return; const e = document.querySelector('tr[data-e="' + tr.dataset.i + '"]'); if (e) e.style.display = e.style.display === 'none' ? '' : 'none'; });
['fP', 'fI', 'fF', 'fNa', 'fNb', 'fPa', 'fPb', 'fBa', 'fBb'].forEach(i => $(i).addEventListener('change', render));
$('bImp').addEventListener('click', () => window.print());
render();
</script>
<!-- 13/12/2026: calendário próprio para De/Até. O do Android, ao tocar no mês, abre a lista de anos;
     este abre a grade dos 12 meses. Os campos seguem com o valor aaaa-mm-dd e disparam "change" como antes. -->
<style>
#calFundo { position: fixed; inset: 0; background: rgba(0,0,0,.35); display: none; align-items: center; justify-content: center; z-index: 999; }
#calFundo.on { display: flex; }
#cal { background: #fff; border-radius: 12px; box-shadow: 0 6px 24px rgba(0,0,0,.25); width: 300px; max-width: 92vw; padding: 12px; font-family: "Segoe UI", Arial, sans-serif; user-select: none; }
#cal .cab { display: flex; align-items: center; justify-content: space-between; margin-bottom: 8px; }
#cal .cab button { font: inherit; border: 0; background: none; cursor: pointer; color: #1B4F72; border-radius: 8px; }
#cal .tit { font-size: 16px; font-weight: 700; padding: 6px 10px; }
#cal button.tit:after { content: " ▾"; font-size: 12px; }
#cal .set { font-size: 22px; width: 40px; height: 36px; }
#cal .cab button:disabled { color: #ccc; cursor: default; }
#cal .g { display: grid; gap: 2px; }
#cal .g7 { grid-template-columns: repeat(7, 1fr); }
#cal .g3 { grid-template-columns: repeat(3, 1fr); gap: 8px; }
#cal .sem { text-align: center; font-size: 11px; color: #888; padding: 4px 0; }
#cal .g button { font: inherit; font-size: 14px; border: 0; background: none; cursor: pointer; border-radius: 50%; aspect-ratio: 1; color: #1a1a1a; }
#cal .g3 button { aspect-ratio: auto; border-radius: 18px; padding: 12px 0; font-size: 15px; }
#cal .g button:disabled { color: #ccc; cursor: default; }
#cal .g button.hoje { box-shadow: inset 0 0 0 1px #2E86C1; }
#cal .g button.sel { background: #2E86C1; color: #fff; }
#cal .rod { display: flex; justify-content: flex-end; margin-top: 8px; }
#cal .rod button { font: inherit; border: 0; background: none; color: #2E86C1; font-weight: 600; padding: 8px 12px; cursor: pointer; }
@media print { #calFundo { display: none !important; } }
</style>
<div id="calFundo"><div id="cal"></div></div>
<script>
(function () {
  const MES = ['janeiro','fevereiro','março','abril','maio','junho','julho','agosto','setembro','outubro','novembro','dezembro'];
  const fundo = document.getElementById('calFundo'), cal = document.getElementById('cal');
  const iso = (a, m, d) => a + '-' + String(m + 1).padStart(2, '0') + '-' + String(d).padStart(2, '0');
  let campo = null, ano = 0, mes = 0, modo = 'dias';

  function abrir(inp) {
    campo = inp;
    const v = inp.value || inp.max || new Date().toISOString().slice(0, 10);
    ano = +v.slice(0, 4); mes = +v.slice(5, 7) - 1; modo = 'dias';
    desenhar(); fundo.classList.add('on');
  }
  function fechar() { fundo.classList.remove('on'); campo = null; }
  function escolher(v) {
    campo.value = v; const c = campo; fechar();
    c.dispatchEvent(new Event('change', { bubbles: true }));
  }

  function desenhar() {
    const min = campo.min || '0000-00-00', max = campo.max || '9999-99-99';
    const mMin = min.slice(0, 7), mMax = max.slice(0, 7), mm = a => a + '-' + String(mes + 1).padStart(2, '0');
    let h = '<div class="cab">';
    if (modo === 'dias') {
      const ant = mes === 0 ? (ano - 1) + '-12' : ano + '-' + String(mes).padStart(2, '0');
      const prox = mes === 11 ? (ano + 1) + '-01' : ano + '-' + String(mes + 2).padStart(2, '0');
      h += '<button class="set" data-a="ma"' + (ant < mMin ? ' disabled' : '') + '>‹</button>'
         + '<button class="tit" data-a="meses">' + MES[mes] + ' de ' + ano + '</button>'
         + '<button class="set" data-a="mp"' + (prox > mMax ? ' disabled' : '') + '>›</button></div>'
         + '<div class="g g7">' + ['D','S','T','Q','Q','S','S'].map(s => '<div class="sem">' + s + '</div>').join('');
      const pri = new Date(ano, mes, 1).getDay(), n = new Date(ano, mes + 1, 0).getDate();
      const hoje = new Date(), hISO = iso(hoje.getFullYear(), hoje.getMonth(), hoje.getDate());
      for (let i = 0; i < pri; i++) h += '<div></div>';
      for (let d = 1; d <= n; d++) {
        const v = iso(ano, mes, d), cls = (v === campo.value ? 'sel ' : '') + (v === hISO ? 'hoje' : '');
        h += '<button data-d="' + v + '" class="' + cls + '"' + (v < min || v > max ? ' disabled' : '') + '>' + d + '</button>';
      }
      h += '</div>';
    } else {
      h += '<button class="set" data-a="aa"' + ((ano - 1) + '-12' < mMin ? ' disabled' : '') + '>‹</button>'
         + '<span class="tit" style="font-weight:700">' + ano + '</span>'
         + '<button class="set" data-a="ap"' + ((ano + 1) + '-01' > mMax ? ' disabled' : '') + '>›</button></div><div class="g g3">';
      for (let m = 0; m < 12; m++) {
        const k = ano + '-' + String(m + 1).padStart(2, '0');
        h += '<button data-m="' + m + '" class="' + (m === mes ? 'sel' : '') + '"' + (k < mMin || k > mMax ? ' disabled' : '') + '>' + MES[m].slice(0, 3) + '</button>';
      }
      h += '</div>';
    }
    h += '<div class="rod"><button data-a="fechar">Cancelar</button></div>';
    cal.innerHTML = h;
  }

  cal.addEventListener('click', ev => {
    const b = ev.target.closest('button'); if (!b || b.disabled) return;
    const a = b.dataset.a;
    if (b.dataset.d) return escolher(b.dataset.d);
    if (b.dataset.m) { mes = +b.dataset.m; modo = 'dias'; }
    else if (a === 'meses') modo = 'meses';
    else if (a === 'ma') { if (--mes < 0) { mes = 11; ano--; } }
    else if (a === 'mp') { if (++mes > 11) { mes = 0; ano++; } }
    else if (a === 'aa') ano--;
    else if (a === 'ap') ano++;
    else if (a === 'fechar') return fechar();
    desenhar();
  });
  fundo.addEventListener('click', ev => { if (ev.target === fundo) fechar(); });
  document.addEventListener('keydown', ev => { if (ev.key === 'Escape' && campo) fechar(); });

  ['fI', 'fF'].forEach(id => {
    const inp = document.getElementById(id); if (!inp) return;
    inp.readOnly = true;            // impede o calendário nativo
    inp.addEventListener('click', ev => { ev.preventDefault(); inp.blur(); abrir(inp); });
    inp.addEventListener('keydown', ev => { if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); abrir(inp); } });
  });
})();
</script>
</body>
</html>
"""
SAIDA.write_text(PAGINA.replace('__DADOS__', js), encoding='utf-8')
print(f'[pauta bigrama] {len(linhas)} manobras, {len(praticos)} bigramas -> {SAIDA.name}')
