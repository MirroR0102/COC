import { useEffect, useMemo, useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { act, getScenario, getSession, updateSession, type ActPayload, type GameEvent, type GameSession } from '../api/client'
import { Banner, Button, Field, NumberStepper, Spinner, TextInput } from '../components/ui'
import { INVESTIGATOR_KEY } from '../create/model'

type Kind = 'skill' | 'melee' | 'shot' | 'maneuver' | 'first_aid' | 'medicine' | 'sanity' | 'insight' | 'talk'

type RuleRef = { heading?: string; chapter?: string; excerpt?: string }

type LogItem =
  | { id: string; type: 'narration'; text: string; refs: RuleRef[] }
  | { id: string; type: 'roll'; data: Record<string, unknown> }
  | { id: string; type: 'vitals'; data: Record<string, unknown> }
  | { id: string; type: 'pending'; data: Record<string, unknown>; payload: ActPayload }

type Person = {
  id: string
  hp: number
  max_hp: number
  dex: number
  con: number
  fight: number
  dodge: number
  shoot: number
  first_aid: number
  medicine: number
  damage: string
  build: number
  auto: boolean
}

const KINDS: Array<{ id: Kind; label: string }> = [
  { id: 'skill', label: '技能' },
  { id: 'melee', label: '近战' },
  { id: 'maneuver', label: '战技' },
  { id: 'shot', label: '射击' },
  { id: 'first_aid', label: '急救' },
  { id: 'medicine', label: '医学' },
  { id: 'sanity', label: '理智' },
  { id: 'insight', label: '智力' },
  { id: 'talk', label: '交谈' },
]

let logSequence = 0
function logId(): string {
  logSequence += 1
  return `log-${logSequence}`
}

const ZERO_DB = { dice: 0, sides: 0, flat: 0, build: 0 }

function freshPerson(id: string, auto: boolean): Person {
  return {
    id,
    hp: 12,
    max_hp: 12,
    dex: 50,
    con: 50,
    fight: 40,
    dodge: 25,
    shoot: 40,
    first_aid: 30,
    medicine: 1,
    damage: '1D3',
    build: 0,
    auto,
  }
}

export default function Game() {
  const [params] = useSearchParams()
  const requestedSession = params.get('session')
  const [sessionId, setSessionId] = useState<string | null>(null)
  const [scenarioId, setScenarioId] = useState<string | null>(null)
  const [scenarioTitle, setScenarioTitle] = useState('')
  const [scenarioMissing, setScenarioMissing] = useState(false)
  const [sessionName, setSessionName] = useState('')
  const [notes, setNotes] = useState('')
  const [kind, setKind] = useState<Kind>('skill')
  const [difficulty, setDifficulty] = useState('常规')
  const [skillValue, setSkillValue] = useState(55)
  const [talk, setTalk] = useState('我向门内看了一眼。')
  const [response, setResponse] = useState('反击')
  const [effect, setEffect] = useState('缴械')
  const [defenderEffect, setDefenderEffect] = useState('击倒')
  const [bonusDice, setBonusDice] = useState(0)
  const [penaltyDice, setPenaltyDice] = useState(0)
  const [sanityNow, setSanityNow] = useState(45)
  const [successLoss, setSuccessLoss] = useState('0')
  const [failureLoss, setFailureLoss] = useState('1D6')
  const [intelligence, setIntelligence] = useState(50)
  const [player, setPlayer] = useState<Person>(() => freshPerson('调查员', false))
  const [other, setOther] = useState<Person>(() => freshPerson('对方', true))
  const [playerBonus, setPlayerBonus] = useState(ZERO_DB)
  const [llm, setLlm] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [log, setLog] = useState<LogItem[]>([])
  const [prefillNote, setPrefillNote] = useState('')
  const lock = useRef(false)

  const waiting = useMemo(() => log.some((item) => item.type === 'pending'), [log])

  useEffect(() => {
    if (!requestedSession) return
    let cancelled = false
    getSession(requestedSession)
      .then((session) => {
        if (!cancelled) applyLoaded(session)
      })
      .catch((err: unknown) => {
        if (!cancelled) setError(err instanceof Error ? err.message : '会话读取失败')
      })
    return () => {
      cancelled = true
    }
  }, [requestedSession])

  useEffect(() => {
    if (!scenarioId) {
      setScenarioTitle('')
      setScenarioMissing(false)
      return
    }
    let cancelled = false
    getScenario(scenarioId)
      .then((scenario) => {
        if (cancelled) return
        setScenarioTitle(scenario.title)
        setScenarioMissing(false)
      })
      .catch(() => {
        if (cancelled) return
        setScenarioTitle('')
        setScenarioMissing(true)
      })
    return () => {
      cancelled = true
    }
  }, [scenarioId])

  function applyLoaded(session: GameSession) {
    const sheet = session.investigator
    setSessionId(session.id)
    setScenarioId(session.scenario_id)
    setSessionName(session.name)
    setNotes(session.notes || '')
    setSanityNow(sheet.san)
    if (typeof sheet.stats.INT === 'number') setIntelligence(sheet.stats.INT)
    setPlayer((current) => ({
      ...current,
      id: sheet.id || sheet.name || current.id,
      hp: sheet.hp,
      max_hp: sheet.max_hp,
      dex: typeof sheet.stats.DEX === 'number' ? sheet.stats.DEX : current.dex,
      con: typeof sheet.stats.CON === 'number' ? sheet.stats.CON : current.con,
      fight: skillOf(sheet.skills ?? [], '格斗') ?? current.fight,
      dodge: skillOf(sheet.skills ?? [], '闪避') ?? current.dodge,
      shoot: skillOf(sheet.skills ?? [], '射击') ?? current.shoot,
      first_aid: skillOf(sheet.skills ?? [], '急救') ?? current.first_aid,
      medicine: skillOf(sheet.skills ?? [], '医学') ?? current.medicine,
    }))
    const library = skillOf(sheet.skills ?? [], '图书馆使用')
    if (typeof library === 'number') setSkillValue(library)
    const bonus = (sheet.derived as { damage_bonus?: unknown } | undefined)?.damage_bonus
    if (bonus && typeof bonus === 'object') {
      const record = bonus as { dice?: unknown; sides?: unknown; flat?: unknown; build?: unknown }
      if (Number.isInteger(record.dice) && Number.isInteger(record.sides) && Number.isInteger(record.flat)) {
        setPlayerBonus({
          dice: record.dice as number,
          sides: record.sides as number,
          flat: record.flat as number,
          build: Number.isInteger(record.build) ? (record.build as number) : 0,
        })
      }
    }
    setPrefillNote(
      session.pending_roll
        ? `已加载「${session.name}」。上次停在待掷，请重新提交同一行动，再点掷骰。`
        : `已加载「${session.name}」。生命和技能来自会话，不是在页面上现算的。`,
    )
  }

  function syncFromEvents(events: GameEvent[]) {
    for (const event of events) {
      if (event.event !== 'vitals') continue
      const people = event.data.people
      if (Array.isArray(people)) {
        setPlayer((current) => {
          const match = people.find((person) => {
            if (!person || typeof person !== 'object') return false
            return (person as { id?: unknown }).id === current.id
          }) as { hp?: unknown } | undefined
          if (!match || typeof match.hp !== 'number') return current
          return { ...current, hp: match.hp }
        })
      }
      if (typeof event.data.san === 'number') setSanityNow(event.data.san)
    }
  }

  async function saveNotes() {
    if (!sessionId) {
      setError('还没有打开会话。请从大厅加载，或在建卡确认页保存。')
      return
    }
    setBusy(true)
    setError('')
    try {
      const saved = await updateSession(sessionId, { name: sessionName.trim() || '未名会话', notes })
      setSessionName(saved.name)
      setPrefillNote(`已保存备注。生命仍是 ${saved.investigator.hp}，这个按钮不会加血。`)
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : '保存失败')
    } finally {
      setBusy(false)
    }
  }

  function payloadFor(click: boolean, extra: Partial<ActPayload> = {}): ActPayload {
    const base: ActPayload = { kind, click, llm, ...extra }
    if (sessionId) base.session_id = sessionId
    if (kind === 'skill') return { ...base, value: skillValue, difficulty, bonus_dice: bonusDice, penalty_dice: penaltyDice }
    if (kind === 'talk') return { ...base, text: talk }
    if (kind === 'sanity') return { ...base, current: sanityNow, success: successLoss, failure: failureLoss }
    if (kind === 'insight') return { ...base, intelligence }
    const answer = kind === 'maneuver' ? response : response === '战技' ? '反击' : response
    if (kind === 'maneuver') {
      return {
        ...base,
        attacker: combatant(player, playerBonus),
        defender: combatant(other),
        response: answer,
        effect,
        defender_effect: answer === '战技' ? defenderEffect : undefined,
        bonus_dice: bonusDice,
        penalty_dice: penaltyDice,
      }
    }
    if (kind === 'melee') return { ...base, attacker: combatant(player, playerBonus), defender: combatant(other), response: answer }
    if (kind === 'shot') {
      return { ...base, attacker: combatant(player, playerBonus), target: combatant(other), difficulty, bonus_dice: bonusDice, penalty_dice: penaltyDice }
    }
    return { ...base, actor: combatant(player, playerBonus), target: combatant(other) }
  }

  async function send(payload: ActPayload, pendingId?: string) {
    if (lock.current) return
    lock.current = true
    setError('')
    setBusy(true)
    try {
      const events = await act(payload)
      syncFromEvents(events)
      setLog((current) => {
        const kept = pendingId ? current.filter((item) => item.id !== pendingId) : current
        return [...kept, ...eventsToLog(events, payload)]
      })
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : '行动失败')
    } finally {
      lock.current = false
      setBusy(false)
    }
  }

  function prefill() {
    const raw = sessionStorage.getItem(INVESTIGATOR_KEY)
    if (!raw) {
      setPrefillNote('本机没有建卡摘要。')
      return
    }
    try {
      const draft = JSON.parse(raw) as {
        name?: string
        stats?: Record<string, number>
        derived?: { hp?: number; sanity?: number; damage_bonus?: typeof ZERO_DB } | null
        sheet?: { skills?: Array<{ name: string; label: string; total: number }> } | null
      }
      const skillTotal = (name: string) => draft.sheet?.skills?.find((item) => item.name === name)?.total
      setPlayer((current) => ({
        ...current,
        id: draft.name || current.id,
        hp: draft.derived?.hp ?? current.hp,
        max_hp: draft.derived?.hp ?? current.max_hp,
        dex: draft.stats?.DEX ?? current.dex,
        con: draft.stats?.CON ?? current.con,
        fight: skillTotal('格斗') ?? current.fight,
        dodge: skillTotal('闪避') ?? current.dodge,
        shoot: skillTotal('射击') ?? current.shoot,
        first_aid: skillTotal('急救') ?? current.first_aid,
        medicine: skillTotal('医学') ?? current.medicine,
      }))
      if (typeof draft.derived?.sanity === 'number') setSanityNow(draft.derived.sanity)
      const bonus = draft.derived?.damage_bonus
      if (bonus && Number.isInteger(bonus.dice) && Number.isInteger(bonus.sides) && Number.isInteger(bonus.flat)) {
        setPlayerBonus({ dice: bonus.dice, sides: bonus.sides, flat: bonus.flat, build: bonus.build ?? 0 })
      }
      if (typeof draft.stats?.INT === 'number') setIntelligence(draft.stats.INT)
      const library = draft.sheet?.skills?.find((item) => item.name === '图书馆使用')
      if (library) setSkillValue(library.total)
      setPrefillNote(`已带入 ${draft.name ?? '调查员'} 的摘要。技能值取引擎算过的总值，没有在这里重算。`)
    } catch {
      setPrefillNote('建卡摘要无法读取。')
    }
  }

  return (
    <div className="stack">
      <header className="page-head">
        <p className="kicker">跑团</p>
        <h1>行动与掷骰</h1>
        <p className="lede">
          先提交行动。若需要你的骰，页面会停住；只有按下「掷骰」才会请引擎掷 d100。叙事只用接口返回的文字。
          <Link to="/rules"> 查规则</Link>
        </p>
      </header>
      <section className="card stack">
        <div className="spread">
          <h2>{sessionId ? sessionName || '当前会话' : '未加载会话'}</h2>
          <div className="row">
            <Button tone="secondary" disabled={!sessionId || !scenarioId || busy || waiting} onClick={() => void send({ kind: 'talk', opening: true, llm: false, session_id: sessionId ?? undefined })}>
              读开场
            </Button>
            <Button tone="secondary" disabled={!sessionId || busy} onClick={() => void saveNotes()}>
              保存备注
            </Button>
          </div>
        </div>
        <div className="form-grid">
          <Field label="名称">
            <TextInput aria-label="会话名称" value={sessionName} onChange={(event) => setSessionName(event.target.value)} disabled={!sessionId} />
          </Field>
          <Field label="备注" hint="只记文字。生命、理智和技能点不会从这里改。">
            <TextInput aria-label="备注" value={notes} onChange={(event) => setNotes(event.target.value)} disabled={!sessionId} />
          </Field>
        </div>
        <p className="quiet">
          {scenarioTitle ? `当前剧本：${scenarioTitle}。开场文字来自剧本，不代替检定。` : ''}
          {scenarioMissing ? '会话里记录的剧本已经不在目录中。' : ''}
          {!scenarioTitle && !scenarioMissing ? '未选择剧本，仍可直接行动。' : ''}
          {sessionId
            ? ' 提交行动时会带上这个会话。待掷和结算后的生命、理智由规则结果写回。'
            : ' 从大厅加载会话后，这里会带入调查员。登录后只能打开自己的会话。'}
        </p>
      </section>
      {error ? <Banner tone="error">{error}</Banner> : null}
      {prefillNote ? <Banner tone="ok">{prefillNote}</Banner> : null}
      <div className="grid-2">
        <section className="card stack">
          <div className="spread">
            <h2>行动</h2>
            {busy ? <Spinner label="等待接口" /> : null}
          </div>
          <div className="badges">
            {KINDS.map((item) => (
              <button key={item.id} type="button" className="badge" aria-pressed={kind === item.id} onClick={() => setKind(item.id)}>
                {item.label}
              </button>
            ))}
          </div>
          {kind === 'skill' || kind === 'shot' || kind === 'maneuver' ? (
            <div className="form-grid">
              <Field label="奖励骰" hint="与惩罚骰一对一抵消。通常不超过两枚。">
                <NumberStepper label="奖励骰" value={bonusDice} max={2} onChange={setBonusDice} />
              </Field>
              <Field label="惩罚骰" hint="体格带来的战技惩罚由服务端另计。">
                <NumberStepper label="惩罚骰" value={penaltyDice} max={2} onChange={setPenaltyDice} />
              </Field>
            </div>
          ) : null}
          {kind === 'skill' ? (
            <div className="form-grid">
              <Field label="技能值" hint="填你角色卡上的总值，成败由引擎判定。">
                <NumberStepper label="技能值" value={skillValue} max={99} onChange={setSkillValue} />
              </Field>
              <Field label="难度">
                <select className="input" value={difficulty} onChange={(event) => setDifficulty(event.target.value)}>
                  <option>常规</option>
                  <option>困难</option>
                  <option>极难</option>
                </select>
              </Field>
            </div>
          ) : null}
          {kind === 'talk' ? (
            <Field label="说的话">
              <textarea className="input" value={talk} onChange={(event) => setTalk(event.target.value)} />
            </Field>
          ) : null}
          {kind === 'sanity' ? (
            <div className="form-grid">
              <Field label="当前理智">
                <NumberStepper label="当前理智" value={sanityNow} max={99} onChange={setSanityNow} />
              </Field>
              <Field label="成功损失" hint="例如 0 或 1">
                <TextInput value={successLoss} onChange={(event) => setSuccessLoss(event.target.value)} />
              </Field>
              <Field label="失败损失" hint="例如 1D6 或 1D4+1">
                <TextInput value={failureLoss} onChange={(event) => setFailureLoss(event.target.value)} />
              </Field>
            </div>
          ) : null}
          {kind === 'insight' ? (
            <Field label="智力">
              <NumberStepper label="智力" value={intelligence} max={99} onChange={setIntelligence} />
            </Field>
          ) : null}
          {kind === 'maneuver' ? (
            <div className="form-grid">
              <Field label="效果" hint="缴械、击倒、抱摔和拖拽不另造成伤害。">
                <select className="input" value={effect} onChange={(event) => setEffect(event.target.value)}>
                  <option>缴械</option>
                  <option>击倒</option>
                  <option>抱摔</option>
                  <option>拖拽</option>
                </select>
              </Field>
              <Field label="对方回应">
                <select className="input" value={response} onChange={(event) => setResponse(event.target.value)}>
                  <option>反击</option>
                  <option>闪避</option>
                  <option>战技</option>
                  <option>无</option>
                </select>
              </Field>
              {response === '战技' ? (
                <Field label="对方的战技" hint="对方若以战技回应，成功时用这个效果，不造成伤害。">
                  <select className="input" value={defenderEffect} onChange={(event) => setDefenderEffect(event.target.value)}>
                    <option>缴械</option>
                    <option>击倒</option>
                    <option>抱摔</option>
                    <option>拖拽</option>
                  </select>
                </Field>
              ) : null}
            </div>
          ) : null}
          {kind === 'melee' || kind === 'shot' || kind === 'maneuver' || kind === 'first_aid' || kind === 'medicine' ? (
            <div className="stack">
              {kind === 'melee' ? (
                <Field label="对方回应">
                  <select className="input" value={response} onChange={(event) => setResponse(event.target.value)}>
                    <option>反击</option>
                    <option>闪避</option>
                    <option>无</option>
                  </select>
                </Field>
              ) : null}
              {kind === 'shot' ? (
                <Field label="射击难度">
                  <select className="input" value={difficulty} onChange={(event) => setDifficulty(event.target.value)}>
                    <option>常规</option>
                    <option>困难</option>
                    <option>极难</option>
                  </select>
                </Field>
              ) : null}
              <PersonFields title="你" person={player} onChange={setPlayer} />
              <PersonFields title="对方" person={other} onChange={setOther} allowAuto />
            </div>
          ) : null}
          <label className="check">
            <input type="checkbox" checked={llm} onChange={(event) => setLlm(event.target.checked)} />
            调用模型改写叙事（默认关闭）
          </label>
          <div className="row">
            <Button disabled={busy || waiting} onClick={() => void send(payloadFor(false))}>
              提交行动
            </Button>
            <Button tone="secondary" onClick={prefill}>
              从建卡带入
            </Button>
          </div>
          {waiting ? <p className="quiet">还有一次掷骰没完成，先处理对话里的按钮。</p> : null}
        </section>
        <section className="card stack">
          <h2>记录</h2>
          {log.length === 0 ? <p className="empty">还没有行动。提交之后，叙事、出目和生命体征会按时间排在这里。</p> : null}
          <div className="transcript">
            {log.map((item) => (
              <LogCard key={item.id} item={item} busy={busy} onRoll={(pending) => void send(rollPayload(pending), pending.id)} />
            ))}
          </div>
        </section>
      </div>
    </div>
  )
}

