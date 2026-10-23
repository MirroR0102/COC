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
import { CheckRow, Choice, Field, Notice, NumberStepper, PageIntro } from '../components/fields'
import { INVESTIGATOR_KEY, blankRow, rowsFor, type AllocRow } from '../create/model'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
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
    <div className="flex flex-col gap-4">
      <PageIntro kicker="建卡" title="创建调查员">
        每一步的数字都来自规则接口。未花完的技能点不会保留，非法分配会停在这一页并说明原因。
      </PageIntro>

      <Tabs
        value={String(step)}
        onValueChange={(value) => {
          const index = Number(value)
          const blocked = (index > 0 && !rolled) || (index > 1 && !derived) || (index > 2 && !sheet)
          if (blocked) return
          setError('')
          setStep(index)
        }}
      >
        <TabsList className="h-auto flex-wrap">
          {STEPS.map((label, index) => (
            <TabsTrigger key={label} value={String(index)} disabled={(index > 0 && !rolled) || (index > 1 && !derived) || (index > 2 && !sheet)}>
              {index + 1} {label}
            </TabsTrigger>
          ))}
        </TabsList>
      </Tabs>

      {error ? <Notice tone="error">{error}</Notice> : null}
      {notice ? <Notice tone="ok">{notice}</Notice> : null}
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
      {advisor ? (
        <AdviceCard busy={advisorBusy} advice={advice} onUseName={useAdviceName} onUseBio={useAdviceBio} />
      ) : (
        <p className="text-sm text-muted-foreground">顾问默认关闭。关闭时不请求大模型。掷骰、派生和技能提交仍只走规则接口。</p>
      )}

      {step === 0 ? (
        <Card>
          <CardHeader className="flex-row items-center justify-between">
            <CardTitle>八维属性</CardTitle>
            {busy ? <span className="text-xs text-muted-foreground">正在掷骰</span> : null}
          </CardHeader>
          <CardContent className="flex flex-col gap-4">
            <Field label="调查员姓名">
              <Input value={investigatorName} onChange={(event) => setInvestigatorName(event.target.value)} />
            </Field>
            <CheckRow checked={luckTwice} onChange={setLuckTwice}>
              幸运骰两次取高（15–19 岁）
            </CheckRow>
            <div className="flex flex-wrap gap-2">
              <Button disabled={busy} onClick={() => void roll(false)}>
                掷属性
              </Button>
              <Button variant="secondary" disabled={busy || !rolled} onClick={() => void roll(true)}>
                重掷
              </Button>
            </div>
            {rolled ? <CharacteristicBoard rolled={rolled} /> : <p className="text-sm text-muted-foreground">尚未掷骰。</p>}
            {advisor ? (
              <div className="flex flex-wrap gap-2">
                <Button variant="secondary" disabled={advisorBusy} onClick={() => void ask('name')}>
                  起名候选
                </Button>
                <Button variant="secondary" disabled={advisorBusy} onClick={() => void ask('explain', 'attributes')}>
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
          </CardContent>
        </Card>
      ) : null}

      {step === 1 ? (
        <Card>
          <CardHeader className="flex-row items-center justify-between">
            <CardTitle>派生预览</CardTitle>
            {busy ? <span className="text-xs text-muted-foreground">正在计算</span> : null}
          </CardHeader>
          <CardContent className="flex flex-col gap-4">
            <Field label="年龄" hint="15–89。这里的年龄只影响移动，不会替你分配体能扣点。">
              <NumberStepper label="年龄" value={age} min={15} max={89} onChange={setAge} />
            </Field>
            <div className="flex flex-wrap gap-2">
              <Button disabled={busy} onClick={() => void derive()}>
                计算派生
              </Button>
              {advisor ? (
                <Button variant="secondary" disabled={advisorBusy} onClick={() => void ask('explain', 'derived')}>
                  解释派生
                </Button>
              ) : null}
              <Button variant="secondary" onClick={() => setStep(0)}>
                返回属性
              </Button>
            </div>
            {derived ? <DerivedBoard derived={derived} /> : <p className="text-sm text-muted-foreground">还没有派生结果。</p>}
            <div>
              <Button disabled={!derived || busy} onClick={() => setStep(2)}>
                下一步：职业与技能
              </Button>
            </div>
          </CardContent>
        </Card>
      ) : null}

      {step === 2 ? (
        <Card>
          <CardHeader className="flex-row items-center justify-between">
            <CardTitle>职业与技能</CardTitle>
            {busy ? <span className="text-xs text-muted-foreground">正在处理</span> : null}
          </CardHeader>
          <CardContent className="flex flex-col gap-4">
            <div className="grid gap-3 sm:grid-cols-2">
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
            </div>
            <div className="flex flex-wrap gap-2">
              {visibleOccupations.map((item) => (
                <Button key={item.id} type="button" size="sm" variant={occupation?.id === item.id ? 'default' : 'outline'} aria-pressed={occupation?.id === item.id} onClick={() => pickOccupation(item)}>
                  {item.name}
                </Button>
              ))}
            </div>
            {occupations.length > 0 && visibleOccupations.length === 0 ? <p className="text-sm text-muted-foreground">没有符合的职业。</p> : null}
            {occupation ? (
              <div className="flex flex-col gap-4">
                <p className="text-sm text-muted-foreground">
                  {occupation.name} · {formulaText(occupation.formula)} · 信用 {occupation.credit[0]}–{occupation.credit[1]}
                </p>
                <div className="flex flex-wrap gap-2">
                  {occupation.slots.map((token) => (
                    <Badge key={token} variant="secondary">
                      {slotText(token)}
                    </Badge>
                  ))}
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
                <p className="text-sm text-muted-foreground">额度按职业公式和派生兴趣点估算。提交后以引擎返回的池和技能总值为准。</p>
                {rows.map((row) => (
                  <div className="grid gap-3 border-t border-border pt-3 sm:grid-cols-3" key={row.id}>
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
                <div className="flex flex-wrap gap-2">
                  <Button variant="secondary" onClick={() => setRows((current) => [...current, blankRow('额外技能')])}>
                    添加一行
                  </Button>
                  <Button disabled={busy} onClick={() => void submitAllocation()}>
                    提交技能分配
                  </Button>
                  {advisor ? (
                    <>
                      <Button variant="secondary" disabled={advisorBusy} onClick={() => void ask('occupation_suggest')}>
                        职业建议
                      </Button>
                      <Button variant="secondary" disabled={advisorBusy} onClick={() => void ask('occupation_tips')}>
                        本职点数思路
                      </Button>
                    </>
                  ) : null}
                  <Button variant="ghost" onClick={() => setStep(1)}>
                    返回派生
                  </Button>
                </div>
              </div>
            ) : (
              <p className="text-sm text-muted-foreground">先选择一个职业。</p>
            )}
          </CardContent>
        </Card>
      ) : null}

      {step === 3 && sheet ? (
        <Card>
          <CardHeader>
            <CardTitle>{investigatorName.trim() || '未名调查员'}</CardTitle>
          </CardHeader>
          <CardContent className="flex flex-col gap-4">
            <p className="text-sm text-muted-foreground">
              {sheet.name} · 本职点用了 {sheet.occupation_spent}/{sheet.occupation_pool}，兴趣点用了 {sheet.interest_spent}/
              {sheet.interest_pool}。信用评级 {sheet.credit}。浏览器里有一份临时摘要，也可以保存为本机会话。
            </p>
            {stats ? (
              <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
                {CORE.map((key) => (
                  <div key={key} className="rounded-md border border-border px-3 py-2">
                    <p className="text-xs text-muted-foreground">{statLabel(key)}</p>
                    <p className="text-sm font-medium">{stats[key]}</p>
                  </div>
                ))}
              </div>
            ) : null}
            <div className="flex flex-col gap-2">
              {sheet.skills.map((skill) => (
                <div className="flex items-baseline justify-between gap-3 text-sm" key={skill.label}>
                  <span>{skill.label}</span>
                  <strong>
                    {skill.total}
                    <small className="font-normal text-muted-foreground"> 半 {skill.half} / 五 {skill.fifth}</small>
                  </strong>
                </div>
              ))}
            </div>
            <Field label="背景或简介" hint="只是文案。保存会话时放在备注里，不改生命和技能。">
              <Textarea value={bio} onChange={(event) => setBio(event.target.value)} />
            </Field>
            {advisor ? (
              <div className="flex flex-wrap gap-2">
                <Button variant="secondary" disabled={advisorBusy} onClick={() => void ask('backstory')}>
                  背景草稿
                </Button>
                <Button variant="secondary" disabled={advisorBusy} onClick={() => void ask('polish')}>
                  润色简介
                </Button>
                <Button variant="secondary" disabled={advisorBusy} onClick={() => void ask('scenario_suggest')}>
                  剧本建议
                </Button>
              </div>
            ) : null}
            <div className="flex flex-wrap gap-2">
              <Button variant="secondary" onClick={() => setStep(2)}>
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
              <Button variant="secondary" onClick={() => navigate('/game')}>
                去跑团
              </Button>
            </div>
          </CardContent>
        </Card>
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
  if (busy) return <p className="text-sm text-muted-foreground">顾问正在写</p>
  if (!advice) return <p className="text-sm text-muted-foreground">打开顾问后，用本步按钮要一段文案。它不会改已经掷出的数字。</p>
  return (
    <Card>
      <CardContent className="flex flex-col gap-3">
        <p className="text-sm">{advice.suggestion}</p>
        {advice.llm_note ? <p className="text-sm text-muted-foreground">{advice.llm_note}</p> : null}
        {advice.suggestions.length ? <p className="text-sm text-muted-foreground">{advice.suggestions.join('、')}</p> : null}
        {advice.refs.length ? <p className="text-sm text-muted-foreground">参考：{advice.refs.map((item) => item.heading).filter(Boolean).join('、')}</p> : null}
        <div className="flex flex-wrap gap-2">
          {advice.kind === 'name' && advice.suggestions[0] ? (
            <Button variant="secondary" onClick={onUseName}>
              填入姓名
            </Button>
          ) : null}
          {advice.kind === 'backstory' || advice.kind === 'polish' ? (
            <Button variant="secondary" onClick={onUseBio}>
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
        <div key={key} className="rounded-md border border-border px-3 py-2">
          <p className="text-xs text-muted-foreground">{statLabel(key)}</p>
          <p className="text-sm font-medium">{info.value}</p>
          <p className="text-xs text-muted-foreground">
            {info.dice.join(' + ')}
            {info.flat ? ` + ${info.flat}` : ''}，×5
          </p>
        </div>
      ))}
      <div className="rounded-md border border-border px-3 py-2">
        <p className="text-xs text-muted-foreground">幸运</p>
        <p className="text-sm font-medium">{rolled.luck.value}</p>
        <p className="text-xs text-muted-foreground">{rolled.luck.rolls.map((item) => item.value).join(' / ')}</p>
      </div>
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
          <div key={label} className="rounded-md border border-border px-3 py-2">
            <p className="text-xs text-muted-foreground">{label}</p>
            <p className="text-sm font-medium">{value}</p>
          </div>
        ))}
      </div>
      <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
        {keys.map((key) => (
          <div key={key} className="rounded-md border border-border px-3 py-2">
            <p className="text-xs text-muted-foreground">{statLabel(key)}</p>
            <p className="text-sm font-medium">半 {derived.half[key]}</p>
            <p className="text-xs text-muted-foreground">五 {derived.fifth[key] ?? '—'}</p>
          </div>
        ))}
      </div>
    </div>
  )
}

function Pool({ label, spent, budget }: { label: string; spent: number; budget: number | null }) {
  const over = budget !== null && spent > budget
  const remain = budget === null ? '—' : String(budget - spent)
  return (
    <div className={`rounded-md border px-3 py-2 text-sm ${over ? 'border-destructive text-destructive' : 'border-border'}`}>
      <span>{label}</span>
      <strong className="ml-2">
        已写 {spent} · 剩余 {remain}
      </strong>
    </div>
  )
}
