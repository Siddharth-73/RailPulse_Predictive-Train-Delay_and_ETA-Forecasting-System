import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { fetchCsrf, getMe, logoutAccount } from '../services/api.js'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(true)

  const refreshAuth = useCallback(async () => {
    try {
      await fetchCsrf()
      const data = await getMe()
      setUser(data.authenticated ? data.user : null)
    } catch {
      setUser(null)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    refreshAuth()
  }, [refreshAuth])

  const logout = useCallback(async () => {
    await logoutAccount()
    setUser(null)
  }, [])

  return (
    <AuthContext.Provider value={{ user, authenticated: Boolean(user), loading, setUser, refreshAuth, logout }}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  return useContext(AuthContext)
}
