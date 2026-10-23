import { useState } from 'react'
import { askKnowledge, searchKnowledge, type KnowledgeAsk, type KnowledgeHit } from '../api/client'
import { CheckRow, Choice, Field, Notice, PageIntro } from '../components/fields'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'
import { Input } from '@/components/ui/input'

const SOURCES = [
  { value: 'all', label: '全部' },
  { value: 'keeper', label: '守秘人规则书' },
  { value: 'investigator', label: '调查员手册' },
]

export default function Rules() {
  const [query, setQuery] = useState('临时疯狂')
  const [source, setSource] = useState('all')
  const [useModel, setUseModel] = useState(false)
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
      if (useModel) {
        const body = await askKnowledge(text, source, true)
        setHits(body.results)
        setAnswer(body)
        if (!body.ready) setError(body.error || '规则库还不能检索。')
      } else {
        const body = await searchKnowledge(text, source)
        setHits(body.results)
        if (!body.ready) setError(body.error || '规则库还不能检索。')
      }
    } catch (err: unknown) {
      setHits(null)
      setError(err instanceof Error ? err.message : '检索失败')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="flex flex-col gap-4">
      <PageIntro kicker="检索" title="规则条文">
        从本机的守秘人规则书和调查员手册切块里查找句子。这里不掷骰，也不改生命、理智或技能点。
      </PageIntro>

      <Card>
        <CardContent className="flex flex-col gap-4">
          <div className="grid gap-3 sm:grid-cols-2">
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
          <CheckRow checked={useModel} onChange={setUseModel}>
            用模型根据摘录归纳（默认关闭；没有密钥时不会假装已经调用）
          </CheckRow>
          <div>
            <Button onClick={() => void runSearch()} disabled={busy}>
              {busy ? '检索中' : '检索'}
            </Button>
          </div>
        </CardContent>
      </Card>

      {error ? <Notice tone="error">{error}</Notice> : null}
      {answer ? (
        <Notice tone={answer.llm_used ? 'ok' : 'warn'}>
          {answer.answer}
          {answer.llm_note ? ` ${answer.llm_note}` : ''}
        </Notice>
      ) : null}

      {hits && hits.length === 0 && !error ? (
        <Card>
          <CardContent>
            <p className="text-sm text-muted-foreground">没有找到对应条文。</p>
          </CardContent>
        </Card>
      ) : null}

      {hits && hits.length > 0 ? (
        <div className="flex flex-col gap-3">
          {hits.map((hit) => (
            <Card key={`${hit.path}-${hit.heading}`}>
              <CardContent className="flex flex-col gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  <Badge variant="secondary">{sourceLabel(hit.source)}</Badge>
                  <strong>{hit.heading || hit.title}</strong>
                </div>
                <p className="text-sm text-muted-foreground">{hit.title}</p>
                <p className="text-sm">{hit.excerpt}</p>
                <p className="text-xs text-muted-foreground">{hit.path}</p>
              </CardContent>
            </Card>
          ))}
        </div>
      ) : null}
    </div>
  )
}

function sourceLabel(source: string): string {
  if (source === 'keeper') return '守秘人规则书'
  if (source === 'investigator') return '调查员手册'
  return '说明'
}
