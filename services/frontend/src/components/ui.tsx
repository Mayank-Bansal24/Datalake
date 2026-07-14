'use client'
import { useState, useCallback } from 'react'
import { CheckCircle, XCircle, X } from 'lucide-react'

interface Toast {
  type: 'success' | 'error'
  message: string
}

interface FormWrapperProps {
  title: string
  description?: string
  onSubmit: (data: unknown) => Promise<unknown>
  children: (props: { register: unknown; errors: unknown; isSubmitting: boolean }) => React.ReactNode
  successMessage?: string
}

export function useToast() {
  const [toast, setToast] = useState<Toast | null>(null)

  const showToast = useCallback((type: 'success' | 'error', message: string) => {
    setToast({ type, message })
    setTimeout(() => setToast(null), 4000)
  }, [])

  const ToastUI = toast ? (
    <div className={`fixed bottom-6 right-6 z-50 flex items-center gap-3 px-4 py-3 rounded-xl border shadow-2xl animate-slide-up
      ${toast.type === 'success'
        ? 'bg-emerald-950 border-emerald-500/30 text-emerald-300'
        : 'bg-red-950 border-red-500/30 text-red-300'
      }`}
    >
      {toast.type === 'success'
        ? <CheckCircle className="w-5 h-5 text-emerald-400 flex-shrink-0" />
        : <XCircle className="w-5 h-5 text-red-400 flex-shrink-0" />
      }
      <span className="text-sm font-medium">{toast.message}</span>
      <button onClick={() => setToast(null)} className="ml-2 text-current opacity-60 hover:opacity-100">
        <X className="w-4 h-4" />
      </button>
    </div>
  ) : null

  return { showToast, ToastUI }
}

interface ProgressBarProps {
  value: number   // 0-1
  color?: 'purple' | 'blue' | 'emerald' | 'amber' | 'red'
  showLabel?: boolean
}

const barColor = {
  purple: 'bg-purple-500',
  blue: 'bg-blue-500',
  emerald: 'bg-emerald-500',
  amber: 'bg-amber-500',
  red: 'bg-red-500',
}

export function ProgressBar({ value, color = 'purple', showLabel = true }: ProgressBarProps) {
  const pct = Math.min(100, Math.max(0, value * 100))
  return (
    <div className="flex items-center gap-2">
      <div className="flex-1 h-1.5 bg-white/10 rounded-full overflow-hidden">
        <div
          className={`h-full rounded-full transition-all duration-500 ${barColor[color]}`}
          style={{ width: `${pct}%` }}
        />
      </div>
      {showLabel && <span className="text-xs text-slate-400 w-10 text-right">{pct.toFixed(1)}%</span>}
    </div>
  )
}

export function PageHeader({ title, subtitle, children }: { title: string; subtitle?: string; children?: React.ReactNode }) {
  return (
    <div className="flex items-start justify-between mb-6">
      <div>
        <h1 className="text-3xl font-extrabold tracking-tight text-transparent bg-clip-text bg-gradient-to-r from-white via-slate-200 to-slate-400">{title}</h1>
        {subtitle && <p className="text-slate-400 text-xs font-medium tracking-wide mt-1.5">{subtitle}</p>}
      </div>
      {children}
    </div>
  )
}

export function LoadingSpinner() {
  return (
    <div className="flex items-center justify-center py-16">
      <div className="w-8 h-8 border-2 border-purple-600 border-t-transparent rounded-full animate-spin" />
    </div>
  )
}

export function ErrorMessage({ message }: { message: string }) {
  return (
    <div className="flex items-center gap-3 p-4 bg-red-950/50 border border-red-500/20 rounded-xl text-red-400 text-sm">
      <XCircle className="w-5 h-5 flex-shrink-0" />
      {message}
    </div>
  )
}
