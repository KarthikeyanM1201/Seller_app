import axios from 'axios'

const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000/api',
  timeout: 30000,
})

api.interceptors.request.use(config => {
  const token = localStorage.getItem('farmmarket_access_token')
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

api.interceptors.response.use(
  response => response,
  error => {
    if (error.response?.status === 401) {
      localStorage.removeItem('farmmarket_access_token')
      localStorage.removeItem('farmmarket_refresh_token')
      window.dispatchEvent(new Event('farmmarket:session-expired'))
    }
    return Promise.reject(error)
  },
)

export type AdminUser = {
  id: number; name: string; username: string; email: string; phone: string | null
  role: string; is_active: boolean; is_verified: boolean; joined_at: string
}
export type Product = {
  id: number; seller_id: number; seller: string; category_id: number; category: string
  name: string; description: string; price: string; stock: number; weight: string
  image: string | null; is_available: boolean; created_at: string; updated_at: string
}
export type Category = { id: number; name: string; image: string | null; product_count: number }
export type Order = {
  id: number; customer: string; customer_email: string; total_amount: string
  status: string; created_at: string; items: { product: string; quantity: number; price: string }[]
}
export type Payment = {
  id: number; user: string; user_email: string; order_id: number; amount: string
  status: string; razorpay_order_id: string | null; razorpay_payment_id: string | null; created_at: string
}
export type Delivery = {
  id: number; order_id: number; customer: string; delivery_partner_id: number
  delivery_partner: string; status: string; remarks: string | null; assigned_at: string
  picked_up_at: string | null; delivered_at: string | null
}

export const adminApi = {
  login: (email: string, password: string) => api.post('/auth/login/', { email, password }),
  profile: () => api.get('/auth/profile/'),
  overview: () => api.get('/dashboard/admin/overview/'),
  users: (role?: string, search?: string) => api.get<AdminUser[]>('/dashboard/admin/users/', { params: { role: role || undefined, search: search || undefined } }),
  createUser: (payload: { first_name: string; email: string; phone?: string; password: string; role: string }) => api.post<AdminUser>('/dashboard/admin/users/create/', payload),
  updateUser: (id: number, payload: { first_name: string; email: string; phone?: string }) => api.patch(`/dashboard/admin/users/${id}/`, payload),
  setUserStatus: (id: number, is_active: boolean) => api.patch(`/dashboard/admin/users/${id}/status/`, { is_active }),
  products: (search?: string) => api.get<Product[]>('/dashboard/admin/products/', { params: { search: search || undefined } }),
  createProduct: (payload: FormData) => api.post('/dashboard/admin/products/manage/', payload),
  updateProduct: (id: number, payload: FormData) => api.patch(`/dashboard/admin/products/${id}/`, payload),
  deleteProduct: (id: number) => api.delete(`/dashboard/admin/products/${id}/`),
  setProductStatus: (id: number, is_available: boolean) => api.patch(`/dashboard/admin/products/${id}/status/`, { is_available }),
  categories: () => api.get<Category[]>('/dashboard/admin/categories/'),
  createCategory: (payload: FormData) => api.post('/dashboard/admin/categories/', payload),
  updateCategory: (id: number, payload: FormData) => api.patch(`/dashboard/admin/categories/${id}/`, payload),
  deleteCategory: (id: number) => api.delete(`/dashboard/admin/categories/${id}/`),
  orders: (params?: { status?: string; search?: string }) => api.get<Order[]>('/dashboard/admin/orders/', { params }),
  setOrderStatus: (id: number, status: string) => api.patch(`/dashboard/admin/orders/${id}/status/`, { status }),
  payments: () => api.get<Payment[]>('/dashboard/admin/payments/'),
  deliveries: () => api.get<Delivery[]>('/dashboard/admin/deliveries/'),
  assignDelivery: (order_id: number, delivery_partner_id: number) => api.post('/dashboard/admin/deliveries/assign/', { order_id, delivery_partner_id }),
  notifications: () => api.get('/dashboard/admin/notifications/'),
  sendNotification: (payload: { title: string; message: string; notification_type: string; audience: string }) => api.post('/dashboard/admin/notifications/', payload),
  reports: (days = 30) => api.get('/dashboard/admin/reports/', { params: { days } }),
}
export default api
