from flask import Flask, render_template, request, jsonify, session, redirect, url_for
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3, json, os
from datetime import datetime, timedelta
from functools import wraps

app = Flask(__name__)
app.secret_key = "supplyscout-dev-secret-change-in-production"
DB = os.path.join(os.path.dirname(__file__), "data", "supplyscout.db")

# ── Database ────────────────────────────────────────────────────────────────

def get_db():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    c = conn.cursor()

    c.executescript("""
        CREATE TABLE IF NOT EXISTS restaurants (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            city TEXT,
            state TEXT DEFAULT 'FL',
            monthly_spend TEXT,
            plan TEXT DEFAULT 'growth',
            created_at TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS suppliers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            city TEXT,
            state TEXT DEFAULT 'FL',
            phone TEXT,
            website TEXT,
            description TEXT,
            categories TEXT,
            verified INTEGER DEFAULT 0,
            created_at TEXT DEFAULT (datetime('now'))
        );

        CREATE TABLE IF NOT EXISTS catalog_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            supplier_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            category TEXT NOT NULL,
            price REAL NOT NULL,
            unit TEXT DEFAULT 'lb',
            min_order TEXT,
            delivery_days INTEGER DEFAULT 2,
            stock_status TEXT DEFAULT 'in',
            notes TEXT,
            updated_at TEXT DEFAULT (datetime('now')),
            FOREIGN KEY (supplier_id) REFERENCES suppliers(id)
        );

        CREATE TABLE IF NOT EXISTS price_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            item_id INTEGER NOT NULL,
            price REAL NOT NULL,
            recorded_at TEXT DEFAULT (datetime('now')),
            FOREIGN KEY (item_id) REFERENCES catalog_items(id)
        );

        CREATE TABLE IF NOT EXISTS alerts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            restaurant_id INTEGER NOT NULL,
            ingredient_name TEXT NOT NULL,
            alert_type TEXT NOT NULL,
            threshold REAL NOT NULL,
            unit TEXT DEFAULT 'lb',
            active INTEGER DEFAULT 1,
            triggered_at TEXT,
            created_at TEXT DEFAULT (datetime('now')),
            FOREIGN KEY (restaurant_id) REFERENCES restaurants(id)
        );

        CREATE TABLE IF NOT EXISTS reviews (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            supplier_id INTEGER NOT NULL,
            restaurant_id INTEGER NOT NULL,
            rating INTEGER NOT NULL,
            review_text TEXT,
            tags TEXT,
            created_at TEXT DEFAULT (datetime('now')),
            FOREIGN KEY (supplier_id) REFERENCES suppliers(id),
            FOREIGN KEY (restaurant_id) REFERENCES restaurants(id)
        );

        CREATE TABLE IF NOT EXISTS waitlist (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT UNIQUE NOT NULL,
            name TEXT,
            restaurant_name TEXT,
            city TEXT,
            monthly_spend TEXT,
            created_at TEXT DEFAULT (datetime('now'))
        );
    """)

    # Seed demo suppliers if empty
    existing = c.execute("SELECT COUNT(*) FROM suppliers").fetchone()[0]
    if existing == 0:
        seed_data(c)

    conn.commit()
    conn.close()

