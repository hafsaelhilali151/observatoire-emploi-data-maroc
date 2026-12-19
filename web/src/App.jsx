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
          {erreur ? (
            <div className="vide">Impossible de joindre l'API ({erreur}). Vérifie qu'elle tourne :
              <code> uvicorn api.main:app --port 8000</code></div>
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
