'use client'
import { useState } from 'react'
import { ChevronUp, ChevronDown } from 'lucide-react'

interface Column<T> {
  key: keyof T | string
  header: string
  render?: (row: T) => React.ReactNode
  sortable?: boolean
  align?: 'left' | 'right' | 'center'
}

interface DataTableProps<T extends object> {
  columns: Column<T>[]
  data: T[]
  keyField: keyof T
  emptyMessage?: string
  maxHeight?: string
}

export default function DataTable<T extends object>({
  columns, data, keyField, emptyMessage = 'No data available', maxHeight = '400px'
}: DataTableProps<T>) {
  const [sortKey, setSortKey] = useState<string | null>(null)
  const [sortDir, setSortDir] = useState<'asc' | 'desc'>('asc')

  const handleSort = (key: string) => {
    if (sortKey === key) setSortDir(d => d === 'asc' ? 'desc' : 'asc')
    else { setSortKey(key); setSortDir('asc') }
  }

  const sorted = [...data].sort((a, b) => {
    if (!sortKey) return 0
    const av = (a as Record<string, unknown>)[sortKey]
    const bv = (b as Record<string, unknown>)[sortKey]
    if (av == null) return 1; if (bv == null) return -1
    const cmp = av < bv ? -1 : av > bv ? 1 : 0
    return sortDir === 'asc' ? cmp : -cmp
  })

  if (data.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center py-12 text-slate-500">
        <div className="w-12 h-12 rounded-xl bg-white/5 flex items-center justify-center mb-3">
          <span className="text-2xl">📭</span>
        </div>
        <p className="text-sm">{emptyMessage}</p>
        <p className="text-xs mt-1">Data will appear after ETL runs (every 30s)</p>
      </div>
    )
  }

  return (
    <div className="overflow-auto rounded-xl border border-white/[0.08]" style={{ maxHeight }}>
      <table className="w-full text-sm">
        <thead className="sticky top-0 bg-[#0d0d24] border-b border-white/[0.08]">
          <tr>
            {columns.map(col => (
              <th
                key={String(col.key)}
                className={`px-4 py-3 text-xs font-semibold text-slate-400 uppercase tracking-wider whitespace-nowrap
                  ${col.align === 'right' ? 'text-right' : col.align === 'center' ? 'text-center' : 'text-left'}
                  ${col.sortable !== false ? 'cursor-pointer select-none hover:text-slate-200 transition-colors' : ''}`}
                onClick={() => col.sortable !== false && handleSort(String(col.key))}
              >
                <div className={`flex items-center gap-1 ${col.align === 'right' ? 'justify-end' : col.align === 'center' ? 'justify-center' : ''}`}>
                  {col.header}
                  {col.sortable !== false && sortKey === String(col.key) && (
                    sortDir === 'asc' ? <ChevronUp className="w-3 h-3" /> : <ChevronDown className="w-3 h-3" />
                  )}
                </div>
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {sorted.map((row) => {
            const rowRecord = row as Record<string, unknown>
            return (
              <tr key={String(rowRecord[String(keyField)])} className="border-t border-white/[0.04] hover:bg-white/[0.02] transition-colors">
                {columns.map(col => (
                  <td
                    key={String(col.key)}
                    className={`px-4 py-3 text-slate-300 ${col.align === 'right' ? 'text-right' : col.align === 'center' ? 'text-center' : ''}`}
                  >
                    {col.render ? col.render(row) : String(rowRecord[String(col.key)] ?? '—')}
                  </td>
                ))}
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}
