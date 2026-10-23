import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import {
  authToken,
  cloneSession,
  createSession,
  currentAccount,
  deleteSession,
  getHealth,
  listScenarios,
  listSessions,
  loginAccount,
  logoutAccount,
  registerAccount,
  subscribeAuth,
  updateSession,
  type AuthUser,
  type Health,
  type ScenarioSummary,
  type SessionSummary,
} from '../api/client'
import { Field, Metric, Notice, PageIntro } from '../components/fields'
import { INVESTIGATOR_KEY } from '../create/model'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from '@/components/ui/dialog'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import { Input } from '@/components/ui/input'
import { Skeleton } from '@/components/ui/skeleton'

export default function Lobby() {
  const [health, setHealth] = useState<Health | null>(null)
  const [error, setError] = useState('')
  const [scenarioId, setScenarioId] = useState<string | null>(null)
  const [authEpoch, setAuthEpoch] = useState(0)

  useEffect(() => subscribeAuth(() => setAuthEpoch((value) => value + 1)), [])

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
  const storage = health?.mysql === 'ok' ? 'mysql' : 'file'

  return (
    <div className="flex flex-col gap-4">
      <PageIntro kicker="大厅" title="旧日低语">
        创建调查员，选一本原创短篇，或直接开始由规则引擎结算的跑团。骰点和技能点都在服务端计算。
      </PageIntro>

      {error ? <Notice tone="error">后端未就绪：{error}。入口仍可打开，但掷骰和建卡会失败。</Notice> : null}
      {!error && health && !ready ? <Notice tone="warn">服务已应答，但规则库目录不齐。建卡与跑团可能无法按书结算。</Notice> : null}

      <div className="grid gap-3 sm:grid-cols-3">
        <Entry to="/create" title="创建调查员" text="掷属性、看派生值、按职业分配技能点。确认后可写入本机会话。" />
        <Entry to="/game" title="开始跑团" text="提交行动后，若需要检定，会先停下等你掷骰，再给出叙事。" />
        <Entry to="/rules" title="查阅规则" text="按词检索守秘人规则书和调查员手册的章节摘录。不在这里结算。" />
      </div>

      <AccountBar storage={storage} />
      <ScenarioPicker selected={scenarioId} onSelect={setScenarioId} />
      <SessionsPanel scenarioId={scenarioId} authEpoch={authEpoch} storage={storage} />

      <Card>
        <CardHeader>
          <CardTitle>服务状态</CardTitle>
        </CardHeader>
        <CardContent className="flex flex-col gap-3">
          {!health && !error ? <Skeleton className="h-16 w-full" /> : null}
          {health ? (
            <div className="grid gap-2 sm:grid-cols-3">
              <Metric label="阶段" value={health.stage} />
              <Metric label="状态" value={health.status} />
              <Metric label="规则库" value={rulebookReady ? '齐全' : '缺失'} />
              <Metric label="模型 / 数据库 / 向量" value={`${health.llm} / ${health.mysql} / ${health.chroma}`} />
              <Metric label="账号" value={health.auth === 'mysql' ? 'MySQL' : health.auth === 'file' ? '本地文件' : health.auth || '—'} />
              <Metric label="条文检索" value={health.knowledge?.ready ? `就绪 · ${health.knowledge.files} 个文件` : '未就绪'} />
            </div>
          ) : null}
          {health ? <p className="text-xs text-muted-foreground">规则目录：{health.rulebook.root}</p> : null}
        </CardContent>
      </Card>
    </div>
  )
}

