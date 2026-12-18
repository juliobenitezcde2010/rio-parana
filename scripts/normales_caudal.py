"""Recalcula data/ons_normales.json (caudal normal por día del año, 2000-2025) desde ONS dados_hidrologicos_di.
Se corre a mano, una vez por año: python3 scripts/normales_caudal.py"""
import csv, datetime as dt, io, json, os, statistics as s, subprocess
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IDS = {'PNITAI': 'defluente', 'PNPPRI': 'defluente', 'IGSCAX': 'afluente'}
DESDE, HASTA = 2000, 2025
d = {k: {} for k in IDS}
for y in range(DESDE, HASTA + 1):
    url = f'https://ons-aws-prod-opendata.s3.amazonaws.com/dataset/dados_hidrologicos_di/DADOS_HIDROLOGICOS_RES_{y}.csv'
    txt = subprocess.run(['curl', '-sSfL', '--retry', '3', url], capture_output=True, check=True).stdout.decode('utf-8', 'replace')
    for r in csv.DictReader(io.StringIO(txt), delimiter=';'):
        k = r['id_reservatorio'].strip()
        if k in IDS and r[f'val_vazao{IDS[k]}'].strip():
            d[k][r['din_instante'][:10]] = float(r[f'val_vazao{IDS[k]}'])
out = {}
for k, ser in d.items():
    by = {}
    for f, v in ser.items():
        by.setdefault(dt.date.fromisoformat(f).timetuple().tm_yday, []).append(v)
    norm = []
    for doy in range(1, 367):
        vals = [v for dd in range(-7, 8) for v in by.get((doy - 1 + dd) % 366 + 1, [])]
        q = s.quantiles(vals, n=10)
        norm.append([round(q[0]), round(s.median(vals)), round(q[8])])
    mx = max(ser.items(), key=lambda x: x[1])
    out[k] = dict(media=round(s.mean(ser.values())), normal=norm, desde=DESDE, hasta=HASTA, maximo=[round(mx[1]), mx[0]])
json.dump(out, open(os.path.join(RAIZ, 'data', 'ons_normales.json'), 'w'), separators=(',', ':'))
