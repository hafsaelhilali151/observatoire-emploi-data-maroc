import {
  Bar, BarChart, CartesianGrid, LabelList, Legend, Line, LineChart,
  ResponsiveContainer, Tooltip, XAxis, YAxis, Cell,
} from 'recharts'
import ChartTooltip from './ChartTooltip.jsx'
import { formatMois, formatPct, NIVEAUX, ORDRE_NIVEAUX } from '../api.js'

const AXIS = { stroke: 'var(--axis)', tick: { fill: 'var(--text-muted)', fontSize: 12 } }
const BAR_RADIUS_H = [0, 4, 4, 0] // extrémité arrondie côté valeur, base droite sur l'axe

// Étiquette de valeur à droite de la barre, sur une seule ligne (Recharts coupe sinon le texte)
const valeurADroite = ({ x, y, width, height, value }) => (
  <text x={x + width + 6} y={y + height / 2} dy={4} fill="var(--text-secondary)" fontSize={12}>
    {value}
  </text>
)

/* Top compétences : barres horizontales, une seule teinte (magnitude, pas identité) */
export function TopCompetences({ data, total }) {
  const rows = data.map((d) => ({ ...d, libelle: `${d.nb_postes} · ${formatPct(d.part)}` }))
  return (
    <ResponsiveContainer width="100%" height={Math.max(160, rows.length * 28 + 24)}>
      <BarChart data={rows} layout="vertical" margin={{ top: 4, right: 72, left: 8, bottom: 4 }}>
        <CartesianGrid horizontal={false} stroke="var(--grid)" />
        <XAxis type="number" {...AXIS} allowDecimals={false} hide />
        <YAxis type="category" dataKey="competence" width={130} {...AXIS} tickLine={false} axisLine={false} />
        <Tooltip
          cursor={{ fill: 'var(--hover)' }}
          content={<ChartTooltip formatValue={(v, p) => `${v} postes sur ${total} (${formatPct(p.part)})`} />}
        />
        <Bar dataKey="nb_postes" name="Postes" fill="var(--series-1)" radius={BAR_RADIUS_H} barSize={14}>
          <LabelList dataKey="libelle" content={valeurADroite} />
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  )
}

/* Tendances : part des postes du mois demandant chaque compétence.
   Une couleur par compétence, liée au NOM (pas au rang) ; mois sans poste = pas de point. */
export function Tendances({ data, couleurDe }) {
  const competences = [...new Set(data.map((d) => d.competence))]
  const parMois = {}
  for (const d of data) {
    parMois[d.mois] ??= { mois: d.mois, total: d.total_postes_mois }
    parMois[d.mois][d.competence] = d.part
  }
  const rows = Object.values(parMois).filter((r) => r.total > 0)
  return (
    <ResponsiveContainer width="100%" height={280}>
      <LineChart data={rows} margin={{ top: 8, right: 16, left: -8, bottom: 4 }}>
        <CartesianGrid vertical={false} stroke="var(--grid)" />
        <XAxis dataKey="mois" tickFormatter={formatMois} {...AXIS} tickLine={false} />
        <YAxis tickFormatter={formatPct} domain={[0, 'auto']} {...AXIS} tickLine={false} axisLine={false} />
        <Tooltip
          cursor={{ stroke: 'var(--axis)', strokeWidth: 1 }}
          content={<ChartTooltip
            formatLabel={(m) => `${formatMois(m)} · ${parMois[m]?.total ?? 0} postes`}
            formatValue={(v) => formatPct(v)} />}
        />
        <Legend verticalAlign="top" align="left" iconType="plainline" height={32}
          formatter={(v) => <span style={{ color: 'var(--text-secondary)' }}>{v}</span>} />
        {competences.map((c) => (
          <Line key={c} dataKey={c} name={c} stroke={couleurDe(c)} strokeWidth={2}
            dot={{ r: 4, strokeWidth: 2, stroke: 'var(--surface)', fill: couleurDe(c) }}
            activeDot={{ r: 5, strokeWidth: 2, stroke: 'var(--surface)' }} />
        ))}
      </LineChart>
    </ResponsiveContainer>
  )
}

/* Postes par ville : top 7 + "Autres villes" pour garder un graphique lisible */
export function Villes({ data }) {
  const top = data.slice(0, 7)
  const reste = data.slice(7).reduce((s, d) => s + d.nb_postes, 0)
  const rows = reste ? [...top, { ville: 'Autres villes', nb_postes: reste }] : top
  return (
    <ResponsiveContainer width="100%" height={rows.length * 28 + 24}>
      <BarChart data={rows} layout="vertical" margin={{ top: 4, right: 40, left: 8, bottom: 4 }}>
        <XAxis type="number" hide allowDecimals={false} />
        <YAxis type="category" dataKey="ville" width={100} {...AXIS} tickLine={false} axisLine={false} />
        <Tooltip cursor={{ fill: 'var(--hover)' }} content={<ChartTooltip formatValue={(v) => `${v} postes`} />} />
        <Bar dataKey="nb_postes" name="Postes" radius={BAR_RADIUS_H} barSize={14}>
          {rows.map((r) => (
            <Cell key={r.ville}
              fill={['Autres villes', 'Non précisée'].includes(r.ville) ? 'var(--series-muted)' : 'var(--series-1)'} />
          ))}
          <LabelList dataKey="nb_postes" content={valeurADroite} />
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  )
}

/* Niveaux : ordre naturel stage -> senior ; "non précisé" en gris (pas une catégorie réelle) */
export function Niveaux({ data }) {
  const parNiveau = Object.fromEntries(data.map((d) => [d.niveau, d.nb_postes]))
  const rows = ORDRE_NIVEAUX.map((n) => ({ niveau: n, libelle: NIVEAUX[n], nb_postes: parNiveau[n] ?? 0 }))
  return (
    <ResponsiveContainer width="100%" height={rows.length * 28 + 24}>
      <BarChart data={rows} layout="vertical" margin={{ top: 4, right: 40, left: 8, bottom: 4 }}>
        <XAxis type="number" hide allowDecimals={false} />
        <YAxis type="category" dataKey="libelle" width={140} {...AXIS} tickLine={false} axisLine={false} />
        <Tooltip cursor={{ fill: 'var(--hover)' }} content={<ChartTooltip formatValue={(v) => `${v} postes`} />} />
        <Bar dataKey="nb_postes" name="Postes" radius={BAR_RADIUS_H} barSize={14}>
          {rows.map((r) => (
            <Cell key={r.niveau} fill={r.niveau === 'non_precise' ? 'var(--series-muted)' : 'var(--series-1)'} />
          ))}
          <LabelList dataKey="nb_postes" content={valeurADroite} />
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  )
}
