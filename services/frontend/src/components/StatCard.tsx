import clsx from 'clsx'
import { TrendingUp, TrendingDown, Minus } from 'lucide-react'

interface StatCardProps {
  title: string
  value: string | number
  subtitle?: string
  trend?: number        // positive = up, negative = down, 0 = neutral
  trendLabel?: string
  accent?: 'purple' | 'blue' | 'emerald' | 'amber' | 'red'
  icon?: React.ReactNode
}

const accentMap = {
  purple: 'from-[#7c3aed]/15 to-[#7c3aed]/2 border-[#7c3aed]/25 hover:border-[#7c3aed]/50 shadow-[0_0_25px_rgba(124,58,237,0.06)]',
  blue: 'from-[#3b82f6]/15 to-[#3b82f6]/2 border-[#3b82f6]/25 hover:border-[#3b82f6]/50 shadow-[0_0_25px_rgba(59,130,246,0.06)]',
  emerald: 'from-[#10b981]/15 to-[#10b981]/2 border-[#10b981]/25 hover:border-[#10b981]/50 shadow-[0_0_25px_rgba(16,185,129,0.06)]',
  amber: 'from-[#f59e0b]/15 to-[#f59e0b]/2 border-[#f59e0b]/25 hover:border-[#f59e0b]/50 shadow-[0_0_25px_rgba(245,158,11,0.06)]',
  red: 'from-[#ef4444]/15 to-[#ef4444]/2 border-[#ef4444]/25 hover:border-[#ef4444]/50 shadow-[0_0_25px_rgba(239,68,68,0.06)]',
}

const iconAccentMap = {
  purple: 'text-purple-400',
  blue: 'text-blue-400',
  emerald: 'text-emerald-400',
  amber: 'text-amber-400',
  red: 'text-red-400',
}

export default function StatCard({ title, value, subtitle, trend, trendLabel, accent = 'purple', icon }: StatCardProps) {
  const glowBg = {
    purple: 'bg-[#7c3aed]/10',
    blue: 'bg-[#3b82f6]/10',
    emerald: 'bg-[#10b981]/10',
    amber: 'bg-[#f59e0b]/10',
    red: 'bg-[#ef4444]/10',
  }

  return (
    <div className={clsx(
      'relative overflow-hidden rounded-2xl border p-5 bg-gradient-to-br',
      accentMap[accent],
      'hover:scale-[1.01] hover:-translate-y-0.5 transition-all duration-300'
    )}>
      {/* Dynamic Ambient Glow Blob */}
      <div className={clsx('absolute -right-8 -bottom-8 w-24 h-24 rounded-full blur-2xl pointer-events-none z-0', glowBg[accent])} />

      <div className="relative z-10">
        <div className="flex items-start justify-between mb-3">
          <p className="text-xs font-semibold text-slate-400 uppercase tracking-wider">{title}</p>
          {icon && (
            <div className={clsx('flex-shrink-0', iconAccentMap[accent])}>
              {icon}
            </div>
          )}
        </div>
        <p className="text-3xl font-extrabold text-white tracking-tight mb-1">{value}</p>
      {subtitle && <p className="text-xs text-slate-500">{subtitle}</p>}
      {trend !== undefined && (
        <div className={clsx(
          'flex items-center gap-1 mt-2 text-xs font-medium',
          trend > 0 ? 'text-emerald-400' : trend < 0 ? 'text-red-400' : 'text-slate-400'
        )}>
          {trend > 0 ? <TrendingUp className="w-3 h-3" /> : trend < 0 ? <TrendingDown className="w-3 h-3" /> : <Minus className="w-3 h-3" />}
          {trendLabel || `${Math.abs(trend)}%`}
        </div>
      )}
      </div>
    </div>
  )
}
