import { useApi, PETIT_ECHANTILLON } from '../api.js'
import { TopCompetences } from '../components/Charts.jsx'
import Filtres from '../components/Filtres.jsx'
import { BarreSegmentee, Carte, Echantillon, ListeJauges } from '../components/Widgets.jsx'

/* Page Villes : classement des villes, puis zoom sur la ville choisie */
export default function Villes({ options, filtres, setFiltres }) {
  const villes = useApi('/villes', { famille: filtres.famille, niveau: filtres.niveau })
  const ville = filtres.ville || villes.data?.[0]?.ville || ''
  const competences = useApi('/competences', { ...filtres, ville, limit: 10 })
  const familles = useApi('/familles', { niveau: filtres.niveau, ville, top: 5 })
  const totalVilles = (villes.data ?? []).reduce((a, v) => a + v.nb_postes, 0)
  const total = competences.data?.total_postes

  return (
    <>
      <Filtres options={options} filtres={filtres} setFiltres={setFiltres}>
        <Echantillon total={total} seuil={PETIT_ECHANTILLON} />
      </Filtres>
      <div className="grille-2">
        <Carte titre="Classement des villes" note="Nombre de postes · part du total · cliquer pour zoomer">
          {villes.data && (
            <div className="villes-cliquables">
              {villes.data.map((v) => (
                <button key={v.ville} className={`ville-btn ${v.ville === ville ? 'actif' : ''}`}
                  onClick={() => setFiltres((f) => ({ ...f, ville: v.ville }))}>
                  <ListeJauges data={[v]} cle="ville" total={totalVilles}
                    max={villes.data[0].nb_postes} />
                </button>
              ))}
            </div>
          )}
        </Carte>
        <div className="pile">
          <Carte titre={`Compétences demandées à ${ville}`} note={total ? `Sur ${total} postes` : null}>
            {competences.data && total > 0 && <TopCompetences data={competences.data.competences} total={total} />}
          </Carte>
          <Carte titre={`Types de postes à ${ville}`}>
            {familles.data && <BarreSegmentee data={familles.data} cle="famille" ordre={options.familles} />}
          </Carte>
        </div>
      </div>
    </>
  )
}
