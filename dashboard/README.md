# Dashboard del proyecto

Página de estado publicada en GitHub Pages:
https://crisgallardo.github.io/Salmo_Psal_interactome/

- `estado.json` es la única fuente de las cifras. Solo entra lo que salió de un análisis
  ya corrido; lo que falta se deja en `null` (o en `pendientes`) y la página lo muestra
  como pendiente.
- `scripts/build_dashboard.py` genera `_site/index.html` (solo biblioteca estándar).
  En local: `python scripts/build_dashboard.py --offline` y abrir `_site/index.html`.
- `.github/workflows/pages.yml` lo construye y publica en cada push a `main` que toque
  el dashboard, una vez al día (para re-comprobar las accesiones de NCBI) y a mano desde
  la pestaña Actions.

Para actualizar: edita `estado.json` (cifra y texto que la respalda), cambia
`actualizado` y haz push a `main`.
