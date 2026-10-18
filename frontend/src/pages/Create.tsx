import { useEffect, useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  adviseCreate,
  createSession,
  deriveSheet,
  formulaChoices,
  formulaText,
  listOccupations,
  occupationBudget,
  rollCharacteristics,
  slotText,
  statLabel,
  submitSkills,
  type AdviseKind,
  type AdviseResult,
  type CharacteristicsResult,
  type DerivedSheet,
  type Occupation,
  type SkillSheet,
} from '../api/client'
import { Banner, Button, Field, NumberStepper, Spinner, TextInput } from '../components/ui'
import { INVESTIGATOR_KEY, blankRow, rowsFor, type AllocRow } from '../create/model'

const STEPS = ['属性', '派生', '职业与技能', '确认']
const CORE = ['STR', 'CON', 'SIZ', 'DEX', 'APP', 'INT', 'POW', 'EDU'] as const

export default function Create() {
  const navigate = useNavigate()
  const [step, setStep] = useState(0)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [luckTwice, setLuckTwice] = useState(false)
  const [rolled, setRolled] = useState<CharacteristicsResult | null>(null)
  const [age, setAge] = useState(30)
  const [derived, setDerived] = useState<DerivedSheet | null>(null)
  const [occupations, setOccupations] = useState<Occupation[]>([])
  const [source, setSource] = useState('')
  const [query, setQuery] = useState('')
  const [occupation, setOccupation] = useState<Occupation | null>(null)
  const [choice, setChoice] = useState<string | null>(null)
  const [rows, setRows] = useState<AllocRow[]>([])
  const [sheet, setSheet] = useState<SkillSheet | null>(null)
  const [investigatorName, setInvestigatorName] = useState('未名调查员')
  const [bio, setBio] = useState('')
  const [advisor, setAdvisor] = useState(false)
  const [advisorBusy, setAdvisorBusy] = useState(false)
  const [advice, setAdvice] = useState<AdviseResult | null>(null)

  const stats = rolled?.characteristics ?? null
  const choices = occupation ? formulaChoices(occupation.formula) : []
  const occBudget = occupation && stats ? occupationBudget(occupation.formula, stats, choices.length ? choice : null) : null
  const interestBudget = derived?.interest_points ?? null
  const occSpent = rows.reduce((sum, row) => sum + row.occ, 0)
  const interestSpent = rows.reduce((sum, row) => sum + row.interest, 0)

  const visibleOccupations = useMemo(() => {
    const text = query.trim()
    return occupations
      .filter((item) => (source ? item.source === source : true))
      .filter((item) => (text ? item.name.includes(text) || item.id.includes(text) : true))
      .slice(0, 40)
  }, [occupations, query, source])

  useEffect(() => {
    if (step !== 2 || occupations.length > 0) return
    let cancelled = false
    setBusy(true)
    listOccupations()
      .then((items) => {
        if (!cancelled) setOccupations(items)
      })
      .catch((err: unknown) => {
        if (!cancelled) setError(err instanceof Error ? err.message : '职业列表加载失败')
      })
      .finally(() => {
        if (!cancelled) setBusy(false)
      })
    return () => {
      cancelled = true
    }
  }, [occupations.length, step])

  async function roll(again: boolean) {
    setError('')
    setNotice('')
    setBusy(true)
    try {
      const result = await rollCharacteristics(luckTwice ? 2 : 1)
      setRolled(result)
      setDerived(null)
      setSheet(null)
      setNotice(again ? '已按规则重掷属性。' : '属性已由引擎掷出。')
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : '属性掷骰失败')
    } finally {
      setBusy(false)
    }
  }

  async function derive() {
    if (!stats) {
      setError('请先掷属性。')
      return
    }
    setError('')
    setBusy(true)
    try {
      const result = await deriveSheet(stats, age)
      setDerived(result)
      setSheet(null)
      setNotice('派生值已更新。年龄只改移动速度，不会自动扣属性。')
    } catch (err: unknown) {
      setDerived(null)
      setError(err instanceof Error ? err.message : '派生计算失败')
    } finally {
      setBusy(false)
    }
  }

  function pickOccupation(next: Occupation) {
    setOccupation(next)
    setChoice(formulaChoices(next.formula)[0] ?? null)
    setRows(rowsFor(next))
    setSheet(null)
    setError('')
    setNotice('')
  }

  function updateRow(id: string, patch: Partial<AllocRow>) {
    setRows((current) => current.map((row) => (row.id === id ? { ...row, ...patch } : row)))
    setSheet(null)
  }

  async function submitAllocation() {
    if (!stats || !occupation) {
      setError('请先掷属性并选择职业。')
      return
    }
    const occupationPoints: Record<string, number> = {}
    const interestPoints: Record<string, number> = {}
    for (const row of rows) {
      const name = row.name.trim()
      if (!name && (row.occ > 0 || row.interest > 0)) {
        setError('有一行写了点数，但技能名是空的。')
        return
      }
      if (!name) continue
      if (row.occ > 0) occupationPoints[name] = (occupationPoints[name] ?? 0) + row.occ
      if (row.interest > 0) interestPoints[name] = (interestPoints[name] ?? 0) + row.interest
    }
    setError('')
    setNotice('')
    setBusy(true)
    try {
      const result = await submitSkills({
        occupation: occupation.id,
        stats: Object.fromEntries(CORE.map((key) => [key, stats[key]])),
        choice: choices.length ? choice : null,
        occupation_points: occupationPoints,
        interest_points: interestPoints,
      })
      setSheet(result)
      const draft = {
        name: investigatorName.trim() || '未名调查员',
        stats,
        age,
        derived,
        occupationId: occupation.id,
        occupationName: occupation.name,
        sheet: result,
        bio,
        savedAt: new Date().toISOString(),
      }
      sessionStorage.setItem(INVESTIGATOR_KEY, JSON.stringify(draft))
      setNotice('技能分配已通过。摘要先记在本机浏览器，确认页可以再保存为会话。')
      setStep(3)
    } catch (err: unknown) {
      setSheet(null)
      setError(err instanceof Error ? err.message : '技能分配被拒绝')
    } finally {
      setBusy(false)
    }
  }

  async function ask(kind: AdviseKind, stepName?: string) {
    setError('')
    setAdvisorBusy(true)
    try {
      const result = await adviseCreate({
        kind,
        llm: true,
        era: '1920年代',
        q: bio,
        context: {
          age,
          name: investigatorName,
          bio,
          draft_text: bio || investigatorName,
          step: stepName,
          stats: stats ?? undefined,
          derived,
          occupation: occupation
            ? {
                id: occupation.id,
                name: occupation.name,
                formula: occupation.formula,
                credit: occupation.credit,
              }
            : undefined,
          occupation_pool: occBudget,
          interest_pool: interestBudget,
        },
      })
      setAdvice(result)
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : '顾问没有返回建议')
    } finally {
      setAdvisorBusy(false)
    }
  }

  function useAdviceName() {
    const next = advice?.suggestions[0]
    if (!next) return
    setInvestigatorName(next)
    setNotice('已填入姓名。属性没有改。')
  }

  function useAdviceBio() {
    if (!advice?.suggestion) return
    setBio(advice.suggestion)
    setNotice('已填入背景。属性和技能数字没有改。')
  }

  return (
    <div className="stack">
      <header className="page-head">
        <p className="kicker">建卡</p>
        <h1>创建调查员</h1>
        <p className="lede">每一步的数字都来自规则接口。未花完的技能点不会保留，非法分配会停在这一页并说明原因。</p>
      </header>

      <div className="steps" role="tablist">
        {STEPS.map((label, index) => (
          <button
            key={label}
            type="button"
            className="step-pill"
            aria-current={step === index ? 'step' : undefined}
            disabled={(index > 0 && !rolled) || (index > 1 && !derived) || (index > 2 && !sheet)}
            onClick={() => {
              setError('')
              setStep(index)
            }}
          >
            {index + 1} {label}
          </button>
        ))}
      </div>

      {error ? <Banner tone="error">{error}</Banner> : null}
      {notice ? <Banner tone="ok">{notice}</Banner> : null}
      <label className="check">
        <input
          type="checkbox"
          checked={advisor}
          onChange={(event) => {
            setAdvisor(event.target.checked)
            if (!event.target.checked) setAdvice(null)
          }}
        />
        启用建卡顾问（大模型）
      </label>
      {advisor ? (
        <AdviceCard busy={advisorBusy} advice={advice} onUseName={useAdviceName} onUseBio={useAdviceBio} />
      ) : (
        <p className="quiet">顾问默认关闭。关闭时不请求大模型。掷骰、派生和技能提交仍只走规则接口。</p>
      )}

      {step === 0 ? (
        <section className="card stack">
          <div className="spread">
            <h2>八维属性</h2>
            {busy ? <Spinner label="正在掷骰" /> : null}
          </div>
          <Field label="调查员姓名">
            <TextInput value={investigatorName} onChange={(event) => setInvestigatorName(event.target.value)} />
          </Field>
          <label className="check">
            <input type="checkbox" checked={luckTwice} onChange={(event) => setLuckTwice(event.target.checked)} />
            幸运骰两次取高（15–19 岁）
          </label>
          <div className="row">
            <Button disabled={busy} onClick={() => void roll(false)}>
              掷属性
            </Button>
            <Button tone="secondary" disabled={busy || !rolled} onClick={() => void roll(true)}>
              重掷
            </Button>
          </div>
          {rolled ? <CharacteristicBoard rolled={rolled} /> : <p className="quiet">尚未掷骰。</p>}
          {advisor ? (
            <div className="row">
              <Button tone="secondary" disabled={advisorBusy} onClick={() => void ask('name')}>
                起名候选
              </Button>
              <Button tone="secondary" disabled={advisorBusy} onClick={() => void ask('explain', 'attributes')}>
                解释属性
              </Button>
            </div>
          ) : null}
          <div className="row">
            <Button
              disabled={!rolled || busy}
              onClick={() => {
                setStep(1)
                if (!derived) void derive()
              }}
            >
              下一步：派生
            </Button>
          </div>
        </section>
      ) : null}

      {step === 1 ? (
        <section className="card stack">
          <div className="spread">
            <h2>派生预览</h2>
            {busy ? <Spinner label="正在计算" /> : null}
          </div>
          <Field label="年龄" hint="15–89。这里的年龄只影响移动，不会替你分配体能扣点。">
            <NumberStepper label="年龄" value={age} min={15} max={89} onChange={setAge} />
          </Field>
          <div className="row">
            <Button disabled={busy} onClick={() => void derive()}>
              计算派生
            </Button>
            {advisor ? (
              <Button tone="secondary" disabled={advisorBusy} onClick={() => void ask('explain', 'derived')}>
                解释派生
              </Button>
            ) : null}
            <Button tone="secondary" onClick={() => setStep(0)}>
              返回属性
            </Button>
          </div>
          {derived ? <DerivedBoard derived={derived} /> : <p className="quiet">还没有派生结果。</p>}
          <Button disabled={!derived || busy} onClick={() => setStep(2)}>
            下一步：职业与技能
          </Button>
        </section>
      ) : null}

      {step === 2 ? (
        <section className="card stack">
          <div className="spread">
            <h2>职业与技能</h2>
            {busy ? <Spinner /> : null}
          </div>
          <div className="form-grid">
            <Field label="来源">
              <select className="input" value={source} onChange={(event) => setSource(event.target.value)}>
                <option value="">全部</option>
                <option value="keeper">守秘人范例</option>
                <option value="investigator">调查员手册</option>
              </select>
            </Field>
            <Field label="搜索职业">
              <TextInput value={query} placeholder="例如 记者" onChange={(event) => setQuery(event.target.value)} />
            </Field>
          </div>
          <div className="badges">
            {visibleOccupations.map((item) => (
              <button
                key={item.id}
                type="button"
                className="badge"
                aria-pressed={occupation?.id === item.id}
                onClick={() => pickOccupation(item)}
              >
                {item.name}
              </button>
            ))}
          </div>
          {occupations.length > 0 && visibleOccupations.length === 0 ? <p className="quiet">没有符合的职业。</p> : null}
          {occupation ? (
            <div className="stack">
              <p className="quiet">
                {occupation.name} · {formulaText(occupation.formula)} · 信用 {occupation.credit[0]}–{occupation.credit[1]}
              </p>
              <div className="badges">
                {occupation.slots.map((token) => (
                  <span key={token} className="badge">
                    {slotText(token)}
                  </span>
                ))}
              </div>
              {choices.length ? (
                <Field label="本职点使用的属性">
                  <select className="input" value={choice ?? ''} onChange={(event) => setChoice(event.target.value)}>
                    {choices.map((item) => (
                      <option key={item} value={item}>
                        {statLabel(item)}
                      </option>
                    ))}
                  </select>
                </Field>
              ) : null}
              <div className="form-grid">
                <Pool label="本职点" spent={occSpent} budget={occBudget} />
                <Pool label="兴趣点" spent={interestSpent} budget={interestBudget} />
              </div>
              <p className="quiet">额度按职业公式和派生兴趣点估算。提交后以引擎返回的池和技能总值为准。</p>
              {rows.map((row) => (
                <div className="alloc" key={row.id}>
                  <Field label="技能" hint={row.hint}>
                    {row.options ? (
                      <select className="input" value={row.name} onChange={(event) => updateRow(row.id, { name: event.target.value })}>
                        {row.options.map((option) => (
                          <option key={option} value={option}>
                            {option}
                          </option>
                        ))}
                      </select>
                    ) : (
                      <TextInput value={row.name} onChange={(event) => updateRow(row.id, { name: event.target.value })} />
                    )}
                  </Field>
                  <Field label="本职点">
                    <NumberStepper label={`${row.name || '技能'}本职点`} value={row.occ} onChange={(occ) => updateRow(row.id, { occ })} />
                  </Field>
                  <Field label="兴趣点">
                    <NumberStepper
                      label={`${row.name || '技能'}兴趣点`}
                      value={row.interest}
                      onChange={(interest) => updateRow(row.id, { interest })}
                    />
                  </Field>
                </div>
              ))}
              <div className="row">
                <Button tone="secondary" onClick={() => setRows((current) => [...current, blankRow('额外技能')])}>
                  添加一行
                </Button>
                <Button disabled={busy} onClick={() => void submitAllocation()}>
                  提交技能分配
                </Button>
                {advisor ? (
                  <>
                    <Button tone="secondary" disabled={advisorBusy} onClick={() => void ask('occupation_suggest')}>
                      职业建议
                    </Button>
                    <Button tone="secondary" disabled={advisorBusy} onClick={() => void ask('occupation_tips')}>
                      本职点数思路
                    </Button>
                  </>
                ) : null}
                <Button tone="ghost" onClick={() => setStep(1)}>
                  返回派生
                </Button>
              </div>
            </div>
          ) : (
            <p className="quiet">先选择一个职业。</p>
          )}
        </section>
      ) : null}

      {step === 3 && sheet ? (
        <section className="card stack">
          <h2>{investigatorName.trim() || '未名调查员'}</h2>
          <p className="quiet">
            {sheet.name} · 本职点用了 {sheet.occupation_spent}/{sheet.occupation_pool}，兴趣点用了 {sheet.interest_spent}/
            {sheet.interest_pool}。信用评级 {sheet.credit}。浏览器里有一份临时摘要，也可以保存为本机会话。
          </p>
          {stats ? (
            <div className="stat-grid">
              {CORE.map((key) => (
                <article key={key} className="stat">
                  <small>{statLabel(key)}</small>
                  <b>{stats[key]}</b>
                </article>
              ))}
            </div>
          ) : null}
          <div className="stack">
            {sheet.skills.map((skill) => (
              <div className="spread" key={skill.label}>
                <span>{skill.label}</span>
                <strong>
                  {skill.total}
                  <small className="quiet"> 半 {skill.half} / 五 {skill.fifth}</small>
                </strong>
              </div>
            ))}
          </div>
          <Field label="背景或简介" hint="只是文案。保存会话时放在备注里，不改生命和技能。">
            <textarea className="input" value={bio} onChange={(event) => setBio(event.target.value)} />
          </Field>
          {advisor ? (
            <div className="row">
              <Button tone="secondary" disabled={advisorBusy} onClick={() => void ask('backstory')}>
                背景草稿
              </Button>
              <Button tone="secondary" disabled={advisorBusy} onClick={() => void ask('polish')}>
                润色简介
              </Button>
              <Button tone="secondary" disabled={advisorBusy} onClick={() => void ask('scenario_suggest')}>
                剧本建议
              </Button>
            </div>
          ) : null}
          <div className="row">
            <Button tone="secondary" onClick={() => setStep(2)}>
              返回修改
            </Button>
            <Button
              disabled={busy || !derived || !stats}
              onClick={() => {
                if (!derived || !stats) return
                const name = investigatorName.trim() || '未名调查员'
                setBusy(true)
                setError('')
                void createSession({
                  name,
                  notes: bio.trim() || undefined,
                  investigator: {
                    id: name,
                    name,
                    age,
                    stats,
                    derived,
                    skills: sheet.skills,
                    hp: derived.hp,
                    max_hp: derived.hp,
                    mp: derived.mp,
                    san: derived.sanity,
                  },
                })
                  .then(() => setNotice('已保存为会话。回到大厅可以加载、克隆或删除。'))
                  .catch((err: unknown) => setError(err instanceof Error ? err.message : '保存会话失败'))
                  .finally(() => setBusy(false))
              }}
            >
              保存为会话
            </Button>
            <Button tone="secondary" onClick={() => navigate('/game')}>
              去跑团
            </Button>
          </div>
        </section>
      ) : null}
    </div>
  )
}

