export interface RollResult {
  roll: number
  target: number
  degree: string
  success: boolean
  skill: number
  skill_name: string
  kind?: string
}

/** 理智事件（SAN 检定 + 疯狂判定），对应后端 sanity.evaluate_sanity_event 的结果。 */
export interface SanEvent {
  roll: number
  target: number
  success: boolean
  degree: string
  spec: string
  loss_expr: string
  loss: number
  san_before: number
  san_after: number
  bout_trigger: boolean
  bout?: { roll: number; target: number; success: boolean; rounds: number; symptom?: string }
  daily?: { limit: number; before: number; after: number; indefinite: boolean }
  logs: string[]
}

/** 战斗事件（一个战斗轮结算），对应后端 combat 节点的 combat_event。 */
export interface CombatEvent {
  round: number
  kind?: string
  player_attack: Record<string, unknown> | null
  enemy_attacks: Record<string, unknown>[]
  enemies: { name: string; hp: number | null; hp_max: number | null; status: string }[]
  player: { hp: number | null; hp_max: number | null; status: string }
  initiative?: { name: string; initiative: number; is_player: boolean }[]
  log: string[]
}

/** 持久化游戏状态（战斗 / 临时疯狂等）。 */
export interface GameStatus {
  dying?: boolean
  dead?: boolean
  unconscious?: boolean
  escaped?: boolean
  indefinite_insanity?: boolean
  insanity?: {
    kind?: string
    remaining?: number
    total?: number
    symptom?: string
  } | null
  insanity_just_ended?: boolean
}

/** 回合更新后的数值快照（用于右侧角色卡即时刷新）。 */
export interface Vitals {
  hp: number
  hp_max: number | null
  san: number
  san_max: number | null
  mp: number
  mp_max: number | null
}

/** 等待玩家点击掷骰（尚无出目）。 */
export interface PendingRoll {
  skill: string
  target: number
  action: string
  kind?: string
  weapon?: string
  foe?: string
  spec?: string
}

export interface TurnResult {
  session_id: string
  kp_reply: string
  needs_roll: boolean
  awaiting_roll?: boolean
  pending_roll?: PendingRoll | null
  roll: RollResult | null
  combat_event?: CombatEvent | null
  san_event?: SanEvent | null
  vitals?: Vitals | null
  status?: GameStatus | null
}

export interface HealthInfo {
  status: string
  version: string
  llm_provider: string
  llm_ready: boolean
  mysql_ready: boolean
  chroma_ready: boolean
  rulebook_ready?: boolean
}

export interface CharacterData {
  id?: number
  name: string
  occupation: string
  age?: number
  player?: string
  gender?: string
  residence?: string
  birthplace?: string
  era?: string
  education_org?: string
  notes?: string
  attrs: Record<string, number>
  skills: Record<string, number>
  skill_alloc?: Record<string, Record<string, number>>
  hp: number
  hp_max: number
  san: number
  san_max: number
  mp: number
  mp_max: number
  background?: Record<string, string>
  weapons?: unknown[]
  equipment?: string
  assets?: string
  growth?: string
  companions?: string
  avatar?: string
  origin?: string
  warnings?: string[]
}

export interface ChatMessage {
  id: number
  role: 'kp' | 'player' | 'roll' | 'san' | 'combat'
  content: string
  /** roll 角色下是检定结果；san / combat 角色下是对应事件包。 */
  roll: RollResult | SanEvent | CombatEvent | null
  created_at?: string | null
}

export interface SessionSummary {
  id: string
  title: string
  scenario: string
  chapter: string
  status: string
  created_at: string | null
  updated_at: string | null
  character: CharacterData | null
}

export interface SessionDetail extends SessionSummary {
  messages: ChatMessage[]
  game_status?: {
    combat?: Record<string, unknown>
    status?: GameStatus
    daily_san_loss?: number
    pending_roll?: PendingRoll | null
  }
}

const BASE = '/api'

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { 'Content-Type': 'application/json' },
    ...init,
  })
  if (!res.ok) {
    let detail = `HTTP ${res.status}`
    try {
      const body = (await res.json()) as { detail?: string }
      if (body?.detail) detail = body.detail
    } catch {
      /* 响应不是 JSON 时用状态码兜底 */
    }
    throw new Error(detail)
  }
  return res.json() as Promise<T>
}

