import { useEffect, useState } from 'react'
import {
  authToken,
  currentAccount,
  loginAccount,
  logoutAccount,
  registerAccount,
  subscribeAuth,
  type AuthUser,
} from '../api/client'
import { Field, Notice } from './fields'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Sheet, SheetContent, SheetDescription, SheetHeader, SheetTitle, SheetTrigger } from '@/components/ui/sheet'

/** 玩家界面不展示接口原文。网络层的失败说成「连不上」，其余用调用方给的话。 */
function friendly(err: unknown, fallback: string): string {
  if (err instanceof TypeError) return '暂时连不上服务。现在还不能登录。'
  return fallback
}

/** 顶栏右侧的账户入口。登录、注册、退出都在这里，不占大厅正文。 */
export default function AccountMenu() {
  const [open, setOpen] = useState(false)
  const [user, setUser] = useState<AuthUser | null>(null)
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    let cancelled = false
    const load = () => {
      if (!authToken()) {
        if (!cancelled) setUser(null)
        return
      }
      currentAccount()
        .then((body) => {
          if (!cancelled) setUser(body.user)
        })
        .catch(() => {
          if (!cancelled) setUser(null)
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
    const name = username.trim()
    if (!name || !password) {
      setError('请填写用户名和密码。')
      return
    }
    if (register && password.length < 8) {
      setError('密码至少 8 位。')
      return
    }
    setBusy(true)
    setError('')
    try {
      if (register) await registerAccount(name, password)
      await loginAccount(name, password)
      setPassword('')
      setOpen(false)
    } catch (err: unknown) {
      setError(
        friendly(err, register ? '注册没有成功。这个用户名可能已经有人用了。' : '登录没有成功。请检查用户名和密码。'),
      )
    } finally {
      setBusy(false)
    }
  }

  async function leave() {
    setBusy(true)
    setError('')
    try {
      await logoutAccount()
      setOpen(false)
    } catch (err: unknown) {
      setError(friendly(err, '退出没有成功，请再试一次。'))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Sheet open={open} onOpenChange={setOpen}>
      <SheetTrigger asChild>
        <Button variant="outline" size="sm" className="font-normal tracking-wide">
          {user ? `已登录 · ${user.username}` : '登录'}
        </Button>
      </SheetTrigger>
      <SheetContent>
        <SheetHeader>
          <SheetTitle className="font-title text-lg">{user ? '账户' : '登录'}</SheetTitle>
          <SheetDescription>
            {user ? '你的调查记录保存在这个账号下。' : '不登录也可以建卡、检索和掷骰。登录后可以看到你自己的调查记录。'}
          </SheetDescription>
        </SheetHeader>
        <div className="flex flex-col gap-4 px-4 pb-6">
          {user ? (
            <>
              <p className="text-sm">已登录 · {user.username}</p>
              <Button variant="secondary" disabled={busy} onClick={() => void leave()}>
                退出登录
              </Button>
            </>
          ) : (
            <>
              <Field label="用户名">
                <Input value={username} autoComplete="username" onChange={(event) => setUsername(event.target.value)} />
              </Field>
              <Field label="密码" hint="至少 8 位。密码不会明文保存。">
                <Input
                  type="password"
                  value={password}
                  autoComplete="current-password"
                  onChange={(event) => setPassword(event.target.value)}
                  onKeyDown={(event) => {
                    if (event.key === 'Enter') void enter(false)
                  }}
                />
              </Field>
              <div className="flex gap-2">
                <Button disabled={busy} onClick={() => void enter(false)}>
                  登录
                </Button>
                <Button variant="secondary" disabled={busy} onClick={() => void enter(true)}>
                  注册并登录
                </Button>
              </div>
            </>
          )}
          {error ? <Notice tone="error">{error}</Notice> : null}
        </div>
      </SheetContent>
    </Sheet>
  )
}
