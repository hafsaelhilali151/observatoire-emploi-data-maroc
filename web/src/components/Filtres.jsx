import { NIVEAUX } from '../api.js'

/* Barre de filtres : une seule ligne au-dessus des graphiques. `masquer` retire un filtre. */
export default function Filtres({ options, filtres, setFiltres, masquer = [], children }) {
  const set = (cle) => (e) => setFiltres((f) => ({ ...f, [cle]: e.target.value }))
  const actifs = Object.entries(filtres).some(([k, v]) => v && !masquer.includes(k))
  return (
    <section className="filtres" aria-label="Filtres">
      {!masquer.includes('famille') && (
        <Select label="Poste" value={filtres.famille} onChange={set('famille')}
          options={options.familles} tous="Tous les postes" />
      )}
      {!masquer.includes('niveau') && (
        <Select label="Niveau" value={filtres.niveau} onChange={set('niveau')}
          options={options.niveaux} tous="Tous les niveaux" libelles={NIVEAUX} />
      )}
      {!masquer.includes('ville') && (
        <Select label="Ville" value={filtres.ville} onChange={set('ville')}
          options={options.villes} tous="Toutes les villes" />
      )}
      {actifs && (
        <button className="reset" onClick={() => setFiltres({ famille: '', niveau: '', ville: '' })}>
          Réinitialiser
        </button>
      )}
      {children}
    </section>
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
