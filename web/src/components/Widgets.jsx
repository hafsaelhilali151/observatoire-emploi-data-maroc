import { ArrowDownRight, ArrowUpRight, Minus } from 'lucide-react'
import { NIVEAUX, NIVEAUX_COURTS, formatJour, formatPct } from '../api.js'

/* Carte générique : titre + note + contenu */
export function Carte({ titre, note, action, className = '', children }) {
  return (
    <section className={`carte ${className}`}>
      {(titre || action) && (
        <div className="carte-entete">
          <div>
            {titre && <h2>{titre}</h2>}
            {note && <p className="note">{note}</p>}
          </div>
          {action}
        </div>
      )}
      {children}
    </section>
  )
}

/* Tuile chiffre clé (option "accent" = carte bleue mise en avant) */
export function Tuile({ valeur, libelle, detail, accent, children }) {
  return (
    <section className={`tuile ${accent ? 'accent' : ''}`}>
      <div className="tuile-libelle">{libelle}</div>
      <div className="tuile-valeur">{valeur ?? '-'}</div>
      {detail && <div className="tuile-detail">{detail}</div>}
      {children}
    </section>
  )
}

/* Liste des compétences avec évolution (en points) vs le mois précédent */
export function ListeVariations({ data }) {
  return (
    <ul className="variations">
      {data.map((d) => {
        const delta = d.part_precedente == null ? null : d.part - d.part_precedente
        const pts = delta == null ? null : Math.round(delta * 100)
        const sens = pts == null || pts === 0 ? 'stable' : pts > 0 ? 'hausse' : 'baisse'
        const Icone = sens === 'hausse' ? ArrowUpRight : sens === 'baisse' ? ArrowDownRight : Minus
        return (
          <li key={d.competence}>
            <span className="var-nom">{d.competence}</span>
            <span className="var-part">{formatPct(d.part)}</span>
            <span className={`var-delta ${sens}`}
              title={d.part_precedente == null ? 'Pas de donnée le mois précédent'
                : `Mois précédent : ${formatPct(d.part_precedente)}`}>
              <Icone size={14} strokeWidth={2.25} aria-hidden="true" />
              {pts == null ? 'nouveau' : `${pts > 0 ? '+' : ''}${pts} pts`}
            </span>
          </li>
        )
      })}
    </ul>
  )
}

/* Barres de progression (meter list) : une ligne par élément */
export function ListeJauges({ data, cle, max, total }) {
  const plafond = max ?? Math.max(...data.map((d) => d.nb_postes), 1)
  return (
    <ul className="jauges">
      {data.map((d) => (
        <li key={d[cle]}>
          <div className="jauge-ligne">
            <span>{d[cle]}</span>
            <span className="jauge-valeur">
              {d.nb_postes}{total ? <span className="jauge-pct"> · {formatPct(d.nb_postes / total)}</span> : null}
            </span>
          </div>
          <div className="jauge-piste">
            <div className="jauge-barre" style={{ width: `${(d.nb_postes / plafond) * 100}%` }} />
          </div>
        </li>
      ))}
    </ul>
  )
}

/* Barre segmentée : une répartition (≤ 6 parts) lisible d'un coup d'œil.
   `ordre` = liste globale des catégories : la couleur suit le NOM, jamais le rang local. */
export function BarreSegmentee({ data, cle, ordre = [] }) {
  const total = data.reduce((s, d) => s + d.nb_postes, 0)
  const couleur = (_, d) => {
    const i = ordre.indexOf(d[cle])
    return i >= 0 && i < 8 ? `var(--series-${i + 1})` : 'var(--series-muted)'
  }
  return (
    <div className="segmentee">
      <div className="seg-total"><strong>{total}</strong> postes</div>
      <div className="seg-barre" role="img"
        aria-label={data.map((d) => `${d[cle]} ${d.nb_postes}`).join(', ')}>
        {data.map((d, i) => (
          <div key={d[cle]} className="seg-part" title={`${d[cle]} : ${d.nb_postes} (${formatPct(d.nb_postes / total)})`}
            style={{ flexGrow: d.nb_postes, background: couleur(i, d) }} />
        ))}
      </div>
      <ul className="seg-legende">
        {data.map((d, i) => (
          <li key={d[cle]}>
            <span className="swatch-carre" style={{ background: couleur(i, d) }} />
            <span className="seg-nom">{d[cle]}</span>
            <span className="seg-valeur">{d.nb_postes} · {formatPct(d.nb_postes / total)}</span>
          </li>
        ))}
      </ul>
    </div>
  )
}

/* Badge de niveau (neutre : le niveau est une info, pas un statut d'alerte) */
export function BadgeNiveau({ niveau }) {
  return <span className={`badge niveau-${niveau}`} title={NIVEAUX[niveau]}>{NIVEAUX_COURTS[niveau]}</span>
}

/* Frise des dernières offres */
export function Frise({ postes }) {
  return (
    <ol className="frise">
      {postes.map((p) => (
        <li key={p.posting_id}>
          <span className="frise-point" aria-hidden="true" />
          <div className="frise-date">{formatJour(p.publie_le)}</div>
          <a href={p.url} target="_blank" rel="noreferrer" className="frise-titre">{p.titre}</a>
          <div className="frise-detail">{[p.entreprise, p.villes].filter(Boolean).join(' · ')}</div>
        </li>
      ))}
    </ol>
  )
}

/* Liste d'offres avec badges (niveau + compétences) */
export function ListeOffres({ postes, nbCompetences = 3 }) {
  return (
    <ul className="offres">
      {postes.map((p) => (
        <li key={p.posting_id}>
          <div className="offre-avatar" aria-hidden="true">{(p.entreprise ?? '?').slice(0, 1).toUpperCase()}</div>
          <div className="offre-corps">
            <a href={p.url} target="_blank" rel="noreferrer" className="offre-titre">{p.titre}</a>
            <div className="offre-detail">
              {[p.entreprise, p.villes, p.famille].filter(Boolean).join(' · ')}
            </div>
            {p.competences?.length > 0 && (
              <div className="offre-comp">
                {p.competences.slice(0, nbCompetences).map((c) => <span key={c} className="chip">{c}</span>)}
                {p.competences.length > nbCompetences &&
                  <span className="chip chip-plus">+{p.competences.length - nbCompetences}</span>}
              </div>
            )}
          </div>
          <BadgeNiveau niveau={p.niveau} />
        </li>
      ))}
    </ul>
  )
}

/* Bandeau "taille d'échantillon" */
export function Echantillon({ total, seuil }) {
  if (total == null) return null
  const faible = total > 0 && total < seuil
  return (
    <span className={`echantillon ${faible ? 'faible' : ''}`}>
      {total} poste{total > 1 ? 's' : ''} correspondant{total > 1 ? 's' : ''}
      {faible && ' · échantillon faible, à interpréter avec prudence'}
    </span>
  )
}

export function Chargement() {
  return <div className="chargement" aria-busy="true">Chargement…</div>
}
