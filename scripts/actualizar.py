#!/usr/bin/env python3
"""Baja los datos del río Paraná (INA, DMH, ONS, Open-Meteo), actualiza el
historial en data/ y escribe docs/data.json, que lee la página."""
import csv, datetime as dt, io, json, os, re, subprocess, sys, time

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(RAIZ, 'data')
SALIDA = os.path.join(RAIZ, 'docs', 'data.json')
PY = dt.timezone(dt.timedelta(hours=-3))
HOY = dt.datetime.now(PY).date()

# Estaciones de nivel, de aguas arriba a aguas abajo.
INA = [  # (series_id INA, nombre, descripción, tramo)
    (8, 'Andresito', 'Río Iguazú, Misiones', 'iguazu'),
    (9, 'Puerto Iguazú', 'Río Paraná, Misiones', 'cde'),
    (10, 'Libertad', 'Río Paraná, Misiones', 'abajo'),
    (11, 'El Dorado', 'Río Paraná, Misiones', 'abajo'),
    (12, 'Libertador Gral. San Martín', 'Río Paraná, Misiones', 'abajo'),
    (14, 'Posadas', 'Río Paraná, frente a Encarnación', 'abajo'),
    (15, 'Ituzaingó', 'Río Paraná, bajo Yacyretá', 'abajo'),
    (17, 'Itatí', 'Río Paraná, Corrientes', 'abajo'),
    (18, 'Paso de la Patria', 'Río Paraná, Corrientes', 'abajo'),
    (19, 'Corrientes', 'Río Paraná, Corrientes', 'abajo'),
]
DMH = [  # (código DMH, nombre, descripción, tramo, posición: después de esta estación INA)
    ('2000086248', 'Ciudad del Este', 'Río Paraná, Paraguay', 'cde', None),
    ('2000086297', 'Encarnación', 'Río Paraná, Paraguay', 'abajo', 'Posadas'),
    ('2000086261', 'Ayolas', 'Río Paraná, Paraguay, bajo Yacyretá', 'abajo', 'Ituzaingó'),
]
ANA = [  # (códigos telemetría ANA Brasil, nombre, descripción, tramo) — Paraná arriba de Itaipú, nivel en cm
    (('64575000', '64575001'), 'Porto São José', 'Río Paraná, Brasil, debajo de Porto Primavera', 'arriba'),
    (('64618500',), 'Caiuá', 'Río Paraná, Brasil, entre Porto Primavera y Guaíra', 'arriba'),
    (('64838000',), 'Guaíra', 'Río Paraná, Brasil, frente a Salto del Guairá, cola del lago de Itaipú', 'arriba'),
]
ANA_DESDE = dt.date(2016, 1, 1)
ONS = [  # (id ONS, nombre, qué caudal, descripción)
    ('PNITAI', 'Itaipú', 'defluente', 'Represa binacional Paraguay-Brasil, río Paraná'),
    ('PNPPRI', 'Porto Primavera', 'defluente', 'Río Paraná, Brasil, unos 400 km aguas arriba'),
    ('IGSCAX', 'Salto Caxias', 'afluente', 'Río Iguazú, Brasil'),
]
LLUVIA = [
    ('Río Grande (Minas Gerais)', -20.2, -47.6), ('Río Paranaíba (Goiás)', -18.4, -49.6),
    ('Río Tietê (São Paulo)', -22.4, -48.8), ('Río Paranapanema', -22.9, -50.3),
    ('Alto Paraná (Porto Primavera)', -22.5, -52.9), ('Guaíra e Itaipú', -24.6, -54.2),
    ('Alto Iguazú (Curitiba)', -25.5, -49.4), ('Medio Iguazú (União da Vitória)', -26.2, -51.1),
    ('Bajo Iguazú (Cataratas)', -25.6, -54.0), ('Ciudad del Este', -25.51, -54.61),
    ('Encarnación y Posadas', -27.35, -55.88), ('Corrientes', -27.47, -58.83),
]
NORMAL_DESDE, NORMAL_HASTA = 1996, HOY.year - 1
CRECIDAS = [1983, 1992, 2014]


def bajar(url, intentos=3):
    for i in range(intentos):
        r = subprocess.run(['curl', '-sSfL', '-m', '120', '-A', 'Mozilla/5.0 (rio-parana)', url],
                           capture_output=True)
        if r.returncode == 0 and r.stdout:
            return r.stdout.decode('utf-8', 'replace')
        time.sleep(3 * (i + 1))
    raise RuntimeError(f'No se pudo bajar {url}: {r.stderr.decode()[:200]}')


