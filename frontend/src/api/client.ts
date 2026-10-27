export type Health = {
  status: string
  stage: string
  service: string
  llm: string
  mysql: string
  chroma: string
  auth?: string
  rulebook: {
    root: string
    keeper: boolean
    investigator: boolean
  }
  knowledge?: {
    ready: boolean
    files: number
    chunks: number
    error: string
  }
}

export type DiePool = {
  dice: number[]
  flat: number
  value: number
}

export type CharacteristicsResult = {
  characteristics: Record<string, number>
  detail: Record<string, DiePool>
  luck: { rolls: DiePool[]; value: number }
}

export type DamageBonus = {
  dice: number
  sides: number
  flat: number
  build: number
  text: string
}

export type DerivedSheet = {
  half: Record<string, number>
  fifth: Record<string, number>
  hp: number
  mp: number
  sanity: number
  damage_bonus: DamageBonus
  build: number
  mov: number
  interest_points: number
  own_language: number
}

export type Occupation = {
  id: string
  name: string
  source: string
  formula: string
  credit: [number, number]
  slots: string[]
}

export type SkillLine = {
  name: string
  specialty: string | null
  label: string
  base: number
  occupation: number
  interest: number
  total: number
  half: number
  fifth: number
}

export type SkillSheet = {
  id: string
  name: string
  source: string
  formula: string
  choice: string | null
  occupation_pool: number
  interest_pool: number
  occupation_spent: number
  interest_spent: number
  occupation_unspent: number
  interest_unspent: number
  credit: number
  credit_range: [number, number]
  skills: SkillLine[]
}

export type GameEventName = 'pending_roll' | 'roll' | 'vitals' | 'narration' | 'done'

export type GameEvent = {
  event: GameEventName | string
  data: Record<string, unknown>
}

export const ACT_KINDS = [
  'skill',
  'melee',
  'maneuver',
  'shot',
  'reload',
  'semiauto',
  'autofire',
  'seek_cover',
  'first_aid',
  'medicine',
  'sanity',
  'insight',
  'talk',
  'wait',
  'treatment',
  'development',
  'self_help',
  'psycho_cure',
  'luck_recover',
  'habit_fear',
  'training',
  'economy',
  'background',
  'tome_skim',
  'tome_study',
  'learn_spell',
  'phobia',
  'mania',
  'encounter_start',
  'encounter_next',
] as const

export type ActKind = (typeof ACT_KINDS)[number]

export type TomeProgress = {
  tome_id: string
  title: string
  language: string
  san_loss: string
  cmi: number
  cmf: number
  mythos_rating: number
  study_weeks: number
  spell_hints: string[]
  skimmed?: boolean
  study_count?: number
}

