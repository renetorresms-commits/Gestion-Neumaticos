# Genera el informe estático de neumáticos Hivetire (HTML autocontenido).
# Uso: python3 build_informe.py <carpeta_json> <flota.json> <salida.html> [nombre del maestro]
import sys, json, html, statistics as st
from collections import Counter, defaultdict

src, flota_path, out = sys.argv[1], sys.argv[2], sys.argv[3]
flota_nombre = sys.argv[4] if len(sys.argv) > 4 else 'BBDD FLota'
L = lambda f: json.load(open(f'{src}/{f}', encoding='utf-8'))
neum = L('neumaticos.json')['rows']
expo = L('exportacion.json')['rows'][0]
mich = L('prueba_historial.json')['rows']
hank = L('prueba_hankook.json')['rows']
bench = L('benchmark_eje_delantero.json')['rows']
flota = {r['equipo']: r for r in json.load(open(flota_path, encoding='utf-8'))['rows']}

U = 3  # umbral crítico de surco (mm), igual que el valor por defecto del dashboard
E = html.escape

def fi(x):  # entero con punto de miles
    return '—' if x is None else f'{round(x):,}'.replace(',', '.')
def f1(x):
    return '—' if x is None else f'{x:,.1f}'.replace(',', 'X').replace('.', ',').replace('X', '.')
def f2(x):
    return '—' if x is None else f'{x:,.2f}'.replace(',', 'X').replace('.', ',').replace('X', '.')
def pct(n, d):
    return round(100 * n / d, 1) if d else 0.0
def fecha(s):
    y, m, d = s[:10].split('-'); return f'{d}-{m}-{y}'

# ---------- Clasificación (misma lógica que el dashboard) ----------
for r in neum:
    s, d, dias = r['surco_min_mm'], r['presion_desv_pct'], r['dias_sin_medir']
    r['estado'] = 'Sin dato' if s is None else 'Crítico' if s <= U else 'Alerta' if s <= U + 2 else 'OK'
    r['pestado'] = 'Sin dato' if d is None else 'Baja' if d < -10 else 'Alta' if d > 10 else 'En rango'
    r['rec'] = 5 if dias is None else 0 if dias <= 30 else 1 if dias <= 90 else 2 if dias <= 180 else 3 if dias <= 365 else 4
    r['ptramo'] = None if d is None else 0 if d < -20 else 1 if d < -10 else 2 if d <= 10 else 3 if d <= 20 else 4

med = [r for r in neum if r['surco_min_mm'] is not None]
conp = [r for r in neum if r['presion_desv_pct'] is not None]
crit = [r for r in neum if r['estado'] == 'Crítico']
alert = [r for r in neum if r['estado'] == 'Alerta']
pbaja = [r for r in neum if r['pestado'] == 'Baja']
palta = [r for r in neum if r['pestado'] == 'Alta']
viejos = [r for r in neum if r['dias_sin_medir'] is None or r['dias_sin_medir'] > 90]
recau = [r for r in neum if r['etapa'] != 'N']
K = dict(
    neum=len(neum), equipos=len({r['equipo'] for r in neum}),
    surco_min=round(st.mean(r['surco_min_mm'] for r in med), 1),
    surco=round(st.mean(r['surco_mm'] for r in neum if r['surco_mm'] is not None), 1),
    crit=len(crit), crit_p=pct(len(crit), len(med)), eq_crit=len({r['equipo'] for r in crit}),
    alert=len(alert), alert_p=pct(len(alert), len(med)),
    pbaja=len(pbaja), pbaja_p=pct(len(pbaja), len(conp)), palta=len(palta),
    viejos=len(viejos), viejos_p=pct(len(viejos), len(neum)),
    recau=len(recau), recau_p=pct(len(recau), len(neum)),
    pdesc=sum(r['presion_descartada'] for r in neum), sdesc=sum(r['surco_descartado'] for r in neum),
)
corte = max(r['fecha_surco'] for r in neum if r['fecha_surco'])
crit_tipo = Counter(r['tipo'] for r in crit)

# ---------- Gráficos SVG ----------
C_CRIT, C_ALERT, C_OK, C_NA, C_BLUE, C_ORANGE = 'var(--crit)', 'var(--warn)', 'var(--ok)', 'var(--na)', 'var(--s1)', 'var(--s2)'

def vbars(data, h=260, fmt=fi, ylab='', W=900):
    """data: [(etiqueta, valor, color, tooltip)] -> barras verticales."""
    pl, pr, pt, pb = 44, 8, 18, 30
    n = len(data); vmax = max(v for _, v, _, _ in data) or 1
    step = (W - pl - pr) / n; bw = max(4, step - 4)
    y = lambda v: pt + (h - pt - pb) * (1 - v / vmax)
    out = [f'<svg viewBox="0 0 {W} {h}" role="img" aria-label="{E(ylab)}">']
    for t in nice_ticks(vmax):
        out.append(f'<line class="grid" x1="{pl}" x2="{W-pr}" y1="{y(t):.1f}" y2="{y(t):.1f}"/><text class="ax" x="{pl-6}" y="{y(t)+4:.1f}" text-anchor="end">{fmt(t)}</text>')
    for i, (lab, v, col, tip) in enumerate(data):
        x = pl + i * step + (step - bw) / 2; yy = y(v); hh = h - pb - yy
        out.append(f'<g><title>{E(tip)}</title><rect x="{x:.1f}" y="{yy:.1f}" width="{bw:.1f}" height="{max(hh,0):.1f}" rx="2" fill="{col}"/>'
                   f'<rect x="{pl+i*step:.1f}" y="{pt}" width="{step:.1f}" height="{h-pt-pb}" fill="transparent"/></g>')
        out.append(f'<text class="ax" x="{x+bw/2:.1f}" y="{h-pb+16}" text-anchor="middle">{E(lab)}</text>')
    out.append(f'<line class="base" x1="{pl}" x2="{W-pr}" y1="{h-pb}" y2="{h-pb}"/></svg>')
    return ''.join(out)

