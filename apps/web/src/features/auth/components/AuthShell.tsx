import type { CSSProperties, ReactNode } from 'react'
import { FileSearch, ListTree, ShieldCheck, Sparkles, Quote } from 'lucide-react'

import { ThemeToggle } from '../../../components/ThemeToggle'

interface AuthShellProps {
  title: string
  description?: string
  children: ReactNode
  footer?: ReactNode
}

const POINTS = [
  { icon: Quote, title: 'Cited answers', text: 'Every claim points to the passage it came from.' },
  { icon: ShieldCheck, title: 'Checked before you see it', text: 'A reviewer verifies each claim against its sources.' },
  { icon: ListTree, title: 'A trace you can read', text: 'See each step, decision and score behind an answer.' },
]

const delay = (ms: number) => ({ '--d': `${ms}ms` }) as CSSProperties

function Brand({ size = 'md' }: { size?: 'md' | 'lg' }) {
  const big = size === 'lg'
  return (
    <div className="flex items-center gap-3">
      <span className={`flex items-center justify-center rounded-xl bg-fg-strong text-on-strong shadow-sm ${big ? 'size-11' : 'size-9'}`} aria-hidden="true"><ShieldCheck size={big ? 22 : 18} strokeWidth={2} /></span>
      <div>
        <p className="text-base font-semibold tracking-tight text-fg">Veriforge</p>
        <p className="text-[0.65rem] font-medium uppercase tracking-[0.18em] text-fg-muted">Evidence workbench</p>
      </div>
    </div>
  )
}

export function AuthShell({ title, description, children, footer }: AuthShellProps) {
  return (
    <main className="grid min-h-dvh bg-main text-fg lg:grid-cols-[minmax(0,1.15fr)_minmax(0,1fr)]">
      {/* Brand panel: large screens only, so a phone gets just the form. */}
      <aside className="force-dark relative hidden flex-col justify-between gap-8 overflow-hidden border-r border-border bg-main bg-cover bg-[position:12%_center] px-10 py-8 lg:flex xl:px-14 xl:py-8" style={{ backgroundImage: "url('/login-bg.jpg')" }} aria-label="About Veriforge">
        <div className="pointer-events-none absolute inset-0 bg-gradient-to-r from-main/45 via-main/15 to-transparent" aria-hidden="true" />
        <div className="pointer-events-none absolute inset-x-0 bottom-0 h-1/3 bg-gradient-to-t from-main/90 via-main/50 to-transparent" aria-hidden="true" />
        <div className="hero-rise relative"><Brand size="lg" /></div>
        <div className="relative">
          <h2 style={delay(120)} className="hero-rise max-w-[18ch] text-5xl font-semibold leading-[1.05] tracking-tight text-fg xl:text-6xl">Answers you can inspect.</h2>
          <p style={delay(220)} className="hero-rise mt-5 max-w-[46ch] text-base leading-7 text-fg-muted">An evidence-first workbench: ask your documents, then check the work behind every answer.</p>
          <ul className="mt-10 space-y-6">
            {POINTS.map(({ icon: Icon, title: pointTitle, text }, index) => (
              <li key={pointTitle} style={delay(320 + index * 110)} className="hero-rise flex items-start gap-3">
                <span className="mt-0.5 flex size-9 shrink-0 items-center justify-center rounded-lg border border-border bg-surface/70 text-fg backdrop-blur-sm" aria-hidden="true"><Icon size={16} strokeWidth={1.75} /></span>
                <span><span className="block text-base font-medium text-fg">{pointTitle}</span><span className="block text-sm leading-6 text-fg-muted">{text}</span></span>
              </li>
            ))}
          </ul>
        </div>
        <div style={delay(700)} className="hero-rise relative">
          <p className="flex items-center gap-2 text-xs text-fg-subtle"><FileSearch size={14} strokeWidth={1.75} aria-hidden="true" /> Built for evidence you can verify.</p>
        </div>
      </aside>

      <div className="relative flex items-center justify-center px-4 py-8 sm:px-8">
        <div className="absolute right-4 top-4 sm:right-6 sm:top-6"><ThemeToggle /></div>
        <div className="w-full max-w-[380px]">
          <div className="mb-8 lg:hidden"><Brand /></div>
          <div className="mb-6">
            <div className="mb-3 inline-flex items-center gap-1.5 rounded-full border border-border bg-sidebar px-2.5 py-1 text-[0.65rem] font-medium uppercase tracking-[0.12em] text-fg-muted"><Sparkles size={12} strokeWidth={1.75} className="text-fg" aria-hidden="true" /> Secure access</div>
            <h1 className="text-3xl font-semibold tracking-tight text-fg">{title}</h1>
            {description && <p className="mt-2 text-sm leading-6 text-fg-muted">{description}</p>}
          </div>
          {children}
          {footer && <div className="mt-6 text-center text-xs text-fg-muted">{footer}</div>}
        </div>
      </div>
    </main>
  )
}
