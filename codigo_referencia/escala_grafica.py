"""
escala_grafica.py — Lê a escala gráfica (escalas anuais) do SPPilots e diz quem está
realmente de serviço em cada dia (D1/D2), slot a slot.

Regras de leitura (validadas com o Rodrigo, out/2026):
  - 6 blocos de 12 colunas; bloco = grupo. Bloco do D1 = ((dias desde 01/01)/2 + 2) mod 6.
  - Linha do D1/D2 = dono do slot. Dono riscado (\\) = não trabalha.
  - Substitutos: acima da linha do D1 (para o D1) e abaixo da linha do D2 (para o D2),
    empilhados. Quem trabalha = o primeiro NÃO riscado, do dono para fora.

Depende só de numpy e Pillow (sem OCR externo): as siglas são reconhecidas por
comparação com o banco de modelos 'escala_grafica_modelos.npz'.
"""
import numpy as np, calendar, datetime as dt, json, re, base64, io
from pathlib import Path
from PIL import Image

D0 = dt.date(2026, 1, 1)

# ── grade ────────────────────────────────────────────────────────────────────
def _grp(v):
    out = []
    for x in v:
        if out and x - out[-1][-1] <= 2: out[-1].append(x)
        else: out.append([x])
    return [int(round(np.mean(o))) for o in out]

def _longest_run(v, lo, hi):
    best = []; cur = [v[0]]
    for a, b in zip(v, v[1:]):
        if lo <= b - a <= hi: cur.append(b)
        else:
            if len(cur) > len(best): best = cur
            cur = [b]
    return cur if len(cur) > len(best) else best

def _cols(xs):
    w = np.diff(xs)
    k = next((i for i in range(60, len(w)) if w[i] <= 19), None)
    if k is None: k = len(xs) - 1
    left = k - 72
    assert left >= 0, 'grade: colunas não encontradas'
    return xs[left:k + 1]

def carregar(img, ano, mes):
    """img: caminho ou bytes do JPEG. Devolve (rgb, xs[73], ys[nd+1], nd)."""
    im = Image.open(io.BytesIO(img) if isinstance(img, (bytes, bytearray)) else img).convert('RGB')
    rgb = np.asarray(im).astype(np.int16)
    g = np.asarray(im.convert('L')).astype(np.int16)
    H, W = g.shape
    dark = (g < 100)
    cs = dark.sum(0); rs = dark.sum(1)
    vx = _grp([x for x in range(W) if cs[x] > H * 0.45])
    hy = _grp([y for y in range(H) if rs[y] > W * 0.5])
    xs = _cols(_longest_run(vx, 17, 32))
    nd = calendar.monthrange(ano, mes)[1]
    sep = [x for x in vx if xs[-1] + 10 <= x <= xs[-1] + 26]
    if sep:
        sx = sep[0]; d = []
        for a, b in zip(hy, hy[1:]):
            if 22 <= b - a <= 31 and dark[a + 3:b - 2, sx - 1:sx + 2].max(1).mean() > 0.9: d.append(a)
        y0 = d[0]
    else:
        y0 = next(hy[i + 1] for i in range(len(hy) - 2) if 17 <= hy[i + 1] - hy[i] <= 24 and 24 <= hy[i + 2] - hy[i + 1] <= 30)
    best = None
    for s in np.arange(24, 31, 0.05):
        sc = sum(any(abs(h - (y0 + k * s)) <= 2 for h in hy) for k in range(nd + 1))
        if best is None or sc > best[0]: best = (sc, s)
    # linhas extras abaixo do último dia (substitutos do D2 do fim do mês), até 8, dentro da imagem (31/10/2026)
    ys = [y0 + k * best[1] for k in range(nd + 1)]
    # linhas extras abaixo do último dia (substitutos do D2 do fim do mês): só existem as bordas das células
    # preenchidas, então cada linha é ajustada à borda real mais próxima (±4 px) (31/10/2026)
    fr = dark[:, int(xs[0]):int(xs[-1])].mean(1)
    for k in range(8):
        yy = ys[-1] + best[1]
        if yy >= H - 3: break
        lo, hi = int(yy) - 4, min(H - 1, int(yy) + 5)
        j = lo + int(np.argmax(fr[lo:hi]))
        ys.append(float(j) if fr[j] > 0.02 else yy)
    return rgb, xs, ys, nd

# ── célula ───────────────────────────────────────────────────────────────────
def _crop(rgb, x0, x1, y0, y1):
    return rgb[int(round(y0)) + 2:int(round(y1)) - 1, int(x0) + 2:int(x1) - 1]