function rollPayload(pending: Extract<LogItem, { type: 'pending' }>): ActPayload {
  const attackerRoll = pending.data.attacker_roll
  return {
    ...pending.payload,
    click: true,
    ...(typeof attackerRoll === 'number' ? { attacker_roll: attackerRoll } : {}),
  }
}

function eventsToLog(events: GameEvent[], payload: ActPayload): LogItem[] {
  const items: LogItem[] = []
  for (const event of events) {
    if (event.event === 'pending_roll') {
      items.push({ id: logId(), type: 'pending', data: event.data, payload })
    } else if (event.event === 'roll') {
      items.push({ id: logId(), type: 'roll', data: event.data })
    } else if (event.event === 'vitals') {
      items.push({ id: logId(), type: 'vitals', data: event.data })
    } else if (event.event === 'narration') {
      const text = event.data.text
      if (typeof text === 'string' && text) items.push({ id: logId(), type: 'narration', text, refs: ruleRefs(event.data.refs) })
    }
  }
  return items
}

function ruleRefs(value: unknown): RuleRef[] {
  if (!Array.isArray(value)) return []
  return value
    .filter((item) => item && typeof item === 'object')
    .slice(0, 2)
    .map((item) => {
      const row = item as Record<string, unknown>
      return {
        heading: typeof row.heading === 'string' ? row.heading : undefined,
        chapter: typeof row.chapter === 'string' ? row.chapter : undefined,
        excerpt: typeof row.excerpt === 'string' ? row.excerpt : undefined,
      }
    })
}