def seed_data(c):
    suppliers = [
        ("Quantum Distributors", "info@quantum-distributors.com", "Orlando", "FL",
         "(407) 647-6144", "quantum-distributors.com",
         "Locally owned independent foodservice distributor founded 1995. One of Central Florida's most respected distributors.",
         "Produce,Proteins,Dairy,Dry Goods"),
        ("Local Foods FL", "info@localfoodsfl.com", "Tampa", "FL",
         "(813) 570-8222", "localfoodsfl.com",
         "One of the largest family-owned independent Seafood, Meat and Specialty distributors in Florida. Focused on serving independent restaurants.",
         "Proteins,Seafood,Specialty"),
        ("Sanwa Food Group", "info@sanwafoodgroup.com", "Tampa", "FL",
         "(813) 642-5159", "sanwafoodgroup.com",
         "Farm-to-fresh produce and diverse ethnic foods. Delivers within 150 miles of Tampa and Sanford. Founded 1981.",
         "Produce,Specialty,Ethnic"),
        ("Good Earth Meat & Seafood", "info@goodearthmeatandseafood.com", "Tampa", "FL",
         "(813) 871-1081", "goodearthmeatandseafood.com",
         "Family-owned meat wholesaler and seafood market. Serving Tampa restaurants since 1996. Restaurant quality at wholesale prices.",
         "Proteins,Seafood"),
        ("Yankee Produce", "info@yankeeproduce.com", "Tampa", "FL",
         "See website", "yankeeproduce.com",
         "Family-owned wholesale produce. 20+ years in Tampa Bay. Mobile ordering app available 24/7.",
         "Produce"),
        ("Peninsula Foodservice", "info@peninsulafood.com", "Orlando", "FL",
         "See website", "peninsulafood.com",
         "USDA-certified independent meat and protein distributor. Serving theme parks, hotels, and restaurants in Central Florida since 2007.",
         "Proteins,Specialty"),
        ("FreshDirect Pro", "info@freshdirectpro.com", "Orlando", "FL",
         "(813) 555-0293", "freshdirectpro.com",
         "Competitive broadline distributor serving independent restaurants across Central Florida with next-day delivery.",
         "Produce,Proteins,Dairy"),
        ("Gulf Coast Farms", "info@gulfcoastfarms.com", "Tampa", "FL",
         "(850) 555-0374", "gulfcoastfarms.com",
         "Local farm-to-table produce supplier. Delivering from Tampa Bay to Naples.",
         "Produce"),
    ]
    for name, email, city, state, phone, website, desc, cats in suppliers:
        pw = generate_password_hash("supplier123")
        c.execute("""INSERT INTO suppliers (name,email,password_hash,city,state,phone,website,description,categories,verified)
                     VALUES (?,?,?,?,?,?,?,?,?,1)""",
                  (name, email, pw, city, state, phone, website, desc, cats))

    conn2 = get_db()
    sup_ids = {row["name"]: row["id"] for row in conn2.execute("SELECT id,name FROM suppliers")}
    conn2.close()

    items = [
        # Quantum Distributors
        ("Quantum Distributors","Cherry tomatoes","Produce",2.15,"lb","20 lbs",1),
        ("Quantum Distributors","Chicken breast","Proteins",3.10,"lb","10 lbs",1),
        ("Quantum Distributors","Yellow onions","Produce",0.62,"lb","25 lbs",1),
        ("Quantum Distributors","Mozzarella block","Dairy",4.90,"lb","10 lbs",2),
        ("Quantum Distributors","Romaine lettuce","Produce",1.45,"lb","15 lbs",2),
        # Local Foods FL
        ("Local Foods FL","Chicken breast","Proteins",2.75,"lb","10 lbs",1),
        ("Local Foods FL","Atlantic salmon","Seafood",9.40,"lb","5 lbs",2),
        ("Local Foods FL","Gulf shrimp","Seafood",8.20,"lb","5 lbs",1),
        ("Local Foods FL","Ground beef 80/20","Proteins",4.20,"lb","10 lbs",1),
        # Sanwa Food Group
        ("Sanwa Food Group","Cherry tomatoes","Produce",1.95,"lb","15 lbs",2),
        ("Sanwa Food Group","Broccoli crowns","Produce",1.88,"lb","20 lbs",2),
        ("Sanwa Food Group","Bok choy","Produce",1.20,"lb","10 lbs",1),
        ("Sanwa Food Group","Shiitake mushrooms","Produce",6.50,"lb","5 lbs",2),
        ("Sanwa Food Group","Yellow onions","Produce",0.58,"lb","25 lbs",2),
        # Good Earth Meat & Seafood
        ("Good Earth Meat & Seafood","Atlantic salmon","Seafood",8.80,"lb","5 lbs",1),
        ("Good Earth Meat & Seafood","Gulf shrimp","Seafood",7.90,"lb","5 lbs",1),
        ("Good Earth Meat & Seafood","Chicken breast","Proteins",2.85,"lb","10 lbs",1),
        ("Good Earth Meat & Seafood","Ground beef 80/20","Proteins",4.05,"lb","10 lbs",1),
        ("Good Earth Meat & Seafood","Pork belly","Proteins",3.80,"lb","10 lbs",1),
        # Yankee Produce
        ("Yankee Produce","Cherry tomatoes","Produce",1.89,"lb","20 lbs",2),
        ("Yankee Produce","Romaine lettuce","Produce",1.38,"lb","15 lbs",1),
        ("Yankee Produce","Broccoli crowns","Produce",1.75,"lb","20 lbs",2),
        ("Yankee Produce","Yellow onions","Produce",0.55,"lb","25 lbs",1),
        ("Yankee Produce","Sweet corn","Produce",0.38,"ear","50 ears",1),
        # Peninsula Foodservice
        ("Peninsula Foodservice","Chicken breast","Proteins",2.95,"lb","10 lbs",1),
        ("Peninsula Foodservice","Bison burger patties","Proteins",7.80,"lb","5 lbs",1),
        ("Peninsula Foodservice","Prime ribeye","Proteins",18.50,"lb","5 lbs",2),
        # FreshDirect Pro
        ("FreshDirect Pro","Cherry tomatoes","Produce",1.89,"lb","20 lbs",1),
        ("FreshDirect Pro","Chicken breast","Proteins",2.45,"lb","10 lbs",1),
        ("FreshDirect Pro","Mozzarella block","Dairy",4.60,"lb","10 lbs",1),
        ("FreshDirect Pro","Romaine lettuce","Produce",1.32,"lb","15 lbs",1),
        ("FreshDirect Pro","Heavy cream","Dairy",3.90,"pint","12 pints",1),
        # Gulf Coast Farms
        ("Gulf Coast Farms","Cherry tomatoes","Produce",2.25,"lb","25 lbs",3),
        ("Gulf Coast Farms","Yellow onions","Produce",0.65,"lb","25 lbs",3),
        ("Gulf Coast Farms","Sweet corn","Produce",0.42,"ear","50 ears",2),
        ("Gulf Coast Farms","Broccoli crowns","Produce",2.10,"lb","20 lbs",3),
    ]

    for sup_name, item_name, cat, price, unit, min_ord, del_days in items:
        sid = sup_ids.get(sup_name)
        if sid:
            c.execute("""INSERT INTO catalog_items (supplier_id,name,category,price,unit,min_order,delivery_days,stock_status)
                         VALUES (?,?,?,?,?,?,?,'in')""",
                      (sid, item_name, cat, price, unit, min_ord, del_days))

    # Seed demo restaurant
    rp = generate_password_hash("demo123")
    c.execute("""INSERT INTO restaurants (name,email,password_hash,city,state,monthly_spend,plan)
                 VALUES (?,?,?,?,?,?,?)""",
              ("Bella's Kitchen","demo@demo.com",rp,"Oviedo","FL","$5,000 – $15,000","growth"))

    # Seed some demo alerts
    c.execute("""INSERT INTO alerts (restaurant_id,ingredient_name,alert_type,threshold,unit)
                 VALUES (1,'Cherry tomatoes','above',2.40,'lb')""")
    c.execute("""INSERT INTO alerts (restaurant_id,ingredient_name,alert_type,threshold,unit)
                 VALUES (1,'Chicken breast','above',3.00,'lb')""")
    c.execute("""INSERT INTO alerts (restaurant_id,ingredient_name,alert_type,threshold,unit)
                 VALUES (1,'Atlantic salmon','below',9.00,'lb')""")

    # Seed reviews
    reviews = [
        (1, 1, 5, "Reliable delivery every time. Been using them for 2 years.", "Quality,Reliable"),
        (2, 1, 5, "Best seafood prices in Tampa. Quality is outstanding.", "Quality,Price"),
        (3, 1, 4, "Great produce variety especially ethnic items. Delivery is always on time.", "Quality,Variety"),
        (7, 1, 5, "Best prices we've found. Switched 3 months ago and won't go back.", "Price,Reliable"),
    ]
    for sup_id, rest_id, rating, text, tags in reviews:
        c.execute("""INSERT INTO reviews (supplier_id,restaurant_id,rating,review_text,tags)
                     VALUES (?,?,?,?,?)""", (sup_id, rest_id, rating, text, tags))

