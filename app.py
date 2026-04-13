"""FReSH - Food Recommendation based on Sensitivities & Health"""
from flask import Flask, render_template, request, jsonify, send_file, session
from werkzeug.security import generate_password_hash, check_password_hash
import pandas as pd
import os, json, uuid, datetime, io, secrets

app = Flask(__name__, template_folder='frontend', static_folder='frontend/static')
app.secret_key = secrets.token_hex(32)   # change to a fixed string before deploying

# ── Paths ─────────────────────────────────────────────────────────────────────
BASE          = os.path.dirname(__file__)
DATA_PATH     = os.path.join(BASE, 'data', 'master.csv')
FEEDBACK_PATH = os.path.join(BASE, 'data', 'feedback.json')
COMMUNITY_PATH= os.path.join(BASE, 'data', 'community.json')
USERS_PATH    = os.path.join(BASE, 'data', 'users.json')
PROFILES_PATH = os.path.join(BASE, 'data', 'profiles.json')

_df = None

def get_df():
    global _df
    if _df is None:
        _df = pd.read_csv(DATA_PATH)
    return _df

def load_json(path, default):
    if os.path.exists(path):
        with open(path) as f:
            return json.load(f)
    return default

def save_json(path, data):
    with open(path, 'w') as f:
        json.dump(data, f, indent=2)

def current_user():
    return session.get('user')   # returns username string or None

# ── Sensitivity maps ──────────────────────────────────────────────────────────
ALLERGEN_MAP = {
    "milk / dairy":   ["milk","cream","butter","ghee","paneer","curd","cheese","khoya","condensed milk","whey"],
    "gluten / wheat": ["wheat","maida","flour","bread","roti","naan","pasta","semolina","suji","atta"],
    "egg":            ["egg","mayo","mayonnaise"],
    "peanut":         ["peanut","groundnut"],
    "tree nuts":      ["cashew","almond","pistachio","walnut","raisin","kaju"],
    "soy":            ["soy","tofu","soya"],
    "sesame":         ["sesame","til"],
    "mustard":        ["mustard"],
    "shellfish":      ["shrimp","prawn","crab","lobster"],
    "fish":           ["fish","tuna","salmon","cod","sardine"],
    "onion":          ["onion"],
    "garlic":         ["garlic"],
    "tomato":         ["tomato"],
}
MEDICAL_MAP = {
    "diabetic":         ["sugar","jaggery","honey","condensed milk","chocolate","rice","maida","white flour","refined","syrup"],
    "low-sodium":       ["salt","pickle","papad","soy sauce","chips","namkeen","processed","baked beans"],
    "low-fat":          ["cream","butter","ghee","fried","oil","deep fry","coconut milk"],
    "thyroid-friendly": ["soy","broccoli","cauliflower","cabbage","kale"],
    "low-fodmap":       ["onion","garlic","wheat","apple","milk","lactose"],
    "pregnancy-safe":   ["raw fish","raw egg","unpasteurised","alcohol","high mercury"],
    "vegan":            ["milk","cream","butter","ghee","paneer","curd","cheese","egg","honey","meat","chicken","fish","prawn","mutton"],
    "vegetarian":       ["chicken","mutton","beef","pork","fish","prawn","shrimp","crab","meat","egg"],
}
RELIGIOUS_MAP = {
    "jain":      ["onion","garlic","potato","carrot","beet","radish","turnip","meat","chicken","egg","fish","prawn"],
    "halal":     ["pork","lard","alcohol","wine","beer","rum"],
    "kosher":    ["pork","shellfish","shrimp","prawn","crab"],
    "hindu veg": ["beef","meat","chicken","fish","pork","egg"],
    "sikh":      ["beef","pork"],
    "no beef":   ["beef"],
    "no pork":   ["pork"],
}

def get_blocked_keywords(allergies, medical, religious, dislikes):
    blocked = set()
    for a in allergies:  blocked.update(ALLERGEN_MAP.get(a, [a.lower()]))
    for m in medical:    blocked.update(MEDICAL_MAP.get(m, []))
    for r in religious:  blocked.update(RELIGIOUS_MAP.get(r, []))
    for d in dislikes:   blocked.add(d.lower().strip())
    return blocked

def classify_dishes(df, blocked_keywords):
    safe, blocked = [], []
    for _, row in df.iterrows():
        ingr = str(row['ingredients'])
        hit  = next((kw for kw in blocked_keywords if kw in ingr), None)
        entry = {"dish": row['dish'], "restaurant": row['restaurant'],
                 "category": row['category'], "ingredients": row['ingredients']}
        if hit:
            entry["reason"] = f"contains '{hit}'"
            blocked.append(entry)
        else:
            safe.append(entry)
    return safe, blocked

