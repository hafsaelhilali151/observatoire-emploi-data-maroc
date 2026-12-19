import { Search, X } from 'lucide-react'
import { useApi, formatDate } from '../api.js'
import Filtres from '../components/Filtres.jsx'
import { BadgeNiveau, Carte } from '../components/Widgets.jsx'

/* Page Offres : recherche + filtres + tableau complet */
export default function Offres({ options, filtres, setFiltres, recherche, setRecherche }) {
  const postes = useApi('/postes', { ...filtres, q: recherche, limit: 100 })
  const n = postes.data?.length ?? 0

  return (
    <>
      <Filtres options={options} filtres={filtres} setFiltres={setFiltres}>
        {recherche && (
          <span className="chip chip-recherche">
            <Search size={13} /> « {recherche} »
            <button onClick={() => setRecherche('')} aria-label="Effacer la recherche"><X size={13} /></button>
          </span>
        )}
        {postes.data && <span className="echantillon">{n === 100 ? '100 premières offres' : `${n} offre${n > 1 ? 's' : ''}`}</span>}
      </Filtres>
      <Carte titre="Offres Data/IA" note="Triées de la plus récente à la plus ancienne · lien vers l'annonce d'origine">
        {postes.data && n === 0 && <div className="vide">Aucune offre ne correspond.</div>}
        {n > 0 && (
          <div className="table-wrap">
            <table>
              <thead>
                <tr><th>Poste</th><th>Entreprise</th><th>Ville</th><th>Niveau</th><th>Compétences</th><th>Publié le</th></tr>
              </thead>
              <tbody>
                {postes.data.map((p) => (
                  <tr key={p.posting_id}>
                    <td><a href={p.url} target="_blank" rel="noreferrer">{p.titre}</a>
                      <div className="famille">{p.famille}</div></td>
                    <td>{p.entreprise ?? '-'}</td>
                    <td>{p.villes}</td>
                    <td><BadgeNiveau niveau={p.niveau} /></td>
                    <td className="cell-chips">
                      {p.competences.slice(0, 4).map((c) => <span key={c} className="chip">{c}</span>)}
                      {p.competences.length > 4 && <span className="chip chip-plus">+{p.competences.length - 4}</span>}
                    </td>
                    <td className="num">{formatDate(p.publie_le)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Carte>
    </>
  )
}
