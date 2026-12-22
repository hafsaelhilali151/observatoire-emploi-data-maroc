import { useEffect, useState } from 'react'

// Adresse de l'API : vide en local (le proxy de Vite redirige /api vers le port 8000),
// et l'URL de l'API hébergée en ligne (variable VITE_API_URL définie sur Vercel).
const BASE = (import.meta.env.VITE_API_URL ?? '').replace(/\/$/, '')

// Appels à l'API FastAPI. Les filtres vides ne sont pas envoyés.
export async function getJSON(route, params = {}) {
  const qs = new URLSearchParams(
    Object.entries(params).filter(([, v]) => v !== '' && v != null),
  ).toString()
  const res = await fetch(`${BASE}/api${route}${qs ? `?${qs}` : ''}`)
  if (!res.ok) throw new Error(`${route} : HTTP ${res.status}`)
  return res.json()
}

export async function postJSON(route, body) {
  const res = await fetch(`${BASE}/api${route}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  const data = await res.json().catch(() => ({}))
  if (!res.ok) throw new Error(data.detail ?? `HTTP ${res.status}`)
  return data
}

// Hook : recharge automatiquement quand la route ou les paramètres changent
export function useApi(route, params = {}) {
  const [etat, setEtat] = useState({ data: null, erreur: null })
  const cle = JSON.stringify(params)
  useEffect(() => {
    let actif = true
    getJSON(route, JSON.parse(cle))
      .then((data) => actif && setEtat({ data, erreur: null }))
      .catch((e) => actif && setEtat({ data: null, erreur: e.message }))
    return () => { actif = false }
  }, [route, cle])
  return etat
}

// Libellés lisibles pour les codes stockés en base
export const NIVEAUX = {
  stage: 'Stage',
  junior: 'Junior (0-2 ans)',
  confirme: 'Confirmé (3-5 ans)',
  senior: 'Senior (6 ans et +)',
  non_precise: 'Non précisé',
}
export const NIVEAUX_COURTS = {
  stage: 'Stage', junior: 'Junior', confirme: 'Confirmé', senior: 'Senior', non_precise: 'Non précisé',
}
export const ORDRE_NIVEAUX = ['stage', 'junior', 'confirme', 'senior', 'non_precise']

const moisFmt = new Intl.DateTimeFormat('fr-FR', { month: 'short', year: '2-digit' })
export const formatMois = (iso) => moisFmt.format(new Date(`${iso}T00:00:00`))

const jourFmt = new Intl.DateTimeFormat('fr-FR', { day: 'numeric', month: 'short' })
export const formatJour = (iso) => jourFmt.format(new Date(`${iso.slice(0, 10)}T00:00:00`))

const dateFmt = new Intl.DateTimeFormat('fr-FR', { day: 'numeric', month: 'short', year: 'numeric' })
export const formatDate = (iso) => dateFmt.format(new Date(iso.length === 10 ? `${iso}T00:00:00` : iso))

const pctFmt = new Intl.NumberFormat('fr-FR', { style: 'percent', maximumFractionDigits: 0 })
export const formatPct = (x) => pctFmt.format(x)

export const PETIT_ECHANTILLON = 10
export const SERIES = ['--series-1', '--series-2', '--series-3', '--series-4',
  '--series-5', '--series-6', '--series-7', '--series-8']
