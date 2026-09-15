import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import {
  gameRollStream,
  gameTurnStream,
  getSession,
  type CharacterData,
  type CombatEvent,
  type GameStatus,
  type PendingRoll,
  type RollResult,
  type SanEvent,
  type Vitals,
} from '../api/client'
import Dice from '../components/Dice'
import StatBar from '../components/StatBar'
import { DEFAULT_CHARACTER, WELCOME_TEXT } from '../data/defaults'

type Message =
  | { id: number; role: 'kp'; content: string }
  | { id: number; role: 'player'; content: string }
  | { id: number; role: 'roll'; roll: RollResult }
  | { id: number; role: 'pending_roll'; pending: PendingRoll }
  | { id: number; role: 'san'; san: SanEvent }
  | { id: number; role: 'combat'; combat: CombatEvent }

/** 剥掉 KP 回复里的系统标记与残留标签行（与后端 parse_markers 对齐）。 */
const stripMarkers = (text: string) =>
  text
    .replace(/\[\[[^\]]*\]\]\s*/g, '')
    .replace(/\[\[[^\]]*$/, '')
    .replace(/^[ \t]*(?:系统指令|系统标记|系统提示|指令|标记)[ \t]*[:：]?[ \t]*$/gm, '')
    .replace(/\n{3,}/g, '\n\n')
    .trim()

const PLAYER_STATUS: Record<string, string> = { dead: '已倒下', dying: '濒死', unconscious: '昏迷' }

function checkTitle(skill: string, kind?: string) {
  if (kind === 'san') return '理智检定'
  if (kind === 'dodge') return '闪避检定'
  if (kind === 'flee') return '脱离检定'
  if (kind === 'first_aid') return '急救检定'
  return `${skill}检定`
}

/** COC7 八项属性的固定展示顺序（MySQL 的 JSON 列不保证键顺序）。 */
const ATTR_ORDER = ['力量', '体质', '体型', '敏捷', '外貌', '智力', '意志', '教育']

function CharacterCard({
  character,
  gameStatus,
}: {
  character: CharacterData
  gameStatus: GameStatus | null
}) {
  const insanity = gameStatus?.insanity
  const insane = Boolean(insanity && (insanity.remaining ?? 0) > 0)
  return (
    <div className="panel char-card">
      <div className="char-head">
        <div className="char-avatar">{character.name.charAt(0)}</div>
        <div>
          <div className="char-name title-serif">{character.name}</div>
          <div className="char-occupation">{character.occupation || '调查员'}</div>
        </div>
      </div>

      {insane && (
        <div className="char-insanity">
          <div className="char-insanity-title">
            临时疯狂 · 剩余 {insanity?.remaining}/{insanity?.total} 轮
          </div>
          <p className="char-insanity-symptom">{insanity?.symptom}</p>
        </div>
      )}
      {gameStatus?.indefinite_insanity && (
        <div className="char-insanity indefinite">不定性疯狂（需治疗）</div>
      )}
      {gameStatus?.dying && <div className="char-insanity dying">濒死 · 需要急救</div>}

      <div className="char-stats">
        <StatBar label="HP 生命" cur={character.hp} max={character.hp_max} tone="hp" />
        <StatBar label="SAN 理智" cur={character.san} max={character.san_max} tone="san" />
        <StatBar label="MP 魔法" cur={character.mp} max={character.mp_max} tone="mp" />
      </div>

      <div className="char-section">属性</div>
      <div className="attr-grid">
        {ATTR_ORDER.filter((name) => name in character.attrs).map((name) => (
          <div className="attr" key={name}>
            <span className="attr-name">{name}</span>
            <span className="attr-value">{character.attrs[name]}</span>
          </div>
        ))}
      </div>

      <div className="char-section">常用技能</div>
      <div className="skill-list">
        {Object.entries(character.skills)
          .sort((a, b) => Number(b[1]) - Number(a[1]))
          .map(([name, value]) => (
            <div className="skill-row" key={name}>
              <span className="skill-name">{name}</span>
              <span className="skill-value">{value}</span>
            </div>
          ))}
      </div>

      <p className="char-note">角色卡已存入档案库（MySQL）</p>
    </div>
  )
}

/** 理智事件卡：检定、损失、SAN 变化与疯狂判定。 */
function SanCard({ event }: { event: SanEvent }) {
  const extra = event.logs?.slice(1) ?? []
  return (
    <div className="msg msg-san rise">
      <div className="san-card">
        <div className="san-head">
          <span className="san-title">理智检定 · {event.spec}</span>
          <span className={`san-loss${event.loss > 0 ? ' bad' : ''}`}>-{event.loss} SAN</span>
          {event.bout?.success && (
            <span className="san-tag">
              临时疯狂 {event.bout.rounds} 轮
              {event.bout.symptom ? ` · ${event.bout.symptom}` : ''}
            </span>
          )}
          {event.daily?.indefinite && <span className="san-tag">不定性疯狂</span>}
        </div>
        <div className="san-nums">
          出目 <b>{event.roll}</b> / {event.target} · {event.degree} ／ SAN{' '}
          <b>{event.san_before}</b> → <b>{event.san_after}</b>
        </div>
        {extra.length > 0 && (
          <ul className="san-log">
            {extra.map((line, i) => (
              <li key={i}>{line}</li>
            ))}
          </ul>
        )}
      </div>
    </div>
  )
}

/** 战斗轮结算卡：敌人血条 + 本回合日志。 */
function CombatCard({ event }: { event: CombatEvent }) {
  const dyingRound = event.kind === 'dying' || event.player.status === 'dying'
  const title = dyingRound
    ? event.player.status === 'ok'
      ? '急救 · 伤势稳定'
      : '濒死结算'
    : `战斗 · 第 ${event.round} 轮`
  return (
    <div className="msg msg-combat rise">
      <div className="combat-card">
        <div className="combat-head">
          <span className="combat-title">{title}</span>
          {event.player.status !== 'ok' && (
            <span className="combat-tag">{PLAYER_STATUS[event.player.status] ?? event.player.status}</span>
          )}
          <span className="combat-hp">
            你 <b>{event.player.hp}</b>/{event.player.hp_max}
          </span>
        </div>
        {!dyingRound && event.enemies.length > 0 && (
          <div className="combat-enemies">
            {event.enemies.map((e) => {
              const pct =
                e.hp != null && e.hp_max
                  ? Math.max(0, Math.round((Math.max(0, e.hp) / e.hp_max) * 100))
                  : 0
              return (
                <div className="enemy-row" key={e.name}>
                  <span className="enemy-name">{e.name}</span>
                  <span className="enemy-bar">
                    <i
                      className={e.status === 'alive' ? '' : 'down'}
                      style={{ width: `${e.status === 'alive' ? pct : 0}%` }}
                    />
                  </span>
                  <span className="enemy-hp">
                    {Math.max(0, e.hp ?? 0)}/{e.hp_max ?? '?'}
                  </span>
                </div>
              )
            })}
          </div>
        )}
        <ul className="combat-log">
          {event.log.map((line, i) => (
            <li key={i}>{line}</li>
          ))}
        </ul>
      </div>
    </div>
  )
}

export default function Game() {
  const { sessionId } = useParams()
  const [messages, setMessages] = useState<Message[]>([])
  const [character, setCharacter] = useState<CharacterData>(DEFAULT_CHARACTER)
  const [gameStatus, setGameStatus] = useState<GameStatus | null>(null)
  const [meta, setMeta] = useState({ title: '迷雾中的灯塔', chapter: '' })
  const [input, setInput] = useState('')
  const [busy, setBusy] = useState(false)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [pendingRoll, setPendingRoll] = useState<PendingRoll | null>(null)
  // 本地新增消息的临时 id：用时间戳保证大于库里的自增 id，避免 key 冲突
  const nextId = useRef(Date.now())
  const scrollRef = useRef<HTMLDivElement>(null)

  // 载入存档：历史消息 + 角色卡
  useEffect(() => {
    if (!sessionId) return
    let alive = true
    setLoading(true)
    getSession(sessionId)
      .then((detail) => {
        if (!alive) return
        const pending = detail.game_status?.pending_roll
        const loaded: Message[] = detail.messages.map((m): Message => {
          if (m.role === 'roll' && m.roll) return { id: m.id, role: 'roll', roll: m.roll as RollResult }
          if (m.role === 'san' && m.roll) return { id: m.id, role: 'san', san: m.roll as SanEvent }
          if (m.role === 'combat' && m.roll)
            return { id: m.id, role: 'combat', combat: m.roll as CombatEvent }
          if (m.role === 'player') return { id: m.id, role: 'player', content: m.content }
          return { id: m.id, role: 'kp', content: m.content }
        })
        if (pending?.skill) {
          setPendingRoll(pending)
          loaded.push({ id: nextId.current++, role: 'pending_roll', pending })
        } else {
          setPendingRoll(null)
        }
        setMessages(loaded)
        if (detail.character) setCharacter(detail.character)
        if (detail.game_status?.status) setGameStatus(detail.game_status.status)
        setMeta({ title: detail.title, chapter: detail.chapter })
      })
      .catch((e: Error) => {
        if (alive) setError(`读取存档失败：${e.message}`)
      })
      .finally(() => {
        if (alive) setLoading(false)
      })
    return () => {
      alive = false
    }
  }, [sessionId])

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: 'smooth' })
  }, [messages, busy])

  const applyVitals = useCallback((v: Vitals) => {
    setCharacter((c) => ({
      ...c,
      hp: v.hp,
      hp_max: v.hp_max ?? c.hp_max,
      san: v.san,
      san_max: v.san_max ?? c.san_max,
      mp: v.mp,
      mp_max: v.mp_max ?? c.mp_max,
    }))
  }, [])

  const send = useCallback(async () => {
    const text = input.trim()
    if (!text || busy || !sessionId || pendingRoll) return
    setInput('')
    setBusy(true)

    const kpId = nextId.current++
    setMessages((m) => [
      ...m.filter((x) => x.role !== 'pending_roll'),
      { id: nextId.current++, role: 'player', content: text },
      { id: kpId, role: 'kp', content: '' },
    ])

    const insertBeforeKp = (list: Message[], card: Message): Message[] => {
      const idx = list.findIndex((x) => x.id === kpId)
      return idx < 0 ? [...list, card] : [...list.slice(0, idx), card, ...list.slice(idx)]
    }

    try {
      await gameTurnStream(text, sessionId, {
        onPendingRoll: (pending) => {
          setPendingRoll(pending)
          setMessages((m) => {
            if (m.some((x) => x.role === 'pending_roll')) {
              return m.map((x) => (x.role === 'pending_roll' ? { ...x, pending } : x))
            }
            return [...m, { id: nextId.current++, role: 'pending_roll', pending }]
          })
        },
        onRoll: (roll) =>
          setMessages((m) => insertBeforeKp(m, { id: nextId.current++, role: 'roll', roll })),
        onCombat: (combat) =>
          setMessages((m) => insertBeforeKp(m, { id: nextId.current++, role: 'combat', combat })),
        onSan: (san) =>
          setMessages((m) => insertBeforeKp(m, { id: nextId.current++, role: 'san', san })),
        onVitals: applyVitals,
        onStatus: (status) => setGameStatus(status),
        onDone: (payload) => {
          if (payload.awaiting_roll && payload.pending_roll) {
            setPendingRoll(payload.pending_roll)
            setMessages((m) => {
              const withKp = m.map((x) =>
                x.id === kpId && x.role === 'kp' && payload.kp_reply
                  ? { ...x, content: payload.kp_reply }
                  : x,
              )
              if (withKp.some((x) => x.role === 'pending_roll')) return withKp
              return [
                ...withKp,
                { id: nextId.current++, role: 'pending_roll', pending: payload.pending_roll as PendingRoll },
              ]
            })
            return
          }
          setMessages((m) =>
            m.map((x) =>
              x.id === kpId && x.role === 'kp' && payload.kp_reply
                ? { ...x, content: payload.kp_reply }
                : x,
            ),
          )
        },
        onDelta: (piece) =>
          setMessages((m) =>
            m.map((x) =>
              x.id === kpId && x.role === 'kp' ? { ...x, content: x.content + piece } : x,
            ),
          ),
        onError: (msg) =>
          setMessages((m) =>
            m.map((x) => (x.id === kpId && x.role === 'kp' ? { ...x, content: `（${msg}）` } : x)),
          ),
      })
    } catch (e) {
      const msg = (e as Error).message
      setMessages((m) =>
        m.map((x) =>
          x.id === kpId && x.role === 'kp'
            ? {
                ...x,
                content: msg.includes('不存在') || msg.includes('销毁')
                  ? `（这份档案已不存在：${msg}。请返回大厅重新开局。）`
                  : `（与守秘人的联系中断了：${msg}）`,
              }
            : x,
        ),
      )
      if (msg.includes('不存在') || msg.includes('销毁')) setError(msg)
    } finally {
      setBusy(false)
    }
  }, [input, busy, sessionId, pendingRoll, applyVitals])

  const confirmRoll = useCallback(async () => {
    if (!sessionId || busy || !pendingRoll) return
    setBusy(true)

    const kpId = nextId.current++
    setMessages((m) => [...m, { id: kpId, role: 'kp', content: '' }])

    const insertBeforeKp = (list: Message[], card: Message): Message[] => {
      const idx = list.findIndex((x) => x.id === kpId)
      return idx < 0 ? [...list, card] : [...list.slice(0, idx), card, ...list.slice(idx)]
    }

    try {
      await gameRollStream(sessionId, {
        onPendingRoll: (pending) => {
          setPendingRoll(pending)
          setMessages((m) => {
            const rest = m.filter((x) => x.role !== 'pending_roll')
            return [...rest, { id: nextId.current++, role: 'pending_roll', pending }]
          })
        },
        onRoll: (roll) => {
          setMessages((m) => {
            const withoutPending = m.filter((x) => x.role !== 'pending_roll')
            return insertBeforeKp(withoutPending, { id: nextId.current++, role: 'roll', roll })
          })
        },
        onCombat: (combat) =>
          setMessages((m) => insertBeforeKp(m, { id: nextId.current++, role: 'combat', combat })),
        onSan: (san) =>
          setMessages((m) => insertBeforeKp(m, { id: nextId.current++, role: 'san', san })),
        onVitals: applyVitals,
        onStatus: (status) => setGameStatus(status),
        onDone: (payload) => {
          if (payload.awaiting_roll && payload.pending_roll) {
            setPendingRoll(payload.pending_roll)
            setMessages((m) => {
              const withKp = m.map((x) =>
                x.id === kpId && x.role === 'kp'
                  ? payload.kp_reply
                    ? { ...x, content: payload.kp_reply }
                    : x
                  : x,
              )
              const cleaned = payload.kp_reply
                ? withKp
                : withKp.filter((x) => !(x.id === kpId && x.role === 'kp' && !x.content))
              if (cleaned.some((x) => x.role === 'pending_roll')) return cleaned
              return [
                ...cleaned,
                { id: nextId.current++, role: 'pending_roll', pending: payload.pending_roll as PendingRoll },
              ]
            })
            return
          }
          setPendingRoll(null)
          setMessages((m) => {
            const mapped = m
              .filter((x) => x.role !== 'pending_roll')
              .map((x) =>
                x.id === kpId && x.role === 'kp' && payload.kp_reply
                  ? { ...x, content: payload.kp_reply }
                  : x,
              )
            if (payload.kp_reply) return mapped
            return mapped.filter((x) => !(x.id === kpId && x.role === 'kp' && !x.content))
          })
        },
        onDelta: (piece) =>
          setMessages((m) =>
            m.map((x) =>
              x.id === kpId && x.role === 'kp' ? { ...x, content: x.content + piece } : x,
            ),
          ),
        onError: (msg) =>
          setMessages((m) =>
            m.map((x) => (x.id === kpId && x.role === 'kp' ? { ...x, content: `（${msg}）` } : x)),
          ),
      })
    } catch (e) {
      const msg = (e as Error).message
      setMessages((m) =>
        m.map((x) =>
          x.id === kpId && x.role === 'kp' ? { ...x, content: `（掷骰未能送达：${msg}）` } : x,
        ),
      )
    } finally {
      setBusy(false)
    }
  }, [sessionId, busy, pendingRoll, applyVitals])

  const onKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (pendingRoll) return
    if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
      e.preventDefault()
      void send()
    }
  }

  return (
    <div className="game">
      <header className="game-top">
        <Link className="back-link" to="/">
          ← 返回大厅
        </Link>
        <div>
          <h1 className="title-serif game-title">{meta.title}</h1>
          <p className="game-meta">{meta.chapter || '序章'}</p>
        </div>
        <span className="badge">
          <span className={`dot${error ? ' fail' : ' ok'}`} />
          {error ? '连接异常' : '守秘人在线'}
        </span>
      </header>

      <div className="game-body">
        <main className="game-main">
          <div className="chat" ref={scrollRef}>
            {loading && <p className="lobby-hint">正在翻开泛黄的档案……</p>}
            {!loading && messages.length === 0 && (
              <div className="msg msg-kp rise">
                <div className="kp-tag">KP</div>
                <div className="bubble">{WELCOME_TEXT}</div>
              </div>
            )}
            {messages.map((m) => {
              if (m.role === 'roll') {
                return (
                  <div key={m.id} className="msg msg-roll rise">
                    <div className="roll-card">
                      <Dice value={m.roll.roll} />
                      <div>
                        <div className="roll-head">
                          <span className="roll-title">{checkTitle(m.roll.skill_name, m.roll.kind)}</span>
                          <span className={`roll-degree ${m.roll.success ? 'win' : 'lose'}`}>
                            {m.roll.degree}
                          </span>
                        </div>
                        <div className="roll-nums">
                          出目 <b>{m.roll.roll}</b> ／ 目标 <b>{m.roll.target}</b>
                        </div>
                      </div>
                    </div>
                  </div>
                )
              }
              if (m.role === 'pending_roll') {
                return (
                  <div key={m.id} className="msg msg-roll rise">
                    <div className="roll-card pending">
                      <Dice pending />
                      <div>
                        <div className="roll-head">
                          <span className="roll-title">{checkTitle(m.pending.skill, m.pending.kind)}</span>
                        </div>
                        <div className="roll-nums">
                          目标 <b>{m.pending.target}</b> ／ 骰子尚未落下
                        </div>
                        <div className="roll-actions">
                          <button
                            className="btn btn-primary"
                            onClick={() => void confirmRoll()}
                            disabled={busy}
                          >
                            {busy ? '掷骰中…' : '掷骰 1D100'}
                          </button>
                        </div>
                      </div>
                    </div>
                  </div>
                )
              }
              if (m.role === 'san') return <SanCard key={m.id} event={m.san} />
              if (m.role === 'combat') return <CombatCard key={m.id} event={m.combat} />
              if (m.role === 'player') {
                return (
                  <div key={m.id} className="msg msg-player rise">
                    <div className="player-bubble">{m.content}</div>
                  </div>
                )
              }
              const text = stripMarkers(m.content)
              return (
                <div key={m.id} className="msg msg-kp rise">
                  <div className="kp-tag">KP</div>
                  <div className="bubble">
                    {text || (busy ? <span className="dots">KP 正在落笔…</span> : '')}
                  </div>
                </div>
              )
            })}
          </div>

          <footer className="composer">
            <textarea
              className="textarea"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={onKeyDown}
              disabled={Boolean(pendingRoll) || busy}
              placeholder={
                pendingRoll
                  ? `请先进行「${pendingRoll.skill}」检定（目标 ${pendingRoll.target}）`
                  : gameStatus?.insanity && (gameStatus.insanity.remaining ?? 0) > 0
                    ? '你正处于临时疯狂……只能做出本能反应（逃跑 / 攻击 / 嘶吼）'
                    : gameStatus?.dying
                      ? '你濒死了……尝试急救，或听天由命'
                      : '描述你的行动……（试试：侦查房门、聆听走廊的动静、开枪）'
              }
            />
            {pendingRoll ? (
              <button
                className="btn btn-primary"
                onClick={() => void confirmRoll()}
                disabled={busy}
              >
                {busy ? '掷骰中…' : '掷骰'}
              </button>
            ) : (
              <button
                className="btn btn-primary"
                onClick={() => void send()}
                disabled={busy || !input.trim()}
              >
                行动
              </button>
            )}
          </footer>
        </main>

        <aside className="game-side">
          <CharacterCard character={character} gameStatus={gameStatus} />
        </aside>
      </div>
    </div>
  )
}
