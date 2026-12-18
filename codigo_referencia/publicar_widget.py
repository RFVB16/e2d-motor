# publicar_widget.py  (15/12/2026)
# Monta o JSON do widget de celular "Vez E12": para cada pratico da escala, a posicao na vez da E12
# agora e a proxima manobra prevista (ou ja escalada no SPPilots). So LE o que o gerar_2026.py ja gravou
# (motor_e2d\_pauta_live.xlsx, _especiais_live.xlsx, _e12_vez.pkl, _turnos_live.pkl) e o pauta_rt.csv.
# Nao muda nenhum painel nem a simulacao. Se der erro, so registra em ao_vivo\widget_e12.log e sai.
# Saida: ao_vivo\widget_e12.json e uma copia em %USERPROFILE%\ep-santos-publico\widget_e12.json
# (o atualizar.bat publica junto com o painel: https://rfvb16.github.io/ep-santos/widget_e12.json)
import json, os, pickle, shutil, sys, time, datetime as dt, traceback
from pathlib import Path

D = Path(__file__).resolve().parent
M = D / 'motor_e2d'
OUT = D / 'ao_vivo' / 'widget_e12.json'
LOG = D / 'ao_vivo' / 'widget_e12.log'
PUB = Path(os.environ.get('USERPROFILE', str(Path.home()))) / 'ep-santos-publico'
ESP = {'JA', 'SI', 'CH'}
N_PROX = 30          # navios futuros publicados (a fila)


def ms(t):
    return int(time.mktime(t.to_pydatetime().timetuple()) * 1000)


def dia_op(t):
    return (t - dt.timedelta(hours=7, minutes=30)).date()


