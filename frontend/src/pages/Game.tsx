import { useCallback, useEffect, useRef, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { gameTurnStream, getSession, type CharacterData, type RollResult } from '../api/client'
import Dice from '../components/Dice'
import StatBar from '../components/StatBar'
import { DEFAULT_CHARACTER, WELCOME_TEXT } from '../data/defaults'

interface Message {
  id: number
  role: 'kp' | 'player' | 'roll'
  content: string
  roll?: RollResult
}

/** COC7 八项属性的固定展示顺序（MySQL 的 JSON 列不保证键顺序）。 */
const ATTR_ORDER = ['力量', '体质', '体型', '敏捷', '外貌', '智力', '意志', '教育']

function CharacterCard({ character }: { character: CharacterData }) {
  return (
    <div className="panel char-card">
      <div className="char-head">
        <div className="char-avatar">{character.name.charAt(0)}</div>
        <div>
          <div className="char-name title-serif">{character.name}</div>
          <div className="char-occupation">{character.occupation || '调查员'}</div>
        </div>
      </div>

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

export default function Game() {
  const { sessionId } = useParams()
  const [messages, setMessages] = useState<Message[]>([])
  const [character, setCharacter] = useState<CharacterData>(DEFAULT_CHARACTER)
  const [meta, setMeta] = useState({ title: '迷雾中的灯塔', chapter: '' })
  const [input, setInput] = useState('')
  const [busy, setBusy] = useState(false)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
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
        setMessages(
          detail.messages.map((m) => ({
            id: m.id,
            role: m.role,
            content: m.content,
            roll: m.roll ?? undefined,
          })),
        )
        if (detail.character) setCharacter(detail.character)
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

  const send = useCallback(async () => {
    const text = input.trim()
    if (!text || busy || !sessionId) return
    setInput('')
    setBusy(true)

    // 先插入玩家行动 + 一条空的 KP 气泡，随后由流式增量填充
    const kpId = nextId.current++
    setMessages((m) => [
      ...m,
      { id: nextId.current++, role: 'player', content: text },
      { id: kpId, role: 'kp', content: '' },
    ])

    try {
      await gameTurnStream(text, sessionId, {
        onRoll: (roll) =>
          setMessages((m) => {
            const rollMsg: Message = { id: nextId.current++, role: 'roll', content: '', roll }
            const idx = m.findIndex((x) => x.id === kpId)
            // 检定卡要插在 KP 气泡之前
            return idx < 0
              ? [...m, rollMsg]
              : [...m.slice(0, idx), rollMsg, ...m.slice(idx)]
          }),
        onDelta: (piece) =>
          setMessages((m) =>
            m.map((x) => (x.id === kpId ? { ...x, content: x.content + piece } : x)),
          ),
        onError: (msg) =>
          setMessages((m) => m.map((x) => (x.id === kpId ? { ...x, content: `（${msg}）` } : x))),
      })
    } catch (e) {
      setMessages((m) =>
        m.map((x) =>
          x.id === kpId
            ? { ...x, content: `（与守秘人的联系中断了：${(e as Error).message}）` }
            : x,
        ),
      )
    } finally {
      setBusy(false)
    }
  }, [input, busy, sessionId])

  const onKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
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
              if (m.role === 'roll' && m.roll) {
                return (
                  <div key={m.id} className="msg msg-roll rise">
                    <div className="roll-card">
                      <Dice value={m.roll.roll} />
                      <div>
                        <div className="roll-head">
                          <span className="roll-title">{m.roll.skill_name}检定</span>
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
              if (m.role === 'player') {
                return (
                  <div key={m.id} className="msg msg-player rise">
                    <div className="player-bubble">{m.content}</div>
                  </div>
                )
              }
              return (
                <div key={m.id} className="msg msg-kp rise">
                  <div className="kp-tag">KP</div>
                  <div className="bubble">
                    {m.content || <span className="dots">KP 正在落笔…</span>}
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
              placeholder="描述你的行动……（试试：侦查房门、聆听走廊的动静、开枪）"
            />
            <button
              className="btn btn-primary"
              onClick={() => void send()}
              disabled={busy || !input.trim()}
            >
              行动
            </button>
          </footer>
        </main>

        <aside className="game-side">
          <CharacterCard character={character} />
        </aside>
      </div>
    </div>
  )
}
