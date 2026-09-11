interface DiceProps {
  value: number
  label?: string
}

/** 百面骰展示：金边骰面 + 出目数字。 */
export default function Dice({ value, label }: DiceProps) {
  return (
    <div className="die-wrap">
      <div className="die">
        <span className="die-value">{value}</span>
      </div>
      {label && <span className="die-label">{label}</span>}
    </div>
  )
}