def hbars(data, fmt=fi, w_lab=170, ref=None, ref_lab='', W=440):
    """data: [(etiqueta, valor, color, tooltip, texto_valor)] -> barras horizontales con etiqueta de valor."""
    rh, pt = 26, 6
    h = pt + rh * len(data) + (22 if ref else 6)
    vmax = max([v for _, v, *_ in data] + ([ref] if ref else [])) * 1.4 or 1
    x = lambda v: w_lab + (W - w_lab - 10) * v / vmax
    out = [f'<svg viewBox="0 0 {W} {h}" role="img">']
    for i, (lab, v, col, tip, txt) in enumerate(data):
        yy = pt + i * rh
        out.append(f'<g><title>{E(tip)}</title><rect x="0" y="{yy}" width="{W}" height="{rh}" fill="transparent"/>'
                   f'<text class="lab" x="{w_lab-8}" y="{yy+17}" text-anchor="end">{E(lab)}</text>'
                   f'<rect x="{w_lab}" y="{yy+5}" width="{max(x(v)-w_lab,1):.1f}" height="{rh-10}" rx="2" fill="{col}"/>'
                   f'<text class="val" x="{x(v)+6:.1f}" y="{yy+17}">{E(txt)}</text></g>')
    if ref:
        out.append(f'<line class="ref" x1="{x(ref):.1f}" x2="{x(ref):.1f}" y1="{pt-2}" y2="{pt+rh*len(data)+2}"/>'
                   f'<text class="ax" x="{x(ref):.1f}" y="{h-4}" text-anchor="middle">{E(ref_lab)}</text>')
    out.append('</svg>')
    return ''.join(out)

