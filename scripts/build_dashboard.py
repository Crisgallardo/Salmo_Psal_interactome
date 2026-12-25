#!/usr/bin/env python3
"""Construye el dashboard del proyecto (GitHub Pages) desde dashboard/estado.json.

Uso:
    python scripts/build_dashboard.py            # escribe _site/index.html
    python scripts/build_dashboard.py --offline  # sin comprobar accesiones en NCBI

Solo usa la biblioteca estándar. Las cifras salen de dashboard/estado.json; lo que
ahí vale null se muestra como pendiente, nunca se rellena.
"""

from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import os
import shutil
import subprocess
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "dashboard" / "estado.json"
OUT = ROOT / "_site"
NCBI = "https://api.ncbi.nlm.nih.gov/datasets/v2/genome/accession/{}/dataset_report"

ESTADOS = {"done": "Hecho", "in_progress": "En curso", "todo": "Pendiente"}


def esc(s) -> str:
    return html.escape(str(s), quote=True)


def miles(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def git_commit() -> str | None:
    sha = os.environ.get("GITHUB_SHA")
    if sha:
        return sha[:7]
    try:
        return subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"], cwd=ROOT,
            capture_output=True, text=True, check=True,
        ).stdout.strip()
    except Exception:
        return None


def check_accession(acc: str) -> tuple[bool, str]:
    try:
        with urllib.request.urlopen(NCBI.format(acc), timeout=20) as r:
            rep = json.load(r).get("reports") or []
        if not rep:
            return False, "no encontrada"
        name = rep[0].get("assembly_info", {}).get("assembly_name", "")
        return True, f"accesible · {name}"
    except Exception as e:  # red caída, API cambiada, etc.
        return False, f"no se pudo comprobar ({type(e).__name__})"


# ---------------------------------------------------------------- gráficos SVG

def hbars(rows, width=560, bar_h=22, gap=10, label_w=110, css="s1", unit=""):
    """Barras horizontales de una serie, con etiqueta directa y tooltip."""
    vmax = max(r[1] for r in rows) or 1
    plot_w = width - label_w - 70
    h = len(rows) * (bar_h + gap) - gap
    out = [f'<svg viewBox="0 0 {width} {h}" width="100%" role="img" class="chart-svg">']
    for i, (lab, v, tip) in enumerate(rows):
        y = i * (bar_h + gap)
        w = max(2, v / vmax * plot_w)
        out.append(
            f'<g class="hit" tabindex="0" data-tip="{esc(tip)}">'
            f'<rect x="0" y="{y}" width="{width}" height="{bar_h}" fill="transparent"/>'
            f'<text x="{label_w - 8}" y="{y + bar_h / 2 + 4}" text-anchor="end" class="ax">{esc(lab)}</text>'
            f'<rect x="{label_w}" y="{y}" width="{w:.1f}" height="{bar_h}" rx="4" class="{css}"/>'
            f'<text x="{label_w + w + 6:.1f}" y="{y + bar_h / 2 + 4}" class="val">{miles(v)}{unit}</text></g>'
        )
    out.append("</svg>")
    return "".join(out)


def stacked(segs, width=560, h=26):
    """Una barra apilada; segs = [(etiqueta, valor, clase_css)]."""
    total = sum(s[1] for s in segs)
    x = 0.0
    out = [f'<svg viewBox="0 0 {width} {h}" width="100%" role="img" class="chart-svg">']
    for lab, v, cls in segs:
        w = v / total * width
        out.append(
            f'<g class="hit" tabindex="0" data-tip="{esc(lab)}: {miles(v)} ({v / total:.0%})">'
            f'<rect x="{x + 1:.1f}" y="0" width="{max(1, w - 2):.1f}" height="{h}" rx="4" class="{cls}"/></g>'
        )
        x += w
    out.append("</svg>")
    legend = "".join(
        f'<span class="lg"><i class="sw {cls}"></i>{esc(lab)} <b>{miles(v)}</b></span>'
        for lab, v, cls in segs
    )
    return "".join(out) + f'<div class="legend">{legend}</div>'