export type ActPayload = {
  kind: ActKind
  click?: boolean
  llm?: boolean
  value?: number
  difficulty?: string
  text?: string
  response?: string
  attacker?: Record<string, unknown>
  defender?: Record<string, unknown>
  target?: Record<string, unknown>
  actor?: Record<string, unknown>
  attacker_roll?: number
  current?: number
  maximum?: number
  success?: string
  failure?: string
  intelligence?: number
  auto?: boolean
  session_id?: string
  opening?: boolean
  bonus_dice?: number
  penalty_dice?: number
  effect?: string
  defender_effect?: string
  disadvantage_mode?: 'penalty_on_target' | 'bonus_vs_target'
  fall_feet?: number
  fall_surface?: string
  drain_characteristic?: string
  drain_formula?: string
  drain_permanent?: boolean
  opposed_pow?: boolean
  underlying_insanity?: boolean
  facing_phobia_trigger?: boolean
  phobia_fight_or_flee?: boolean
  facing_mania_trigger?: boolean
  mania_immersed?: boolean
  expand_tables?: boolean
  phobia_entry?: number
  mania_entry?: number
  shots?: number
  rolls?: Array<number | null>
  half_hidden?: boolean
  care?: 'private' | 'asylum'
  asylum_threshold?: number
  psychoanalysis?: number
  psychoanalysis_roll?: number
  blocked_this_month?: boolean
  phase?: string
  treatment_roll?: number
  san_gain?: number
  skill_label?: string
  used_luck?: boolean
  entries?: Array<{ label?: string; value?: number; marked?: boolean; id?: string; category?: string; text?: string; source?: string; locked?: boolean }>
  san?: number
  san_max?: number
  mode?: 'full_auto' | 'short_burst'
  burst_size?: number
  targets?: Array<Record<string, unknown>>
  bullets_per_target?: number
  malfunction?: number
  fault_kind?: string
  magazine?: number | null
  weapon_id?: string
  capacity?: number | null
  load?: 'full' | 'one'
  attacks_per_round?: number
  already_attacked_this_round?: boolean
  anchor?: string
  use_key_connection?: boolean
  key_connection?: string | null
  mythos?: number
  new_key_connection?: string
  promote_to_key_connection?: boolean
  forbidden?: boolean
  target_kind?: 'phobia' | 'mania'
  target_id?: string
  luck?: number
  skill_value?: number
  months?: number
  habit_fear?: Array<{ creature: string; lost: number; cap: number }>
  creature?: string
  habit_cap?: number
  credit?: number
  outcome?: string
  era?: string
  cash?: number
  assets?: number
  social_security?: boolean
  target_band?: string
  op?: string
  entry_id?: string
  category?: string
  key_connection_entry_id?: string
  tome_id?: string
  title?: string
  language?: string
  san_loss?: string
  cmi?: number
  cmf?: number
  mythos_rating?: number
  study_weeks?: number
  spell_hints?: string[]
  tomes?: TomeProgress[]
  tome_study_active?: string | null
  spells?: string[]
  believer?: boolean
  read_difficulty?: string
  skip_read_check?: boolean
  language_value?: number
  abandon?: boolean
  spell_name?: string
  weeks?: number
  phobias?: Array<{ id: string; summary?: string }>
  manias?: Array<{ id: string; summary?: string }>
}

const STAT_LABEL: Record<string, string> = {
  STR: '力量',
  CON: '体质',
  SIZ: '体型',
  DEX: '敏捷',
  APP: '外貌',
  INT: '智力',
  POW: '意志',
  EDU: '教育',
  LUCK: '幸运',
}

export function statLabel(key: string): string {
  return STAT_LABEL[key] ?? key
}

export function formulaChoices(formula: string): string[] {
  const found: string[] = []
  for (const term of formula.split('+')) {
    const stat = term.split('*')[0] ?? ''
    if (!stat.includes('|')) continue
    for (const option of stat.split('|')) {
      if (!found.includes(option)) found.push(option)
    }
  }
  return found
}

export function formulaText(formula: string): string {
  return formula
    .split('+')
    .map((term) => {
      const [stat, mult] = term.split('*')
      const left = (stat ?? '').split('|').map((item) => statLabel(item)).join('或')
      return `${left}×${mult ?? '?'}`
    })
    .join(' + ')
}

/** 只按接口给出的公式和属性做额度显示，技能总值以提交结果为准。 */
export function occupationBudget(
  formula: string,
  stats: Record<string, number>,
  choice: string | null,
): number | null {
  let total = 0
  for (const term of formula.split('+')) {
    const [stat, multText] = term.split('*')
    const factor = Number(multText)
    if (!stat || !Number.isInteger(factor)) return null
    if (stat.includes('|')) {
      const options = stat.split('|')
      if (!choice || !options.includes(choice)) return null
      const value = stats[choice]
      if (!Number.isInteger(value)) return null
      total += value * factor
    } else {
      const value = stats[stat]
      if (!Number.isInteger(value)) return null
      total += value * factor
    }
  }
  return total
}

export function slotText(token: string): string {
  if (token.startsWith('social*')) return `社交技能 ${token.slice(7)} 项（取悦、话术、恐吓、说服）`
  if (token.startsWith('free*')) return `自选 ${token.slice(5)} 项`
  if (token.startsWith('one:')) return token.slice(4).split('|').map(pieceText).join(' 或 ')
  if (token.startsWith('pick')) {
    const [head, rest] = token.split(':')
    const count = head?.slice(4) ?? '?'
    return `任选 ${count}：${(rest ?? '').split('|').map(pieceText).join('、')}`
  }
  return pieceText(token)
}