function RuleRefs({ refs }: { refs: RuleRef[] }) {
  const shown = refs.filter((ref) => ref.heading || ref.excerpt)
  if (!shown.length) return null
  return (
    <details className="rule-refs">
      <summary>参考章节</summary>
      {shown.map((ref, index) => (
        <p key={`${ref.heading ?? '条文'}-${index}`}>
          {ref.heading || ref.chapter || '条文'}
          {ref.excerpt ? `：${ref.excerpt}` : ''}
        </p>
      ))}
    </details>
  )
}

function diceNote(data: Record<string, unknown>): string {
  const net = data.net
  const kind = data.net_kind
  const options = Array.isArray(data.options) ? data.options.map((item) => String(item)).join(' / ') : ''
  const parts: string[] = []
  if (kind === 'bonus' && typeof net === 'number') parts.push(`净奖励骰 ${net}`)
  if (kind === 'penalty' && typeof net === 'number') parts.push(`净惩罚骰 ${Math.abs(net)}`)
  if (kind === 'none' && ((typeof data.bonus_dice === 'number' && data.bonus_dice > 0) || (typeof data.penalty_dice === 'number' && data.penalty_dice > 0))) {
    parts.push('奖励与惩罚已抵消')
  }
  if (options) parts.push(`候选 ${options}`)
  return parts.join(' · ')
}

