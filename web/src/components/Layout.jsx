import { createElement, useState } from 'react'
import { Menu, Search, X } from 'lucide-react'
import { PAGES } from '../navigation.js'

// L'icône est un composant passé en donnée : createElement l'affiche
function IconeNav({ icone }) {
  return createElement(icone, { size: 17, strokeWidth: 2, 'aria-hidden': true })
}

export function Sidebar({ page, ouvert, onFermer }) {
  return (
    <>
      <nav className={`sidebar ${ouvert ? 'ouvert' : ''}`} aria-label="Navigation principale">
        <div className="logo">
          <span className="logo-marque">DATA·IA</span>
          <span className="logo-sous">Observatoire Maroc</span>
          <button className="icone-btn fermer-menu" onClick={onFermer} aria-label="Fermer le menu">
            <X size={18} />
          </button>
        </div>
        <ul>
          {PAGES.map(({ id, titre, icone, badge }) => (
            <li key={id}>
              <a href={`#/${id}`} className={page === id ? 'actif' : ''} onClick={onFermer}
                aria-current={page === id ? 'page' : undefined}>
                <IconeNav icone={icone} />
                <span>{titre}</span>
                {badge && <span className="nav-badge">{badge}</span>}
              </a>
            </li>
          ))}
        </ul>
        <p className="sidebar-pied">Source : Dreamjob.ma<br />Extraction : Claude Haiku</p>
      </nav>
      {ouvert && <div className="voile" onClick={onFermer} />}
    </>
  )
}

export function Topbar({ titre, onMenu, onRecherche, majLe }) {
  const [q, setQ] = useState('')
  const soumettre = (e) => {
    e.preventDefault()
    onRecherche(q.trim())
  }
  return (
    <header className="topbar">
      <button className="icone-btn burger" onClick={onMenu} aria-label="Ouvrir le menu">
        <Menu size={20} />
      </button>
      <form className="recherche" onSubmit={soumettre} role="search">
        <Search size={16} />
        <input value={q} onChange={(e) => setQ(e.target.value)}
          placeholder="Rechercher une offre, une entreprise, une compétence…" aria-label="Rechercher" />
      </form>
      {majLe && <span className="maj">Mis à jour le {majLe}</span>}
      <h1 className="sr-only">{titre}</h1>
    </header>
  )
}

export function Fil({ titre }) {
  return (
    <div className="fil">
      <span>Observatoire</span> <span className="fil-sep">›</span> <strong>{titre}</strong>
    </div>
  )
}