/** 后端依赖自检。 */
export const health = () => request<HealthInfo>('/health')

export interface Scenario {
  id: string
  title: string
  author: string
  era: string
  summary: string
  intro: string
  players: string
  duration: string
  difficulty: string
  tags: string[]
  chunks: number
}

/** 列表视图（不含开场引子等长文本）。 */
export type ScenarioBrief = Omit<Scenario, 'intro'>

/** 调查档案列表。 */
export const listSessions = () => request<{ items: SessionSummary[] }>('/sessions')

/** 预置剧本列表。 */
export const listScenarios = () => request<{ items: ScenarioBrief[] }>('/scenarios')

/** 剧本详情（后端只返回玩家可见内容，KP 专属资料不会下发）。 */
export const getScenario = (id: string) => request<Scenario>(`/scenarios/${id}`)

/** 新建一局。优先传 character_id（从建卡库克隆局内副本）；否则可传整张角色卡。 */
export const createSession = (payload: {
  title: string
  scenario?: string
  chapter?: string
  scenario_id?: string
  character_id?: number
  character?: CharacterData
}) =>
  request<{ session: SessionSummary }>('/sessions', {
    method: 'POST',
    body: JSON.stringify(payload),
  })

/** 存档详情（含历史消息与角色卡）。 */
export const getSession = (id: string) => request<SessionDetail>(`/sessions/${id}`)

/** 删除存档。 */
export const deleteSession = (id: string) =>
  request<{ ok: boolean }>(`/sessions/${id}`, { method: 'DELETE' })

/** 跑一轮（非流式）：玩家行动 → KP 回复。上下文由后端从库里读取。 */
export function gameTurn(action: string, sessionId?: string): Promise<TurnResult> {
  return request<TurnResult>('/game/turn', {
    method: 'POST',
    body: JSON.stringify({ session_id: sessionId, action }),
  })
}

/** SSE 流式回合的事件回调。 */
export interface TurnStreamHandlers {
  onStart?: (sessionId: string) => void
  onPendingRoll?: (pending: PendingRoll) => void
  onRoll?: (roll: RollResult) => void
  onCombat?: (event: CombatEvent) => void
  onSan?: (event: SanEvent) => void
  onVitals?: (vitals: Vitals) => void
  onStatus?: (status: GameStatus) => void
  onDelta?: (text: string) => void
  onDone?: (payload: {
    session_id: string
    kp_reply: string
    awaiting_roll?: boolean
    pending_roll?: PendingRoll | null
  }) => void
  onError?: (message: string) => void
}

interface StreamPayload {
  session_id?: string
  kp_reply?: string
  text?: string
  roll?: RollResult
  pending_roll?: PendingRoll
  awaiting_roll?: boolean
  combat?: CombatEvent
  san?: SanEvent
  vitals?: Vitals
  status?: GameStatus
  message?: string
}

