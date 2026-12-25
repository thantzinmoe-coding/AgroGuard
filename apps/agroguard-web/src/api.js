// Deployments may override the API location
// with VITE_API_BASE_URL (for example, https://api.example.com/api/v1).
export const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || '/api/v1').replace(/\/$/, '')