# ── Pages ─────────────────────────────────────────────────────────────────────
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/about')
@app.route('/about.html')
def about():
    return render_template('about.html')

# ══════════════════════════════════════════════════════════════════════════════
# AUTH ROUTES
# ══════════════════════════════════════════════════════════════════════════════

@app.route('/api/auth/register', methods=['POST'])
def register():
    data     = request.json
    username = data.get('username', '').strip()
    email    = data.get('email', '').strip().lower()
    password = data.get('password', '')

    if not username or not email or not password:
        return jsonify({"ok": False, "error": "All fields required"}), 400
    if len(password) < 6:
        return jsonify({"ok": False, "error": "Password must be at least 6 characters"}), 400

    users = load_json(USERS_PATH, {})
    if email in users:
        return jsonify({"ok": False, "error": "Email already registered"}), 409

    users[email] = {
        "username":  username,
        "email":     email,
        "password":  generate_password_hash(password),
        "joined":    datetime.datetime.now().strftime('%d %b %Y'),
        "id":        str(uuid.uuid4())[:8],
    }
    save_json(USERS_PATH, users)

    # auto-login after register
    session['user']  = username
    session['email'] = email
    return jsonify({"ok": True, "username": username})


@app.route('/api/auth/login', methods=['POST'])
def login():
    data     = request.json
    email    = data.get('email', '').strip().lower()
    password = data.get('password', '')

    users = load_json(USERS_PATH, {})
    user  = users.get(email)
    if not user or not check_password_hash(user['password'], password):
        return jsonify({"ok": False, "error": "Invalid email or password"}), 401

    session['user']  = user['username']
    session['email'] = email
    return jsonify({"ok": True, "username": user['username']})


@app.route('/api/auth/logout', methods=['POST'])
def logout():
    session.clear()
    return jsonify({"ok": True})


@app.route('/api/auth/me')
def me():
    u = current_user()
    if not u:
        return jsonify({"loggedIn": False})
    # fetch saved dietary profile if any
    profiles = load_json(PROFILES_PATH, {})
    profile  = profiles.get(session.get('email'), {})
    return jsonify({"loggedIn": True, "username": u, "email": session.get('email'), "profile": profile})


# ── Server-side dietary profile (linked to account) ───────────────────────────
@app.route('/api/profile', methods=['POST'])
def save_profile():
    if not current_user():
        return jsonify({"ok": False, "error": "Not logged in"}), 401
    profiles = load_json(PROFILES_PATH, {})
    profiles[session['email']] = {**request.json, "savedAt": datetime.datetime.now().strftime('%d %b %Y')}
    save_json(PROFILES_PATH, profiles)
    return jsonify({"ok": True})


@app.route('/api/profile', methods=['GET'])
def get_profile():
    if not current_user():
        return jsonify({}), 200
    profiles = load_json(PROFILES_PATH, {})
    return jsonify(profiles.get(session.get('email'), {}))


# ══════════════════════════════════════════════════════════════════════════════
# CORE ROUTES (unchanged)
# ══════════════════════════════════════════════════════════════════════════════

@app.route('/api/options')
def options():
    return jsonify({"allergies": sorted(ALLERGEN_MAP.keys()),
                    "medical":   sorted(MEDICAL_MAP.keys()),
                    "religious": sorted(RELIGIOUS_MAP.keys())})

@app.route('/api/restaurants')
def restaurants():
    return jsonify(sorted(get_df()['restaurant'].unique().tolist()))

@app.route('/api/filter', methods=['POST'])
def filter_dishes():
    data      = request.json
    dislikes  = [d.strip() for d in data.get('dislikes','').replace(',',' ').split() if d.strip()]
    blocked_kw = get_blocked_keywords(data.get('allergies',[]), data.get('medical',[]),
                                      data.get('religious',[]), dislikes)
    df = get_df()
    rest = data.get('restaurant','')
    if rest:
        df = df[df['restaurant'].str.lower().str.contains(rest.lower())]
    safe, blocked = classify_dishes(df, blocked_kw)
    return jsonify({"safe": safe[:200], "blocked": blocked[:200],
                    "stats": {"total": len(safe)+len(blocked), "safe": len(safe),
                              "blocked": len(blocked),
                              "blocked_keywords": sorted(blocked_kw)[:20]}})