function ManeuverNote({ data }: { data: unknown }) {
  if (!data || typeof data !== 'object') return null
  const row = data as { effect?: unknown; applied?: unknown; reason?: unknown; unsupported?: unknown }
  const unsupported = Array.isArray(row.unsupported) ? row.unsupported.map((item) => String(item)).join('、') : ''
  return (
    <p>
      战技 {String(row.effect ?? '')}
      {row.applied ? ' 已生效' : ' 未生效'}
      {typeof row.reason === 'string' && row.reason ? ` · ${row.reason}` : ''}
      {unsupported ? ` · 尚未做成：${unsupported}` : ''}
    </p>
  )
}

function LogCard({
  item,
  busy,
  onRoll,
}: {
  item: LogItem
  busy: boolean
  onRoll: (item: Extract<LogItem, { type: 'pending' }>) => void
}) {
  if (item.type === 'narration') {
    return (
      <article className="bubble bubble-kp">
        <header>守秘人</header>
        <p>{item.text}</p>
        <RuleRefs refs={item.refs} />
      </article>
    )
  }
  if (item.type === 'roll') {
    const level = item.data.level
    return (
      <article className="bubble bubble-roll">
        <header>出目</header>
        <p>
          {String(item.data.kind ?? '检定')} {String(item.data.roll ?? '')}
          {typeof level === 'string' ? ` · ${level}` : ' · 等级尚未结算'}
        </p>
        {diceNote(item.data) ? <p>{diceNote(item.data)}</p> : null}
      </article>
    )
  }
  if (item.type === 'vitals') {
    const people = Array.isArray(item.data.people) ? item.data.people : []
    return (
      <article className="bubble bubble-vitals">
        <header>体征</header>
        {people.map((person, index) => {
          const row = person as Record<string, unknown>
          return (
            <p key={`${String(row.id)}-${index}`}>
              {String(row.id ?? '角色')} 生命 {String(row.hp ?? '—')}
              {row.dying ? ' · 濒死' : ''}
              {row.unconscious ? ' · 昏迷' : ''}
              {row.dead ? ' · 死亡' : ''}
              {row.prone ? ' · 倒地' : ''}
              {row.disarmed ? ' · 缴械' : ''}
              {row.restrained ? ' · 被压制' : ''}
              {row.moved ? ' · 被拖拽' : ''}
            </p>
          )
        })}
        {typeof item.data.san === 'number' ? <p>理智 {item.data.san}</p> : null}
        {typeof item.data.loss === 'number' ? <p>本次损失 {item.data.loss}</p> : null}
        {typeof item.data.damage === 'number' ? <p>伤害 {item.data.damage}</p> : null}
        <ManeuverNote data={item.data.maneuver} />
      </article>
    )
  }
  return (
    <article className="bubble bubble-wait">
      <header>等待掷骰</header>
      <p>
        {String(item.data.kind ?? '检定')}
        {item.data.value !== undefined ? ` · 目标值 ${String(item.data.value)}` : ''}
        {typeof item.data.difficulty === 'string' ? ` · ${item.data.difficulty}` : ''}
        {diceNote(item.data) ? ` · ${diceNote(item.data)}` : ''}
      </p>
      <Button roll waiting={!busy} disabled={busy} onClick={() => onRoll(item)}>
        {busy ? '正在掷' : '掷骰'}
      </Button>
    </article>
  )
}