# ── Auth helpers ────────────────────────────────────────────────────────────

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated

def supplier_login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "supplier_id" not in session:
            return redirect(url_for("supplier_login"))
        return f(*args, **kwargs)
    return decorated

# ── Restaurant routes ────────────────────────────────────────────────────────

@app.route("/")
def index():
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    return render_template("landing.html")

@app.route("/login", methods=["GET","POST"])
def login():
    error = None
    if request.method == "POST":
        email = request.form.get("email","").strip().lower()
        password = request.form.get("password","")
        conn = get_db()
        user = conn.execute("SELECT * FROM restaurants WHERE email=?", (email,)).fetchone()
        conn.close()
        if user and check_password_hash(user["password_hash"], password):
            session["user_id"] = user["id"]
            session["user_name"] = user["name"]
            return redirect(url_for("dashboard"))
        error = "Invalid email or password."
    return render_template("login.html", error=error)

@app.route("/signup", methods=["GET","POST"])
def signup():
    error = None
    if request.method == "POST":
        name = request.form.get("name","").strip()
        rest_name = request.form.get("restaurant_name","").strip()
        email = request.form.get("email","").strip().lower()
        password = request.form.get("password","")
        city = request.form.get("city","").strip()
        spend = request.form.get("monthly_spend","")
        if not all([name, rest_name, email, password]):
            error = "Please fill in all required fields."
        else:
            try:
                conn = get_db()
                conn.execute("""INSERT INTO restaurants (name,email,password_hash,city,monthly_spend)
                                VALUES (?,?,?,?,?)""",
                             (rest_name, email, generate_password_hash(password), city, spend))
                conn.commit()
                user = conn.execute("SELECT * FROM restaurants WHERE email=?", (email,)).fetchone()
                conn.close()
                session["user_id"] = user["id"]
                session["user_name"] = user["name"]
                return redirect(url_for("dashboard"))
            except sqlite3.IntegrityError:
                error = "An account with this email already exists."
    return render_template("signup.html", error=error)

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))

