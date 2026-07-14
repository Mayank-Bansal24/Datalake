'use client'
import { useEffect, useState } from 'react'
import { useForm } from 'react-hook-form'
import { getBranches, createBranch, type Branch } from '@/lib/api'
import DataTable from '@/components/DataTable'
import { useToast, PageHeader } from '@/components/ui'

interface BranchForm {
  branch_name: string; city: string; region: string; ifsc_code: string; address: string; phone: string
}

export default function BranchFormPage() {
  const [branches, setBranches] = useState<Branch[]>([])
  const { register, handleSubmit, reset, formState: { isSubmitting } } = useForm<BranchForm>()
  const { showToast, ToastUI } = useToast()

  const loadBranches = () => getBranches().then(setBranches).catch(() => {})
  useEffect(() => { loadBranches() }, [])

  const onSubmit = async (data: BranchForm) => {
    try {
      await createBranch(data)
      showToast('success', 'Branch created successfully!')
      reset(); loadBranches()
    } catch (e) { showToast('error', `Failed: ${String(e)}`) }
  }

  return (
    <div className="p-8">
      <PageHeader title="Add Branch" subtitle="Register a new lending branch" />
      {ToastUI}
      <div className="grid grid-cols-1 xl:grid-cols-5 gap-6">
        <div className="xl:col-span-2 card">
          <h3 className="text-sm font-semibold text-slate-300 mb-5">Branch Details</h3>
          <form onSubmit={handleSubmit(onSubmit)} className="space-y-4">
            <div>
              <label className="form-label">Branch Name *</label>
              <input className="form-input" placeholder="Mumbai Central Branch" {...register('branch_name', { required: true })} />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="form-label">City *</label>
                <input className="form-input" placeholder="Mumbai" {...register('city', { required: true })} />
              </div>
              <div>
                <label className="form-label">Region *</label>
                <select className="form-input" {...register('region', { required: true })}>
                  <option value="">Select</option>
                  {['North', 'South', 'East', 'West', 'Central'].map(r => <option key={r} value={r}>{r}</option>)}
                </select>
              </div>
            </div>
            <div>
              <label className="form-label">IFSC Code *</label>
              <input className="form-input" placeholder="LOAN0001234" {...register('ifsc_code', { required: true })} />
            </div>
            <div>
              <label className="form-label">Address *</label>
              <input className="form-input" placeholder="1st Floor, ABC Complex" {...register('address', { required: true })} />
            </div>
            <div>
              <label className="form-label">Phone *</label>
              <input className="form-input" placeholder="+91-22-1234567" {...register('phone', { required: true })} />
            </div>
            <button type="submit" disabled={isSubmitting} className="btn-primary w-full">{isSubmitting ? 'Creating...' : 'Create Branch'}</button>
          </form>
        </div>
        <div className="xl:col-span-3 card">
          <h3 className="text-sm font-semibold text-slate-300 mb-4">All Branches ({branches.length})</h3>
          <DataTable data={branches} keyField="branch_id" emptyMessage="No branches yet"
            columns={[
              { key: 'branch_name', header: 'Branch Name' },
              { key: 'city', header: 'City' },
              { key: 'region', header: 'Region' },
              { key: 'ifsc_code', header: 'IFSC' },
              { key: 'phone', header: 'Phone' },
              { key: 'is_active', header: 'Status', render: r => <span className={r.is_active ? 'badge-green' : 'badge-red'}>{r.is_active ? 'Active' : 'Inactive'}</span> },
            ]}
          />
        </div>
      </div>
    </div>
  )
}
