import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { getScenario, listScenarios, type ScenarioDetail, type ScenarioSummary } from '../api/client'
import { Notice, PageIntro } from '../components/fields'
import { Badge } from '@/components/ui/badge'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { ScrollArea } from '@/components/ui/scroll-area'
import { Skeleton } from '@/components/ui/skeleton'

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
    <div className="flex flex-col gap-4">
      <PageIntro kicker="剧本" title="原创短篇">
        目录里的文字只交代开场和可以检定的方向。成败、伤害和理智损失仍在跑团里由规则引擎结算。
      </PageIntro>
      {error ? <Notice tone="error">{error}</Notice> : null}
      {!error && rows.length === 0 ? <Skeleton className="h-24 w-full" /> : null}
      <div className="grid gap-3 sm:grid-cols-2">
        {rows.map((row) => (
          <Link key={row.id} to={`/scenarios/${row.id}`} className="block">
            <Card className="h-full transition-colors hover:bg-muted/40">
              <CardHeader>
                <CardTitle>{row.title}</CardTitle>
              </CardHeader>
              <CardContent className="flex flex-col gap-2 text-sm text-muted-foreground">
                <span>
                  {row.era}
                  {row.tags.length ? ` · ${row.tags.join(' / ')}` : ''}
                </span>
                <span>{row.blurb}</span>
              </CardContent>
            </Card>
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
    <div className="flex flex-col gap-4">
      <PageIntro kicker="剧本" title={scenario?.title ?? '剧本'}>
        {scenario ? `${scenario.era} · ${scenario.blurb}` : error ? '这篇不在目录里。' : '正在读取正文。'}
      </PageIntro>
      <p className="text-sm text-muted-foreground">
        <Link to="/scenarios" className="underline-offset-4 hover:underline">
          返回目录
        </Link>
        {' · '}
        <Link to="/" className="underline-offset-4 hover:underline">
          回大厅写入会话
        </Link>
      </p>
      {error ? <Notice tone="error">{error}</Notice> : null}
      {!scenario && !error ? <Skeleton className="h-40 w-full" /> : null}
      {scenario ? (
        <Card>
          <CardContent className="flex flex-col gap-4">
            <div className="flex flex-wrap gap-2">
              {scenario.tags.map((tag) => (
                <Badge key={tag} variant="secondary">
                  {tag}
                </Badge>
              ))}
            </div>
            <ScrollArea className="max-h-[32rem] pr-3">
              <ScenarioBody body={scenario.body} />
            </ScrollArea>
          </CardContent>
        </Card>
      ) : null}
    </div>
  )
}

function ScenarioBody({ body }: { body: string }) {
  const parts = body.split(/\n(?=## )/)
  return (
    <div className="flex flex-col gap-4">
      {parts.map((part) => {
        const lines = part.trim().split('\n')
        const heading = lines[0]?.startsWith('## ') ? lines[0].slice(3).trim() : ''
        const text = heading ? lines.slice(1).join('\n').trim() : part.trim()
        return (
          <section key={heading || text.slice(0, 24)} className="space-y-2">
            {heading ? <h2 className="text-base font-medium">{heading}</h2> : null}
            <p className="whitespace-pre-wrap text-sm leading-6">{text}</p>
          </section>
        )
      })}
    </div>
  )
}