def _textmask(c):
    r, g_, b = c[..., 0], c[..., 1], c[..., 2]
    gray = (0.299 * r + 0.587 * g_ + 0.114 * b)
    return (gray < 105) | ((r > 110) & (g_ < 90) & (b < 90))   # preto ou vermelho

def riscado(c):
    """Traço diagonal do canto superior esquerdo ao inferior direito (cantos fora do texto)."""
    h, w = c.shape[:2]
    if h < 8 or w < 8: return False
    gray = 0.299 * c[..., 0] + 0.587 * c[..., 1] + 0.114 * c[..., 2]
    bg = np.median(gray)
    m = (bg - gray) > 55
    def seg(ts):
        n = 0
        for t in ts:
            x = int(round(t * (w - 1))); y = int(round(t * (h - 1)))
            n += m[max(0, y - 2):y + 3, max(0, x - 2):x + 3].any()
        return n / len(ts)
    sup = seg(np.linspace(0.03, 0.24, 9)); inf = seg(np.linspace(0.76, 0.97, 9))
    # o traço às vezes não chega ao canto inferior (célula mais larga): o canto superior basta
    return (sup + inf) / 2 >= 0.75 or sup >= 0.99

def tem_texto(c):
    m = _textmask(c); h, w = m.shape
    core = m[int(h * .2):int(h * .85), int(w * .12):int(w * .88)]
    return core.mean() > 0.06

def vetor(c):
    """Sigla normalizada (sem o risco diagonal) -> vetor 16x32."""
    m = _textmask(c).astype(np.uint8); h, w = m.shape
    yy, xx = np.mgrid[0:h, 0:w]
    diag = np.abs(yy / max(h - 1, 1) - xx / max(w - 1, 1)) < 0.09
    m[diag] = 0
    m[:2, :] = 0; m[-2:, :] = 0; m[:, :2] = 0; m[:, -2:] = 0
    # remove pixels isolados
    nb = sum(np.roll(np.roll(m, i, 0), j, 1) for i in (-1, 0, 1) for j in (-1, 0, 1))
    m = ((m == 1) & (nb >= 3)).astype(np.uint8)
    ys_, xs_ = np.nonzero(m)
    if len(ys_) < 8: return None
    s = m[ys_.min():ys_.max() + 1, xs_.min():xs_.max() + 1] * 255
    v = np.asarray(Image.fromarray(s.astype(np.uint8)).resize((32, 16), Image.BILINEAR)).astype(np.float32).ravel()
    v -= v.mean(); n = np.linalg.norm(v)
    return v / n if n > 0 else None

class Banco:
    def __init__(self, path, extra=None):
        z = np.load(path, allow_pickle=False)
        self.V = z['V'].astype(np.float32); self.L = z['L']
        if extra is not None and Path(extra).exists():
            try:
                e = np.load(extra, allow_pickle=False)
                self.V = np.vstack([self.V, e['V'].astype(np.float32)]); self.L = np.concatenate([self.L, e['L']])
            except Exception:
                pass
    def ler(self, c):
        v = vetor(c)
        if v is None: return None, 0.0
        s = self.V @ v; i = int(np.argmax(s))
        return str(self.L[i]), float(s[i])