function pieceText(token: string): string {
  if (token.includes('*') && !token.includes('~')) {
    const [name, count] = token.split('*')
    return `${name} ×${count}`
  }
  if (token.includes('~')) {
    const [name, spec] = token.split('~')
    return `${name}（${spec}）`
  }
  return token
}

export async function getHealth(): Promise<Health> {
  return request('/api/health')
}

export async function rollCharacteristics(luckRolls: 1 | 2): Promise<CharacteristicsResult> {
  return request('/api/rules/characteristics', { luck_rolls: luckRolls })
}

export async function deriveSheet(stats: Record<string, number>, age: number): Promise<DerivedSheet> {
  return request('/api/rules/derive', { ...stats, age })
}

export async function listOccupations(source?: string): Promise<Occupation[]> {
  const query = source ? `?source=${encodeURIComponent(source)}` : ''
  const body = await request<{ occupations: Occupation[] }>(`/api/rules/occupations${query}`)
  return body.occupations
}

export type WeaponRow = {
  id: string
  name: string
  skill: string
  damage: string
  impaling: boolean
  range_label: string
  attacks_per_round: number
  capacity: number | null
  malfunction: number | null
  firearm: boolean
  note: string
  price_1920s?: number | null
  price_modern?: number | null
  era?: string[]
  damage_bands?: string[]
  range_bands_yards?: number[]
}

export type FoeSummary = {
  id: string
  name: string
  hp: number
  armor: number
  attacks_per_round: number
  san_loss: string
  source: string
}

export type SpawnedFoe = {
  id: string
  name: string
  template: string
  hp: number
  max_hp: number
  dex: number
  con: number
  str: number
  pow: number
  fight: number
  dodge: number
  shoot: number
  damage: string
  build: number
  db: { dice: number; sides: number; flat: number }
  armor: number
  impaling: boolean
  auto: boolean
  attacks_per_round: number
  san_loss: string
  kp_note: string
  source: string
  firearm_damage_half?: boolean
}

export async function listWeapons(era?: string): Promise<WeaponRow[]> {
  const query = era ? `?era=${encodeURIComponent(era)}` : ''
  const body = await request<{ weapons: WeaponRow[] }>(`/api/rules/weapons${query}`)
  return body.weapons
}

export async function getWeapon(id: string): Promise<WeaponRow> {
  return request(`/api/rules/weapons/${encodeURIComponent(id)}`)
}

export async function listFoes(): Promise<FoeSummary[]> {
  const body = await request<{ foes: FoeSummary[] }>('/api/rules/foes')
  return body.foes
}

export async function spawnFoe(id: string): Promise<SpawnedFoe> {
  return request('/api/rules/foes/spawn', { id })
}

export async function combatOrder(combatants: Array<Record<string, unknown>>): Promise<string[]> {
  const body = await request<{ order: string[] }>('/api/rules/combat/order', { combatants })
  return body.order
}

export async function submitSkills(body: {
  occupation: string
  stats: Record<string, number>
  choice: string | null
  occupation_points: Record<string, number>
  interest_points: Record<string, number>
}): Promise<SkillSheet> {
  return request('/api/rules/skills', body)
}

export async function act(payload: ActPayload): Promise<GameEvent[]> {
  const response = await fetch('/api/game/act', {
    method: 'POST',
    headers: authHeaders({ 'Content-Type': 'application/json' }),
    body: JSON.stringify(payload),
  })
  if (!response.ok) throw new Error(await errorMessage(response))
  return parseSse(await response.text())
}

export type KnowledgeHit = {
  path: string
  source: string
  chapter: string
  title: string
  heading: string
  score: number
  excerpt: string
}

export type KnowledgeSearch = {
  ready: boolean
  error: string
  query: string
  files: number
  results: KnowledgeHit[]
}

export type KnowledgeAsk = KnowledgeSearch & {
  answer: string
  llm_used: boolean
  llm_note: string
}

export type ScenarioSummary = {
  id: string
  title: string
  era: string
  blurb: string
  tags: string[]
}

