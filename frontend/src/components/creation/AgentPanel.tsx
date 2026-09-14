import { useRef, useState } from 'react'
import {
  creationAgent,
  parseCharacterPhoto,
  type CharacterData,
  type CreationMeta,
} from '../../api/client'
import { draftFromCharacter, type Draft } from './types'

interface Props {
  meta: CreationMeta
  draft: Draft
  onApply: (partial: Partial<Draft>) => void
}

interface Msg {
  role: 'user' | 'assistant'
  content: string
}

const CHIPS = ['帮我随机生成一位调查员', '建卡的属性是怎么生成的？', '我想演一个 1920 年代的落魄记者']

export default function AgentPanel({ meta, draft, onApply }: Props) {
  const [msgs, setMsgs] = useState<Msg[]>([
    {
      role: 'assistant',
      content:
        '你好，我是调查员创建助手。\n可以直接描述想要的角色、让我随机生成、问我建卡规则，或者上传手写角色卡照片自动填表。',
    },
  ])
  const [input, setInput] = useState('')
  const [busy, setBusy] = useState(false)
  const [pending, setPending] = useState<CharacterData | null>(null)
  const [pendingNotes, setPendingNotes] = useState<string[]>([])
  const photoRef = useRef<HTMLInputElement>(null)
  const listRef = useRef<HTMLDivElement>(null)

  const scrollDown = () =>
    requestAnimationFrame(() => listRef.current?.scrollTo({ top: listRef.current.scrollHeight }))

  const push = (m: Msg) => {
    setMsgs((prev) => [...prev, m])
    scrollDown()
  }

  const send = async (text?: string) => {
    const content = (text ?? input).trim()
    if (!content || busy) return
    setInput('')
    push({ role: 'user', content })
    setBusy(true)
    try {
      const history = [...msgs, { role: 'user', content }].map((m) => ({
        role: m.role,
        content: m.content,
      }))
      const payload = {
        name: draft.name,
        occupation: draft.occupation,
        age: draft.age,
        gender: draft.gender,
        attrs: draft.attrs,
        skills: draft.skills,
      } as unknown as CharacterData
      const r = await creationAgent(history, payload)
      push({ role: 'assistant', content: r.reply || '（没有返回内容）' })
      if (r.draft) {
        setPending(r.draft)
        setPendingNotes(r.logs ?? [])
      }
    } catch (e) {
      push({ role: 'assistant', content: `（请求失败：${(e as Error).message}）` })
    } finally {
      setBusy(false)
    }
  }

  const onPhoto = async (file: File | undefined) => {
    if (!file || busy) return
    setBusy(true)
    push({ role: 'user', content: `（上传了角色卡照片：${file.name}）` })
    try {
      const r = await parseCharacterPhoto(file)
      if (r.status === 'ok' && r.draft) {
        const note = r.warnings && r.warnings.length > 0 ? `\n提醒：${r.warnings.slice(0, 4).join('；')}` : ''
        push({ role: 'assistant', content: `照片识别完成，已生成初稿。${note}` })
        setPending(r.draft)
        setPendingNotes(r.warnings ?? [])
      } else if (r.status === 'not_configured') {
        push({ role: 'assistant', content: r.message ?? '视觉识别服务未配置。' })
      } else {
        push({ role: 'assistant', content: r.message ?? '识别失败，请换一张更清晰的照片再试。' })
      }
    } catch (e) {
      push({ role: 'assistant', content: `（照片识别请求失败：${(e as Error).message}）` })
    } finally {
      setBusy(false)
      if (photoRef.current) photoRef.current.value = ''
    }
  }

  const apply = () => {
    if (!pending) return
    onApply(draftFromCharacter(pending))
    push({ role: 'assistant', content: `已将《${pending.name}》的初稿填入左侧表单，可直接微调。` })
    setPending(null)
    setPendingNotes([])
  }

  return (
    <div className="panel agent-panel">
      <div className="agent-head">
        <span className="t">创建助手</span>
        <span className="sec-hint">数值由规则引擎生成</span>
        <span className="badge" style={{ marginLeft: 'auto' }}>
          <span className={`dot${meta.services.vision_ready ? ' ok' : ''}`} />
          照片读卡{meta.services.vision_ready ? '可用' : '未配置'}
        </span>
      </div>

      <div className="agent-msgs" ref={listRef}>
        {msgs.map((m, i) => (
          <div className={`agent-msg ${m.role === 'user' ? 'agent-user' : 'agent-ai'}`} key={i}>
            {m.content}
          </div>
        ))}
        {busy && (
          <div className="agent-msg agent-ai">
            <span className="agent-busy">
              正在思考<i>·</i><i>·</i><i>·</i>
            </span>
          </div>
        )}
      </div>

      {pending && (
        <div className="agent-draft-card">
          <div className="row">
            <b style={{ fontFamily: 'var(--serif)', fontSize: 14 }}>{pending.name}</b>
            <span className="sec-hint">
              {pending.occupation || '职业未定'} · {pending.age ?? '?'} 岁
            </span>
          </div>
          <div className="row">
            <span className="sec-hint">属性：</span>
            <span className="sec-hint">
              {Object.entries(pending.attrs ?? {})
                .slice(0, 9)
                .map(([k, v]) => `${k} ${v}`)
                .join(' / ')}
            </span>
          </div>
          {pendingNotes.length > 0 && (
            <div className="warn-text" style={{ fontSize: 11.5 }}>
              {pendingNotes.slice(0, 3).join('；')}
            </div>
          )}
          <div className="row">
            <button className="btn btn-sm" onClick={apply}>应用这份初稿</button>
            <button
              className="chip-btn"
              onClick={() => {
                setPending(null)
                setPendingNotes([])
              }}
            >
              忽略
            </button>
          </div>
        </div>
      )}

      <div className="agent-actions">
        {CHIPS.map((c) => (
          <button key={c} className="chip-btn" onClick={() => void send(c)} disabled={busy}>
            {c}
          </button>
        ))}
      </div>

      <div className="agent-input-row">
        <button
          className="chip-btn"
          style={{ whiteSpace: 'nowrap' }}
          title="上传角色卡照片（手写/打印均可）"
          onClick={() => photoRef.current?.click()}
          disabled={busy}
        >
          照片读卡
        </button>
        <input
          ref={photoRef}
          type="file"
          accept="image/*"
          hidden
          onChange={(e) => onPhoto(e.target.files?.[0])}
        />
        <input
          className="input"
          placeholder="描述角色 / 问规则 / 说“随机一个”…"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter') void send()
          }}
          disabled={busy}
        />
        <button className="btn btn-sm" onClick={() => void send()} disabled={busy || !input.trim()}>
          发送
        </button>
      </div>
    </div>
  )
}
