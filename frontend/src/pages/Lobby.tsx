import { useEffect, useMemo, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import {
  cloneSession,
  createSession,
  deleteSession,
  getHealth,
  listScenarios,
  listSessions,
  subscribeAuth,
  updateSession,
  type Health,
  type ScenarioSummary,
  type SessionSummary,
} from '../api/client'
import { Choice, Notice } from '../components/fields'
import { INVESTIGATOR_KEY } from '../create/model'
import { Button } from '@/components/ui/button'
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import { Skeleton } from '@/components/ui/skeleton'

const NO_SCENARIO = '__none'

/** 可以直接给玩家看的失败原因。其余错误一律说成「请稍后再试」，不露接口原文。 */
class Friendly extends Error {}

function playerMessage(err: unknown, fallback = '操作没有成功，请稍后再试。'): string {
  return err instanceof Friendly ? err.message : fallback
}

function sessionMeta(row: SessionSummary, titles: Record<string, string>): string {
  const parts: string[] = []
  parts.push(row.scenario_id ? (titles[row.scenario_id] ?? '未命名剧本') : '还没选剧本')
  if (row.hp != null) parts.push(`生命 ${row.hp}`)
  if (row.san != null) parts.push(`理智 ${row.san}`)
  if (row.pending) parts.push('还有骰没掷')
  return parts.join(' · ')
}

type InvestigatorDerived = Record<string, unknown>

export default function Lobby() {
  const navigate = useNavigate()
  const [health, setHealth] = useState<Health | null>(null)
  const [unreachable, setUnreachable] = useState(false)
  const [scenarios, setScenarios] = useState<ScenarioSummary[]>([])
  const [rows, setRows] = useState<SessionSummary[] | null>(null)
  const [scenarioId, setScenarioId] = useState<string | null>(null)
  const [authEpoch, setAuthEpoch] = useState(0)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [busy, setBusy] = useState(false)
  const [pendingDelete, setPendingDelete] = useState<SessionSummary | null>(null)

  useEffect(() => subscribeAuth(() => setAuthEpoch((value) => value + 1)), [])

  useEffect(() => {
    let cancelled = false
    getHealth()
      .then((body) => {
        if (!cancelled) setHealth(body)
      })
      .catch(() => {
        if (!cancelled) setUnreachable(true)
      })
    listScenarios()
      .then((body) => {
        if (!cancelled) setScenarios(body.scenarios)
      })
      .catch(() => {
        /* 剧本目录暂时读不到时，大厅其余部分照常可用 */
      })
    return () => {
      cancelled = true
    }
  }, [])

  useEffect(() => {
    let cancelled = false
    listSessions()
      .then((body) => {
        if (!cancelled) {
          setRows(body.sessions)
          setError('')
        }
      })
      .catch(() => {
        if (!cancelled) {
          setRows([])
          setError('调查记录暂时读不到，请稍后再试。')
        }
      })
    return () => {
      cancelled = true
    }
  }, [authEpoch])

  const titles = useMemo(() => {
    const next: Record<string, string> = {}
    for (const row of scenarios) next[row.id] = row.title
    return next
  }, [scenarios])

  const latest = useMemo(() => {
    if (!rows || rows.length === 0) return null
    const waiting = rows.filter((row) => row.pending)
    const pool = waiting.length ? waiting : rows
    return [...pool].sort((a, b) => (b.updated_at ?? '').localeCompare(a.updated_at ?? ''))[0]
  }, [rows])

  const rulebookReady = Boolean(health?.rulebook.keeper && health.rulebook.investigator)
  const selectedScenario = scenarios.find((row) => row.id === scenarioId) ?? null
  const hasDraft = typeof window !== 'undefined' && Boolean(sessionStorage.getItem(INVESTIGATOR_KEY))

  async function run(task: () => Promise<void>) {
    setBusy(true)
    setError('')
    setNotice('')
    try {
      await task()
      const body = await listSessions()
      setRows(body.sessions)
    } catch (err: unknown) {
      setError(playerMessage(err))
    } finally {
      setBusy(false)
    }
  }

  async function startFromDraft() {
    const raw = sessionStorage.getItem(INVESTIGATOR_KEY)
    if (!raw) throw new Friendly('还没有刚做好的角色。请先去建卡。')
    let draft: {
      name?: string
      age?: number
      stats?: Record<string, number>
      derived?: { hp?: number; mp?: number; sanity?: number }
      sheet?: { skills?: Array<Record<string, unknown>> }
    }
    try {
      draft = JSON.parse(raw)
    } catch {
      throw new Friendly('刚做好的角色读取不了，请回到建卡重新确认。')
    }
    const hp = draft.derived?.hp
    if (typeof hp !== 'number') throw new Friendly('这位调查员还缺少生命值，请回到建卡重新确认。')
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
  }

  return (
    <div className="relative overflow-hidden">
      <div className="hall-atmosphere" aria-hidden />
      <div className="mx-auto w-full max-w-3xl px-6 pb-24 pt-14 md:pt-24">
        <section className="animate-in fade-in slide-in-from-bottom-2 duration-700">
          <p className="text-xs uppercase tracking-[0.4em] text-muted-foreground">Call of Cthulhu</p>
          <h1 className="mt-5 font-title text-6xl font-light tracking-[0.08em] md:text-8xl">旧日低语</h1>
          <p className="mt-6 max-w-xl text-base leading-relaxed text-muted-foreground">
            创建调查员，翻开一本原创短篇，在雾与低语里把线索一条条查下去。
          </p>

          {unreachable ? (
            <div className="mt-6 max-w-xl">
              <Notice tone="error">暂时连不上服务。可以先看看入口，建卡和掷骰现在会失败。</Notice>
            </div>
          ) : null}
          {!unreachable && health && !rulebookReady ? (
            <div className="mt-6 max-w-xl">
              <Notice tone="warn">规则书资料还没备齐，建卡与跑团可能无法完全按书结算。</Notice>
            </div>
          ) : null}

          <div className="mt-10 flex flex-wrap items-center gap-x-6 gap-y-3">
            {latest ? (
              <Button asChild size="lg" className="h-11 rounded-sm px-8 text-base tracking-[0.15em]">
                <Link to={`/game?session=${latest.id}`}>继续调查</Link>
              </Button>
            ) : (
              <Button asChild size="lg" className="h-11 rounded-sm px-8 text-base tracking-[0.15em]">
                <Link to="/create">创建调查员</Link>
              </Button>
            )}
            {latest ? (
              <HeroLink to="/create">创建调查员</HeroLink>
            ) : null}
            <HeroLink to="/scenarios">选择剧本</HeroLink>
            {!latest ? <HeroLink to="/game">直接进入跑团</HeroLink> : null}
          </div>
          {latest ? (
            <p className="mt-4 text-sm text-muted-foreground">
              {latest.name} · {sessionMeta(latest, titles)}
            </p>
          ) : null}
        </section>

        <section className="mt-20 border-t border-border pt-8">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="font-title text-xl font-medium tracking-[0.15em]">调查记录</h2>
            {hasDraft ? (
              <Button variant="outline" size="sm" disabled={busy} onClick={() => void run(startFromDraft)}>
                用刚做好的角色开跑
              </Button>
            ) : null}
          </div>

          {scenarios.length ? (
            <div className="mt-5 grid max-w-sm gap-1.5">
              <span className="text-xs text-muted-foreground">本次想玩的剧本</span>
              <Choice
                label="本次想玩的剧本"
                value={scenarioId ?? NO_SCENARIO}
                onChange={(value) => setScenarioId(value === NO_SCENARIO ? null : value)}
                options={[
                  { value: NO_SCENARIO, label: '先不指定' },
                  ...scenarios.map((row) => ({ value: row.id, label: row.title })),
                ]}
              />
              {selectedScenario ? <p className="text-xs leading-relaxed text-muted-foreground">{selectedScenario.blurb}</p> : null}
              <Link to="/scenarios" className="text-xs text-primary underline-offset-4 hover:underline">
                阅读剧本目录
              </Link>
            </div>
          ) : null}

          <div className="mt-6 flex flex-col gap-3">
            {error ? <Notice tone="error">{error}</Notice> : null}
            {notice ? <Notice tone="ok">{notice}</Notice> : null}
          </div>

          {rows === null ? (
            <Skeleton className="mt-6 h-16 w-full" />
          ) : rows.length === 0 ? (
            <p className="mt-6 text-sm leading-relaxed text-muted-foreground">
              还没有调查记录。先创建一位调查员，故事就从这里开始。
            </p>
          ) : (
            <div className="mt-4">
              {rows.map((row) => (
                <article
                  key={row.id}
                  className="flex flex-wrap items-center justify-between gap-3 border-b border-border/70 py-4"
                >
                  <div className="min-w-0">
                    <strong className="block text-sm font-medium">{row.name}</strong>
                    <p className="mt-1 text-xs text-muted-foreground">{sessionMeta(row, titles)}</p>
                  </div>
                  <div className="flex gap-2">
                    <Button variant="outline" size="sm" disabled={busy} onClick={() => navigate(`/game?session=${row.id}`)}>
                      加载
                    </Button>
                    <DropdownMenu>
                      <DropdownMenuTrigger asChild>
                        <Button variant="outline" size="sm" disabled={busy}>
                          更多
                        </Button>
                      </DropdownMenuTrigger>
                      <DropdownMenuContent align="end">
                        {selectedScenario ? (
                          <>
                            <DropdownMenuItem
                              onClick={() =>
                                void run(async () => {
                                  await updateSession(row.id, { scenario_id: selectedScenario.id })
                                  navigate(`/game?session=${row.id}`)
                                })
                              }
                            >
                              带上「{selectedScenario.title}」开跑
                            </DropdownMenuItem>
                            <DropdownMenuSeparator />
                          </>
                        ) : null}
                        <DropdownMenuItem
                          onClick={() =>
                            void run(async () => {
                              await cloneSession(row.id, 'full')
                              setNotice(`已复制整场「${row.name}」，包括没掷完的骰和已有记录。`)
                            })
                          }
                        >
                          复制整场
                        </DropdownMenuItem>
                        <DropdownMenuItem
                          onClick={() =>
                            void run(async () => {
                              await cloneSession(row.id, 'investigator')
                              setNotice(`已复制「${row.name}」的角色，进行中的回合没有带上。`)
                            })
                          }
                        >
                          只复制角色
                        </DropdownMenuItem>
                        <DropdownMenuSeparator />
                        <DropdownMenuItem onClick={() => setPendingDelete(row)}>删除</DropdownMenuItem>
                      </DropdownMenuContent>
                    </DropdownMenu>
                  </div>
                </article>
              ))}
            </div>
          )}
        </section>
      </div>

      <Dialog
        open={pendingDelete !== null}
        onOpenChange={(open) => {
          if (!open) setPendingDelete(null)
        }}
      >
        <DialogContent>
          <DialogHeader>
            <DialogTitle>删除这条调查记录</DialogTitle>
            <DialogDescription>删除「{pendingDelete?.name ?? ''}」后不能撤销。</DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button variant="secondary" onClick={() => setPendingDelete(null)}>
              取消
            </Button>
            <Button
              variant="destructive"
              disabled={busy || !pendingDelete}
              onClick={() => {
                const target = pendingDelete
                if (!target) return
                setPendingDelete(null)
                void run(async () => {
                  await deleteSession(target.id)
                  setNotice('调查记录已删除。')
                })
              }}
            >
              删除
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  )
}

function HeroLink({ to, children }: { to: string; children: string }) {
  return (
    <Link
      to={to}
      className="text-sm text-muted-foreground underline-offset-8 transition-colors hover:text-foreground hover:underline"
    >
      {children}
    </Link>
  )
}
