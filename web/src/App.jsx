import { useEffect, useMemo, useState } from 'react'
import { getJSON, NIVEAUX, formatMois } from './api.js'
import { Niveaux, Tendances, TopCompetences, Villes } from './components/Charts.jsx'
import './App.css'

const SERIES = ['--series-1', '--series-2', '--series-3', '--series-4',
  '--series-5', '--series-6', '--series-7', '--series-8']
const PETIT_ECHANTILLON = 10

const dateFmt = new Intl.DateTimeFormat('fr-FR', { day: 'numeric', month: 'short', year: 'numeric' })

export default function App() {
  const [kpis, setKpis] = useState(null)
  const [options, setOptions] = useState({ familles: [], niveaux: [], villes: [] })
  const [ordreGlobal, setOrdreGlobal] = useState([])
  const [filtres, setFiltres] = useState({ famille: '', niveau: '', ville: '' })
  const [data, setData] = useState(null)
  const [erreur, setErreur] = useState(null)

  // Chargé une seule fois : KPIs, listes des filtres, ordre global des compétences (pour les couleurs)
  useEffect(() => {
    Promise.all([getJSON('/kpis'), getJSON('/filtres'), getJSON('/competences', { limit: 50 })])
      .then(([k, f, c]) => {
        setKpis(k)
        setOptions(f)
        setOrdreGlobal(c.competences.map((x) => x.competence))
      })
      .catch((e) => setErreur(e.message))
  }, [])

  // Rechargé à chaque changement de filtre
  useEffect(() => {
    const { famille, niveau, ville } = filtres
    Promise.all([
      getJSON('/competences', { famille, niveau, ville, limit: 12 }),
      getJSON('/tendances', { famille, niveau, ville, mois: 3, top: 5 }),
      getJSON('/villes', { famille, niveau }),
      getJSON('/niveaux', { famille, ville }),
      getJSON('/postes', { famille, niveau, ville, limit: 10 }),
    ])
      .then(([competences, tendances, villes, niveaux, postes]) =>
        setData({ competences, tendances, villes, niveaux, postes }))
      .catch((e) => setErreur(e.message))
  }, [filtres])

  // Une compétence du top 8 global garde toujours la même couleur, quels que soient les filtres.
  // Les autres prennent un emplacement libre (non utilisé par les compétences affichées).
  const couleurDe = useMemo(() => {
    const visibles = [...new Set((data?.tendances ?? []).map((d) => d.competence))]
    const slots = {}
    for (const c of visibles) {
      const i = ordreGlobal.indexOf(c)
      if (i >= 0 && i < SERIES.length) slots[c] = i
    }
    const libres = SERIES.map((_, i) => i).filter((i) => !Object.values(slots).includes(i))
    for (const c of visibles) if (!(c in slots)) slots[c] = libres.shift()
    return (c) => (slots[c] != null ? `var(${SERIES[slots[c]]})` : 'var(--series-muted)')
  }, [ordreGlobal, data])

  const setFiltre = (cle) => (e) => setFiltres((f) => ({ ...f, [cle]: e.target.value }))
  const filtresActifs = Object.values(filtres).some(Boolean)
  const total = data?.competences.total_postes ?? 0

  if (erreur) {
    return <main className="page"><div className="alerte">Impossible de joindre l'API : {erreur}.
      Vérifie qu'elle tourne (uvicorn api.main:app --port 8000).</div></main>
  }

  return (
    <main className="page">
      <header className="entete">
        <div>
          <h1>Observatoire de l'emploi Data/IA au Maroc</h1>
          <p className="sous-titre">
            Offres publiées sur Dreamjob.ma, analysées par LLM · 24 derniers mois
            {kpis && <> · mis à jour le {dateFmt.format(new Date(kpis.calcule_le))}</>}
          </p>
        </div>
      </header>

      {kpis && (
        <section className="kpis" aria-label="Chiffres clés">
          <Kpi valeur={kpis.nb_postes_data} libelle="postes Data/IA" detail={`dans ${kpis.nb_annonces} annonces`} />
          <Kpi valeur={kpis.nb_postes_dernier_mois} libelle={`postes en ${formatMois(kpis.dernier_mois)}`}
            detail="mois en cours" />
          <Kpi valeur={kpis.competence_du_mois} libelle="compétence n°1 du mois" texte />
          <Kpi valeur={kpis.ville_principale} libelle="ville qui recrute le plus" texte />
        </section>
      )}

      <section className="filtres" aria-label="Filtres">
        <Select label="Poste" value={filtres.famille} onChange={setFiltre('famille')}
          options={options.familles} tous="Tous les postes" />
        <Select label="Niveau" value={filtres.niveau} onChange={setFiltre('niveau')}
          options={options.niveaux} tous="Tous les niveaux" libelles={NIVEAUX} />
        <Select label="Ville" value={filtres.ville} onChange={setFiltre('ville')}
          options={options.villes} tous="Toutes les villes" />
        {filtresActifs && (
          <button className="reset" onClick={() => setFiltres({ famille: '', niveau: '', ville: '' })}>
            Réinitialiser
          </button>
        )}
        {data && (
          <span className={`echantillon ${total < PETIT_ECHANTILLON ? 'faible' : ''}`}>
            {total} poste{total > 1 ? 's' : ''} correspondant{total > 1 ? 's' : ''}
            {total > 0 && total < PETIT_ECHANTILLON && ' · échantillon faible, à interpréter avec prudence'}
          </span>
        )}
      </section>

      {data && total === 0 && <div className="vide">Aucun poste ne correspond à ces filtres.</div>}

      {data && total > 0 && (
        <div className="grille">
          <Carte titre="Compétences les plus demandées" note={`Nombre de postes · part des ${total} postes`}>
            <TopCompetences data={data.competences.competences} total={total} />
          </Carte>
          <Carte titre="Évolution des 5 compétences principales"
            note="Part des postes du mois qui demandent la compétence · 3 derniers mois">
            {total >= PETIT_ECHANTILLON
              ? <Tendances data={data.tendances} couleurDe={couleurDe} />
              : <div className="vide">Pas assez de postes ({total}) pour calculer une tendance fiable.
                  Élargis les filtres.</div>}
            <p className="note couverture">
              Collecte du 8 oct. au 18 déc. 2026 : octobre et décembre sont partiels. La part reste
              comparable d'un mois à l'autre ; la tendance s'affinera avec la collecte quotidienne.
            </p>
          </Carte>
          <Carte titre="Postes par ville" note={filtres.ville ? 'Le filtre ville ne s\'applique pas ici' : 'Nombre de postes'}>
            <Villes data={data.villes} />
          </Carte>
          <Carte titre="Postes par niveau d'expérience"
            note={filtres.niveau ? 'Le filtre niveau ne s\'applique pas ici' : 'Nombre de postes'}>
            <Niveaux data={data.niveaux} />
          </Carte>
          <Carte titre="Dernières offres" note="Lien vers l'annonce d'origine" className="large">
            <TableOffres postes={data.postes} />
          </Carte>
          <Carte titre="Assistant carrière" note="Bientôt disponible (Phase 5 : RAG)" className="large">
            <div className="chatbot-bientot">
              <input disabled placeholder="Quelles compétences pour un Data Engineer junior à Casablanca ?" />
              <button disabled>Envoyer</button>
            </div>
          </Carte>
        </div>
      )}
    </main>
  )
}