async function consumeSse(path: string, body: unknown, handlers: TurnStreamHandlers): Promise<void> {
  const res = await fetch(`${BASE}${path}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  if (!res.ok || !res.body) {
    let detail = `HTTP ${res.status}`
    try {
      const parsed = (await res.json()) as { detail?: string }
      if (parsed?.detail) detail = parsed.detail
    } catch {
      /* ignore */
    }
    throw new Error(detail)
  }

  const dispatch = (event: string, raw: string) => {
    let payload: StreamPayload
    try {
      payload = JSON.parse(raw) as StreamPayload
    } catch {
      return
    }
    switch (event) {
      case 'start':
        if (payload.session_id) handlers.onStart?.(payload.session_id)
        break
      case 'pending_roll':
        if (payload.pending_roll) handlers.onPendingRoll?.(payload.pending_roll)
        break
      case 'roll':
        if (payload.roll) handlers.onRoll?.(payload.roll)
        break
      case 'combat':
        if (payload.combat) handlers.onCombat?.(payload.combat)
        break
      case 'san':
        if (payload.san) handlers.onSan?.(payload.san)
        break
      case 'vitals':
        if (payload.vitals) handlers.onVitals?.(payload.vitals)
        break
      case 'status':
        if (payload.status) handlers.onStatus?.(payload.status)
        break
      case 'delta':
        if (payload.text) handlers.onDelta?.(payload.text)
        break
      case 'done':
        handlers.onDone?.({
          session_id: payload.session_id ?? '',
          kp_reply: payload.kp_reply ?? '',
          awaiting_roll: payload.awaiting_roll,
          pending_roll: payload.pending_roll,
        })
        break
      case 'error':
        handlers.onError?.(payload.message ?? '未知错误')
        break
    }
  }

  const reader = res.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''

  for (;;) {
    const { done, value } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })

    const blocks = buffer.split('\n\n')
    buffer = blocks.pop() ?? ''
    for (const block of blocks) {
      let event = 'message'
      let data = ''
      for (const line of block.split('\n')) {
        if (line.startsWith('event:')) event = line.slice(6).trim()
        else if (line.startsWith('data:')) data += line.slice(5).trim()
      }
      if (data) dispatch(event, data)
    }
  }
}

/**
 * 跑一轮（SSE 流式）：KP 旁白逐字回调。
 * 用 fetch + ReadableStream 手写解析——EventSource 不支持 POST。
 */
export function gameTurnStream(
  action: string,
  sessionId: string | undefined,
  handlers: TurnStreamHandlers,
): Promise<void> {
  return consumeSse('/game/turn/stream', { session_id: sessionId, action }, handlers)
}

/** 玩家点击掷骰（SSE）：出目 + KP 依据结果叙事。 */
export function gameRollStream(sessionId: string, handlers: TurnStreamHandlers): Promise<void> {
  return consumeSse('/game/roll/stream', { session_id: sessionId }, handlers)
}

// ═══════════ 角色创建 ═══════════

export interface Occupation {
  id: string
  name: string
  points: { fixed: [string, number][]; choice: (string | number)[][] }
  credit: [number, number]
  skills: string[]
}

export interface AgeSpec {
  deduct?: { total: number; from: string[] }
  reduce?: { total: number; from: string }
  edu_checks?: number
  luck_reroll?: boolean
  error?: string
}

export interface DerivedValues {
  hp: number
  hp_max: number
  hp_major: number
  mp: number
  mp_max: number
  san: number
  san_max: number
  mov: number
  db: string
  build: number
  halves: Record<string, { half: number; fifth: number }>
}

export interface CreationMeta {
  attr_order: string[]
  luck_key: string
  attr_formula: Record<string, string>
  point_total: number
  point_min: number
  point_max: number
  quick_values: number[]
  skill_keys: string[]
  skill_bases: Record<
    string,
    { kind: 'fixed'; value: number } | { kind: 'attr'; attr: string; div: number }
  >
  background_fields: string[]
  info_fields: string[]
  occupations: Occupation[]
  skill_max: number
  credit_skill: string
  mythos_skill: string
  age_table_note: string
  services: {
    vision_ready: boolean
    vision_provider: string
    imagegen: { available: boolean; provider: string; model: string }
    avatar_max_mb: number
  }
}

export interface GenerationResult {
  attrs: Record<string, number>
  logs: string[]
  method: string
  spec: AgeSpec
}

export interface AgeAdjustResult {
  attrs: Record<string, number>
  logs: string[]
  spec: AgeSpec
  derived: DerivedValues
}

export interface AgentReply {
  reply: string
  draft?: CharacterData | null
  logs?: string[]
  tool?: string
}

export interface SkillAllocation {
  skills: Record<string, number>
  alloc: Record<string, Record<string, number>>
  logs: string[]
}

export interface RuleHit {
  source: string
  section: string
  text: string
  score: number
}

/** 建卡页静态元数据（技能表 / 职业模板 / 服务可用性）。 */
export const getCreationMeta = () => request<CreationMeta>('/creation/meta')

/** 生成属性（roll / points / quick / random）。 */
export const generateAttributes = (method: string, age: number) =>
  request<GenerationResult>('/creation/generate', {
    method: 'POST',
    body: JSON.stringify({ method, age }),
  })

/** 应用年龄调整（减值 + 教育成长检定 + 幸运重掷）。 */
export const ageAdjust = (attrs: Record<string, number>, age: number) =>
  request<AgeAdjustResult>('/creation/age-adjust', {
    method: 'POST',
    body: JSON.stringify({ attrs, age }),
  })

/** 单属性重掷。 */
export const rollOneAttr = (attr: string) =>
  request<{ attr: string; value: number; log: string }>('/creation/roll-one', {
    method: 'POST',
    body: JSON.stringify({ attr }),
  })

/** 推导派生值（HP/MP/SAN/MOV/DB/Build）。 */
export const deriveValues = (attrs: Record<string, number>, age: number) =>
  request<{ derived: DerivedValues }>('/creation/derive', {
    method: 'POST',
    body: JSON.stringify({ attrs, age }),
  })

/** 按职业公式自动分配技能点。 */
export const allocateSkills = (payload: {
  attrs: Record<string, number>
  occupation?: string | Occupation | null
  priorities?: string[]
  cap?: number
}) =>
  request<SkillAllocation>('/creation/allocate-skills', {
    method: 'POST',
    body: JSON.stringify(payload),
  })

/** 创建智能体对话（问答 / 随机 / 按描述生成）。 */
export const creationAgent = (
  messages: { role: string; content: string }[],
  draft?: CharacterData | null,
) =>
  request<AgentReply>('/creation/agent', {
    method: 'POST',
    body: JSON.stringify({ messages, draft: draft ?? null }),
  })

/** 规则速查（自写规则摘要的检索接口）。 */
export const searchRules = (q: string, topK = 4) =>
  request<{ items: RuleHit[] }>(`/creation/rules/search?q=${encodeURIComponent(q)}&top_k=${topK}`)

/** 通用表单上传（头像 / 照片）。 */
async function uploadForm<T>(path: string, file: File): Promise<T> {
  const form = new FormData()
  form.append('file', file)
  const res = await fetch(`${BASE}${path}`, { method: 'POST', body: form })
  if (!res.ok) {
    let detail = `HTTP ${res.status}`
    try {
      const body = (await res.json()) as { detail?: string }
      if (body?.detail) detail = body.detail
    } catch {
      /* 非 JSON 响应 */
    }
    throw new Error(detail)
  }
  return res.json() as Promise<T>
}

/** 上传头像（服务端格式校验 + 视觉模型内容审核）。 */
export const uploadAvatar = (file: File) =>
  uploadForm<{ avatar: string; url: string; moderation: { status: string; reason: string } }>(
    '/creation/avatar',
    file,
  )

/** AI 生成头像（未配置 Key 时返回 status=not_configured）。 */
export const generateAvatar = (prompt: string) =>
  request<{
    status: string
    avatar?: string
    url?: string
    provider?: string
    message?: string
    moderation?: { status: string; reason: string }
  }>('/creation/avatar/generate', {
    method: 'POST',
    body: JSON.stringify({ prompt }),
  })

/** 角色卡照片识别（未配置视觉模型时返回 status=not_configured）。 */
export const parseCharacterPhoto = (file: File) =>
  uploadForm<{
    status: string
    draft?: CharacterData
    warnings?: string[]
    message?: string
    raw_text?: string
  }>('/creation/parse-photo', file)

// ── 角色卡 CRUD ──
export const listCharacters = () => request<{ items: CharacterData[] }>('/characters')

export const createCharacter = (payload: Record<string, unknown>) =>
  request<{ character: CharacterData }>('/characters', {
    method: 'POST',
    body: JSON.stringify(payload),
  })

export const updateCharacter = (id: number, payload: Record<string, unknown>) =>
  request<{ character: CharacterData }>(`/characters/${id}`, {
    method: 'PUT',
    body: JSON.stringify(payload),
  })

export const getCharacter = (id: number) =>
  request<{ character: CharacterData }>(`/characters/${id}`)

export const deleteCharacter = (id: number) =>
  request<{ ok: boolean }>(`/characters/${id}`, { method: 'DELETE' })
