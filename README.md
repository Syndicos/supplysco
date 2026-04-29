# SupplyScout MVP

Real-time supply price comparison for independent restaurants.

## What's built
- **Landing page** with waitlist signup at `/`
- **Restaurant app** — price comparison, price alerts, dashboard
- **Supplier portal** — catalog management, price updates, reviews
- **REST API** — search, alerts, stats endpoints
- **SQLite database** — pre-seeded with 8 real Florida suppliers and 22 catalog items

## Quick start

```bash
# 1. Install Flask (only dependency)
pip install flask

# 2. Run the app
python app.py

# 3. Open in browser
# http://localhost:5000
```

## Demo accounts

**Restaurant (demo):**
- Email: `demo@demo.com`
- Password: `demo123`

**Supplier (Quantum Distributors):**
- Email: `info@quantum-distributors.com`
- Password: `supplier123`

**Any other supplier** uses password: `supplier123`
- info@localfoodsfl.com
- info@sanwafoodgroup.com
- info@goodearthmeatandseafood.com
- info@yankeeproduce.com
- info@peninsulafood.com
- info@freshdirectpro.com
- info@gulfcoastfarms.com

## App structure
```
supplyscout/
├── app.py              ← Flask app, all routes and API
├── data/
│   └── supplyscout.db  ← SQLite database (auto-created)
└── templates/
    ├── base.html        ← Shared nav, styles, layout
    ├── landing.html     ← Public landing page + waitlist
    ├── dashboard.html   ← Restaurant dashboard
    ├── compare.html     ← Price comparison (core feature)
    ├── alerts.html      ← Price alert management
    ├── supplier_dashboard.html ← Supplier catalog portal
    ├── login.html       ← Restaurant login
    ├── signup.html      ← Restaurant signup
    └── supplier_login.html ← Supplier login
```

## Core features
1. **Price comparison** — search any ingredient, see all supplier prices ranked cheapest first
2. **Contact expansion** — click any supplier to reveal phone, website, and reviews
3. **Price alerts** — set upper/lower thresholds, check against live prices
4. **Supplier portal** — suppliers update their own catalog and prices
5. **Waitlist** — captures email signups with restaurant details

## Deployment (free)

### Option A: Render.com (recommended)
1. Push code to GitHub
2. Connect repo to Render.com (free tier)
3. Set start command: `python app.py`
4. Done — live URL in 3 minutes

### Option B: Railway.app
1. Push to GitHub
2. Connect to Railway
3. Auto-detects Flask and deploys

### Option C: PythonAnywhere (free tier)
1. Upload files to PythonAnywhere
2. Configure WSGI file to point to app.py
3. Free subdomain available immediately

## Next features to build
- [ ] Email notifications when alerts trigger (use Resend.com free tier)
- [ ] Restaurant onboarding flow (5-step wizard)
- [ ] Group buying feature
- [ ] AI menu cost assistant
- [ ] Supplier profile pages with full review history
- [ ] Mobile-optimized card view for price comparison
- [ ] Admin panel for managing suppliers and verifying new signups
