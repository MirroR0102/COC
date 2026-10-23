import { useEffect, useMemo, useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { act, getScenario, getSession, updateSession, type ActKind, type ActPayload, type GameEvent, type GameSession } from '../api/client'
import { CheckRow, Choice, Field, Notice, NumberStepper, PageIntro } from '../components/fields'
import { INVESTIGATOR_KEY } from '../create/model'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { ScrollArea } from '@/components/ui/scroll-area'
import { Separator } from '@/components/ui/separator'
import { Sheet, SheetContent, SheetHeader, SheetTitle, SheetTrigger } from '@/components/ui/sheet'
import { Switch } from '@/components/ui/switch'
import { Tabs, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { Textarea } from '@/components/ui/textarea'

type Kind = ActKind

type BarrageRow = { name: string; bullets: number; gap: number; halfHidden: boolean }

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
  str: number
  pow: number
  app: number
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
  { id: 'wait', label: '跳过本轮' },
  { id: 'seek_cover', label: '寻找掩体' },
]

const EFFECTS = ['缴械', '击倒', '抱摔', '拖拽', '持续劣势', '撞落', '推出窗外', '吸取属性']
const FALL_EFFECTS = new Set(['撞落', '推出窗外'])
const FLAG_LABEL: Record<string, string> = {
  disarmed: '缴械',
  prone: '倒地',
  restrained: '擒抱',
  moved: '移位',
  disadvantaged: '持续劣势',
  knocked_off: '撞落',
  through_window: '推出窗外',
}
const DRAIN_LABEL: Record<string, string> = { str: '力量', con: '体质', pow: 'POW', dex: '敏捷', app: '外貌' }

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
    str: 50,
    pow: 50,
    app: 50,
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
  const [skillName, setSkillName] = useState('图书馆使用')
  const [skillValue, setSkillValue] = useState(55)
  const [marks, setMarks] = useState<string[]>([])
  const [markValues, setMarkValues] = useState<Record<string, number>>({})
  const [talk, setTalk] = useState('我向门内看了一眼。')
  const [response, setResponse] = useState('反击')
  const [effect, setEffect] = useState('缴械')
  const [defenderEffect, setDefenderEffect] = useState('击倒')
  const [disadvantageMode, setDisadvantageMode] = useState<'penalty_on_target' | 'bonus_vs_target'>('penalty_on_target')
  const [fallFeet, setFallFeet] = useState('')
  const [fallSurface, setFallSurface] = useState('')
  const [drainChar, setDrainChar] = useState('STR')
  const [drainFormula, setDrainFormula] = useState('1D10')
  const [drainPermanent, setDrainPermanent] = useState(true)
  const [opposedPow, setOpposedPow] = useState(false)
  const [boutRounds, setBoutRounds] = useState<number | null>(null)
  const [board, setBoard] = useState<Record<string, Record<string, unknown>>>({})
  const [phobias, setPhobias] = useState<Array<{ id: string; summary?: string }>>([])
  const [manias, setManias] = useState<Array<{ id: string; summary?: string }>>([])
  const [symptomId, setSymptomId] = useState('')
  const [underlying, setUnderlying] = useState(false)
  const [care, setCare] = useState<'private' | 'asylum'>('private')
  const [asylumThreshold, setAsylumThreshold] = useState(50)
  const [usePsycho, setUsePsycho] = useState(false)
  const [psychoSkill, setPsychoSkill] = useState(1)
  const [treatmentBlocked, setTreatmentBlocked] = useState(false)
  const [facingPhobia, setFacingPhobia] = useState(false)
  const [fightOrFlee, setFightOrFlee] = useState(false)
  const [facingMania, setFacingMania] = useState(false)
  const [maniaImmersed, setManiaImmersed] = useState(false)
  const [expandTables, setExpandTables] = useState(false)
  const [bonusDice, setBonusDice] = useState(0)
  const [penaltyDice, setPenaltyDice] = useState(0)
  const [shotMode, setShotMode] = useState<'single' | 'semiauto' | 'full_auto' | 'short_burst'>('single')
  const [barrageRows, setBarrageRows] = useState<BarrageRow[]>([{ name: '', bullets: 8, gap: 0, halfHidden: false }])
  const [burstSize, setBurstSize] = useState(2)
  const [malfunction, setMalfunction] = useState(0)
  const [faultKind, setFaultKind] = useState<'哑弹' | '卡壳'>('卡壳')
  const [halfHidden, setHalfHidden] = useState(false)
  const [attacksPerRound, setAttacksPerRound] = useState(1)
  const [anchor, setAnchor] = useState('教堂')
  const [keyConnection, setKeyConnection] = useState('')
  const [useKeyConnection, setUseKeyConnection] = useState(false)
  const [promoteAnchor, setPromoteAnchor] = useState(false)
  const [newKeyConnection, setNewKeyConnection] = useState('')
  const [cureChoice, setCureChoice] = useState('')
  const [volley, setVolley] = useState(2)
  const [magazine, setMagazine] = useState<number | null>(null)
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
      str: typeof sheet.stats.STR === 'number' ? sheet.stats.STR : current.str,
      pow: typeof sheet.stats.POW === 'number' ? sheet.stats.POW : current.pow,
      app: typeof sheet.stats.APP === 'number' ? sheet.stats.APP : current.app,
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
    setBoutRounds(typeof sheet.bout_rounds === 'number' ? sheet.bout_rounds : null)
    setBoard(session.combat_status && typeof session.combat_status === 'object' ? session.combat_status : {})
    setPhobias(Array.isArray(sheet.phobias) ? sheet.phobias : [])
    setManias(Array.isArray(sheet.manias) ? sheet.manias : [])
    setSymptomId(typeof sheet.symptom_id === 'string' ? sheet.symptom_id : '')
    setUnderlying(sheet.underlying_insanity === true)
    setKeyConnection(typeof sheet.key_connection === 'string' ? sheet.key_connection : '')
    setTreatmentBlocked(sheet.treatment_blocked_next === true)
    if (sheet.treatment_care === 'asylum' || sheet.treatment_care === 'private') setCare(sheet.treatment_care)
    setMagazine(typeof sheet.magazine === 'number' ? sheet.magazine : null)
    setMarks(Array.isArray(sheet.skill_marks) ? sheet.skill_marks.filter((item): item is string => typeof item === 'string') : [])
    const remembered: Record<string, number> = {}
    for (const skill of sheet.skills ?? []) {
      if (!skill || typeof skill !== 'object') continue
      const row = skill as { label?: unknown; name?: unknown; total?: unknown }
      const label = typeof row.label === 'string' && row.label.trim() ? row.label.trim() : typeof row.name === 'string' ? row.name.trim() : ''
      if (label && typeof row.total === 'number') remembered[label] = row.total
    }
    setMarkValues(remembered)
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
          const next = { ...current, hp: match.hp }
          const row = match as Record<string, unknown>
          for (const key of ['str', 'con', 'pow', 'dex', 'app'] as const) {
            if (typeof row[key] === 'number') next[key] = row[key]
          }
          return next
        })
      }
      if (typeof event.data.san === 'number') setSanityNow(event.data.san)
      if (typeof event.data.skill_mark === 'string' && event.data.skill_mark.trim()) {
        const name = event.data.skill_mark.trim()
        setMarks((current) => (current.includes(name) ? current : [...current, name]))
        setMarkValues((current) => ({ ...current, [name]: current[name] ?? skillValue }))
      }
      if (event.data.clear_skill_marks === true) setMarks([])
      if (Array.isArray(event.data.skills_patch)) {
        for (const change of event.data.skills_patch) {
          if (!change || typeof change !== 'object') continue
          const row = change as { label?: unknown; total?: unknown }
          if (typeof row.label !== 'string' || typeof row.total !== 'number') continue
          const name = row.label
          const total = row.total
          setMarkValues((current) => ({ ...current, [name]: total }))
          if (name === skillName.trim()) setSkillValue(total)
        }
      }
      if (typeof event.data.underlying_insanity === 'boolean') setUnderlying(event.data.underlying_insanity)
      if (typeof event.data.treatment_blocked_next === 'boolean') setTreatmentBlocked(event.data.treatment_blocked_next)
      if (typeof event.data.bout_rounds === 'number') setBoutRounds(event.data.bout_rounds)
      if (typeof event.data.magazine_left === 'number') setMagazine(event.data.magazine_left)
      if ('key_connection' in event.data) {
        const next = event.data.key_connection
        setKeyConnection(typeof next === 'string' ? next : '')
      }
      if (typeof event.data.remove_phobia_id === 'string') {
        const id = event.data.remove_phobia_id
        setPhobias((current) => current.filter((item) => item.id !== id))
        setCureChoice('')
      }
      if (typeof event.data.remove_mania_id === 'string') {
        const id = event.data.remove_mania_id
        setManias((current) => current.filter((item) => item.id !== id))
        setCureChoice('')
      }
      if (event.data.cover_penalty_on_shooter === true) {
        setHalfHidden(true)
        setBarrageRows((current) => current.map((row, index) => (index === 0 ? { ...row, halfHidden: true } : row)))
      }
      if (typeof event.data.symptom_id === 'string') setSymptomId(event.data.symptom_id)
      rememberEntry(event.data.phobia_id, event.data.phobia_summary, setPhobias)
      rememberEntry(event.data.mania_id, event.data.mania_summary, setManias)
      const maneuver = event.data.maneuver
      if (maneuver && typeof maneuver === 'object' && (maneuver as { applied?: unknown }).applied === true && Array.isArray(people)) {
        setBoard((current) => rememberStatus(current, people, maneuver as Record<string, unknown>))
      }
    }
  }

  async function toggleUnderlying(checked: boolean) {
    setUnderlying(checked)
    if (!sessionId) return
    try {
      await updateSession(sessionId, { underlying_insanity: checked })
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : '潜在疯狂标记没有写回')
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
    if (kind === 'skill' || kind === 'melee' || kind === 'shot' || kind === 'maneuver') {
      base.underlying_insanity = underlying
      base.facing_phobia_trigger = facingPhobia
      base.phobia_fight_or_flee = fightOrFlee
      base.facing_mania_trigger = facingMania
      base.mania_immersed = maniaImmersed
    }
    if (kind === 'skill') {
      const label = skillName.trim()
      return { ...base, value: skillValue, difficulty, bonus_dice: bonusDice, penalty_dice: penaltyDice, ...(label ? { skill_label: label } : {}) }
    }
    if (kind === 'talk') return { ...base, text: talk }
    if (kind === 'wait') return base
    if (kind === 'seek_cover') return { ...base, actor: combatant(player), attacks_per_round: attacksPerRound }
    if (kind === 'sanity') return { ...base, current: sanityNow, success: successLoss, failure: failureLoss }
    if (kind === 'insight') return { ...base, intelligence, expand_tables: expandTables }
    const answer = kind === 'maneuver' ? response : response === '战技' ? '反击' : response
    if (kind === 'maneuver') {
      const body: ActPayload = {
        ...base,
        attacker: combatant(player, playerBonus),
        defender: combatant(other),
        response: answer,
        effect,
        defender_effect: answer === '战技' ? defenderEffect : undefined,
        bonus_dice: bonusDice,
        penalty_dice: penaltyDice,
      }
      if (effect === '持续劣势' || (answer === '战技' && defenderEffect === '持续劣势')) {
        body.disadvantage_mode = disadvantageMode
      }
      if (FALL_EFFECTS.has(effect) || (answer === '战技' && FALL_EFFECTS.has(defenderEffect))) {
        const feet = Number(fallFeet)
        if (fallFeet.trim() !== '' && fallSurface && Number.isInteger(feet) && feet >= 0) {
          body.fall_feet = feet
          body.fall_surface = fallSurface
        }
      }
      if (effect === '吸取属性' || (answer === '战技' && defenderEffect === '吸取属性')) {
        body.drain_characteristic = drainChar
        body.drain_formula = drainFormula.trim() || '1D10'
        body.drain_permanent = drainPermanent
        body.opposed_pow = opposedPow
      }
      return body
    }
    if (kind === 'melee') return { ...base, attacker: combatant(player, playerBonus), defender: combatant(other), response: answer }
    if (kind === 'shot') {
      const body: ActPayload = { ...base, attacker: combatant(player, playerBonus), target: combatant(other), difficulty, bonus_dice: bonusDice, penalty_dice: penaltyDice }
      if (shotMode === 'semiauto') return { ...body, kind: 'semiauto', shots: volley }
      if (shotMode === 'full_auto' || shotMode === 'short_burst') {
        const targets =
          shotMode === 'short_burst'
            ? [{ ...combatant(other), half_hidden: halfHidden }]
            : barrageRows.map((row, index) => ({
                ...combatant({ ...other, id: row.name.trim() || (index === 0 ? other.id : `目标${index + 1}`) }),
                bullets: row.bullets,
                gap: index === 0 ? 0 : row.gap,
                half_hidden: row.halfHidden,
              }))
        const autofire: ActPayload = { ...body, kind: 'autofire', mode: shotMode, targets }
        if (shotMode === 'short_burst') autofire.burst_size = burstSize === 3 ? 3 : 2
        if (malfunction > 0) {
          autofire.malfunction = malfunction
          autofire.fault_kind = faultKind
        }
        return autofire
      }
      return body
    }
    return { ...base, actor: combatant(player, playerBonus), target: combatant(other) }
  }

  function developmentPayload(): ActPayload {
    const body: ActPayload = { kind: 'development', click: false, llm, san: sanityNow, san_max: 99 }
    if (sessionId) {
      body.session_id = sessionId
      return body
    }
    body.entries = marks.map((label) => ({ label, value: markValues[label] ?? skillValue, marked: true }))
    return body
  }

  function selfHelpPayload(): ActPayload {
    const body: ActPayload = {
      kind: 'self_help',
      click: false,
      llm,
      anchor: anchor.trim(),
      current: sanityNow,
      san_max: 99,
      use_key_connection: useKeyConnection,
      key_connection: keyConnection.trim(),
      underlying_insanity: underlying,
      promote_to_key_connection: promoteAnchor,
      new_key_connection: newKeyConnection.trim(),
    }
    if (sessionId) body.session_id = sessionId
    return body
  }

  function curePayload(): ActPayload {
    const splitAt = selectedCure.indexOf(':')
    const targetKind = splitAt > 0 ? selectedCure.slice(0, splitAt) : ''
    const targetId = splitAt > 0 ? selectedCure.slice(splitAt + 1) : ''
    const body: ActPayload = {
      kind: 'psycho_cure',
      click: false,
      llm,
      psychoanalysis: psychoSkill,
      current: sanityNow,
      target_kind: targetKind === 'mania' ? 'mania' : 'phobia',
      target_id: targetId,
      phobias,
      manias,
    }
    if (sessionId) body.session_id = sessionId
    return body
  }

  function treatmentPayload(): ActPayload {
    const body: ActPayload = {
      kind: 'treatment',
      click: false,
      llm,
      care,
      current: sanityNow,
      blocked_this_month: treatmentBlocked,
      underlying_insanity: true,
    }
    if (sessionId) body.session_id = sessionId
    if (care === 'asylum') body.asylum_threshold = asylumThreshold
    if (usePsycho) body.psychoanalysis = psychoSkill
    return body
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
        str: draft.stats?.STR ?? current.str,
        pow: draft.stats?.POW ?? current.pow,
        app: draft.stats?.APP ?? current.app,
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

  const boutActive = typeof boutRounds === 'number' && boutRounds > 0
  const combatLocked = boutActive && (kind === 'melee' || kind === 'shot' || kind === 'maneuver' || kind === 'seek_cover')
  const cureOptions = [
    ...phobias.map((item) => ({ value: `phobia:${item.id}`, label: `恐惧 ${item.summary || item.id}` })),
    ...manias.map((item) => ({ value: `mania:${item.id}`, label: `躁狂 ${item.summary || item.id}` })),
  ]
  const selectedCure = cureOptions.some((item) => item.value === cureChoice) ? cureChoice : cureOptions[0]?.value ?? ''

  return (
    <div className="flex flex-col gap-4">
      <PageIntro kicker="跑团" title="行动与掷骰">
        先提交行动。若需要你的骰，页面会停住；只有按下「掷骰」才会请引擎掷 d100。叙事只用接口返回的文字。
        <Link to="/rules" className="underline-offset-4 hover:underline"> 查规则</Link>
      </PageIntro>
      <Card>
        <CardHeader className="flex-row flex-wrap items-center justify-between gap-3">
          <CardTitle>{sessionId ? sessionName || '当前会话' : '未加载会话'}</CardTitle>
          <div className="flex flex-wrap gap-2">
            <Button variant="secondary" disabled={!sessionId || !scenarioId || busy || waiting} onClick={() => void send({ kind: 'talk', opening: true, llm: false, session_id: sessionId ?? undefined })}>
              读开场
            </Button>
            <Button variant="secondary" disabled={!sessionId || busy} onClick={() => void saveNotes()}>
              保存备注
            </Button>
          </div>
        </CardHeader>
        <CardContent className="flex flex-col gap-3">
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="名称">
            <Input aria-label="会话名称" value={sessionName} onChange={(event) => setSessionName(event.target.value)} disabled={!sessionId} />
          </Field>
          <Field label="备注" hint="只记文字。生命、理智和技能点不会从这里改。">
            <Input aria-label="备注" value={notes} onChange={(event) => setNotes(event.target.value)} disabled={!sessionId} />
          </Field>
        </div>
        <p className="text-sm text-muted-foreground">
          {scenarioTitle ? `当前剧本：${scenarioTitle}。开场文字来自剧本，不代替检定。` : ''}
          {scenarioMissing ? '会话里记录的剧本已经不在目录中。' : ''}
          {!scenarioTitle && !scenarioMissing ? '未选择剧本，仍可直接行动。' : ''}
          {sessionId
            ? ' 提交行动时会带上这个会话。待掷和结算后的生命、理智由规则结果写回。'
            : ' 从大厅加载会话后，这里会带入调查员。登录后只能打开自己的会话。'}
        </p>
        </CardContent>
      </Card>
      {error ? <Notice tone="error">{error}</Notice> : null}
      {prefillNote ? <Notice tone="ok">{prefillNote}</Notice> : null}
      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader className="flex-row items-center justify-between">
            <CardTitle>行动</CardTitle>
            {busy ? <span className="text-xs text-muted-foreground">等待接口</span> : null}
          </CardHeader>
          <CardContent className="flex flex-col gap-4">
          <Tabs value={kind} onValueChange={(value) => setKind(value as Kind)}>
            <TabsList className="h-auto flex-wrap">
              {KINDS.map((item) => (
                <TabsTrigger key={item.id} value={item.id}>
                  {item.label}
                </TabsTrigger>
              ))}
            </TabsList>
          </Tabs>
          {kind === 'skill' || kind === 'shot' || kind === 'maneuver' ? (
            <div className="grid gap-3 sm:grid-cols-2">
              <Field label="奖励骰" hint="与惩罚骰一对一抵消。通常不超过两枚。">
                <NumberStepper label="奖励骰" value={bonusDice} max={2} onChange={setBonusDice} />
              </Field>
              <Field label="惩罚骰" hint="体格带来的战技惩罚由服务端另计。">
                <NumberStepper label="惩罚骰" value={penaltyDice} max={2} onChange={setPenaltyDice} />
              </Field>
            </div>
          ) : null}
          {kind === 'skill' ? (
            <div className="grid gap-3 sm:grid-cols-2">
              <Field label="技能名" hint="成功且没有净奖励骰时，给这个技能一个成长标记。">
                <Input value={skillName} onChange={(event) => setSkillName(event.target.value)} />
              </Field>
              <Field label="技能值" hint="填角色卡上的总值。幕间成长之后可以超过 100。">
                <NumberStepper label="技能值" value={skillValue} max={200} onChange={setSkillValue} />
              </Field>
              <Field label="难度">
                <Choice label="难度" value={difficulty} onChange={setDifficulty} options={['常规', '困难', '极难'].map((item) => ({ value: item, label: item }))} />
              </Field>
            </div>
          ) : null}
          {kind === 'talk' ? (
            <Field label="说的话">
              <Textarea value={talk} onChange={(event) => setTalk(event.target.value)} />
            </Field>
          ) : null}
          {kind === 'sanity' ? (
            <div className="grid gap-3 sm:grid-cols-2">
              <Field label="当前理智">
                <NumberStepper label="当前理智" value={sanityNow} max={99} onChange={setSanityNow} />
              </Field>
              <Field label="成功损失" hint="例如 0 或 1">
                <Input value={successLoss} onChange={(event) => setSuccessLoss(event.target.value)} />
              </Field>
              <Field label="失败损失" hint="例如 1D6 或 1D4+1">
                <Input value={failureLoss} onChange={(event) => setFailureLoss(event.target.value)} />
              </Field>
            </div>
          ) : null}
          {kind === 'insight' ? (
            <div className="flex flex-col gap-3">
              <Field label="智力">
                <NumberStepper label="智力" value={intelligence} max={99} onChange={setIntelligence} />
              </Field>
              <CheckRow checked={expandTables} onChange={setExpandTables}>
                展开恐惧或躁狂表（默认不展开）
              </CheckRow>
            </div>
          ) : null}
          {kind === 'maneuver' ? (
            <div className="flex flex-col gap-3">
              <div className="grid gap-3 sm:grid-cols-2">
                <Field label="效果" hint="缴械、击倒、抱摔和拖拽不另造成伤害。新效果只在你填了对应参数时才结算坠落或吸取。">
                  <Choice label="效果" value={effect} onChange={setEffect} options={EFFECTS.map((name) => ({ value: name, label: name }))} />
                </Field>
                <Field label="对方回应">
                  <Choice label="对方回应" value={response} onChange={setResponse} options={['反击', '闪避', '战技', '无'].map((name) => ({ value: name, label: name }))} />
                </Field>
                {response === '战技' ? (
                  <Field label="对方的战技" hint="对方若以战技回应，成功时用这个效果，不造成伤害。">
                    <Choice label="对方的战技" value={defenderEffect} onChange={setDefenderEffect} options={EFFECTS.map((name) => ({ value: name, label: name }))} />
                  </Field>
                ) : null}
              </div>
              <ManeuverExtras
                effect={effect}
                defenderEffect={response === '战技' ? defenderEffect : ''}
                disadvantageMode={disadvantageMode}
                onDisadvantage={setDisadvantageMode}
                fallFeet={fallFeet}
                onFallFeet={setFallFeet}
                fallSurface={fallSurface}
                onFallSurface={setFallSurface}
                drainChar={drainChar}
                onDrainChar={setDrainChar}
                drainFormula={drainFormula}
                onDrainFormula={setDrainFormula}
                drainPermanent={drainPermanent}
                onDrainPermanent={setDrainPermanent}
                opposedPow={opposedPow}
                onOpposedPow={setOpposedPow}
              />
            </div>
          ) : null}
          {kind === 'melee' || kind === 'shot' || kind === 'maneuver' || kind === 'first_aid' || kind === 'medicine' ? (
            <div className="flex flex-col gap-3">
              {kind === 'melee' ? (
                <Field label="对方回应">
                  <Choice label="对方回应" value={response} onChange={setResponse} options={['反击', '闪避', '无'].map((name) => ({ value: name, label: name }))} />
                </Field>
              ) : null}
              {kind === 'shot' ? (
                <div className="flex flex-col gap-3">
                  <Field label="射击方式" hint="半自动按发加惩罚。全自动和短点射按组计算，第 2 组起多惩罚骰，由服务端封顶。">
                    <Choice
                      label="射击方式"
                      value={shotMode}
                      onChange={(value) => setShotMode(value === 'semiauto' || value === 'full_auto' || value === 'short_burst' ? value : 'single')}
                      options={[
                        { value: 'single', label: '单发' },
                        { value: 'semiauto', label: '手枪连射 / 半自动' },
                        { value: 'full_auto', label: '全自动' },
                        { value: 'short_burst', label: '短点射' },
                      ]}
                    />
                  </Field>
                  {shotMode === 'semiauto' ? (
                    <Field label="发数" hint="没有武器表，这里最多 3 发。弹匣不够时，后面的发数不会打出去。">
                      <NumberStepper label="发数" value={volley} min={1} max={3} onChange={setVolley} />
                    </Field>
                  ) : null}
                  {shotMode === 'full_auto' ? (
                    <BarrageTargets
                      rows={barrageRows}
                      capacity={Math.max(3, Math.floor(player.shoot / 10))}
                      fallbackName={other.id}
                      onChange={setBarrageRows}
                    />
                  ) : null}
                  {shotMode === 'short_burst' ? (
                    <Field label="短点射" hint="短点射只有一组，不能打多个目标。">
                      <Choice
                        label="短点射"
                        value={String(burstSize)}
                        onChange={(value) => setBurstSize(value === '3' ? 3 : 2)}
                        options={[
                          { value: '2', label: '2 发' },
                          { value: '3', label: '3 发' },
                        ]}
                      />
                    </Field>
                  ) : null}
                  {shotMode === 'full_auto' || shotMode === 'short_burst' ? (
                    <>
                      {shotMode === 'short_burst' ? (
                        <CheckRow checked={halfHidden} onChange={setHalfHidden}>
                          目标半遮掩
                        </CheckRow>
                      ) : null}
                      <Field label="故障值" hint="0 表示这支枪不故障。出目达到这个值就停火，后面的组不打。">
                        <NumberStepper label="故障值" value={malfunction} max={100} onChange={setMalfunction} />
                      </Field>
                      {malfunction > 0 ? (
                        <Field label="故障种类">
                          <Choice
                            label="故障种类"
                            value={faultKind}
                            onChange={(value) => setFaultKind(value === '哑弹' ? '哑弹' : '卡壳')}
                            options={[
                              { value: '卡壳', label: '卡壳' },
                              { value: '哑弹', label: '哑弹' },
                            ]}
                          />
                        </Field>
                      ) : null}
                    </>
                  ) : null}
                  <Field label="射击难度">
                    <Choice label="射击难度" value={difficulty} onChange={setDifficulty} options={['常规', '困难', '极难'].map((item) => ({ value: item, label: item }))} />
                  </Field>
                  {magazine !== null ? <p className="text-sm text-muted-foreground">当前弹匣 {magazine} 发。这一轮全部结算后才会减少。</p> : null}
                </div>
              ) : null}
              <Sheet>
                <SheetTrigger asChild>
                  <Button type="button" variant="outline">人物：{player.id} 生命 {player.hp} · {other.id} 生命 {other.hp}</Button>
                </SheetTrigger>
                <SheetContent className="overflow-y-auto sm:max-w-md">
                  <SheetHeader>
                    <SheetTitle>参战人物</SheetTitle>
                  </SheetHeader>
                  <div className="flex flex-col gap-4 px-4 pb-6">
                    <PersonFields title="你" person={player} onChange={setPlayer} />
                    <Separator />
                    <PersonFields title="对方" person={other} onChange={setOther} allowAuto />
                  </div>
                </SheetContent>
              </Sheet>
            </div>
          ) : null}
          {kind === 'seek_cover' ? (
            <Field label="每轮攻击次数" hint="成功才让下一次射击半遮掩。无论成败都失去攻击机会；多于 1 次时失去这一轮全部攻击。不改生命。">
              <NumberStepper label="每轮攻击次数" value={attacksPerRound} min={1} max={6} onChange={setAttacksPerRound} />
            </Field>
          ) : null}
          {underlying ? (
            <div className="flex flex-col gap-3 rounded-md border border-border p-3">
              <p className="text-sm text-muted-foreground">潜在疯狂时每月可以护理一次。百分骰、回复和损失由服务端掷。成功后再点「掷骰」做脱离用的理智检定。</p>
              {treatmentBlocked ? <p className="text-sm text-muted-foreground">上月拒绝了治疗，这个月没有进展。点一次把这个月度过。</p> : null}
              <Field label="护理">
                <Choice
                  label="护理"
                  value={care}
                  onChange={(value) => setCare(value === 'asylum' ? 'asylum' : 'private')}
                  options={[
                    { value: 'private', label: '私人护理' },
                    { value: 'asylum', label: '收容机构' },
                  ]}
                />
              </Field>
              {care === 'asylum' ? (
                <Field label="收容阈值" hint="默认 50。只能在 5 到 95 之间。">
                  <NumberStepper label="收容阈值" value={asylumThreshold} min={5} max={95} onChange={setAsylumThreshold} />
                </Field>
              ) : null}
              <CheckRow checked={usePsycho} onChange={setUsePsycho}>
                用精神分析技能代替百分骰
              </CheckRow>
              {usePsycho ? (
                <Field label="精神分析" hint="这是治疗方的技能值。缺出目时会先暂停。它不缩短需要几个月。">
                  <NumberStepper label="精神分析" value={psychoSkill} max={99} onChange={setPsychoSkill} />
                </Field>
              ) : null}
              <Button disabled={busy || waiting} onClick={() => void send(treatmentPayload())}>
                进行本月疗程
              </Button>
            </div>
          ) : null}
          <SymptomPanel
            phobias={phobias}
            manias={manias}
            symptomId={symptomId}
            underlying={underlying}
            onUnderlying={(checked) => void toggleUnderlying(checked)}
            showTriggers={kind === 'skill' || kind === 'melee' || kind === 'shot' || kind === 'maneuver'}
            facingPhobia={facingPhobia}
            onFacingPhobia={setFacingPhobia}
            fightOrFlee={fightOrFlee}
            onFightOrFlee={setFightOrFlee}
            facingMania={facingMania}
            onFacingMania={setFacingMania}
            maniaImmersed={maniaImmersed}
            onManiaImmersed={setManiaImmersed}
          />
          <div className="flex flex-col gap-3 rounded-md border border-border p-3">
            <p className="text-sm text-muted-foreground">成长标记。同一技能只留一个。幕间时每个标记掷一次百分骰。</p>
            {marks.length === 0 ? <p className="text-sm">还没有标记。</p> : (
              <ul className="text-sm">
                {marks.map((name) => (
                  <li key={name}>{name}{typeof markValues[name] === 'number' ? ` ${markValues[name]}` : ''}</li>
                ))}
              </ul>
            )}
            <Button disabled={busy || waiting || marks.length === 0} onClick={() => void send(developmentPayload())}>
              幕间成长
            </Button>
          </div>
          <div className="flex flex-col gap-3 rounded-md border border-border p-3">
            <p className="text-sm text-muted-foreground">自救选一条背景当支柱。先做理智检定。失败失去 1 点，成功由服务端加 1D6。恐惧、躁狂、创伤和神话不能当支柱。</p>
            <Field label="心理支柱">
              <Input aria-label="心理支柱" value={anchor} onChange={(event) => setAnchor(event.target.value)} />
            </Field>
            <Field label="关键连接" hint="动用它时，理智检定有 1 枚奖励骰。成功可脱离潜在疯狂；失败则失去它。">
              <Input aria-label="关键连接" value={keyConnection} onChange={(event) => setKeyConnection(event.target.value)} />
            </Field>
            <CheckRow checked={useKeyConnection} onChange={setUseKeyConnection}>
              动用关键连接
            </CheckRow>
            <CheckRow checked={promoteAnchor} onChange={setPromoteAnchor}>
              成功后把这条背景收成关键连接
            </CheckRow>
            <Field label="大成功时的新关键连接" hint="出目 01 才会用上。可以留空。">
              <Input aria-label="大成功时的新关键连接" value={newKeyConnection} onChange={(event) => setNewKeyConnection(event.target.value)} />
            </Field>
            <Button disabled={busy || waiting || anchor.trim() === ''} onClick={() => void send(selfHelpPayload())}>
              自救
            </Button>
          </div>
          <div className="flex flex-col gap-3 rounded-md border border-border p-3">
            <p className="text-sm text-muted-foreground">消除一条恐惧或躁狂。先做精神分析，通过后再做理智检定。两次都通过才删掉这一条，不加 1D3。这不是每月护理疗程。</p>
            {cureOptions.length === 0 ? <p className="text-sm">还没有恐惧或躁狂条目。</p> : (
              <Field label="要消除的条目">
                <Choice label="要消除的条目" value={selectedCure} onChange={setCureChoice} options={cureOptions} />
              </Field>
            )}
            <NumberStepper label="精神分析" value={psychoSkill} min={1} max={99} onChange={setPsychoSkill} />
            <Button disabled={busy || waiting || !selectedCure.includes(':')} onClick={() => void send(curePayload())}>
              本月尝试消除
            </Button>
          </div>
          <div className="flex items-center gap-2">
            <Switch id="llm-narration" checked={llm} onCheckedChange={setLlm} />
            <Label htmlFor="llm-narration">调用模型改写叙事（默认关闭）</Label>
          </div>
          {boutActive ? (
            <p className="text-sm text-muted-foreground">临时疯狂发作中，本轮无法主动攻击或使用战技。还剩 {boutRounds} 轮。交谈、技能、理智、智力和治疗仍可提交；要减少轮数请选「跳过本轮」。</p>
          ) : null}
          <div className="flex flex-wrap gap-2">
            <Button disabled={busy || waiting || combatLocked} onClick={() => void send(payloadFor(false))}>
              {kind === 'wait' ? '跳过本轮' : '提交行动'}
            </Button>
            <Button variant="secondary" onClick={prefill}>
              从建卡带入
            </Button>
          </div>
          {waiting ? <p className="text-sm text-muted-foreground">还有一次掷骰没完成，先处理记录里的按钮。</p> : null}
          <StatusBoard board={board} />
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>记录</CardTitle>
          </CardHeader>
          <CardContent>
          {log.length === 0 ? <p className="text-sm text-muted-foreground">还没有行动。提交之后，叙事、出目和生命体征会按时间排在这里。</p> : null}
          <ScrollArea className="h-[32rem] pr-3">
            <div className="flex flex-col gap-3">
              {log.map((item) => (
                <LogCard key={item.id} item={item} busy={busy} onRoll={(pending) => void send(rollPayload(pending), pending.id)} />
              ))}
            </div>
          </ScrollArea>
          </CardContent>
        </Card>
      </div>
    </div>
  )
}

