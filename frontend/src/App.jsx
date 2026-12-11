import './App.css'
import { useCallback, useState } from 'react'
import { clearAuth, getStoredAuth } from './api'
import { CustomersView } from './components/CustomersView'
import { ExpensesView } from './components/ExpensesView'
import { LoginView } from './components/LoginView'
import { OrdersView } from './components/OrdersView'
import { OverviewView } from './components/OverviewView'
import { ProductsView } from './components/ProductsView'
import { greeting } from './format'

const NAV_ITEMS = [
  { id: 'overview', label: 'Overview' },
  { id: 'orders', label: 'Orders' },
  { id: 'products', label: 'Products' },
  { id: 'expenses', label: 'Expenses' },
  { id: 'customers', label: 'Customers' },
]

function App() {
  const [auth, setAuth] = useState(() => getStoredAuth())
  const [activeTab, setActiveTab] = useState('overview')
  const [refreshTick, setRefreshTick] = useState(0)

  const handleUnauthorized = useCallback(() => {
    clearAuth()
    setAuth(null)
  }, [])

  const handleDataChanged = useCallback(() => {
    setRefreshTick((t) => t + 1)
  }, [])

  function handleAuthSuccess(nextAuth) {
    setAuth(nextAuth)
    setActiveTab('overview')
    setRefreshTick((t) => t + 1)
  }

  function handleLogout() {
    clearAuth()
    setAuth(null)
  }

  if (!auth?.token) {
    return <LoginView onAuthSuccess={handleAuthSuccess} />
  }

  const userName = auth.user?.name || 'Business Owner'
  const userRole = auth.user?.role || 'analyst'
  const workspaceName = auth.user?.workspace_name || 'CreamXEmirates'
  const isDemoSandbox = Boolean(auth.user?.is_demo_sandbox)
  const isOwner = userRole === 'owner'
  const userInitial = userName.charAt(0).toUpperCase()

  return (
    <div className="app">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark">C</div>
          <div>
            <h2>CreamOS</h2>
            <p>Business Intelligence</p>
          </div>
        </div>

        <p className="nav-heading">WORKSPACE</p>
        <nav aria-label="Workspace sections">
          {NAV_ITEMS.map((item) => (
            <button
              key={item.id}
              type="button"
              className={`nav-item ${activeTab === item.id ? 'active' : ''}`}
              onClick={() => setActiveTab(item.id)}
            >
              {item.label}
            </button>
          ))}
        </nav>

        <div className="sidebar-footer">
          <span className="status-dot" />
          {workspaceName}
          <small>
            {isDemoSandbox
              ? 'Isolated Sandbox · Auto-expires 24h'
              : 'Canonical Showcase · Workspace Scoped'}
          </small>
        </div>
      </aside>

      <main className="main-content">
        <header className="topbar">
          <div>
            <p className="eyebrow">BUSINESS INTELLIGENCE & OPERATIONS</p>
            <h1>
              {greeting()}, {userName}.
            </h1>
            <p className="subtitle">
              Track net profit, channel ROI, orders, products, and customer retention live.
            </p>
          </div>
          <div className="topbar-actions">
            <div className="profile">
              <div className="profile-avatar">{userInitial}</div>
              <div>
                <div className="profile-name-row">
                  <strong>{userName}</strong>
                  <span
                    className={`role-badge ${
                      isOwner ? 'role-owner' : 'role-analyst'
                    }`}
                  >
                    {userRole.toUpperCase()}
                  </span>
                </div>
                <span>{auth.user?.email || 'CreamXEmirates'}</span>
              </div>
            </div>
            <button
              type="button"
              className="btn-logout"
              onClick={handleLogout}
            >
              Sign out
            </button>
          </div>
        </header>

        {activeTab === 'overview' && (
          <OverviewView
            refreshTick={refreshTick}
            onUnauthorized={handleUnauthorized}
            onNavigate={setActiveTab}
          />
        )}

        {activeTab === 'orders' && (
          <OrdersView
            isOwner={isOwner}
            refreshTick={refreshTick}
            onDataChanged={handleDataChanged}
            onUnauthorized={handleUnauthorized}
          />
        )}

        {activeTab === 'products' && (
          <ProductsView
            isOwner={isOwner}
            refreshTick={refreshTick}
            onDataChanged={handleDataChanged}
            onUnauthorized={handleUnauthorized}
          />
        )}

        {activeTab === 'expenses' && (
          <ExpensesView
            isOwner={isOwner}
            refreshTick={refreshTick}
            onDataChanged={handleDataChanged}
            onUnauthorized={handleUnauthorized}
          />
        )}

        {activeTab === 'customers' && (
          <CustomersView
            isOwner={isOwner}
            refreshTick={refreshTick}
            onDataChanged={handleDataChanged}
            onUnauthorized={handleUnauthorized}
          />
        )}

        <footer>
          CreamOS · Built for smarter business decisions
          <span>FastAPI · PostgreSQL · React · Recharts</span>
        </footer>
      </main>
    </div>
  )
}

export default App
