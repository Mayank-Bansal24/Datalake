const BASE = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'

async function apiFetch<T>(path: string, opts?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { 'Content-Type': 'application/json' },
    cache: 'no-store',
    ...opts,
  })
  if (!res.ok) {
    const text = await res.text()
    throw new Error(`API ${res.status}: ${text}`)
  }
  return res.json()
}

// ── Stats & Portfolio ─────────────────────────────────────────────────────────

export interface Stats {
  total_customers: number
  total_applications: number
  total_disbursed: number
  active_loans: number
  defaulted_loans: number
  total_outstanding: number
}

export interface Portfolio {
  total_loans: number
  active_loans: number
  closed_loans: number
  defaulted_loans: number
  total_principal: number
  total_outstanding: number
  total_collected: number
  avg_interest_rate: number
  npa_count: number
  npa_amount: number
  snapshot_date?: string
}

export interface BranchPerf {
  branch_id: string
  branch_name: string
  city: string
  region: string
  total_applications: number
  approved_count: number
  rejected_count: number
  active_loans: number
  total_disbursed: number
  outstanding_balance: number
  collection_efficiency: number
  npa_count: number
}

export interface AppFunnel {
  loan_type: string
  applied_count: number
  under_review_count: number
  approved_count: number
  rejected_count: number
  disbursed_count: number
  active_count: number
  closed_count: number
  defaulted_count: number
  approval_rate: number
  disbursement_rate: number
}

export interface RepaymentHealth {
  loan_type: string
  total_emis: number
  on_time_count: number
  late_count: number
  defaulted_count: number
  prepaid_count: number
  on_time_rate: number
  default_rate: number
  total_penalty: number
  avg_days_overdue: number
}

export interface CreditProfile {
  credit_band: string
  customer_count: number
  avg_income: number
  total_loan_amount: number
  avg_loan_amount: number
  default_rate: number
}

export interface MonthlyDisbursement {
  month: string
  loan_type: string
  disbursement_count: number
  total_amount: number
  avg_amount: number
}

// ── Reference Data ────────────────────────────────────────────────────────────

export interface Branch {
  branch_id: string
  branch_name: string
  city: string
  region: string
  ifsc_code: string
  address: string
  phone: string
  is_active: boolean
}

export interface Customer {
  customer_id: string
  customer_code: string
  full_name: string
  email: string
  phone: string
  city: string
  state: string
  address?: string
  pincode?: string
  date_of_birth?: string
  gender?: string
  pan_number?: string
  aadhar_number?: string
  annual_income?: number
  credit_score: number
  kyc_status: string
  branch_id?: string
  branch_name?: string
  branch_city?: string
}

export interface Officer {
  officer_id: string
  employee_id: string
  full_name: string
  email: string
  phone?: string
  designation: string
  branch_id: string
  branch_name?: string
  branch_city?: string
  is_active: boolean
  joined_at?: string
}

export interface LoanApplication {
  application_id: string
  application_number: string
  customer_id: string
  officer_id?: string
  branch_id: string
  loan_type: string
  amount_requested: number
  tenure_months: number
  purpose?: string
  status: string
  applied_at?: string
  // Autofill fields
  customer_name?: string
  customer_email?: string
  customer_credit_score?: number
  customer_income?: number
  customer_kyc?: string
  officer_name?: string
}

export interface LoanAccount {
  account_id: string
  account_number: string
  application_id?: string
  customer_id: string
  branch_id?: string
  loan_type: string
  principal_amount: number
  interest_rate: number
  tenure_months: number
  emi_amount?: number
  outstanding_balance?: number
  status: string
  disbursed_at?: string
  maturity_date?: string
  // Autofill fields
  customer_name?: string
  customer_credit_score?: number
}

// ── Fetch functions ───────────────────────────────────────────────────────────

export const getStats = () => apiFetch<Stats>('/api/stats')
export const getPortfolio = () => apiFetch<Portfolio>('/api/iceberg/portfolio')
export const getBranchPerformance = () => apiFetch<BranchPerf[]>('/api/iceberg/branch-performance')
export const getApplicationFunnel = () => apiFetch<AppFunnel[]>('/api/iceberg/application-funnel')
export const getRepaymentHealth = () => apiFetch<RepaymentHealth[]>('/api/iceberg/repayment-health')
export const getCustomerCreditProfile = () => apiFetch<CreditProfile[]>('/api/iceberg/customer-credit-profile')
export const getMonthlyDisbursements = () => apiFetch<MonthlyDisbursement[]>('/api/iceberg/monthly-disbursements')

export const getBranches = () => apiFetch<Branch[]>('/api/branches')
export const getCustomers = () => apiFetch<Customer[]>('/api/customers')
export const getOfficers = () => apiFetch<Officer[]>('/api/officers')
export const getApplications = () => apiFetch<LoanApplication[]>('/api/applications')
export const getAccounts = () => apiFetch<LoanAccount[]>('/api/accounts')

export const createBranch = (data: unknown) =>
  apiFetch('/api/branches', { method: 'POST', body: JSON.stringify(data) })
export const createCustomer = (data: unknown) =>
  apiFetch('/api/customers', { method: 'POST', body: JSON.stringify(data) })
export const createOfficer = (data: unknown) =>
  apiFetch('/api/officers', { method: 'POST', body: JSON.stringify(data) })
export const createApplication = (data: unknown) =>
  apiFetch('/api/applications', { method: 'POST', body: JSON.stringify(data) })
export const createAccount = (data: unknown) =>
  apiFetch('/api/accounts', { method: 'POST', body: JSON.stringify(data) })
export const createRepayment = (data: unknown) =>
  apiFetch('/api/repayments', { method: 'POST', body: JSON.stringify(data) })

// ── Formatters ────────────────────────────────────────────────────────────────

export const formatINR = (v: number) =>
  new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 0 }).format(v)

export const formatPct = (v: number) => `${(v * 100).toFixed(1)}%`

export const formatNumber = (v: number) =>
  new Intl.NumberFormat('en-IN').format(v)

export const loanTypeLabel: Record<string, string> = {
  home_loan: 'Home Loan',
  personal_loan: 'Personal Loan',
  business_loan: 'Business Loan',
  education_loan: 'Education Loan',
  vehicle_loan: 'Vehicle Loan',
}

export const CHART_COLORS = ['#7c3aed', '#3b82f6', '#10b981', '#f59e0b', '#ef4444', '#8b5cf6', '#06b6d4']
