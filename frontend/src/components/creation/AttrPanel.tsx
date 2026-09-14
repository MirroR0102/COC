import { useState } from 'react'
import {
  ageAdjust,
  generateAttributes,
  rollOneAttr,
  type CreationMeta,
  type DerivedValues,
} from '../../api/client'

const METHODS: { key: string; label: string; hint: string }[] = [
  { key: 'roll', label: '掷骰', hint: '力量/体质/敏捷/外貌/意志 = 3D6×5；体型/智力/教育 = (2D6+6)×5；幸运单独 3D6×5' },
  { key: 'points', label: '点数分配', hint: '八项总和 460、单项 40–90（幸运不参与分配）' },
  { key: 'quick', label: '快速数组', hint: '把 80/70/60/60/50/50/50/40 随机排列到八项' },
  { key: 'random', label: '一键随机', hint: '服务端直接生成一套合法的随机分布' },
]

function specPreview(age: number): string {
  if (age < 15) return '年龄低于 15 岁不符合调查员设定'
  if (age <= 19) return '15–19：力量/体型合计 −5，教育 −5，幸运掷两次取高'
  if (age <= 39) return '20–39：1 次教育成长检定'
  const key = Math.floor(age / 10)
  const deduct = 5 * 2 ** (key - 4)
  const checks = Math.min(4, key - 2)
  const app = (key - 3) * 5
  return `${key * 10}–${key * 10 + 9}：力量/体质/敏捷合计 −${deduct}，外貌 −${app}，${checks} 次教育成长检定`
}

interface Props {
  meta: CreationMeta
  attrs: Record<string, number>
  age: number
  derived: DerivedValues | null
  onChangeAttrs: (attrs: Record<string, number>) => void
  onChangeAge: (age: number) => void
}

export default function AttrPanel({ meta, attrs, age, derived, onChangeAttrs, onChangeAge }: Props) {
  const [method, setMethod] = useState('random')
  const [busy, setBusy] = useState(false)
  const [logs, setLogs] = useState<string[]>([])
  const [ageLogs, setAgeLogs] = useState<string[]>([])
  const [error, setError] = useState('')

  const keys = [...meta.attr_order, meta.luck_key]
  const sum = meta.attr_order.reduce((s, k) => s + (attrs[k] ?? 0), 0)
  const left = meta.point_total - sum

  const setAttr = (key: string, value: number) =>
    onChangeAttrs({ ...attrs, [key]: Math.max(1, Math.min(99, Math.round(value))) })

  const step = (key: string, delta: number) => setAttr(key, (attrs[key] ?? 0) + delta)

  const generate = async () => {
    setBusy(true)
    setError('')
    try {
      const r = await generateAttributes(method, age)
      onChangeAttrs(r.attrs)
      setLogs(r.logs)
      setAgeLogs([])
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  const reroll = async (key: string) => {
    setBusy(true)
    setError('')
    try {
      const r = await rollOneAttr(key)
      setAttr(key, r.value)
      setLogs((prev) => [...prev, r.log])
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  const adjust = async () => {
    setBusy(true)
    setError('')
    try {
      const r = await ageAdjust(attrs, age)
      onChangeAttrs(r.attrs)
      setAgeLogs(r.logs)
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="panel sec rise">
      <div className="sec-head">
        <h2 className="sec-title">属性</h2>
        <span className="sec-hint">随机数全部由服务端规则引擎生成</span>
        <div className="sec-actions">
          <button className="btn btn-sm" onClick={generate} disabled={busy}>
            {busy ? '处理中…' : '生成属性'}
          </button>
        </div>
      </div>

      <div className="method-tabs">
        {METHODS.map((m) => (
          <button
            key={m.key}
            className={`method-tab${method === m.key ? ' active' : ''}`}
            title={m.hint}
            onClick={() => setMethod(m.key)}
          >
            {m.label}
          </button>
        ))}
      </div>

      {method === 'points' && (
        <div className="pool-bar">
          <span>
            剩余可分配 <b className={left < 0 ? 'over' : ''}>{left}</b> 点（总和需恰好 460）
          </span>
          <span className="sec-hint">
            单项 {meta.point_min}–{meta.point_max}；先点「生成属性」摆到 40 起点再分配
          </span>
        </div>
      )}

      <div className="attr-grid">
        {keys.map((key) => {
          const v = attrs[key] ?? 0
          const sub = derived?.halves?.[key]
          return (
            <div className="attr-box" key={key}>
              <div className="attr-label">
                <span>{key}</span>
                <span className="attr-formula">{meta.attr_formula[key]}</span>
              </div>
              <div className="attr-mid">
                <input
                  className="attr-value"
                  type="number"
                  value={v}
                  min={1}
                  max={99}
                  onChange={(e) => setAttr(key, Number(e.target.value))}
                />
                <div className="stepper">
                  <button className="step-btn" onClick={() => step(key, -5)}>-5</button>
                  <button className="step-btn" onClick={() => step(key, -1)}>−</button>
                  <button className="step-btn" onClick={() => step(key, 1)}>＋</button>
                  <button className="step-btn" onClick={() => step(key, 5)}>+5</button>
                  {method === 'roll' && (
                    <button
                      className="step-btn"
                      title="重掷这一项"
                      onClick={() => reroll(key)}
                      disabled={busy}
                    >
                      ⟳
                    </button>
                  )}
                </div>
              </div>
              <div className="attr-sub">
                {sub ? `半值 ${sub.half} · 1/5 ${sub.fifth}` : '半值/1/5 实时计算'}
              </div>
            </div>
          )
        })}
      </div>

      <div className="pool-bar" style={{ marginTop: 14, marginBottom: 0 }}>
        <span>
          年龄 <b>{age}</b>
        </span>
        <input
          className="input"
          style={{ width: 88 }}
          type="number"
          min={15}
          max={89}
          value={age}
          onChange={(e) => onChangeAge(Number(e.target.value))}
        />
        <button className="btn btn-sm" onClick={adjust} disabled={busy}>
          应用年龄调整
        </button>
        <span className="sec-hint">{specPreview(age)}</span>
      </div>

      {ageLogs.length > 0 && (
        <div className="log-list">
          {ageLogs.map((line, i) => (
            <span className="log-line" key={i}>{line}</span>
          ))}
        </div>
      )}

      {logs.length > 0 && (
        <details style={{ marginTop: 10 }}>
          <summary className="sec-hint" style={{ cursor: 'pointer' }}>生成日志（{logs.length} 条）</summary>
          <div className="log-list">
            {logs.map((line, i) => (
              <span className="log-line" key={i}>{line}</span>
            ))}
          </div>
        </details>
      )}

      {derived && (
        <div className="derived-grid">
          <div className="derived-box"><div className="k">HP 生命值</div><div className="v">{derived.hp} / {derived.hp_max}</div></div>
          <div className="derived-box"><div className="k">重伤线</div><div className="v">{derived.hp_major}</div></div>
          <div className="derived-box"><div className="k">MP 魔法值</div><div className="v">{derived.mp} / {derived.mp_max}</div></div>
          <div className="derived-box"><div className="k">SAN 理智</div><div className="v">{derived.san} / {derived.san_max}</div></div>
          <div className="derived-box"><div className="k">MOV 移动</div><div className="v">{derived.mov}</div></div>
          <div className="derived-box"><div className="k">DB 伤害加值</div><div className="v">{derived.db}</div></div>
          <div className="derived-box"><div className="k">Build 体格</div><div className="v">{derived.build}</div></div>
        </div>
      )}

      {error && <p className="err-text" style={{ marginTop: 10 }}>{error}</p>}
    </section>
  )
}
