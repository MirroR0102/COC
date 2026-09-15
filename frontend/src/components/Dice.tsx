interface DiceProps {
  value?: number | null
  label?: string
  pending?: boolean
}

/** 百面骰展示：金边骰面 + 出目数字；pending 时显示问号。 */
export default function Dice({ value, label, pending }: DiceProps) {
  const blank = pending || value == null
  return (
    <div className="die-wrap">
      <div className={`die${blank ? ' pending' : ''}`}>
        <span className="die-value">{blank ? '?' : value}</span>
      </div>
      {label && <span className="die-label">{label}</span>}
    </div>
  )
}