function rollPayload(pending: Extract<LogItem, { type: 'pending' }>): ActPayload {
  const attackerRoll = pending.data.attacker_roll
  const rolls = Array.isArray(pending.data.rolls) ? pending.data.rolls.filter((item): item is number => typeof item === 'number') : []
  const phase = typeof pending.data.phase === 'string' ? pending.data.phase : undefined
  return {
    ...pending.payload,
    click: true,
    ...(typeof attackerRoll === 'number' ? { attacker_roll: attackerRoll } : {}),
    ...(rolls.length ? { rolls } : {}),
    ...(phase ? { phase } : {}),
    ...(phase === 'recovery' && typeof pending.data.san === 'number' ? { current: pending.data.san } : {}),
    ...(typeof pending.data.care === 'string' && (pending.data.care === 'private' || pending.data.care === 'asylum') ? { care: pending.data.care } : {}),
    ...(typeof pending.data.san_gain === 'number' ? { san_gain: pending.data.san_gain } : {}),
    ...(typeof pending.data.treatment_roll === 'number' ? { treatment_roll: pending.data.treatment_roll } : {}),
    ...(typeof pending.data.asylum_threshold === 'number' ? { asylum_threshold: pending.data.asylum_threshold } : {}),
    ...(typeof pending.data.psychoanalysis_roll === 'number' ? { psychoanalysis_roll: pending.data.psychoanalysis_roll } : {}),
    ...(phase === 'psychoanalysis' && typeof pending.data.value === 'number' ? { psychoanalysis: pending.data.value } : {}),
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

function growthNames(data: Record<string, unknown>): string {
  if (!Array.isArray(data.skills)) return ''
  const names = data.skills.flatMap((skill) => {
    if (!skill || typeof skill !== 'object') return []
    const row = skill as { label?: unknown; value?: unknown }
    const label = typeof row.label === 'string' ? row.label : '技能'
    return [`${label}${typeof row.value === 'number' ? ` ${row.value}` : ''}`]
  })
  return names.length ? `：${names.join('、')}` : ''
}

function developmentLines(data: Record<string, unknown>): string[] {
  if (!Array.isArray(data.development)) return []
  return data.development.flatMap((item) => {
    if (!item || typeof item !== 'object') return []
    const row = item as { skipped?: unknown; label?: unknown; roll?: unknown; improved?: unknown; gain?: unknown; total?: unknown }
    if (row.skipped) return []
    const label = typeof row.label === 'string' ? row.label : '技能'
    if (row.improved) return [`${label} 出目 ${String(row.roll)}，+${String(row.gain)}，现在 ${String(row.total)}`]
    return [`${label} 出目 ${String(row.roll)}，没有成长`]
  })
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
  const row = data as {
    effect?: unknown
    applied?: unknown
    reason?: unknown
    unsupported?: unknown
    disadvantage_mode?: unknown
    characteristic?: unknown
    drained?: unknown
    remaining?: unknown
  }
  const unsupported = Array.isArray(row.unsupported) ? row.unsupported.map((item) => String(item)).join('、') : ''
  const mode = row.disadvantage_mode === 'bonus_vs_target' ? '盟友对该目标 1 奖励' : row.disadvantage_mode === 'penalty_on_target' ? '目标承受 1 惩罚' : ''
  const drained = typeof row.drained === 'number' && typeof row.characteristic === 'string' ? `${DRAIN_LABEL[row.characteristic] ?? row.characteristic} 吸取 ${row.drained}，剩余 ${String(row.remaining ?? '')}` : ''
  return (
    <p>
      战技 {String(row.effect ?? '')}
      {row.applied ? ' 已生效' : ' 未生效'}
      {typeof row.reason === 'string' && row.reason ? ` · ${row.reason}` : ''}
      {mode ? ` · ${mode}` : ''}
      {drained ? ` · ${drained}` : ''}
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
      <article className="space-y-1 rounded-md border border-border p-3 text-sm">
        <header>守秘人</header>
        <p>{item.text}</p>
        <RuleRefs refs={item.refs} />
      </article>
    )
  }
  if (item.type === 'roll') {
    const level = item.data.level
    return (
      <article className="space-y-1 rounded-md border border-border bg-muted/40 p-3 text-sm">
        <header>出目</header>
        <p>
          {item.data.kind === '幕间成长'
            ? `${String(item.data.skill ?? '技能')} ${String(item.data.roll ?? '')}${item.data.improved ? ` · +${String(item.data.gain)} → ${String(item.data.total)}` : ' · 没有成长'}`
            : `${String(item.data.kind ?? '检定')} ${String(item.data.roll ?? '')}${typeof item.data.check_index === 'number' ? ` · 第 ${item.data.check_index} 组` : ''}${typeof item.data.target_id === 'string' && item.data.target_id ? ` · ${item.data.target_id}` : ''}${typeof item.data.shot_index === 'number' ? ` · 第 ${item.data.shot_index + 1} 发` : ''}${typeof level === 'string' ? ` · ${level}` : ' · 等级尚未结算'}${typeof item.data.hits === 'number' ? ` · 命中 ${item.data.hits}` : ''}`}
        </p>
        {diceNote(item.data) ? <p>{diceNote(item.data)}</p> : null}
        {symptomNote(item.data) ? <p>{symptomNote(item.data)}</p> : null}
      </article>
    )
  }
  if (item.type === 'vitals') {
    const people = Array.isArray(item.data.people) ? item.data.people : []
    return (
      <article className="space-y-1 rounded-md border border-border p-3 text-sm">
        <header>体征</header>
        {people.map((person, index) => {
          const row = person as Record<string, unknown>
          return (
            <p key={`${String(row.id)}-${index}`}>
              {String(row.id ?? '角色')} 生命 {String(row.hp ?? '—')}
              {row.dying ? ' · 濒死' : ''}
              {row.unconscious ? ' · 昏迷' : ''}
              {row.dead ? ' · 死亡' : ''}
              {statusBits(row)}
            </p>
          )
        })}
        {typeof item.data.san === 'number' ? <p>理智 {item.data.san}</p> : null}
        {typeof item.data.skill_mark === 'string' ? <p>成长标记 {item.data.skill_mark}</p> : null}
        {developmentLines(item.data).map((line) => <p key={line}>{line}</p>)}
        {typeof item.data.san_delta === 'number' && item.data.san_delta > 0 ? <p>理智 +{item.data.san_delta}</p> : null}
        {typeof item.data.loss === 'number' ? <p>本次损失 {item.data.loss}</p> : null}
        {typeof item.data.damage === 'number' ? <p>伤害 {item.data.damage}</p> : null}
        {typeof item.data.magazine_left === 'number' ? <p>弹匣剩余 {item.data.magazine_left}{typeof item.data.ammo_spent === 'number' ? ` · 本轮耗弹 ${item.data.ammo_spent}` : ''}</p> : null}
        {typeof item.data.wasted_ammo === 'number' ? <p>换目标浪费 {item.data.wasted_ammo}</p> : null}
        {item.data.key_connection_lost ? <p>关键连接断了。</p> : null}
        {typeof item.data.key_connection === 'string' && item.data.key_connection ? <p>关键连接 {item.data.key_connection}</p> : null}
        {typeof item.data.background_note === 'string' && item.data.background_note ? <p>{item.data.background_note}</p> : null}
        {item.data.lose_next_attack ? (
          <p>
            {item.data.cover_penalty_on_shooter ? '找到掩体，下一次射击可半遮掩。' : '没有找到掩体。'}
            失去 {String(item.data.attacks_lost ?? 1)} 次攻击机会。
          </p>
        ) : null}
        {item.data.malfunctioned ? <p>故障停火{item.data.fault_kind ? ` · ${String(item.data.fault_kind)}` : ''}{typeof item.data.jam_rounds === 'number' && item.data.jam_rounds > 0 ? ` · 卡壳 ${item.data.jam_rounds} 轮` : ''}</p> : null}
        {item.data.truncated && typeof item.data.reason === 'string' ? <p>{item.data.reason}</p> : null}
        <ManeuverNote data={item.data.maneuver} />
        {symptomNote(item.data) ? <p>{symptomNote(item.data)}</p> : null}
      </article>
    )
  }
  return (
    <article className="space-y-2 rounded-md border border-primary/40 p-3 text-sm">
      <header>等待掷骰</header>
      <p>
        {item.data.goal === 'remove_symptom' && item.data.phase === 'symptom_san'
          ? '消除症状：再做理智检定，通过才删掉这一条'
          : item.data.goal === 'remove_symptom'
            ? '消除症状：精神分析'
            : item.data.phase === 'recovery'
          ? `疗程已回复到理智 ${String(item.data.san ?? item.data.value)}，再做理智检定`
          : item.data.phase === 'psychoanalysis'
            ? '精神分析'
            : item.data.kind === '幕间成长'
              ? `幕间成长${growthNames(item.data)}`
              : String(item.data.kind ?? '检定')}
        {typeof item.data.shot_index === 'number' ? ` · 第 ${item.data.shot_index + 1} 发` : ''}
        {typeof item.data.check_index === 'number' ? ` · 第 ${item.data.check_index} 组` : ''}
        {typeof item.data.bullets === 'number' ? ` · ${item.data.bullets} 发` : ''}
        {item.data.phase === 'recovery' ? '' : item.data.value !== undefined ? ` · 目标值 ${String(item.data.value)}` : ''}
        {typeof item.data.difficulty === 'string' ? ` · ${item.data.difficulty}` : ''}
        {diceNote(item.data) ? ` · ${diceNote(item.data)}` : ''}
        {symptomNote(item.data) ? ` · ${symptomNote(item.data)}` : ''}
      </p>
      <Button size="lg" disabled={busy} onClick={() => onRoll(item)}>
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
    <div className="flex flex-col gap-3">
      <h3 className="text-sm font-medium">{title}</h3>
      <div className="grid gap-3 sm:grid-cols-2">
        <Field label="名称">
          <Input value={person.id} onChange={(event) => set({ id: event.target.value })} />
        </Field>
        <Field label="伤害骰">
          <Input value={person.damage} onChange={(event) => set({ damage: event.target.value })} />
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
        <CheckRow checked={person.auto} onChange={(auto) => set({ auto })}>
          对方由引擎代掷
        </CheckRow>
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

function symptomNote(data: Record<string, unknown>): string {
  if (data.symptom_penalty !== 1 || !Array.isArray(data.symptom_penalty_reasons)) return ''
  return data.symptom_penalty_reasons.filter((item) => typeof item === 'string').join('；')
}

function rememberEntry(
  id: unknown,
  summary: unknown,
  setItems: (value: Array<{ id: string; summary?: string }> | ((current: Array<{ id: string; summary?: string }>) => Array<{ id: string; summary?: string }>)) => void,
) {
  if (typeof id !== 'string' || !id.trim()) return
  const name = id.trim()
  setItems((current) => (current.some((item) => item.id === name) ? current : [...current, { id: name, summary: typeof summary === 'string' ? summary : name }]))
}

function SymptomPanel({
  phobias,
  manias,
  symptomId,
  underlying,
  onUnderlying,
  showTriggers,
  facingPhobia,
  onFacingPhobia,
  fightOrFlee,
  onFightOrFlee,
  facingMania,
  onFacingMania,
  maniaImmersed,
  onManiaImmersed,
}: {
  phobias: Array<{ id: string; summary?: string }>
  manias: Array<{ id: string; summary?: string }>
  symptomId: string
  underlying: boolean
  onUnderlying: (checked: boolean) => void
  showTriggers: boolean
  facingPhobia: boolean
  onFacingPhobia: (checked: boolean) => void
  fightOrFlee: boolean
  onFightOrFlee: (checked: boolean) => void
  facingMania: boolean
  onFacingMania: (checked: boolean) => void
  maniaImmersed: boolean
  onManiaImmersed: (checked: boolean) => void
}) {
  const fear = phobias.map((item) => item.summary || item.id).join('、')
  const mania = manias.map((item) => item.summary || item.id).join('、')
  return (
    <div className="flex flex-col gap-2">
      {symptomId || fear || mania ? (
        <p className="text-sm text-muted-foreground">
          {symptomId ? `当前症状：${symptomId}。` : ''}
          {fear ? ` 恐惧：${fear}。` : ''}
          {mania ? ` 躁狂：${mania}。` : ''}
        </p>
      ) : null}
      <CheckRow checked={underlying} onChange={onUnderlying}>
        潜在疯狂（可手改；理智检定触发不定性时会自动打开）
      </CheckRow>
      {showTriggers ? (
        <div className="flex flex-col gap-2">
          <CheckRow checked={facingPhobia} onChange={onFacingPhobia}>
            面对恐惧源
          </CheckRow>
          <CheckRow checked={fightOrFlee} onChange={onFightOrFlee}>
            正在战斗或逃跑（恐惧惩罚不加）
          </CheckRow>
          <CheckRow checked={facingMania} onChange={onFacingMania}>
            面对躁狂诱因
          </CheckRow>
          <CheckRow checked={maniaImmersed} onChange={onManiaImmersed}>
            已经沉浸于躁狂（躁狂惩罚不加）
          </CheckRow>
          <p className="text-sm text-muted-foreground">这两条同时触发也只加 1 枚惩罚骰，而且不加在理智检定上。没有对应症状时勾选也不会加骰。</p>
        </div>
      ) : null}
    </div>
  )
}

function statusBits(row: Record<string, unknown>): string {
  const bits = Object.entries(FLAG_LABEL)
    .filter(([key]) => row[key] === true)
    .map(([, label]) => ` · ${label}`)
  if (row.disadvantage_mode === 'bonus_vs_target') bits.push(' · 盟友对该目标 1 奖励')
  if (row.disadvantage_mode === 'penalty_on_target') bits.push(' · 目标承受 1 惩罚')
  return bits.join('')
}

function drainLine(mark: Record<string, unknown>): string {
  const parts = Object.entries(DRAIN_LABEL)
    .filter(([key]) => typeof mark[key] === 'number')
    .map(([key, label]) => `${label} ${String(mark[key])}`)
  return parts.length ? ` · ${parts.join(' · ')}` : ''
}

function rememberStatus(
  current: Record<string, Record<string, unknown>>,
  people: unknown[],
  maneuver: Record<string, unknown>,
) {
  const next = { ...current }
  for (const person of people) {
    if (!person || typeof person !== 'object') continue
    const row = person as Record<string, unknown>
    const id = typeof row.id === 'string' ? row.id : ''
    if (!id) continue
    const saved = { ...(next[id] ?? {}) }
    for (const key of Object.keys(FLAG_LABEL)) {
      if (row[key] === true) saved[key] = true
    }
    if (typeof row.disadvantage_mode === 'string') saved.disadvantage_mode = row.disadvantage_mode
    const characteristic = maneuver.characteristic
    const remaining = maneuver.remaining
    if (typeof characteristic === 'string' && typeof remaining === 'number' && row[characteristic] === remaining) {
      saved[characteristic] = remaining
    }
    next[id] = saved
  }
  return next
}

function StatusBoard({ board }: { board: Record<string, Record<string, unknown>> }) {
  const rows = Object.entries(board).filter(([, mark]) => statusBits(mark) || drainLine(mark))
  if (!rows.length) return null
  return (
    <div>
      {rows.map(([id, mark]) => (
        <p key={id} className="text-sm text-muted-foreground">
          {id}
          {statusBits(mark)}
          {drainLine(mark)}
        </p>
      ))}
    </div>
  )
}

function ManeuverExtras({
  effect,
  defenderEffect,
  disadvantageMode,
  onDisadvantage,
  fallFeet,
  onFallFeet,
  fallSurface,
  onFallSurface,
  drainChar,
  onDrainChar,
  drainFormula,
  onDrainFormula,
  drainPermanent,
  onDrainPermanent,
  opposedPow,
  onOpposedPow,
}: {
  effect: string
  defenderEffect: string
  disadvantageMode: 'penalty_on_target' | 'bonus_vs_target'
  onDisadvantage: (value: 'penalty_on_target' | 'bonus_vs_target') => void
  fallFeet: string
  onFallFeet: (value: string) => void
  fallSurface: string
  onFallSurface: (value: string) => void
  drainChar: string
  onDrainChar: (value: string) => void
  drainFormula: string
  onDrainFormula: (value: string) => void
  drainPermanent: boolean
  onDrainPermanent: (value: boolean) => void
  opposedPow: boolean
  onOpposedPow: (value: boolean) => void
}) {
  const showDisadvantage = effect === '持续劣势' || defenderEffect === '持续劣势'
  const showFall = FALL_EFFECTS.has(effect) || FALL_EFFECTS.has(defenderEffect)
  const showDrain = effect === '吸取属性' || defenderEffect === '吸取属性'
  if (!showDisadvantage && !showFall && !showDrain) return null
  return (
    <div className="flex flex-col gap-3">
      {showDisadvantage ? (
        <Field label="持续劣势" hint="只记账。这一轮不会自动改成惩罚骰或奖励骰。">
          <Choice
            label="持续劣势"
            value={disadvantageMode}
            onChange={(value) => onDisadvantage(value as 'penalty_on_target' | 'bonus_vs_target')}
            options={[
              { value: 'penalty_on_target', label: '目标承受 1 惩罚' },
              { value: 'bonus_vs_target', label: '盟友对该目标 1 奖励' },
            ]}
          />
        </Field>
      ) : null}
      {showFall ? (
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="坠落高度（英尺）" hint="留空则只记状态，不扣生命。高度和材质都要有才会掷坠落。">
            <Input value={fallFeet} onChange={(event) => onFallFeet(event.target.value)} />
          </Field>
          <Field label="落点">
            <Choice
              label="落点"
              value={fallSurface || 'none'}
              onChange={(value) => onFallSurface(value === 'none' ? '' : value)}
              options={[
                { value: 'none', label: '不结算坠落' },
                { value: '淤泥', label: '淤泥' },
                { value: '草地', label: '草地' },
                { value: '水泥', label: '水泥' },
              ]}
            />
          </Field>
        </div>
      ) : null}
      {showDrain ? (
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="吸取属性">
            <Choice label="吸取属性" value={drainChar} onChange={onDrainChar} options={['STR', 'CON', 'POW', 'DEX', 'APP'].map((item) => ({ value: item, label: item }))} />
          </Field>
          <Field label="吸取骰" hint="例如 1D10。由规则引擎掷，页面不自己掷。">
            <Input value={drainFormula} onChange={(event) => onDrainFormula(event.target.value)} />
          </Field>
          <CheckRow checked={drainPermanent} onChange={onDrainPermanent}>
            永久吸取
          </CheckRow>
          <CheckRow checked={opposedPow} onChange={onOpposedPow}>
            先做 POW 对抗（出目仍等点击）
          </CheckRow>
        </div>
      ) : null}
    </div>
  )
}

function BarrageTargets({
  rows,
  capacity,
  fallbackName,
  onChange,
}: {
  rows: BarrageRow[]
  capacity: number
  fallbackName: string
  onChange: (rows: BarrageRow[]) => void
}) {
  function patch(index: number, next: Partial<BarrageRow>) {
    onChange(rows.map((row, i) => (i === index ? { ...row, ...next } : row)))
  }

  return (
    <div className="flex flex-col gap-3">
      <p className="text-sm text-muted-foreground">
        最多三个目标。间距是与上一个目标相隔的米或码，只浪费弹药。第一段间距不计。一组最多 {capacity} 发，多出来的分成下一组。
      </p>
      {rows.map((row, index) => (
        <div key={index} className="flex flex-col gap-3 rounded-md border border-border p-3">
          <Field label={index === 0 ? '第一目标' : `第 ${index + 1} 目标`}>
            <Input
              aria-label={index === 0 ? '第一目标' : `第 ${index + 1} 目标`}
              value={row.name}
              placeholder={index === 0 ? fallbackName : `目标${index + 1}`}
              onChange={(event) => patch(index, { name: event.target.value })}
            />
          </Field>
          <NumberStepper label="发数" value={row.bullets} min={1} max={30} onChange={(value) => patch(index, { bullets: value })} />
          {index > 0 ? (
            <NumberStepper label="与上一目标间距" value={row.gap} min={0} max={30} onChange={(value) => patch(index, { gap: value })} />
          ) : null}
          <CheckRow checked={row.halfHidden} onChange={(value) => patch(index, { halfHidden: value })}>
            这个目标半遮掩
          </CheckRow>
          {rows.length > 1 ? (
            <Button type="button" variant="outline" onClick={() => onChange(rows.filter((_, i) => i !== index))}>
              去掉这一行
            </Button>
          ) : null}
        </div>
      ))}
      {rows.length < 3 ? (
        <Button
          type="button"
          variant="outline"
          onClick={() => onChange([...rows, { name: '', bullets: rows[rows.length - 1]?.bullets ?? 4, gap: 0, halfHidden: false }])}
        >
          加一个目标
        </Button>
      ) : null}
    </div>
  )
}

function combatant(person: Person, bonus: typeof ZERO_DB = ZERO_DB): Record<string, unknown> {
  return {
    id: person.id,
    hp: person.hp,
    max_hp: person.max_hp,
    dex: person.dex,
    con: person.con,
    str: person.str,
    pow: person.pow,
    app: person.app,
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