# ---------- historial en CSV ----------
def leer(nombre):
    ruta = os.path.join(DATA, nombre)
    if not os.path.exists(ruta):
        return {}
    with open(ruta) as f:
        return {dt.date.fromisoformat(a): float(b) for a, b in csv.reader(f) if a != 'fecha'}


def guardar(nombre, serie):
    with open(os.path.join(DATA, nombre), 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['fecha', 'nivel_m'])
        for d in sorted(serie):
            w.writerow([d.isoformat(), serie[d]])


def ina_bajar(sid, desde):
    url = (f'https://alerta.ina.gob.ar/a5/obs/puntual/observaciones?series_id={sid}'
           f'&timestart={desde.isoformat()}&timeend={(HOY + dt.timedelta(days=1)).isoformat()}')
    o = {}
    for r in json.loads(bajar(url)):
        if r.get('valor') is None:
            continue
        t = dt.datetime.fromisoformat(r['timestart'].replace('Z', '+00:00')).astimezone(PY).date()
        o[t] = float(r['valor'])
    return o


FILA_DMH = re.compile(r'<span>(\d\d-\d\d-\d{4})</span></td><td class="text-center"><span>([-\d.]+)m')


def dmh_bajar(codigo, paginas):
    o = {}
    for p in range(1, paginas + 1):
        html = bajar(f'https://www.meteorologia.gov.py/nivel-rio/vermas_convencional.php?code={codigo}&page={p}')
        filas = FILA_DMH.findall(html)
        if not filas:
            break
        for a, b in filas:
            o[dt.datetime.strptime(a, '%d-%m-%Y').date()] = float(b)
        time.sleep(0.3)
    return o


