import axios from "axios";
const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8002/api/v1",
  timeout: 15000,
});
api.interceptors.request.use((config) => {
  const token = localStorage.getItem("farmmarket_access_token");
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});
api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401)
      localStorage.removeItem("farmmarket_access_token");
    return Promise.reject(error);
  },
);
export default api;
// Add typed endpoint methods after confirming the real Django URL patterns and serializers.
