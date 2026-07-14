'use client'
import { useEffect, useState } from 'react'
import { getApplicationFunnel, type AppFunnel, formatPct, loanTypeLabel, CHART_COLORS } from '@/lib/api'
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Legend, PieChart, Pie, Cell } from 'recharts'
import DataTable from '@/components/DataTable'
import { LoadingSpinner, ErrorMessage, PageHeader, ProgressBar } from '@/components/ui'

export default function ApplicationsPage() {
  const [data, setData] = useState<AppFunnel[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    getApplicationFunnel().then(setData).catch(e => setError(String(e))).finally(() => setLoading(false))
    const t = setInterval(() => getApplicationFunnel().then(setData).catch(() => {}), 30000)
    return () => clearInterval(t)
  }, [])

  const funnelData = data.map(d => ({
    name: loanTypeLabel[d.loan_type] || d.loan_type,
    Applied: d.applied_count,
    Approved: d.approved_count,
    Disbursed: d.disbursed_count,
    Active: d.active_count,
  }))

  const pieData = data.map(d => ({ name: loanTypeLabel[d.loan_type] || d.loan_type, value: d.applied_count }))

  if (loading) return <div className="p-8"><LoadingSpinner /></div>

  return (
    <div className="p-8">
      <PageHeader title="Loan Application Pipeline" subtitle="Funnel from application → approval → disbursement → active" />
      {error && <div className="mb-6"><ErrorMessage message={error} /></div>}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4 mb-6">
        {/* Funnel Bar Chart */}
        <div className="card lg:col-span-2">
          <h3 className="text-sm font-semibold text-slate-300 mb-4">Application Funnel by Loan Type</h3>
          <ResponsiveContainer width="100%" height={240}>
            <BarChart data={funnelData} margin={{ top: 0, right: 0, bottom: 0, left: 0 }}>
              <XAxis dataKey="name" tick={{ fontSize: 11, fill: '#94a3b8' }} tickLine={false} axisLine={false} />
              <YAxis tick={{ fontSize: 11, fill: '#94a3b8' }} tickLine={false} axisLine={false} />
              <Tooltip contentStyle={{ background: '#1e1e4a', border: '1px solid rgba(255,255,255,0.1)', borderRadius: 8, color: '#f1f5f9' }} />
              <Legend wrapperStyle={{ fontSize: 11, color: '#94a3b8' }} />
              <Bar dataKey="Applied" fill="#7c3aed" radius={[3, 3, 0, 0]} />
              <Bar dataKey="Approved" fill="#3b82f6" radius={[3, 3, 0, 0]} />
              <Bar dataKey="Disbursed" fill="#10b981" radius={[3, 3, 0, 0]} />
              <Bar dataKey="Active" fill="#f59e0b" radius={[3, 3, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>

        {/* Pie Chart */}
        <div className="card">
          <h3 className="text-sm font-semibold text-slate-300 mb-4">Volume by Type</h3>
          {pieData.length > 0 ? (
            <>
              <ResponsiveContainer width="100%" height={160}>
                <PieChart>
                  <Pie data={pieData} cx="50%" cy="50%" innerRadius={40} outerRadius={70} paddingAngle={3} dataKey="value">
                    {pieData.map((_, i) => <Cell key={i} fill={CHART_COLORS[i % CHART_COLORS.length]} />)}
                  </Pie>
                  <Tooltip contentStyle={{ background: '#1e1e4a', border: '1px solid rgba(255,255,255,0.1)', borderRadius: 8, color: '#f1f5f9' }} />
                </PieChart>
              </ResponsiveContainer>
              <div className="space-y-1.5 mt-2">
                {pieData.map((d, i) => (
                  <div key={d.name} className="flex items-center justify-between text-xs">
                    <div className="flex items-center gap-2">
                      <div className="w-2 h-2 rounded-full" style={{ background: CHART_COLORS[i % CHART_COLORS.length] }} />
                      <span className="text-slate-400">{d.name}</span>
                    </div>
                    <span className="text-white font-medium">{d.value}</span>
                  </div>
                ))}
              </div>
            </>
          ) : <div className="text-slate-500 text-sm text-center py-8">No data yet</div>}
        </div>
      </div>

      {/* Table with approval rates */}
      <div className="card">
        <h3 className="text-sm font-semibold text-slate-300 mb-4">Conversion Rates by Loan Type</h3>
        <DataTable
          data={data}
          keyField="loan_type"
          emptyMessage="No application data yet"
          columns={[
            { key: 'loan_type', header: 'Loan Type', render: r => <span className="font-medium">{loanTypeLabel[r.loan_type as string] || r.loan_type}</span> },
            { key: 'applied_count', header: 'Applied', align: 'right' },
            { key: 'approved_count', header: 'Approved', align: 'right' },
            { key: 'rejected_count', header: 'Rejected', align: 'right', render: r => <span className="text-red-400">{r.rejected_count as number}</span> },
            { key: 'disbursed_count', header: 'Disbursed', align: 'right' },
            { key: 'active_count', header: 'Active', align: 'right', render: r => <span className="text-emerald-400">{r.active_count as number}</span> },
            { key: 'defaulted_count', header: 'Defaulted', align: 'right', render: r => <span className={(r.defaulted_count as number) > 0 ? 'text-red-400' : 'text-slate-500'}>{r.defaulted_count as number}</span> },
            {
              key: 'approval_rate', header: 'Approval Rate',
              render: r => <div className="min-w-[90px]"><ProgressBar value={r.approval_rate as number} color="emerald" /></div>
            },
            {
              key: 'disbursement_rate', header: 'Disbursement Rate',
              render: r => <div className="min-w-[90px]"><ProgressBar value={r.disbursement_rate as number} color="blue" /></div>
            },
          ]}
        />
      </div>
    </div>
  )
}
