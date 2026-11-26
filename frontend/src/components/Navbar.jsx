import { Link, useLocation } from 'react-router-dom'
import { useAuth } from '../context/AuthContext.jsx'

export default function Navbar() {
  const { user, authenticated, logout } = useAuth()
  const { pathname } = useLocation()

  const linkClass = (active) =>
    `rounded-lg px-3.5 py-2 text-sm font-semibold transition ${
      active
        ? 'bg-[#071c49] text-white'
        : 'text-[#071c49] hover:bg-slate-200/70'
    }`

  return (
    <header className="border-b-2 border-[#071c49] bg-[#f8fafc] text-[#071c49] shadow-xs">
      <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-4 py-2.5 sm:px-6">
        <Link to="/" className="flex items-center">
          <img
            src="/railpulse-logo.png"
            alt="रेलPulse"
            className="h-11 w-auto sm:h-12"
          />
        </Link>

        <nav className="flex flex-wrap items-center gap-2">
          <Link to="/" className={linkClass(pathname === '/')}>
            Spot Train
          </Link>
          <Link to="/simulation" className={linkClass(pathname === '/simulation')}>
            Simulation
          </Link>
          {user?.role === 'ADMIN' && (
            <Link to="/admin-dashboard" className={linkClass(pathname === '/admin-dashboard')}>
              Admin Dashboard
            </Link>
          )}
          {authenticated ? (
            <button
              type="button"
              onClick={logout}
              className="ml-2 rounded-lg border border-[#071c49]/25 bg-white px-3.5 py-2 text-xs font-semibold text-[#071c49] hover:bg-slate-100"
            >
              Sign out ({user.email})
            </button>
          ) : (
            <Link
              to="/login"
              className="ml-2 rounded-lg bg-orange-600 px-4 py-2 text-xs font-bold text-white hover:bg-orange-700"
            >
              Sign in
            </Link>
          )}
        </nav>
      </div>
    </header>
  )
}
