import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import {
  cloneSession,
  createSession,
  deleteSession,
  getHealth,
  listScenarios,
  listSessions,
  updateSession,
  type Health,
  type ScenarioSummary,
  type SessionSummary,
} from '../api/client'
import { Banner, Button, Skeleton } from '../components/ui'
import { INVESTIGATOR_KEY } from '../create/model'

export default function Lobby() {
  const [health, setHealth] = useState<Health | null>(null)
  const [error, setError] = useState('')
  const [scenarioId, setScenarioId] = useState<string | null>(null)

  useEffect(() => {
    let cancelled = false
    getHealth()
      .then((body) => {
        if (!cancelled) setHealth(body)
      })
      .catch((err: unknown) => {
        if (!cancelled) setError(err instanceof Error ? err.message : '无法连接后端')
      })
    return () => {
      cancelled = true
    }
  }, [])

  const rulebookReady = Boolean(health?.rulebook.keeper && health.rulebook.investigator)
  const ready = Boolean(health && health.status === 'ok' && rulebookReady)

  return (
    <div className="stack">
      <header className="page-head">
        <p className="kicker">大厅</p>
        <h1>旧日低语</h1>
        <p className="lede">创建调查员，选一本原创短篇，或直接开始由规则引擎结算的跑团。骰点和技能点都在服务端计算。</p>
      </header>

      {error ? <Banner tone="error">后端未就绪：{error}。入口仍可打开，但掷骰和建卡会失败。</Banner> : null}
      {!error && health && !ready ? (
        <Banner tone="warn">服务已应答，但规则库目录不齐。建卡与跑团可能无法按书结算。</Banner>
      ) : null}

      <div className="grid-2">
        <Link className="card entry" to="/create">
          <strong>创建调查员</strong>
          <span>掷属性、看派生值、按职业分配技能点。确认后可写入本机会话。</span>
        </Link>
        <Link className="card entry" to="/game">
          <strong>开始跑团</strong>
          <span>提交行动后，若需要检定，会先停下等你掷骰，再给出叙事。</span>
        </Link>
        <Link className="card entry" to="/rules">
          <strong>查阅规则</strong>
          <span>按词检索守秘人规则书和调查员手册的章节摘录。不在这里结算。</span>
        </Link>
      </div>

      <ScenarioPicker selected={scenarioId} onSelect={setScenarioId} />
      <SessionsPanel scenarioId={scenarioId} />

      <section className="card">
        <h2>服务状态</h2>
        {!health && !error ? <Skeleton lines={4} /> : null}
        {health ? (
          <div className="metric-grid">
            <article className="metric">
              <small>阶段</small>
              <b>{health.stage}</b>
            </article>
            <article className="metric">
              <small>状态</small>
              <b>{health.status}</b>
            </article>
            <article className="metric">
              <small>规则库</small>
              <b>{rulebookReady ? '齐全' : '缺失'}</b>
            </article>
            <article className="metric">
              <small>模型 / 数据库 / 向量</small>
              <b>
                {health.llm} / {health.mysql} / {health.chroma}
              </b>
            </article>
            <article className="metric">
              <small>条文检索</small>
              <b>{health.knowledge?.ready ? `就绪 · ${health.knowledge.files} 个文件` : '未就绪'}</b>
            </article>
          </div>
        ) : null}
        {health ? <p className="quiet">规则目录：{health.rulebook.root}</p> : null}
      </section>
    </div>
  )
}

function ScenarioPicker({ selected, onSelect }: { selected: string | null; onSelect: (id: string) => void }) {
  const [rows, setRows] = useState<ScenarioSummary[]>([])
  const [error, setError] = useState('')

  useEffect(() => {
    let cancelled = false
    listScenarios()
      .then((body) => {
        if (!cancelled) setRows(body.scenarios)
      })
      .catch((err: unknown) => {
        if (!cancelled) setError(err instanceof Error ? err.message : '剧本目录读取失败')
      })
    return () => {
      cancelled = true
    }
  }, [])

  return (
    <section className="card stack">
      <div className="spread">
        <h2>剧本</h2>
        <Link to="/scenarios">阅读目录</Link>
      </div>
      <p className="quiet">两篇都是原创教学短篇，不是市售模组。选中后可以写入已有会话，或跟着建卡摘要一起开跑。检定仍要在跑团里掷骰。</p>
      {error ? <Banner tone="error">{error}</Banner> : null}
      {!error && rows.length === 0 ? <Skeleton lines={3} /> : null}
      <div className="grid-2">
        {rows.map((row) => (
          <button key={row.id} type="button" className="card pick" aria-pressed={selected === row.id} onClick={() => onSelect(row.id)}>
            <strong>{row.title}</strong>
            <p className="quiet">
              {row.era}
              {row.tags.length ? ` · ${row.tags.join(' / ')}` : ''}
            </p>
            <span>{row.blurb}</span>
          </button>
        ))}
      </div>
    </section>
  )
}

