import { useState } from 'react'
import { Menu, X } from 'lucide-react'
import { Link, useLocation } from 'react-router-dom'
import { useAuth } from '../context/AuthContext.jsx'

export default function Navbar() {
  const { user, authenticated, logout } = useAuth()
  const { pathname } = useLocation()
  const [menuOpen, setMenuOpen] = useState(false)

  const linkClass = (active, mobile = false) =>
    `${mobile ? 'block w-full px-4 py-2.5 text-left' : 'px-3.5 py-2'} rounded-lg text-sm font-semibold transition ${
      active
        ? 'bg-[#071c49] text-white'
        : 'text-[#071c49] hover:bg-slate-200/70'
    }`

  const closeMenu = () => setMenuOpen(false)

  return (
    <header className="sticky top-0 z-40 border-b-2 border-[#071c49] bg-[#f8fafc] text-[#071c49] shadow-xs">
      <div className="mx-auto flex max-w-6xl items-center justify-between gap-3 px-4 py-2.5 sm:px-6">
        <Link to="/" onClick={closeMenu} className="flex shrink-0 items-center">
          <img
            src="/railpulse-logo.png"
            alt="रेलPulse"
            className="h-10 w-auto sm:h-12"
          />
        </Link>

        {/* Desktop navigation */}
        <nav className="hidden items-center gap-2 md:flex">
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
              className="ml-2 max-w-[220px] truncate rounded-lg border border-[#071c49]/25 bg-white px-3.5 py-2 text-xs font-semibold text-[#071c49] hover:bg-slate-100"
              title={user.email}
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

        {/* Mobile menu button */}
        <button
          type="button"
          onClick={() => setMenuOpen((prev) => !prev)}
          aria-label={menuOpen ? 'Close navigation menu' : 'Open navigation menu'}
          aria-expanded={menuOpen}
          className="inline-flex h-10 w-10 items-center justify-center rounded-lg border border-slate-300 bg-white text-[#071c49] md:hidden"
        >
          {menuOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
        </button>
      </div>

      {/* Mobile navigation drawer */}
      {menuOpen && (
        <nav className="space-y-1.5 border-t border-slate-200 bg-white px-4 py-3 md:hidden">
          <Link to="/" onClick={closeMenu} className={linkClass(pathname === '/', true)}>
            Spot Train
          </Link>
          <Link to="/simulation" onClick={closeMenu} className={linkClass(pathname === '/simulation', true)}>
            Simulation
          </Link>
          {user?.role === 'ADMIN' && (
            <Link
              to="/admin-dashboard"
              onClick={closeMenu}
              className={linkClass(pathname === '/admin-dashboard', true)}
            >
              Admin Dashboard
            </Link>
          )}
          <div className="pt-2">
            {authenticated ? (
              <button
                type="button"
                onClick={() => {
                  closeMenu()
                  logout()
                }}
                className="w-full truncate rounded-lg border border-[#071c49]/25 bg-slate-50 px-4 py-2.5 text-left text-xs font-semibold text-[#071c49]"
              >
                Sign out ({user.email})
              </button>
            ) : (
              <Link
                to="/login"
                onClick={closeMenu}
                className="block w-full rounded-lg bg-orange-600 px-4 py-2.5 text-center text-sm font-bold text-white"
              >
                Sign in
              </Link>
            )}
          </div>
        </nav>
      )}
    </header>
  )
}
