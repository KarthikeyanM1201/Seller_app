# FarmMarket Super Admin Dashboard

React + TypeScript + Vite administration frontend for the FarmMarket Django REST Framework marketplace.

## Live pages

- **Overview:** live user, seller, product, order, payment and delivery totals; recent orders; successful-payment revenue.
- **Sellers / Customers:** live account records and activate/deactivate controls using the existing Django `is_active` field.
- **Products:** live catalogue, stock and availability; administrators can hide or publish a product.
- **Orders:** live orders and line items; administrator order-status updates.
- **Payments:** live payment records and Razorpay reference IDs (read-only).
- **Delivery:** live assignments and assigning an active delivery partner to an order.
- **Reports:** live date-range aggregates for orders, successful payments, revenue and product categories.
- **Notifications:** send in-app notifications to all active users or a selected role, and review recent notification records.
- **Settings:** authenticated administrator account area. Platform-wide editable settings are not shown because the backend does not yet contain a settings model/API.

The dashboard does not seed or render fabricated marketplace records. Empty database results are shown as empty states.

## Backend endpoints added

All endpoints are under `/api/dashboard/admin/` and require a JWT for a Django staff/superuser or an account with `role=admin`.

| Endpoint | Purpose |
|---|---|
| `GET overview/` | Database-backed KPI summary and recent orders |
| `GET users/?role=seller` | Accounts, optionally filtered by role/search |
| `PATCH users/{id}/status/` | Activate/deactivate an account |
| `GET products/` | Product catalogue |
| `PATCH products/{id}/status/` | Toggle product availability |
| `GET orders/` | Orders and line items |
| `PATCH orders/{id}/status/` | Update order status |
| `GET payments/` | Payment records |
| `GET deliveries/` | Delivery assignments |
| `POST deliveries/assign/` | Assign an active delivery partner to an order |
| `GET/POST notifications/` | List notifications / create in-app broadcast |
| `GET reports/?days=30` | Live report aggregates |

The existing seller dashboard endpoint at `/api/dashboard/` is preserved.

## Run locally

1. Start the Django backend from `backend/`.
2. Create an administrator account using the existing user model and set `role=admin` (or use a Django staff/superuser account).
3. In `admin-dashboard/` run:

```bash
npm install
copy .env.example .env
npm run dev
```

Sign in with the administrator email and password. The login API is `/api/auth/login/`.

## Environment

```env
VITE_API_BASE_URL=http://127.0.0.1:8000/api
```

For a deployed backend, set this to the deployed API base ending in `/api`.

## Important backend limitations

- Seller approval is not a separate field in the current User model. The seller page therefore uses the existing `is_active` account flag; it does not claim to implement a separate approval workflow.
- Payment records are read-only; no refund or settlement API exists in the current backend.
- Delivery assignment is supported; delivery partner live location/tracking is not present in the current model.
- Editable global platform settings do not exist yet, so the Settings page does not invent configuration values.
- Notification broadcast creates in-app Notification rows. It does not claim to send push, SMS, email or WhatsApp messages.

## Build

```bash
npm run build
npm run preview
```
