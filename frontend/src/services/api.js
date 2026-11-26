import axios from 'axios'

const api = axios.create({
  baseURL: '/api',
  timeout: 30000,
  withCredentials: true,
  xsrfCookieName: 'csrftoken',
  xsrfHeaderName: 'X-CSRFToken',
  headers: { Accept: 'application/json' },
})

export async function fetchCsrf() {
  const response = await api.get('/auth/csrf/')
  return response.data
}

export async function getMe() {
  const response = await api.get('/auth/me/')
  return response.data
}

export async function registerAccount(payload) {
  const response = await api.post('/auth/register/', payload)
  return response.data
}

export async function verifyEmailToken(token) {
  const response = await api.post('/auth/verify-email/', { token })
  return response.data
}

export async function resendVerification(email) {
  const response = await api.post('/auth/resend-verification/', { email })
  return response.data
}

export async function loginAccount(payload) {
  const response = await api.post('/auth/login/', payload)
  return response.data
}

export async function logoutAccount() {
  const response = await api.post('/auth/logout/')
  return response.data
}

export async function requestPasswordReset(email) {
  const response = await api.post('/auth/password-reset/', { email })
  return response.data
}

export async function confirmPasswordReset(payload) {
  const response = await api.post('/auth/password-reset/confirm/', payload)
  return response.data
}

export async function searchTrains(query) {
  const response = await api.get('/trains/', { params: { q: query } })
  return response.data
}

export async function getRecentSearches() {
  const response = await api.get('/trains/recent/')
  return response.data.results
}

export async function getLiveTrainStatus(trainNumber, date) {
  const response = await api.get(`/tracking/trains/${encodeURIComponent(trainNumber)}/live/`, {
    params: date ? { date } : undefined,
  })
  return response.data
}

export async function sendTrackingHeartbeat(trainNumber, date) {
  const response = await api.post(
    `/tracking/trains/${encodeURIComponent(trainNumber)}/heartbeat/`,
    date ? { date } : {},
  )
  return response.data
}

export async function stopTrackingView(trainNumber, date) {
  const response = await api.post(
    `/tracking/trains/${encodeURIComponent(trainNumber)}/stop-viewing/`,
    date ? { date } : {},
  )
  return response.data
}

export async function getSimulationOptions() {
  const response = await api.get('/simulations/options/')
  return response.data.results
}

export async function startSimulation(scheduleId) {
  const response = await api.post('/simulations/', { schedule_id: scheduleId })
  return response.data
}

export async function performSimulationAction(sessionId, action, details = {}) {
  const response = await api.post(`/simulations/${sessionId}/actions/`, { action, ...details })
  return response.data
}

export async function getAdminAnalyticsSummary() {
  const response = await api.get('/analytics/admin-summary/')
  return response.data
}

export async function seedTrainsFromParquet(limit = 50) {
  const response = await api.post('/analytics/seed-trains/', { limit }, { timeout: 60000 })
  return response.data
}

export async function importTrainFromRailRadar(trainNumber) {
  const response = await api.post('/analytics/import-train/', { train_number: trainNumber })
  return response.data
}

export async function toggleTrainActive(trainId) {
  const response = await api.post(`/analytics/trains/${trainId}/toggle-active/`)
  return response.data
}

export async function toggleUserActive(userId) {
  const response = await api.post(`/analytics/users/${userId}/toggle-active/`)
  return response.data
}
