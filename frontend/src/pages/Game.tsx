import { useEffect, useMemo, useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { act, combatOrder, getScenario, getSession, getWeapon, listFoes, listWeapons, spawnFoe, updateSession, type ActKind, type ActPayload, type FoeSummary, type GameEvent, type GameSession, type SpawnedFoe, type TomeProgress, type WeaponRow } from '../api/client'
import { CheckRow, Choice, Field, Notice, NumberStepper, PageIntro } from '../components/fields'
import { INVESTIGATOR_KEY } from '../create/model'
import { friendlyError, friendlyReason } from '../lib/friendly'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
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
  impaling?: boolean
  armor?: number
  malfunction?: number | null
  attacks_per_round?: number
  db?: { dice: number; sides: number; flat: number }
  template?: string
  firearm_damage_half?: boolean
  bite_held?: boolean
  bite_holding?: boolean
  bite_holder_id?: string
  bite_kind?: string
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
  { id: 'economy', label: '经济回顾' },
  { id: 'background', label: '背景' },
  { id: 'tome_skim', label: '神话书' },
]

/** 现场：只在这一段里选的行动种类，顺序同页面标签。 */
const LIVE_KINDS: Kind[] = ['skill', 'melee', 'maneuver', 'shot', 'first_aid', 'medicine', 'sanity', 'insight', 'talk', 'seek_cover', 'wait']
const KIND_LABEL = Object.fromEntries(KINDS.map((item) => [item.id, item.label])) as Record<Kind, string>

/** 幕间分类。经济回顾、背景、神话书会同时把行动种类设成对应值，面板按钮各自发原来的请求。 */
type Downtime = 'growth' | 'luck' | 'habit' | 'economy' | 'background' | 'tome' | 'selfhelp' | 'cure' | 'treatment'
const DOWNTIME: Array<{ id: Downtime; label: string }> = [
  { id: 'growth', label: '成长与训练' },
  { id: 'luck', label: '幸运回复' },
  { id: 'habit', label: '习惯恐惧' },
  { id: 'economy', label: '经济回顾' },
  { id: 'background', label: '背景与关键连接' },
  { id: 'tome', label: '神话书' },
  { id: 'selfhelp', label: '自救' },
  { id: 'cure', label: '消除恐惧或躁狂' },
  { id: 'treatment', label: '护理疗程' },
]