function SessionsPanel({ scenarioId }: { scenarioId: string | null }) {
  const navigate = useNavigate()
  const [rows, setRows] = useState<SessionSummary[]>([])
  const [titles, setTitles] = useState<Record<string, string>>({})
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [busy, setBusy] = useState(false)

  async function refresh() {
    const body = await listSessions()
    setRows(body.sessions)
  }

  useEffect(() => {
    let cancelled = false
    listSessions()
      .then((body) => {
        if (!cancelled) setRows(body.sessions)
      })
      .catch((err: unknown) => {
        if (!cancelled) setError(err instanceof Error ? err.message : '会话列表读取失败')
      })
    listScenarios()
      .then((body) => {
        if (cancelled) return
        const next: Record<string, string> = {}
        for (const row of body.scenarios) next[row.id] = row.title
        setTitles(next)
      })
      .catch(() => {
        /* 标题暂时缺失时，列表仍显示剧本 id */
      })
    return () => {
      cancelled = true
    }
  }, [])

  async function run(task: () => Promise<void>) {
    setBusy(true)
    setError('')
    setNotice('')
    try {
      await task()
      await refresh()
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : '会话操作失败')
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="card stack">
      <div className="spread">
        <h2>本机会话</h2>
        <Button
          tone="secondary"
          disabled={busy}
          onClick={() =>
            void run(async () => {
              const raw = sessionStorage.getItem(INVESTIGATOR_KEY)
              if (!raw) throw new Error('浏览器里还没有建卡摘要。请先完成建卡。')
              const draft = JSON.parse(raw) as {
                name?: string
                age?: number
                stats?: Record<string, number>
                derived?: { hp?: number; mp?: number; sanity?: number }
                sheet?: { skills?: Array<Record<string, unknown>> }
              }
              const hp = draft.derived?.hp
              if (typeof hp !== 'number') throw new Error('建卡摘要里没有生命值，请重新计算派生。')
              const name = draft.name?.trim() || '未名调查员'
              const created = await createSession({
                name,
                ...(scenarioId ? { scenario_id: scenarioId } : {}),
                investigator: {
                  id: name,
                  name,
                  age: draft.age ?? null,
                  stats: draft.stats ?? {},
                  derived: (draft.derived ?? {}) as InvestigatorDerived,
                  skills: draft.sheet?.skills ?? [],
                  hp,
                  max_hp: hp,
                  mp: draft.derived?.mp ?? 0,
                  san: draft.derived?.sanity ?? 0,
                },
              })
              navigate(`/game?session=${created.id}`)
            })
          }
        >
          {scenarioId ? '带此本从摘要开跑' : '从建卡摘要新建'}
        </Button>
      </div>
      <p className="quiet">
        会话存在这台电脑的 JSON 文件里。没有登录，也没有数据库。保存不会把生命改高。
        {scenarioId ? ` 当前选中的剧本是 ${titles[scenarioId] ?? scenarioId}。` : ''}
      </p>
      {error ? <Banner tone="error">{error}</Banner> : null}
      {notice ? <Banner tone="ok">{notice}</Banner> : null}
      {rows.length === 0 ? <p className="empty">还没有会话。</p> : null}
      {rows.map((row) => (
        <article key={row.id} className="spread">
          <div>
            <strong>{row.name}</strong>
            <p className="quiet">
              生命 {row.hp ?? '—'} · 理智 {row.san ?? '—'}
              {row.scenario_id ? ` · ${titles[row.scenario_id] ?? row.scenario_id}` : ''}
              {row.pending ? ' · 有待掷' : ''}
            </p>
          </div>
          <div className="row">
            <Button tone="secondary" disabled={busy} onClick={() => navigate(`/game?session=${row.id}`)}>
              加载
            </Button>
            {scenarioId ? (
              <Button
                tone="secondary"
                disabled={busy}
                onClick={() =>
                  void run(async () => {
                    await updateSession(row.id, { scenario_id: scenarioId })
                    navigate(`/game?session=${row.id}`)
                  })
                }
              >
                写入并开跑
              </Button>
            ) : null}
            <Button
              tone="ghost"
              disabled={busy}
              onClick={() =>
                void run(async () => {
                  await cloneSession(row.id, 'full')
                  setNotice(`已克隆整场「${row.name}」，包含待掷和记录。`)
                })
              }
            >
              克隆整场
            </Button>
            <Button
              tone="ghost"
              disabled={busy}
              onClick={() =>
                void run(async () => {
                  await cloneSession(row.id, 'investigator')
                  setNotice(`已按角色快照克隆「${row.name}」，进行中的回合没有带上。`)
                })
              }
            >
              只克隆角色
            </Button>
            <Button
              tone="danger"
              disabled={busy}
              onClick={() => {
                if (!window.confirm(`删除会话「${row.name}」？此操作不能撤销。`)) return
                void run(async () => {
                  await deleteSession(row.id)
                  setNotice('会话已删除。')
                })
              }}
            >
              删除
            </Button>
          </div>
        </article>
      ))}
    </section>
  )
}

type InvestigatorDerived = Record<string, unknown>