@app.route('/api/qr/<path:restaurant_name>')
def qr_code(restaurant_name):
    try:
        import qrcode
        url = f"http://localhost:5000/?restaurant={restaurant_name}"
        img = qrcode.make(url)
        buf = io.BytesIO(); img.save(buf, format='PNG'); buf.seek(0)
        return send_file(buf, mimetype='image/png')
    except ImportError:
        svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="200" height="200">
          <rect width="200" height="200" fill="white" stroke="#ddd" stroke-width="1" rx="8"/>
          <text x="100" y="90" text-anchor="middle" font-size="11" fill="#555">QR for</text>
          <text x="100" y="108" text-anchor="middle" font-size="9" fill="#888">{restaurant_name[:24]}</text>
          <text x="100" y="130" text-anchor="middle" font-size="8" fill="#bbb">pip install qrcode[pil]</text>
        </svg>"""
        return svg, 200, {'Content-Type': 'image/svg+xml'}

@app.route('/api/restaurant_menu/<path:restaurant_name>')
def restaurant_menu(restaurant_name):
    df   = get_df()
    menu = df[df['restaurant'].str.lower() == restaurant_name.lower()]
    return jsonify({"restaurant": restaurant_name,
                    "dishes": menu[['dish','category','ingredients']].to_dict('records'),
                    "generated": datetime.datetime.now().isoformat()})

@app.route('/api/feedback', methods=['POST'])
def submit_feedback():
    data     = request.json
    feedback = load_json(FEEDBACK_PATH, [])
    entry = {"id": str(uuid.uuid4())[:8],
             "username":   current_user() or data.get('username','Anonymous'),
             "restaurant": data.get('restaurant',''),
             "dish":       data.get('dish',''),
             "rating":     int(data.get('rating', 3)),
             "review":     data.get('review',''),
             "symptoms":   data.get('symptoms',''),
             "timestamp":  datetime.datetime.now().strftime('%d %b %Y, %I:%M %p')}
    feedback.append(entry)
    save_json(FEEDBACK_PATH, feedback)
    return jsonify({"ok": True, "id": entry["id"]})

@app.route('/api/feedback/<path:restaurant_name>')
def get_feedback(restaurant_name):
    feedback = load_json(FEEDBACK_PATH, [])
    result   = [f for f in feedback if f['restaurant'].lower() == restaurant_name.lower()]
    ratings  = [f['rating'] for f in result if f.get('rating')]
    avg      = round(sum(ratings)/len(ratings), 1) if ratings else None
    return jsonify({"feedback": result[-20:], "avg_rating": avg, "total": len(result)})

@app.route('/api/discover', methods=['POST'])
def discover():
    data      = request.json
    dislikes  = [d.strip() for d in data.get('dislikes','').replace(',',' ').split() if d.strip()]
    blocked_kw = get_blocked_keywords(data.get('allergies',[]), data.get('medical',[]),
                                      data.get('religious',[]), dislikes)
    df      = get_df()
    results = []
    for rest, grp in df.groupby('restaurant'):
        total  = len(grp)
        safe_n = sum(1 for _, r in grp.iterrows()
                     if not any(kw in str(r['ingredients']) for kw in blocked_kw))
        results.append({"restaurant": rest, "safe": safe_n,
                        "total": total, "pct": round(safe_n/total*100) if total else 0})
    results.sort(key=lambda x: x['pct'], reverse=True)
    return jsonify(results)

@app.route('/api/community', methods=['GET'])
def get_posts():
    return jsonify(load_json(COMMUNITY_PATH, [])[-50:])

@app.route('/api/community', methods=['POST'])
def add_post():
    data  = request.json
    posts = load_json(COMMUNITY_PATH, [])
    post  = {"id": str(uuid.uuid4())[:8],
             "username":  current_user() or data.get('username','Anonymous'),
             "message":   data.get('message',''),
             "tag":       data.get('tag','general'),
             "timestamp": datetime.datetime.now().strftime('%d %b %Y, %I:%M %p'),
             "replies":   []}
    posts.append(post)
    save_json(COMMUNITY_PATH, posts)
    return jsonify(post)

@app.route('/api/community/<post_id>/reply', methods=['POST'])
def reply_post(post_id):
    data  = request.json
    posts = load_json(COMMUNITY_PATH, [])
    for p in posts:
        if p['id'] == post_id:
            p['replies'].append({"username":  current_user() or data.get('username','Anonymous'),
                                 "message":   data.get('message',''),
                                 "timestamp": datetime.datetime.now().strftime('%d %b %Y, %I:%M %p')})
            break
    save_json(COMMUNITY_PATH, posts)
    return jsonify({"ok": True})

if __name__ == '__main__':
    app.run(debug=True, port=5000)
