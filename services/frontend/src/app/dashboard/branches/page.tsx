'use client'
import { useEffect, useState } from 'react'
import { getBranchPerformance, type BranchPerf, formatINR, formatPct, CHART_COLORS } from '@/lib/api'
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell } from 'recharts'
import DataTable from '@/components/DataTable'
import { LoadingSpinner, ErrorMessage, PageHeader, ProgressBar } from '@/components/ui'
import clsx from 'clsx'

export default function BranchesPage() {
  const [data, setData] = useState<BranchPerf[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    getBranchPerformance().then(setData).catch(e => setError(String(e))).finally(() => setLoading(false))
    const t = setInterval(() => getBranchPerformance().then(setData).catch(() => {}), 30000)
    return () => clearInterval(t)
  }, [])

  const top5 = [...data].sort((a, b) => b.total_disbursed - a.total_disbursed).slice(0, 5)

  const effColor = (e: number) =>
    e >= 0.8 ? 'badge-green' : e >= 0.6 ? 'badge-yellow' : 'badge-red'

  if (loading) return <div className="p-8"><LoadingSpinner /></div>

  return (
    <div className="p-8">
      <PageHeader title="Branch Performance" subtitle="Disbursement, collection efficiency & NPA by branch" />
      {error && <div className="mb-6"><ErrorMessage message={error} /></div>}

      {/* Top 5 Bar Chart */}
      {top5.length > 0 && (
        <div className="card mb-6">
          <h3 className="text-sm font-semibold text-slate-300 mb-4">Top 5 Branches by Disbursement</h3>
          <ResponsiveContainer width="100%" height={220}>
            <BarChart data={top5} margin={{ top: 0, right: 0, bottom: 0, left: 20 }}>
              <XAxis dataKey="branch_name" tick={{ fontSize: 11, fill: '#94a3b8' }} tickLine={false} axisLine={false} />
              <YAxis tick={{ fontSize: 11, fill: '#94a3b8' }} tickLine={false} axisLine={false}
                tickFormatter={v => `₹${(v / 1e6).toFixed(1)}M`} />
              <Tooltip
                contentStyle={{ background: '#1e1e4a', border: '1px solid rgba(255,255,255,0.1)', borderRadius: 8, color: '#f1f5f9' }}
                formatter={(v: number) => [formatINR(v), 'Disbursed']}
              />
              <Bar dataKey="total_disbursed" radius={[6, 6, 0, 0]}>
                {top5.map((_, i) => <Cell key={i} fill={CHART_COLORS[i % CHART_COLORS.length]} />)}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}

      {/* Table */}
      <div className="card">
        <h3 className="text-sm font-semibold text-slate-300 mb-4">All Branches ({data.length})</h3>
        <DataTable
          data={data}
          keyField="branch_id"
          emptyMessage="No branch data yet — waiting for ETL"
          columns={[
            { key: 'branch_name', header: 'Branch' },
            { key: 'city', header: 'City' },
            { key: 'region', header: 'Region' },
            { key: 'total_applications', header: 'Applications', align: 'right' },
            { key: 'approved_count', header: 'Approved', align: 'right' },
            { key: 'active_loans', header: 'Active', align: 'right' },
            {
              key: 'total_disbursed', header: 'Disbursed', align: 'right',
              render: (r) => <span className="text-emerald-400 font-medium">{formatINR(r.total_disbursed as number)}</span>
            },
            {
              key: 'collection_efficiency', header: 'Collection Eff.', align: 'right',
              render: (r) => (
                <div className="min-w-[100px]">
                  <div className="flex items-center justify-end gap-2 mb-1">
                    <span className={clsx('text-xs font-medium', (r.collection_efficiency as number) >= 0.8 ? 'text-emerald-400' : (r.collection_efficiency as number) >= 0.6 ? 'text-amber-400' : 'text-red-400')}>
                      {formatPct(r.collection_efficiency as number)}
                    </span>
                  </div>
                  <ProgressBar value={r.collection_efficiency as number} color={(r.collection_efficiency as number) >= 0.8 ? 'emerald' : (r.collection_efficiency as number) >= 0.6 ? 'amber' : 'red'} showLabel={false} />
                </div>
              )
            },
            {
              key: 'npa_count', header: 'NPA', align: 'right',
              render: (r) => <span className={clsx('font-medium', (r.npa_count as number) > 0 ? 'text-red-400' : 'text-slate-400')}>{r.npa_count as number}</span>
            },
          ]}
        />
      </div>
    </div>
  )
}
