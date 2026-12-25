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

Estado de la publicación (revisado el 2026-12-25, 18:35 UTC):

- [x] GitHub Pages activado en el repositorio.
- [x] Merge del PR del dashboard
      ([#2](https://github.com/Crisgallardo/Salmo_Psal_interactome/pull/2)).
- [x] El workflow `Dashboard (GitHub Pages)` construye y publica sin errores; la URL
      muestra el dashboard.
- [ ] **Source de Pages = GitHub Actions.** Sigue en *Deploy from a branch*: en cada push
      a `main` corren dos publicaciones a la vez (la del README por Jekyll y la del
      dashboard) y la que termina última queda en la URL. Cambiarlo en
      [Settings → Pages](https://github.com/Crisgallardo/Salmo_Psal_interactome/settings/pages).
      Si la URL vuelve a mostrar el README, relanzar el workflow desde la pestaña Actions.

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
