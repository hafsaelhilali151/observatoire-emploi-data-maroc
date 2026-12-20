# Dashboard (React + Vite + Recharts)

Interface de l'observatoire. Elle appelle l'API FastAPI via le proxy Vite (`/api` → `http://localhost:8000`).

```bash
npm install
npm run dev      # http://localhost:5173
npm run lint
npm run build
```

- `src/pages/` : une page par entrée du menu (tableau de bord, compétences, villes, offres, assistant, méthodologie)
- `src/components/` : mise en page, filtres, graphiques Recharts et widgets
- `src/index.css` : jetons de couleur (modes clair et sombre)