function AdviceCard({
  busy,
  advice,
  onUseName,
  onUseBio,
}: {
  busy: boolean
  advice: AdviseResult | null
  onUseName: () => void
  onUseBio: () => void
}) {
  if (busy) return <Spinner label="顾问正在写" />
  if (!advice) return <p className="quiet">打开顾问后，用本步按钮要一段文案。它不会改已经掷出的数字。</p>
  return (
    <div className="card stack">
      <p>{advice.suggestion}</p>
      {advice.llm_note ? <p className="quiet">{advice.llm_note}</p> : null}
      {advice.suggestions.length ? <p className="quiet">{advice.suggestions.join('、')}</p> : null}
      {advice.refs.length ? (
        <p className="quiet">参考：{advice.refs.map((item) => item.heading).filter(Boolean).join('、')}</p>
      ) : null}
      <div className="row">
        {advice.kind === 'name' && advice.suggestions[0] ? (
          <Button tone="secondary" onClick={onUseName}>
            填入姓名
          </Button>
        ) : null}
        {advice.kind === 'backstory' || advice.kind === 'polish' ? (
          <Button tone="secondary" onClick={onUseBio}>
            填入背景
          </Button>
        ) : null}
      </div>
    </div>
  )
}

function CharacteristicBoard({ rolled }: { rolled: CharacteristicsResult }) {
  return (
    <div className="stat-grid">
      {Object.entries(rolled.detail).map(([key, info]) => (
        <article key={key} className="stat">
          <small>{statLabel(key)}</small>
          <b>{info.value}</b>
          <small>
            {info.dice.join(' + ')}
            {info.flat ? ` + ${info.flat}` : ''}，×5
          </small>
        </article>
      ))}
      <article className="stat">
        <small>幸运</small>
        <b>{rolled.luck.value}</b>
        <small>{rolled.luck.rolls.map((item) => item.value).join(' / ')}</small>
      </article>
    </div>
  )
}

