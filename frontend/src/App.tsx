import { NavLink, Outlet, Route, Routes } from 'react-router-dom'
import { cn } from 'cn'
import AccountMenu from './components/AccountMenu'
import Create from './pages/Create'
import Game from './pages/Game'
import Lobby from './pages/Lobby'
import Rules from './pages/Rules'
import Scenarios from './pages/Scenarios'

/** 全站唯一的导航表。新页面只在这里加一行，不留空入口。 */
const LINKS = [
  { to: '/', label: '大厅', end: true },
  { to: '/create', label: '建卡', end: false },
  { to: '/scenarios', label: '剧本', end: false },
  { to: '/rules', label: '检索', end: false },
  { to: '/game', label: '跑团', end: false },
]

function TopBar() {
  return (
    <header className="sticky top-0 z-30 border-b border-border/70 bg-background/80 backdrop-blur">
      <div className="mx-auto grid w-full max-w-6xl grid-cols-[1fr_auto] items-center gap-x-4 gap-y-1 px-4 py-2.5 md:grid-cols-[1fr_auto_1fr]">
        <NavLink to="/" className="font-title text-base tracking-[0.2em] text-primary">
          旧日低语
        </NavLink>
        <nav className="order-last col-span-2 flex justify-center gap-1 md:order-none md:col-span-1">
          {LINKS.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              className={({ isActive }) =>
                cn(
                  'border-b px-3 py-1.5 text-sm transition-colors',
                  isActive
                    ? 'border-primary text-foreground'
                    : 'border-transparent text-muted-foreground hover:text-foreground',
                )
              }
            >
              {item.label}
            </NavLink>
          ))}
        </nav>
        <div className="flex justify-end">
          <AccountMenu />
        </div>
      </div>
    </header>
  )
}

/** 大厅以外的页面：保持原来的内容宽度和间距。 */
function PageFrame() {
  return (
    <main className="mx-auto flex w-full max-w-5xl flex-col gap-6 px-4 py-8">
      <Outlet />
    </main>
  )
}

/** 跑团页两栏较满，内容区稍宽；其他页面仍用 PageFrame。 */
function WidePageFrame() {
  return (
    <main className="mx-auto flex w-full max-w-6xl flex-col gap-6 px-4 py-8">
      <Outlet />
    </main>
  )
}

export default function App() {
  return (
    <div className="min-h-screen">
      <TopBar />
      <Routes>
        <Route path="/" element={<Lobby />} />
        <Route element={<PageFrame />}>
          <Route path="/create" element={<Create />} />
          <Route path="/scenarios" element={<Scenarios />} />
          <Route path="/scenarios/:id" element={<Scenarios />} />
          <Route path="/rules" element={<Rules />} />
        </Route>
        <Route element={<WidePageFrame />}>
          <Route path="/game" element={<Game />} />
        </Route>
      </Routes>
    </div>
  )
}