def ana_bajar(cod, desde):
    """Promedio diario del nivel (m) de una estación telemétrica de la ANA, en tramos de 3 meses."""
    out, ini = {}, desde
    while ini <= HOY:
        fin = min(ini + dt.timedelta(days=89), HOY)
        x = bajar(f'https://telemetriaws1.ana.gov.br/ServiceANA.asmx/DadosHidrometeorologicos?codEstacao={cod}'
                  f'&dataInicio={ini:%d/%m/%Y}&dataFim={fin:%d/%m/%Y}')
        dias = {}
        for f, v in re.findall(r'<DataHora>\s*(\d{4}-\d\d-\d\d)[^<]*</DataHora>.*?<Nivel>\s*([-\d.]+)\s*</Nivel>', x, re.S):
            dias.setdefault(dt.date.fromisoformat(f), []).append(float(v))
        for d, vs in dias.items():
            vs.sort()
            out[d] = round(vs[len(vs) // 2] / 100, 2)  # mediana del día: los sensores tienen saltos sueltos
        ini = fin + dt.timedelta(days=1)
    return out


def sin_saltos(s, ventana=7, minimo=1.5):
    """Para la telemetría: saca días que se apartan mucho de la mediana de los ±7 días."""
    ds = sorted(s)
    out = {}
    for i, d in enumerate(ds):
        vec = sorted(s[x] for x in ds[max(0, i - ventana):i + ventana + 1] if abs((x - d).days) <= ventana)
        md = vec[len(vec) // 2]
        dev = sorted(abs(v - md) for v in vec)[len(vec) // 2]
        if abs(s[d] - md) <= max(minimo, 5 * dev):
            out[d] = s[d]
    return out


def limpiar(s):
    """Saca errores de carga: un día suelto, o el mismo valor repetido 2 o 3 días, que saltan muy por encima de lo que hay
    antes y después (una vez y media la variación diaria habitual de la estación), y valores imposibles."""
    ks = sorted(s)
    saltos = sorted(abs(s[b] - s[a]) for a, b in zip(ks, ks[1:]) if (b - a).days == 1)
    umbral = max(0.8, 8 * saltos[len(saltos) // 2]) if saltos else 1.5
    malos = set()
    for largo in (1, 2, 3):
        for i in range(1, len(ks) - largo):
            antes, despues = ks[i - 1], ks[i + largo]
            if (despues - antes).days > largo + 4:
                continue
            tramo = [s[k] for k in ks[i:i + largo]]
            if largo > 1 and len(set(tramo)) > 1:  # solo mesetas repetidas, no crecidas reales
                continue
            if min(tramo) - max(s[antes], s[despues]) > umbral:
                malos.update(ks[i:i + largo])
    s = {k: v for k, v in s.items() if k not in malos}
    if s:
        vals = sorted(s.values())
        tope = vals[int(len(vals) * .999)] * 2.5
        s = {k: v for k, v in s.items() if v <= tope}
    return s


# ---------- cálculos ----------
def pct(a, p):
    a = sorted(a)
    k = (len(a) - 1) * p
    f = int(k)
    c = min(f + 1, len(a) - 1)
    return a[f] + (a[c] - a[f]) * (k - f)


def normal(s, dia, desde=NORMAL_DESDE, hasta=NORMAL_HASTA, ventana=7):
    vals = []
    for d, v in s.items():
        if not desde <= d.year <= hasta:
            continue
        try:
            ref = dia.replace(year=d.year)
        except ValueError:
            ref = dia.replace(year=d.year, day=28)
        if abs((d - ref).days) <= ventana:
            vals.append(v)
    if len(vals) < 30:
        return None
    return [round(pct(vals, .1), 2), round(pct(vals, .5), 2), round(pct(vals, .9), 2)]


def estado(v, n):
    if not n:
        return 'sin'
    lo, md, hi = n
    if v > hi + (hi - md):
        return 'muyalto'
    if v > hi:
        return 'alto'
    if v < lo:
        return 'bajo'
    return 'normal'


def maximos_anuales(s):
    am = {}
    for d, v in s.items():
        if d.year not in am or v > am[d.year][0]:
            am[d.year] = (v, d.isoformat())
    return am


def ficha(nombre, desc, tramo, fuente, s, desde_normal=NORMAL_DESDE):
    ult = max(s)
    v = s[ult]
    ant = s.get(ult - dt.timedelta(days=1))
    n = normal(s, ult, desde=desde_normal)
    am = maximos_anuales(s)
    orden = sorted(am.items(), key=lambda x: -x[1][0])
    mx = orden[0]
    anio = HOY.year
    return dict(
        nombre=nombre, desc=desc, tramo=tramo, fuente=fuente,
        fecha=ult.isoformat(), nivel=v, cambio=None if ant is None else round(v - ant, 2),
        normal=n, normal_desde=desde_normal, estado=estado(v, n),
        desde=min(s).year, maximo=[mx[1][0], mx[1][1]],
        top3=[[y, a[0], a[1]] for y, a in orden[:3]],
        anio=[am[anio][0], am[anio][1]] if anio in am else None,
        puesto=[y for y, _ in orden].index(anio) + 1 if anio in am else None,
        anios=len(am),
    )


def main():
    os.makedirs(DATA, exist_ok=True)
    errores = []
    series = {}

    # INA
    for sid, nombre, desc, tramo in INA:
        arch = f'ina_{sid}.csv'
        s = leer(arch)
        try:
            desde = (max(s) - dt.timedelta(days=45)) if s else dt.date(1900, 1, 1)
            s.update(ina_bajar(sid, desde))
            guardar(arch, s)
        except Exception as e:
            errores.append(f'INA {nombre}: {e}')
        if s:
            series[nombre] = limpiar(s)

    # DMH
    for cod, nombre, desc, tramo, _ in DMH:
        arch = f'dmh_{cod}.csv'
        s = leer(arch)
        try:
            s.update(dmh_bajar(cod, 4 if s else 2000))
            guardar(arch, s)
        except Exception as e:
            errores.append(f'DMH {nombre}: {e}')
        if s:
            series[nombre] = limpiar(s)

    # ANA (Paraná arriba de Itaipú)
    for cods, nombre, desc, tramo in ANA:
        arch = f'ana_{cods[0]}.csv'
        s = leer(arch)
        try:
            desde = (max(s) - dt.timedelta(days=10)) if s else ANA_DESDE
            nuevo = {}
            for c in reversed(cods):  # el primero de la lista tiene prioridad
                try:
                    nuevo.update(ana_bajar(c, desde))
                except Exception as e:
                    if c == cods[0]:
                        raise
            s.update(nuevo)
            guardar(arch, s)
        except Exception as e:
            errores.append(f'ANA {nombre}: {e}')
        if s:
            series[nombre] = limpiar(sin_saltos(s))

    # Fichas de nivel en orden del río
    niveles = []
    for cods, nombre, desc, tramo in ANA:
        if nombre in series:
            s2 = series[nombre]
            niveles.append(ficha(nombre, desc, tramo, 'ANA', s2, desde_normal=min(s2).year + 1))
    for sid, nombre, desc, tramo in INA:
        if nombre in series:
            niveles.append(ficha(nombre, desc, tramo, f'INA', series[nombre]))
        if nombre == 'Andresito' and 'Ciudad del Este' in series:
            cde = series['Ciudad del Este']
            niveles.append(ficha('Ciudad del Este', DMH[0][2], 'cde', 'DMH', cde, desde_normal=min(cde).year + 1))
        for cod, n2, d2, t2, despues in DMH[1:]:
            if despues == nombre and n2 in series:
                s2 = series[n2]
                niveles.append(ficha(n2, d2, t2, 'DMH', s2, desde_normal=max(NORMAL_DESDE, min(s2).year + 1)))

    # Caudales ONS (archivo horario del mes)
    # Normales diarias 2000-2025 (ONS dados_hidrologicos_di), precalculadas
    try:
        NORM_ONS = json.load(open(os.path.join(RAIZ, 'data', 'ons_normales.json')))
    except Exception:
        NORM_ONS = {}
    caudales, cde_estimado = [], None
    try:
        url = (f'https://ons-aws-prod-opendata.s3.amazonaws.com/dataset/dados_hidrologicos_ho/'
               f'DADOS_HIDROLOGICOS_HO_{HOY.year}_{HOY.month:02d}.csv')
        filas = list(csv.DictReader(io.StringIO(bajar(url)), delimiter=';'))
        for oid, nombre, tipo, desc in ONS:
            fs = sorted([r for r in filas if r['id_reservatorio'].strip() == oid
                         and r[f'val_vazao{tipo}'].strip()], key=lambda r: r['din_instante'])
            if not fs:
                continue
            a = fs[-1]
            t = dt.datetime.fromisoformat(a['din_instante'])
            prev = [r for r in fs if r['din_instante'] <= (t - dt.timedelta(hours=24)).isoformat(sep=' ')]
            v = float(a[f'val_vazao{tipo}'])
            c = dict(nombre=nombre, tipo=tipo, desc=desc, hora=a['din_instante'][:16],
                     caudal=round(v), cambio=round(v - float(prev[-1][f'val_vazao{tipo}'])) if prev else None)
            nq = NORM_ONS.get(oid)
            if nq:
                lo_, md_, hi_ = nq['normal'][t.timetuple().tm_yday - 1]
                c.update(normal=[lo_, md_, hi_], media=nq['media'], maximo=nq['maximo'],
                         periodo=f"{nq['desde']}-{nq['hasta']}",
                         estado='muyalto' if v > hi_ + (hi_ - md_) else 'alto' if v > hi_ else 'bajo' if v < lo_ else 'normal')
            caudales.append(c)
        # Nivel aguas abajo de Itaipú (m sobre el mar) para estimar la regla de CDE si la DMH se atrasa
        fj = sorted([r for r in filas if r['id_reservatorio'].strip() == 'PNITAI' and r['val_niveljusante'].strip()],
                    key=lambda r: r['din_instante'])
        if fj:
            jus = leer('itaipu_jusante.csv')
            dias = {}
            for r in fj:
                if r['din_instante'][11:13] in ('06', '07'):
                    dias.setdefault(dt.date.fromisoformat(r['din_instante'][:10]), []).append(float(r['val_niveljusante']))
            jus.update({d: round(sum(v) / len(v), 2) for d, v in dias.items()})
            guardar('itaipu_jusante.csv', jus)
            cdes = series.get('Ciudad del Este', {})
            # últimos 90 días con las dos series: sigue mejor los cambios del lecho y de la regla
            par = [(jus[d], cdes[d]) for d in sorted(d for d in cdes if d in jus)][-90:]
            if len(par) >= 60:
                mx = sum(a for a, _ in par) / len(par); my = sum(b for _, b in par) / len(par)
                b = sum((a - mx) * (c_ - my) for a, c_ in par) / sum((a - mx) ** 2 for a, _ in par)
                a0 = my - b * mx
                res = sorted(abs(c_ - (a0 + b * a)) for a, c_ in par)
                ult = fj[-1]
                cde_estimado = dict(hora=ult['din_instante'][:16], jusante=float(ult['val_niveljusante']),
                                    nivel=round(a0 + b * float(ult['val_niveljusante']), 1),
                                    error=max(0.5, round(res[int(len(res) * .9)], 1)), dias=len(par))
    except Exception as e:
        errores.append(f'ONS: {e}')

    # Lluvia y pronóstico (Open-Meteo)
    lluvia, glofas = [], None
    try:
        la = ','.join(str(p[1]) for p in LLUVIA)
        lo = ','.join(str(p[2]) for p in LLUVIA)
        d = json.loads(bajar(f'https://api.open-meteo.com/v1/forecast?latitude={la}&longitude={lo}'
                             f'&daily=precipitation_sum&past_days=7&forecast_days=8&timezone=America%2FAsuncion'))
        h = HOY.isoformat()
        for p, r in zip(LLUVIA, d):
            t, v = r['daily']['time'], r['daily']['precipitation_sum']
            lluvia.append(dict(zona=p[0], pasado=round(sum(x or 0 for x, k in zip(v, t) if k < h)),
                               futuro=round(sum(x or 0 for x, k in zip(v, t) if k > h))))
    except Exception as e:
        errores.append(f'Lluvia: {e}')
    try:
        g = json.loads(bajar('https://flood-api.open-meteo.com/v1/flood?latitude=-25.51&longitude=-54.60'
                             '&daily=river_discharge,river_discharge_min,river_discharge_max&past_days=10&forecast_days=15'))
        glofas = g['daily']
    except Exception as e:
        errores.append(f'GloFAS: {e}')

    # Si una fuente falló, se mantiene su último dato publicado.
    if os.path.exists(SALIDA):
        try:
            viejo = json.load(open(SALIDA))
            caudales = caudales or viejo.get('caudales', [])
            lluvia = lluvia or viejo.get('lluvia', [])
            glofas = glofas or viejo.get('glofas')
        except ValueError:
            pass

    # Histórico
    pi = series.get('Puerto Iguazú', {})
    cde = series.get('Ciudad del Este', {})
    hist = {}
    for y in CRECIDAS + [HOY.year]:
        n = 366 if y % 4 == 0 else 365
        hist[str(y)] = [pi.get(dt.date(y, 1, 1) + dt.timedelta(days=k)) for k in range(n)]
    am_pi = maximos_anuales(pi)
    picos = sorted([[a[1], a[0]] for y, a in am_pi.items() if y != HOY.year], key=lambda x: -x[1])[:8]
    if HOY.year in am_pi:
        picos.append([am_pi[HOY.year][1], am_pi[HOY.year][0]])
        picos.sort(key=lambda x: -x[1])
    # ¿Nunca tan alto en estas fechas?
    ult_pi = max(pi) if pi else None
    previo = [v for d, v in pi.items() if d.year < HOY.year and ult_pi and abs((d - ult_pi.replace(year=d.year)).days) <= 7] if pi else []
    anio = [];
    for k in range(366, -1, -1):
        d = HOY - dt.timedelta(days=k)
        nn = normal(pi, d) if pi else None
        anio.append([d.isoformat(), cde.get(d), pi.get(d), nn and nn[0], nn and nn[2]])

    salida = dict(
        actualizado=dt.datetime.now(PY).strftime('%Y-%m-%d %H:%M'),
        cde_estimado=cde_estimado,
        errores=errores, niveles=niveles, caudales=caudales, lluvia=lluvia, glofas=glofas,
        anio=anio, crecidas=hist, picos=picos,
        record_fecha_pi=dict(maximo_previo=max(previo) if previo else None, desde=min(pi).year if pi else None),
        corrientes={str(y): a[0] for y, a in sorted(maximos_anuales(series.get('Corrientes', {})).items())},
        cde=[[d.isoformat(), v] for d, v in sorted(cde.items())],
    )
    os.makedirs(os.path.dirname(SALIDA), exist_ok=True)
    with open(SALIDA, 'w') as f:
        json.dump(salida, f, ensure_ascii=False, separators=(',', ':'))
    print(f'Listo: {len(niveles)} estaciones de nivel, {len(caudales)} caudales. Errores: {errores or "ninguno"}')
    # Falla solo si no se pudo actualizar nada de nivel.
    if not niveles:
        sys.exit(1)


if __name__ == '__main__':
    main()
