import { useEffect, useMemo, useState, type ReactNode } from 'react'
import { useNavigate } from 'react-router-dom'
import { cn } from 'cn'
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
import { CheckRow, Choice, Field, Notice, NumberStepper, PageIntro } from '../components/fields'
import { INVESTIGATOR_KEY, blankRow, rowsFor, type AllocRow } from '../create/model'
import { friendlyError, friendlyReason } from '../lib/friendly'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Switch } from '@/components/ui/switch'
import { Tabs, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { Textarea } from '@/components/ui/textarea'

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
  const [occupationsLoaded, setOccupationsLoaded] = useState(false)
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
      .filter((item) => (text ? item.name.includes(text) : true))
  }, [occupations, query, source])

  useEffect(() => {
    if (step !== 2 || occupationsLoaded) return
    let cancelled = false
    setBusy(true)
    listOccupations()
      .then((items) => {
        if (!cancelled) {
          setOccupations(items)
          setOccupationsLoaded(true)
        }
      })
      .catch((err: unknown) => {
        if (!cancelled) setError(friendlyError(err, '职业列表暂时读不到，请稍后再试。'))
      })
      .finally(() => {
        if (!cancelled) setBusy(false)
      })
    return () => {
      cancelled = true
    }
  }, [occupationsLoaded, step])

  async function roll(again: boolean) {
    setError('')
    setNotice('')
    setBusy(true)
    try {
      const result = await rollCharacteristics(luckTwice ? 2 : 1)
      setRolled(result)
      setDerived(null)
      setSheet(null)
      setNotice(again ? '已重掷属性。' : '属性已掷出。')
    } catch (err: unknown) {
      setError(friendlyError(err, '属性没能掷出来，请稍后再试。'))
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
      setError(friendlyError(err, '派生值没能算出来，请稍后再试。'))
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
      setNotice('技能分配已经通过。角色先记在这一页，确认之后可以写入调查记录。')
      setStep(3)
    } catch (err: unknown) {
      setSheet(null)
      setError(friendlyReason(err, '这份技能分配没有通过，请检查点数后再确认。'))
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
      setError(friendlyError(err, '顾问这会儿写不出来，可以稍后再试。'))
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

  function saveToRecords() {
    if (!sheet || !derived || !stats) return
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
      .then(() => setNotice('已经写入调查记录。回到大厅可以继续、复制或删除。'))
      .catch((err: unknown) => setError(friendlyError(err, '没能记入调查记录，请稍后再试。')))
      .finally(() => setBusy(false))
  }

  const locked = (index: number) => (index > 0 && !rolled) || (index > 1 && !derived) || (index > 2 && !sheet)

  return (
    <div className="flex flex-col gap-6">
      <PageIntro kicker="建卡" title="创建调查员">
        先掷出属性，再选定职业并分配技能。数字都按规则算出；没用完的技能点不会留下来。分配不合法时会停在这一页，并说明原因。
      </PageIntro>

      <Tabs
        value={String(step)}
        onValueChange={(value) => {
          const index = Number(value)
          if (locked(index)) return
          setError('')
          setStep(index)
        }}
      >
        <TabsList variant="line" className="h-auto w-full justify-start gap-6 border-b border-border p-0 pb-1">
          {STEPS.map((label, index) => (
            <TabsTrigger key={label} value={String(index)} disabled={locked(index)} className="flex-none px-0.5 text-sm font-normal tracking-wide">
              {index + 1} {label}
            </TabsTrigger>
          ))}
        </TabsList>
      </Tabs>

      <div className="flex flex-col gap-2">
        <div className="flex items-center gap-2">
          <Switch
            id="advisor"
            checked={advisor}
            onCheckedChange={(checked) => {
              setAdvisor(checked)
              if (!checked) setAdvice(null)
            }}
          />
          <Label htmlFor="advisor">启用建卡顾问</Label>
        </div>
        <p className="text-sm text-muted-foreground">需要的话，可以请顾问帮你起名或写背景。顾问不会改已经掷出的数字。</p>
        {advisor ? <AdviceCard busy={advisorBusy} advice={advice} onUseName={useAdviceName} onUseBio={useAdviceBio} /> : null}
      </div>

      {error ? <Notice tone="error">{error}</Notice> : null}
      {notice ? <Notice tone="ok">{notice}</Notice> : null}

      {step === 0 ? (
        <Panel title="八维属性" busyText={busy ? '正在掷骰' : ''}>
          <Field label="调查员姓名">
            <Input className="max-w-xs" value={investigatorName} onChange={(event) => setInvestigatorName(event.target.value)} />
          </Field>
          <CheckRow checked={luckTwice} onChange={setLuckTwice}>
            幸运骰两次取高（15–19 岁）
          </CheckRow>
          <div className="flex flex-wrap gap-2">
            <Button disabled={busy} onClick={() => void roll(false)}>
              掷属性
            </Button>
            <Button variant="outline" disabled={busy || !rolled} onClick={() => void roll(true)}>
              重掷
            </Button>
          </div>
          {rolled ? <CharacteristicBoard rolled={rolled} /> : <p className="text-sm text-muted-foreground">还没有掷出属性。点「掷属性」开始。</p>}
          {advisor ? (
            <div className="flex flex-wrap gap-2">
              <Button variant="outline" disabled={advisorBusy} onClick={() => void ask('name')}>
                起名候选
              </Button>
              <Button variant="outline" disabled={advisorBusy} onClick={() => void ask('explain', 'attributes')}>
                解释属性
              </Button>
            </div>
          ) : null}
          <div>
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
        </Panel>
      ) : null}

      {step === 1 ? (
        <Panel title="派生预览" busyText={busy ? '正在计算' : ''}>
          <Field label="年龄" hint="15–89。这里的年龄只影响移动，不会替你分配体能扣点。">
            <NumberStepper label="年龄" value={age} min={15} max={89} onChange={setAge} />
          </Field>
          <div className="flex flex-wrap gap-2">
            <Button disabled={busy} onClick={() => void derive()}>
              计算派生
            </Button>
            {advisor ? (
              <Button variant="outline" disabled={advisorBusy} onClick={() => void ask('explain', 'derived')}>
                解释派生
              </Button>
            ) : null}
            <Button variant="ghost" onClick={() => setStep(0)}>
              返回属性
            </Button>
          </div>
          {derived ? <DerivedBoard derived={derived} /> : <p className="text-sm text-muted-foreground">还没有派生结果。</p>}
          <div>
            <Button disabled={!derived || busy} onClick={() => setStep(2)}>
              下一步：职业与技能
            </Button>
          </div>
        </Panel>
      ) : null}

      {step === 2 ? (
        <Panel title="职业与技能" busyText={busy ? '正在读取' : ''}>
          <div className="grid gap-6 md:grid-cols-[15rem_1fr]">
            <div className="flex flex-col gap-3">
              <Field label="来源">
                <Choice
                  label="来源"
                  value={source || 'all'}
                  onChange={(value) => setSource(value === 'all' ? '' : value)}
                  options={[
                    { value: 'all', label: '全部' },
                    { value: 'keeper', label: '守秘人范例' },
                    { value: 'investigator', label: '调查员手册' },
                  ]}
                />
              </Field>
              <Field label="搜索职业">
                <Input value={query} placeholder="例如 记者" onChange={(event) => setQuery(event.target.value)} />
              </Field>
              <div className="max-h-96 overflow-y-auto rounded-sm border border-border" role="listbox" aria-label="职业列表">
                {!occupationsLoaded && !error ? <p className="px-3 py-3 text-sm text-muted-foreground">正在读取职业。</p> : null}
                {occupationsLoaded && visibleOccupations.length === 0 ? (
                  <p className="px-3 py-3 text-sm text-muted-foreground">没有符合的职业。</p>
                ) : null}
                {visibleOccupations.map((item) => {
                  const picked = occupation?.id === item.id
                  return (
                    <button
                      key={item.id}
                      type="button"
                      role="option"
                      aria-selected={picked}
                      onClick={() => pickOccupation(item)}
                      className={cn(
                        'block w-full border-b border-border/60 px-3 py-2 text-left text-sm last:border-b-0',
                        picked ? 'bg-accent/50 text-foreground' : 'text-muted-foreground hover:bg-muted/50 hover:text-foreground',
                      )}
                    >
                      <span>{item.name}</span>
                      <span className="ml-2 text-xs text-muted-foreground/70">{item.source === 'keeper' ? '守秘人' : item.source === 'investigator' ? '手册' : ''}</span>
                    </button>
                  )
                })}
              </div>
            </div>

            <div className="flex min-w-0 flex-col gap-4">
              {occupation ? (
                <>
                  <div className="space-y-2">
                    <h3 className="font-title text-xl font-medium tracking-wide">{occupation.name}</h3>
                    <p className="text-sm text-muted-foreground">
                      {formulaText(occupation.formula)} · 信用评级 {occupation.credit[0]}–{occupation.credit[1]}
                    </p>
                    <div className="flex flex-wrap gap-2">
                      {occupation.slots.map((token) => (
                        <Badge key={token} variant="outline">
                          {slotText(token)}
                        </Badge>
                      ))}
                    </div>
                  </div>
                  {choices.length && choice ? (
                    <Field label="本职点使用的属性">
                      <Choice label="本职点使用的属性" value={choice} onChange={setChoice} options={choices.map((item) => ({ value: item, label: statLabel(item) }))} />
                    </Field>
                  ) : null}
                  <div className="grid gap-3 sm:grid-cols-2">
                    <Pool label="本职点" spent={occSpent} budget={occBudget} />
                    <Pool label="兴趣点" spent={interestSpent} budget={interestBudget} />
                  </div>
                  <p className="text-xs text-muted-foreground">额度只是按职业公式和兴趣点估的预览。确认技能分配后，以实际算出的额度和技能总值为准。</p>
                  <div>
                    {rows.map((row) => (
                      <div className="grid gap-3 border-t border-border/70 py-3 sm:grid-cols-[1fr_auto_auto]" key={row.id}>
                        <Field label="技能" hint={row.hint}>
                          {row.options && row.name ? (
                            <Choice label="技能" value={row.name} onChange={(name) => updateRow(row.id, { name })} options={row.options.map((option) => ({ value: option, label: option }))} />
                          ) : (
                            <Input value={row.name} onChange={(event) => updateRow(row.id, { name: event.target.value })} />
                          )}
                        </Field>
                        <Field label="本职点">
                          <NumberStepper label={`${row.name || '技能'}本职点`} value={row.occ} onChange={(occ) => updateRow(row.id, { occ })} />
                        </Field>
                        <Field label="兴趣点">
                          <NumberStepper label={`${row.name || '技能'}兴趣点`} value={row.interest} onChange={(interest) => updateRow(row.id, { interest })} />
                        </Field>
                      </div>
                    ))}
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <Button variant="outline" onClick={() => setRows((current) => [...current, blankRow('额外技能')])}>
                      添加一行
                    </Button>
                    <Button disabled={busy} onClick={() => void submitAllocation()}>
                      确认技能分配
                    </Button>
                    {advisor ? (
                      <>
                        <Button variant="outline" disabled={advisorBusy} onClick={() => void ask('occupation_suggest')}>
                          职业建议
                        </Button>
                        <Button variant="outline" disabled={advisorBusy} onClick={() => void ask('occupation_tips')}>
                          本职点数思路
                        </Button>
                      </>
                    ) : null}
                    <Button variant="ghost" onClick={() => setStep(1)}>
                      返回派生
                    </Button>
                  </div>
                </>
              ) : (
                <div className="flex flex-col items-start gap-3">
                  <p className="text-sm text-muted-foreground">先从左边选一个职业。</p>
                  <Button variant="ghost" onClick={() => setStep(1)}>
                    返回派生
                  </Button>
                </div>
              )}
            </div>
          </div>
        </Panel>
      ) : null}

      {step === 3 && sheet ? (
        <Panel title={investigatorName.trim() || '未名调查员'}>
          <p className="text-sm text-muted-foreground">
            {occupation?.name ?? sheet.name} · 本职点用了 {sheet.occupation_spent}/{sheet.occupation_pool}，兴趣点用了 {sheet.interest_spent}/
            {sheet.interest_pool}。信用评级 {sheet.credit}。
          </p>
          {stats ? (
            <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
              {CORE.map((key) => (
                <StatTile key={key} label={statLabel(key)} value={stats[key]} />
              ))}
            </div>
          ) : null}
          <div className="grid gap-x-10 md:grid-cols-2">
            {sheet.skills.map((skill) => (
              <div className="flex items-baseline justify-between gap-3 border-b border-border/60 py-1.5 text-sm" key={skill.label}>
                <span>{skill.label}</span>
                <strong className="font-medium">
                  {skill.total}
                  <small className="ml-1 font-normal text-muted-foreground">
                    半 {skill.half} / 五 {skill.fifth}
                  </small>
                </strong>
              </div>
            ))}
          </div>
          <Field label="背景或简介" hint="只是文案。写入调查记录时放进备注，不改生命和技能。">
            <Textarea value={bio} onChange={(event) => setBio(event.target.value)} />
          </Field>
          {advisor ? (
            <div className="flex flex-wrap gap-2">
              <Button variant="outline" disabled={advisorBusy} onClick={() => void ask('backstory')}>
                背景草稿
              </Button>
              <Button variant="outline" disabled={advisorBusy} onClick={() => void ask('polish')}>
                润色简介
              </Button>
              <Button variant="outline" disabled={advisorBusy} onClick={() => void ask('scenario_suggest')}>
                剧本建议
              </Button>
            </div>
          ) : null}
          <div className="flex flex-wrap gap-2">
            <Button variant="ghost" onClick={() => setStep(2)}>
              返回修改
            </Button>
            <Button disabled={busy || !derived || !stats} onClick={saveToRecords}>
              记入调查记录
            </Button>
            <Button variant="outline" onClick={() => navigate('/game')}>
              去开场
            </Button>
          </div>
        </Panel>
      ) : null}
    </div>
  )
}

function Panel({ title, busyText, children }: { title: string; busyText?: string; children: ReactNode }) {
  return (
    <Card>
      <CardContent className="flex flex-col gap-5">
        <div className="flex items-center justify-between">
          <h2 className="font-title text-xl font-medium tracking-wide">{title}</h2>
          {busyText ? <span className="text-xs text-muted-foreground">{busyText}</span> : null}
        </div>
        {children}
      </CardContent>
    </Card>
  )
}

function StatTile({ label, value, note }: { label: string; value: ReactNode; note?: string }) {
  return (
    <div className="rounded-sm border border-border bg-background/40 px-3 py-2.5">
      <p className="text-xs text-muted-foreground">{label}</p>
      <p className="font-title text-2xl font-light">{value}</p>
      {note ? <p className="mt-0.5 text-xs text-muted-foreground">{note}</p> : null}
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
  if (busy) return <p className="text-sm text-muted-foreground">顾问正在写。</p>
  if (!advice) return <p className="text-sm text-muted-foreground">用每一步下面的顾问按钮要一段文案。</p>
  const empty = !advice.suggestion && advice.suggestions.length === 0
  return (
    <Card>
      <CardContent className="flex flex-col gap-3">
        {empty ? <p className="text-sm text-muted-foreground">顾问这会儿没有给出建议，可以稍后再试。</p> : null}
        {advice.suggestion ? <p className="whitespace-pre-wrap text-sm leading-relaxed">{advice.suggestion}</p> : null}
        {advice.suggestions.length ? <p className="text-sm text-muted-foreground">{advice.suggestions.join('、')}</p> : null}
        {advice.refs.length ? <p className="text-xs text-muted-foreground">参考：{advice.refs.map((item) => item.heading).filter(Boolean).join('、')}</p> : null}
        <div className="flex flex-wrap gap-2">
          {advice.kind === 'name' && advice.suggestions[0] ? (
            <Button variant="outline" onClick={onUseName}>
              填入姓名
            </Button>
          ) : null}
          {advice.kind === 'backstory' || advice.kind === 'polish' ? (
            <Button variant="outline" onClick={onUseBio}>
              填入背景
            </Button>
          ) : null}
        </div>
      </CardContent>
    </Card>
  )
}

function CharacteristicBoard({ rolled }: { rolled: CharacteristicsResult }) {
  return (
    <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
      {Object.entries(rolled.detail).map(([key, info]) => (
        <StatTile
          key={key}
          label={statLabel(key)}
          value={info.value}
          note={`${info.dice.join(' + ')}${info.flat ? ` + ${info.flat}` : ''}，×5`}
        />
      ))}
      <StatTile label="幸运" value={rolled.luck.value} note={rolled.luck.rolls.map((item) => item.value).join(' / ')} />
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
    <div className="flex flex-col gap-3">
      <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
        {metrics.map(([label, value]) => (
          <StatTile key={label} label={label} value={value} />
        ))}
      </div>
      <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
        {keys.map((key) => (
          <StatTile key={key} label={statLabel(key)} value={`半 ${derived.half[key]}`} note={`五 ${derived.fifth[key] ?? '—'}`} />
        ))}
      </div>
    </div>
  )
}

function Pool({ label, spent, budget }: { label: string; spent: number; budget: number | null }) {
  const over = budget !== null && spent > budget
  const remain = budget === null ? '—' : String(budget - spent)
  return (
    <div className={cn('rounded-sm border px-3 py-2 text-sm', over ? 'border-destructive text-destructive' : 'border-border')}>
      <span>{label}</span>
      <strong className="ml-2 font-medium">
        已写 {spent} · 剩余 {remain}
      </strong>
      {over ? <span className="ml-2 text-xs">超出额度</span> : null}
    </div>
  )
}
