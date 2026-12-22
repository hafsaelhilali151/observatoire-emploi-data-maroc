import { useMemo } from 'react'
import { useApi, PETIT_ECHANTILLON, SERIES } from '../api.js'
import { Tendances, TopCompetences } from '../components/Charts.jsx'
import Filtres from '../components/Filtres.jsx'
import { Carte, Echantillon, ListeVariations } from '../components/Widgets.jsx'

export default function Competences({ options, filtres, setFiltres, ordreGlobal }) {
  const competences = useApi('/competences', { ...filtres, limit: 20 })
  const tendances = useApi('/tendances', { ...filtres, mois: 3, top: 5 })
  const variations = useApi('/variations', { ...filtres, top: 12 })
  const total = competences.data?.total_postes

  // Une compétence du top 8 global garde toujours la même couleur ; les autres prennent un emplacement libre
  const couleurDe = useMemo(() => {
    const visibles = [...new Set((tendances.data ?? []).map((d) => d.competence))]
    const slots = {}
    for (const c of visibles) {
      const i = ordreGlobal.indexOf(c)
      if (i >= 0 && i < SERIES.length) slots[c] = i
    }
    const libres = SERIES.map((_, i) => i).filter((i) => !Object.values(slots).includes(i))
    for (const c of visibles) if (!(c in slots)) slots[c] = libres.shift()
    return (c) => (slots[c] != null ? `var(${SERIES[slots[c]]})` : 'var(--series-muted)')
  }, [ordreGlobal, tendances.data])

  return (
    <>
      <Filtres options={options} filtres={filtres} setFiltres={setFiltres}>
        <Echantillon total={total} seuil={PETIT_ECHANTILLON} />
      </Filtres>
      {total === 0 && <div className="vide">Aucun poste ne correspond à ces filtres.</div>}
      {total > 0 && (
        <div className="grille-2">
          <Carte titre="Compétences les plus demandées" note={`Nombre de postes · part des ${total} postes`}
            className="haute">
            <TopCompetences data={competences.data.competences} total={total} />
          </Carte>
          <div className="pile">
            <Carte titre="Évolution des 5 compétences principales"
              note="Part des postes du mois qui demandent la compétence · 3 derniers mois">
              {total >= PETIT_ECHANTILLON
                ? tendances.data && <Tendances data={tendances.data} couleurDe={couleurDe} />
                : <div className="vide">Pas assez de postes ({total}) pour une tendance fiable. Élargis les filtres.</div>}
              <p className="note couverture">
                Collecte quotidienne depuis le 8 oct. 2026 : octobre et le mois en cours sont partiels. La part reste comparable
                d'un mois à l'autre.
              </p>
            </Carte>
            <Carte titre="En hausse / en baisse" note="Part des postes du dernier mois · écart en points vs le mois précédent">
              {variations.data && <ListeVariations data={variations.data} />}
            </Carte>
          </div>
        </div>
      )}
    </>
  )
}