def main():
    import pandas as pd
    sys.path.insert(0, str(D))
    import vez_e12
    agora = pd.Timestamp(dt.datetime.now().replace(second=0, microsecond=0))

    pa = pd.read_excel(M / '_pauta_live.xlsx', dtype=str).fillna('')
    pr = pd.read_excel(M / '_especiais_live.xlsx', dtype=str).fillna('')
    if len(pa) != len(pr):
        raise RuntimeError(f'pauta ({len(pa)}) e previsao ({len(pr)}) com tamanhos diferentes')
    pa['DT'] = pd.to_datetime(pa.Data + ' ' + pa.Hora, dayfirst=True, errors='coerce')
    pa['Pr'] = pr.Pratico.str.strip().str.upper()
    pa['Vessel'] = pa.Vessel.str.strip()

    real = set()
    realn = {}        # (DT, navio) -> praticos escalados no SPPilots
    try:
        rt = pd.read_csv(D / 'pauta_rt.csv', dtype=str).fillna('')
        for d_, v_, p_ in zip(pd.to_datetime(rt['datetime'], errors='coerce'), rt.Vessel, rt.Pratico):
            if p_.strip() and pd.notna(d_):
                real.add((d_, v_.strip()))
                realn.setdefault((d_, v_.strip()), []).append(p_.strip().upper())
    except Exception:
        pass

    fut = pa[(pa.DT >= agora) & (pa.Pr != '')].reset_index(drop=True)

    # fila: proximos navios (navio de 2 praticos = 1 item com 2 nomes)
    navios = []
    for (d_, v_), g in fut.groupby(['DT', 'Vessel'], sort=False):
        navios.append({'ms': ms(d_), 'hora': d_.strftime('%H:%M'), 'data': d_.strftime('%d/%m'), 'navio': v_,
                       'de': g.From.iat[0], 'para': g.To.iat[0], 'pr': list(g.Pr), 'real': (d_, v_) in real})
    # estado da vez da E12 agora: ultimo navio ja iniciado no mesmo dia operacional
    vez = pickle.load(open(M / '_e12_vez.pkl', 'rb'))
    hoje = dia_op(agora)
    # 17/12/2026: conta tambem os navios futuros ja escalados no SPPilots (a vez ja andou com eles), ate o
    # primeiro navio futuro ainda so previsto. Antes so contava navio ja iniciado: as 09:40 de 17/12 o GO (10:00),
    # o AR e o HI (10:30) ja escalados nao contavam e o VB aparecia em 1o em vez de 5o.
    k_ag = None
    for k in sorted(k for k in vez if dia_op(k[0]) == hoje):
        if k[0] <= agora or (k[0], k[1]) in real:
            k_ag = k
        else:
            break
    estado = vez[k_ag] if k_ag else None

    turnos = pickle.load(open(M / '_turnos_live.pkl', 'rb'))
    t_ag = next((t for t in turnos if t['dt_ini'] <= agora < t['dt_fim']), None)
    lista_hoje = (t_ag['dia1'] if agora < t_ag['dt_d2'] else t_ag['dia2']) if t_ag else []
    rot_hoje = ('D1' if agora < t_ag['dt_d2'] else 'D2') if t_ag else ''

    # 17/12/2026 (Rodrigo): o widget segue a E12 pura, sem a simulacao da E2D: a pauta, quem trabalha no
    # turno (escala grafica: dia1 no D1, dia2 no D2) e a seta do D1 = o primeiro da escala que manobra depois
    # do inicio do turno (07:30; o navio das 07:30 ainda e do turno anterior). Cada pratico da escala que
    # manobra (ja manobrou ou ja escalado no SPPilots) anda a seta 1 casa, troca incluida (quem manobra no
    # lugar do outro gasta a vez do outro). O D2 segue a sequencia do D1. Navio sem pratico: o N-esimo
    # lugar livre da pauta e do N-esimo da vez (navio de 2 praticos = 2 lugares).
    e12_pos, e12_nav = {}, None
    if t_ag:
        ini, d2, fim = t_ag['dt_ini'], t_ag['dt_d2'], t_ag['dt_fim']
        lst = lambda d: t_ag['dia1'] if d < d2 else t_ag['dia2']
        tur = pa[(pa.DT > ini) & (pa.DT < fim) & (pa.Pr != '')]
        ships = [(d_, v_, g) for (d_, v_), g in tur.groupby(['DT', 'Vessel'], sort=False)]
        feito = lambda d_, v_: d_ <= agora or (d_, v_) in real
        seta = None
        for d_, v_, g in ships:
            if not feito(d_, v_):
                continue
            ps = [x for x in (realn.get((d_, v_)) or list(g.Pr)) if x in lst(d_)]
            if not ps:
                continue
            if seta is None:
                seta = lst(d_).index(ps[0])
            seta += len(ps)
        if seta is not None:
            for k_, s in enumerate(lista_hoje):
                if s:
                    e12_pos[s] = (k_ - seta) % 12 + 1
            q, e12_nav = seta, []
            for d_, v_, g in ships:
                if d_ < agora:
                    continue
                if feito(d_, v_):
                    nm = realn.get((d_, v_)) or list(g.Pr)
                else:
                    L2, nm = lst(d_), []
                    for _ in range(len(g)):
                        for _v in range(12):
                            if L2[q % 12]:
                                break
                            q += 1
                        nm.append(L2[q % 12]); q += 1
                e12_nav.append({'ms': ms(d_), 'hora': d_.strftime('%H:%M'), 'data': d_.strftime('%d/%m'), 'navio': v_,
                                'de': g.From.iat[0], 'para': g.To.iat[0], 'pr': nm, 'real': feito(d_, v_)})
    if e12_nav is not None:
        navios = e12_nav

    siglas = set(fut.Pr) | {x for t in turnos for x in t['dia1'] + t['dia2'] if x}
    siglas = {s for s in siglas if s and s not in ESP}
    out = {}
    for s in sorted(siglas):
        r = {'hoje': rot_hoje if s in lista_hoje else None, 'pos': None, 'prox': None, 'turno': None}
        if s in lista_hoje:
            if e12_pos:
                r['pos'] = e12_pos.get(s)
            elif estado:
                r['pos'] = vez_e12.numero(estado, s)
            if r['pos'] is None:      # sem navio ainda no dia: posicao na lista do dia
                r['pos'] = lista_hoje.index(s) + 1
        i = fut.index[fut.Pr == s]
        if e12_nav is not None:       # E12 pura: proxima manobra pela vez (escalada ou o lugar livre dele)
            i = []
            n_ = next(((a, n) for a, n in enumerate(e12_nav) if s in n['pr']), None)
            if n_:
                a, n = n_
                r['prox'] = {k: n[k] for k in ('ms', 'hora', 'data', 'navio', 'de', 'para', 'real')}
                r['prox']['antes'] = a
        if len(i):
            x = fut.loc[i[0]]
            antes = fut.iloc[:i[0]].groupby(['DT', 'Vessel'], sort=False).ngroups
            r['prox'] = {'ms': ms(x.DT), 'hora': x.DT.strftime('%H:%M'), 'data': x.DT.strftime('%d/%m'),
                         'navio': x.Vessel, 'de': x.From, 'para': x.To, 'real': (x.DT, x.Vessel) in real,
                         'antes': int(antes)}
        # proximo turno (quando nao esta de servico agora)
        if not r['hoje']:
            nx = next(((t['dt_ini'], 'D1') if s in t['dia1'] else (t['dt_d2'], 'D2')
                       for t in turnos if t['dt_ini'] > agora and (s in t['dia1'] or s in t['dia2'])), None)
            est = False
            if nx is None:            # alem da escala carregada: ultimo turno + 12 dias (sem contar trocas)
                ult = [t for t in turnos if s in t['dia1'] or s in t['dia2']]
                if ult:
                    t = ult[-1]; base = t['dt_ini'] if s in t['dia1'] else t['dt_d2']
                    while base <= agora:
                        base += pd.Timedelta(days=12)
                    nx = (base, 'D1' if s in t['dia1'] else 'D2'); est = True
            if nx:
                r['turno'] = {'ms': ms(nx[0]), 'rotulo': nx[1], 'data': nx[0].strftime('%d/%m'),
                              'semana': ['seg', 'ter', 'qua', 'qui', 'sex', 'sab', 'dom'][nx[0].weekday()],
                              'estimado': est}
        out[s] = r

    js = {'versao': 1, 'gerado_ms': ms(agora), 'gerado': agora.strftime('%d/%m %H:%M'),
          'proximos': navios[:N_PROX], 'praticos': out}
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(js, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    if PUB.exists():
        shutil.copy2(OUT, PUB / 'widget_e12.json')
    LOG.write_text(f'{agora:%Y-%m-%d %H:%M} ok: {len(out)} praticos, {len(navios)} navios futuros\n', encoding='utf-8')


if __name__ == '__main__':
    try:
        main()
    except Exception:
        try:
            LOG.write_text(f'{dt.datetime.now():%Y-%m-%d %H:%M} ERRO\n' + traceback.format_exc(), encoding='utf-8')
        except Exception:
            pass
    sys.exit(0)