const EFFECTS = ['缴械', '击倒', '抱摔', '拖拽', '持续劣势', '撞落', '推出窗外', '吸取属性', '咬住', '挣脱咬住', '紧咬吸血']
const FALL_EFFECTS = new Set(['撞落', '推出窗外'])
const FLAG_LABEL: Record<string, string> = {
  disarmed: '缴械',
  prone: '倒地',
  restrained: '擒抱',
  moved: '移位',
  disadvantaged: '持续劣势',
  knocked_off: '撞落',
  through_window: '推出窗外',
  bite_held: '被咬住',
  bite_holding: '咬住不放',
}
const DRAIN_LABEL: Record<string, string> = { str: '力量', con: '体质', pow: 'POW', dex: '敏捷', app: '外貌' }
const PLAYER_BACKGROUNDS = [
  { value: 'appearance', label: '形象描述' },
  { value: 'beliefs', label: '思想/信念' },
  { value: 'significant_people', label: '重要之人' },
  { value: 'meaningful_locations', label: '意义非凡之地' },
  { value: 'treasured_possessions', label: '宝贵之物' },
  { value: 'traits', label: '特质' },
]
const TOME_CHOICES = [
  { value: 'ibon_en_incomplete', label: '伊波恩之书（英文残本）' },
  { value: 'azathoth_and_others', label: '阿撒托斯及其他' },
  { value: 'custom', label: '自填一本' },
]
const BACKGROUND_LABEL: Record<string, string> = {
  ...Object.fromEntries(PLAYER_BACKGROUNDS.map((item) => [item.value, item.label])),
  wounds_scars: '伤口&疤痕',
  phobias_manias: '恐惧症&躁狂症',
  mythos_tomes: '神话典籍',
  spells_artifacts: '法术&魔法物品',
  encounters: '第三类接触',
}
type BackgroundEntry = { id: string; category: string; text: string; source: string; locked: boolean }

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
  const [section, setSection] = useState<'live' | 'downtime'>('live')
  const [downtime, setDowntime] = useState<Downtime>('growth')
  const storyEnd = useRef<HTMLDivElement | null>(null)
  const [difficulty, setDifficulty] = useState('常规')
  const [skillName, setSkillName] = useState('图书馆使用')
  const [skillValue, setSkillValue] = useState(55)
  const [marks, setMarks] = useState<string[]>([])
  const [markValues, setMarkValues] = useState<Record<string, number>>({})
  const [talk, setTalk] = useState('我向门内看了一眼。')
  const [response, setResponse] = useState('反击')
  const [effect, setEffect] = useState('缴械')
  const [foeActs, setFoeActs] = useState(false)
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
  const [luck, setLuck] = useState(50)
  const [habitFear, setHabitFear] = useState<Array<{ creature: string; lost: number; cap: number }>>([])
  const [trainName, setTrainName] = useState('图书馆使用')
  const [trainValue, setTrainValue] = useState(55)
  const [creditRating, setCreditRating] = useState(41)
  const [cashHeld, setCashHeld] = useState('80')
  const [assetsHeld, setAssetsHeld] = useState('50')
  const [spendingLevel, setSpendingLevel] = useState<number | null>(null)
  const [livingStandard, setLivingStandard] = useState('')
  const [economyOutcome, setEconomyOutcome] = useState('unchanged')
  const [economyEra, setEconomyEra] = useState('1920s')
  const [socialSecurity, setSocialSecurity] = useState(false)
  const [targetBand, setTargetBand] = useState('自动')
  const [economyHard, setEconomyHard] = useState(false)
  const [backgroundEntries, setBackgroundEntries] = useState<BackgroundEntry[]>([])
  const [backgroundCategory, setBackgroundCategory] = useState('traits')
  const [backgroundText, setBackgroundText] = useState('')
  const [backgroundFilter, setBackgroundFilter] = useState('全部')
  const [selectedEntry, setSelectedEntry] = useState('')
  const [tomeChoice, setTomeChoice] = useState('ibon_en_incomplete')
  const [customTomeId, setCustomTomeId] = useState('custom_tome')
  const [customTitle, setCustomTitle] = useState('')
  const [customLanguage, setCustomLanguage] = useState('英语')
  const [customSanLoss, setCustomSanLoss] = useState('1D4')
  const [customCmi, setCustomCmi] = useState(1)
  const [customCmf, setCustomCmf] = useState(3)
  const [customRating, setCustomRating] = useState(12)
  const [customWeeks, setCustomWeeks] = useState(1)
  const [customHints, setCustomHints] = useState('')
  const [languageValue, setLanguageValue] = useState(50)
  const [tomeDifficulty, setTomeDifficulty] = useState('困难')
  const [tomeRoll, setTomeRoll] = useState('')
  const [tomeBeliever, setTomeBeliever] = useState(true)
  const [tomeAbandon, setTomeAbandon] = useState(false)
  const [spellName, setSpellName] = useState('时空门创建术')
  const [mythosNow, setMythosNow] = useState(0)
  const [sanMaxNow, setSanMaxNow] = useState(99)
  const [heldTomes, setHeldTomes] = useState<TomeProgress[]>([])
  const [heldSpells, setHeldSpells] = useState<string[]>([])
  const [activeTome, setActiveTome] = useState<string | null>(null)
  const [creature, setCreature] = useState('')
  const [habitCap, setHabitCap] = useState(6)
  const [volley, setVolley] = useState(2)
  const [magazine, setMagazine] = useState<number | null>(null)
  const [weapons, setWeapons] = useState<WeaponRow[]>([])
  const [weaponEra, setWeaponEra] = useState('all')
  const [bandIndex, setBandIndex] = useState(0)
  const [foes, setFoes] = useState<FoeSummary[]>([])
  const [weaponId, setWeaponId] = useState('keep')
  const [foeId, setFoeId] = useState('keep')
  const [fillMagazine, setFillMagazine] = useState(false)
  const [weaponNote, setWeaponNote] = useState('')
  const [turnLine, setTurnLine] = useState('')
  const [encounterRound, setEncounterRound] = useState<number | null>(null)
  const [encounterOrder, setEncounterOrder] = useState<string[]>([])
  const [encounterActive, setEncounterActive] = useState('')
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
  useEffect(() => {
    storyEnd.current?.scrollIntoView({ block: 'nearest' })
  }, [log])
  const [prefillNote, setPrefillNote] = useState('')
  const lock = useRef(false)

  const waiting = useMemo(() => log.some((item) => item.type === 'pending'), [log])
  const shownBackground = backgroundEntries.filter((entry) => {
    if (backgroundFilter === '全部') return true
    if (backgroundFilter === 'keeper') return entry.locked || entry.source === 'keeper'
    return entry.category === backgroundFilter
  })
  const selectedRow = backgroundEntries.find((entry) => entry.id === selectedEntry)
  const selectedLocked = !selectedRow || selectedRow.locked

  useEffect(() => {
    if (!requestedSession) return
    let cancelled = false
    getSession(requestedSession)
      .then((session) => {
        if (!cancelled) applyLoaded(session)
      })
      .catch((err: unknown) => {
        if (!cancelled) setError(friendlyError(err, '这段调查记录暂时打不开，请回大厅再试一次。'))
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
    const listed = session.encounter?.foes
    if (Array.isArray(listed) && listed[0]) {
      const first = listed[0]
      setOther((current) => personFromFoe(first, current))
      if (typeof first.template === 'string' && first.template) setFoeId(first.template)
    }
    setBoutRounds(typeof sheet.bout_rounds === 'number' ? sheet.bout_rounds : null)
    setBoard(session.combat_status && typeof session.combat_status === 'object' ? session.combat_status : {})
    const enc = session.encounter
    if (enc && typeof enc === 'object') {
      setEncounterRound(typeof enc.round === 'number' ? enc.round : null)
      setEncounterOrder(Array.isArray(enc.order) ? enc.order.filter((item): item is string => typeof item === 'string') : [])
      setEncounterActive(typeof enc.active_index === 'number' ? String(enc.order?.[enc.active_index] ?? '') : '')
    } else {
      setEncounterRound(null)
      setEncounterOrder([])
      setEncounterActive('')
    }
    setPhobias(Array.isArray(sheet.phobias) ? sheet.phobias : [])
    setManias(Array.isArray(sheet.manias) ? sheet.manias : [])
    setSymptomId(typeof sheet.symptom_id === 'string' ? sheet.symptom_id : '')
    setUnderlying(sheet.underlying_insanity === true)
    setKeyConnection(typeof sheet.key_connection === 'string' ? sheet.key_connection : '')
    setTreatmentBlocked(sheet.treatment_blocked_next === true)
    if (sheet.treatment_care === 'asylum' || sheet.treatment_care === 'private') setCare(sheet.treatment_care)
    setMagazine(typeof sheet.magazine === 'number' ? sheet.magazine : null)
    setMarks(Array.isArray(sheet.skill_marks) ? sheet.skill_marks.filter((item): item is string => typeof item === 'string') : [])
    setLuck(typeof sheet.stats.LUCK === 'number' ? sheet.stats.LUCK : 50)
    setHabitFear(readHabitFear(sheet.habit_fear))
    setCashHeld(typeof sheet.cash === 'number' ? String(sheet.cash) : '')
    setAssetsHeld(typeof sheet.assets === 'number' ? String(sheet.assets) : '')
    setSpendingLevel(typeof sheet.spending_level === 'number' ? sheet.spending_level : null)
    setLivingStandard(typeof sheet.living_standard === 'string' ? sheet.living_standard : '')
    setEconomyHard(sheet.economy_hard_times === true)
    setBackgroundEntries(readBackground(sheet.background_entries))
    setSanMaxNow(typeof sheet.san_max === 'number' ? sheet.san_max : 99)
    setHeldTomes(readTomes(sheet.tomes))
    setHeldSpells(Array.isArray(sheet.spells) ? sheet.spells.filter((item): item is string => typeof item === 'string') : [])
    setActiveTome(typeof sheet.tome_study_active === 'string' && sheet.tome_study_active ? sheet.tome_study_active : null)
    const mythosSkill = skillOf(sheet.skills ?? [], '克苏鲁神话')
    if (typeof mythosSkill === 'number') setMythosNow(mythosSkill)
    const remembered: Record<string, number> = {}
    for (const skill of sheet.skills ?? []) {
      if (!skill || typeof skill !== 'object') continue
      const row = skill as { label?: unknown; name?: unknown; total?: unknown }
      const label = typeof row.label === 'string' && row.label.trim() ? row.label.trim() : typeof row.name === 'string' ? row.name.trim() : ''
      if (label && typeof row.total === 'number') {
        remembered[label] = row.total
        if (label === '信用评级') setCreditRating(row.total)
      }
    }
    setMarkValues(remembered)
    setPrefillNote(
      session.pending_roll
        ? `已经打开「${session.name}」。上次有一次骰还没掷，请再提交同一个行动，然后按下「掷骰」。`
        : `已经打开「${session.name}」。`,
    )
  }

  useEffect(() => {
    let cancelled = false
    listFoes()
      .then((foeRows) => {
        if (!cancelled) setFoes(foeRows)
      })
      .catch((err: unknown) => {
        if (!cancelled) setError(friendlyError(err, '对方的资料暂时读不到，请稍后再试。'))
      })
    return () => {
      cancelled = true
    }
  }, [])

  useEffect(() => {
    let cancelled = false
    listWeapons(weaponEra === 'all' ? undefined : weaponEra)
      .then((weaponRows) => {
        if (cancelled) return
        setWeapons(weaponRows)
        setWeaponId((current) => (current !== 'keep' && !weaponRows.some((row) => row.id === current) ? 'keep' : current))
      })
      .catch((err: unknown) => {
        if (!cancelled) setError(friendlyError(err, '武器资料暂时读不到，请稍后再试。'))
      })
    return () => {
      cancelled = true
    }
  }, [weaponEra])

  async function equipWeapon(id: string) {
    setWeaponId(id)
    if (id === 'keep') {
      setWeaponNote('')
      return
    }
    const weapon = await getWeapon(id)
    const bands = weapon.damage_bands ?? []
    setBandIndex(0)
    setPlayer((current) => ({
      ...current,
      damage: bands[0] || weapon.damage,
      impaling: weapon.impaling,
      malfunction: weapon.firearm ? weapon.malfunction : null,
    }))
    setMalfunction(weapon.firearm && typeof weapon.malfunction === 'number' ? weapon.malfunction : 0)
    const capacity = weapon.capacity == null ? '' : `装弹量 ${weapon.capacity}。`
    setWeaponNote(`${weapon.note} ${capacity}`.trim())
    if (fillMagazine && weapon.firearm && typeof weapon.capacity === 'number') {
      setMagazine(weapon.capacity)
      if (sessionId) await updateSession(sessionId, { magazine: weapon.capacity })
    }
  }

  async function loadFoe(id: string) {
    setFoeId(id)
    if (id === 'keep') return
    const foe = await spawnFoe(id)
    setOther((current) => personFromFoe(foe, current))
    if (sessionId) {
      await updateSession(sessionId, { encounter: { foes: [foe], notes: '' } })
    }
  }

  async function showOrder() {
    const order = await combatOrder([combatant(player, playerBonus), combatant(other)])
    setTurnLine(order.length ? `行动顺序：${order.join(' → ')}` : '没有可排序的人')
  }

  function chooseBand(index: number) {
    setBandIndex(index)
    const row = weapons.find((item) => item.id === weaponId)
    const band = row?.damage_bands?.[index]
    if (band) setPlayer((current) => ({ ...current, damage: band }))
  }

  async function reload(load: 'full' | 'one') {
    if (weaponId === 'keep') {
      setError('先装备一件火器。')
      return
    }
    const body: ActPayload = { kind: 'reload', click: false, llm, weapon_id: weaponId, load }
    if (sessionId) body.session_id = sessionId
    else if (magazine !== null) body.magazine = magazine
    await send(body)
  }

  function syncFromEvents(events: GameEvent[]) {
    for (const event of events) {
      if (event.event !== 'vitals') continue
      const people = event.data.people
      if (Array.isArray(people)) {
        const patch = (current: Person) => {
          const match = people.find((person) => {
            if (!person || typeof person !== 'object') return false
            return (person as { id?: unknown }).id === current.id
          }) as Record<string, unknown> | undefined
          if (!match || typeof match.hp !== 'number') return current
          const next = { ...current, hp: match.hp }
          for (const key of ['str', 'con', 'pow', 'dex', 'app'] as const) {
            if (typeof match[key] === 'number') next[key] = match[key]
          }
          next.bite_held = match.bite_held === true
          next.bite_holding = match.bite_holding === true
          next.bite_holder_id = typeof match.bite_holder_id === 'string' ? match.bite_holder_id : undefined
          next.bite_kind = typeof match.bite_kind === 'string' ? match.bite_kind : undefined
          return next
        }
        setPlayer(patch)
        setOther(patch)
      }
      if (typeof event.data.san === 'number') setSanityNow(event.data.san)
      if (typeof event.data.luck === 'number') setLuck(event.data.luck)
      if (typeof event.data.credit === 'number') setCreditRating(event.data.credit)
      if (typeof event.data.cash === 'number') setCashHeld(String(event.data.cash))
      if (typeof event.data.assets === 'number') setAssetsHeld(String(event.data.assets))
      if (typeof event.data.spending_level === 'number') setSpendingLevel(event.data.spending_level)
      if (typeof event.data.living_standard === 'string') setLivingStandard(event.data.living_standard)
      if (event.data.economy_hard_times === true) setEconomyHard(true)
      if (Array.isArray(event.data.background_entries)) setBackgroundEntries(readBackground(event.data.background_entries))
      if (typeof event.data.mythos === 'number') setMythosNow(event.data.mythos)
      if (typeof event.data.san_max === 'number') setSanMaxNow(event.data.san_max)
      if (Array.isArray(event.data.tomes)) setHeldTomes(readTomes(event.data.tomes))
      if ('tome_study_active' in event.data) {
        const next = event.data.tome_study_active
        setActiveTome(typeof next === 'string' && next.trim() ? next.trim() : null)
      }
      if (Array.isArray(event.data.spells)) {
        setHeldSpells(event.data.spells.filter((item): item is string => typeof item === 'string' && item.trim() !== ''))
      }
      if (Array.isArray(event.data.skill_marks_added)) {
        const added = event.data.skill_marks_added.filter((item): item is string => typeof item === 'string' && item.trim() !== '')
        if (added.length) setMarks((current) => [...current, ...added.filter((name) => !current.includes(name))])
      }
      if (Array.isArray(event.data.habit_fear)) setHabitFear(readHabitFear(event.data.habit_fear))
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
          if (name === trainName.trim()) setTrainValue(total)
          if (name === '信用评级') setCreditRating(total)
          if (name === '克苏鲁神话') setMythosNow(total)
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
      if (event.data.encounter && typeof event.data.encounter === 'object') {
        const enc = event.data.encounter as Record<string, unknown>
        const order = Array.isArray(enc.order) ? (enc.order as unknown[]).filter((item): item is string => typeof item === 'string') : []
        setEncounterRound(typeof enc.round === 'number' ? enc.round : null)
        setEncounterOrder(order)
        setEncounterActive(typeof enc.active_index === 'number' ? String(order[enc.active_index] ?? '') : '')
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
      setError(friendlyError(err, '这一步没有成功，请稍后再试。'))
    }
  }

  async function saveNotes() {
    if (!sessionId) {
      setError('还没有打开调查记录。请从大厅打开一段，或在建卡确认页点「记入调查记录」。')
      return
    }
    setBusy(true)
    setError('')
    try {
      const saved = await updateSession(sessionId, { name: sessionName.trim() || '未名调查', notes })
      setSessionName(saved.name)
      setPrefillNote('备注已保存。')
    } catch (err: unknown) {
      setError(friendlyError(err, '备注没有保存成功，请稍后再试。'))
    } finally {
      setBusy(false)
    }
  }

  function payloadFor(click: boolean, extra: Partial<ActPayload> = {}): ActPayload | null {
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
    if (kind === 'sanity') {
      const name = creature.trim()
      return {
        ...base,
        current: sanityNow,
        success: successLoss,
        failure: failureLoss,
        ...(name ? { creature: name, habit_cap: habitCap, habit_fear: habitFear } : {}),
      }
    }
    if (kind === 'insight') return { ...base, intelligence, expand_tables: expandTables }
    const answer = kind === 'maneuver' ? response : response === '战技' ? '反击' : response
    if (kind === 'maneuver') {
      const escape = effect === '挣脱咬住'
      const foeBites = !escape && other.auto && (foeActs || effect === '咬住' || effect === '紧咬吸血')
      const actor = foeBites ? combatant(other) : combatant(player, playerBonus)
      const target = foeBites ? combatant(player, playerBonus) : combatant(other)
      const body: ActPayload = {
        ...base,
        attacker: actor,
        defender: target,
        response: escape ? '无' : answer,
        effect,
        defender_effect: !escape && answer === '战技' ? defenderEffect : undefined,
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
      if (magazine !== null) body.magazine = magazine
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
      body.malfunction = malfunction
      if (malfunction > 0) body.fault_kind = faultKind
      return body
    }
    if (kind === 'tome_skim') return tomePayload('skim')
    if (kind === 'encounter_start' || kind === 'encounter_next') return base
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

  function luckPayload(): ActPayload {
    const body: ActPayload = { kind: 'luck_recover', click: false, llm, luck }
    if (sessionId) body.session_id = sessionId
    return body
  }

  function habitPayload(): ActPayload {
    const body: ActPayload = { kind: 'habit_fear', click: false, llm, habit_fear: habitFear }
    if (sessionId) body.session_id = sessionId
    return body
  }

  function backgroundPayload(op: string): ActPayload | null {
    const body: ActPayload = {
      kind: 'background',
      click: false,
      llm,
      op,
      category: backgroundCategory,
      text: backgroundText.trim(),
      entry_id: selectedEntry,
    }
    if (!sessionId) {
      body.entries = backgroundEntries
      body.key_connection = keyConnection.trim()
    } else {
      body.session_id = sessionId
    }
    if (op !== 'add' && op !== 'clear_key' && !selectedEntry) {
      setError('先选定一条背景')
      return null
    }
    if ((op === 'add' || op === 'update') && backgroundText.trim() === '') {
      setError('背景条目需要正文')
      return null
    }
    return body
  }

  function tomePayload(op: 'skim' | 'study' | 'learn'): ActPayload | null {
    const custom = tomeChoice === 'custom'
    const tomeId = custom ? customTomeId.trim() : tomeChoice
    if (!tomeId) {
      setError('要指定一本神话书')
      return null
    }
    if (op === 'learn' && spellName.trim() === '') {
      setError('要指定想学的法术')
      return null
    }
    const rollText = tomeRoll.trim()
    let roll: number | undefined
    if (rollText !== '') {
      const parsed = Number(rollText)
      if (!Number.isInteger(parsed) || parsed < 1 || parsed > 100) {
        setError('点数要填 1 到 100 之间的整数。')
        return null
      }
      roll = parsed
    }
    const body: ActPayload = {
      kind: op === 'skim' ? 'tome_skim' : op === 'study' ? 'tome_study' : 'learn_spell',
      click: false,
      llm,
      tome_id: tomeId,
      language: custom ? customLanguage.trim() : '英语',
      believer: tomeBeliever,
      abandon: tomeAbandon,
      read_difficulty: tomeDifficulty,
      language_value: languageValue,
      spell_name: spellName.trim(),
      intelligence,
      san: sanityNow,
      san_max: sanMaxNow,
      mythos: mythosNow,
      ...(roll !== undefined ? { roll } : {}),
    }
    if (custom) {
      body.title = customTitle.trim()
      body.san_loss = customSanLoss.trim()
      body.cmi = customCmi
      body.cmf = customCmf
      body.mythos_rating = customRating
      body.study_weeks = customWeeks
      body.spell_hints = customHints.split(/[,，]/).map((item) => item.trim()).filter(Boolean)
    }
    if (sessionId) body.session_id = sessionId
    else {
      body.tomes = heldTomes
      body.spells = heldSpells
      body.tome_study_active = activeTome
    }
    return body
  }

  function economyPayload(): ActPayload | null {
    const body: ActPayload = {
      kind: 'economy',
      click: false,
      llm,
      outcome: economyOutcome,
      era: economyEra,
      social_security: socialSecurity,
      credit: creditRating,
    }
    if (targetBand !== '自动') body.target_band = targetBand
    if (sessionId) {
      body.session_id = sessionId
      return body
    }
    const cash = readMoney(cashHeld)
    const assets = readMoney(assetsHeld)
    if (cashHeld.trim() !== '' && cash === null) {
      setError('现金要填非负数字')
      return null
    }
    if (assetsHeld.trim() !== '' && assets === null) {
      setError('其他资产要填非负数字')
      return null
    }
    if (cash !== null) body.cash = cash
    if (assets !== null) body.assets = assets
    return body
  }

  function trainingPayload(): ActPayload {
    const body: ActPayload = {
      kind: 'training',
      click: false,
      llm,
      skill_label: trainName.trim(),
      skill_value: trainValue,
      months: 4,
    }
    if (sessionId) body.session_id = sessionId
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

  async function send(payload: ActPayload, pendingId?: string, fallback = '这一步没有成功，请稍后再试。') {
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
      setError(friendlyReason(err, fallback))
    } finally {
      lock.current = false
      setBusy(false)
    }
  }

  function chooseSection(next: 'live' | 'downtime') {
    setSection(next)
    if (next === 'live' && !LIVE_KINDS.includes(kind)) setKind('skill')
  }

  function chooseDowntime(next: Downtime) {
    setDowntime(next)
    if (next === 'economy') setKind('economy')
    if (next === 'background') setKind('background')
    if (next === 'tome') setKind('tome_skim')
  }

  function prefill() {
    const raw = sessionStorage.getItem(INVESTIGATOR_KEY)
    if (!raw) {
      setPrefillNote('还没有刚做好的角色。先去建卡，做好后在确认页点「去开场」。')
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
      setPrefillNote(`已经带上刚做好的角色「${draft.name ?? '调查员'}」。`)
    } catch {
      setPrefillNote('刚做好的角色读不出来，请回到建卡重新确认。')
    }
  }

  const boutActive = typeof boutRounds === 'number' && boutRounds > 0
  const combatLocked = boutActive && (kind === 'melee' || kind === 'shot' || kind === 'maneuver' || kind === 'seek_cover')
  const cureOptions = [
    ...phobias.map((item) => ({ value: `phobia:${item.id}`, label: `恐惧 ${item.summary || item.id}` })),
    ...manias.map((item) => ({ value: `mania:${item.id}`, label: `躁狂 ${item.summary || item.id}` })),
  ]
  const selectedCure = cureOptions.some((item) => item.value === cureChoice) ? cureChoice : cureOptions[0]?.value ?? ''
  const downtimeKey: Downtime = downtime === 'treatment' && !underlying ? 'growth' : downtime

  return (
    <div className="flex flex-col gap-5">
      <PageIntro kicker="跑团" title="调查现场">
        {section === 'live'
          ? '先说出你要做的事。需要你掷骰时，故事会停下来等你按下「掷骰」。骰点都按规则落下。'
          : '两段故事之间，可以整理成长、幸运、背景和读过的书。'}
        <Link to="/rules" className="underline-offset-4 hover:underline"> 查规则</Link>
      </PageIntro>
      {error ? <Notice tone="error">{error}</Notice> : null}
      {prefillNote ? <Notice tone="ok">{prefillNote}</Notice> : null}
      {sessionId ? (
        <section aria-label="调查状态" className="flex flex-col gap-4 border-y border-border py-5">
          <div className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
            <div className="min-w-0">
              <h2 className="font-title text-2xl font-light tracking-[0.08em]">{sessionName || '未名调查'}</h2>
              <p className="mt-1 text-sm text-muted-foreground">
                调查员 {player.id}
                {scenarioTitle
                  ? ` · 剧本《${scenarioTitle}》`
                  : scenarioMissing
                    ? ' · 这次调查记下的剧本已经不在目录里。'
                    : ' · 这次还没有带上剧本，仍可以直接行动。'}
              </p>
            </div>
            <div className="grid grid-cols-3 gap-2">
              <StatTile label="生命" value={`${player.hp} / ${player.max_hp}`} />
              <StatTile label="理智" value={String(sanityNow)} />
              <StatTile label="幸运" value={String(luck)} />
            </div>
            <div className="flex flex-wrap gap-2">
              <Button variant="secondary" disabled={!scenarioId || busy || waiting} onClick={() => void send({ kind: 'talk', opening: true, llm: false, session_id: sessionId ?? undefined })}>
                读开场
              </Button>
              <Button variant="secondary" disabled={busy} onClick={() => void saveNotes()}>
                保存备注
              </Button>
            </div>
          </div>
          <details className="rounded-md border border-border px-4 py-3">
            <summary className="cursor-pointer text-sm text-muted-foreground">名称与备注</summary>
            <div className="mt-3 grid gap-3 sm:grid-cols-2">
              <Field label="调查名称">
                <Input aria-label="调查名称" value={sessionName} onChange={(event) => setSessionName(event.target.value)} />
              </Field>
              <Field label="备注" hint="只记文字。生命、理智和技能点不会从这里改。">
                <Input aria-label="备注" value={notes} onChange={(event) => setNotes(event.target.value)} />
              </Field>
            </div>
            <p className="mt-3 text-xs text-muted-foreground">行动会记在这段调查记录里。</p>
          </details>
        </section>
      ) : (
        <section aria-label="还没有打开调查记录" className="flex flex-col gap-3 border-y border-border py-5">
          <h2 className="font-title text-xl font-light tracking-[0.08em]">还没有打开调查记录</h2>
          <p className="text-sm text-muted-foreground">
            回到大厅，从「调查记录」里打开一段继续；或者带上刚做好的调查员，直接在这里开始。没有打开记录时，也可以先试着行动。
          </p>
          <div className="flex flex-wrap items-center gap-3">
            <Button variant="secondary" onClick={prefill}>
              带上刚做好的角色
            </Button>
            <Button variant="outline" asChild>
              <Link to="/">回到大厅</Link>
            </Button>
            <Link to="/create" className="text-sm text-muted-foreground underline-offset-4 hover:text-foreground hover:underline">
              创建调查员
            </Link>
          </div>
        </section>
      )}
      <div className="grid gap-5 lg:grid-cols-[1.2fr_1fr]">
        <Card className="min-w-0 self-start">
          <CardHeader className="flex-row items-center justify-between gap-3">
            <CardTitle>故事</CardTitle>
            <span className="text-xs text-muted-foreground">按发生顺序往下读</span>
          </CardHeader>
          <CardContent>
            {log.length === 0 ? (
              <p className="text-sm text-muted-foreground">还没有行动。提交之后，守秘人的叙述和掷出的点数会按顺序排在这里。</p>
            ) : (
              <div className="max-h-[min(40rem,72vh)] overflow-y-auto pr-3">
                <div className="flex flex-col gap-5">
                  {log.map((item) => (
                    <LogCard key={item.id} item={item} busy={busy} onRoll={(pending) => void send(rollPayload(pending), pending.id)} />
                  ))}
                  <div ref={storyEnd} />
                </div>
              </div>
            )}
          </CardContent>
        </Card>
        <Card className="min-w-0 self-start">
          <CardHeader className="flex-row items-center justify-between gap-3">
            <CardTitle>行动</CardTitle>
            {busy ? <span className="text-xs text-muted-foreground">正在处理</span> : null}
          </CardHeader>
          <CardContent className="flex flex-col gap-4">
            <Tabs value={section} onValueChange={(value) => chooseSection(value === 'downtime' ? 'downtime' : 'live')}>
              <TabsList className="grid w-full grid-cols-2">
                <TabsTrigger value="live">现场</TabsTrigger>
                <TabsTrigger value="downtime">幕间</TabsTrigger>
              </TabsList>
            </Tabs>
            {section === 'live' ? (
              <>
                <Tabs value={kind} onValueChange={(value) => setKind(value as Kind)}>
                  <TabsList className="h-auto flex-wrap gap-1 group-data-horizontal/tabs:h-auto">
                    {LIVE_KINDS.map((id) => (
                      <TabsTrigger key={id} value={id}>
                        {KIND_LABEL[id]}
                      </TabsTrigger>
                    ))}
                  </TabsList>
                </Tabs>
                          {kind === 'skill' || kind === 'shot' || kind === 'maneuver' ? (
            <div className="grid gap-3 sm:grid-cols-2">
              <Field label="奖励骰" hint="与惩罚骰一对一抵消。通常不超过两枚。">
                <NumberStepper label="奖励骰" value={bonusDice} max={2} onChange={setBonusDice} />
              </Field>
              <Field label="惩罚骰" hint="体格带来的战技惩罚按规则另计。">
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
              <Field label="神话存在" hint="留空则这次理智损失不进习惯恐惧账本。">
                <Input aria-label="神话存在" value={creature} onChange={(event) => setCreature(event.target.value)} placeholder="例如深潜者" />
              </Field>
              <Field label="这种存在的上限" hint="例如深潜者 0/1D6 的上限是 6。已有账本时沿用原来的上限。">
                <NumberStepper label="这种存在的上限" value={habitCap} max={99} onChange={setHabitCap} />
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
                <Field label="效果" hint="缴械、击倒、抱摔和拖拽不另造成伤害。咬住当回合扣 1D4。挣脱是对抗力量。新效果只在你填了对应参数时才结算坠落或吸取。">
                  <Choice label="效果" value={effect} onChange={setEffect} options={EFFECTS.map((name) => ({ value: name, label: name }))} />
                </Field>
                <Field label="对方回应">
                  <Choice label="对方回应" value={response} onChange={setResponse} options={['反击', '闪避', '战技', '无'].map((name) => ({ value: name, label: name }))} />
                </Field>
                {other.auto ? (
                  <CheckRow checked={foeActs} onChange={setFoeActs}>
                    由对方发动（食尸鬼咬人时勾上）
                  </CheckRow>
                ) : null}
                {response === '战技' && effect !== '挣脱咬住' ? (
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
                {kind === 'melee' || kind === 'shot' || kind === 'maneuver' ? (
                  <div className="flex flex-col gap-3">
                                  {kind === 'melee' ? (
                <Field label="对方回应">
                  <Choice label="对方回应" value={response} onChange={setResponse} options={['反击', '闪避', '无'].map((name) => ({ value: name, label: name }))} />
                </Field>
              ) : null}
                                  {kind === 'shot' ? (
                <div className="flex flex-col gap-3">
                  <Field label="射击方式" hint="半自动按发加惩罚。全自动和短点射按组计算，第 2 组起多惩罚骰，按规则封顶。">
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
                    <Field label="发数" hint="手枪子集最多 3 发。弹匣不够时，后面的发数不会打出去。">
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
                  {shotMode === 'single' || shotMode === 'full_auto' || shotMode === 'short_burst' ? (
                    <>
                      {shotMode === 'short_burst' ? (
                        <CheckRow checked={halfHidden} onChange={setHalfHidden}>
                          目标半遮掩
                        </CheckRow>
                      ) : null}
                      <Field label="故障值" hint={shotMode === 'single' ? '0 表示不检查。单发用这一发的攻击骰，达到这个值就停火，并扣掉这一发。' : '0 表示这支枪不故障。出目达到这个值就停火，后面的组不打。'}>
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
                  {magazine !== null ? <p className="text-sm text-muted-foreground">当前弹匣 {magazine} 发。这一轮全部结算后才会减少。命中不会自动装填。</p> : null}
                  {weapons.find((row) => row.id === weaponId)?.firearm ? (
                    <div className="flex gap-2">
                      <Button type="button" variant="outline" disabled={busy} onClick={() => { reload('full').catch((err: unknown) => setError(friendlyError(err, '装弹没有成功，请稍后再试。'))) }}>装满</Button>
                      <Button type="button" variant="outline" disabled={busy} onClick={() => { reload('one').catch((err: unknown) => setError(friendlyError(err, '装弹没有成功，请稍后再试。'))) }}>塞 1 发</Button>
                    </div>
                  ) : null}
                </div>
              ) : null}
                    <Field label="时代" hint="有的时代可能暂时没有可选武器。徒手在各个时代都能选。">
                      <Choice
                        label="时代"
                        value={weaponEra}
                        onChange={setWeaponEra}
                        options={[
                          { value: 'all', label: '全部时代' },
                          { value: '1920s', label: '1920s' },
                          { value: 'modern', label: '现代' },
                          { value: 'postwar', label: '二战后' },
                        ]}
                      />
                    </Field>
                    <Field label="装备武器" hint={weaponNote || '套用伤害和贯穿。火器不加伤害加值。默认不改已有弹匣。'}>
                      <Choice
                        label="装备武器"
                        value={weaponId}
                        onChange={(value) => {
                          equipWeapon(value).catch((err: unknown) => setError(friendlyError(err, '武器资料暂时读不到，请稍后再试。')))
                        }}
                        options={[{ value: 'keep', label: '不更换武器' }, ...weapons.map((row) => ({ value: row.id, label: row.name }))]}
                      />
                    </Field>
                    {(weapons.find((row) => row.id === weaponId)?.damage_bands?.length ?? 0) > 1 ? (
                      <Field label="距离档" hint="近、中、远各用武器表上的伤害。">
                        <Choice
                          label="距离档"
                          value={String(bandIndex)}
                          onChange={(value) => chooseBand(Number(value))}
                          options={(weapons.find((row) => row.id === weaponId)?.damage_bands ?? []).map((band, index) => ({
                            value: String(index),
                            label: `${['近', '中', '远'][index] ?? `第${index + 1}档`} · ${band}`,
                          }))}
                        />
                      </Field>
                    ) : null}
                    <CheckRow checked={fillMagazine} onChange={setFillMagazine}>
                      按武器装弹量写入弹匣
                    </CheckRow>
                    {encounterRound === null ? (
                      <div className="flex flex-col gap-3 rounded-md border border-border p-3">
                        <Field label="载入对方" hint="用平均值填对方。食尸鬼的枪械伤害会自动减半。咬住在战技里发动。">
                          <Choice
                            label="载入对方"
                            value={foeId}
                            onChange={(value) => {
                              loadFoe(value).catch((err: unknown) => setError(friendlyError(err, '对方的资料暂时读不到，请稍后再试。')))
                            }}
                            options={[{ value: 'keep', label: '不更换对方' }, ...foes.map((row) => ({ value: row.id, label: row.name }))]}
                          />
                        </Field>
                        <div>
                          <Button
                            type="button"
                            variant="secondary"
                            disabled={busy || waiting || !sessionId || !foeId || foeId === 'keep'}
                            onClick={() => void send({ kind: 'encounter_start', session_id: sessionId ?? undefined, llm: false }, undefined, '这场冲突没能开始，请稍后再试。')}
                          >
                            开始这场冲突
                          </Button>
                        </div>
                      </div>
                    ) : null}
                  </div>
                ) : null}
                          {kind === 'seek_cover' ? (
            <Field label="每轮攻击次数" hint="成功才让下一次射击半遮掩。无论成败都失去攻击机会；多于 1 次时失去这一轮全部攻击。不改生命。">
              <NumberStepper label="每轮攻击次数" value={attacksPerRound} min={1} max={6} onChange={setAttacksPerRound} />
            </Field>
          ) : null}
                {kind === 'first_aid' || kind === 'medicine' ? (
                  <p className="text-sm text-muted-foreground">救治的对象是对方。</p>
                ) : null}
                {boutActive ? (
                  <p className="text-sm text-muted-foreground">
                    临时疯狂发作中，本轮无法主动攻击或使用战技，还剩 {boutRounds} 轮。交谈、技能、理智、智力和治疗仍可提交；要减少轮数请选「跳过本轮」。
                  </p>
                ) : null}
                <div className="flex flex-wrap items-center gap-3">
                  <Button
                    disabled={busy || waiting || combatLocked}
                    onClick={() => {
                      const payload = payloadFor(false)
                      if (payload) void send(payload)
                    }}
                  >
                    {kind === 'wait' ? '跳过本轮' : '提交行动'}
                  </Button>
                  {waiting ? (
                    <p className="text-sm text-muted-foreground">
                      <span className="lg:hidden">还有一次掷骰没完成，先按上面的「掷骰」。</span>
                      <span className="hidden lg:inline">还有一次掷骰没完成，先按左边的「掷骰」。</span>
                    </p>
                  ) : null}
                </div>
                {encounterRound !== null ? (
                  <section aria-label="遭遇板" className="flex flex-col gap-3 rounded-md border border-primary/40 p-4">
                    <div className="flex flex-wrap items-baseline justify-between gap-2">
                      <p className="font-title text-lg">这场冲突 · 第 {encounterRound} 轮</p>
                      <p className="text-sm">现在轮到：{encounterActive || '—'}</p>
                    </div>
                    <p className="text-sm text-muted-foreground">行动顺序：{encounterOrder.join(' → ') || '—'}</p>
                    <div className="grid grid-cols-2 gap-2">
                      <StatTile
                        label={player.id}
                        value={`${player.hp} / ${player.max_hp}`}
                        sub={[`护甲 ${player.armor ?? 0}`, magazine !== null ? `弹匣 ${magazine} 发` : ''].filter(Boolean).join(' · ')}
                      />
                      <StatTile label={other.id} value={`${other.hp} / ${other.max_hp}`} sub={`护甲 ${other.armor ?? 0}`} />
                    </div>
                    <div className="flex flex-wrap gap-2">
                      <Button
                        type="button"
                        variant="outline"
                        disabled={busy || waiting || !sessionId}
                        onClick={() => void send({ kind: 'encounter_next', session_id: sessionId ?? undefined, llm: false }, undefined, '没能轮到下一位，请稍后再试。')}
                      >
                        下一行动者
                      </Button>
                      <Button
                        type="button"
                        variant="outline"
                        onClick={() => {
                          showOrder().catch((err: unknown) => setError(friendlyError(err, '行动顺序暂时读不到，请稍后再试。')))
                        }}
                      >
                        本轮行动顺序
                      </Button>
                      <Sheet>
                        <SheetTrigger asChild>
                          <Button type="button" variant="outline">
                            参战人物
                          </Button>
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
                    {turnLine ? <p className="text-sm text-muted-foreground">{turnLine}</p> : null}
                    <StatusBoard board={board} />
                  </section>
                ) : null}
              </>
            ) : (
              <>
                {waiting ? (
                  <p className="text-sm text-muted-foreground">
                    <span className="lg:hidden">还有一次掷骰没完成，先按上面的「掷骰」。</span>
                    <span className="hidden lg:inline">还有一次掷骰没完成，先按左边的「掷骰」。</span>
                  </p>
                ) : null}
                <Tabs value={downtimeKey} onValueChange={(value) => chooseDowntime(value as Downtime)}>
                  <TabsList className="h-auto flex-wrap gap-1 group-data-horizontal/tabs:h-auto">
                    {DOWNTIME.filter((item) => item.id !== 'treatment' || underlying).map((item) => (
                      <TabsTrigger key={item.id} value={item.id}>
                        {item.label}
                      </TabsTrigger>
                    ))}
                  </TabsList>
                </Tabs>
                {downtimeKey === 'growth' ? (
                  <>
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
            <p className="text-sm text-muted-foreground">声明已经练了大约四个月。只对这一项做一次成长检定。成功按规则加 1D10，可以超过 100，不另加理智。神话和信用评级不能训练。</p>
            <Field label="训练技能">
              <Input aria-label="训练技能" value={trainName} onChange={(event) => setTrainName(event.target.value)} />
            </Field>
            <Field label="当前技能值">
              <NumberStepper label="当前技能值" value={trainValue} max={200} onChange={setTrainValue} />
            </Field>
            <Button disabled={busy || waiting || trainName.trim() === ''} onClick={() => void send(trainingPayload())}>
              四月训练
            </Button>
          </div>
                  </>
                ) : null}
                {downtimeKey === 'luck' ? (
                  <>          <div className="flex flex-col gap-3 rounded-md border border-border p-3">
            <p className="text-sm text-muted-foreground">每次聚会之后可以做一次幸运回复。出目大于当前幸运时，按规则加 1D10，不超过 99。这里不花费幸运。</p>
            <Field label="当前幸运">
              <NumberStepper label="当前幸运" value={luck} max={99} onChange={setLuck} />
            </Field>
            <Button disabled={busy || waiting} onClick={() => void send(luckPayload())}>
              幸运回复
            </Button>
          </div></>
                ) : null}
                {downtimeKey === 'habit' ? (
                  <>          <div className="flex flex-col gap-3 rounded-md border border-border p-3">
            <p className="text-sm text-muted-foreground">习惯恐惧按存在记账。累计达到上限后再遭遇不再扣理智。幕间每种各减 1。理智检定里填了存在名字才会记入。</p>
            {habitFear.length === 0 ? <p className="text-sm">还没有习惯恐惧账本。</p> : (
              <ul className="text-sm">
                {habitFear.map((row) => (
                  <li key={row.creature}>{row.creature} 已损失 {row.lost} / 上限 {row.cap}</li>
                ))}
              </ul>
            )}
            <Button disabled={busy || waiting || habitFear.length === 0} onClick={() => void send(habitPayload())}>
              习惯恐惧消退
            </Button>
          </div></>
                ) : null}
                {downtimeKey === 'economy' ? (
                  <>          <div className="flex flex-col gap-3 rounded-md border border-border p-3">
            <p className="text-sm text-muted-foreground">幕间经济回顾。结果由守秘人选定，骰点按规则落下，这里没有待掷。现金按结算后的信用评级加入余额。不逐笔记日常开销。</p>
            <p className="text-sm">
              信用评级 {creditRating}。现金 {cashHeld.trim() === '' ? '尚未入账' : cashHeld}。其他资产 {assetsHeld.trim() === '' ? '尚未入账' : assetsHeld}。
              {spendingLevel === null ? '' : ` 消费水平 ${spendingLevel}。`}
              {livingStandard ? ` 生活水平 ${livingStandard}。` : ''}
            </p>
            {economyHard ? <p className="text-sm text-muted-foreground">已经经历过厄运缠身。这里不会自动再做一次回顾。</p> : null}
            <Field label="回顾结果">
              <Choice
                label="回顾结果"
                value={economyOutcome}
                onChange={setEconomyOutcome}
                options={[
                  { value: 'struck_rich', label: '我发家了' },
                  { value: 'improved', label: '局势好转' },
                  { value: 'unchanged', label: '生活如常' },
                  { value: 'belt_tightening', label: '勒紧腰带' },
                  { value: 'selling_assets', label: '变卖家产' },
                  { value: 'hard_times', label: '厄运缠身' },
                  { value: 'ruined', label: '失败破产' },
                ]}
              />
            </Field>
            <Field label="时代" hint="默认 1920 年代。">
              <Choice
                label="时代"
                value={economyEra}
                onChange={setEconomyEra}
                options={[
                  { value: '1920s', label: '1920 年代' },
                  { value: 'modern', label: '现代' },
                ]}
              />
            </Field>
            {sessionId ? (
              <p className="text-sm text-muted-foreground">已打开调查记录时，以角色卡上的信用评级、现金和其他资产为准。</p>
            ) : (
              <>
                <Field label="信用评级">
                  <NumberStepper label="信用评级" value={creditRating} max={99} onChange={setCreditRating} />
                </Field>
                <Field label="现金" hint="留空表示角色卡上还没有这笔钱，按表填初值。">
                  <Input aria-label="现金" value={cashHeld} onChange={(event) => setCashHeld(event.target.value)} />
                </Field>
                <Field label="其他资产">
                  <Input aria-label="其他资产" value={assetsHeld} onChange={(event) => setAssetsHeld(event.target.value)} />
                </Field>
              </>
            )}
            <Field label="发家目标档" hint="只有「我发家了」会用到。自动按已经够到的更高一档。">
              <Choice
                label="发家目标档"
                value={targetBand}
                onChange={setTargetBand}
                options={[
                  { value: '自动', label: '自动' },
                  { value: '贫穷', label: '贫穷' },
                  { value: '标准', label: '标准' },
                  { value: '小康', label: '小康' },
                  { value: '富裕', label: '富裕' },
                  { value: '豪富', label: '豪富' },
                ]}
              />
            </Field>
            <CheckRow checked={socialSecurity} onChange={setSocialSecurity}>
              厄运缠身时有社会保障
            </CheckRow>
            <Button
              disabled={busy || waiting}
              onClick={() => {
                const payload = economyPayload()
                if (payload) void send(payload)
              }}
            >
              经济回顾
            </Button>
          </div></>
                ) : null}
                {downtimeKey === 'background' ? (
                  <>          <div className="flex flex-col gap-3 rounded-md border border-border p-3">
            <p className="text-sm text-muted-foreground">幕间可以增改自己的背景。伤口、恐惧、神话书和守秘人写下的条目不能在这里改。恐惧和躁狂仍要走精神分析消除。</p>
            <p className="text-sm">关键连接：{keyConnection.trim() ? keyConnection : '还没有'}</p>
            <Field label="查看">
              <Choice
                label="查看"
                value={backgroundFilter}
                onChange={setBackgroundFilter}
                options={[{ value: '全部', label: '全部' }, ...PLAYER_BACKGROUNDS, { value: 'keeper', label: '守秘人条目' }]}
              />
            </Field>
            {shownBackground.length === 0 ? <p className="text-sm">这一栏还是空的。</p> : (
              <ul className="flex flex-col gap-2">
                {shownBackground.map((entry) => (
                  <li key={entry.id}>
                    <Button
                      variant={entry.id === selectedEntry ? 'secondary' : 'outline'}
                      className="h-auto w-full justify-start whitespace-normal text-left"
                      onClick={() => {
                        setSelectedEntry(entry.id)
                        setBackgroundText(entry.text)
                        if (PLAYER_BACKGROUNDS.some((item) => item.value === entry.category)) setBackgroundCategory(entry.category)
                      }}
                    >
                      {BACKGROUND_LABEL[entry.category] ?? entry.category}
                      {entry.locked ? ' · 锁定' : ''}
                      ：{entry.text}
                    </Button>
                  </li>
                ))}
              </ul>
            )}
            <Field label="种类">
              <Choice label="种类" value={backgroundCategory} onChange={setBackgroundCategory} options={PLAYER_BACKGROUNDS} />
            </Field>
            <Field label="正文">
              <Textarea aria-label="背景正文" value={backgroundText} onChange={(event) => setBackgroundText(event.target.value)} />
            </Field>
            <div className="flex flex-wrap gap-2">
              <Button disabled={busy || waiting} onClick={() => { const payload = backgroundPayload('add'); if (payload) void send(payload) }}>
                添加条目
              </Button>
              <Button disabled={busy || waiting || selectedLocked} onClick={() => { const payload = backgroundPayload('update'); if (payload) void send(payload) }}>
                保存修改
              </Button>
              <Button disabled={busy || waiting || selectedLocked} onClick={() => { const payload = backgroundPayload('delete'); if (payload) void send(payload) }}>
                删除这条
              </Button>
              <Button disabled={busy || waiting || !selectedEntry} onClick={() => { const payload = backgroundPayload('set_key'); if (payload) void send(payload) }}>
                标为关键连接
              </Button>
              <Button disabled={busy || waiting || keyConnection.trim() === ''} onClick={() => { const payload = backgroundPayload('clear_key'); if (payload) void send(payload) }}>
                清空关键连接
              </Button>
            </div>
          </div></>
                ) : null}
                {downtimeKey === 'tome' ? (
                  <>          <div className="flex flex-col gap-3 rounded-md border border-border p-3">
            <p className="text-sm text-muted-foreground">神话书先泛读，再精读，也可以学泛读提示过的法术。泛读要过语言检定，缺出目就停在「掷骰」。精读没有玩家骰。学法术是困难智力。相信者的理智损失按规则掷。这里不施法。</p>
            <p className="text-sm">
              克苏鲁神话 {mythosNow}。理智 {sanityNow}。最大理智 {sanMaxNow}。
              已学法术：{heldSpells.length ? heldSpells.join('、') : '还没有'}。
              {activeTome ? ` 正在研究 ${heldTomes.find((item) => item.tome_id === activeTome)?.title ?? activeTome}。` : ''}
            </p>
            <Field label="书">
              <Choice label="书" value={tomeChoice} onChange={setTomeChoice} options={TOME_CHOICES} />
            </Field>
            {tomeChoice === 'ibon_en_incomplete' ? <p className="text-sm">这本书：英语残本，泛读 +3，精读 +8，神话等级 33，32 周。法术提示：时空门创建术、刀具附魔术。</p> : null}
            {tomeChoice === 'azathoth_and_others' ? <p className="text-sm">这本书：英语，泛读 +1，精读 +3，神话等级 12，1 周。没有法术提示。</p> : null}
            {tomeChoice === 'custom' ? (
              <>
                <Field label="这本书的记号">
                  <Input aria-label="这本书的记号" value={customTomeId} onChange={(event) => setCustomTomeId(event.target.value)} />
                </Field>
                <Field label="书名">
                  <Input aria-label="书名" value={customTitle} onChange={(event) => setCustomTitle(event.target.value)} />
                </Field>
                <Field label="语言">
                  <Input aria-label="语言" value={customLanguage} onChange={(event) => setCustomLanguage(event.target.value)} />
                </Field>
                <Field label="理智损失骰式">
                  <Input aria-label="理智损失骰式" value={customSanLoss} onChange={(event) => setCustomSanLoss(event.target.value)} />
                </Field>
                <Field label="泛读点数">
                  <NumberStepper label="泛读点数" value={customCmi} max={99} onChange={setCustomCmi} />
                </Field>
                <Field label="精读点数">
                  <NumberStepper label="精读点数" value={customCmf} max={99} onChange={setCustomCmf} />
                </Field>
                <Field label="神话等级">
                  <NumberStepper label="神话等级" value={customRating} max={100} onChange={setCustomRating} />
                </Field>
                <Field label="精读周数">
                  <NumberStepper label="精读周数" value={customWeeks} max={520} onChange={setCustomWeeks} />
                </Field>
                <Field label="法术提示" hint="用逗号分开。">
                  <Input aria-label="法术提示" value={customHints} onChange={(event) => setCustomHints(event.target.value)} />
                </Field>
              </>
            ) : null}
            {sessionId ? <p className="text-sm text-muted-foreground">已打开调查记录时，以角色卡上的神话、理智、语言技能和书的进度为准。</p> : null}
            <Field label="语言技能">
              <NumberStepper label="语言技能" value={languageValue} max={200} onChange={setLanguageValue} />
            </Field>
            <Field label="阅读难度">
              <Choice
                label="阅读难度"
                value={tomeDifficulty}
                onChange={setTomeDifficulty}
                options={[
                  { value: '常规', label: '常规' },
                  { value: '困难', label: '困难' },
                  { value: '极难', label: '极难' },
                ]}
              />
            </Field>
            <Field label="已经掷出的语言或智力点数（可不填）" hint="不填的话，泛读和学法术会停下来等你按「掷骰」。精读不用填。">
              <Input aria-label="已经掷出的语言或智力点数" value={tomeRoll} onChange={(event) => setTomeRoll(event.target.value)} />
            </Field>
            <Field label="法术名">
              <Input aria-label="法术名" value={spellName} onChange={(event) => setSpellName(event.target.value)} />
            </Field>
            <CheckRow checked={tomeBeliever} onChange={setTomeBeliever}>
              相信书中的内容
            </CheckRow>
            <CheckRow checked={tomeAbandon} onChange={setTomeAbandon}>
              放下当前这本书，改研究这一本
            </CheckRow>
            <div className="flex flex-wrap gap-2">
              <Button disabled={busy || waiting} onClick={() => { const payload = tomePayload('skim'); if (payload) void send(payload) }}>
                泛读
              </Button>
              <Button disabled={busy || waiting} onClick={() => { const payload = tomePayload('study'); if (payload) void send(payload) }}>
                精读
              </Button>
              <Button disabled={busy || waiting} onClick={() => { const payload = tomePayload('learn'); if (payload) void send(payload) }}>
                学法术
              </Button>
            </div>
          </div></>
                ) : null}
                {downtimeKey === 'selfhelp' ? (
                  <>          <div className="flex flex-col gap-3 rounded-md border border-border p-3">
            <p className="text-sm text-muted-foreground">自救选一条背景当支柱。先做理智检定。失败失去 1 点，成功按规则加 1D6。恐惧、躁狂、创伤和神话不能当支柱。</p>
            <Field label="心理支柱">
              <Input aria-label="心理支柱" value={anchor} onChange={(event) => setAnchor(event.target.value)} />
            </Field>
            {backgroundEntries.length > 0 ? (
              <Field label="从背景选用" hint="选一条会填进上面的支柱。也可以继续手写。">
                <Choice
                  label="从背景选用"
                  value="手填"
                  onChange={(value) => {
                    const found = backgroundEntries.find((entry) => entry.id === value)
                    if (found) setAnchor(found.text)
                  }}
                  options={[{ value: '手填', label: '手写' }, ...backgroundEntries.filter((entry) => !entry.locked).map((entry) => ({ value: entry.id, label: entry.text }))]}
                />
              </Field>
            ) : null}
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
          </div></>
                ) : null}
                {downtimeKey === 'cure' ? (
                  <>          <div className="flex flex-col gap-3 rounded-md border border-border p-3">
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
          </div></>
                ) : null}
                {downtimeKey === 'treatment' ? (
                  <>          {underlying ? (
            <div className="flex flex-col gap-3 rounded-md border border-border p-3">
              <p className="text-sm text-muted-foreground">潜在疯狂时每月可以护理一次。百分骰、回复和损失按规则掷。成功后再点「掷骰」做脱离用的理智检定。</p>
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
          ) : null}</>
                ) : null}
              </>
            )}
            <details className="rounded-md border border-border p-3">
              <summary className="cursor-pointer text-sm text-muted-foreground">更多</summary>
              <div className="mt-4 flex flex-col gap-4">
                <div className="flex items-center gap-2">
                  <Switch id="llm-narration" checked={llm} onCheckedChange={setLlm} />
                  <Label htmlFor="llm-narration">请守秘人把叙述写得更生动（默认关闭）</Label>
                </div>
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
                {sessionId ? (
                  <div>
                    <Button variant="outline" onClick={prefill}>
                      带上刚做好的角色
                    </Button>
                  </div>
                ) : null}
              </div>
            </details>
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

function readTomes(value: unknown): TomeProgress[] {
  if (!Array.isArray(value)) return []
  return value.filter((item): item is TomeProgress => {
    if (!item || typeof item !== 'object') return false
    const row = item as TomeProgress
    return typeof row.tome_id === 'string' && typeof row.title === 'string'
  })
}

function readBackground(value: unknown): BackgroundEntry[] {
  if (!Array.isArray(value)) return []
  const rows: BackgroundEntry[] = []
  for (const item of value) {
    if (!item || typeof item !== 'object') continue
    const row = item as { id?: unknown; category?: unknown; text?: unknown; source?: unknown; locked?: unknown }
    if (typeof row.id !== 'string' || typeof row.category !== 'string' || typeof row.text !== 'string') continue
    if (!row.id.trim() || !row.text.trim()) continue
    rows.push({
      id: row.id,
      category: row.category,
      text: row.text,
      source: row.source === 'keeper' ? 'keeper' : 'player',
      locked: row.locked === true || row.source === 'keeper',
    })
  }
  return rows
}

function readHabitFear(value: unknown): Array<{ creature: string; lost: number; cap: number }> {
  if (!Array.isArray(value)) return []
  const rows: Array<{ creature: string; lost: number; cap: number }> = []
  for (const item of value) {
    if (!item || typeof item !== 'object') continue
    const row = item as { creature?: unknown; lost?: unknown; cap?: unknown }
    if (typeof row.creature !== 'string' || !row.creature.trim()) continue
    if (typeof row.lost !== 'number' || typeof row.cap !== 'number') continue
    rows.push({ creature: row.creature.trim(), lost: row.lost, cap: row.cap })
  }
  return rows
}

function readMoney(text: string): number | null {
  const trimmed = text.trim()
  if (!trimmed) return null
  const value = Number(trimmed)
  if (!Number.isFinite(value) || value < 0) return null
  return value
}

function habitLines(data: Record<string, unknown>): string[] {
  return readHabitFear(data.habit_fear).map((row) => `${row.creature} 已损失 ${row.lost} / 上限 ${row.cap}`)
}

function economyLine(data: Record<string, unknown>): string | null {
  if (typeof data.credit !== 'number' || typeof data.cash !== 'number') return null
  const delta = typeof data.credit_delta === 'number' ? data.credit_delta : 0
  const sign = delta > 0 ? `+${delta}` : String(delta)
  const band = typeof data.living_standard === 'string' && data.living_standard ? data.living_standard : ''
  const spend = typeof data.spending_level === 'number' ? `消费水平 ${data.spending_level}` : ''
  const assets = typeof data.assets === 'number' ? `其他资产 ${data.assets}` : ''
  const rolls = Array.isArray(data.economy_rolls) && data.economy_rolls.length ? `掷出 ${data.economy_rolls.join('、')}` : ''
  return [`信用评级 ${data.credit}（${sign}）`, `现金 ${data.cash}`, assets, spend, band, rolls].filter(Boolean).join(' · ')
}

function trainingLine(data: Record<string, unknown>): string | null {
  const row = data.training
  if (!row || typeof row !== 'object') return null
  const item = row as { label?: unknown; total?: unknown; gain?: unknown; improved?: unknown }
  if (typeof item.label !== 'string' || typeof item.total !== 'number') return null
  if (item.improved) return `${item.label} 训练后 ${item.total}${typeof item.gain === 'number' ? `（+${item.gain}）` : ''}`
  return `${item.label} 训练没有成长，仍是 ${item.total}`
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
    bite_held?: unknown
    bite_cleared?: unknown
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
      {row.bite_held ? ' · 咬住不放' : ''}
      {row.bite_cleared ? ' · 已挣脱' : ''}
      {unsupported ? ` · 尚未做成：${unsupported}` : ''}
    </p>
  )
}

function StatTile({ label, value, sub }: { label: string; value: string; sub?: string }) {
  return (
    <div className="flex min-w-[5.25rem] flex-col gap-0.5 rounded-md border border-border bg-background/40 px-3 py-2">
      <span className="text-[0.7rem] tracking-[0.2em] text-muted-foreground">{label}</span>
      <span className="font-title text-xl font-light tabular-nums">{value}</span>
      {sub ? <span className="text-xs text-muted-foreground">{sub}</span> : null}
    </div>
  )
}

function rollLine(data: Record<string, unknown>): string {
  const level = data.level
  if (data.kind === '幕间成长' || data.kind === '训练') {
    return `${String(data.skill ?? '技能')} ${String(data.roll ?? '')}${data.improved ? ` · +${String(data.gain)} → ${String(data.total)}` : ' · 没有成长'}`
  }
  if (data.kind === '幸运回复') {
    return `幸运回复 ${String(data.roll ?? '')}${data.improved && typeof data.luck_delta === 'number' && data.luck_delta > 0 ? ` · +${data.luck_delta} → ${String(data.luck ?? '')}` : ' · 没有回复'}`
  }
  return `${String(data.kind ?? '检定')} ${String(data.roll ?? '')}${typeof data.check_index === 'number' ? ` · 第 ${data.check_index} 组` : ''}${typeof data.target_id === 'string' && data.target_id ? ` · ${data.target_id}` : ''}${typeof data.shot_index === 'number' ? ` · 第 ${data.shot_index + 1} 发` : ''}${typeof level === 'string' ? ` · ${level}` : ' · 等级尚未结算'}${typeof data.hits === 'number' ? ` · 命中 ${data.hits}` : ''}`
}

function vitalsFacts(data: Record<string, unknown>): string[] {
  const facts: string[] = []
  const people = Array.isArray(data.people) ? data.people : []
  for (const person of people) {
    const row = person as Record<string, unknown>
    facts.push(`${String(row.id ?? '角色')} 生命 ${String(row.hp ?? '—')}${row.dying ? ' · 濒死' : ''}${row.unconscious ? ' · 昏迷' : ''}${row.dead ? ' · 死亡' : ''}${statusBits(row)}`)
  }
  if (typeof data.san === 'number') facts.push(`理智 ${data.san}`)
  if (typeof data.san_max === 'number') facts.push(`最大理智 ${data.san_max}`)
  if (typeof data.mythos === 'number') facts.push(`克苏鲁神话 ${data.mythos}`)
  if (Array.isArray(data.spells)) facts.push(`已学法术 ${data.spells.length ? data.spells.map((name) => String(name)).join('、') : '还没有'}`)
  if (typeof data.weeks === 'number') facts.push(`这一段 ${data.weeks} 周`)
  if (typeof data.luck === 'number') facts.push(`幸运 ${data.luck}${typeof data.luck_delta === 'number' && data.luck_delta > 0 ? ` · +${data.luck_delta}` : ''}`)
  facts.push(...habitLines(data))
  const training = trainingLine(data)
  if (training) facts.push(training)
  const economy = economyLine(data)
  if (economy) facts.push(economy)
  if (typeof data.skill_mark === 'string') facts.push(`成长标记 ${data.skill_mark}`)
  facts.push(...developmentLines(data))
  if (typeof data.san_delta === 'number' && data.san_delta > 0) facts.push(`理智 +${data.san_delta}`)
  if (typeof data.loss === 'number') facts.push(`本次损失 ${data.loss}`)
  if (typeof data.damage === 'number') facts.push(`伤害 ${data.damage}`)
  if (typeof data.raw_damage === 'number' && typeof data.after_half === 'number') facts.push(`掷出 ${data.raw_damage} · 减半后 ${data.after_half}`)
  if (typeof data.note === 'string' && data.note) facts.push(data.note)
  if (typeof data.magazine_left === 'number') facts.push(`弹匣剩余 ${data.magazine_left}${typeof data.ammo_spent === 'number' ? ` · 本轮耗弹 ${data.ammo_spent}` : ''}`)
  if (typeof data.wasted_ammo === 'number') facts.push(`换目标浪费 ${data.wasted_ammo}`)
  if (data.key_connection_lost) facts.push('关键连接断了。')
  if (typeof data.key_connection === 'string' && data.key_connection) facts.push(`关键连接 ${data.key_connection}`)
  if (typeof data.background_note === 'string' && data.background_note) facts.push(data.background_note)
  if (data.lose_next_attack) {
    facts.push(`${data.cover_penalty_on_shooter ? '找到掩体，下一次射击可半遮掩。' : '没有找到掩体。'}失去 ${String(data.attacks_lost ?? 1)} 次攻击机会。`)
  }
  if (data.malfunctioned) {
    const faultName =
      data.fault_kind === 'jam' || data.fault_kind === '卡壳'
        ? '卡壳'
        : data.fault_kind === 'dud' || data.fault_kind === '哑弹'
          ? '哑弹'
          : data.fault_kind
            ? String(data.fault_kind)
            : ''
    const fault = faultName ? ` · ${faultName}` : ''
    const jam = typeof data.jam_rounds === 'number' && data.jam_rounds > 0 ? ` · 卡壳 ${data.jam_rounds} 轮` : ''
    facts.push(`故障停火${fault}${jam}`)
  }
  if (data.truncated && typeof data.reason === 'string') facts.push(data.reason)
  return facts
}

function pendingTitle(item: Extract<LogItem, { type: 'pending' }>): string {
  const data = item.data
  if (data.goal === 'remove_symptom' && data.phase === 'symptom_san') return '消除症状：再做理智检定，通过才删掉这一条'
  if (data.goal === 'remove_symptom') return '消除症状：精神分析'
  if (data.phase === 'recovery') return `疗程已回复到理智 ${String(data.san ?? data.value)}，再做理智检定`
  if (data.phase === 'psychoanalysis') return '精神分析'
  if (data.kind === '幕间成长') return `幕间成长${growthNames(data)}`
  if (data.kind === '训练') return `训练${typeof data.skill === 'string' ? ` ${data.skill}` : ''}`
  if (item.payload.kind === 'skill' && item.payload.skill_label) return item.payload.skill_label
  return String(data.kind ?? '检定')
}

function pendingDetail(data: Record<string, unknown>): string {
  const parts: string[] = []
  if (typeof data.shot_index === 'number') parts.push(`第 ${data.shot_index + 1} 发`)
  if (typeof data.check_index === 'number') parts.push(`第 ${data.check_index} 组`)
  if (typeof data.bullets === 'number') parts.push(`${data.bullets} 发`)
  if (data.phase !== 'recovery' && data.value !== undefined) parts.push(`目标值 ${String(data.value)}`)
  if (typeof data.difficulty === 'string') parts.push(data.difficulty)
  const dice = diceNote(data)
  if (dice) parts.push(dice)
  const symptom = symptomNote(data)
  if (symptom) parts.push(symptom)
  return parts.join(' · ')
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
      <article className="border-l border-primary/50 pl-4">
        <p className="text-[0.7rem] tracking-[0.3em] text-primary/80">守秘人</p>
        <p className="font-title mt-1 whitespace-pre-line text-base leading-8">{item.text}</p>
        <RuleRefs refs={item.refs} />
      </article>
    )
  }
  if (item.type === 'roll') {
    const note = [diceNote(item.data), symptomNote(item.data)].filter(Boolean).join(' · ')
    return (
      <div className="pl-4">
        <p className="font-title text-base tabular-nums">{rollLine(item.data)}</p>
        {note ? <p className="text-xs text-muted-foreground">{note}</p> : null}
      </div>
    )
  }
  if (item.type === 'vitals') {
    return (
      <div className="pl-4">
        <div className="flex flex-wrap gap-x-5 gap-y-1">
          {vitalsFacts(item.data).map((fact, index) => (
            <span key={`${index}-${fact}`} className="font-title text-base tabular-nums">
              {fact}
            </span>
          ))}
        </div>
        <ManeuverNote data={item.data.maneuver} />
        {symptomNote(item.data) ? <p className="text-xs text-muted-foreground">{symptomNote(item.data)}</p> : null}
      </div>
    )
  }
  return (
    <article className="rounded-md border border-amber-300/50 bg-amber-300/[0.06] p-4">
      <p className="text-[0.7rem] tracking-[0.3em] text-amber-200/90">等你掷骰</p>
      <div className="mt-2 flex flex-wrap items-center justify-between gap-3">
        <div className="min-w-0">
          <p className="font-title text-xl">{pendingTitle(item)}</p>
          <p className="mt-1 text-sm text-muted-foreground">{pendingDetail(item.data)}</p>
        </div>
        <Button size="lg" disabled={busy} onClick={() => onRoll(item)}>
          {busy ? '正在掷' : '掷骰'}
        </Button>
      </div>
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
        <Field label="护甲">
          <NumberStepper label={`${title}护甲`} value={person.armor ?? 0} max={20} onChange={(armor) => set({ armor })} />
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
      {person.db && person.db.dice > 0 ? (
        <p className="text-sm text-muted-foreground">
          伤害加值 {person.db.dice}D{person.db.sides}
          {person.attacks_per_round && person.attacks_per_round > 1 ? ` · 每轮 ${person.attacks_per_round} 次攻击` : ''}
        </p>
      ) : null}
      <CheckRow checked={person.impaling === true} onChange={(impaling) => set({ impaling })}>
        贯穿武器
      </CheckRow>
      {allowAuto ? (
        <CheckRow checked={person.auto} onChange={(auto) => set({ auto })}>
          对方的骰按规则代掷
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
      if ((key === 'bite_held' || key === 'bite_holding') && row[key] !== true) delete saved[key]
    }
    if (maneuver.bite_cleared === true) {
      delete saved.bite_held
      delete saved.bite_holding
      delete saved.bite_holder_id
      delete saved.bite_kind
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
          <Field label="吸取骰" hint="例如 1D10。">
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

function personFromFoe(foe: SpawnedFoe, fallback: Person): Person {
  return {
    ...fallback,
    id: foe.name || foe.id || fallback.id,
    template: foe.template || foe.id,
    hp: foe.hp,
    max_hp: foe.max_hp,
    dex: foe.dex,
    con: foe.con,
    str: foe.str,
    pow: foe.pow,
    fight: foe.fight,
    dodge: foe.dodge,
    shoot: foe.shoot,
    damage: foe.damage,
    build: foe.build,
    armor: foe.armor,
    impaling: foe.impaling === true,
    auto: true,
    attacks_per_round: foe.attacks_per_round,
    db: foe.db,
    firearm_damage_half: foe.firearm_damage_half === true,
  }
}

function combatant(person: Person, bonus: typeof ZERO_DB = ZERO_DB): Record<string, unknown> {
  const body: Record<string, unknown> = {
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
    db: person.db ?? bonus,
    impaling: person.impaling === true,
    armor: typeof person.armor === 'number' ? person.armor : 0,
    auto: person.auto,
    attacks_per_round: person.attacks_per_round ?? 1,
  }
  if (typeof person.malfunction === 'number') body.malfunction = person.malfunction
  if (person.firearm_damage_half) body.firearm_damage_half = true
  if (person.bite_held) body.bite_held = true
  if (person.bite_holding) body.bite_holding = true
  if (person.bite_holder_id) body.bite_holder_id = person.bite_holder_id
  if (person.bite_kind) body.bite_kind = person.bite_kind
  return body
}