function PersonFields({
  title,
  person,
  onChange,
  allowAuto = false,
}: {
  title: string
  person: Person
  onChange: (person: Person) => void
  allowAuto?: boolean
}) {
  const set = (patch: Partial<Person>) => onChange({ ...person, ...patch })
  return (
    <div className="stack">
      <h3>{title}</h3>
      <div className="form-grid">
        <Field label="名称">
          <TextInput value={person.id} onChange={(event) => set({ id: event.target.value })} />
        </Field>
        <Field label="伤害骰">
          <TextInput value={person.damage} onChange={(event) => set({ damage: event.target.value })} />
        </Field>
        <Field label="生命">
          <NumberStepper label={`${title}生命`} value={person.hp} onChange={(hp) => set({ hp })} />
        </Field>
        <Field label="最大生命">
          <NumberStepper label={`${title}最大生命`} value={person.max_hp} min={1} onChange={(max_hp) => set({ max_hp })} />
        </Field>
        <Field label="敏捷">
          <NumberStepper label={`${title}敏捷`} value={person.dex} onChange={(dex) => set({ dex })} />
        </Field>
        <Field label="体质">
          <NumberStepper label={`${title}体质`} value={person.con} onChange={(con) => set({ con })} />
        </Field>
        <Field label="体格">
          <NumberStepper label={`${title}体格`} value={person.build} min={-2} max={6} onChange={(build) => set({ build })} />
        </Field>
        <Field label="格斗">
          <NumberStepper label={`${title}格斗`} value={person.fight} onChange={(fight) => set({ fight })} />
        </Field>
        <Field label="闪避">
          <NumberStepper label={`${title}闪避`} value={person.dodge} onChange={(dodge) => set({ dodge })} />
        </Field>
        <Field label="射击">
          <NumberStepper label={`${title}射击`} value={person.shoot} onChange={(shoot) => set({ shoot })} />
        </Field>
        <Field label="急救">
          <NumberStepper label={`${title}急救`} value={person.first_aid} onChange={(first_aid) => set({ first_aid })} />
        </Field>
        <Field label="医学">
          <NumberStepper label={`${title}医学`} value={person.medicine} onChange={(medicine) => set({ medicine })} />
        </Field>
      </div>
      {allowAuto ? (
        <label className="check">
          <input type="checkbox" checked={person.auto} onChange={(event) => set({ auto: event.target.checked })} />
          对方由引擎代掷
        </label>
      ) : null}
    </div>
  )
}

function skillOf(skills: object[], name: string): number | undefined {
  const found = skills.find((skill) => {
    const row = skill as { label?: unknown; name?: unknown; total?: unknown }
    const label = String(row.label ?? row.name ?? '')
    return label === name || label.startsWith(name)
  }) as { total?: unknown } | undefined
  return typeof found?.total === 'number' ? found.total : undefined
}

function combatant(person: Person, bonus: typeof ZERO_DB = ZERO_DB): Record<string, unknown> {
  return {
    id: person.id,
    hp: person.hp,
    max_hp: person.max_hp,
    dex: person.dex,
    con: person.con,
    fight: person.fight,
    dodge: person.dodge,
    shoot: person.shoot,
    first_aid: person.first_aid,
    medicine: person.medicine,
    damage: person.damage,
    build: person.build,
    db: bonus,
    armor: 0,
    auto: person.auto,
  }
}
