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
  purple: 'from-purple-600/20 to-purple-600/5 border-purple-500/20',
  blue: 'from-blue-600/20 to-blue-600/5 border-blue-500/20',
  emerald: 'from-emerald-600/20 to-emerald-600/5 border-emerald-500/20',
  amber: 'from-amber-600/20 to-amber-600/5 border-amber-500/20',
  red: 'from-red-600/20 to-red-600/5 border-red-500/20',
}

const iconAccentMap = {
  purple: 'text-purple-400',
  blue: 'text-blue-400',
  emerald: 'text-emerald-400',
  amber: 'text-amber-400',
  red: 'text-red-400',
}

export default function StatCard({ title, value, subtitle, trend, trendLabel, accent = 'purple', icon }: StatCardProps) {
  return (
    <div className={clsx(
      'relative overflow-hidden rounded-2xl border p-5 bg-gradient-to-br',
      accentMap[accent],
      'hover:scale-[1.01] transition-transform duration-200'
    )}>
      <div className="flex items-start justify-between mb-3">
        <p className="text-xs font-semibold text-slate-400 uppercase tracking-wider">{title}</p>
        {icon && (
          <div className={clsx('flex-shrink-0', iconAccentMap[accent])}>
            {icon}
          </div>
        )}
      </div>
      <p className="text-2xl font-bold text-white tracking-tight mb-1">{value}</p>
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
  )
}