def table(headers, rows, num_cols=()):
    th = "".join(f'<th class="{"num" if i in num_cols else ""}">{esc(h)}</th>' for i, h in enumerate(headers))
    body = []
    for r in rows:
        tds = "".join(f'<td class="{"num" if i in num_cols else ""}">{c}</td>' for i, c in enumerate(r))
        body.append(f"<tr>{tds}</tr>")
    return f'<div class="scroll"><table><thead><tr>{th}</tr></thead><tbody>{"".join(body)}</tbody></table></div>'


def pending(titulo, texto):
    return f'<div class="card pending"><span class="pill">Pendiente</span> <b>{esc(titulo)}.</b> <span class="muted">{esc(texto)}</span></div>'


# ---------------------------------------------------------------- página

def build(d: dict, offline: bool) -> str:
    commit = git_commit()
    built = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    repo = d["repo_url"]
    pend = {p["id"]: p for p in d["pendientes"]}

    # Tiles
    tiles = []
    for t in d["tiles"]:
        val = esc(t["valor"]) if t["valor"] is not None else "—"
        cls = "tile card" + ("" if t["valor"] is not None else " empty")
        tiles.append(f'<div class="{cls}"><div class="label">{esc(t["label"])}</div>'
                     f'<div class="value">{val}</div><div class="sub">{esc(t["sub"])}</div></div>')
    n_done = sum(f["estado"] == "done" for f in d["fases"])
    cur = next((f for f in d["fases"] if f["estado"] != "done"), None)
    tiles.append(f'<div class="tile card"><div class="label">Etapas completadas</div>'
                 f'<div class="value">{n_done} de {len(d["fases"])}</div>'
                 f'<div class="sub">en curso: {esc(cur["num"] + " · " + cur["titulo"]) if cur else "—"}</div></div>')

    hallazgos = "".join(f"<li><b>{esc(a)}</b> {esc(b)}</li>" for a, b in d["hallazgos"])

    fases = "".join(
        f'<div class="phase card {f["estado"]}"><div class="top"><span class="num">{esc(f["num"])}</span>'
        f'<h3>{esc(f["titulo"])}</h3></div>'
        f'<div class="status"><span class="dot"></span>{ESTADOS[f["estado"]]}</div>'
        f'<p>{esc(f["texto"])}</p><details><summary>Detalles</summary><p>{esc(f["detalle"])}</p></details></div>'
        for f in d["fases"]
    )

    # Genogrupos
    g = d["genogrupos"]
    geno_bar = stacked([(x["grupo"], x["n"], c) for x, c in zip(g, ("s1", "s2", "s3"))])
    geno_tab = table(["Grupo", "Genomas", "ANI intragrupo (mediana)", "ANI contra el otro genogrupo"],
                     [[esc(x["grupo"]), x["n"], esc(x["ani_intra"]), esc(x["ani_otro"])] for x in g], (1, 2, 3))

    # Pangenoma
    pg = d["pangenoma"]
    pg_chart = hbars([(x["categoria"], x["n"], f'{x["categoria"]} ({x["definicion"]}): {miles(x["n"])} clusters') for x in pg])
    pg_tab = table(["Categoría", "Definición", "Clusters"],
                   [[esc(x["categoria"]), esc(x["definicion"]), miles(x["n"])] for x in pg], (2,))

    # Diferenciales
    df = d["diferenciales"]
    df_bar = stacked([
        ("Reales, solo LF-89", df["reales"]["LF-89"], "s1"),
        ("Reales, solo EM-90", df["reales"]["EM-90"], "s2"),
        ("Ortólogos divergentes (descartados)", df["ortologos_divergentes"], "neutral"),
    ])
    sup_tab = table(["Proteína", "Sistema", "Presente en", "Ausente en"],
                    [[esc(x["proteina"]), esc(x["sistema"]),
                      f'<span class="tag {"t1" if x["presente"] == "LF-89" else "t2"}">{esc(x["presente"])}</span>',
                      esc(x["ausente"])] for x in d["superficie_diferencial"]])

    # Surfaceome
    sf = d["surfaceome"]
    sf_chart = hbars([(x["clase"], x["n"], f'{x["clase"]} ({x["regla"]}): {miles(x["n"])} proteínas distintas')
                      for x in sf["proteinas"]], label_w=170)
    cc = sf["clusters_conservacion"]
    sf_bar = stacked([(x["tipo"], x["n"], c) for x, c in zip(cc, ("s3", "s1", "s2", "neutral"))])
    sf_tab = table(["Clase", "Proteínas distintas", "Clusters"],
                   [[esc(x["clase"]), miles(x["n"]), miles(sf["clusters_clase"][x["clase"]])] for x in sf["proteinas"]], (1, 2))
    tabla_url = f'{repo}/blob/main/{sf["tabla"]}'

    # Receptores del salmón
    rc = d["receptores"]
    rc_embudo = table(["Etapa", "Entradas"], [[esc(a), miles(n)] for a, n in rc["embudo"]], (1,))
    rc_chart = hbars([(f, n, f"{f}: {n} · {ej}") for f, n, ej in rc["tier0"]], label_w=150, bar_h=18, gap=6)
    rc_tab = table(["Familia", "n", "Ejemplos"], [[esc(f), n, esc(ej)] for f, n, ej in rc["tier0"]], (1,))
    rc_links = " · ".join(f'<a href="{repo}/blob/main/{esc(t)}">{esc(t)}</a>' for t in rc["tablas"])

    # Co-folding
    cf = d["cofolding"]
    arms_tab = table(["Brazo", "Pares", "Semillas", "Predicciones", "Corridas", "Rol"],
                     [[f'<b>{esc(a["brazo"])}</b>', miles(a["pares"]), a["semillas"], miles(a["pares"] * a["semillas"]),
                       '<span class="muted">0</span>', f'<span class="note">{esc(a["rol"])}</span>'] for a in cf["brazos"]],
                     (1, 2, 3, 4))
    arms_chart = hbars([(a["brazo"], a["pares"] * a["semillas"],
                         f'{a["brazo"]}: {miles(a["pares"])} pares × {a["semillas"]} semilla(s), planificado')
                        for a in cf["brazos"]], css="plan", unit=" plan.")

    # Entradas
    ent_rows = []
    for e in d["entradas"]:
        if e.get("accesion") and e.get("check") == "genome":
            if offline:
                ok, msg = None, "no comprobada (build offline)"
            else:
                ok, msg = check_accession(e["accesion"])
            mark = {True: '<span class="ok">●</span>', False: '<span class="bad">●</span>', None: '<span class="muted">○</span>'}[ok]
            ent_rows.append(f'<li>{mark} {esc(e["nombre"])} (<a href="https://www.ncbi.nlm.nih.gov/datasets/genome/{esc(e["accesion"])}/">{esc(e["accesion"])}</a>): {esc(msg)}</li>')
        else:
            ent_rows.append(f'<li><span class="muted">○</span> {esc(e["nombre"])}: {esc(e.get("estado", ""))}</li>')

    abiertas = "".join(f"<li>{esc(x)}</li>" for x in d["decisiones_abiertas"])
    resueltas = "".join(f"<li>{esc(x)}</li>" for x in d["decisiones_resueltas"])
    commit_html = f' desde <a href="{repo}/commit/{commit}">{commit}</a>' if commit else ""

    return TEMPLATE.format(
        titulo=esc(d["titulo"]), lema=esc(d["lema"]), resumen=d["resumen"],
        actualizado=esc(d["actualizado"]), built=built, commit=commit_html, computo=esc(d["computo"]),
        tiles="".join(tiles), hallazgos=hallazgos, fases=fases,
        geno_bar=geno_bar, geno_tab=geno_tab, pg_chart=pg_chart, pg_tab=pg_tab,
        df_aparentes=df["aparentes"], df_div=df["ortologos_divergentes"],
        df_reales=sum(df["reales"].values()), df_bar=df_bar, sup_tab=sup_tab,
        sup_desc=esc(d["superficie_descartados"]),
        sf_chart=sf_chart, sf_bar=sf_bar, sf_tab=sf_tab, sf_total=miles(sf["total_proteinas"]),
        sf_seqs=miles(sf["secuencias"]), sf_clusters=miles(sum(x["n"] for x in cc)),
        sf_tabla=esc(sf["tabla"]), sf_tabla_url=esc(tabla_url),
        rc_embudo=rc_embudo, rc_chart=rc_chart, rc_tab=rc_tab, rc_links=rc_links,
        p_receptores=pending(pend["receptores"]["titulo"], pend["receptores"]["texto"]),
        cf_estado=esc(cf["estado"]), arms_chart=arms_chart, arms_tab=arms_tab,
        cf_costo=esc(cf["costo_medido"]), cf_aviso=esc(cf["aviso_costo"]),
        p_cofold=pending(pend["cofold"]["titulo"], pend["cofold"]["texto"]),
        p_epitopos=pending(pend["epitopos"]["titulo"], pend["epitopos"]["texto"]),
        p_candidatos=pending(pend["candidatos"]["titulo"], pend["candidatos"]["texto"]),
        entradas="".join(ent_rows), abiertas=abiertas, resueltas=resueltas,
        n_resueltas=len(d["decisiones_resueltas"]), repo=repo, protocolo=esc(d["protocolo_url"]),
    )


