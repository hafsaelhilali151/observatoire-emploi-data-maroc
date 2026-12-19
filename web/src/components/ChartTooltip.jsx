// Infobulle commune à tous les graphiques (texte en couleurs "texte", jamais en couleur de série)
export default function ChartTooltip({ active, payload, label, formatLabel, formatValue }) {
  if (!active || !payload?.length) return null
  const rows = [...payload].sort((a, b) => b.value - a.value)
  return (
    <div className="tooltip">
      {label != null && <div className="tooltip-title">{formatLabel ? formatLabel(label) : label}</div>}
      {rows.map((p) => (
        <div className="tooltip-row" key={p.dataKey + p.name}>
          {payload.length > 1 && <span className="swatch" style={{ background: p.color }} />}
          <span className="tooltip-name">{p.name}</span>
          <span className="tooltip-value">{formatValue ? formatValue(p.value, p.payload) : p.value}</span>
        </div>
      ))}
    </div>
  )
}
