import { useRef, useState } from 'react'
import { generateAvatar, uploadAvatar, type CreationMeta } from '../../api/client'

interface Props {
  meta: CreationMeta
  avatar: string
  onChange: (rel: string) => void
}

export default function AvatarPicker({ meta, avatar, onChange }: Props) {
  const fileRef = useRef<HTMLInputElement>(null)
  const [busy, setBusy] = useState(false)
  const [prompt, setPrompt] = useState('')
  const [note, setNote] = useState('')
  const [error, setError] = useState('')

  const imagegen = meta.services.imagegen

  const onFile = async (file: File | undefined) => {
    if (!file) return
    setBusy(true)
    setError('')
    setNote('')
    try {
      const r = await uploadAvatar(file)
      onChange(r.avatar)
      if (r.moderation.status === 'pass') setNote('已通过内容审核')
      else if (r.moderation.status === 'skipped')
        setNote(`已上传（未配置审核模型，跳过内容审核${r.moderation.reason ? `：${r.moderation.reason}` : ''}）`)
      else setNote('已上传')
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setBusy(false)
      if (fileRef.current) fileRef.current.value = ''
    }
  }

  const gen = async () => {
    const text = prompt.trim()
    if (!text) return
    setBusy(true)
    setError('')
    setNote('')
    try {
      const r = await generateAvatar(text)
      if (r.status === 'ok' && r.avatar) {
        onChange(r.avatar)
        setNote(`AI 头像已生成（${r.provider}）`)
      } else if (r.status === 'not_configured') {
        setNote(r.message ?? '尚未配置 AI 生图服务')
      } else {
        setNote('生成结果异常，请稍后再试')
      }
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="panel sec rise">
      <div className="sec-head">
        <h2 className="sec-title">头像</h2>
        <span className="sec-hint">
          上传需 ≤ {meta.services.avatar_max_mb} MB（PNG / JPG / WebP）
          {meta.services.vision_ready ? ' · 已启用内容审核' : ' · 内容审核未启用（未配置视觉模型）'}
        </span>
      </div>
      <div className="avatar-box">
        <div className="avatar-preview">{avatar ? <img src={`/uploads/${avatar}`} alt="头像预览" /> : '?'}</div>
        <div className="avatar-actions">
          <div className="avatar-row">
            <button className="btn btn-sm" onClick={() => fileRef.current?.click()} disabled={busy}>
              {busy ? '处理中…' : '上传图片'}
            </button>
            {avatar && (
              <button
                className="chip-btn"
                onClick={() => {
                  onChange('')
                  setNote('已移除头像')
                }}
              >
                移除
              </button>
            )}
            <input
              ref={fileRef}
              type="file"
              accept="image/png,image/jpeg,image/webp"
              hidden
              onChange={(e) => onFile(e.target.files?.[0])}
            />
          </div>
          <div className="avatar-row">
            <input
              className="input"
              placeholder={
                imagegen.available
                  ? '描述形象，例如：1920 年代风衣侦探的肖像'
                  : 'AI 生图未配置（在 backend/.env 配 ZHIPU_API_KEY 或 DASHSCOPE_API_KEY）'
              }
              value={prompt}
              disabled={!imagegen.available}
              onChange={(e) => setPrompt(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter') void gen()
              }}
            />
            <button className="btn btn-sm" onClick={gen} disabled={busy || !imagegen.available}>
              AI 生成
            </button>
          </div>
          {note && <span className="sec-hint">{note}</span>}
          {error && <span className="err-text">{error}</span>}
        </div>
      </div>
    </section>
  )
}