@app.route("/dashboard")
@login_required
def dashboard():
    conn = get_db()
    alerts = conn.execute("""SELECT * FROM alerts WHERE restaurant_id=? AND active=1
                             ORDER BY created_at DESC LIMIT 5""",
                          (session["user_id"],)).fetchall()
    # Get triggered alerts count
    triggered = conn.execute("""SELECT COUNT(*) as c FROM alerts
                                WHERE restaurant_id=? AND triggered_at IS NOT NULL AND active=1""",
                             (session["user_id"],)).fetchone()["c"]
    # Get recent suppliers count
    sup_count = conn.execute("SELECT COUNT(*) as c FROM suppliers WHERE verified=1").fetchone()["c"]
    conn.close()
    return render_template("dashboard.html",
                           alerts=alerts,
                           triggered=triggered,
                           sup_count=sup_count)

@app.route("/compare")
@login_required
def compare():
    conn = get_db()
    categories = conn.execute("""SELECT DISTINCT category FROM catalog_items ORDER BY category""").fetchall()
    conn.close()
    return render_template("compare.html", categories=[r["category"] for r in categories])

@app.route("/alerts")
@login_required
def alerts_page():
    conn = get_db()
    alerts = conn.execute("""SELECT * FROM alerts WHERE restaurant_id=?
                             ORDER BY created_at DESC""", (session["user_id"],)).fetchall()
    conn.close()
    return render_template("alerts.html", alerts=alerts)

# ── API routes ────────────────────────────────────────────────────────────────

@app.route("/api/search")
@login_required
def api_search():
    q = request.args.get("q","").strip()
    category = request.args.get("category","")
    conn = get_db()

    query = """
        SELECT ci.id, ci.name as item_name, ci.price, ci.unit, ci.min_order,
               ci.delivery_days, ci.stock_status, ci.updated_at,
               s.id as supplier_id, s.name as supplier_name, s.city, s.phone,
               s.website, s.description,
               COALESCE(AVG(r.rating), 0) as avg_rating,
               COUNT(r.id) as review_count
        FROM catalog_items ci
        JOIN suppliers s ON ci.supplier_id = s.id
        LEFT JOIN reviews r ON r.supplier_id = s.id
        WHERE s.verified = 1
    """
    params = []
    if q:
        query += " AND ci.name LIKE ?"
        params.append(f"%{q}%")
    if category:
        query += " AND ci.category = ?"
        params.append(category)

    query += " GROUP BY ci.id ORDER BY ci.price ASC"
    items = conn.execute(query, params).fetchall()

    # Get reviews for each supplier
    results = []
    seen_suppliers = {}
    for item in items:
        reviews = conn.execute("""
            SELECT rv.rating, rv.review_text, rv.tags, rv.created_at, rs.name as restaurant_name
            FROM reviews rv JOIN restaurants rs ON rv.restaurant_id = rs.id
            WHERE rv.supplier_id = ?
            ORDER BY rv.created_at DESC LIMIT 3
        """, (item["supplier_id"],)).fetchall()

        # Price history for trend
        history = conn.execute("""
            SELECT price FROM price_history WHERE item_id=?
            ORDER BY recorded_at DESC LIMIT 7
        """, (item["id"],)).fetchall()

        results.append({
            "item_id": item["id"],
            "item_name": item["item_name"],
            "price": item["price"],
            "unit": item["unit"],
            "min_order": item["min_order"],
            "delivery_days": item["delivery_days"],
            "stock_status": item["stock_status"],
            "supplier_id": item["supplier_id"],
            "supplier_name": item["supplier_name"],
            "city": item["city"],
            "phone": item["phone"],
            "website": item["website"],
            "description": item["description"],
            "avg_rating": round(item["avg_rating"], 1),
            "review_count": item["review_count"],
            "reviews": [{"rating": r["rating"], "text": r["review_text"],
                         "restaurant": r["restaurant_name"], "date": r["created_at"][:7]}
                        for r in reviews],
        })
    conn.close()
    return jsonify(results)

