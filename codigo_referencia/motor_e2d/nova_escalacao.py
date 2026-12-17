"""
nova_escalacao.py

REGRA PADRÃO (desde 29/10/2026; é o modelo original da apresentação e da planilha de 2025): INDIRETA.
Para cada posição na ultima_esc (em ordem):
  1. Se permanece: inserir novos cujo q_subst == ele (antes dele), depois ele próprio
  2. Se leaver:
     a. q_entra[leaver] é novo → entra na posição do leaver
     b. q_entra[leaver] é permanece → SKIP (perm mantém própria posição)
     c. q_entra[leaver] é especial → SKIP (especiais gerenciados separado)

TROCA DIRETA (testada de 23 a 29/10/2026, NÃO está em uso): cada sainte é substituído, na MESMA posição
da fila, pelo entrante do seu slot, seguindo a cadeia de slots; remanescentes não mudam de posição.
Disponível com REORD=direto, só para comparação.

AJUSTES DE 17/12/2026 (aprovados pela comissão; chaves em motor_e2d/regras_reordenacao.json):
  "sainte_devendo_B": "fim"  -> se quem sai às 07:30 ainda deve a B (status HH:MM depois das 07:30), o entrante do
                                slot dele NÃO herda essa posição: vai para o fim da fila, na ordem em que os saintes
                                estavam. "herda" = regra anterior. (O híbrido roda com "herda": gerar_hibrido.py.)
  "entrante_em_lugar_de_tarja": "lugar_fisico" -> se quem sai é tarja preta (ou, no híbrido, não participante) e o
                                slot dele vai para um entrante novo, o entrante fica no lugar que a tarja ocupava na
                                fila. "fim" = regra anterior (entrante ia sempre para o fim).
  Sem o arquivo valem as regras anteriores ("herda" e "fim"). As variáveis de ambiente REORD_PEND e REORD_NP,
  se existirem, têm prioridade (testes e híbrido).
"""
import os as _os, json as _json


def _regra(chave, env, padrao):
    v = _os.environ.get(env)
    if v:
        return v
    try:
        f = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), 'regras_reordenacao.json')
        with open(f, encoding='utf-8') as fh:
            return _json.load(fh).get(chave, padrao)
    except Exception:
        return padrao


def status_valido(st):
    if not st or st in ('ok','P','E'): return st
    if st.startswith('P+'): return st
    try:
        h,m = int(st[:2]), int(st[3:5])
        return 'ok' if h*60+m <= 7*60+30 else st
    except: return 'ok'

def parse_esc(s):
    result = []
    for part in (s or '').split(' > '):
        part = part.strip()
        if not part: continue
        if '(' in part:
            p  = part[:part.index('(')]
            st = part[part.index('(')+1:part.index(')')]
        else:
            p, st = part, 'ok'
        result.append((p, st))
    return result

def fmt_esc(lista):
    return ' > '.join(f'{p}({st})' for p, st in lista)

def nova_escalacao(ultima_esc_str, saindo, entrando):
    ESPECIAIS = set(filter(None, __import__('os').environ.get('ESP_SET','JA,SI,CH').split(',')))
    saindo   = [p for p in saindo   if p and p != '?']
    entrando = [p for p in entrando if p and p != '?']
    n = min(len(saindo), len(entrando))
    saindo, entrando = saindo[:n], entrando[:n]

    saindo_set   = set(saindo)
    entrando_set = set(entrando)

    # q_entra[leaver] = quem entra no slot do leaver
    # q_subst[novo]   = de quem o novo tomou o slot
    q_entra = {saindo[i]: entrando[i] for i in range(n)}
    q_subst = {entrando[i]: saindo[i] for i in range(n)}

    permanece = entrando_set & saindo_set
    novos     = (entrando_set - saindo_set) - ESPECIAIS  # novos não-especiais

    esc = parse_esc(ultima_esc_str)
    if __import__('os').environ.get('REORD', 'indireta') == 'direto':
        # TROCA DIRETA: fotografia da fila; cada sainte é substituído, na MESMA posição,
        # pelo entrante do seu slot (seguindo a cadeia de trocas); status mantidos.
        slot_sai = {p: i for i, p in enumerate(saindo)}
        def entra_no_lugar(L):
            seen = set(); j = slot_sai[L]
            while True:
                q = entrando[j] if j < len(entrando) else None
                if q is None or q in seen: return None
                seen.add(q)
                if q in novos: return q
                if q in slot_sai: j = slot_sai[q]
                else: return None
        out = []; usados = set()
        for p, st in esc:
            if p in ESPECIAIS: continue
            if p in saindo_set and p not in entrando_set:
                q = entra_no_lugar(p)
                if q and q not in usados: out.append((q, 'ok')); usados.add(q)
            elif p not in usados:
                out.append((p, st)); usados.add(p)
        for e in entrando:
            if e in novos and e not in usados: out.append((e, 'ok')); usados.add(e)
        return fmt_esc(out[:12])
    if __import__('os').environ.get('REORD') == 'slot':
        # SEM REORDENAR: a fila do novo dia é a própria escalação do dia, na ordem dos slots
        return fmt_esc([(p, 'ok') for p in entrando if p not in ESPECIAIS][:12])

    final    = []
    inseridos = set()
    _fim_pend = _regra('sainte_devendo_B', 'REORD_PEND', 'herda') == 'fim'
    _lugar_fis = _regra('entrante_em_lugar_de_tarja', 'REORD_NP', 'fim') == 'lugar_fisico'
    _adiados = []   # entrantes no slot de sainte devendo B (regra "fim")

    for p, st in esc:
        if p in ESPECIAIS:
            # 17/12/2026: tarja (ou não participante) que sai e cujo slot vai para um entrante novo:
            # o entrante fica no lugar que ela ocupava na fila
            if _lugar_fis and p in saindo_set and p not in entrando_set:
                _s = q_entra.get(p)
                if _s and _s in novos and _s not in inseridos:
                    final.append((_s, 'ok')); inseridos.add(_s)
            continue  # especiais gerenciados via next_slot

        if p in permanece:
            # Antes deste perm: inserir novo cujo q_subst == p
            for e in entrando:
                if e not in novos:     continue
                if e in inseridos:     continue
                if q_subst.get(e) == p:
                    final.append((e, 'ok'))
                    inseridos.add(e)
            # Inserir o perm
            if p not in inseridos:
                final.append((p, status_valido(st)))
                inseridos.add(p)

        elif p in saindo_set:
            # Leaver: quem entra no seu slot?
            substituto = q_entra.get(p)
            if substituto and substituto in novos and substituto not in inseridos:
                if _fim_pend and status_valido(st) != 'ok':
                    # 17/12/2026: sainte devendo B: o entrante não fica com essa posição; vai para o fim
                    _adiados.append(substituto)
                    inseridos.add(substituto)
                else:
                    # Novo toma a posição do leaver
                    final.append((substituto, 'ok'))
                    inseridos.add(substituto)
            # Se substituto é perm ou especial: skip (perm já aparecerá na própria pos)

        else:
            # Piloto que não é perm nem saindo (ex: já estava e não está em saindo)
            if p not in inseridos:
                final.append((p, status_valido(st)))
                inseridos.add(p)

    final.extend((e, 'ok') for e in _adiados)
    # Novos restantes que não encontraram posição → append
    for e in entrando:
        if e in novos and e not in inseridos:
            final.append((e, 'ok'))
            inseridos.add(e)

    # Deduplicar e limitar
    seen = set(); dedup = []
    for item in final:
        if item[0] not in seen:
            seen.add(item[0]); dedup.append(item)

    return fmt_esc(dedup[:12])
