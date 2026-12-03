import type { ReactNode } from 'react'
import { cn } from 'cn'
import { Button } from '@/components/ui/button'
import { Checkbox } from '@/components/ui/checkbox'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select'
import { Alert, AlertDescription } from '@/components/ui/alert'

export function PageIntro({
  kicker,
  title,
  children,
  className,
}: {
  kicker: string
  title: string
  children: ReactNode
  className?: string
}) {
  return (
    <header className={cn('space-y-2', className)}>
      <p className="text-xs tracking-[0.3em] text-primary/80">{kicker}</p>
      <h1 className="font-title text-3xl font-light tracking-[0.08em] md:text-4xl">{title}</h1>
      <p className="max-w-xl text-sm leading-relaxed text-muted-foreground">{children}</p>
    </header>
  )
}

export function Field({ label, hint, children }: { label: string; hint?: string; children: ReactNode }) {
  return (
    <div className="grid gap-1.5">
      <Label>{label}</Label>
      {children}
      {hint ? <p className="text-xs text-muted-foreground">{hint}</p> : null}
    </div>
  )
}

export function Choice({
  label,
  value,
  onChange,
  options,
}: {
  label: string
  value: string
  onChange: (value: string) => void
  options: Array<{ value: string; label: string }>
}) {
  return (
    <Select value={value} onValueChange={onChange}>
      <SelectTrigger aria-label={label} className="w-full">
        <SelectValue />
      </SelectTrigger>
      <SelectContent>
        {options.map((item) => (
          <SelectItem key={item.value} value={item.value}>
            {item.label}
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  )
}

export function CheckRow({
  checked,
  onChange,
  children,
}: {
  checked: boolean
  onChange: (checked: boolean) => void
  children: ReactNode
}) {
  return (
    <label className="flex items-start gap-2 text-sm">
      <Checkbox checked={checked} onCheckedChange={(value) => onChange(value === true)} />
      <span className="leading-snug">{children}</span>
    </label>
  )
}

export function Notice({ tone, children }: { tone: 'error' | 'ok' | 'warn'; children: ReactNode }) {
  return (
    <Alert variant={tone === 'error' ? 'destructive' : 'default'}>
      <AlertDescription>{children}</AlertDescription>
    </Alert>
  )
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
    <div className="flex items-center gap-2">
      <Button type="button" variant="outline" size="icon" aria-label={`${label}减少`} disabled={value <= min} onClick={() => set(value - 1)}>
        −
      </Button>
      <Input
        className="w-20"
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
      <Button
        type="button"
        variant="outline"
        size="icon"
        aria-label={`${label}增加`}
        disabled={max !== undefined && value >= max}
        onClick={() => set(value + 1)}
      >
        +
      </Button>
    </div>
  )
}

export function Metric({ label, value }: { label: string; value: ReactNode }) {
  return (
    <div className="rounded-md border border-border px-3 py-2">
      <p className="text-xs text-muted-foreground">{label}</p>
      <p className="text-sm font-medium">{value}</p>
    </div>
  )
}