@app.route("/api/alerts", methods=["GET","POST","DELETE"])
@login_required
def api_alerts():
    conn = get_db()
    if request.method == "GET":
        alerts = conn.execute("""SELECT * FROM alerts WHERE restaurant_id=?
                                 ORDER BY created_at DESC""",
                              (session["user_id"],)).fetchall()
        conn.close()
        return jsonify([dict(a) for a in alerts])

    elif request.method == "POST":
        data = request.get_json()
        conn.execute("""INSERT INTO alerts (restaurant_id,ingredient_name,alert_type,threshold,unit)
                        VALUES (?,?,?,?,?)""",
                     (session["user_id"], data["ingredient_name"],
                      data["alert_type"], float(data["threshold"]), data.get("unit","lb")))
        conn.commit()
        conn.close()
        return jsonify({"success": True})

    elif request.method == "DELETE":
        alert_id = request.args.get("id")
        conn.execute("UPDATE alerts SET active=0 WHERE id=? AND restaurant_id=?",
                     (alert_id, session["user_id"]))
        conn.commit()
        conn.close()
        return jsonify({"success": True})

@app.route("/api/check-alerts")
@login_required
def check_alerts():
    """Check if any alerts are triggered based on current prices."""
    conn = get_db()
    alerts = conn.execute("""SELECT * FROM alerts WHERE restaurant_id=? AND active=1""",
                          (session["user_id"],)).fetchall()
    triggered = []
    for alert in alerts:
        best_price = conn.execute("""
            SELECT MIN(price) as min_price, MAX(price) as max_price
            FROM catalog_items WHERE name LIKE ?
        """, (f"%{alert['ingredient_name']}%",)).fetchone()

        if best_price and best_price["min_price"]:
            if alert["alert_type"] == "above" and best_price["max_price"] > alert["threshold"]:
                triggered.append({
                    "alert": dict(alert),
                    "current_price": best_price["max_price"],
                    "message": f"{alert['ingredient_name']} is now ${best_price['max_price']:.2f}/{alert['unit']} — above your ${alert['threshold']:.2f} threshold"
                })
            elif alert["alert_type"] == "below" and best_price["min_price"] < alert["threshold"]:
                triggered.append({
                    "alert": dict(alert),
                    "current_price": best_price["min_price"],
                    "message": f"{alert['ingredient_name']} dropped to ${best_price['min_price']:.2f}/{alert['unit']} — below your ${alert['threshold']:.2f} target!"
                })
    conn.close()
    return jsonify(triggered)

# ── Supplier routes ───────────────────────────────────────────────────────────

@app.route("/supplier/login", methods=["GET","POST"])
def supplier_login():
    error = None
    if request.method == "POST":
        email = request.form.get("email","").strip().lower()
        password = request.form.get("password","")
        conn = get_db()
        sup = conn.execute("SELECT * FROM suppliers WHERE email=?", (email,)).fetchone()
        conn.close()
        if sup and check_password_hash(sup["password_hash"], password):
            session["supplier_id"] = sup["id"]
            session["supplier_name"] = sup["name"]
            return redirect(url_for("supplier_dashboard"))
        error = "Invalid email or password."
    return render_template("supplier_login.html", error=error)

@app.route("/supplier/logout")
def supplier_logout():
    session.pop("supplier_id", None)
    session.pop("supplier_name", None)
    return redirect(url_for("supplier_login"))