function Kpi({ valeur, libelle, detail, texte }) {
  return (
    <div className="kpi">
      <div className={`kpi-valeur ${texte ? 'kpi-texte' : ''}`}>{valeur ?? '-'}</div>
      <div className="kpi-libelle">{libelle}</div>
      {detail && <div className="kpi-detail">{detail}</div>}
    </div>
  )
}

function Select({ label, value, onChange, options, tous, libelles }) {
  return (
    <label className="select">
      <span>{label}</span>
      <select value={value} onChange={onChange}>
        <option value="">{tous}</option>
        {options.map((o) => <option key={o} value={o}>{libelles?.[o] ?? o}</option>)}
      </select>
    </label>
  )
}

function Carte({ titre, note, className = '', children }) {
  return (
    <section className={`carte ${className}`}>
      <h2>{titre}</h2>
      {note && <p className="note">{note}</p>}
      {children}
    </section>
  )
}

function TableOffres({ postes }) {
  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr><th>Poste</th><th>Entreprise</th><th>Ville</th><th>Niveau</th><th>Publié le</th></tr>
        </thead>
        <tbody>
          {postes.map((p) => (
            <tr key={p.posting_id}>
              <td><a href={p.url} target="_blank" rel="noreferrer">{p.titre}</a>
                <div className="famille">{p.famille}</div></td>
              <td>{p.entreprise ?? '-'}</td>
              <td>{p.villes}</td>
              <td>{NIVEAUX[p.niveau]}</td>
              <td className="num">{dateFmt.format(new Date(`${p.publie_le}T00:00:00`))}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
