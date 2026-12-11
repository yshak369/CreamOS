import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import App from '../App'

function jsonResponse(data, status = 200) {
  return Promise.resolve({
    ok: status >= 200 && status < 300,
    status,
    json: () => Promise.resolve(data),
  })
}

const MOCK_ANALYTICS = {
  '/analytics/summary': {
    revenue: 35676,
    product_cost: 13230,
    shipping: 915,
    payment_fees: 757.77,
    ads: 8150,
    other_expenses: 650,
    return_shipping_loss: 155,
    orders: 15,
    returned_orders: 2,
    net_profit: 11818.23,
  },
  '/analytics/orders': { total_orders: 15, average_order_value: 2378.4 },
  '/analytics/products': {
    products: [
      {
        product_id: 1,
        product: 'Emirates Bridal Glow Bundle',
        units_sold: 6,
        revenue: 14344,
        product_margin_percentage: 62.77,
      },
    ],
  },
  '/analytics/customer-retention': {
    total_customers: 6,
    repeat_customers: 4,
    repeat_customer_rate_percentage: 66.67,
  },
  '/analytics/monthly': {
    monthly: [{ month: '2026-12', revenue: 5496, net_profit: 2100 }],
  },
  '/analytics/channel-profit': {
    channels: [
      {
        source: 'Shopify',
        revenue: 18340,
        profit_before_ads: 10718,
        return_rate_percentage: 0,
        returned_orders: 0,
      },
    ],
  },
  '/orders': {
    orders: [
      {
        order_id: 15,
        order_date: '2026-12-04T14:55:00',
        customer_id: 1,
        customer: 'Aisha Khan',
        source: 'Shopify',
        payment_method: 'Card',
        payment_status: 'Paid',
        order_status: 'Confirmed',
        shipping_cost: 60,
        units: 2,
        order_total: 2998,
        net_paid: 2998,
        remaining_balance: 0,
        allowed_next_statuses: ['Cancelled', 'Processing', 'Shipped'],
      },
    ],
  },
  '/customers': {
    customers: [{ customer_id: 1, name: 'Aisha Khan', pincode: '400050' }],
  },
  '/products': {
    products: [
      { product_id: 1, name: 'Emirates Bridal Glow Bundle', selling_price: 2499, cost_price: 890 },
    ],
  },
}

function mockFetch(authPayload) {
  return vi.fn((url) => {
    const parsed = new URL(url)
    if (parsed.pathname === '/auth/demo-sandbox' || parsed.pathname === '/auth/login') {
      return jsonResponse(authPayload, parsed.pathname === '/auth/demo-sandbox' ? 201 : 200)
    }
    const payload = MOCK_ANALYTICS[parsed.pathname]
    if (payload) {
      return jsonResponse(payload)
    }
    return jsonResponse({ detail: 'Not found' }, 404)
  })
}

describe('CreamOS Dashboard Behavioral Flows', () => {
  beforeEach(() => {
    localStorage.clear()
  })

  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('shows isolated sandbox and read-only showcase login options when unauthenticated', () => {
    render(<App />)
    expect(
      screen.getByRole('button', { name: /Launch Interactive Demo Sandbox/i })
    ).toBeInTheDocument()
    expect(
      screen.getByRole('button', { name: /View Clean Showcase/i })
    ).toBeInTheDocument()
  })

  it('launches isolated demo sandbox, renders analytics, and filters by date range', async () => {
    const fetchSpy = mockFetch({
      access_token: 'sandbox-jwt',
      token_type: 'bearer',
      user: {
        user_id: 10,
        workspace_id: 2,
        workspace_name: 'CreamOS Sandbox (ab12)',
        is_demo_sandbox: true,
        name: 'Sandbox Owner',
        email: 'sandbox-ab12@demo.creamos.io',
        role: 'owner',
      },
    })
    vi.stubGlobal('fetch', fetchSpy)

    render(<App />)
    fireEvent.click(
      screen.getByRole('button', { name: /Launch Interactive Demo Sandbox/i })
    )

    expect((await screen.findAllByText('₹35,676')).length).toBeGreaterThan(0)
    expect(screen.getByText('OWNER')).toBeInTheDocument()
    expect(screen.getByText('CreamOS Sandbox (ab12)')).toBeInTheDocument()

    // Selecting 30D triggers a filtered /analytics/summary call with start_date and end_date.
    fireEvent.click(screen.getByRole('button', { name: '30D' }))
    await waitFor(() => {
      const summaryCalls = fetchSpy.mock.calls
        .map((c) => c[0])
        .filter((u) => u.includes('/analytics/summary') && u.includes('start_date='))
      expect(summaryCalls.length).toBeGreaterThan(0)
    })

    // Owner on Orders tab sees '+ New order' and only allowed next statuses.
    fireEvent.click(screen.getByRole('button', { name: 'Orders' }))
    expect(await screen.findByRole('button', { name: '+ New order' })).toBeInTheDocument()
    const statusSelect = await screen.findByLabelText('Order 15 status')
    const options = Array.from(statusSelect.querySelectorAll('option')).map((o) => o.value)
    expect(options).toEqual(['Confirmed', 'Cancelled', 'Processing', 'Shipped'])
  })

  it('keeps read-only showcase analyst locked out of write controls', async () => {
    const fetchSpy = mockFetch({
      access_token: 'showcase-jwt',
      token_type: 'bearer',
      user: {
        user_id: 1,
        workspace_id: 1,
        workspace_name: 'CreamXEmirates',
        is_demo_sandbox: false,
        name: 'CreamOS Showcase Viewer',
        email: 'demo@creamos.io',
        role: 'analyst',
      },
    })
    vi.stubGlobal('fetch', fetchSpy)

    render(<App />)
    fireEvent.click(screen.getByRole('button', { name: /View Clean Showcase/i }))

    expect(await screen.findByText('ANALYST')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Orders' }))
    expect(await screen.findByText(/Signed in as/i)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: '+ New order' })).not.toBeInTheDocument()
  })
})
