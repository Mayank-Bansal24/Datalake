'use client'
import Link from 'next/link'
import { usePathname } from 'next/navigation'
import clsx from 'clsx'
import {
  LayoutDashboard, GitBranch, Activity,
  Users, TrendingUp, UserPlus, Building2, UserCog,
  FileText, Landmark, Receipt, Mountain, ChevronDown
} from 'lucide-react'
import { useState } from 'react'

const dashLinks = [
  { href: '/', label: 'Overview', icon: LayoutDashboard },
  { href: '/dashboard/branches', label: 'Branch Performance', icon: GitBranch },
  { href: '/dashboard/applications', label: 'Loan Pipeline', icon: Activity },
  { href: '/dashboard/repayments', label: 'Repayment Health', icon: TrendingUp },
  { href: '/dashboard/customers', label: 'Credit Risk', icon: Users },
  { href: '/dashboard/disbursements', label: 'Disbursements', icon: Landmark },
]

const formLinks = [
  { href: '/forms/customers', label: 'Add Customer', icon: UserPlus },
  { href: '/forms/branches', label: 'Add Branch', icon: Building2 },
  { href: '/forms/officers', label: 'Add Officer', icon: UserCog },
  { href: '/forms/applications', label: 'Loan Application', icon: FileText },
  { href: '/forms/accounts', label: 'Loan Account', icon: Landmark },
  { href: '/forms/repayments', label: 'Record EMI', icon: Receipt },
]

function NavSection({ title, links, defaultOpen = true }: {
  title: string
  links: { href: string; label: string; icon: React.ElementType }[]
  defaultOpen?: boolean
}) {
  const pathname = usePathname()
  const [open, setOpen] = useState(defaultOpen)

  return (
    <div className="mb-2">
      <button
        onClick={() => setOpen(!open)}
        className="flex items-center justify-between w-full px-3 py-2 text-xs font-semibold text-slate-500 uppercase tracking-widest hover:text-slate-400 transition-colors"
      >
        {title}
        <ChevronDown className={clsx('w-3.5 h-3.5 transition-transform', open && 'rotate-180')} />
      </button>
      {open && (
        <div className="mt-1 space-y-0.5">
          {links.map(({ href, label, icon: Icon }) => {
            const active = pathname === href
            return (
              <Link
                key={href}
                href={href}
                className={clsx(
                  'flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium transition-all duration-150 group',
                  active
                    ? 'bg-gradient-to-r from-purple-600/30 to-blue-600/20 text-white border border-purple-500/30'
                    : 'text-slate-400 hover:text-white hover:bg-white/5'
                )}
              >
                <Icon className={clsx('w-4 h-4 flex-shrink-0 transition-colors', active ? 'text-purple-400' : 'text-slate-500 group-hover:text-slate-400')} />
                {label}
                {active && <span className="ml-auto w-1.5 h-1.5 rounded-full bg-purple-400" />}
              </Link>
            )
          })}
        </div>
      )}
    </div>
  )
}

export default function Sidebar() {
  return (
    <aside className="fixed inset-y-0 left-0 z-50 w-60 flex flex-col bg-[#0d0d24] border-r border-white/[0.06]">
      {/* Logo */}
      <div className="flex items-center gap-3 px-4 py-5 border-b border-white/[0.06]">
        <div className="w-8 h-8 rounded-xl bg-gradient-to-br from-purple-600 to-blue-600 flex items-center justify-center flex-shrink-0">
          <Mountain className="w-4 h-4 text-white" />
        </div>
        <div>
          <div className="text-sm font-bold text-white tracking-tight">Loan Lake</div>
          <div className="text-xs text-slate-500">Data Platform</div>
        </div>
      </div>

      {/* Navigation */}
      <nav className="flex-1 overflow-y-auto px-3 py-4">
        <NavSection title="Analytics" links={dashLinks} defaultOpen={true} />
        <div className="my-3 border-t border-white/[0.06]" />
        <NavSection title="Data Entry" links={formLinks} defaultOpen={true} />
      </nav>

      {/* Footer */}
      <div className="px-4 py-3 border-t border-white/[0.06]">
        <div className="flex items-center gap-2">
          <div className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
          <span className="text-xs text-slate-500">Pipeline Active</span>
        </div>
      </div>
    </aside>
  )
}