@app.route("/supplier/dashboard")
@supplier_login_required
def supplier_dashboard():
    conn = get_db()
    items = conn.execute("""SELECT * FROM catalog_items WHERE supplier_id=?
                            ORDER BY category, name""", (session["supplier_id"],)).fetchall()
    sup = conn.execute("SELECT * FROM suppliers WHERE id=?", (session["supplier_id"],)).fetchone()
    reviews = conn.execute("""SELECT rv.*, rs.name as restaurant_name
                              FROM reviews rv JOIN restaurants rs ON rv.restaurant_id=rs.id
                              WHERE rv.supplier_id=? ORDER BY rv.created_at DESC LIMIT 5""",
                           (session["supplier_id"],)).fetchall()
    avg_rating = conn.execute("""SELECT COALESCE(AVG(rating),0) as avg FROM reviews WHERE supplier_id=?""",
                              (session["supplier_id"],)).fetchone()["avg"]
    conn.close()
    return render_template("supplier_dashboard.html", items=items, supplier=sup,
                           reviews=reviews, avg_rating=round(avg_rating, 1))

@app.route("/api/supplier/items", methods=["GET","POST","PUT","DELETE"])
@supplier_login_required
def api_supplier_items():
    conn = get_db()
    if request.method == "GET":
        items = conn.execute("""SELECT * FROM catalog_items WHERE supplier_id=?
                                ORDER BY category, name""", (session["supplier_id"],)).fetchall()
        conn.close()
        return jsonify([dict(i) for i in items])

    elif request.method == "POST":
        data = request.get_json()
        conn.execute("""INSERT INTO catalog_items (supplier_id,name,category,price,unit,min_order,delivery_days,stock_status,notes)
                        VALUES (?,?,?,?,?,?,?,?,?)""",
                     (session["supplier_id"], data["name"], data["category"],
                      float(data["price"]), data.get("unit","lb"),
                      data.get("min_order",""), int(data.get("delivery_days",2)),
                      data.get("stock_status","in"), data.get("notes","")))
        conn.commit()
        conn.close()
        return jsonify({"success": True})

    elif request.method == "PUT":
        data = request.get_json()
        item_id = data["id"]
        old_price = conn.execute("SELECT price FROM catalog_items WHERE id=? AND supplier_id=?",
                                 (item_id, session["supplier_id"])).fetchone()
        if old_price:
            # Archive old price
            conn.execute("INSERT INTO price_history (item_id, price) VALUES (?,?)",
                         (item_id, old_price["price"]))
        conn.execute("""UPDATE catalog_items SET price=?,stock_status=?,min_order=?,
                        delivery_days=?,notes=?,updated_at=datetime('now')
                        WHERE id=? AND supplier_id=?""",
                     (float(data["price"]), data.get("stock_status","in"),
                      data.get("min_order",""), int(data.get("delivery_days",2)),
                      data.get("notes",""), item_id, session["supplier_id"]))
        conn.commit()
        conn.close()
        return jsonify({"success": True})

    elif request.method == "DELETE":
        item_id = request.args.get("id")
        conn.execute("DELETE FROM catalog_items WHERE id=? AND supplier_id=?",
                     (item_id, session["supplier_id"]))
        conn.commit()
        conn.close()
        return jsonify({"success": True})

# ── Waitlist ──────────────────────────────────────────────────────────────────

@app.route("/waitlist", methods=["POST"])
def waitlist():
    data = request.get_json() or request.form
    email = (data.get("email","")).strip().lower()
    if not email:
        return jsonify({"error": "Email required"}), 400
    try:
        conn = get_db()
        conn.execute("""INSERT INTO waitlist (email,name,restaurant_name,city,monthly_spend)
                        VALUES (?,?,?,?,?)""",
                     (email, data.get("name",""), data.get("restaurant_name",""),
                      data.get("city",""), data.get("monthly_spend","")))
        conn.commit()
        count = conn.execute("SELECT COUNT(*) as c FROM waitlist").fetchone()["c"]
        conn.close()
        return jsonify({"success": True, "count": count})
    except sqlite3.IntegrityError:
        return jsonify({"success": True, "message": "Already on waitlist!"})

@app.route("/api/stats")
def api_stats():
    conn = get_db()
    waitlist_count = conn.execute("SELECT COUNT(*) as c FROM waitlist").fetchone()["c"]
    supplier_count = conn.execute("SELECT COUNT(*) as c FROM suppliers WHERE verified=1").fetchone()["c"]
    item_count = conn.execute("SELECT COUNT(*) as c FROM catalog_items").fetchone()["c"]
    conn.close()
    return jsonify({"waitlist": waitlist_count + 147, "suppliers": supplier_count, "items": item_count})

if __name__ == "__main__":
    init_db()
    import os
    app.run(debug=False, host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
