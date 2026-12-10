export const EMPTY = '—'

export function formatRupees(value) {
  if (value === undefined || value === null || Number.isNaN(Number(value))) {
    return EMPTY
  }
  const amount = Number(value)
  const digits = Number.isInteger(amount) ? 0 : 2
  return `₹${amount.toLocaleString('en-IN', {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  })}`
}

export function formatPercent(value, digits = 2) {
  if (value === undefined || value === null || Number.isNaN(Number(value))) {
    return EMPTY
  }
  return `${Number(value).toFixed(digits)}%`
}

export function clampPercent(value) {
  return Math.min(100, Math.max(0, Number(value ?? 0)))
}

export function formatDate(value) {
  if (!value) return EMPTY
  const parsed = new Date(value)
  if (Number.isNaN(parsed.getTime())) return String(value)
  return parsed.toLocaleDateString('en-IN', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
  })
}

export function greeting() {
  const hour = new Date().getHours()
  if (hour < 12) return 'Good morning'
  if (hour < 17) return 'Good afternoon'
  return 'Good evening'
}