export type ScenarioDetail = ScenarioSummary & {
  body: string
}

export function listScenarios(): Promise<{ scenarios: ScenarioSummary[] }> {
  return request('/api/scenarios')
}

export function getScenario(id: string): Promise<ScenarioDetail> {
  return request(`/api/scenarios/${encodeURIComponent(id)}`)
}

export function searchKnowledge(query: string, source = 'all', limit = 5): Promise<KnowledgeSearch> {
  const params = new URLSearchParams({ q: query, source, limit: String(limit) })
  return request(`/api/knowledge/search?${params.toString()}`)
}

export type AdviseKind =
  | 'name'
  | 'backstory'
  | 'explain'
  | 'occupation_tips'
  | 'occupation_suggest'
  | 'polish'
  | 'scenario_suggest'

export type AdviseResult = {
  kind: string
  suggestion: string
  suggestions: string[]
  llm_used: boolean
  llm_note: string
  refs: { heading?: string; excerpt?: string; path?: string }[]
}

export function adviseCreate(body: {
  kind: AdviseKind
  llm?: boolean
  context?: Record<string, unknown>
  q?: string
  tone?: string
  era?: string
}): Promise<AdviseResult> {
  return request('/api/create/advise', { ...body, llm: body.llm ?? false })
}

export function askKnowledge(query: string, source = 'all', llm = false, limit = 5): Promise<KnowledgeAsk> {
  return request('/api/knowledge/ask', { q: query, source, llm, limit })
}

export type SessionSummary = {
  id: string
  name: string
  created_at: string
  updated_at: string
  scenario_id: string | null
  pending: boolean
  hp: number | null
  san: number | null
}

export type InvestigatorState = {
  id: string
  name: string
  age: number | null
  stats: Record<string, number>
  derived?: object
  skills?: object[]
  hp: number
  max_hp: number
  mp: number
  san: number
  bout_rounds?: number | null
  disarmed?: boolean
  prone?: boolean
  restrained?: boolean
  moved?: boolean
  disadvantaged?: boolean
  knocked_off?: boolean
  through_window?: boolean
  disadvantage_mode?: string
  underlying_insanity?: boolean
  treatment_blocked_next?: boolean
  treatment_care?: string | null
  san_day_start?: number
  san_lost_today?: number
  symptom_id?: string
  symptom_summary?: string
  phobias?: Array<{ id: string; summary?: string; latin?: string }>
  manias?: Array<{ id: string; summary?: string; latin?: string }>
  magazine?: number | null
  skill_marks?: string[]
  key_connection?: string | null
  key_connection_entry_id?: string | null
  background_anchor?: string | null
  background_entries?: Array<{ id: string; category: string; text: string; source?: string; locked?: boolean }>
  psycho_relation_broken?: boolean
  habit_fear?: Array<{ creature: string; lost: number; cap: number }>
  cash?: number
  assets?: number
  spending_level?: number
  living_standard?: string
  economy_hard_times?: boolean
  san_max?: number
  tomes?: TomeProgress[]
  tome_study_active?: string | null
  spells?: string[]
}

export type GameSession = {
  id: string
  name: string
  created_at: string
  updated_at: string
  scenario_id: string | null
  notes: string
  investigator: InvestigatorState
  log: Array<{ at: string; event: string; summary: string }>
  pending_roll: Record<string, unknown> | null
  combat_status?: Record<string, Record<string, unknown>>
  encounter?: {
    foes: SpawnedFoe[]
    notes?: string
    round?: number
    order?: string[]
    active_index?: number
    combatants?: Array<Record<string, unknown>>
  }
}

export function listSessions(): Promise<{ sessions: SessionSummary[] }> {
  return request('/api/sessions')
}

export function getSession(id: string): Promise<GameSession> {
  return request(`/api/sessions/${id}`)
}

export function createSession(body: {
  name?: string
  notes?: string
  scenario_id?: string | null
  investigator: Partial<InvestigatorState> & { hp: number; max_hp: number }
}): Promise<GameSession> {
  return request('/api/sessions', body)
}