function Entry({ to, title, text }: { to: string; title: string; text: string }) {
  return (
    <Link to={to} className="block">
      <Card className="h-full transition-colors hover:bg-muted/40">
        <CardHeader>
          <CardTitle className="text-base">{title}</CardTitle>
        </CardHeader>
        <CardContent>
          <p className="text-sm text-muted-foreground">{text}</p>
        </CardContent>
      </Card>
    </Link>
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
    <Card>
      <CardHeader className="flex-row items-center justify-between">
        <CardTitle>剧本</CardTitle>
        <Link to="/scenarios" className="text-sm text-primary underline-offset-4 hover:underline">
          阅读目录
        </Link>
      </CardHeader>
      <CardContent className="flex flex-col gap-3">
        <p className="text-sm text-muted-foreground">两篇都是原创教学短篇，不是市售模组。选中后可以写入已有会话，或跟着建卡摘要一起开跑。检定仍要在跑团里掷骰。</p>
        {error ? <Notice tone="error">{error}</Notice> : null}
        {!error && rows.length === 0 ? <Skeleton className="h-16 w-full" /> : null}
        <div className="grid gap-3 sm:grid-cols-2">
          {rows.map((row) => (
            <button
              key={row.id}
              type="button"
              aria-pressed={selected === row.id}
              onClick={() => onSelect(row.id)}
              className={`rounded-md border px-3 py-3 text-left ${selected === row.id ? 'border-primary bg-accent/40' : 'border-border hover:bg-muted/40'}`}
            >
              <strong className="block text-sm">{row.title}</strong>
              <p className="mt-1 text-xs text-muted-foreground">
                {row.era}
                {row.tags.length ? ` · ${row.tags.join(' / ')}` : ''}
              </p>
              <span className="mt-2 block text-sm text-muted-foreground">{row.blurb}</span>
            </button>
          ))}
        </div>
      </CardContent>
    </Card>
  )
}

function AccountBar({ storage }: { storage: 'mysql' | 'file' }) {
  const [user, setUser] = useState<AuthUser | null>(null)
  const [ready, setReady] = useState(() => !authToken())
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    let cancelled = false
    const load = () => {
      if (!authToken()) {
        if (!cancelled) {
          setUser(null)
          setReady(true)
        }
        return
      }
      currentAccount()
        .then((body) => {
          if (!cancelled) setUser(body.user)
        })
        .catch(() => {
          if (!cancelled) setUser(null)
        })
        .finally(() => {
          if (!cancelled) setReady(true)
        })
    }
    load()
    const stop = subscribeAuth(load)
    return () => {
      cancelled = true
      stop()
    }
  }, [])

  async function enter(register: boolean) {
    setBusy(true)
    setError('')
    try {
      if (register) await registerAccount(username.trim(), password)
      await loginAccount(username.trim(), password)
      setPassword('')
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : '登录失败')
    } finally {
      setBusy(false)
    }
  }

  if (!ready) {
    return (
      <Card>
        <CardContent>
          <p className="text-sm text-muted-foreground">正在确认登录。</p>
        </CardContent>
      </Card>
    )
  }

  if (user) {
    return (
      <Card>
        <CardHeader className="flex-row items-center justify-between">
          <CardTitle>已登录 · {user.username}</CardTitle>
          <Button
            variant="secondary"
            disabled={busy}
            onClick={() => {
              setBusy(true)
              void logoutAccount()
                .catch((err: unknown) => setError(err instanceof Error ? err.message : '退出失败'))
                .finally(() => setBusy(false))
            }}
          >
            退出
          </Button>
        </CardHeader>
        <CardContent className="flex flex-col gap-3">
          <p className="text-sm text-muted-foreground">下面只列出这个账号的会话。退出后才会再看到没有主人的旧会话。骰点仍然不用登录。</p>
          {error ? <Notice tone="error">{error}</Notice> : null}
        </CardContent>
      </Card>
    )
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>本机账号</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-3">
        <p className="text-sm text-muted-foreground">
          {storage === 'mysql'
            ? '账号在本机 MySQL 里。不登录也可以掷骰、建卡和检索。'
            : '账号存在这台电脑的文件里。数据库没打开时不会连库。不登录也可以掷骰、建卡和检索，并看到没有主人的旧会话。'}
        </p>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field label="用户名">
            <Input value={username} autoComplete="username" onChange={(event) => setUsername(event.target.value)} />
          </Field>
          <Field label="密码" hint="至少 8 位。密码不会明文保存。">
            <Input type="password" value={password} autoComplete="current-password" onChange={(event) => setPassword(event.target.value)} />
          </Field>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button disabled={busy} onClick={() => void enter(false)}>
            登录
          </Button>
          <Button variant="secondary" disabled={busy} onClick={() => void enter(true)}>
            注册
          </Button>
        </div>
        {error ? <Notice tone="error">{error}</Notice> : null}
      </CardContent>
    </Card>
  )
}

