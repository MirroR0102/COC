import { useState } from 'react'
import { askKnowledge, searchKnowledge, type KnowledgeAsk, type KnowledgeHit } from '../api/client'
import { Badge, Banner, Button, Field, Spinner, TextInput } from '../components/ui'

const SOURCES = [
  { id: 'all', label: '全部' },
  { id: 'keeper', label: '守秘人规则书' },
  { id: 'investigator', label: '调查员手册' },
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
    <div className="stack">
      <header className="page-head">
        <p className="kicker">检索</p>
        <h1>规则条文</h1>
        <p className="lede">从本机的守秘人规则书和调查员手册切块里查找句子。这里不掷骰，也不改生命、理智或技能点。</p>
      </header>

      <section className="card stack">
        <div className="form-grid">
          <Field label="要查的词" hint="例如伤害加值、本职技能、战技">
            <TextInput
              value={query}
              aria-label="要查的词"
              onChange={(event) => setQuery(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === 'Enter') void runSearch()
              }}
            />
          </Field>
          <Field label="来源">
            <select className="input" aria-label="来源" value={source} onChange={(event) => setSource(event.target.value)}>
              {SOURCES.map((item) => (
                <option key={item.id} value={item.id}>
                  {item.label}
                </option>
              ))}
            </select>
          </Field>
        </div>
        <label className="check">
          <input type="checkbox" checked={useModel} onChange={(event) => setUseModel(event.target.checked)} />
          用模型根据摘录归纳（默认关闭；没有密钥时不会假装已经调用）
        </label>
        <div className="row">
          <Button onClick={() => void runSearch()} disabled={busy}>
            {busy ? '检索中' : '检索'}
          </Button>
          {busy ? <Spinner label="正在查阅章节" /> : null}
        </div>
      </section>

      {error ? <Banner tone="error">{error}</Banner> : null}
      {answer ? (
        <Banner tone={answer.llm_used ? 'ok' : 'warn'}>
          {answer.answer}
          {answer.llm_note ? ` ${answer.llm_note}` : ''}
        </Banner>
      ) : null}

      {hits && hits.length === 0 && !error ? (
        <section className="card empty">
          <p>没有找到对应条文。</p>
        </section>
      ) : null}

      {hits && hits.length > 0 ? (
        <div className="stack">
          {hits.map((hit) => (
            <article key={`${hit.path}-${hit.heading}`} className="card hit">
              <div className="hit-meta">
                <Badge>{sourceLabel(hit.source)}</Badge>
                <strong>{hit.heading || hit.title}</strong>
              </div>
              <p className="quiet">{hit.title}</p>
              <p>{hit.excerpt}</p>
              <p className="path">{hit.path}</p>
            </article>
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