TEMPLATE = """<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{titulo}</title>
<style>
:root {{
  color-scheme: light;
  --surface-0: #f6f5f2; --surface-1: #fcfcfb; --border: #e3e1db;
  --text-primary: #191919; --text-secondary: #52514e; --text-muted: #77756f;
  --track: #e6e4de; --neutral: #b9b6ad;
  --series-1: #257de0; --series-2: #f47230; --series-3: #00b894;
  --done: #008a17; --bad: #c62828; --link: #1c5cab;
}}
@media (prefers-color-scheme: dark) {{
  :root:where(:not([data-theme="light"])) {{
    color-scheme: dark;
    --surface-0: #121211; --surface-1: #1a1a19; --border: #2e2e2c;
    --text-primary: #efefef; --text-secondary: #c3c2b7; --text-muted: #9a988f;
    --track: #383835; --neutral: #5c5b57;
    --series-1: #338ced; --series-2: #e76624; --series-3: #00a888;
    --done: #0aac23; --bad: #eb6263; --link: #86b6ef;
  }}
}}
* {{ box-sizing: border-box; }}
body {{ margin: 0; background: var(--surface-0); color: var(--text-primary);
  font: 15px/1.5 system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; }}
a {{ color: var(--link); }}
main {{ max-width: 1120px; margin: 0 auto; padding: 32px 16px 64px; }}
header h1 {{ margin: 0; font-size: 28px; letter-spacing: -0.01em; }}
header p {{ margin: 4px 0 0; color: var(--text-secondary); }}
header .tagline {{ margin: 6px 0 0; font-size: 18px; font-style: italic; color: var(--text-primary); }}
.nav {{ margin-top: 10px; font-size: 14px; }}
.updated {{ font-size: 13px; color: var(--text-muted); margin-top: 10px; }}
section {{ margin-top: 36px; }}
h2 {{ font-size: 17px; margin: 0 0 4px; }}
h3 {{ font-size: 15px; margin: 18px 0 6px; }}
.lede {{ margin: 0 0 12px; color: var(--text-secondary); font-size: 14px; max-width: 820px; }}
.card {{ background: var(--surface-1); border: 1px solid var(--border); border-radius: 10px; }}
.tiles {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(165px, 1fr)); gap: 12px; margin-top: 24px; }}
.tile {{ padding: 16px; min-width: 0; }}
.tile .label {{ font-size: 13px; color: var(--text-secondary); }}
.tile .value {{ font-size: 30px; font-weight: 600; font-variant-numeric: tabular-nums; margin-top: 2px; }}
.tile.empty .value {{ color: var(--text-muted); }}
.tile .sub {{ font-size: 13px; color: var(--text-muted); }}
.findings {{ padding: 14px 16px; margin-top: 12px; }}
.findings .head {{ font-weight: 600; }}
.findings ul {{ margin: 6px 0 0; padding-left: 18px; font-size: 14px; color: var(--text-secondary); }}
.findings li + li {{ margin-top: 4px; }}
.findings b {{ color: var(--text-primary); }}
.phases {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(230px, 1fr)); gap: 12px; }}
.phase {{ padding: 14px 16px; min-width: 0; }}
.phase .top {{ display: flex; align-items: baseline; gap: 8px; }}
.phase .num {{ font-size: 12px; color: var(--text-muted); font-variant-numeric: tabular-nums; }}
.phase h3 {{ margin: 0; font-size: 15px; }}
.phase .status {{ display: inline-flex; align-items: center; gap: 6px; font-size: 12px; color: var(--text-secondary); margin-top: 6px; }}
.phase .dot {{ width: 10px; height: 10px; border-radius: 50%; border: 2px solid var(--track); }}
.phase.done .dot {{ border-color: var(--done); background: var(--done); }}
.phase.in_progress .dot {{ border-color: var(--series-1); background: var(--series-1); }}
.phase.in_progress {{ border-color: var(--series-1); }}
.phase p {{ margin: 6px 0 0; font-size: 13px; color: var(--text-secondary); }}
.phase details {{ margin-top: 8px; font-size: 12px; }}
.phase details p {{ font-size: 12px; color: var(--text-muted); }}
.panel {{ padding: 16px; margin-top: 12px; }}
.grid2 {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(320px, 1fr)); gap: 12px; }}
.chart-svg {{ display: block; max-width: 640px; overflow: visible; }}
.chart-svg .ax {{ font-size: 12px; fill: var(--text-secondary); }}
.chart-svg .val {{ font-size: 12px; fill: var(--text-primary); font-variant-numeric: tabular-nums; }}
.s1 {{ fill: var(--series-1); background: var(--series-1); }}
.s2 {{ fill: var(--series-2); background: var(--series-2); }}
.s3 {{ fill: var(--series-3); background: var(--series-3); }}
.neutral {{ fill: var(--neutral); background: var(--neutral); }}
.plan {{ fill: none; stroke: var(--series-1); stroke-width: 1.5; stroke-dasharray: 4 3; }}
.hit:hover rect:not([fill]), .hit:focus rect:not([fill]) {{ opacity: .8; }}
.legend {{ display: flex; flex-wrap: wrap; gap: 14px; margin-top: 8px; font-size: 13px; color: var(--text-secondary); }}
.lg b {{ color: var(--text-primary); font-variant-numeric: tabular-nums; }}
.sw {{ display: inline-block; width: 10px; height: 10px; border-radius: 3px; margin-right: 6px; vertical-align: -1px; }}
.scroll {{ overflow-x: auto; }}
table {{ width: 100%; border-collapse: collapse; font-size: 14px; }}
th, td {{ text-align: left; padding: 9px 12px; border-bottom: 1px solid var(--border); vertical-align: middle; }}
th {{ font-size: 12px; font-weight: 600; color: var(--text-secondary); text-transform: uppercase; letter-spacing: .04em; }}
tr:last-child td {{ border-bottom: 0; }}
td.num, th.num {{ text-align: right; font-variant-numeric: tabular-nums; }}
details.tv {{ margin-top: 10px; font-size: 13px; }}
.note, .muted {{ color: var(--text-muted); }}
.note {{ font-size: 12px; }}
.small {{ font-size: 13px; color: var(--text-secondary); max-width: 820px; }}
.tag {{ font-size: 11px; border: 1px solid var(--border); border-radius: 999px; padding: 1px 8px; color: var(--text-primary); }}
.tag.t1 {{ border-color: var(--series-1); }} .tag.t2 {{ border-color: var(--series-2); }}
.pending {{ padding: 12px 16px; margin-top: 10px; font-size: 14px; border-style: dashed; }}
.pill {{ font-size: 11px; text-transform: uppercase; letter-spacing: .05em; border: 1px solid var(--border);
  border-radius: 999px; padding: 1px 8px; color: var(--text-muted); margin-right: 4px; }}
.warn {{ padding: 12px 16px; margin-top: 10px; font-size: 13px; color: var(--text-secondary); border-left: 3px solid var(--series-2); }}
.ok {{ color: var(--done); }} .bad {{ color: var(--bad); }}
ul.plain {{ list-style: none; padding-left: 0; font-size: 14px; }} ul.plain li {{ margin: 4px 0; }}
footer {{ margin-top: 40px; font-size: 13px; color: var(--text-muted); }}
#tip {{ position: fixed; pointer-events: none; background: var(--text-primary); color: var(--surface-0);
  font-size: 12px; padding: 5px 8px; border-radius: 6px; opacity: 0; transition: opacity .1s; max-width: 280px; z-index: 9; }}
@media (max-width: 420px) {{ .tiles {{ grid-template-columns: 1fr 1fr; gap: 8px; }} .tile .value {{ font-size: 24px; }} }}
</style>
</head>
<body>
<main>
<header>
  <h1>{titulo}</h1>
  <p class="tagline">{lema}</p>
  <p>{resumen}</p>
  <div class="updated">Datos al {actualizado} · página construida {built}{commit} · {computo}</div>
  <div class="nav">Ir a: <a href="#fases">Etapas</a> · <a href="#genogrupos">Genogrupos</a> · <a href="#pangenoma">Pangenoma</a> ·
    <a href="#surfaceome">Surfaceome</a> · <a href="#receptores">Receptores</a> · <a href="#cofolding">Co-folding</a> · <a href="#candidatos">Candidatos</a> ·
    <a href="#decisiones">Decisiones</a></div>
</header>

<div class="tiles">{tiles}</div>

<div class="findings card">
  <div class="head">Hallazgos hasta ahora</div>
  <ul>{hallazgos}</ul>
</div>

<section id="fases">
  <h2>Etapas</h2>
  <p class="lede">Plan en cuatro pasos. El paso 1 (pangenoma y surfaceome) se divide en sus subetapas; lo marcado como pendiente aún no se ha corrido.</p>
  <div class="phases">{fases}</div>
</section>

<section id="genogrupos">
  <h2>Genogrupos LF-89 y EM-90</h2>
  <p class="lede">Asignación por ANI todos contra todos (skani) sobre los 93 ensambles RefSeq, anclada en la cepa tipo ATCC VR-1361 y no en el campo de cepa de NCBI.</p>
  <div class="card panel">
    {geno_bar}
    <details class="tv"><summary>Tabla</summary>{geno_tab}</details>
  </div>
</section>

<section id="pangenoma">
  <h2>Pangenoma</h2>
  <p class="lede">Clusters de MMseqs2 al 90% de identidad. Frecuencias calculadas sobre los 92 genomas chilenos (sin el externo de Nueva Zelanda).</p>
  <div class="grid2">
    <div class="card panel">
      <h3 style="margin-top:0">Clusters por categoría de frecuencia</h3>
      {pg_chart}
      <details class="tv"><summary>Tabla</summary>{pg_tab}</details>
    </div>
    <div class="card panel">
      <h3 style="margin-top:0">Diferenciales entre genogrupos</h3>
      <p class="small">{df_aparentes} clusters parecían específicos de un genogrupo al 90%. Re-clusterizados al 50%, {df_div} tenían ortólogo divergente en el otro: quedan {df_reales} ausencias reales.</p>
      {df_bar}
    </div>
  </div>
</section>

<section id="surfaceome">
  <h2>Surfaceome y secretoma</h2>
  <p class="lede">Proteínas expuestas o secretadas del patógeno, que son el lado bacteriano del co-folding. Localización predicha con TMbed sobre las {sf_seqs} secuencias distintas de los 93 proteomas RefSeq.</p>
  <div class="grid2">
    <div class="card panel">
      <h3 style="margin-top:0">{sf_total} proteínas de superficie o secretadas</h3>
      {sf_chart}
      <details class="tv"><summary>Tabla</summary>{sf_tab}</details>
    </div>
    <div class="card panel">
      <h3 style="margin-top:0">{sf_clusters} clusters de superficie por conservación</h3>
      <p class="small">Cada cluster del pangenoma toma la clase mayoritaria de sus miembros. Los core en ambos genogrupos son el conjunto de partida del co-folding.</p>
      {sf_bar}
      <p class="note">Tabla de los clusters core y específicos: <a href="{sf_tabla_url}">{sf_tabla}</a>.</p>
    </div>
  </div>
  <div class="card panel">
    <h3 style="margin-top:0">Diferenciales de superficie que resisten la validación al 50%</h3>
    {sup_tab}
    <p class="note">{sup_desc}</p>
  </div>
</section>

<section id="receptores">
  <h2>Receptores del salmón</h2>
  <p class="lede">Lado del hospedador: receptores inmunes y de adhesión expuestos al exterior, curados desde UniProt. Casi toda la anotación del salmón es automática (161 de 90.179 entradas revisadas).</p>
  <div class="grid2">
    <div class="card panel">
      <h3 style="margin-top:0">Embudo de curación</h3>
      {rc_embudo}
    </div>
    <div class="card panel">
      <h3 style="margin-top:0">Panel tier-0 por familia (32 receptores)</h3>
      {rc_chart}
      <details class="tv"><summary>Tabla</summary>{rc_tab}</details>
      <p class="note">Tablas: {rc_links}.</p>
    </div>
  </div>
  {p_receptores}
</section>

<section id="cofolding">
  <h2>Co-folding con Boltz-2</h2>
  <p class="lede">{cf_estado} Diseño escalonado: cribado con una semilla sobre dominios, confirmación con tres semillas de los mejores, y pares aleatorios como distribución nula para fijar los umbrales de ipTM y PAE.</p>
  <div class="card panel">
    <h3 style="margin-top:0">Predicciones planificadas por brazo</h3>
    {arms_chart}
    <p class="note">Contorno punteado = planificado, sin corridas.</p>
    <details class="tv" open><summary>Tabla</summary>{arms_tab}</details>
  </div>
  <div class="card warn"><b>Costo.</b> {cf_costo} {cf_aviso}</div>
  {p_cofold}
  {p_epitopos}
</section>

<section id="candidatos">
  <h2>Lista corta de antígenos</h2>
  <p class="lede">Score compuesto de cinco criterios: interacción con receptores del salmón, exposición en superficie, conservación y diferencias entre genogrupos, inmunogenicidad predicha y expresión durante la infección.</p>
  {p_candidatos}
</section>

<section id="entradas">
  <h2>Datos de entrada</h2>
  <p class="lede">Accesiones comprobadas contra NCBI Datasets en cada construcción de la página.</p>
  <ul class="plain">{entradas}</ul>
</section>

<section id="decisiones">
  <h2>Decisiones abiertas</h2>
  <ul class="small">{abiertas}</ul>
  <details class="small"><summary>Decisiones resueltas ({n_resueltas})</summary><ul>{resueltas}</ul></details>
</section>

<footer>
  Construida desde el repositorio por <code>scripts/build_dashboard.py</code> a partir de <code>dashboard/estado.json</code>, en cada push a <code>main</code>.
  <a href="{repo}">Repositorio</a> · <a href="{protocolo}">Protocolo computacional</a>
</footer>
</main>
<div id="tip" role="tooltip"></div>
<script>
(function () {{
  var tip = document.getElementById('tip');
  function show(e) {{
    var g = e.target.closest('[data-tip]'); if (!g) return;
    tip.textContent = g.getAttribute('data-tip'); tip.style.opacity = 1;
    var r = g.getBoundingClientRect();
    var x = e.clientX || (r.left + r.width / 2), y = e.clientY || r.top;
    tip.style.left = Math.min(x + 12, window.innerWidth - 290) + 'px'; tip.style.top = (y - 34) + 'px';
  }}
  function hide() {{ tip.style.opacity = 0; }}
  document.querySelectorAll('[data-tip]').forEach(function (g) {{
    g.addEventListener('mousemove', show); g.addEventListener('focus', show);
    g.addEventListener('mouseleave', hide); g.addEventListener('blur', hide);
  }});
}})();
</script>
</body>
</html>
"""


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--offline", action="store_true", help="no consultar NCBI")
    ap.add_argument("--out", type=Path, default=OUT)
    args = ap.parse_args()
    d = json.loads(DATA.read_text(encoding="utf-8"))
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "index.html").write_text(build(d, args.offline), encoding="utf-8")
    shutil.copy(DATA, args.out / "estado.json")
    (args.out / ".nojekyll").touch()
    print(f"OK: {args.out / 'index.html'}")


if __name__ == "__main__":
    main()
