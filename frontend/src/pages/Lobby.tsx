import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  createSession,
  deleteSession,
  getScenario,
  health,
  listCharacters,
  listScenarios,
  listSessions,
  type CharacterData,
  type HealthInfo,
  type Scenario,
  type ScenarioBrief,
  type SessionSummary,
} from '../api/client'
import ScenarioModal from '../components/ScenarioModal'
import { DEFAULT_CAMPAIGN, DEFAULT_CHARACTER } from '../data/defaults'

function StatusDot({ ok, label }: { ok: boolean | null; label: string }) {
  return (
    <span className="badge">
      <span className={`dot${ok === null ? '' : ok ? ' ok' : ' fail'}`} />
      {label}
    </span>
  )
}

function formatTime(iso: string | null): string {
  if (!iso) return ''
  const d = new Date(iso)
  const minutes = Math.floor((Date.now() - d.getTime()) / 60000)
  if (minutes < 1) return '刚刚'
  if (minutes < 60) return `${minutes} 分钟前`
  const hours = Math.floor(minutes / 60)
  if (hours < 24) return `${hours} 小时前`
  const days = Math.floor(hours / 24)
  if (days < 30) return `${days} 天前`
  return d.toLocaleDateString('zh-CN')
}

export default function Lobby() {
  const navigate = useNavigate()
  const [info, setInfo] = useState<HealthInfo | null>(null)
  const [scenarios, setScenarios] = useState<ScenarioBrief[]>([])
  const [sessions, setSessions] = useState<SessionSummary[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [openId, setOpenId] = useState<string | null>(null)
  const [detail, setDetail] = useState<Scenario | null>(null)
  const [starting, setStarting] = useState(false)
  const [deletingId, setDeletingId] = useState<string | null>(null)
  const [characters, setCharacters] = useState<CharacterData[]>([])
  const [charId, setCharId] = useState<string>('')

  const refreshSessions = () =>
    listSessions()
      .then((r) => setSessions(r.items))
      .catch(() => setSessions([]))

  useEffect(() => {
    health()
      .then(setInfo)
      .catch(() =>
        setInfo({
          status: 'error',
          version: '',
          llm_provider: '',
          llm_ready: false,
          mysql_ready: false,
          chroma_ready: false,
          rulebook_ready: false,
        }),
      )
    listScenarios()
      .then((r) => setScenarios(r.items))
      .catch((e: Error) => setError(`无法读取剧本库：${e.message}`))
      .finally(() => setLoading(false))
    refreshSessions()
    listCharacters()
      .then((r) => setCharacters(r.items))
      .catch(() => setCharacters([]))
  }, [])

  useEffect(() => {
    if (!openId) return
    setDetail(null)
    getScenario(openId)
      .then(setDetail)
      .catch((e: Error) => setError(`读取剧本失败：${e.message}`))
  }, [openId])

  const create = async (payload: Parameters<typeof createSession>[0]) => {
    if (starting) return
    setStarting(true)
    setError('')
    try {
      const r = await createSession(payload)
      navigate(`/game/${r.session.id}`)
    } catch (e) {
      setError(`开局失败：${(e as Error).message}`)
      setStarting(false)
    }
  }

  const removeSession = async (id: string, title: string) => {
    if (deletingId) return
    const ok = window.confirm(`确定销毁档案「${title || '未命名'}」？此操作不可恢复。`)
    if (!ok) return
    setDeletingId(id)
    setError('')
    try {
      await deleteSession(id)
      setSessions((list) => list.filter((s) => s.id !== id))
    } catch (e) {
      setError(`删除失败：${(e as Error).message}`)
    } finally {
      setDeletingId(null)
    }
  }

  const selectedCharacter = characters.find((c) => String(c.id) === charId) ?? null

  const startWithScenario = (sc: Scenario) =>
    void create({
      title: sc.title,
      scenario: sc.title,
      chapter: sc.era,
      scenario_id: sc.id,
      ...(selectedCharacter?.id
        ? { character_id: selectedCharacter.id }
        : { character: DEFAULT_CHARACTER }),
    })

  const startFree = () =>
    void create({
      ...DEFAULT_CAMPAIGN,
      ...(selectedCharacter?.id
        ? { character_id: selectedCharacter.id }
        : { character: DEFAULT_CHARACTER }),
    })

  return (
    <div className="lobby">
      <div className="lobby-inner fade">
        <p className="eyebrow">Call of Cthulhu · 第七版</p>
        <h1 className="title-serif lobby-title">旧日低语</h1>
        <p className="lobby-sub">AI 守秘人 · 单人跑团</p>

        <div className="lobby-status">
          <StatusDot ok={info?.llm_ready ?? null} label="大模型" />
          <StatusDot ok={info?.mysql_ready ?? null} label="档案库" />
          <StatusDot ok={info?.chroma_ready ?? null} label="记忆" />
          <StatusDot ok={info?.rulebook_ready ?? null} label="规则书" />
        </div>

        {error && <p className="lobby-error">{error}</p>}

        <div className="ornament">◆</div>

        <div className="lobby-char">
          <span className="section-title">调查员</span>
          <select
            className="input"
            style={{ width: 240, padding: '8px 10px' }}
            value={charId}
            onChange={(e) => setCharId(e.target.value)}
          >
            <option value="">默认 · 爱德华·卡特</option>
            {characters.map((c) => (
              <option key={c.id} value={String(c.id)}>
                {c.name} · {c.occupation || '调查员'}
              </option>
            ))}
          </select>
          <button className="chip-btn" onClick={() => navigate('/create')}>
            ＋ 创建调查员
          </button>
          {selectedCharacter?.id && (
            <button
              className="chip-btn"
              onClick={() => navigate(`/create/${selectedCharacter.id}`)}
            >
              编辑
            </button>
          )}
          {characters.length === 0 && (
            <span className="lobby-hint" style={{ margin: 0 }}>
              还没有自定义调查员 —— 点「创建」或直接用默认卡特开局
            </span>
          )}
        </div>

        <h2 className="section-title">剧本库</h2>
        <div className="scenario-list">
          {loading && <p className="lobby-hint">正在整理案卷……</p>}
          {!loading && scenarios.length === 0 && (
            <p className="lobby-hint">
              剧本库是空的 —— 先运行 scripts/import_scenarios.py 导入预置剧本。
            </p>
          )}
          {scenarios.map((s) => (
            <button key={s.id} className="panel scenario-card" onClick={() => setOpenId(s.id)}>
              <div className="scenario-card-head">
                <span className="scenario-title title-serif">{s.title}</span>
                <span className="session-time">{s.era}</span>
              </div>
              <p className="scenario-summary">{s.summary}</p>
              <div className="modal-tags">
                <span className="tag">{s.players}</span>
                {s.duration && <span className="tag">{s.duration}</span>}
                {s.difficulty && <span className="tag">{s.difficulty}</span>}
                {s.tags.map((t) => (
                  <span key={t} className="tag tag-ghost">
                    #{t}
                  </span>
                ))}
              </div>
            </button>
          ))}
        </div>

        <button className="link-btn" onClick={startFree} disabled={starting}>
          或者：不使用剧本，自由开局
        </button>

        <div className="ornament">◆</div>

        <h2 className="section-title">调查档案</h2>
        <div className="session-list">
          {sessions.length === 0 && (
            <p className="lobby-hint">档案柜空空如也 —— 从上面挑一个剧本开始吧。</p>
          )}
          {sessions.map((s) => (
            <div key={s.id} className="panel session-card">
              <button
                type="button"
                className="session-card-main"
                onClick={() => navigate(`/game/${s.id}`)}
              >
                <div>
                  <div className="session-title">{s.title}</div>
                  <div className="session-progress">
                    {s.character
                      ? `${s.character.name} · ${s.character.occupation || '调查员'}`
                      : '未指派调查员'}
                    {s.chapter ? ` · ${s.chapter}` : ''}
                  </div>
                </div>
                <span className="session-time">{formatTime(s.updated_at)}</span>
              </button>
              <button
                type="button"
                className="session-delete"
                title="销毁档案"
                disabled={deletingId === s.id}
                onClick={(e) => {
                  e.stopPropagation()
                  void removeSession(s.id, s.title)
                }}
              >
                {deletingId === s.id ? '…' : '销毁'}
              </button>
            </div>
          ))}
        </div>

        <p className="lobby-footnote">
          「我们生活在被黑暗海洋包围的平静小岛上，但那并非我们旅途的终点。」
        </p>
      </div>

      {openId && (
        <ScenarioModal
          scenario={detail}
          loading={!detail}
          starting={starting}
          onClose={() => setOpenId(null)}
          onStart={startWithScenario}
        />
      )}
    </div>
  )
}