export function updateSession(
  id: string,
  body: {
    name?: string
    notes?: string
    scenario_id?: string | null
    clear_pending?: boolean
    underlying_insanity?: boolean
    magazine?: number | null
    encounter?: {
      foes: SpawnedFoe[]
      notes?: string
      round?: number
      order?: string[]
      active_index?: number
      combatants?: Array<Record<string, unknown>>
    }
  },
): Promise<GameSession> {
  return request(`/api/sessions/${id}`, body, 'PUT')
}

export function cloneSession(id: string, scope: 'full' | 'investigator'): Promise<GameSession> {
  return request(`/api/sessions/${id}/clone`, { scope })
}

export async function deleteSession(id: string): Promise<void> {
  const response = await fetch(`/api/sessions/${id}`, { method: 'DELETE', headers: authHeaders() })
  if (!response.ok) throw new Error(await errorMessage(response))
}

/** 本机登录 token。键名固定为 coc-auth-token。 */
export const AUTH_TOKEN_KEY = 'coc-auth-token'

export type AuthUser = {
  id: string
  username: string
}

const authListeners = new Set<() => void>()

export function authToken(): string {
  try {
    return localStorage.getItem(AUTH_TOKEN_KEY) ?? ''
  } catch {
    return ''
  }
}

export function subscribeAuth(listener: () => void): () => void {
  authListeners.add(listener)
  return () => authListeners.delete(listener)
}

export function registerAccount(username: string, password: string): Promise<{ user: AuthUser }> {
  return request('/api/auth/register', { username, password })
}

export async function loginAccount(username: string, password: string): Promise<{ token: string; user: AuthUser }> {
  const body = await request<{ token: string; user: AuthUser }>('/api/auth/login', { username, password })
  localStorage.setItem(AUTH_TOKEN_KEY, body.token)
  authListeners.forEach((listener) => listener())
  return body
}

export function currentAccount(): Promise<{ user: AuthUser }> {
  return request('/api/auth/me')
}

export async function logoutAccount(): Promise<void> {
  const token = authToken()
  try {
    if (token) {
      const response = await fetch('/api/auth/logout', {
        method: 'POST',
        headers: { Authorization: `Bearer ${token}` },
      })
      if (!response.ok && response.status !== 401) throw new Error(await errorMessage(response))
    }
  } finally {
    localStorage.removeItem(AUTH_TOKEN_KEY)
    authListeners.forEach((listener) => listener())
  }
}

function authHeaders(extra?: HeadersInit): Headers {
  const headers = new Headers(extra)
  const token = authToken()
  if (token) headers.set('Authorization', `Bearer ${token}`)
  return headers
}

async function request<T>(path: string, body?: unknown, method?: string): Promise<T> {
  const verb = method ?? (body === undefined ? 'GET' : 'POST')
  const headers = authHeaders(body === undefined ? undefined : { 'Content-Type': 'application/json' })
  const response = await fetch(path, {
    method: verb,
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
  })
  if (!response.ok) throw new Error(await errorMessage(response))
  return response.json() as Promise<T>
}

async function errorMessage(response: Response): Promise<string> {
  try {
    const body = (await response.json()) as { detail?: unknown }
    if (typeof body.detail === 'string' && body.detail) return body.detail
    if (Array.isArray(body.detail)) {
      const text = body.detail
        .map((item) => {
          if (item && typeof item === 'object' && 'msg' in item) return String(item.msg)
          return ''
        })
        .filter(Boolean)
        .join('；')
      if (text) return text
    }
  } catch {
    /* 非 JSON 错误仍给出状态码 */
  }
  return `请求失败（${response.status}）`
}

export function parseSse(body: string): GameEvent[] {
  const events: GameEvent[] = []
  let event = ''
  let data = ''
  for (const line of body.split(/\r?\n/)) {
    if (line.startsWith('event:')) event = line.slice(6).trim()
    else if (line.startsWith('data:')) data = line.slice(5).trim()
    else if (line === '' && event && data) {
      events.push({ event, data: JSON.parse(data) as Record<string, unknown> })
      event = ''
      data = ''
    }
  }
  return events
}