# ── leitura de um dia ────────────────────────────────────────────────────────
def bloco_do_d1(d1):
    return ((d1 - D0).days // 2 + 2) % 6

def _celula(imgs, data, c, base=None):
    """Célula do dia 'data' na coluna c. Com base (dia de referência), um dia depois do fim do mês de 'base'
    é lido nas linhas extras abaixo do último dia da MESMA imagem (é ali que ficam os substitutos do D2)."""
    if base is not None and (data.year, data.month) != (base.year, base.month) and data > base:
        g = imgs.get((base.year, base.month))
        if g is not None:
            rgb, xs, ys, nd = g; r = nd - 1 + (data - dt.date(base.year, base.month, nd)).days
            if r + 1 < len(ys):
                return _crop(rgb, xs[c], xs[c + 1], ys[r], ys[r + 1])
            return None
    g = imgs.get((data.year, data.month))
    if g is None: return None
    rgb, xs, ys, nd = g; r = data.day - 1
    if r + 1 >= len(ys): return None
    return _crop(rgb, xs[c], xs[c + 1], ys[r], ys[r + 1])

def pilhas(imgs, dia, d1):
    """Por slot: [dono, substitutos...] — acima do D1 / abaixo do D2 (atravessa a virada do mês)."""
    b = bloco_do_d1(d1); sent = -1 if dia == d1 else 1; out = []
    for p in range(12):
        c = b * 12 + p; seq = [_celula(imgs, dia, c)]
        for k in range(1, 8):
            cc = _celula(imgs, dia + dt.timedelta(days=sent * k), c, base=dia)
            if cc is None or not tem_texto(cc): break
            seq.append(cc)
        out.append([x for x in seq if x is not None])
    return out

def quem_trabalha(seq, banco, reais=None):
    """Quem trabalha no slot: o primeiro NÃO riscado, do dono para fora. Se há mais de um não riscado na pilha
    (o operador às vezes não risca o substituto anterior: 30-31/10/2026, FS/ -> GU -> AB, trabalhou o AB),
    vale o que já manobrou de fato no turno (reais = práticos com manobra real nos dias do turno); sem essa
    informação, o primeiro. Devolve (sigla, semelhança) ou (None, 0)."""
    cand = [banco.ler(c) for c in seq if tem_texto(c) and not riscado(c)]
    cand = [x for x in cand if x[0]]
    if not cand: return None, 0.0
    if len(cand) > 1 and reais:
        ok = [x for x in cand if x[0] in reais]
        if ok: return ok[0]
    # 24/11/2026: sem manobra que desempate, vale o ÚLTIMO não riscado (o substituto mais recente, escrito embaixo).
    # Casos conhecidos: 30/10 GU -> AB (trabalhou AB), 23/11 GA -> CF (trabalhou CF); 14/10 CF -> SN (trabalhou CF).
    # A pilha ambígua também vai para o alerta do painel (dados/escala_grafica/ambiguas.json).
    return cand[-1]

AMBIGUAS = []   # pilhas com 2+ não riscados sem manobra que desempate (preenchida por escala_do_turno)
CONF = {}       # 30/11/2026: semelhança da leitura de cada vaga, por dia (vai para inputs/escala_grafica_conf.json)

def escala_do_turno(imgs, d1, banco, reais=None):
    """{D1: [12 siglas], D2: [12 siglas]}. Slot sem leitura num dia usa o do outro dia do turno.
    reais: {data: práticos com manobra real naquele dia operacional} (desempata pilhas com 2+ não riscados)."""
    d2 = d1 + dt.timedelta(days=1)
    rt = set().union(*[(reais or {}).get(d, set()) for d in (d1, d2)])
    p1, p2 = pilhas(imgs, d1, d1), pilhas(imgs, d2, d1)
    r1 = [quem_trabalha(s, banco, rt) for s in p1]
    r2 = [quem_trabalha(s, banco, rt) for s in p2]
    for _dia, _pp in ((d1, p1), (d2, p2)):
        for _i, _s in enumerate(_pp):
            _c = [banco.ler(c)[0] for c in _s if tem_texto(c) and not riscado(c)]
            _c = [x for x in _c if x]
            if len(_c) > 1 and not [x for x in _c if x in rt]:
                AMBIGUAS.append({'dia': _dia.isoformat(), 'vaga': _i + 1, 'nomes': _c, 'usado': _c[-1]})
    w1 = [a[0] if a[0] else b[0] for a, b in zip(r1, r2)]
    w2 = [b[0] if b[0] else a[0] for a, b in zip(r1, r2)]
    CONF[d1] = [round(float(a[1] if a[0] else b[1]), 3) for a, b in zip(r1, r2)]
    CONF[d2] = [round(float(b[1] if b[0] else a[1]), 3) for a, b in zip(r1, r2)]
    sim = min([x[1] for x in r1 + r2 if x[0]] or [0])
    return {d1: w1, d2: w2}, sim

# ── download ────────────────────────────────────────────────────────────────
URL = 'https://sts.sppilots.com.br/sources/escala/escalas_anuais.asp'
def baixar(session, ano, mes):
    pad = r'data:image/[a-zA-Z]+;base64,([A-Za-z0-9+/=\s]+)'
    for dados in ({'mes': str(mes), 'ano': str(ano)}, {'mes': f'{mes:02d}', 'ano': str(ano)}):
        r = session.post(URL, data=dados, timeout=60)
        m = re.search(pad, r.text)
        if m: return base64.b64decode(re.sub(r'\s+', '', m.group(1)))
    r = session.get(URL, params={'mes': str(mes), 'ano': str(ano)}, timeout=60)
    m = re.search(pad, r.text)
    if m: return base64.b64decode(re.sub(r'\s+', '', m.group(1)))
    raise RuntimeError('imagem não encontrada na resposta do SPPilots')

def _dias_d1(ano, mes):
    nd = calendar.monthrange(ano, mes)[1]
    return [dt.date(ano, mes, d) for d in range(1, nd + 1) if (dt.date(ano, mes, d) - D0).days % 2 == 0]

def _reais(pasta):
    """{dia operacional: práticos com manobra real} do historico_2026.csv (para desempatar pilhas)."""
    try:
        import csv
        out = {}
        with open(Path(pasta) / 'historico_2026.csv', encoding='utf-8-sig') as f:
            for r in csv.DictReader(f):
                p = (r.get('Pratico') or '').strip()
                if not p: continue
                t = dt.datetime.fromisoformat(str(r['datetime']).strip()[:19])
                d = (t - dt.timedelta(hours=7, minutes=30)).date()
                out.setdefault(d, set()).update(x.strip() for x in p.split('/') if x.strip())
        return out
    except Exception:
        return {}

def atualizar(senha, pasta, max_idade_min=50, hoje=None):
    """Baixa a escala gráfica do mês (e do vizinho perto da virada), lê quem trabalha em
    cada D1/D2 e grava inputs/escala_grafica.json. Usa a senha só para o login (não grava)."""
    import time
    pasta = Path(pasta); hoje = hoje or dt.date.today()
    cache = pasta / 'dados' / 'escala_grafica'; cache.mkdir(parents=True, exist_ok=True)
    meses = {(hoje.year, hoje.month)}
    ant = hoje.replace(day=1) - dt.timedelta(days=1); prox = (hoje.replace(day=28) + dt.timedelta(days=5)).replace(day=1)
    if hoje.day <= 8: meses.add((ant.year, ant.month))
    if hoje.day >= 22: meses.add((prox.year, prox.month))
    if dt.time(5, 30) <= dt.datetime.now().time() < dt.time(7, 30):
        max_idade_min = min(max_idade_min, 15)   # perto da virada: imagem com no máximo 15 min (24/11/2026)
    sess = None; imgs = {}
    for (a, m) in sorted(meses):
        f = cache / f'{a}-{m:02d}.jpg'
        if not f.exists() or (time.time() - f.stat().st_mtime) / 60 > max_idade_min:
            try:
                if sess is None:
                    from raspar_historico import fazer_login, BASE_URL
                    sess = fazer_login(senha); sess.get(f'{BASE_URL}/default.asp?ctx=OPR', timeout=30)
                f.write_bytes(baixar(sess, a, m))
                print(f'[Escala gráfica] {m:02d}/{a} baixada')
            except Exception as e:
                print(f'[Escala gráfica] ERRO ao baixar {m:02d}/{a}: {e}')
        if f.exists():
            try: imgs[(a, m)] = carregar(str(f), a, m)
            except Exception as e: print(f'[Escala gráfica] ERRO ao ler {f.name}: {e}')
    if not imgs: return None
    extra = pasta / 'dados' / 'escala_grafica_aprendido.npz'
    try:
        aprender(imgs, Banco(Path(__file__).parent / 'escala_grafica_modelos.npz', extra), pasta, extra, hoje)
    except Exception as e:
        print(f'[Escala gráfica] aprendizado não feito: {e}')
    banco = Banco(Path(__file__).parent / 'escala_grafica_modelos.npz', extra)
    reais = _reais(pasta)
    saida = pasta / 'inputs' / 'escala_grafica.json'
    res = json.loads(saida.read_text(encoding='utf-8')) if saida.exists() else {}
    AMBIGUAS.clear(); CONF.clear()
    for (a, m) in imgs:
        for d1 in _dias_d1(a, m):
            try:
                E, sim = escala_do_turno(imgs, d1, banco, reais)
            except Exception as e:
                print(f'[Escala gráfica] ERRO no turno {d1}: {e}'); continue
            for d, w in E.items():
                if (d.year, d.month) in imgs: res[d.isoformat()] = w
    _ant = json.loads(saida.read_text(encoding='utf-8')) if saida.exists() else {}
    try:   # 30/11/2026: semelhança por vaga (o gerar_2026.py põe quem manobrou fora da escala na vaga de leitura menos confiável)
        _cf = pasta / 'inputs' / 'escala_grafica_conf.json'
        _cfd = json.loads(_cf.read_text(encoding='utf-8')) if _cf.exists() else {}
        for _d, _v in CONF.items():
            if (_d.year, _d.month) in imgs: _cfd[_d.isoformat()] = _v
        _cf.write_text(json.dumps(_cfd, ensure_ascii=False), encoding='utf-8')
    except Exception as e:
        print(f'[Escala gráfica] semelhança por vaga não gravada: {e}')
    saida.write_text(json.dumps(res, ensure_ascii=False, indent=0), encoding='utf-8')
    # 24/11/2026: registro de cada leitura (ontem, hoje, amanhã) e cópia da imagem quando a leitura muda,
    # para poder conferir depois o que o painel leu (caso de 23/11/2026: GA x CF na vaga 1).
    try:
        import shutil
        agora = dt.datetime.now()
        dias_v = [(hoje + dt.timedelta(days=k)).isoformat() for k in (-1, 0, 1)]
        log = cache / 'leituras.csv'
        novo = not log.exists()
        with open(log, 'a', encoding='utf-8') as f:
            if novo: f.write('lido_em,dia,' + ','.join(f'P{i}' for i in range(1, 13)) + '\n')
            for d in dias_v:
                if d in res: f.write(f'{agora:%Y-%m-%d %H:%M},{d},' + ','.join(x or '' for x in res[d]) + '\n')
        mud = [d for d in dias_v if res.get(d) != _ant.get(d)]
        if mud:
            hist = cache / 'historico'; hist.mkdir(exist_ok=True)
            for (a, m) in imgs:
                f = cache / f'{a}-{m:02d}.jpg'
                if f.exists(): shutil.copy2(f, hist / f'{a}-{m:02d}_lida_{agora:%Y%m%d-%H%M}.jpg')
            print(f'[Escala gráfica] leitura mudou em {", ".join(mud)}: imagem guardada em dados/escala_grafica/historico')
        for f in (cache / 'historico').glob('*.jpg') if (cache / 'historico').exists() else []:
            if (time.time() - f.stat().st_mtime) > 15 * 86400: f.unlink()
        amb = [x for x in AMBIGUAS if (hoje - dt.timedelta(days=1)).isoformat() <= x['dia'] <= (hoje + dt.timedelta(days=1)).isoformat()]
        (cache / 'ambiguas.json').write_text(json.dumps(amb, ensure_ascii=False), encoding='utf-8')
    except Exception as e:
        print(f'[Escala gráfica] registro da leitura não gravado: {e}')
    for d in (hoje, hoje + dt.timedelta(days=1)):
        print(f'[Escala gráfica] {d:%d/%m}: {" ".join(x or "??" for x in res.get(d.isoformat(), []))}')
    return res


def aprender(imgs, banco, pasta, extra, hoje):
    """Confere os dias já trabalhados com o histórico real (historico_2026.csv) e guarda as siglas
    confirmadas como novos modelos (melhora a leitura de estilos novos, ex.: células rosa)."""
    import pandas as pd
    hist = Path(pasta) / 'historico_2026.csv'
    if not hist.exists(): return
    h = pd.read_csv(hist); h['t'] = pd.to_datetime(h['datetime'], errors='coerce')
    h = h[h['Pratico'].notna()]
    real_dia = {}
    for t, p in zip(h['t'], h['Pratico']):
        if pd.isna(t): continue
        d = (t - pd.Timedelta(hours=7, minutes=30)).date()
        real_dia.setdefault(d, set()).update(x.strip().upper() for x in str(p).replace('/', ' ').split())
    novosV, novosL = [], []
    for (a, m) in imgs:
        for d1 in _dias_d1(a, m):
            for dia in (d1, d1 + dt.timedelta(days=1)):
                if dia >= hoje or dia not in real_dia or (dia.year, dia.month) not in imgs: continue
                real = real_dia[dia]; cel = []
                for seq in pilhas(imgs, dia, d1):
                    c = next((c for c in seq if tem_texto(c) and not riscado(c)), None)
                    v = vetor(c) if c is not None else None
                    cel.append((v, banco.ler(c)[0] if c is not None else None))
                lidos = [l for v, l in cel if v is not None]
                sobra = [i for i, (v, l) in enumerate(cel) if v is not None and l not in real]
                falta = sorted(real - set(lidos))
                for i, (v, l) in enumerate(cel):
                    if v is not None and l in real: novosV.append(v); novosL.append(l)
                if len(sobra) == 1 and len(falta) == 1:
                    novosV.append(cel[sobra[0]][0]); novosL.append(falta[0])
    if not novosV: return
    V = np.stack(novosV).astype(np.float16); L = np.array(novosL, dtype='U2')
    if Path(extra).exists():
        try:
            e = np.load(extra, allow_pickle=False); V = np.vstack([e['V'], V]); L = np.concatenate([e['L'], L])
        except Exception:
            pass
    # remove repetidos (mesmo vetor)
    _, idx = np.unique(np.round(V.astype(np.float32), 3), axis=0, return_index=True)
    idx = np.sort(idx)[-20000:]
    np.savez_compressed(extra, V=V[idx], L=L[idx])
