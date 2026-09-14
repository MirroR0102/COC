import { useMemo, useState } from 'react'
import { allocateSkills, type CreationMeta } from '../../api/client'

interface Props {
  meta: CreationMeta
  attrs: Record<string, number>
  occupation: string
  skills: Record<string, number>
  /** 技能点账本（引擎自动分配 / 智能体初稿提供；手动编辑后失效回退为近似统计）。 */
  alloc?: Record<string, Record<string, number>>
  onChange: (
    skills: Record<string, number>,
    alloc?: Record<string, Record<string, number>>,
  ) => void
}

export default function SkillPanel({ meta, attrs, occupation, skills, alloc, onChange }: Props) {
  const [busy, setBusy] = useState(false)
  const [logs, setLogs] = useState<string[]>([])
  const [error, setError] = useState('')
  const [picks, setPicks] = useState<Record<number, string>>({})

  const occObj = meta.occupations.find((o) => o.name === occupation) ?? null
  const groups = occObj?.points.choice ?? []
  const occSet = useMemo(() => new Set(occObj?.skills ?? []), [occObj])
  const credit = meta.credit_skill
  const mythos = meta.mythos_skill

  const baseOf = (name: string): number => {
    const b = meta.skill_bases[name]
    if (!b) return 0
    if (b.kind === 'fixed') return b.value
    return Math.floor((attrs[b.attr] ?? 0) / b.div)
  }

  const chosenFor = (idx: number, group: (string | number)[]): string => {
    const names = group.slice(0, -1).map(String)
    const pick = picks[idx]
    if (pick && names.includes(pick)) return pick
    return names.reduce((best, a) => ((attrs[a] ?? 0) > (attrs[best] ?? 0) ? a : best), names[0])
  }

  const occPool = useMemo(() => {
    if (!occObj) return 0
    let total = 0
    for (const [a, m] of occObj.points.fixed) total += (attrs[a] ?? 0) * m
    occObj.points.choice.forEach((g, i) => {
      const mult = Number(g[g.length - 1])
      total += (attrs[chosenFor(i, g)] ?? 0) * mult
    })
    return total
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [occObj, attrs, picks])

  const interestPool = (attrs['智力'] ?? 0) * 2

  // 有账本用账本（精确）；否则按「职业技能 vs 其他技能」近似统计
  let occSpent: number
  let interestSpent: number
  let approximate = false
  if (alloc && Object.keys(alloc).length > 0) {
    occSpent = Object.values(alloc).reduce((s, row) => s + (row['职业'] ?? 0), 0)
    interestSpent = Object.values(alloc).reduce((s, row) => s + (row['兴趣'] ?? 0), 0)
  } else {
    approximate = true
    occSpent = 0
    interestSpent = 0
    for (const name of meta.skill_keys) {
      const delta = Math.max(0, (skills[name] ?? baseOf(name)) - baseOf(name))
      if (occSet.has(name) || name === credit) occSpent += delta
      else interestSpent += delta
    }
  }
  const crValue = skills[credit] ?? 0
  const crRange = occObj?.credit
  const crWarn = crRange ? crValue < crRange[0] || crValue > crRange[1] : false

  const setSkill = (name: string, value: number) =>
    onChange(
      { ...skills, [name]: Math.max(0, Math.min(99, Math.round(value))) },
      undefined, // 手动改动后账本作废
    )

  const reset = () =>
    onChange(
      Object.fromEntries(meta.skill_keys.map((k) => [k, baseOf(k)])),
      undefined,
    )

  const auto = async () => {
    setBusy(true)
    setError('')
    try {
      const r = await allocateSkills({
        attrs,
        occupation: occObj ?? null,
        priorities: [],
        cap: meta.skill_max,
      })
      onChange(r.skills, r.alloc)
      setLogs(r.logs)
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  const per = Math.ceil(meta.skill_keys.length / 3)
  const cols = [0, 1, 2].map((i) => meta.skill_keys.slice(i * per, (i + 1) * per))

  return (
    <section className="panel sec rise">
      <div className="sec-head">
        <h2 className="sec-title">技能</h2>
        <span className="sec-hint">● 为职业技能；闪避 = 敏捷÷2、母语 = 教育 自动换算</span>
        <div className="sec-actions">
          <button className="chip-btn" onClick={reset}>重置为基础值</button>
          <button className="btn btn-sm" onClick={auto} disabled={busy || !occObj} title={occObj ? '' : '先在上方选择职业'}>
            {busy ? '分配中…' : '自动分配技能点'}
          </button>
        </div>
      </div>

      <div className="pool-bar">
        <span>
          职业点 <b className={occPool > 0 && occSpent > occPool ? 'over' : ''}>{occSpent}</b> / {occObj ? occPool : '—'}
        </span>
        <span>
          兴趣点 <b className={interestSpent > interestPool ? 'over' : ''}>{interestSpent}</b> / {interestPool}
        </span>
        {approximate && <span className="sec-hint">（手动加点为近似统计）</span>}
        {occObj && (
          <span className={crWarn ? 'warn-text' : 'sec-hint'}>
            {credit} 建议 {occObj.credit[0]}–{occObj.credit[1]}（当前 {crValue}）
          </span>
        )}
        {groups.length > 0 && (
          <span className="sec-hint" style={{ display: 'inline-flex', gap: 6, alignItems: 'center' }}>
            职业点二选一：
            {groups.map((g, i) => (
              <select
                key={i}
                className="input"
                style={{ width: 76, padding: '3px 6px', fontSize: 12 }}
                value={chosenFor(i, g)}
                onChange={(e) => setPicks({ ...picks, [i]: e.target.value })}
              >
                {g.slice(0, -1).map((a) => (
                  <option key={String(a)} value={String(a)}>{String(a)}</option>
                ))}
              </select>
            ))}
          </span>
        )}
      </div>

      <div className="skill-cols">
        {cols.map((col, ci) => (
          <div key={ci}>
            {col.map((name) => {
              const base = baseOf(name)
              const value = skills[name] ?? base
              const isMythos = name === mythos
              return (
                <div className={`skill-row${occSet.has(name) ? ' occ' : ''}${isMythos ? ' gm' : ''}`} key={name}>
                  <span className="skill-name" title={name}>{name}</span>
                  <span className="skill-base" title="基础值">{base}</span>
                  {isMythos ? (
                    <input className="skill-val readonly" value={value} readOnly title="建卡不可加点" />
                  ) : (
                    <>
                      <button className="step-btn" onClick={() => setSkill(name, value - 5)}>−5</button>
                      <button className="step-btn" onClick={() => setSkill(name, value - 1)}>−</button>
                      <input
                        className="skill-val"
                        type="number"
                        value={value}
                        onChange={(e) => setSkill(name, Number(e.target.value))}
                      />
                      <button className="step-btn" onClick={() => setSkill(name, value + 1)}>＋</button>
                      <button className="step-btn" onClick={() => setSkill(name, value + 5)}>+5</button>
                    </>
                  )}
                </div>
              )
            })}
          </div>
        ))}
      </div>

      {logs.length > 0 && (
        <div className="log-list">
          {logs.map((line, i) => (
            <span className="log-line" key={i}>{line}</span>
          ))}
        </div>
      )}
      {error && <p className="err-text" style={{ marginTop: 8 }}>{error}</p>}
    </section>
  )
}
