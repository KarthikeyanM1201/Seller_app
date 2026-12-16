# FarmMarket Super Admin Dashboard

React + TypeScript + Vite frontend for the FarmMarket Django REST Framework poultry marketplace.

## Included
- Responsive Super Admin navigation and overview
- KPI cards, revenue chart and recent orders
- Seller application review interface
- Order search and status filtering
- Customer, product, payment, delivery, reports, notifications and settings sections
- Axios client with JWT bearer-token support

> **Integration status:** UI figures and records are demo data. Seller approve/reject controls are frontend demonstrations only and do not update Django. The repository README does not document final admin API routes or response schemas, so backend routes have not been guessed.

## Run locally
```bash
cd admin-dashboard
npm install
copy .env.example .env
npm run dev
```

## Environment
```env
VITE_API_BASE_URL=http://127.0.0.1:8000/api/v1
VITE_USE_DEMO_DATA=true
```

## Production integration
1. Confirm routes in `backend/config/urls.py` and app-level `urls.py`.
2. Implement Super Admin login and protected routes.
3. Connect dashboard, sellers, customers, products, orders, payments and delivery APIs.
4. Replace demo arrays and local-only actions with API calls.
5. Enforce role permissions and audit logging in Django; frontend checks are not security controls.

## Build
```bash
npm run build
npm run preview
```