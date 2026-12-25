# Salmo_Psal_interactome

Análisis estructural de interacciones entre proteínas de *Salmo salar* y *Piscirickettsia salmonis*,
orientado a priorizar candidatos para el desarrollo de una vacuna recombinante en salmón del Atlántico.

## Estado

🔬 **En ejecución.** Pasos 1 (pangenoma y surfaceome de *P. salmonis*) y 2 (curación de
receptores de *S. salar*) documentados en
[`docs/protocolo_computacional.md`](docs/protocolo_computacional.md); co-folding, epítopos
y lista corta de candidatos aún pendientes.

## Dashboard

📊 https://crisgallardo.github.io/Salmo_Psal_interactome/

Página de estado generada por [`scripts/build_dashboard.py`](scripts/build_dashboard.py)
desde [`dashboard/estado.json`](dashboard/estado.json), única fuente de sus cifras. Solo
muestra resultados ya corridos; lo demás aparece como pendiente.

Estado de la publicación (revisado el 2026-12-25):

- [x] GitHub Pages activado en el repositorio.
- [ ] **Source de Pages = GitHub Actions.** Hoy está en *Deploy from a branch*, por eso la
      URL muestra este README y no el dashboard. Cambiarlo en
      [Settings → Pages](https://github.com/Crisgallardo/Salmo_Psal_interactome/settings/pages).
- [ ] Merge del PR del dashboard
      ([#2](https://github.com/Crisgallardo/Salmo_Psal_interactome/pull/2)), que trae el
      workflow `.github/workflows/pages.yml`. Al integrarse, el workflow construye y
      publica la página; también se puede lanzar a mano desde la pestaña Actions.

## Estructura

```
data/       datos de entrada (no versionados; origen documentado en data/README.md)
scripts/    código del análisis
results/    salidas (no versionadas, salvo las tablas resumen)
docs/       documentación y decisiones del proyecto
dashboard/  datos del dashboard de GitHub Pages
```

## Licencia

GPL-3.0, ver [`LICENSE`](LICENSE).
