import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { getScenario, listScenarios, type ScenarioDetail, type ScenarioSummary } from '../api/client'
import { Notice, PageIntro } from '../components/fields'
import { friendlyError } from '../lib/friendly'
import { Badge } from '@/components/ui/badge'
import { Card, CardContent } from '@/components/ui/card'
import { Skeleton } from '@/components/ui/skeleton'

const DIGITS = ['〇', '一', '二', '三', '四', '五', '六', '七', '八', '九']

/** 年代统一排成「一九二五年」。目录给的不是纯数字年份时，原样显示。 */
function eraText(era: string): string {
  const text = era.trim()
  if (!/^\d{3,4}$/.test(text)) return text
  return `${[...text].map((digit) => DIGITS[Number(digit)]).join('')}年`
}

export default function Scenarios() {
  const { id } = useParams()
  if (id) return <Detail scenarioId={id} />
  return <Catalog />
}

function Catalog() {
  const [rows, setRows] = useState<ScenarioSummary[] | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    let cancelled = false
    listScenarios()
      .then((body) => {
        if (!cancelled) setRows(body.scenarios)
      })
      .catch((err: unknown) => {
        if (!cancelled) setError(friendlyError(err, '剧本目录暂时打不开。'))
      })
    return () => {
      cancelled = true
    }
  }, [])

  return (
    <div className="flex flex-col gap-8">
      <PageIntro kicker="剧本" title="原创短篇">
        这些短篇只交代开场和可以检定的方向。成败、伤害和理智损失，仍要在跑团里按规则结算。
      </PageIntro>
      {error ? <Notice tone="error">{error}</Notice> : null}
      {!error && rows === null ? (
        <div className="grid gap-4 sm:grid-cols-2" aria-busy="true">
          <Skeleton className="h-44 w-full" />
          <Skeleton className="h-44 w-full" />
        </div>
      ) : null}
      {rows !== null && rows.length === 0 ? <p className="text-sm text-muted-foreground">暂时没有可看的短篇。</p> : null}
      {rows !== null && rows.length > 0 ? (
        <div className="grid gap-4 sm:grid-cols-2">
          {rows.map((row) => (
            <Link key={row.id} to={`/scenarios/${row.id}`} className="group block">
              <Card className="h-full transition-colors group-hover:border-primary/50 group-hover:bg-muted/30">
                <CardContent className="flex flex-col gap-3">
                  <p className="text-xs tracking-[0.2em] text-muted-foreground">
                    {eraText(row.era)}
                    {row.tags.length ? ` · ${row.tags.join(' / ')}` : ''}
                  </p>
                  <h2 className="font-title text-2xl font-medium tracking-wide">{row.title}</h2>
                  <p className="text-sm leading-relaxed text-muted-foreground">{row.blurb}</p>
                </CardContent>
              </Card>
            </Link>
          ))}
        </div>
      ) : null}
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
        if (!cancelled) setError(friendlyError(err, '这篇不在目录里。'))
      })
    return () => {
      cancelled = true
    }
  }, [scenarioId])

  return (
    <div className="flex flex-col gap-6">
      <PageIntro kicker="剧本" title={scenario?.title ?? (error ? '找不到这一篇' : '剧本')}>
        {scenario ? `${eraText(scenario.era)} · ${scenario.blurb}` : error ? error : '正在翻开这一篇。'}
      </PageIntro>
      <p className="text-sm text-muted-foreground">
        <Link to="/scenarios" className="underline-offset-4 hover:text-foreground hover:underline">
          返回目录
        </Link>
        {error ? null : (
          <>
            <span className="mx-3" aria-hidden>
              ·
            </span>
            <Link to="/" className="underline-offset-4 hover:text-foreground hover:underline">
              回大厅，把这篇带进调查
            </Link>
          </>
        )}
      </p>
      {!scenario && !error ? <Skeleton className="h-40 w-full max-w-2xl" /> : null}
      {scenario ? (
        <>
          {scenario.tags.length ? (
            <div className="flex flex-wrap gap-2">
              {scenario.tags.map((tag) => (
                <Badge key={tag} variant="outline" className="rounded-sm">
                  {tag}
                </Badge>
              ))}
            </div>
          ) : null}
          <ScenarioBody body={scenario.body} />
        </>
      ) : null}
    </div>
  )
}

function ScenarioBody({ body }: { body: string }) {
  const parts = body.split(/\n(?=## )/)
  return (
    <article className="flex max-w-2xl flex-col gap-8 pb-16">
      {parts.map((part, index) => {
        const lines = part.trim().split('\n')
        const heading = lines[0]?.startsWith('## ') ? lines[0].slice(3).trim() : ''
        const text = heading ? lines.slice(1).join('\n').trim() : part.trim()
        const paragraphs = text.split(/\n{2,}/).filter(Boolean)
        return (
          <section key={`${index}-${heading}`} className="space-y-3">
            {heading ? <h2 className="font-title text-xl font-medium tracking-wide">{heading}</h2> : null}
            {paragraphs.map((paragraph, at) => (
              <p key={at} className="whitespace-pre-wrap text-base leading-8 text-foreground/90">
                {paragraph}
              </p>
            ))}
          </section>
        )
      })}
    </article>
  )
}
