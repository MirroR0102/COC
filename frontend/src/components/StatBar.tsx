interface StatBarProps {
  label: string
  cur: number
  max: number
  tone: 'hp' | 'san' | 'mp'
}

/** HP / SAN / MP 状态条。 */
export default function StatBar({ label, cur, max, tone }: StatBarProps) {
  const pct = Math.max(0, Math.min(100, (cur / max) * 100))
  return (
    <div className="stat">
      <div className="stat-head">
        <span className="stat-label">{label}</span>
        <span className="stat-num">
          {cur} / {max}
        </span>
      </div>
      <div className="stat-track">
        <div className={`stat-fill ${tone}`} style={{ width: `${pct}%` }} />
      </div>
    </div>
  )
}
