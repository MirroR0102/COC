export interface RollResult {
  roll: number
  target: number
  degree: string
  success: boolean
  skill: number
  skill_name: string
}

export interface TurnResult {
  session_id: string
  kp_reply: string
  needs_roll: boolean
  roll: RollResult | null
}

export interface HealthInfo {
  status: string
  version: string
  llm_provider: string
  llm_ready: boolean
  mysql_ready: boolean
  chroma_ready: boolean
}

export interface CharacterData {
  id?: number
  name: string
  occupation: string
  age?: number
  attrs: Record<string, number>
  skills: Record<string, number>
  hp: number
  hp_max: number
  san: number
  san_max: number
  mp: number
  mp_max: number
}

export interface ChatMessage {
  id: number
  role: 'kp' | 'player' | 'roll'
  content: string
  roll: RollResult | null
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

/** 新建一局（含角色卡）。 */
export const createSession = (payload: {
  title: string
  scenario?: string
  chapter?: string
  scenario_id?: string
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
  onRoll?: (roll: RollResult) => void
  onDelta?: (text: string) => void
  onDone?: (payload: { session_id: string; kp_reply: string }) => void
  onError?: (message: string) => void
}

interface StreamPayload {
  session_id?: string
  kp_reply?: string
  text?: string
  roll?: RollResult
  message?: string
}

/**
 * 跑一轮（SSE 流式）：KP 旁白逐字回调。
 * 用 fetch + ReadableStream 手写解析——EventSource 不支持 POST。
 */
export async function gameTurnStream(
  action: string,
  sessionId: string | undefined,
  handlers: TurnStreamHandlers,
): Promise<void> {
  const res = await fetch(`${BASE}/game/turn/stream`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ session_id: sessionId, action }),
  })
  if (!res.ok || !res.body) throw new Error(`HTTP ${res.status}`)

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
      case 'roll':
        if (payload.roll) handlers.onRoll?.(payload.roll)
        break
      case 'delta':
        if (payload.text) handlers.onDelta?.(payload.text)
        break
      case 'done':
        handlers.onDone?.({
          session_id: payload.session_id ?? '',
          kp_reply: payload.kp_reply ?? '',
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

    // SSE 以空行分隔事件块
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
