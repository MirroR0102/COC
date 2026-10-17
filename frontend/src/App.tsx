import { NavLink, Route, Routes } from 'react-router-dom'
import Create from './pages/Create'
import Game from './pages/Game'
import Lobby from './pages/Lobby'
import Rules from './pages/Rules'
import Scenarios from './pages/Scenarios'

export default function App() {
  return (
    <div className="shell">
      <header className="topbar">
        <div className="brand-block">
          <p className="brand">旧日低语</p>
          <p className="brand-note">骰点只在服务端落下</p>
        </div>
        <nav>
          <NavLink to="/" end>
            大厅
          </NavLink>
          <NavLink to="/create">建卡</NavLink>
          <NavLink to="/scenarios">剧本</NavLink>
          <NavLink to="/rules">检索</NavLink>
          <NavLink to="/game">跑团</NavLink>
        </nav>
      </header>
      <main>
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
