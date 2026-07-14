'use client'
import { useEffect, useState } from 'react'
import { useForm } from 'react-hook-form'
import { getBranches, getOfficers, createOfficer, type Branch, type Officer } from '@/lib/api'
import DataTable from '@/components/DataTable'
import { useToast, PageHeader } from '@/components/ui'

interface OfficerForm {
  full_name: string; employee_id: string; email: string; phone: string
  designation: string; branch_id: string; joined_at: string
}

const DESIGNATIONS = ['Loan Officer', 'Senior Loan Officer', 'Branch Manager', 'Credit Analyst', 'Field Executive', 'Recovery Officer']

export default function OfficerFormPage() {
  const [branches, setBranches] = useState<Branch[]>([])
  const [officers, setOfficers] = useState<Officer[]>([])
  const { register, handleSubmit, reset, formState: { isSubmitting } } = useForm<OfficerForm>()
  const { showToast, ToastUI } = useToast()

  const loadData = async () => {
    const [b, o] = await Promise.all([getBranches(), getOfficers()])
    setBranches(b); setOfficers(o)
  }
  useEffect(() => { loadData() }, [])

  const onSubmit = async (data: OfficerForm) => {
    try {
      await createOfficer(data)
      showToast('success', 'Officer created successfully!')
      reset(); loadData()
    } catch (e) { showToast('error', `Failed: ${String(e)}`) }
  }

  return (
    <div className="p-8">
      <PageHeader title="Add Loan Officer" subtitle="Register a new loan officer or field executive" />
      {ToastUI}
      <div className="grid grid-cols-1 xl:grid-cols-5 gap-6">
        <div className="xl:col-span-2 card">
          <h3 className="text-sm font-semibold text-slate-300 mb-5">Officer Details</h3>
          <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
            <div>
              <label className="form-label">Full Name *</label>
              <input className="form-input" placeholder="Priya Mehta" {...register('full_name', { required: true })} />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="form-label">Employee ID *</label>
                <input className="form-input" placeholder="EMP001" {...register('employee_id', { required: true })} />
              </div>
              <div>
                <label className="form-label">Designation *</label>
                <select className="form-input" {...register('designation', { required: true })}>
                  <option value="">Select</option>
                  {DESIGNATIONS.map(d => <option key={d} value={d}>{d}</option>)}
                </select>
              </div>
              <div>
                <label className="form-label">Email *</label>
                <input type="email" className="form-input" placeholder="priya@bank.com" {...register('email', { required: true })} />
              </div>
              <div>
                <label className="form-label">Phone *</label>
                <input className="form-input" placeholder="+91 98765 43210" {...register('phone', { required: true })} />
              </div>
            </div>
            <div>
              <label className="form-label">Branch *</label>
              <select className="form-input" {...register('branch_id', { required: true })}>
                <option value="">Select Branch</option>
                {branches.map(b => <option key={b.branch_id} value={b.branch_id}>{b.branch_name} — {b.city}</option>)}
              </select>
            </div>
            <div>
              <label className="form-label">Joining Date *</label>
              <input type="date" className="form-input" {...register('joined_at', { required: true })} />
            </div>
            <button type="submit" disabled={isSubmitting} className="btn-primary w-full">{isSubmitting ? 'Creating...' : 'Create Officer'}</button>
          </form>
        </div>
        <div className="xl:col-span-3 card">
          <h3 className="text-sm font-semibold text-slate-300 mb-4">All Officers ({officers.length})</h3>
          <DataTable data={officers} keyField="officer_id" emptyMessage="No officers yet"
            columns={[
              { key: 'employee_id', header: 'ID' },
              { key: 'full_name', header: 'Name' },
              { key: 'designation', header: 'Designation' },
              { key: 'email', header: 'Email' },
              { key: 'phone', header: 'Phone' },
              { key: 'is_active', header: 'Status', render: r => <span className={r.is_active ? 'badge-green' : 'badge-red'}>{r.is_active ? 'Active' : 'Inactive'}</span> },
            ]}
          />
        </div>
      </div>
    </div>
  )
}
