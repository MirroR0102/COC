import { useEffect, useState } from 'react'
import { NavLink, Route, Routes } from 'react-router-dom'
import { cn } from 'cn'
import { authToken, currentAccount, subscribeAuth } from './api/client'
import Create from './pages/Create'
import Game from './pages/Game'
import Lobby from './pages/Lobby'
import Rules from './pages/Rules'
import Scenarios from './pages/Scenarios'

const LINKS = [
  { to: '/', label: '大厅', end: true },
  { to: '/create', label: '建卡', end: false },
  { to: '/scenarios', label: '剧本', end: false },
  { to: '/rules', label: '检索', end: false },
  { to: '/game', label: '跑团', end: false },
]

export default function App() {
  return (
    <div className="min-h-screen">
      <header className="border-b border-border">
        <div className="mx-auto flex w-full max-w-5xl flex-col gap-3 px-4 py-4 sm:flex-row sm:items-end sm:justify-between">
          <div className="space-y-1">
            <p className="text-sm tracking-wide text-primary">旧日低语</p>
            <p className="text-xs text-muted-foreground">骰点只在服务端落下</p>
            <AuthNote />
          </div>
          <nav className="flex flex-wrap gap-1">
            {LINKS.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                className={({ isActive }) =>
                  cn(
                    'rounded-md px-3 py-1.5 text-sm',
                    isActive ? 'bg-secondary text-foreground' : 'text-muted-foreground hover:bg-muted hover:text-foreground',
                  )
                }
              >
                {item.label}
              </NavLink>
            ))}
          </nav>
        </div>
      </header>
      <main className="mx-auto flex w-full max-w-5xl flex-col gap-6 px-4 py-8">
        <Routes>
          <Route path="/" element={<Lobby />} />
          <Route path="/create" element={<Create />} />
          <Route path="/scenarios" element={<Scenarios />} />
          <Route path="/scenarios/:id" element={<Scenarios />} />
          <Route path="/rules" element={<Rules />} />
          <Route path="/game" element={<Game />} />
        </Routes>
      </main>
    </div>
  )
}

function AuthNote() {
  const [name, setName] = useState('')

  useEffect(() => {
    let cancelled = false
    const load = () => {
      if (!authToken()) {
        if (!cancelled) setName('')
        return
      }
      currentAccount()
        .then((body) => {
          if (!cancelled) setName(body.user.username)
        })
        .catch(() => {
          if (!cancelled) setName('')
        })
    }
    load()
    const stop = subscribeAuth(load)
    return () => {
      cancelled = true
      stop()
    }
  }, [])

  if (!name) return null
  return <p className="text-xs text-muted-foreground">已登录 · {name}</p>
}