function SessionsPanel({ scenarioId, authEpoch, storage }: { scenarioId: string | null; authEpoch: number; storage: 'mysql' | 'file' }) {
  const navigate = useNavigate()
  const [rows, setRows] = useState<SessionSummary[]>([])
  const [titles, setTitles] = useState<Record<string, string>>({})
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [busy, setBusy] = useState(false)
  const [pendingDelete, setPendingDelete] = useState<SessionSummary | null>(null)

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
  }, [authEpoch])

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
    <Card>
      <CardHeader className="flex-row items-center justify-between gap-3">
        <CardTitle>本机会话</CardTitle>
        <Button
          variant="secondary"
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
      </CardHeader>
      <CardContent className="flex flex-col gap-3">
        <p className="text-sm text-muted-foreground">
          {storage === 'mysql' ? '会话写在本机 MySQL 里。' : '会话仍是这台电脑上的 JSON 文件。'}
          {authToken() ? '当前只显示你的会话。' : '当前只显示没有主人的会话。'}
          保存不会把生命改高。
          {scenarioId ? ` 当前选中的剧本是 ${titles[scenarioId] ?? scenarioId}。` : ''}
        </p>
        {error ? <Notice tone="error">{error}</Notice> : null}
        {notice ? <Notice tone="ok">{notice}</Notice> : null}
        {rows.length === 0 ? <p className="text-sm text-muted-foreground">{authToken() ? '这个账号还没有会话。' : '还没有无主会话。'}</p> : null}
        {rows.map((row) => (
          <article key={row.id} className="flex flex-wrap items-center justify-between gap-3 border-t border-border pt-3">
            <div>
              <strong className="text-sm">{row.name}</strong>
              <p className="text-xs text-muted-foreground">
                生命 {row.hp ?? '—'} · 理智 {row.san ?? '—'}
                {row.scenario_id ? ` · ${titles[row.scenario_id] ?? row.scenario_id}` : ''}
                {row.pending ? ' · 有待掷' : ''}
              </p>
            </div>
            <div className="flex flex-wrap gap-2">
              <Button variant="secondary" size="sm" disabled={busy} onClick={() => navigate(`/game?session=${row.id}`)}>
                加载
              </Button>
              {scenarioId ? (
                <Button
                  variant="secondary"
                  size="sm"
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
              <DropdownMenu>
                <DropdownMenuTrigger asChild>
                  <Button variant="outline" size="sm" disabled={busy}>
                    更多
                  </Button>
                </DropdownMenuTrigger>
                <DropdownMenuContent align="end">
                  <DropdownMenuItem
                    onClick={() =>
                      void run(async () => {
                        await cloneSession(row.id, 'full')
                        setNotice(`已克隆整场「${row.name}」，包含待掷和记录。`)
                      })
                    }
                  >
                    克隆整场
                  </DropdownMenuItem>
                  <DropdownMenuItem
                    onClick={() =>
                      void run(async () => {
                        await cloneSession(row.id, 'investigator')
                        setNotice(`已按角色快照克隆「${row.name}」，进行中的回合没有带上。`)
                      })
                    }
                  >
                    只克隆角色
                  </DropdownMenuItem>
                  <DropdownMenuSeparator />
                  <DropdownMenuItem onClick={() => setPendingDelete(row)}>删除</DropdownMenuItem>
                </DropdownMenuContent>
              </DropdownMenu>
            </div>
          </article>
        ))}
      </CardContent>
      <Dialog open={pendingDelete !== null} onOpenChange={(open) => { if (!open) setPendingDelete(null) }}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>删除会话</DialogTitle>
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
                  setNotice('会话已删除。')
                })
              }}
            >
              删除
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </Card>
  )
}

type InvestigatorDerived = Record<string, unknown>