def nice_ticks(vmax, n=4):
    import math
    raw = vmax / n; mag = 10 ** math.floor(math.log10(raw)); step = min((m * mag for m in (1, 2, 2.5, 5, 10) if m * mag >= raw))
    return [i * step for i in range(int(vmax // step) + 1)]

def stacked(data):
    """data: [(tipo, {'Crítico':n,...})] -> barras apiladas 100% horizontales."""
    W, w_lab, rh = 900, 90, 34
    keys = [('Crítico', C_CRIT), ('Alerta', C_ALERT), ('OK', C_OK), ('Sin dato', C_NA)]
    out = [f'<svg viewBox="0 0 {W} {rh*len(data)+6}" role="img">']
    for i, (tipo, c) in enumerate(data):
        tot = sum(c.values()); x = w_lab; yy = 4 + i * rh
        out.append(f'<text class="lab" x="{w_lab-8}" y="{yy+18}" text-anchor="end">{E(tipo)}</text>')
        for k, col in keys:
            v = c.get(k, 0)
            if not v: continue
            w = (W - w_lab - 4) * v / tot
            out.append(f'<g><title>{E(tipo)} · {k}: {fi(v)} neumáticos ({f1(pct(v, tot))}%)</title><rect x="{x:.1f}" y="{yy+4}" width="{max(w-2,1):.1f}" height="{rh-12}" rx="2" fill="{col}"/></g>')
            if w > 44:
                out.append(f'<text class="in" x="{x+6:.1f}" y="{yy+19}">{f1(pct(v, tot))}%</text>')
            x += w
    out.append('</svg>')
    return ''.join(out)

def legend(items):
    return '<div class="legend">' + ''.join(f'<span><i style="background:{c}"></i>{E(t)}</span>' for t, c in items) + '</div>'

# Histograma de surco mínimo
bins = Counter(min(20, int(r['surco_min_mm'] // 1)) for r in med)
hist = [(str(b) if b < 20 else '20+', bins.get(b, 0),
         C_CRIT if b < U else C_ALERT if b < U + 2 else C_OK,
         f'{b} a {b+1} mm: {fi(bins.get(b,0))} neumáticos' if b < 20 else f'20 mm o más: {fi(bins.get(b,0))} neumáticos') for b in range(21)]
# Por tipo
tipos = [(t, Counter(r['estado'] for r in neum if r['tipo'] == t)) for t in ['Bus', 'Minibus', 'Taxibus', 'Van']]
tipos = [(t, c) for t, c in tipos if sum(c.values())]
tipo_eq = {t: len({r['equipo'] for r in neum if r['tipo'] == t}) for t, _ in tipos}
# Presión
PT = ['< −20%', '−20 a −10%', '−10 a +10%', '+10 a +20%', '> +20%']
pc = Counter(r['ptramo'] for r in conp)
pres = [(PT[i], pc.get(i, 0), [C_CRIT, C_ALERT, C_OK, C_ALERT, C_CRIT][i], f'{PT[i]}: {fi(pc.get(i,0))} neumáticos', f'{fi(pc.get(i,0))} ({f1(pct(pc.get(i,0), len(conp)))}%)') for i in range(5)]
# Recencia
RT = ['0–30 días', '31–90 días', '91–180 días', '181–365 días', 'Más de 1 año', 'Nunca medido']
rc = Counter(r['rec'] for r in neum)
rec = [(RT[i], rc.get(i, 0), C_BLUE if i < 2 else C_ORANGE, f'{RT[i]}: {fi(rc.get(i,0))} neumáticos', f'{fi(rc.get(i,0))} ({f1(pct(rc.get(i,0), len(neum)))}%)') for i in range(6)]
# Marcas
mg = defaultdict(list)
for r in neum: mg[r['marca_carcasa']].append(r)
marcas = sorted(mg.items(), key=lambda kv: -len(kv[1]))[:10]
marca_rows = []
for m, v in marcas:
    mm = [r['surco_min_mm'] for r in v if r['surco_min_mm'] is not None]
    pc_c = pct(sum(r['estado'] == 'Crítico' for r in v), len(mm))
    marca_rows.append((f'{m} ({fi(len(v))})', round(st.mean(mm), 1), C_BLUE, f'{m}: {fi(len(v))} neumáticos, surco mín. prom. {f1(st.mean(mm))} mm, {f1(pc_c)}% críticos', f'{f1(st.mean(mm))} mm'))
# Etapas
etapas = []
for e in ['N', 'R1', 'R2', 'R3']:
    v = [r for r in neum if r['etapa'] == e]
    if not v: continue
    mm = [r['surco_min_mm'] for r in v if r['surco_min_mm'] is not None]
    etapas.append((e, len(v), round(st.mean(mm), 1) if mm else None))
# Posición
pg = defaultdict(list)
for r in neum: pg[r['posicion']].append(r)
pos_rows = []
for p in sorted(pg):
    v = pg[p]; mm = [r['surco_min_mm'] for r in v if r['surco_min_mm'] is not None]
    pp = [r['presion_desv_pct'] for r in v if r['presion_desv_pct'] is not None]
    if len(v) < 20: continue
    pos_rows.append((p, len(v), round(st.mean(mm), 1) if mm else None, round(st.mean(pp), 1) if pp else None))

# Equipos a intervenir
eg = defaultdict(list)
for r in neum: eg[r['equipo']].append(r)
riesgo = []
for eq, v in eg.items():
    c = sum(r['estado'] == 'Crítico' for r in v); a = sum(r['estado'] == 'Alerta' for r in v); pb = sum(r['pestado'] == 'Baja' for r in v)
    if c + a + pb == 0: continue
    mm = [r['surco_min_mm'] for r in v if r['surco_min_mm'] is not None]
    dd = [r['dias_sin_medir'] for r in v if r['dias_sin_medir'] is not None]
    riesgo.append(dict(equipo=eq, tipo=v[0]['tipo'], n=len(v), c=c, a=a, pb=pb, smin=min(mm) if mm else None, dias=max(dd) if dd else None))
riesgo.sort(key=lambda r: (-r['c'], -r['a'], -r['pb'], r['smin'] if r['smin'] is not None else 99))
eq_crit_tot = sum(1 for r in riesgo if r['c'])

# ---------- Prueba Michelin ----------
gm = defaultdict(list)
for r in mich: gm[r['neumatico']].append(r)
resumen = []
for n_, v in gm.items():
    m = sorted([r for r in v if r['km'] is not None and r['surco_mm'] is not None], key=lambda r: (r['fecha'], r['km']))
    p, u = m[0], m[-1]; dkm, dmm = u['km'] - p['km'], p['surco_mm'] - u['surco_mm']
    k = u['km_por_mm']; rest = max(0, round((u['surco_mm'] - 3) * k)) if k else None
    resumen.append(dict(neumatico=n_, serie=u['serie'], equipo=u['equipo'], pos=u['posicion_actual'], terminal=u['terminal'], n=len(m),
                        km=u['km'], s0=p['surco_mm'], s1=u['surco_mm'], kmmm=k, mm1000=round(1000 / k, 2) if k else None,
                        obs=round(1000 * dmm / dkm, 2) if dkm > 0 else None, proy=u['km'] + rest if rest is not None else None, pts=m))
resumen.sort(key=lambda r: (r['equipo'], r['pos']))
comp = [r for r in resumen if r['km'] >= 20000 and r['kmmm']]
gsr1 = next((b for b in bench if b['modelo'] == 'GOODRIDE GSR1'), None)
MK = dict(n=len(resumen), eq=len({r['equipo'] for r in resumen}), ncomp=len(comp),
          km=round(st.mean(r['km'] for r in resumen)), surco=round(st.mean(r['s1'] for r in resumen), 1),
          kmmm=round(st.mean(r['kmmm'] for r in comp)) if comp else None,
          proy=round(st.mean(r['proy'] for r in comp)) if comp else None,
          ref=gsr1['km_por_mm_mediana'] if gsr1 else None)
MK['mm1000'] = round(1000 / MK['kmmm'], 2) if MK['kmmm'] else None
MK['diff'] = round(100 * (MK['kmmm'] - MK['ref']) / MK['ref'], 1) if MK['kmmm'] and MK['ref'] else None
peor = min(comp, key=lambda r: r['kmmm']) if comp else None

def lineas(res):
    W, H, pl, pr, pt, pb = 900, 380, 40, 80, 12, 34
    xmax = max(p['km'] for r in res for p in r['pts']) * 1.05
    ys = [p['surco_mm'] for r in res for p in r['pts']]; ymin, ymax = 0, max(16, max(ys) + 0.5)
    X = lambda v: pl + (W - pl - pr) * v / xmax; Y = lambda v: pt + (H - pt - pb) * (1 - (v - ymin) / (ymax - ymin))
    o = [f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="Surco según km recorridos">']
    for t in range(0, int(ymax) + 1, 3):
        o.append(f'<line class="grid" x1="{pl}" x2="{W-pr}" y1="{Y(t):.1f}" y2="{Y(t):.1f}"/><text class="ax" x="{pl-6}" y="{Y(t)+4:.1f}" text-anchor="end">{t}</text>')
    for t in nice_ticks(xmax):
        o.append(f'<text class="ax" x="{X(t):.1f}" y="{H-pb+16}" text-anchor="middle">{fi(t/1000)}k</text>')
    o.append(f'<line class="ref" x1="{pl}" x2="{W-pr}" y1="{Y(3):.1f}" y2="{Y(3):.1f}"/><text class="ax" x="{W-pr+4}" y="{Y(3)+4:.1f}">3 mm (retiro)</text>')
    o.append(f'<text class="ax" x="{(W+pl-pr)/2}" y="{H-2}" text-anchor="middle">km recorridos</text><text class="ax" x="4" y="{pt+2}">mm</text>')
    ends = []
    for r in res:
        col = C_BLUE if r in comp else 'var(--na-strong)'
        pts = ' '.join(f'{X(p["km"]):.1f},{Y(p["surco_mm"]):.1f}' for p in r['pts'])
        o.append(f'<polyline points="{pts}" fill="none" stroke="{col}" stroke-width="2" stroke-linejoin="round"/>')
        for p in r['pts']:
            o.append(f'<circle cx="{X(p["km"]):.1f}" cy="{Y(p["surco_mm"]):.1f}" r="3.5" fill="{col}" stroke="var(--panel)" stroke-width="1.5"><title>{E(r["serie"])} · {fecha(p["fecha"])}: {fi(p["km"])} km, {f1(p["surco_mm"])} mm</title></circle>')
        u = r['pts'][-1]
        if r in comp: ends.append([Y(u['surco_mm']), X(u['km']), r['serie']])
    # etiquetas finales sin superponer
    ends.sort(); last = -99
    for e in ends:
        e[0] = max(e[0], last + 11); last = e[0]
    for yy, xx, s in ends:
        o.append(f'<text class="lab" x="{xx+7:.1f}" y="{yy+4:.1f}">{E(s)}</text>')
    o.append('</svg>')
    return ''.join(o)

# ---------- Hankook ----------
gh = defaultdict(list)
for r in hank: gh[r['neumatico']].append(r)
hult = [sorted(v, key=lambda r: r['fecha'])[-1] for v in gh.values()]
HK = dict(n=len(hult), eq=len({r['equipo'] for r in hult}), km=round(st.mean(r['km'] for r in hult)) if hult else None,
          kmmax=max(r['km'] for r in hult) if hult else None, surco=round(st.mean(r['surco_mm'] for r in hult), 1) if hult else None,
          smin=min(r['surco_mm'] for r in hult) if hult else None, smax=max(r['surco_mm'] for r in hult) if hult else None, med=len(hank))

# ---------- Cruce con el maestro de flota ----------
cruz = [r for r in neum if r['equipo'] in flota]
eq_h = {r['equipo'] for r in neum}
sin_maestro = len(eq_h - set(flota)); sin_hive = len(set(flota) - eq_h)
tipos_m = Counter(flota[r['equipo']]['tipo_equipo'] or 'Sin dato' for r in cruz)
cols = [t for t, _ in tipos_m.most_common(6)]
mods = Counter(f"{r['marca_carcasa']} {r['modelo_carcasa']}".strip() for r in cruz)
filas = [m for m, _ in mods.most_common(12)]
mat = Counter((f"{r['marca_carcasa']} {r['modelo_carcasa']}".strip(), flota[r['equipo']]['tipo_equipo'] or 'Sin dato') for r in cruz)
talleres = Counter()
for eq in {r['equipo'] for r in cruz}: talleres[flota[eq]['taller'] or 'Sin dato'] += 1
crit_taller = Counter(flota[r['equipo']]['taller'] or 'Sin dato' for r in crit if r['equipo'] in flota)

# ---------- HTML ----------
def kpi(lbl, val, note='', cls=''):
    return f'<div class="kpi {cls}"><div class="lbl">{lbl}</div><div class="val">{val}</div><div class="note">{note}</div></div>'

def table(head, rows, num=()):
    th = ''.join(f'<th class="{"n" if i in num else ""}">{E(h)}</th>' for i, h in enumerate(head))
    tr = ''.join('<tr>' + ''.join(f'<td class="{"n" if i in num else ""}">{E(str(c))}</td>' for i, c in enumerate(r)) + '</tr>' for r in rows)
    return f'<div class="tw"><table><thead><tr>{th}</tr></thead><tbody>{tr}</tbody></table></div>'

max_cell = max(mat.values()) if mat else 1
def mcell(v):
    a = 0 if not v else 0.12 + 0.6 * v / max_cell
    return f'<td class="n" style="background:color-mix(in srgb, var(--s1) {a*100:.0f}%, transparent)">{fi(v) if v else ""}</td>'
matriz_html = ('<div class="tw"><table class="mx"><thead><tr><th>Modelo de carcasa</th>' + ''.join(f'<th class="n">{E(c)}</th>' for c in cols) + '<th class="n">Total</th></tr></thead><tbody>'
               + ''.join('<tr><td>' + E(f) + '</td>' + ''.join(mcell(mat.get((f, c), 0)) for c in cols) + f'<td class="n"><b>{fi(sum(mat.get((f, c), 0) for c in tipos_m))}</b></td></tr>' for f in filas)
               + '</tbody></table></div>')

proy_txt = f'{fi(MK["proy"])} km' if MK['proy'] else '—'
diff_txt = ('—' if MK['diff'] is None else (f'{f1(abs(MK["diff"]))}% más' if MK['diff'] > 0 else f'{f1(abs(MK["diff"]))}% menos'))
tipo_txt = ', '.join(f'{fi(n)} en {t.lower() if t!="Bus" else "buses"}' for t, n in crit_tipo.most_common())

top_crit = sorted(crit, key=lambda r: r['surco_min_mm'])

doc = f'''<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Informe de neumáticos Hivetire</title>
<meta name="description" content="Informe del estado de los neumáticos instalados en la flota de Viggo según Hivetire, exportación del {fecha(expo['fecha_exportacion'])}.">
<style>
:root{{color-scheme:light;--bg:#f7f6f3;--panel:#ffffff;--fg:#191919;--muted:#666666;--line:#e3e1dc;
--s1:#257de0;--s2:#f47230;--ok:#0aac23;--warn:#fbb315;--crit:#dc3c3d;--na:#cfcfcf;--na-strong:#a8a8a8;--crit-ink:#b42324;--warn-ink:#9a6400}}
@media (prefers-color-scheme:dark){{:root:not([data-theme="light"]){{color-scheme:dark;--bg:#121212;--panel:#1c1c1c;--fg:#efefef;--muted:#9c9c9c;--line:#333;
--s1:#338ced;--s2:#e76624;--na:#4a4a4a;--na-strong:#6f6f6f;--crit-ink:#ff8a8a;--warn-ink:#fbb315}}}}
:root[data-theme="dark"]{{color-scheme:dark;--bg:#121212;--panel:#1c1c1c;--fg:#efefef;--muted:#9c9c9c;--line:#333;--s1:#338ced;--s2:#e76624;--na:#4a4a4a;--na-strong:#6f6f6f;--crit-ink:#ff8a8a;--warn-ink:#fbb315}}
*{{box-sizing:border-box}}
body{{margin:0;background:var(--bg);color:var(--fg);font:15px/1.55 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}}
main{{max-width:960px;margin:0 auto;padding:32px 16px 64px}}
header.cover{{border-bottom:2px solid var(--fg);padding-bottom:18px;margin-bottom:28px}}
.eyebrow{{text-transform:uppercase;letter-spacing:.08em;font-size:12px;color:var(--muted);margin:0 0 6px}}
h1{{font-family:Georgia,"Times New Roman",serif;font-weight:400;font-size:clamp(28px,5vw,40px);line-height:1.15;margin:0 0 10px}}
h2{{font-family:Georgia,"Times New Roman",serif;font-weight:400;font-size:26px;margin:48px 0 6px;padding-top:12px;border-top:1px solid var(--line)}}
h3{{font-size:16px;margin:28px 0 4px}}
.meta{{color:var(--muted);font-size:13px;display:flex;flex-wrap:wrap;gap:4px 18px}}
.meta b{{color:var(--fg);font-weight:600}}
p{{max-width:72ch;margin:8px 0}}
.sub{{color:var(--muted);font-size:13px;margin:0 0 10px}}
.toc{{background:var(--panel);border:1px solid var(--line);border-radius:8px;padding:14px 18px;font-size:14px}}
.toc ol{{margin:6px 0 0;padding-left:20px}} .toc a{{color:var(--fg)}}
.hall{{list-style:none;padding:0;margin:16px 0;display:grid;gap:10px}}
.hall li{{background:var(--panel);border:1px solid var(--line);border-left:4px solid var(--s1);border-radius:6px;padding:10px 14px}}
.hall li.bad{{border-left-color:var(--crit)}} .hall li.warn{{border-left-color:var(--warn)}}
.kpis{{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:10px;margin:16px 0}}
.kpi{{background:var(--panel);border:1px solid var(--line);border-radius:8px;padding:12px 14px}}
.kpi .lbl{{font-size:12px;color:var(--muted)}} .kpi .val{{font-family:Georgia,serif;font-size:28px;font-variant-numeric:tabular-nums;margin:2px 0}}
.kpi .note{{font-size:12px;color:var(--muted)}} .kpi.bad .val{{color:var(--crit-ink)}} .kpi.warn .val{{color:var(--warn-ink)}}
.fig{{background:var(--panel);border:1px solid var(--line);border-radius:8px;padding:14px 16px;margin:12px 0}}
.fig svg{{display:block;width:100%;height:auto;overflow:visible}}
.grid2{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,420px),1fr));gap:12px}}
svg text{{font-size:12px;fill:var(--muted);font-variant-numeric:tabular-nums}} svg text.lab{{fill:var(--fg)}} svg text.val{{fill:var(--fg)}}
svg text.in{{fill:#fff;font-weight:600;font-size:11px}}
svg .grid{{stroke:var(--line)}} svg .base{{stroke:var(--muted)}} svg .ref{{stroke:var(--fg);stroke-dasharray:4 3;stroke-width:1.5}}
.legend{{display:flex;flex-wrap:wrap;gap:6px 16px;font-size:12px;color:var(--muted);margin-bottom:8px}}
.legend i{{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:5px;vertical-align:-1px}}
.tw{{overflow:auto;max-width:100%}}
table{{border-collapse:collapse;width:100%;font-size:13px;font-variant-numeric:tabular-nums}}
th,td{{text-align:left;padding:6px 8px;border-bottom:1px solid var(--line);white-space:nowrap}}
th{{color:var(--muted);font-weight:600;font-size:12px}} .n{{text-align:right}}
table.mx td:first-child{{white-space:normal;min-width:160px}}
.note-box{{font-size:13px;color:var(--muted)}} .note-box li{{margin:4px 0}}
footer{{margin-top:56px;padding-top:12px;border-top:1px solid var(--line);font-size:12px;color:var(--muted)}}
@media print{{body{{background:#fff}} main{{max-width:none;padding:0}} h2{{break-before:page}} .fig,.kpi,table{{break-inside:avoid}} .toc{{display:none}}}}
</style>
</head>
<body>
<main>
<header class="cover">
  <p class="eyebrow">Viggo · Mantenimiento de flota</p>
  <h1>Informe de gestión de neumáticos – Hivetire</h1>
  <div class="meta"><span>Exportación desde SQL: <b>{fecha(expo['fecha_exportacion'])} {expo['fecha_exportacion'][11:16]}</b></span>
  <span>Última medición registrada: <b>{fecha(corte)}</b></span><span>Umbral crítico de surco: <b>{U} mm</b></span></div>
</header>

<nav class="toc" aria-label="Contenido"><b>Contenido</b><ol>
<li><a href="#resumen">Resumen ejecutivo</a></li><li><a href="#flota">Estado de la flota</a></li>
<li><a href="#intervenir">Equipos y neumáticos a intervenir</a></li><li><a href="#prueba">Neumáticos de prueba</a></li>
<li><a href="#maestro">Cruce con el maestro de flota</a></li><li><a href="#notas">Definiciones y supuestos</a></li></ol></nav>

<section id="resumen">
<h2>1. Resumen ejecutivo</h2>
<p>Hivetire registra <b>{fi(K['neum'])}</b> neumáticos instalados en <b>{fi(K['equipos'])}</b> equipos. El surco mínimo promedio es de <b>{f1(K['surco_min'])} mm</b>.</p>
<ul class="hall">
<li class="bad"><b>{fi(K['crit'])} neumáticos</b> ({f1(K['crit_p'])}% de los medidos) tienen el surco mínimo en {U} mm o menos y deben retirarse. Están en <b>{fi(K['eq_crit'])} equipos</b>: {tipo_txt}.</li>
<li class="warn"><b>{fi(K['alert'])} neumáticos</b> ({f1(K['alert_p'])}%) están en alerta, a 2 mm o menos del umbral. Conviene programar su cambio.</li>
<li class="warn"><b>{f1(K['pbaja_p'])}%</b> de los neumáticos con presión registrada ({fi(K['pbaja'])}) ruedan más de 10% bajo la referencia de su talla; {fi(K['palta'])} están más de 10% sobre ella.</li>
<li><b>{fi(K['viejos'])} neumáticos</b> ({f1(K['viejos_p'])}%) no se han medido en más de 90 días o nunca se midieron, así que su estado real puede ser peor que el registrado.</li>
<li>En la prueba <b>Michelin X Coach</b>, los {MK['ncomp']} neumáticos con 20.000 km o más rinden <b>{fi(MK['kmmm'])} km por mm</b>, {diff_txt} que el Goodride GSR1 en el eje delantero ({fi(MK['ref'])} km/mm). Al ritmo actual llegarían a 3 mm con {proy_txt} en promedio.</li>
</ul>
<div class="kpis">
{kpi('Neumáticos instalados', fi(K['neum']), f'en {fi(K["equipos"])} equipos')}
{kpi('Surco mínimo promedio', f1(K['surco_min']) + ' mm', f'surco promedio {f1(K["surco"])} mm')}
{kpi(f'Críticos (≤ {U} mm)', fi(K['crit']), f'{f1(K["crit_p"])}% · {fi(K["eq_crit"])} equipos', 'bad')}
{kpi('En alerta', fi(K['alert']), f'{f1(K["alert_p"])}% de los medidos', 'warn')}
{kpi('Presión baja', fi(K['pbaja']), f'{f1(K["pbaja_p"])}% · alta: {fi(K["palta"])}', 'warn')}
{kpi('Sin medir &gt; 90 días', fi(K['viejos']), f'{f1(K["viejos_p"])}% del parque')}
{kpi('Recauchados (R1–R3)', f1(K['recau_p']) + '%', f'{fi(K["recau"])} neumáticos')}
</div>
</section>

<section id="flota">
<h2>2. Estado de la flota</h2>
<h3>Distribución del surco mínimo</h3>
<p class="sub">Neumáticos por milímetro de surco mínimo (la ranura más gastada).</p>
<div class="fig">{legend([('Crítico', C_CRIT), ('Alerta', C_ALERT), ('OK', C_OK)])}{vbars(hist, ylab='Neumáticos por mm de surco mínimo')}</div>

<h3>Estado del surco por tipo de equipo</h3>
<p class="sub">Porcentaje de neumáticos en cada estado. Tipo inferido por aro y cantidad de neumáticos del equipo.</p>
<div class="fig">{legend([('Crítico', C_CRIT), ('Alerta', C_ALERT), ('OK', C_OK), ('Sin dato', C_NA)])}{stacked(tipos)}</div>
{table(['Tipo', 'Equipos', 'Neumáticos', 'Críticos', 'Alerta', 'OK', 'Sin dato'], [(t, fi(tipo_eq[t]), fi(sum(c.values())), fi(c.get('Crítico', 0)), fi(c.get('Alerta', 0)), fi(c.get('OK', 0)), fi(c.get('Sin dato', 0))) for t, c in tipos], num=(1, 2, 3, 4, 5, 6))}

<div class="grid2">
<div><h3>Presión respecto de su talla</h3><p class="sub">Desviación de la última presión frente a la mediana de su talla.</p>
<div class="fig">{hbars(pres, w_lab=100)}</div></div>
<div><h3>Antigüedad de la última medición</h3><p class="sub">Días desde la última medición de surco hasta el {fecha(corte)}.</p>
<div class="fig">{hbars(rec, w_lab=110)}</div></div>
</div>

<div class="grid2">
<div><h3>Surco mínimo promedio por marca de carcasa</h3><p class="sub">Las 10 marcas con más neumáticos; entre paréntesis, cuántos hay.</p>
<div class="fig">{hbars(marca_rows, w_lab=150)}</div></div>
<div><h3>Etapa de vida</h3><p class="sub">N = nuevo; R1–R3 = número de recauchajes.</p>
{table(['Etapa', 'Neumáticos', '% del parque', 'Surco mín. prom. (mm)'], [(e, fi(n), f1(pct(n, K['neum'])), f1(s)) for e, n, s in etapas], num=(1, 2, 3))}
<h3>Por posición</h3><p class="sub">Posiciones con al menos 20 neumáticos. Pos. 1–2 es el eje direccional.</p>
{table(['Pos.', 'Neumáticos', 'Surco mín. prom. (mm)', 'Desv. presión prom. (%)'], [(p, fi(n), f1(s), f1(d)) for p, n, s, d in pos_rows], num=(0, 1, 2, 3))}
</div></div>
</section>

<section id="intervenir">
<h2>3. Equipos y neumáticos a intervenir</h2>
<p>{fi(eq_crit_tot)} equipos tienen al menos un neumático crítico y {fi(len(riesgo))} tienen algún neumático crítico, en alerta o con presión baja. La tabla muestra los 40 más urgentes, ordenados por cantidad de críticos, luego en alerta y luego con presión baja.</p>
{table(['Equipo', 'Tipo', 'Neum.', 'Críticos', 'Alerta', 'Presión baja', 'Surco mín. (mm)', 'Días desde medición'], [(r['equipo'], r['tipo'], r['n'], r['c'], r['a'], r['pb'], f1(r['smin']), fi(r['dias'])) for r in riesgo[:40]], num=(2, 3, 4, 5, 6, 7))}
<h3>Neumáticos bajo el umbral ({fi(len(crit))})</h3>
<p class="sub">Ordenados por surco mínimo.</p>
{table(['N° neumático', 'Equipo', 'Tipo', 'Pos.', 'Etapa', 'Carcasa / banda', 'Surco mín. (mm)', 'Presión (psi)', 'Medido'], [(r['neumatico'], r['equipo'], r['tipo'], r['posicion'], r['etapa'], r['marca_carcasa'] + ' / ' + r['marca_banda'], f1(r['surco_min_mm']), f1(r['presion_psi']), fecha(r['fecha_surco']) if r['fecha_surco'] else '—') for r in top_crit], num=(3, 6, 7))}
</section>

<section id="prueba">
<h2>4. Neumáticos de prueba</h2>
<h3>Michelin X Coach · eje direccional</h3>
<p>Equipos 5105, 4933, 4935, 4457, 4454 y 4446, posiciones 1 y 2. Los {MK['ncomp']} neumáticos que llevan 20.000 km o más rinden en promedio <b>{fi(MK['kmmm'])} km por mm</b> de surco ({f2(MK['mm1000'])} mm cada 1.000 km), {diff_txt} que la mediana del Goodride GSR1 en el eje delantero. {f'El de menor rendimiento es el {E(peor["serie"])}, con {fi(peor["kmmm"])} km/mm.' if peor else ''}</p>
<div class="kpis">
{kpi('Neumáticos en prueba', fi(MK['n']), f'en {fi(MK["eq"])} equipos')}
{kpi('Km recorridos promedio', fi(MK['km']), f'surco promedio {f1(MK["surco"])} mm')}
{kpi('Km por mm (≥ 20.000 km)', fi(MK['kmmm']), f'{MK["ncomp"]} neumáticos comparables')}
{kpi('Vs. Goodride GSR1', ('+' if (MK['diff'] or 0) > 0 else '') + f1(MK['diff']) + '%', f'GSR1: {fi(MK["ref"])} km/mm (mediana)')}
{kpi('Km proyectados a 3 mm', fi(MK['proy']), 'promedio, ≥ 20.000 km')}
</div>
<div class="fig"><p class="sub" style="margin-top:0">Evolución del surco según km recorridos. Azul: neumáticos con 20.000 km o más; gris: los que aún no llegan.</p>{lineas(resumen)}</div>
<div class="grid2">
<div><h3>Km por mm de cada neumático</h3><p class="sub">Línea punteada: mediana del Goodride GSR1. Naranja: bajo esa mediana; gris: menos de 20.000 km.</p>
<div class="fig">{hbars([(r['serie'], r['kmmm'] or 0, (C_ORANGE if MK['ref'] and r['kmmm'] < MK['ref'] else C_BLUE) if r in comp else 'var(--na-strong)', f"{r['serie']}: {fi(r['kmmm'])} km/mm con {fi(r['km'])} km", fi(r['kmmm'])) for r in resumen], w_lab=90, ref=MK['ref'], ref_lab=f'GSR1 {fi(MK["ref"])}')}</div></div>
<div><h3>Comparación con otros modelos en eje delantero</h3><p class="sub">Mediana de km por mm, buses 315/80R22.5 nuevos con 20.000 a 300.000 km; entre paréntesis, cuántos neumáticos. En naranja, el Michelin X Coach (mediana de los neumáticos de la prueba).</p>
<div class="fig">{hbars(sorted([(f"{b['modelo']} ({b['neumaticos']})", b['km_por_mm_mediana'], C_ORANGE if 'MICHELIN X COACH' in b['modelo'] else C_BLUE, f"{b['modelo']}: mediana {fi(b['km_por_mm_mediana'])} km/mm (p25 {fi(b['km_por_mm_p25'])} – p75 {fi(b['km_por_mm_p75'])})", fi(b['km_por_mm_mediana'])) for b in bench], key=lambda x: -x[1]), w_lab=210)}</div></div>
</div>
<h3>Resumen por neumático</h3>
{table(['Equipo · pos.', 'N° neumático', 'Terminal', 'Mediciones', 'Km', 'Surco inicial', 'Surco actual', 'Km por mm', 'mm / 1.000 km', 'Observado', 'Km proy. a 3 mm'], [(r['serie'], r['neumatico'], r['terminal'], r['n'], fi(r['km']), f1(r['s0']), f1(r['s1']), fi(r['kmmm']), f2(r['mm1000']), f2(r['obs']), fi(r['proy'])) for r in resumen], num=(3, 4, 5, 6, 7, 8, 9, 10))}

<h3>Hankook AH31 · eje direccional</h3>
<p>Los <b>{HK['n']}</b> Hankook AH31 en prueba, en {HK['eq']} equipos (4449, 4451 y 4456), llevan en promedio <b>{fi(HK['km'])} km</b> (máximo {fi(HK['kmmax'])}) y un surco mínimo de <b>{f1(HK['surco'])} mm</b> (entre {f1(HK['smin'])} y {f1(HK['smax'])} mm), con {HK['med']} mediciones en total. Aún no se puede calcular su km por mm: midieron sobre los 15 mm que Hivetire supone para un neumático nuevo. La comparación se agregará cuando lleven 20.000 km o más.</p>
{table(['Equipo · pos.', 'N° neumático', 'Fecha', 'Terminal', 'Km', 'Surco mín. (mm)', 'Presión (psi)'], [(r['serie'], r['neumatico'], fecha(r['fecha']), r['terminal'], fi(r['km']), f1(r['surco_mm']), f1(r['presion_psi'])) for r in sorted(hank, key=lambda r: (r['serie'], r['fecha']))], num=(4, 5, 6))}
</section>

<section id="maestro">
<h2>5. Cruce con el maestro de flota</h2>
<p>El maestro de flota ({E(flota_nombre)}, {fi(len(flota))} equipos) se cruza con Hivetire por N° interno. <b>{fi(len(eq_h & set(flota)))}</b> equipos aparecen en ambos, con {fi(len(cruz))} neumáticos; {fi(sin_maestro)} equipos de Hivetire no están en el maestro y {fi(sin_hive)} del maestro no tienen neumáticos en Hivetire.</p>
<h3>Modelos de carcasa más usados por tipo de equipo</h3>
<p class="sub">Cantidad de neumáticos; tipo de equipo según el maestro. Los 12 modelos más frecuentes.</p>
<div class="fig">{matriz_html}</div>
<h3>Neumáticos críticos por taller</h3>
{table(['Taller', 'Equipos cruzados', 'Neumáticos críticos'], [(t, fi(n), fi(crit_taller.get(t, 0))) for t, n in talleres.most_common()], num=(1, 2))}
</section>

<section id="notas" class="note-box">
<h2>6. Definiciones y supuestos</h2>
<ul>
<li><b>Fuente</b>: vista ope.vw_HiveTireAsignaciones (SQL Viggo), exportada por el PC de René el {fecha(expo['fecha_exportacion'])} a las {expo['fecha_exportacion'][11:16]} ({fi(expo['filas'])} filas). Historial de mediciones: vista ope.V_HiveTireHistorialNeumatico.</li>
<li><b>Estado del surco</b>: según el surco mínimo. Crítico: {U} mm o menos. Alerta: hasta 2 mm sobre el umbral. OK: sobre eso.</li>
<li><b>Presión de referencia</b>: mediana de las lecturas válidas de la misma talla, porque el archivo no trae la presión recomendada. Baja: más de 10% bajo la referencia; alta: más de 10% sobre ella.</li>
<li><b>Tipo de equipo</b> (secciones 1 a 3): inferido. Aro 22,5 = bus; aro 17/17,5 = taxibus; aro 15/16 con 5 o más neumáticos = minibus; con 4 o menos = van. En la sección 5 se usa el tipo del maestro de flota.</li>
<li><b>Datos descartados</b>: presiones fuera de 20–200 psi ({fi(K['pdesc'])} lecturas) y surcos fuera de 0–30 mm ({fi(K['sdesc'])}); quedan como “sin dato”.</li>
<li><b>Km por mm</b>: lo calcula Hivetire como km recorridos ÷ (15 mm − surco actual). Promedios, proyección y comparación usan solo neumáticos con 20.000 km o más. “Observado” = mm perdidos entre la primera y la última medición por cada 1.000 km.</li>
<li><b>Comparación entre modelos</b>: posiciones 1–2, buses 315/80R22.5 nuevos con 20.000 a 300.000 km, última medición de cada neumático.</li>
<li><b>No incluido</b>: costos, motivos de retiro y kilometraje del parque completo.</li>
</ul>
</section>

<footer>Informe generado el {fecha(__import__('datetime').date.today().isoformat())} desde el dashboard de neumáticos Hivetire. Datos al {fecha(expo['fecha_exportacion'])}. Uso interno de Viggo.</footer>
</main>
</body>
</html>'''
open(out, 'w', encoding='utf-8').write(doc)
print('ok', len(doc), 'bytes; criticos', K['crit'], 'equipos', K['eq_crit'], 'michelin kmmm', MK['kmmm'], 'diff', MK['diff'])
