import { useEffect, useState } from 'react'
import { formatDate, useApi } from './api.js'
import { Fil, Sidebar, Topbar } from './components/Layout.jsx'
import { PAGES } from './navigation.js'
import TableauDeBord from './pages/TableauDeBord.jsx'
import Competences from './pages/Competences.jsx'
import Villes from './pages/Villes.jsx'
import Offres from './pages/Offres.jsx'
import Assistant from './pages/Assistant.jsx'
import Methodologie from './pages/Methodologie.jsx'
import './App.css'

// Navigation par l'adresse (#/competences) : le bouton "retour" du navigateur fonctionne
function usePage() {
  const lire = () => {
    const id = window.location.hash.replace('#/', '')
    return PAGES.some((p) => p.id === id) ? id : 'tableau'
  }
  const [page, setPage] = useState(lire)
  useEffect(() => {
    const maj = () => { setPage(lire()); window.scrollTo(0, 0) }
    window.addEventListener('hashchange', maj)
    return () => window.removeEventListener('hashchange', maj)
  }, [])
  return page
}

const SANS_FILTRE = { famille: '', niveau: '', ville: '' }

export default function App() {
  const page = usePage()
  const [menuOuvert, setMenuOuvert] = useState(false)
  const [filtres, setFiltres] = useState(SANS_FILTRE) // partagés entre les pages
  const [recherche, setRecherche] = useState('')

  const kpis = useApi('/kpis')
  const options = useApi('/filtres')
  const global = useApi('/competences', { limit: 50 }) // ordre global -> couleurs stables

  const erreur = kpis.erreur || options.erreur
  const titre = PAGES.find((p) => p.id === page).titre

  // Hébergement gratuit : l'API se met en veille et met ~30 s à se réveiller.
  // Si les chiffres n'arrivent pas après 3 s, on prévient le visiteur au lieu d'afficher une page vide.
  const [lent, setLent] = useState(false)
  useEffect(() => {
    const t = setTimeout(() => setLent(true), 3000)
    return () => clearTimeout(t)
  }, [])
  const reveil = lent && !kpis.data && !erreur
  const opts = options.data ?? { familles: [], niveaux: [], villes: [] }
  const commun = { options: opts, filtres, setFiltres }

  const rechercher = (q) => {
    setRecherche(q)
    window.location.hash = '#/offres'
  }

  return (
    <div className="app">
      <Sidebar page={page} ouvert={menuOuvert} onFermer={() => setMenuOuvert(false)} />
      <div className="principal">
        <Topbar titre={titre} onMenu={() => setMenuOuvert(true)} onRecherche={rechercher}
          majLe={kpis.data ? formatDate(kpis.data.calcule_le) : null} />
        <main className="contenu">
          <Fil titre={titre} />
          {reveil && (
            <div className="echantillon faible" role="status">
              Le serveur se réveille (hébergement gratuit, mise en veille après 15 min sans visite) :
              les données arrivent dans 30 secondes environ…
            </div>
          )}
          {erreur ? (
            <div className="vide">Impossible de joindre l'API ({erreur}). Réessaie dans un instant ;
              en local, vérifie qu'elle tourne : <code>uvicorn api.main:app --port 8000</code></div>
          ) : (
            <>
              {page === 'tableau' && <TableauDeBord kpis={kpis.data} {...commun} />}
              {page === 'competences' && (
                <Competences {...commun} ordreGlobal={(global.data?.competences ?? []).map((c) => c.competence)} />
              )}
              {page === 'villes' && <Villes {...commun} />}
              {page === 'offres' && <Offres {...commun} recherche={recherche} setRecherche={setRecherche} />}
              {page === 'assistant' && <Assistant />}
              {page === 'methodo' && <Methodologie />}
            </>
          )}
        </main>
      </div>
    </div>
  )
}
