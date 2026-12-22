import {
  useApi, formatMois, formatPct, NIVEAUX_COURTS, ORDRE_NIVEAUX, PETIT_ECHANTILLON,
} from '../api.js'
import { AireSemaines, Sparkline } from '../components/Charts.jsx'
import Filtres from '../components/Filtres.jsx'
import {
  BarreSegmentee, Carte, Echantillon, Frise, ListeJauges, ListeOffres, ListeVariations, Tuile,
} from '../components/Widgets.jsx'

export default function TableauDeBord({ kpis, options, filtres, setFiltres }) {
  const f = filtres
  const competences = useApi('/competences', { ...f, limit: 1 })
  const semaines = useApi('/semaines', { ...f, nb: 10 })
  const familles = useApi('/familles', { niveau: f.niveau, ville: f.ville })
  const niveaux = useApi('/niveaux', { famille: f.famille, ville: f.ville })
  const variations = useApi('/variations', { ...f, top: 7 })
  const villes = useApi('/villes', { famille: f.famille, niveau: f.niveau })
  const postes = useApi('/postes', { ...f, limit: 6 })

  const total = competences.data?.total_postes
  const top = competences.data?.competences[0]
  const sem = semaines.data ?? []
  const mois = kpis ? formatMois(kpis.dernier_mois) : ''
  // 4 dernières semaines : respecte les filtres (contrairement au KPI "mois" pré-calculé)
  const postes4Sem = sem.slice(-4).reduce((a, s) => a + s.nb_postes, 0)
  const totalVilles = (villes.data ?? []).reduce((a, v) => a + v.nb_postes, 0)

  return (
    <>
      <Filtres options={options} filtres={filtres} setFiltres={setFiltres}>
        <Echantillon total={total} seuil={PETIT_ECHANTILLON} />
      </Filtres>

      <div className="dash">
        {/* Ligne 1 : grande courbe + 2 tuiles */}
        <Carte titre="Postes Data/IA publiés par semaine" className="zone-aire"
          note="Collecte quotidienne depuis le 8 oct. 2026 : la première semaine et la semaine en cours sont partielles">
          {sem.length > 0 && <AireSemaines data={sem} />}
        </Carte>
        <div className="zone-tuiles">
          <Tuile valeur={total} libelle="Postes Data/IA"
            detail={kpis && !Object.values(f).some(Boolean) ? `dans ${kpis.nb_annonces} annonces · 24 derniers mois` : 'avec les filtres actuels'} />
          <Tuile accent valeur={top ? formatPct(top.part) : '-'}
            libelle={top ? `des postes demandent ${top.competence}` : 'Compétence n°1'}
            detail={top ? `${top.nb_postes} postes sur ${total}` : null} />
        </div>

        {/* Ligne 2 : 4 cartes */}
        <Carte titre="Répartition par poste" note={f.famille ? 'Le filtre poste ne s\'applique pas ici' : null}>
          {familles.data && <BarreSegmentee data={familles.data} cle="famille" ordre={options.familles} />}
        </Carte>
        <Tuile valeur={postes4Sem} libelle="Postes sur 4 semaines" detail="évolution sur 10 semaines">
          {sem.length > 0 && <Sparkline data={sem} />}
        </Tuile>
        <Carte titre="Par niveau d'expérience" note={f.niveau ? 'Le filtre niveau ne s\'applique pas ici' : null}>
          {niveaux.data && (
            <ListeJauges cle="niveau" total={niveaux.data.reduce((a, n) => a + n.nb_postes, 0)}
              data={ORDRE_NIVEAUX.map((n) => ({
                niveau: NIVEAUX_COURTS[n],
                nb_postes: niveaux.data.find((d) => d.niveau === n)?.nb_postes ?? 0,
              }))} />
          )}
        </Carte>
        <Carte titre="Compétences du mois" note={`Part des postes en ${mois} · écart vs mois précédent`}>
          {variations.data && <ListeVariations data={variations.data} />}
        </Carte>

        {/* Ligne 3 : frise + offres + villes */}
        <Carte titre="Fil des publications" className="zone-frise">
          {postes.data && <Frise postes={postes.data} />}
        </Carte>
        <Carte titre="Dernières offres" className="zone-offres" action={<a href="#/offres" className="lien">Tout voir</a>}>
          {postes.data && <ListeOffres postes={postes.data} />}
        </Carte>
        <Carte titre="Postes par ville" className="zone-villes"
          note={f.ville ? 'Le filtre ville ne s\'applique pas ici' : null}>
          {villes.data && <ListeJauges data={villes.data.slice(0, 6)} cle="ville" total={totalVilles} />}
        </Carte>
      </div>
    </>
  )
}
