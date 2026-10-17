import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { getScenario, listScenarios, type ScenarioDetail, type ScenarioSummary } from '../api/client'
import { Banner, Skeleton } from '../components/ui'

export default function Scenarios() {
  const { id } = useParams()
  if (id) return <Detail scenarioId={id} />
  return <Catalog />
}

function Catalog() {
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
    <div className="stack">
      <header className="page-head">
        <p className="kicker">剧本</p>
        <h1>原创短篇</h1>
        <p className="lede">目录里的文字只交代开场和可以检定的方向。成败、伤害和理智损失仍在跑团里由规则引擎结算。</p>
      </header>
      {error ? <Banner tone="error">{error}</Banner> : null}
      {!error && rows.length === 0 ? <Skeleton lines={4} /> : null}
      <div className="grid-2">
        {rows.map((row) => (
          <Link key={row.id} className="card entry" to={`/scenarios/${row.id}`}>
            <strong>{row.title}</strong>
            <span>
              {row.era}
              {row.tags.length ? ` · ${row.tags.join(' / ')}` : ''}
            </span>
            <span>{row.blurb}</span>
          </Link>
        ))}
      </div>
    </div>
  )
}

function Detail({ scenarioId }: { scenarioId: string }) {
  const [scenario, setScenario] = useState<ScenarioDetail | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    let cancelled = false
    setScenario(null)
    setError('')
    getScenario(scenarioId)
      .then((body) => {
        if (!cancelled) setScenario(body)
      })
      .catch((err: unknown) => {
        if (!cancelled) setError(err instanceof Error ? err.message : '剧本读取失败')
      })
    return () => {
      cancelled = true
    }
  }, [scenarioId])

  return (
    <div className="stack">
      <header className="page-head">
        <p className="kicker">剧本</p>
        <h1>{scenario?.title ?? '剧本'}</h1>
        <p className="lede">{scenario ? `${scenario.era} · ${scenario.blurb}` : error ? '这篇不在目录里。' : '正在读取正文。'}</p>
      </header>
      <p className="quiet">
        <Link to="/scenarios">返回目录</Link>
        {' · '}
        <Link to="/">回大厅写入会话</Link>
      </p>
      {error ? <Banner tone="error">{error}</Banner> : null}
      {!scenario && !error ? <Skeleton lines={6} /> : null}
      {scenario ? (
        <article className="card scenario-body">
          <div className="badges">
            {scenario.tags.map((tag) => (
              <span key={tag} className="badge">
                {tag}
              </span>
            ))}
          </div>
          <ScenarioBody body={scenario.body} />
        </article>
      ) : null}
    </div>
  )
}

function ScenarioBody({ body }: { body: string }) {
  const parts = body.split(/\n(?=## )/)
  return (
    <>
      {parts.map((part) => {
        const lines = part.trim().split('\n')
        const heading = lines[0]?.startsWith('## ') ? lines[0].slice(3).trim() : ''
        const text = heading ? lines.slice(1).join('\n').trim() : part.trim()
        return (
          <section key={heading || text.slice(0, 24)}>
            {heading ? <h3>{heading}</h3> : null}
            <p>{text}</p>
          </section>
        )
      })}
    </>
  )
}
