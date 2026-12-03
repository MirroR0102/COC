import { useState } from 'react'
import { askKnowledge, searchKnowledge, type KnowledgeAsk, type KnowledgeHit } from '../api/client'
import { CheckRow, Choice, Field, Notice, PageIntro } from '../components/fields'
import { friendlyError } from '../lib/friendly'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'
import { Input } from '@/components/ui/input'

const SOURCES = [
  { value: 'all', label: '全部' },
  { value: 'keeper', label: '守秘人规则书' },
  { value: 'investigator', label: '调查员手册' },
]

const NOT_READY = '规则书还没准备好，暂时查不到。'

export default function Rules() {
  const [query, setQuery] = useState('临时疯狂')
  const [source, setSource] = useState('all')
  const [wantSummary, setWantSummary] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [hits, setHits] = useState<KnowledgeHit[] | null>(null)
  const [answer, setAnswer] = useState<KnowledgeAsk | null>(null)

  async function runSearch() {
    const text = query.trim()
    if (!text) {
      setError('先写一个要查的词，例如战技或临时疯狂。')
      setHits(null)
      setAnswer(null)
      return
    }
    setBusy(true)
    setError('')
    setAnswer(null)
    try {
      if (wantSummary) {
        const body = await askKnowledge(text, source, true)
        setHits(body.results)
        setAnswer(body)
        if (!body.ready) setError(NOT_READY)
      } else {
        const body = await searchKnowledge(text, source)
        setHits(body.results)
        if (!body.ready) setError(NOT_READY)
      }
    } catch (err: unknown) {
      setHits(null)
      setError(friendlyError(err, '这一次没有检索成功，请稍后再试。'))
    } finally {
      setBusy(false)
    }
  }

  const written = Boolean(answer?.llm_used && answer.answer.trim())

  return (
    <div className="flex flex-col gap-8">
      <PageIntro kicker="检索" title="规则条文">
        在守秘人规则书和调查员手册里查找相关句子。这里只查阅，不会掷骰，也不会改生命、理智或技能点。
      </PageIntro>

      <Card>
        <CardContent className="flex flex-col gap-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="要查的词" hint="例如伤害加值、本职技能、战技">
              <Input
                value={query}
                aria-label="要查的词"
                onChange={(event) => setQuery(event.target.value)}
                onKeyDown={(event) => {
                  if (event.key === 'Enter') void runSearch()
                }}
              />
            </Field>
            <Field label="来源">
              <Choice label="来源" value={source} onChange={setSource} options={SOURCES} />
            </Field>
          </div>
          <CheckRow checked={wantSummary} onChange={setWantSummary}>
            请人根据摘录写一段说明（默认关闭）
          </CheckRow>
          <div>
            <Button onClick={() => void runSearch()} disabled={busy}>
              {busy ? '检索中' : '检索'}
            </Button>
          </div>
        </CardContent>
      </Card>

      {error ? <Notice tone="error">{error}</Notice> : null}
      {answer && !error ? (
        written ? (
          <Card>
            <CardContent className="flex flex-col gap-2">
              <p className="text-xs tracking-[0.2em] text-primary/80">说明</p>
              <p className="whitespace-pre-wrap text-sm leading-7">{answer.answer}</p>
            </CardContent>
          </Card>
        ) : (
          <Notice tone="warn">这次只列出了原文摘录，没有写成说明。</Notice>
        )
      ) : null}

      {hits && hits.length === 0 && !error ? <p className="text-sm text-muted-foreground">没有找到对应的条文。</p> : null}

      {hits && hits.length > 0 ? (
        <div className="flex flex-col gap-4">
          {hits.map((hit, index) => {
            const heading = hit.heading || hit.title
            return (
              <Card key={`${index}-${hit.heading}-${hit.title}`}>
                <CardContent className="flex flex-col gap-2">
                  <div>
                    <Badge variant="outline" className="rounded-sm">
                      {sourceLabel(hit.source)}
                    </Badge>
                  </div>
                  <h2 className="font-title text-lg font-medium tracking-wide">{heading}</h2>
                  {hit.title && hit.title !== heading ? <p className="text-xs text-muted-foreground">{hit.title}</p> : null}
                  <p className="text-sm leading-7">{hit.excerpt}</p>
                </CardContent>
              </Card>
            )
          })}
        </div>
      ) : null}
    </div>
  )
}

function sourceLabel(source: string): string {
  if (source === 'keeper') return '守秘人规则书'
  if (source === 'investigator') return '调查员手册'
  return '规则条文'
}