function DerivedBoard({ derived }: { derived: DerivedSheet }) {
  const metrics: Array<[string, string]> = [
    ['生命', String(derived.hp)],
    ['魔法', String(derived.mp)],
    ['初始理智', String(derived.sanity)],
    ['移动', String(derived.mov)],
    ['体格', String(derived.build)],
    ['伤害加值', derived.damage_bonus.text],
    ['兴趣点', String(derived.interest_points)],
    ['母语', String(derived.own_language)],
  ]
  const keys = Object.keys(derived.half)
  return (
    <div className="stack">
      <div className="metric-grid">
        {metrics.map(([label, value]) => (
          <article key={label} className="metric">
            <small>{label}</small>
            <b>{value}</b>
          </article>
        ))}
      </div>
      <div className="stat-grid">
        {keys.map((key) => (
          <article key={key} className="stat">
            <small>{statLabel(key)}</small>
            <b>半 {derived.half[key]}</b>
            <small>五 {derived.fifth[key] ?? '—'}</small>
          </article>
        ))}
      </div>
    </div>
  )
}

function Pool({ label, spent, budget }: { label: string; spent: number; budget: number | null }) {
  const over = budget !== null && spent > budget
  const remain = budget === null ? '—' : String(budget - spent)
  return (
    <div className={over ? 'pool over' : 'pool'}>
      <span>{label}</span>
      <strong>
        已写 {spent} · 剩余 {remain}
      </strong>
    </div>
  )
}
