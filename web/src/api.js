// Appels à l'API FastAPI. Les filtres vides ne sont pas envoyés.
export async function getJSON(route, params = {}) {
  const qs = new URLSearchParams(
    Object.entries(params).filter(([, v]) => v !== '' && v != null),
  ).toString()
  const res = await fetch(`/api${route}${qs ? `?${qs}` : ''}`)
  if (!res.ok) throw new Error(`${route} : HTTP ${res.status}`)
  return res.json()
}

// Libellés lisibles pour les codes stockés en base
export const NIVEAUX = {
  stage: 'Stage',
  junior: 'Junior (0-2 ans)',
  confirme: 'Confirmé (3-5 ans)',
  senior: 'Senior (6 ans et +)',
  non_precise: 'Non précisé',
}
export const ORDRE_NIVEAUX = ['stage', 'junior', 'confirme', 'senior', 'non_precise']

const moisFmt = new Intl.DateTimeFormat('fr-FR', { month: 'short', year: '2-digit' })
export const formatMois = (iso) => moisFmt.format(new Date(`${iso}T00:00:00`))

const pctFmt = new Intl.NumberFormat('fr-FR', { style: 'percent', maximumFractionDigits: 0 })
export const formatPct = (x) => pctFmt.format(x)
