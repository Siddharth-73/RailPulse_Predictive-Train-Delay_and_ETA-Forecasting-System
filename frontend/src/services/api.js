import axios from 'axios'

const api = axios.create({
  baseURL: '/api',
  timeout: 10000,
  headers: { Accept: 'application/json' },
})

export async function searchTrains(query) {
  const response = await api.get('/trains/', { params: { q: query } })
  return response.data
}

export async function getLiveTrainStatus(trainNumber, date) {
  const response = await api.get(`/tracking/trains/${encodeURIComponent(trainNumber)}/live/`, {
    params: date ? { date } : undefined,
  })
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
