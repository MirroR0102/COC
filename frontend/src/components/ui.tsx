import type { ButtonHTMLAttributes, InputHTMLAttributes, ReactNode } from 'react'

type ButtonTone = 'primary' | 'secondary' | 'danger' | 'ghost'

export function Button({
  tone = 'primary',
  roll = false,
  waiting = false,
  className = '',
  children,
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & {
  tone?: ButtonTone
  roll?: boolean
  waiting?: boolean
}) {
  const classes = ['btn', `btn-${tone}`, roll ? 'btn-roll' : '', waiting ? 'is-waiting' : '', className]
    .filter(Boolean)
    .join(' ')
  return (
    <button className={classes} {...props}>
      {children}
    </button>
  )
}

export function Banner({
  tone,
  children,
}: {
  tone: 'error' | 'ok' | 'warn'
  children: ReactNode
}) {
  return <div className={`banner banner-${tone}`}>{children}</div>
}

export function Spinner({ label = '正在处理' }: { label?: string }) {
  return (
    <span className="spinner" role="status">
      <span className="spinner-mark" aria-hidden="true" />
      {label}
    </span>
  )
}

export function Skeleton({ lines = 3 }: { lines?: number }) {
  return (
    <div className="skeleton" aria-hidden="true">
      {Array.from({ length: lines }, (_, index) => (
        <span key={index} />
      ))}
    </div>
  )
}

export function Badge({ children }: { children: ReactNode }) {
  return <span className="badge">{children}</span>
}

export function Field({
  label,
  hint,
  children,
}: {
  label: string
  hint?: string
  children: ReactNode
}) {
  return (
    <label className="field">
      <span className="field-label">{label}</span>
      {children}
      {hint ? <span className="field-hint">{hint}</span> : null}
    </label>
  )
}

export function TextInput(props: InputHTMLAttributes<HTMLInputElement>) {
  return <input className="input" {...props} />
}

export function NumberStepper({
  value,
  onChange,
  min = 0,
  max,
  label,
}: {
  value: number
  onChange: (value: number) => void
  min?: number
  max?: number
  label: string
}) {
  const set = (next: number) => {
    if (!Number.isInteger(next)) return
    if (next < min) return
    if (max !== undefined && next > max) return
    onChange(next)
  }
  return (
    <span className="stepper">
      <button type="button" className="btn btn-ghost stepper-btn" aria-label={`${label}减少`} onClick={() => set(value - 1)} disabled={value <= min}>
        −
      </button>
      <input
        className="input stepper-input"
        type="number"
        aria-label={label}
        min={min}
        max={max}
        value={value}
        onChange={(event) => {
          if (event.target.value === '') {
            onChange(min)
            return
          }
          const next = Number(event.target.value)
          if (Number.isInteger(next)) set(next)
        }}
      />
      <button
        type="button"
        className="btn btn-ghost stepper-btn"
        aria-label={`${label}增加`}
        onClick={() => set(value + 1)}
        disabled={max !== undefined && value >= max}
      >
        +
      </button>
    </span>
  )
}
